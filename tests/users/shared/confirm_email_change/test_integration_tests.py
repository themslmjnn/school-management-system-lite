import inspect
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest
from httpx import AsyncClient, Response
from pytest_mock import MockerFixture
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.core.email.service import send_email
from school_management_system_lite.main import app
from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.services import shared as user_service_shared
from school_management_system_lite.users.utils.enums import UserRole, UserStatus
from tests.factories import make_email_change, make_user
from tests.helpers import (
    make_auth_header,
    read_email_change_state,
    wait_for_background_emails,
)

pytestmark = pytest.mark.usefixtures("test_redis_client", "test_resend_client")

CONFIRM_URL = "/users/me/email-confirmation"
NEW_EMAIL = "new_address@example.com"
SEND_EMAIL_PATH = (
    "school_management_system_lite.core.email.templates."
    "email_changed_notification.send_email"
)


async def send_confirmation(
    integration_client: AsyncClient, headers: dict[str, str], token: str
) -> Response:
    return await integration_client.patch(
        CONFIRM_URL, headers=headers, json={"email_change_token": token}
    )


async def prepare_confirmation(
    test_db_session: AsyncSession, user: User, *, new_email: str = NEW_EMAIL
) -> tuple[dict[str, str], str]:
    """Create a pending change and return the auth header and raw token."""

    _, raw_token = await make_email_change(test_db_session, user, new_email=new_email)
    await test_db_session.commit()

    headers = await make_auth_header(test_db_session, user)

    return headers, raw_token


class TestConfirmEmailChangeEndpointSuccess:
    @pytest.mark.parametrize(
        "role", list(UserRole), ids=[role.name.lower() for role in UserRole]
    )
    async def test_confirm_email_change_any_role_returns_204_and_updates_email(
        self,
        integration_client: AsyncClient,
        test_db_session: AsyncSession,
        role: UserRole,
    ) -> None:
        user = await make_user(test_db_session, role=role)
        headers, raw_token = await prepare_confirmation(test_db_session, user)

        response = await send_confirmation(integration_client, headers, raw_token)

        assert response.status_code == 204
        assert response.content == b""

        state = await read_email_change_state(test_db_session, user.id)

        assert state.email == NEW_EMAIL

    @pytest.mark.parametrize(
        "user_status",
        [UserStatus.GRADUATED, UserStatus.EXPELLED, UserStatus.WITHDRAWN],
        ids=["graduated", "expelled", "withdrawn"],
    )
    async def test_confirm_email_change_non_inactive_status_returns_204(
        self,
        integration_client: AsyncClient,
        test_db_session: AsyncSession,
        user_status: UserStatus,
    ) -> None:
        user = await make_user(test_db_session, status=user_status)
        headers, raw_token = await prepare_confirmation(test_db_session, user)

        response = await send_confirmation(integration_client, headers, raw_token)

        assert response.status_code == 204

        state = await read_email_change_state(test_db_session, user.id)

        assert state.email == NEW_EMAIL

    async def test_confirm_email_change_used_access_token_is_rejected_afterwards(
        self,
        integration_client: AsyncClient,
        test_db_session: AsyncSession,
        student: User,
    ) -> None:
        headers, raw_token = await prepare_confirmation(test_db_session, student)
        first_response = await send_confirmation(integration_client, headers, raw_token)

        assert first_response.status_code == 204

        response = await send_confirmation(integration_client, headers, raw_token)

        assert response.status_code == 401
        assert response.json()["error_code"] == "INVALID_ACCESS_TOKEN"

    async def test_confirm_email_change_with_redis_removes_admin_and_self_cache(
        self,
        integration_client: AsyncClient,
        test_db_session: AsyncSession,
        student: User,
        test_redis_client: Redis | None,
    ) -> None:
        if test_redis_client is None:
            pytest.skip("Redis is not available")

        cache_keys = user_service_shared.UsersCacheKeys
        admin_staff_key = cache_keys.detailed_staff_response_key_admin(student.id)
        admin_student_key = cache_keys.detailed_student_response_key_admin(student.id)
        self_key = cache_keys.detailed_response_key_self(student.id)
        staff_key = cache_keys.detailed_response_key_staff(student.id)

        for cache_key in (admin_staff_key, admin_student_key, self_key, staff_key):
            await test_redis_client.set(cache_key, "{}")

        headers, raw_token = await prepare_confirmation(test_db_session, student)

        response = await send_confirmation(integration_client, headers, raw_token)

        assert response.status_code == 204
        assert (
            await test_redis_client.exists(admin_staff_key, admin_student_key, self_key)
            == 0
        )
        assert await test_redis_client.exists(staff_key) == 1

    async def test_confirm_email_change_without_redis_returns_204(
        self,
        integration_client: AsyncClient,
        test_db_session: AsyncSession,
        student: User,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setattr(app.state, "redis_client", None)

        headers, raw_token = await prepare_confirmation(test_db_session, student)

        response = await send_confirmation(integration_client, headers, raw_token)

        assert response.status_code == 204

        state = await read_email_change_state(test_db_session, student.id)

        assert state.email == NEW_EMAIL

    async def test_confirm_email_change_success_sends_notification_to_old_address(
        self,
        integration_client: AsyncClient,
        test_db_session: AsyncSession,
        student: User,
        mocker: MockerFixture,
    ) -> None:
        mock_send_email = mocker.patch(SEND_EMAIL_PATH, autospec=True)
        old_email = student.email
        headers, raw_token = await prepare_confirmation(test_db_session, student)

        await send_confirmation(integration_client, headers, raw_token)
        await wait_for_background_emails()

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

    async def test_confirm_email_change_email_delivery_failure_returns_204(
        self,
        integration_client: AsyncClient,
        test_db_session: AsyncSession,
        student: User,
        mocker: MockerFixture,
    ) -> None:
        mock_send_email = mocker.patch(
            SEND_EMAIL_PATH,
            new_callable=AsyncMock,
            side_effect=RuntimeError("Delivery failed"),
        )
        headers, raw_token = await prepare_confirmation(test_db_session, student)

        response = await send_confirmation(integration_client, headers, raw_token)
        await wait_for_background_emails()

        assert response.status_code == 204

        mock_send_email.assert_awaited_once()

        state = await read_email_change_state(test_db_session, student.id)

        assert state.email == NEW_EMAIL


class TestConfirmEmailChangeEndpointAuthentication:
    @pytest.mark.parametrize(
        "headers",
        [
            {},
            {"Authorization": "Basic some-credentials"},
            {"Authorization": "Bearer not-a-jwt"},
        ],
        ids=["missing_header", "wrong_scheme", "malformed_token"],
    )
    async def test_confirm_email_change_bad_access_token_returns_401(
        self,
        integration_client: AsyncClient,
        headers: dict[str, str],
    ) -> None:
        response = await send_confirmation(integration_client, headers, "any-token")

        assert response.status_code == 401
        assert response.json()["error_code"] == "INVALID_ACCESS_TOKEN"

    async def test_confirm_email_change_inactive_user_returns_401(
        self,
        integration_client: AsyncClient,
        test_db_session: AsyncSession,
    ) -> None:
        user = await make_user(test_db_session, status=UserStatus.INACTIVE)
        headers, raw_token = await prepare_confirmation(test_db_session, user)
        state_before = await read_email_change_state(test_db_session, user.id)

        response = await send_confirmation(integration_client, headers, raw_token)

        assert response.status_code == 401
        assert response.json()["error_code"] == "ACCOUNT_INACTIVE"

        state = await read_email_change_state(test_db_session, user.id)

        assert state == state_before


class TestConfirmEmailChangeEndpointErrors:
    async def test_confirm_email_change_no_pending_change_returns_404(
        self,
        integration_client: AsyncClient,
        test_db_session: AsyncSession,
        student: User,
    ) -> None:
        headers = await make_auth_header(test_db_session, student)

        response = await send_confirmation(integration_client, headers, "any-token")

        assert response.status_code == 404
        assert response.json()["error_code"] == "PENDING_EMAIL_CHANGE_NOT_FOUND"

    @pytest.mark.parametrize(
        ("expires_in", "wrong_token", "expected_error_code"),
        [
            (timedelta(minutes=-1), None, "EMAIL_CHANGE_TOKEN_EXPIRED"),
            (timedelta(minutes=15), "wrong-token", "INVALID_EMAIL_CHANGE_TOKEN"),
        ],
        ids=["expired_token", "invalid_token"],
    )
    async def test_confirm_email_change_rejected_token_returns_400(
        self,
        integration_client: AsyncClient,
        test_db_session: AsyncSession,
        student: User,
        expires_in: timedelta,
        wrong_token: str | None,
        expected_error_code: str,
    ) -> None:
        _, raw_token = await make_email_change(
            test_db_session, student, expires_at=datetime.now(UTC) + expires_in
        )

        await test_db_session.commit()

        headers = await make_auth_header(test_db_session, student)

        response = await send_confirmation(
            integration_client, headers, wrong_token or raw_token
        )

        assert response.status_code == 400
        assert response.json()["error_code"] == expected_error_code

    async def test_confirm_email_change_email_taken_returns_409(
        self,
        integration_client: AsyncClient,
        test_db_session: AsyncSession,
        student: User,
    ) -> None:
        owner = await make_user(test_db_session, role=UserRole.TEACHER)
        headers, raw_token = await prepare_confirmation(
            test_db_session, student, new_email=owner.email
        )

        response = await send_confirmation(integration_client, headers, raw_token)

        assert response.status_code == 409
        assert response.json()["error_code"] == "EMAIL_ALREADY_TAKEN"
