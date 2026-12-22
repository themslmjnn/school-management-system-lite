from typing import NoReturn
from unittest.mock import AsyncMock

import pytest
from fastapi import status
from httpx import AsyncClient
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.auth.repositories import (
    password_reset as auth_password_reset_repository,
)
from school_management_system_lite.auth.repositories import (
    session as auth_session_repository,
)
from school_management_system_lite.auth.utils.exceptions import (
    IncorrectCurrentPasswordError,
    InvalidAccessTokenError,
    UserInactiveError,
)
from school_management_system_lite.auth.utils.security import verify_password
from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.utils.enums import UserRole, UserStatus
from tests.factories import make_password_reset, make_user
from tests.helpers import make_auth_header

pytestmark = pytest.mark.usefixtures("mock_send_password_changed_notification")

ENDPOINT = "/users/me/password"

VALIDATION_ERROR_CODE = "VALIDATION_ERROR"
INTERNAL_SERVER_ERROR_CODE = "INTERNAL_SERVER_ERROR"
RATE_LIMIT_EXCEEDED_ERROR_CODE = "RATE_LIMIT_EXCEEDED"
RATE_LIMIT_PER_MINUTE = 5

CURRENT_PASSWORD = "TestPassword_123!"
NEW_PASSWORD = "NewPassword_456!"
ANOTHER_PASSWORD = "AnotherPassword_789!"
WRONG_PASSWORD = "WrongPassword_123!"

NON_ACTIVE_STUDENT_STATUSES = (
    UserStatus.GRADUATED,
    UserStatus.EXPELLED,
    UserStatus.WITHDRAWN,
)

INVALID_NEW_PASSWORD_CASES = [
    pytest.param("weak", id="weak"),
    pytest.param(CURRENT_PASSWORD, id="same_as_current"),
]


def _make_request_body(
    *, current_password: str = CURRENT_PASSWORD, new_password: str = NEW_PASSWORD
) -> dict[str, str]:
    return {"current_password": current_password, "new_password": new_password}


async def _read_account_state(
    test_db_session: AsyncSession, user: User
) -> tuple[str | None, int, bool]:
    await test_db_session.refresh(user)

    user_session = await auth_session_repository.get_by_user_id(
        test_db_session, user.id
    )
    assert user_session is not None
    await test_db_session.refresh(user_session)

    password_reset = await auth_password_reset_repository.get_by_user_id(
        test_db_session, user.id
    )

    return (
        user.password_hash,
        user_session.access_token_version,
        password_reset is not None,
    )


async def _fail_commit(*args: object, **kwargs: object) -> NoReturn:
    raise SQLAlchemyError("commit failed")


class TestSuccessFlow:
    @pytest.mark.parametrize(
        "role", list(UserRole), ids=[role.name.lower() for role in UserRole]
    )
    async def test_update_my_password_any_role_returns_204_and_saves_password(
        self,
        integration_client: AsyncClient,
        test_db_session: AsyncSession,
        role: UserRole,
    ) -> None:
        user = await make_user(test_db_session, role=role, password=CURRENT_PASSWORD)
        headers = await make_auth_header(test_db_session, user)
        await test_db_session.commit()

        response = await integration_client.patch(
            ENDPOINT, json=_make_request_body(), headers=headers
        )

        await test_db_session.refresh(user)

        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert not response.content
        assert await verify_password(NEW_PASSWORD, user.password_hash)

    @pytest.mark.parametrize(
        "user_status",
        NON_ACTIVE_STUDENT_STATUSES,
        ids=[user_status.name.lower() for user_status in NON_ACTIVE_STUDENT_STATUSES],
    )
    async def test_update_my_password_non_active_student_returns_204_and_saves_password(
        self,
        integration_client: AsyncClient,
        test_db_session: AsyncSession,
        user_status: UserStatus,
    ) -> None:
        student = await make_user(
            test_db_session,
            role=UserRole.STUDENT,
            status=user_status,
            password=CURRENT_PASSWORD,
        )
        headers = await make_auth_header(test_db_session, student)
        await test_db_session.commit()

        response = await integration_client.patch(
            ENDPOINT, json=_make_request_body(), headers=headers
        )

        await test_db_session.refresh(student)

        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert await verify_password(NEW_PASSWORD, student.password_hash)


class TestNotificationEmail:
    async def test_update_my_password_valid_request_sends_notification(
        self,
        integration_client: AsyncClient,
        test_db_session: AsyncSession,
        mock_send_password_changed_notification: AsyncMock,
    ) -> None:
        user = await make_user(test_db_session, password=CURRENT_PASSWORD)
        headers = await make_auth_header(test_db_session, user)
        await test_db_session.commit()

        response = await integration_client.patch(
            ENDPOINT, json=_make_request_body(), headers=headers
        )

        assert response.status_code == status.HTTP_204_NO_CONTENT
        mock_send_password_changed_notification.assert_called_once_with(
            to_email=user.email
        )


class TestAuth:
    @pytest.mark.parametrize(
        "headers",
        [
            pytest.param({}, id="no_header"),
            pytest.param(
                {"Authorization": "Bearer not-a-valid-token"}, id="malformed_token"
            ),
        ],
    )
    async def test_update_my_password_unauthenticated_request_returns_401(
        self, integration_client: AsyncClient, headers: dict[str, str]
    ) -> None:
        response = await integration_client.patch(
            ENDPOINT, json=_make_request_body(), headers=headers
        )

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert response.json()["error_code"] == InvalidAccessTokenError.error_code

    async def test_update_my_password_reused_token_after_change_returns_401(
        self, integration_client: AsyncClient, test_db_session: AsyncSession
    ) -> None:
        user = await make_user(test_db_session, password=CURRENT_PASSWORD)
        headers = await make_auth_header(test_db_session, user)
        await test_db_session.commit()

        first_response = await integration_client.patch(
            ENDPOINT, json=_make_request_body(), headers=headers
        )
        second_response = await integration_client.patch(
            ENDPOINT,
            json=_make_request_body(
                current_password=NEW_PASSWORD, new_password=ANOTHER_PASSWORD
            ),
            headers=headers,
        )

        assert first_response.status_code == status.HTTP_204_NO_CONTENT
        assert second_response.status_code == status.HTTP_401_UNAUTHORIZED
        assert (
            second_response.json()["error_code"] == InvalidAccessTokenError.error_code
        )

    async def test_update_my_password_inactive_user_returns_401_and_changes_nothing(
        self, integration_client: AsyncClient, test_db_session: AsyncSession
    ) -> None:
        user = await make_user(
            test_db_session, status=UserStatus.INACTIVE, password=CURRENT_PASSWORD
        )
        headers = await make_auth_header(test_db_session, user)
        await test_db_session.commit()
        state_before = await _read_account_state(test_db_session, user)

        response = await integration_client.patch(
            ENDPOINT, json=_make_request_body(), headers=headers
        )

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert response.json()["error_code"] == UserInactiveError.error_code
        assert await _read_account_state(test_db_session, user) == state_before


class TestFailureHandling:
    async def test_update_my_password_wrong_current_password_returns_400(
        self,
        integration_client: AsyncClient,
        test_db_session: AsyncSession,
        mock_send_password_changed_notification: AsyncMock,
    ) -> None:
        user = await make_user(test_db_session, password=CURRENT_PASSWORD)
        headers = await make_auth_header(test_db_session, user)
        await test_db_session.commit()
        state_before = await _read_account_state(test_db_session, user)

        response = await integration_client.patch(
            ENDPOINT,
            json=_make_request_body(current_password=WRONG_PASSWORD),
            headers=headers,
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.json()["error_code"] == IncorrectCurrentPasswordError.error_code
        assert await _read_account_state(test_db_session, user) == state_before
        mock_send_password_changed_notification.assert_not_called()

    async def test_update_my_password_failing_commit_returns_500_and_changes_nothing(
        self,
        server_error_client: AsyncClient,
        test_db_session: AsyncSession,
        monkeypatch: pytest.MonkeyPatch,
        mock_send_password_changed_notification: AsyncMock,
    ) -> None:
        user = await make_user(test_db_session, password=CURRENT_PASSWORD)
        await make_password_reset(test_db_session, user)
        headers = await make_auth_header(test_db_session, user)
        await test_db_session.commit()
        state_before = await _read_account_state(test_db_session, user)

        with monkeypatch.context() as patch:
            patch.setattr(AsyncSession, "commit", _fail_commit)
            response = await server_error_client.patch(
                ENDPOINT, json=_make_request_body(), headers=headers
            )

        assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
        assert response.json() == {
            "error_code": INTERNAL_SERVER_ERROR_CODE,
            "detail": "Internal server error",
        }
        assert await _read_account_state(test_db_session, user) == state_before
        mock_send_password_changed_notification.assert_not_called()

    async def test_update_my_password_failing_notification_still_saves_password(
        self,
        integration_client: AsyncClient,
        test_db_session: AsyncSession,
        mock_send_password_changed_notification: AsyncMock,
    ) -> None:
        mock_send_password_changed_notification.side_effect = RuntimeError(
            "Email provider unavailable"
        )
        user = await make_user(test_db_session, password=CURRENT_PASSWORD)
        headers = await make_auth_header(test_db_session, user)
        await test_db_session.commit()

        response = await integration_client.patch(
            ENDPOINT, json=_make_request_body(), headers=headers
        )

        await test_db_session.refresh(user)

        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert await verify_password(NEW_PASSWORD, user.password_hash)


class TestPasswordRules:
    @pytest.mark.parametrize("new_password", INVALID_NEW_PASSWORD_CASES)
    async def test_update_my_password_invalid_new_password_returns_422_and_changes_nothing(
        self,
        integration_client: AsyncClient,
        test_db_session: AsyncSession,
        new_password: str,
    ) -> None:
        user = await make_user(test_db_session, password=CURRENT_PASSWORD)
        headers = await make_auth_header(test_db_session, user)
        await test_db_session.commit()
        state_before = await _read_account_state(test_db_session, user)

        response = await integration_client.patch(
            ENDPOINT,
            json=_make_request_body(new_password=new_password),
            headers=headers,
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert response.json()["error_code"] == VALIDATION_ERROR_CODE
        assert await _read_account_state(test_db_session, user) == state_before


class TestRateLimiting:
    async def test_update_my_password_sixth_request_within_minute_returns_429(
        self,
        integration_client: AsyncClient,
        test_db_session: AsyncSession,
        limiter_on: None,
    ) -> None:
        user = await make_user(test_db_session, password=CURRENT_PASSWORD)
        headers = await make_auth_header(test_db_session, user)
        await test_db_session.commit()
        request_body = _make_request_body(current_password=WRONG_PASSWORD)

        allowed_statuses = [
            (
                await integration_client.patch(
                    ENDPOINT, json=request_body, headers=headers
                )
            ).status_code
            for _ in range(RATE_LIMIT_PER_MINUTE)
        ]
        limited_response = await integration_client.patch(
            ENDPOINT, json=request_body, headers=headers
        )

        assert allowed_statuses == [status.HTTP_400_BAD_REQUEST] * RATE_LIMIT_PER_MINUTE
        assert limited_response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
        assert limited_response.json()["error_code"] == RATE_LIMIT_EXCEEDED_ERROR_CODE
