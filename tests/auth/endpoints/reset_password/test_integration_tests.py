from datetime import UTC, datetime, timedelta
from typing import NoReturn
from unittest.mock import AsyncMock

import pytest
from fastapi import status
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.auth.repositories import (
    password_reset as auth_password_reset_repository,
)
from school_management_system_lite.auth.repositories import (
    session as auth_session_repository,
)
from school_management_system_lite.auth.services import public as auth_service_public
from school_management_system_lite.auth.utils.exceptions import (
    ExpiredPasswordResetTokenError,
    InvalidPasswordResetTokenError,
    SamePasswordError,
)
from school_management_system_lite.auth.utils.security import verify_password
from school_management_system_lite.core.security import generate_token
from school_management_system_lite.users.models.user import User
from tests.factories import make_password_reset, make_user

RESET_PASSWORD_URL = "/auth/reset-password"

VALIDATION_ERROR_CODE = "VALIDATION_ERROR"
INTERNAL_SERVER_ERROR_CODE = "INTERNAL_SERVER_ERROR"
RATE_LIMIT_EXCEEDED_ERROR_CODE = "RATE_LIMIT_EXCEEDED"
RATE_LIMIT_PER_MINUTE = 3

CURRENT_PASSWORD = "TestPassword_123!"
NEW_PASSWORD = "NewPassword_456!"

REQUIRED_FIELDS = ("reset_password_token", "new_password", "confirm_password")

INVALID_PASSWORD_CASES = [
    pytest.param({"new_password": "weak", "confirm_password": "weak"}, id="weak"),
    pytest.param({"confirm_password": "OtherPassword_789!"}, id="mismatched"),
]


async def _make_reset_token(
    test_db_session: AsyncSession, user: User, *, expires_at: datetime | None = None
) -> str:
    password_reset = await make_password_reset(test_db_session, user)
    raw_token, token_hash = generate_token()

    password_reset.password_reset_token_hash = token_hash

    if expires_at is not None:
        password_reset.password_reset_token_expires_at = expires_at

    await test_db_session.commit()

    return raw_token


def _make_request_body(token: str, *, password: str = NEW_PASSWORD) -> dict[str, str]:
    return {
        "reset_password_token": token,
        "new_password": password,
        "confirm_password": password,
    }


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


async def _raise_unexpected_error(*args: object, **kwargs: object) -> NoReturn:
    raise RuntimeError("unexpected failure")


@pytest.fixture(autouse=True)
def notification_mock(monkeypatch: pytest.MonkeyPatch) -> AsyncMock:
    mock = AsyncMock()

    monkeypatch.setattr(auth_service_public, "send_password_changed_notification", mock)

    return mock


class TestSuccessFlow:
    async def test_reset_password_valid_payload_returns_204_and_changes_password(
        self, test_db_session: AsyncSession, integration_client: AsyncClient
    ) -> None:
        user = await make_user(test_db_session)
        token = await _make_reset_token(test_db_session, user)

        response = await integration_client.post(
            RESET_PASSWORD_URL, json=_make_request_body(token)
        )

        await test_db_session.refresh(user)

        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert not response.content
        assert await verify_password(NEW_PASSWORD, user.password_hash)


class TestFailureHandling:
    async def test_reset_password_unknown_token_returns_400_with_error_code(
        self, integration_client: AsyncClient
    ) -> None:
        unknown_token, _ = generate_token()

        response = await integration_client.post(
            RESET_PASSWORD_URL, json=_make_request_body(unknown_token)
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert (
            response.json()["error_code"] == InvalidPasswordResetTokenError.error_code
        )

    async def test_reset_password_expired_token_returns_400_with_error_code(
        self, test_db_session: AsyncSession, integration_client: AsyncClient
    ) -> None:
        user = await make_user(test_db_session)
        token = await _make_reset_token(
            test_db_session, user, expires_at=datetime.now(UTC) - timedelta(minutes=1)
        )
        state_before = await _read_account_state(test_db_session, user)

        response = await integration_client.post(
            RESET_PASSWORD_URL, json=_make_request_body(token)
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert (
            response.json()["error_code"] == ExpiredPasswordResetTokenError.error_code
        )
        assert await _read_account_state(test_db_session, user) == state_before

    async def test_reset_password_same_as_current_password_returns_400_with_error_code(
        self, test_db_session: AsyncSession, integration_client: AsyncClient
    ) -> None:
        user = await make_user(test_db_session, password=CURRENT_PASSWORD)
        token = await _make_reset_token(test_db_session, user)
        state_before = await _read_account_state(test_db_session, user)

        response = await integration_client.post(
            RESET_PASSWORD_URL,
            json=_make_request_body(token, password=CURRENT_PASSWORD),
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.json()["error_code"] == SamePasswordError.error_code
        assert await _read_account_state(test_db_session, user) == state_before

    async def test_reset_password_unexpected_error_returns_500_and_changes_nothing(
        self,
        test_db_session: AsyncSession,
        server_error_client: AsyncClient,
        monkeypatch: pytest.MonkeyPatch,
        notification_mock: AsyncMock,
    ) -> None:
        user = await make_user(test_db_session)
        token = await _make_reset_token(test_db_session, user)
        state_before = await _read_account_state(test_db_session, user)
        monkeypatch.setattr(
            auth_session_repository,
            "increment_access_token_version",
            _raise_unexpected_error,
        )

        response = await server_error_client.post(
            RESET_PASSWORD_URL, json=_make_request_body(token)
        )

        assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
        assert response.json() == {
            "error_code": INTERNAL_SERVER_ERROR_CODE,
            "detail": "Internal server error",
        }
        assert await _read_account_state(test_db_session, user) == state_before
        notification_mock.assert_not_called()


class TestRequiredFields:
    @pytest.mark.parametrize("missing_field", REQUIRED_FIELDS, ids=REQUIRED_FIELDS)
    async def test_reset_password_missing_required_field_returns_422(
        self, integration_client: AsyncClient, missing_field: str
    ) -> None:
        request_body = _make_request_body("any-token")
        del request_body[missing_field]

        response = await integration_client.post(RESET_PASSWORD_URL, json=request_body)

        error_fields = [error["field"] for error in response.json()["errors"]]

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert response.json()["error_code"] == VALIDATION_ERROR_CODE
        assert f"body -> {missing_field}" in error_fields


class TestPasswordRules:
    @pytest.mark.parametrize("overrides", INVALID_PASSWORD_CASES)
    async def test_reset_password_invalid_passwords_returns_422_and_changes_nothing(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        overrides: dict[str, str],
    ) -> None:
        user = await make_user(test_db_session)
        token = await _make_reset_token(test_db_session, user)
        state_before = await _read_account_state(test_db_session, user)
        request_body = _make_request_body(token) | overrides

        response = await integration_client.post(RESET_PASSWORD_URL, json=request_body)

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert response.json()["error_code"] == VALIDATION_ERROR_CODE
        assert await _read_account_state(test_db_session, user) == state_before


class TestForbiddenFields:
    async def test_reset_password_payload_with_extra_field_returns_422_and_changes_nothing(
        self, test_db_session: AsyncSession, integration_client: AsyncClient
    ) -> None:
        user = await make_user(test_db_session)
        token = await _make_reset_token(test_db_session, user)
        state_before = await _read_account_state(test_db_session, user)
        request_body = _make_request_body(token) | {"user_id": "1"}

        response = await integration_client.post(RESET_PASSWORD_URL, json=request_body)

        error_fields = [error["field"] for error in response.json()["errors"]]

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert response.json()["error_code"] == VALIDATION_ERROR_CODE
        assert "body -> user_id" in error_fields
        assert await _read_account_state(test_db_session, user) == state_before


class TestRateLimiting:
    async def test_reset_password_fourth_request_within_minute_returns_429(
        self, integration_client: AsyncClient, limiter_on: None
    ) -> None:
        unknown_token, _ = generate_token()
        request_body = _make_request_body(unknown_token)

        allowed_statuses = [
            (
                await integration_client.post(RESET_PASSWORD_URL, json=request_body)
            ).status_code
            for _ in range(RATE_LIMIT_PER_MINUTE)
        ]

        limited_response = await integration_client.post(
            RESET_PASSWORD_URL, json=request_body
        )

        assert allowed_statuses == [status.HTTP_400_BAD_REQUEST] * RATE_LIMIT_PER_MINUTE
        assert limited_response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
        assert limited_response.json()["error_code"] == RATE_LIMIT_EXCEEDED_ERROR_CODE
