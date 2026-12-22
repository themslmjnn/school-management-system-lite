from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest
from fastapi import status
from httpx import AsyncClient
from pytest_mock import MockerFixture
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.auth.repositories import (
    activation as auth_activation_repository,
)
from school_management_system_lite.auth.utils.exceptions import (
    ExpiredActivationTokenError,
    InvalidActivationTokenError,
    UserNotPendingActivationError,
)
from school_management_system_lite.auth.utils.security import verify_password
from school_management_system_lite.core.security import generate_token
from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.repositories import (
    user as user_base_repository,
)
from school_management_system_lite.users.utils.enums import UserStatus
from tests.factories import make_activation, make_user

ACTIVATE_ACCOUNT_URL = "/auth/activate"

NEW_PASSWORD = "NewPassword_123!"

SEND_EMAIL_PATH = (
    "school_management_system_lite.auth.services.public.send_account_activated_email"
)

VALIDATION_ERROR_CODE = "VALIDATION_ERROR"
INTERNAL_SERVER_ERROR_CODE = "INTERNAL_SERVER_ERROR"
RATE_LIMIT_EXCEEDED_ERROR_CODE = "RATE_LIMIT_EXCEEDED"
RATE_LIMIT_PER_MINUTE = 3

REQUIRED_FIELDS = ("activation_token", "new_password", "confirm_password")

REJECTED_BODY_CASES = [
    pytest.param({"confirm_password": "OtherPassword_123!"}, id="mismatched_passwords"),
    pytest.param(
        {"new_password": "weak", "confirm_password": "weak"}, id="weak_password"
    ),
    pytest.param({"role": "system_admin"}, id="extra_field"),
]


@pytest.fixture
def mock_send_account_activated_email(mocker: MockerFixture) -> AsyncMock:
    return mocker.patch(SEND_EMAIL_PATH, new_callable=AsyncMock)


def _build_request_body(activation_token: str) -> dict[str, str]:
    return {
        "activation_token": activation_token,
        "new_password": NEW_PASSWORD,
        "confirm_password": NEW_PASSWORD,
    }


async def _set_activation_token(
    test_db_session: AsyncSession,
    user: User,
    *,
    expires_at: datetime | None = None,
) -> str:
    activation = await auth_activation_repository.get_by_user_id(
        test_db_session, user.id
    )

    if activation is None:
        activation = await make_activation(test_db_session, user)

    raw_token, token_hash = generate_token()
    activation.activation_token_hash = token_hash

    if expires_at is not None:
        activation.activation_token_expires_at = expires_at

    await test_db_session.commit()

    return raw_token


async def _read_activation_state(
    test_db_session: AsyncSession, user_id: int
) -> tuple[UserStatus, str | None, str | None]:
    await test_db_session.rollback()
    test_db_session.expire_all()

    user = await user_base_repository.get_by_id(test_db_session, user_id=user_id)
    activation = await auth_activation_repository.get_by_user_id(
        test_db_session, user_id
    )

    return (
        user.status,
        user.password_hash,
        activation.activation_token_hash if activation else None,
    )


def _fail_user_commit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        AsyncSession,
        "commit",
        AsyncMock(side_effect=RuntimeError("commit failure")),
    )


class TestSuccessFlow:
    async def test_activate_account_without_access_token_returns_204_and_activates_user(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        mock_send_account_activated_email: AsyncMock,
    ) -> None:
        user = await make_user(test_db_session, status=UserStatus.PENDING_ACTIVATION)
        user_id = user.id
        raw_token = await _set_activation_token(test_db_session, user)

        response = await integration_client.post(
            ACTIVATE_ACCOUNT_URL, json=_build_request_body(raw_token)
        )

        user_status, password_hash, token_hash = await _read_activation_state(
            test_db_session, user_id
        )

        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert response.content == b""
        assert user_status == UserStatus.ACTIVE
        assert password_hash is not None
        assert await verify_password(NEW_PASSWORD, password_hash)
        assert token_hash is None


class TestFailureHandling:
    async def test_activate_account_commit_failure_returns_500_and_persists_nothing(
        self,
        test_db_session: AsyncSession,
        server_error_client: AsyncClient,
        mock_send_account_activated_email: AsyncMock,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        user = await make_user(test_db_session, status=UserStatus.PENDING_ACTIVATION)
        user_id = user.id
        raw_token = await _set_activation_token(test_db_session, user)
        state_before = await _read_activation_state(test_db_session, user_id)
        _fail_user_commit(monkeypatch)

        response = await server_error_client.post(
            ACTIVATE_ACCOUNT_URL, json=_build_request_body(raw_token)
        )

        assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
        assert response.json()["error_code"] == INTERNAL_SERVER_ERROR_CODE
        assert await _read_activation_state(test_db_session, user_id) == state_before
        mock_send_account_activated_email.assert_not_called()


class TestTokenErrors:
    async def test_activate_account_unknown_token_returns_400_with_error_code(
        self, integration_client: AsyncClient
    ) -> None:
        unknown_token, _ = generate_token()

        response = await integration_client.post(
            ACTIVATE_ACCOUNT_URL, json=_build_request_body(unknown_token)
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.json()["error_code"] == InvalidActivationTokenError.error_code

    async def test_activate_account_expired_token_returns_400_with_error_code(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
    ) -> None:
        user = await make_user(test_db_session, status=UserStatus.PENDING_ACTIVATION)
        raw_token = await _set_activation_token(
            test_db_session,
            user,
            expires_at=datetime.now(UTC) - timedelta(minutes=1),
        )

        response = await integration_client.post(
            ACTIVATE_ACCOUNT_URL, json=_build_request_body(raw_token)
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.json()["error_code"] == ExpiredActivationTokenError.error_code

    async def test_activate_account_non_pending_user_returns_409_with_error_code(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
    ) -> None:
        user = await make_user(test_db_session, status=UserStatus.ACTIVE)
        raw_token = await _set_activation_token(test_db_session, user)

        response = await integration_client.post(
            ACTIVATE_ACCOUNT_URL, json=_build_request_body(raw_token)
        )

        assert response.status_code == status.HTTP_409_CONFLICT
        assert response.json()["error_code"] == UserNotPendingActivationError.error_code


class TestRequiredFields:
    @pytest.mark.parametrize("missing_field", REQUIRED_FIELDS, ids=REQUIRED_FIELDS)
    async def test_activate_account_missing_required_field_returns_422_and_changes_nothing(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        missing_field: str,
    ) -> None:
        user = await make_user(test_db_session, status=UserStatus.PENDING_ACTIVATION)
        user_id = user.id
        raw_token = await _set_activation_token(test_db_session, user)
        request_body = _build_request_body(raw_token)
        del request_body[missing_field]
        state_before = await _read_activation_state(test_db_session, user_id)

        response = await integration_client.post(
            ACTIVATE_ACCOUNT_URL, json=request_body
        )

        error_fields = [error["field"] for error in response.json()["errors"]]

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert response.json()["error_code"] == VALIDATION_ERROR_CODE
        assert f"body -> {missing_field}" in error_fields
        assert await _read_activation_state(test_db_session, user_id) == state_before


class TestRejectedBodies:
    @pytest.mark.parametrize("body_overrides", REJECTED_BODY_CASES)
    async def test_activate_account_rejected_body_returns_422_and_changes_nothing(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        body_overrides: dict[str, str],
    ) -> None:
        user = await make_user(test_db_session, status=UserStatus.PENDING_ACTIVATION)
        user_id = user.id
        raw_token = await _set_activation_token(test_db_session, user)
        request_body = _build_request_body(raw_token) | body_overrides
        state_before = await _read_activation_state(test_db_session, user_id)

        response = await integration_client.post(
            ACTIVATE_ACCOUNT_URL, json=request_body
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert response.json()["error_code"] == VALIDATION_ERROR_CODE
        assert await _read_activation_state(test_db_session, user_id) == state_before


class TestRateLimiting:
    async def test_activate_account_fourth_request_within_minute_returns_429(
        self,
        integration_client: AsyncClient,
        limiter_on: None,
    ) -> None:
        unknown_token, _ = generate_token()
        request_body = _build_request_body(unknown_token)

        allowed_statuses = [
            (
                await integration_client.post(ACTIVATE_ACCOUNT_URL, json=request_body)
            ).status_code
            for _ in range(RATE_LIMIT_PER_MINUTE)
        ]

        limited_response = await integration_client.post(
            ACTIVATE_ACCOUNT_URL, json=request_body
        )

        assert allowed_statuses == [status.HTTP_400_BAD_REQUEST] * RATE_LIMIT_PER_MINUTE
        assert limited_response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
        assert limited_response.json()["error_code"] == RATE_LIMIT_EXCEEDED_ERROR_CODE
