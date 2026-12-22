from typing import NoReturn

import pytest
from fastapi import status
from httpx import AsyncClient, Response
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.auth.models.password_reset import UserPasswordReset
from school_management_system_lite.auth.repositories import (
    password_reset as auth_password_reset_repository,
)
from school_management_system_lite.auth.schemas.public import ForgotPassword
from school_management_system_lite.auth.services import public as auth_service_public
from school_management_system_lite.core.database.base import Base
from school_management_system_lite.core.utils.enums import OrderBy
from school_management_system_lite.emails import repository as email_repository
from school_management_system_lite.emails.models import Email
from school_management_system_lite.emails.utils.enums import EmailType
from school_management_system_lite.users.utils.enums import UserStatus
from tests.factories import make_user

FORGOT_PASSWORD_URL = "/auth/forgot-password"

VALIDATION_ERROR_CODE = "VALIDATION_ERROR"
INTERNAL_SERVER_ERROR_CODE = "INTERNAL_SERVER_ERROR"

RATE_LIMIT_EXCEEDED_ERROR_CODE = "RATE_LIMIT_EXCEEDED"
RATE_LIMIT_PER_MINUTE = 5

CREATED_MODELS = (UserPasswordReset, Email)

EXISTING_EMAIL = "existing_user@example.com"
UNKNOWN_EMAIL = "unknown_user@example.com"

INVALID_PAYLOAD_CASES = [
    pytest.param({}, "email", id="missing_email"),
    pytest.param({"email": None}, "email", id="null_email"),
    pytest.param({"email": 123}, "email", id="non_string_email"),
    pytest.param(
        {"email": EXISTING_EMAIL, "role": "system_admin"}, "role", id="extra_field"
    ),
]


async def _count_rows(test_db_session: AsyncSession, model: type[Base]) -> int:
    return await test_db_session.scalar(select(func.count()).select_from(model)) or 0


async def _post_forgot_password(client: AsyncClient, email: str) -> Response:
    payload = ForgotPassword(email=email)

    return await client.post(FORGOT_PASSWORD_URL, json=payload.model_dump(mode="json"))


def _raise_email_build_failure(*args: object, **kwargs: object) -> NoReturn:
    raise RuntimeError("email build failure")


class TestSuccessFlow:
    async def test_forgot_password_existing_email_returns_202_and_queues_reset(
        self, test_db_session: AsyncSession, integration_client: AsyncClient
    ) -> None:
        user = await make_user(test_db_session)

        response = await _post_forgot_password(integration_client, user.email)

        reset_row = await auth_password_reset_repository.get_by_user_id(
            test_db_session, user.id
        )
        email_rows = await email_repository.get_by_recipient_email(
            test_db_session, user.email, order_by=OrderBy.DESC
        )

        assert response.status_code == status.HTTP_202_ACCEPTED
        assert response.json() is None

        assert reset_row is not None
        assert len(email_rows) == 1
        assert email_rows[0].email_type == EmailType.FORGOT_PASSWORD_REQUEST


class TestNonDisclosure:
    async def test_forgot_password_unknown_email_returns_202_and_creates_nothing(
        self, test_db_session: AsyncSession, integration_client: AsyncClient
    ) -> None:
        row_counts_before = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        response = await _post_forgot_password(integration_client, UNKNOWN_EMAIL)

        row_counts_after = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        assert response.status_code == status.HTTP_202_ACCEPTED
        assert response.json() is None

        assert row_counts_after == row_counts_before

    async def test_forgot_password_pending_activation_user_returns_202_and_creates_nothing(
        self, test_db_session: AsyncSession, integration_client: AsyncClient
    ) -> None:
        user = await make_user(test_db_session, status=UserStatus.PENDING_ACTIVATION)

        row_counts_before = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        response = await _post_forgot_password(integration_client, user.email)

        row_counts_after = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        assert response.status_code == status.HTTP_202_ACCEPTED
        assert response.json() is None

        assert row_counts_after == row_counts_before


class TestValidation:
    @pytest.mark.parametrize(["request_body", "invalid_field"], INVALID_PAYLOAD_CASES)
    async def test_forgot_password_invalid_payload_returns_422_and_creates_nothing(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        request_body: dict[str, object],
        invalid_field: str,
    ) -> None:
        await make_user(test_db_session, email=EXISTING_EMAIL)

        row_counts_before = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        response = await integration_client.post(FORGOT_PASSWORD_URL, json=request_body)

        row_counts_after = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        error_fields = [error["field"] for error in response.json()["errors"]]

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert response.json()["error_code"] == VALIDATION_ERROR_CODE

        assert f"body -> {invalid_field}" in error_fields

        assert row_counts_after == row_counts_before


class TestFailureHandling:
    async def test_forgot_password_email_build_failure_returns_500_and_persists_nothing(
        self,
        test_db_session: AsyncSession,
        server_error_client: AsyncClient,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setattr(
            auth_service_public,
            "build_forgot_password_email",
            _raise_email_build_failure,
        )

        user = await make_user(test_db_session)

        row_counts_before = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        response = await _post_forgot_password(server_error_client, user.email)

        row_counts_after = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
        assert response.json() == {
            "error_code": INTERNAL_SERVER_ERROR_CODE,
            "detail": "Internal server error",
        }

        assert row_counts_after == row_counts_before


class TestRateLimiting:
    async def test_forgot_password_sixth_request_within_minute_returns_429(
        self, integration_client: AsyncClient, limiter_on: None
    ) -> None:
        allowed_statuses = [
            (await _post_forgot_password(integration_client, UNKNOWN_EMAIL)).status_code
            for _ in range(RATE_LIMIT_PER_MINUTE)
        ]

        limited_response = await _post_forgot_password(
            integration_client, UNKNOWN_EMAIL
        )

        assert allowed_statuses == [status.HTTP_202_ACCEPTED] * RATE_LIMIT_PER_MINUTE
        assert limited_response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
        assert limited_response.json()["error_code"] == RATE_LIMIT_EXCEEDED_ERROR_CODE
