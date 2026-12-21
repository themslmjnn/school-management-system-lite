import asyncio
import inspect
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest
from fastapi import status
from httpx import AsyncClient, Response
from pytest_mock import MockerFixture
from redis.asyncio import Redis
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.auth.repositories import (
    activation as auth_activation_repository,
)
from school_management_system_lite.auth.repositories import (
    password_reset as auth_password_reset_repository,
)
from school_management_system_lite.auth.repositories import (
    session as auth_session_repository,
)
from school_management_system_lite.auth.utils import exceptions as auth_exceptions
from school_management_system_lite.core.email import service as email_service
from school_management_system_lite.core.email.service import send_email
from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.repositories import (
    email_change as user_email_change_repository,
)
from school_management_system_lite.users.repositories import (
    user as user_base_repository,
)
from school_management_system_lite.users.services import shared as user_service_shared
from school_management_system_lite.users.utils import exceptions as user_exceptions
from school_management_system_lite.users.utils.enums import UserRole, UserStatus
from tests.factories import (
    make_activation,
    make_email_change,
    make_password_reset,
    make_user,
)
from tests.helpers import make_auth_header

CONFIRM_URL = "/users/me/email-confirmation"
PROFILE_URL = "/users/me"

NEW_EMAIL = "new_address@example.com"
WRONG_TOKEN = "wrong-token"

VALIDATION_ERROR_CODE = "VALIDATION_ERROR"
INTERNAL_SERVER_ERROR_CODE = "INTERNAL_SERVER_ERROR"

SEND_EMAIL_PATH = (
    "school_management_system_lite.core.email.templates."
    "email_changed_notification.send_email"
)

ALL_ROLES = list(UserRole)
FORMER_STUDENT_STATUSES = [
    UserStatus.GRADUATED,
    UserStatus.EXPELLED,
    UserStatus.WITHDRAWN,
]
BLOCKED_STATUSES = [UserStatus.INACTIVE, UserStatus.PENDING_ACTIVATION]


@dataclass(frozen=True)
class _UserState:
    email: str
    status: UserStatus
    access_token_version: int
    pending_new_email: str | None
    pending_token_hash: str | None
    pending_expires_at: datetime | None
    has_password_reset: bool
    has_activation: bool


async def _read_state(test_db_session: AsyncSession, user_id: int) -> _UserState:
    test_db_session.expire_all()

    user = await user_base_repository.get_by_id(test_db_session, user_id=user_id)
    user_session = await auth_session_repository.get_by_user_id(
        test_db_session, user_id
    )
    email_change = await user_email_change_repository.get_by_user_id(
        test_db_session, user_id
    )
    password_reset = await auth_password_reset_repository.get_by_user_id(
        test_db_session, user_id
    )
    activation = await auth_activation_repository.get_by_user_id(
        test_db_session, user_id
    )

    assert user is not None
    assert user_session is not None

    return _UserState(
        email=user.email,
        status=user.status,
        access_token_version=user_session.access_token_version,
        pending_new_email=email_change.new_email if email_change else None,
        pending_token_hash=(
            email_change.email_change_token_hash if email_change else None
        ),
        pending_expires_at=(
            email_change.email_change_token_expires_at if email_change else None
        ),
        has_password_reset=password_reset is not None,
        has_activation=activation is not None,
    )


@pytest.fixture(autouse=True)
def mock_send_email(mocker: MockerFixture) -> AsyncMock:
    return mocker.patch(SEND_EMAIL_PATH, autospec=True)


async def _create_pending_change(
    test_db_session: AsyncSession,
    user: User,
    *,
    new_email: str = NEW_EMAIL,
    expires_at: datetime | None = None,
) -> str:
    _, raw_token = await make_email_change(
        test_db_session, user, new_email=new_email, expires_at=expires_at
    )

    await test_db_session.commit()

    return raw_token


async def _confirm(client: AsyncClient, json_body: dict[str, object]) -> Response:
    return await client.patch(CONFIRM_URL, json=json_body)


async def _confirm_token(client: AsyncClient, token: str) -> Response:
    return await _confirm(client, {"email_change_token": token})


async def _wait_for_background_emails() -> None:
    pending_tasks = list(email_service._background_tasks)

    if pending_tasks:
        await asyncio.gather(*pending_tasks)


class TestSuccessFlow:
    @pytest.mark.parametrize(
        "role", ALL_ROLES, ids=[role.name.lower() for role in ALL_ROLES]
    )
    async def test_confirm_email_change_any_role_returns_204_and_updates_email(
        self,
        integration_client: AsyncClient,
        test_db_session: AsyncSession,
        role: UserRole,
    ) -> None:
        user = await make_user(test_db_session, role=role)
        user_id = user.id
        raw_token = await _create_pending_change(test_db_session, user)

        response = await _confirm_token(integration_client, raw_token)

        state = await _read_state(test_db_session, user_id)

        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert response.content == b""
        assert state.email == NEW_EMAIL
        assert state.pending_new_email is None
        assert state.pending_token_hash is None

    @pytest.mark.parametrize(
        "user_status",
        FORMER_STUDENT_STATUSES,
        ids=[user_status.name.lower() for user_status in FORMER_STUDENT_STATUSES],
    )
    async def test_confirm_email_change_former_student_returns_204_and_updates_email(
        self,
        integration_client: AsyncClient,
        test_db_session: AsyncSession,
        user_status: UserStatus,
    ) -> None:
        user = await make_user(test_db_session, status=user_status)
        user_id = user.id
        raw_token = await _create_pending_change(test_db_session, user)

        response = await _confirm_token(integration_client, raw_token)

        state = await _read_state(test_db_session, user_id)

        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert state.email == NEW_EMAIL
        assert state.status == user_status

    async def test_confirm_email_change_old_access_token_after_confirmation_returns_401(
        self,
        integration_client: AsyncClient,
        test_db_session: AsyncSession,
        teacher: User,
    ) -> None:
        headers = await make_auth_header(test_db_session, teacher)
        raw_token = await _create_pending_change(test_db_session, teacher)

        response_before = await integration_client.get(PROFILE_URL, headers=headers)
        confirm_response = await _confirm_token(integration_client, raw_token)
        response_after = await integration_client.get(PROFILE_URL, headers=headers)

        assert response_before.status_code == status.HTTP_200_OK
        assert confirm_response.status_code == status.HTTP_204_NO_CONTENT
        assert response_after.status_code == status.HTTP_401_UNAUTHORIZED
        assert (
            response_after.json()["error_code"]
            == auth_exceptions.InvalidAccessTokenError.error_code
        )

    async def test_confirm_email_change_success_removes_pending_password_reset_and_activation(
        self,
        integration_client: AsyncClient,
        test_db_session: AsyncSession,
        student: User,
    ) -> None:
        user_id = student.id

        await make_password_reset(test_db_session, student)
        await make_activation(test_db_session, student)
        raw_token = await _create_pending_change(test_db_session, student)

        response = await _confirm_token(integration_client, raw_token)

        state = await _read_state(test_db_session, user_id)

        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert not state.has_password_reset
        assert not state.has_activation


class TestSideEffects:
    async def test_confirm_email_change_with_redis_removes_admin_and_self_cache(
        self,
        integration_client: AsyncClient,
        test_db_session: AsyncSession,
        test_redis_client: Redis,
        student: User,
        teacher: User,
    ) -> None:
        user_id = student.id
        cache_keys = user_service_shared.UsersCacheKeys
        removed_keys = [
            cache_keys.student_detailed_response_key_admin(user_id),
            cache_keys.staff_detailed_response_key_admin(user_id),
            cache_keys.detailed_response_key_self(user_id),
        ]
        kept_key = cache_keys.detailed_response_key_self(teacher.id)

        for cache_key in [*removed_keys, kept_key]:
            await test_redis_client.set(cache_key, "{}")

        raw_token = await _create_pending_change(test_db_session, student)

        response = await _confirm_token(integration_client, raw_token)

        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert await test_redis_client.exists(*removed_keys) == 0
        assert await test_redis_client.exists(kept_key) == 1

    async def test_confirm_email_change_without_redis_returns_204_and_updates_email(
        self,
        integration_client: AsyncClient,
        test_db_session: AsyncSession,
        no_redis: None,
        student: User,
    ) -> None:
        user_id = student.id
        raw_token = await _create_pending_change(test_db_session, student)

        response = await _confirm_token(integration_client, raw_token)

        state = await _read_state(test_db_session, user_id)

        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert state.email == NEW_EMAIL

    async def test_confirm_email_change_success_sends_notification_to_old_address(
        self,
        integration_client: AsyncClient,
        test_db_session: AsyncSession,
        mock_send_email: AsyncMock,
        student: User,
    ) -> None:
        old_email = student.email
        raw_token = await _create_pending_change(test_db_session, student)

        await _confirm_token(integration_client, raw_token)
        await _wait_for_background_emails()

        mock_send_email.assert_awaited_once()
        sent_call = mock_send_email.await_args

        assert sent_call is not None

        sent_arguments = (
            inspect.signature(send_email)
            .bind(*sent_call.args, **sent_call.kwargs)
            .arguments
        )

        assert sent_arguments["to_email"] == old_email
        assert NEW_EMAIL in sent_arguments["html_body"]

    async def test_confirm_email_change_notification_failure_returns_204(
        self,
        integration_client: AsyncClient,
        test_db_session: AsyncSession,
        mock_send_email: AsyncMock,
        student: User,
    ) -> None:
        user_id = student.id
        mock_send_email.side_effect = RuntimeError("Delivery failed")
        raw_token = await _create_pending_change(test_db_session, student)

        response = await _confirm_token(integration_client, raw_token)
        await _wait_for_background_emails()

        state = await _read_state(test_db_session, user_id)

        assert response.status_code == status.HTTP_204_NO_CONTENT
        mock_send_email.assert_awaited_once()
        assert state.email == NEW_EMAIL


class TestDBConstraintsHandling:
    async def test_confirm_email_change_email_taken_returns_409_and_keeps_request(
        self,
        integration_client: AsyncClient,
        test_db_session: AsyncSession,
        student: User,
        teacher: User,
    ) -> None:
        user_id = student.id
        taken_email = teacher.email

        await make_password_reset(test_db_session, student)
        await make_activation(test_db_session, student)
        raw_token = await _create_pending_change(
            test_db_session, student, new_email=taken_email
        )

        state_before = await _read_state(test_db_session, user_id)

        response = await _confirm_token(integration_client, raw_token)

        state = await _read_state(test_db_session, user_id)

        assert response.status_code == status.HTTP_409_CONFLICT
        assert (
            response.json()["error_code"]
            == user_exceptions.EmailAlreadyTakenError.error_code
        )
        assert state == state_before


class TestFailureHandling:
    async def test_confirm_email_change_unrelated_integrity_error_returns_500(
        self,
        server_error_client: AsyncClient,
        test_db_session: AsyncSession,
        mocker: MockerFixture,
        student: User,
    ) -> None:
        user_id = student.id

        await make_password_reset(test_db_session, student)
        await make_activation(test_db_session, student)
        raw_token = await _create_pending_change(test_db_session, student)

        state_before = await _read_state(test_db_session, user_id)

        mocker.patch.object(
            AsyncSession,
            "commit",
            new_callable=AsyncMock,
            side_effect=IntegrityError("UPDATE", {}, Exception("unrelated failure")),
        )

        response = await _confirm_token(server_error_client, raw_token)

        state = await _read_state(test_db_session, user_id)

        assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
        assert response.json()["error_code"] == INTERNAL_SERVER_ERROR_CODE
        assert state == state_before


class TestRejectedRequests:
    @pytest.mark.parametrize(
        "submitted_token",
        [WRONG_TOKEN, ""],
        ids=["random_string", "empty_string"],
    )
    async def test_confirm_email_change_unknown_token_returns_400_and_keeps_request(
        self,
        integration_client: AsyncClient,
        test_db_session: AsyncSession,
        student: User,
        submitted_token: str,
    ) -> None:
        user_id = student.id

        await _create_pending_change(test_db_session, student)

        state_before = await _read_state(test_db_session, user_id)

        response = await _confirm_token(integration_client, submitted_token)

        state = await _read_state(test_db_session, user_id)

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert (
            response.json()["error_code"]
            == user_exceptions.InvalidEmailChangeTokenError.error_code
        )
        assert state == state_before

    async def test_confirm_email_change_expired_token_returns_400_and_keeps_request(
        self,
        integration_client: AsyncClient,
        test_db_session: AsyncSession,
        student: User,
    ) -> None:
        user_id = student.id
        raw_token = await _create_pending_change(
            test_db_session,
            student,
            expires_at=datetime.now(UTC) - timedelta(minutes=1),
        )

        state_before = await _read_state(test_db_session, user_id)

        response = await _confirm_token(integration_client, raw_token)

        state = await _read_state(test_db_session, user_id)

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert (
            response.json()["error_code"]
            == user_exceptions.ExpiredEmailChangeTokenError.error_code
        )
        assert state == state_before

    async def test_confirm_email_change_reused_token_returns_400(
        self,
        integration_client: AsyncClient,
        test_db_session: AsyncSession,
        student: User,
    ) -> None:
        user_id = student.id
        raw_token = await _create_pending_change(test_db_session, student)

        first_response = await _confirm_token(integration_client, raw_token)

        state_after_first_use = await _read_state(test_db_session, user_id)

        response = await _confirm_token(integration_client, raw_token)

        state = await _read_state(test_db_session, user_id)

        assert first_response.status_code == status.HTTP_204_NO_CONTENT
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert (
            response.json()["error_code"]
            == user_exceptions.InvalidEmailChangeTokenError.error_code
        )
        assert state == state_after_first_use

    @pytest.mark.parametrize(
        "user_status",
        BLOCKED_STATUSES,
        ids=[user_status.name.lower() for user_status in BLOCKED_STATUSES],
    )
    async def test_confirm_email_change_blocked_status_returns_400_and_keeps_request(
        self,
        integration_client: AsyncClient,
        test_db_session: AsyncSession,
        user_status: UserStatus,
    ) -> None:
        user = await make_user(test_db_session, status=user_status)
        user_id = user.id
        raw_token = await _create_pending_change(test_db_session, user)

        state_before = await _read_state(test_db_session, user_id)

        response = await _confirm_token(integration_client, raw_token)

        state = await _read_state(test_db_session, user_id)

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert (
            response.json()["error_code"]
            == user_exceptions.InvalidEmailChangeTokenError.error_code
        )
        assert state == state_before

    @pytest.mark.parametrize(
        "request_body",
        [
            pytest.param({}, id="missing_field"),
            pytest.param({"email_change_token": 123}, id="wrong_type"),
            pytest.param({"email_change_token": None}, id="null_value"),
        ],
    )
    async def test_confirm_email_change_invalid_body_returns_422_and_keeps_request(
        self,
        integration_client: AsyncClient,
        test_db_session: AsyncSession,
        student: User,
        request_body: dict[str, object],
    ) -> None:
        user_id = student.id

        await _create_pending_change(test_db_session, student)

        state_before = await _read_state(test_db_session, user_id)

        response = await _confirm(integration_client, request_body)

        state = await _read_state(test_db_session, user_id)

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert response.json()["error_code"] == VALIDATION_ERROR_CODE
        assert state == state_before

    async def test_confirm_email_change_extra_field_returns_422_and_keeps_request(
        self,
        integration_client: AsyncClient,
        test_db_session: AsyncSession,
        student: User,
    ) -> None:
        user_id = student.id
        raw_token = await _create_pending_change(test_db_session, student)

        state_before = await _read_state(test_db_session, user_id)

        response = await _confirm(
            integration_client,
            {"email_change_token": raw_token, "unexpected_field": "value"},
        )

        state = await _read_state(test_db_session, user_id)

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert response.json()["error_code"] == VALIDATION_ERROR_CODE
        assert state == state_before
