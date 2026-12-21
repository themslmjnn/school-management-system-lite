from collections.abc import Sequence
from unittest.mock import AsyncMock

import pytest
from fastapi import status
from httpx import AsyncClient
from pytest_mock import MockerFixture
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.auth.utils import exceptions as auth_exceptions
from school_management_system_lite.core.utils.enums import OrderBy
from school_management_system_lite.emails import repository as email_repository
from school_management_system_lite.emails.models import Email
from school_management_system_lite.emails.utils.enums import EmailStatus, EmailType
from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.repositories import (
    email_change as user_email_change_repository,
)
from school_management_system_lite.users.utils import exceptions as user_exceptions
from school_management_system_lite.users.utils.enums import UserRole, UserStatus
from tests.factories import make_email_change, make_user
from tests.helpers import make_auth_header

EMAIL_CHANGE_URL = "/users/me/email"

CURRENT_EMAIL = "current_email@gmail.com"
NEW_EMAIL = "new_email@gmail.com"
MIXED_CASE_EMAIL = "New_Email@GMAIL.com"
PENDING_EMAIL = "pending_email@gmail.com"
TAKEN_EMAIL = "taken_email@gmail.com"
TOO_LONG_EMAIL = "a" * 41 + "@gmail.com"

VALIDATION_ERROR_CODE = "VALIDATION_ERROR"
INTERNAL_SERVER_ERROR_CODE = "INTERNAL_SERVER_ERROR"
RATE_LIMIT_EXCEEDED_ERROR_CODE = "RATE_LIMIT_EXCEEDED"
RATE_LIMIT_PER_MINUTE = 5

EMAIL_CHANGE_LOOKUP_PATH = (
    "school_management_system_lite.users.services.shared"
    ".email_change_repository.get_by_user_id"
)

ALL_ROLES = list(UserRole)
FORMER_STUDENT_STATUSES = [
    UserStatus.GRADUATED,
    UserStatus.EXPELLED,
    UserStatus.WITHDRAWN,
]


async def _create_user_with_header(
    test_db_session: AsyncSession,
    *,
    role: UserRole = UserRole.STUDENT,
    user_status: UserStatus = UserStatus.ACTIVE,
    email: str | None = None,
) -> tuple[int, dict[str, str]]:
    user = await make_user(test_db_session, role=role, status=user_status, email=email)
    headers = await make_auth_header(test_db_session, user)
    user_id = user.id

    await test_db_session.commit()

    return user_id, headers


async def _get_queued_emails(
    test_db_session: AsyncSession, recipient_email: str
) -> Sequence[Email]:
    return await email_repository.get_by_recipient_email(
        test_db_session,
        recipient_email,
        email_type=frozenset({EmailType.EMAIL_CHANGE_REQUEST}),
        status=EmailStatus.PENDING,
        order_by=OrderBy.DESC,
    )


async def _use_up_rate_limit(client: AsyncClient, headers: dict[str, str]) -> list[int]:
    return [
        (
            await client.post(
                EMAIL_CHANGE_URL, headers=headers, json={"new_email": NEW_EMAIL}
            )
        ).status_code
        for _ in range(RATE_LIMIT_PER_MINUTE)
    ]


class TestSuccessFlow:
    @pytest.mark.parametrize(
        "role",
        ALL_ROLES,
        ids=[role.value for role in ALL_ROLES],
    )
    async def test_request_email_change_any_role_returns_202_and_saves_request(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        role: UserRole,
    ) -> None:
        user_id, headers = await _create_user_with_header(test_db_session, role=role)

        response = await integration_client.post(
            EMAIL_CHANGE_URL, headers=headers, json={"new_email": NEW_EMAIL}
        )
        await test_db_session.rollback()

        email_change = await user_email_change_repository.get_by_user_id(
            test_db_session, user_id
        )
        queued_emails = await _get_queued_emails(test_db_session, NEW_EMAIL)

        assert response.status_code == status.HTTP_202_ACCEPTED
        assert email_change is not None
        assert email_change.new_email == NEW_EMAIL
        assert len(queued_emails) == 1
        assert queued_emails[0].triggered_by == user_id

    @pytest.mark.parametrize(
        "user_status",
        FORMER_STUDENT_STATUSES,
        ids=[user_status.value for user_status in FORMER_STUDENT_STATUSES],
    )
    async def test_request_email_change_former_student_returns_202_and_saves_request(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        user_status: UserStatus,
    ) -> None:
        user_id, headers = await _create_user_with_header(
            test_db_session, user_status=user_status
        )

        response = await integration_client.post(
            EMAIL_CHANGE_URL, headers=headers, json={"new_email": NEW_EMAIL}
        )
        await test_db_session.rollback()

        email_change = await user_email_change_repository.get_by_user_id(
            test_db_session, user_id
        )

        assert response.status_code == status.HTTP_202_ACCEPTED
        assert email_change is not None
        assert email_change.new_email == NEW_EMAIL

    async def test_request_email_change_mixed_case_email_saves_lowercase_address(
        self, test_db_session: AsyncSession, integration_client: AsyncClient
    ) -> None:
        user_id, headers = await _create_user_with_header(test_db_session)

        response = await integration_client.post(
            EMAIL_CHANGE_URL, headers=headers, json={"new_email": MIXED_CASE_EMAIL}
        )
        await test_db_session.rollback()

        email_change = await user_email_change_repository.get_by_user_id(
            test_db_session, user_id
        )
        queued_emails = await _get_queued_emails(test_db_session, NEW_EMAIL)

        assert response.status_code == status.HTTP_202_ACCEPTED
        assert email_change is not None
        assert email_change.new_email == NEW_EMAIL
        assert len(queued_emails) == 1

    async def test_request_email_change_existing_request_returns_202_and_replaces_it(
        self, test_db_session: AsyncSession, integration_client: AsyncClient
    ) -> None:
        user = await make_user(test_db_session)
        headers = await make_auth_header(test_db_session, user)
        user_id = user.id

        pending_request, _ = await make_email_change(
            test_db_session, user, new_email=PENDING_EMAIL
        )
        old_token_hash = pending_request.email_change_token_hash

        await test_db_session.commit()

        response = await integration_client.post(
            EMAIL_CHANGE_URL, headers=headers, json={"new_email": NEW_EMAIL}
        )
        await test_db_session.rollback()
        test_db_session.expire_all()

        email_change = await user_email_change_repository.get_by_user_id(
            test_db_session, user_id
        )
        queued_emails = await _get_queued_emails(test_db_session, NEW_EMAIL)

        assert response.status_code == status.HTTP_202_ACCEPTED
        assert email_change is not None
        assert email_change.new_email == NEW_EMAIL
        assert email_change.email_change_token_hash != old_token_hash
        assert len(queued_emails) == 1


class TestNoChange:
    async def test_request_email_change_current_email_returns_202_and_saves_nothing(
        self, test_db_session: AsyncSession, integration_client: AsyncClient
    ) -> None:
        user_id, headers = await _create_user_with_header(
            test_db_session, email=CURRENT_EMAIL
        )

        response = await integration_client.post(
            EMAIL_CHANGE_URL, headers=headers, json={"new_email": CURRENT_EMAIL}
        )
        await test_db_session.rollback()

        email_change = await user_email_change_repository.get_by_user_id(
            test_db_session, user_id
        )

        assert response.status_code == status.HTTP_202_ACCEPTED
        assert email_change is None
        assert await _get_queued_emails(test_db_session, CURRENT_EMAIL) == []


class TestAuth:
    @pytest.mark.parametrize(
        "headers",
        [{}, {"Authorization": "Bearer invalid-token"}],
        ids=["without_token", "invalid_token"],
    )
    async def test_request_email_change_without_valid_access_token_returns_401(
        self,
        integration_client: AsyncClient,
        headers: dict[str, str],
    ) -> None:
        response = await integration_client.post(
            EMAIL_CHANGE_URL, headers=headers, json={"new_email": NEW_EMAIL}
        )

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert (
            response.json()["error_code"]
            == auth_exceptions.InvalidAccessTokenError.error_code
        )

    async def test_request_email_change_inactive_user_returns_401_and_saves_nothing(
        self, test_db_session: AsyncSession, integration_client: AsyncClient
    ) -> None:
        user_id, headers = await _create_user_with_header(
            test_db_session, user_status=UserStatus.INACTIVE
        )

        response = await integration_client.post(
            EMAIL_CHANGE_URL, headers=headers, json={"new_email": NEW_EMAIL}
        )
        await test_db_session.rollback()

        email_change = await user_email_change_repository.get_by_user_id(
            test_db_session, user_id
        )

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert (
            response.json()["error_code"]
            == auth_exceptions.UserInactiveError.error_code
        )
        assert email_change is None
        assert await _get_queued_emails(test_db_session, NEW_EMAIL) == []


class TestFailureHandling:
    async def test_request_email_change_commit_failure_returns_500_and_saves_nothing(
        self,
        test_db_session: AsyncSession,
        server_error_client: AsyncClient,
        mocker: MockerFixture,
    ) -> None:
        user_id, headers = await _create_user_with_header(test_db_session)

        mocker.patch.object(
            AsyncSession,
            "commit",
            new_callable=AsyncMock,
            side_effect=IntegrityError("INSERT", {}, Exception("commit failure")),
        )

        response = await server_error_client.post(
            EMAIL_CHANGE_URL, headers=headers, json={"new_email": NEW_EMAIL}
        )
        await test_db_session.rollback()

        email_change = await user_email_change_repository.get_by_user_id(
            test_db_session, user_id
        )

        assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
        assert response.json()["error_code"] == INTERNAL_SERVER_ERROR_CODE
        assert email_change is None
        assert await _get_queued_emails(test_db_session, NEW_EMAIL) == []


class TestRejectedRequests:
    async def test_request_email_change_taken_email_returns_409_and_saves_nothing(
        self, test_db_session: AsyncSession, integration_client: AsyncClient
    ) -> None:
        await make_user(test_db_session, email=TAKEN_EMAIL)
        user_id, headers = await _create_user_with_header(test_db_session)

        response = await integration_client.post(
            EMAIL_CHANGE_URL, headers=headers, json={"new_email": TAKEN_EMAIL}
        )
        await test_db_session.rollback()

        email_change = await user_email_change_repository.get_by_user_id(
            test_db_session, user_id
        )

        assert response.status_code == status.HTTP_409_CONFLICT
        assert (
            response.json()["error_code"]
            == user_exceptions.EmailAlreadyTakenError.error_code
        )
        assert email_change is None
        assert await _get_queued_emails(test_db_session, TAKEN_EMAIL) == []

    @pytest.mark.parametrize(
        "request_body",
        [
            pytest.param({}, id="missing_field"),
            pytest.param({"new_email": "not-an-email"}, id="invalid_format"),
            pytest.param({"new_email": TOO_LONG_EMAIL}, id="too_long"),
            pytest.param(
                {"new_email": NEW_EMAIL, "unexpected_field": "value"},
                id="extra_field",
            ),
        ],
    )
    async def test_request_email_change_invalid_body_returns_422_and_saves_nothing(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        request_body: dict[str, str],
    ) -> None:
        user_id, headers = await _create_user_with_header(test_db_session)

        response = await integration_client.post(
            EMAIL_CHANGE_URL, headers=headers, json=request_body
        )
        await test_db_session.rollback()

        email_change = await user_email_change_repository.get_by_user_id(
            test_db_session, user_id
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert response.json()["error_code"] == VALIDATION_ERROR_CODE
        assert email_change is None
        assert await _get_queued_emails(test_db_session, NEW_EMAIL) == []


class TestRateLimiting:
    async def test_request_email_change_sixth_request_within_minute_returns_429(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        limiter_on: None,
        no_redis: None,
        teacher: User,
    ) -> None:
        headers = await make_auth_header(test_db_session, teacher)

        allowed_statuses = await _use_up_rate_limit(integration_client, headers)

        limited_response = await integration_client.post(
            EMAIL_CHANGE_URL, headers=headers, json={"new_email": NEW_EMAIL}
        )

        assert allowed_statuses == [status.HTTP_202_ACCEPTED] * RATE_LIMIT_PER_MINUTE
        assert limited_response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
        assert limited_response.json()["error_code"] == RATE_LIMIT_EXCEEDED_ERROR_CODE

    async def test_request_email_change_other_user_after_limit_reached_returns_202(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        limiter_on: None,
        no_redis: None,
        teacher: User,
        director: User,
    ) -> None:
        teacher_headers = await make_auth_header(test_db_session, teacher)
        director_headers = await make_auth_header(test_db_session, director)

        await _use_up_rate_limit(integration_client, teacher_headers)

        limited_response = await integration_client.post(
            EMAIL_CHANGE_URL, headers=teacher_headers, json={"new_email": NEW_EMAIL}
        )
        other_response = await integration_client.post(
            EMAIL_CHANGE_URL, headers=director_headers, json={"new_email": NEW_EMAIL}
        )

        assert limited_response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
        assert limited_response.json()["error_code"] == RATE_LIMIT_EXCEEDED_ERROR_CODE
        assert other_response.status_code == status.HTTP_202_ACCEPTED
