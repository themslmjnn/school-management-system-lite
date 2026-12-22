from collections.abc import Sequence

import pytest
from fastapi import status
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.auth.models.password_reset import UserPasswordReset
from school_management_system_lite.auth.repositories import (
    password_reset as auth_password_reset_repository,
)
from school_management_system_lite.auth.utils.exceptions import (
    InvalidAccessTokenError,
)
from school_management_system_lite.core.database.base import Base
from school_management_system_lite.core.exceptions.exceptions import AccessDeniedError
from school_management_system_lite.core.utils.enums import OrderBy
from school_management_system_lite.emails import repository as email_repository
from school_management_system_lite.emails.models import Email
from school_management_system_lite.emails.utils.enums import EmailStatus, EmailType
from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.utils.enums import UserRole, UserStatus
from school_management_system_lite.users.utils.exceptions import (
    UserNotFoundError,
    UserPendingActivationError,
)
from tests.factories import make_user
from tests.helpers import make_auth_header

PASSWORD_RESET_URL = "/admin/users/{user_id}/password-reset"

VALIDATION_ERROR_CODE = "VALIDATION_ERROR"

RATE_LIMIT_EXCEEDED_ERROR_CODE = "RATE_LIMIT_EXCEEDED"
RATE_LIMIT_PER_MINUTE = 5

NON_ADMIN_ROLES = (UserRole.DIRECTOR, UserRole.TEACHER, UserRole.STUDENT)

CREATED_MODELS = (UserPasswordReset, Email)

INVALID_AUTH_HEADER_CASES = [
    pytest.param({}, id="without_token"),
    pytest.param({"Authorization": "Bearer not-a-valid-token"}, id="malformed_token"),
]

UNKNOWN_USER_ID_CASES = [
    pytest.param(999_999, id="unknown_id"),
    pytest.param(2147483647, id="upper_limit_id"),
]

INVALID_USER_ID_CASES = [
    pytest.param(0, id="zero"),
    pytest.param(-1, id="negative"),
    pytest.param(2147483648, id="above_upper_limit"),
    pytest.param("abc", id="non_integer"),
]


async def _count_rows(test_db_session: AsyncSession, model: type[Base]) -> int:
    return await test_db_session.scalar(select(func.count()).select_from(model)) or 0


async def _get_queued_reset_emails(
    test_db_session: AsyncSession, recipient_email: str
) -> Sequence[Email]:
    return await email_repository.get_by_recipient_email(
        test_db_session,
        recipient_email,
        email_type=frozenset({EmailType.ADMIN_PASSWORD_RESET}),
        status=EmailStatus.PENDING,
        order_by=OrderBy.DESC,
    )


class TestSuccessFlow:
    async def test_create_password_reset_request_valid_user_returns_202_and_queues_request(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
    ) -> None:
        target_user = await make_user(test_db_session, role=UserRole.TEACHER)
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.post(
            PASSWORD_RESET_URL.format(user_id=target_user.id), headers=headers
        )

        password_reset = await auth_password_reset_repository.get_by_user_id(
            test_db_session, target_user.id
        )
        queued_emails = await _get_queued_reset_emails(
            test_db_session, target_user.email
        )

        assert response.status_code == status.HTTP_202_ACCEPTED
        assert response.json() is None
        assert password_reset is not None
        assert len(queued_emails) == 1
        assert queued_emails[0].triggered_by == system_admin.id


class TestAuth:
    @pytest.mark.parametrize("headers", INVALID_AUTH_HEADER_CASES)
    async def test_create_password_reset_request_invalid_authentication_returns_401(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        headers: dict[str, str],
    ) -> None:
        target_user = await make_user(test_db_session, role=UserRole.TEACHER)
        row_counts_before = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        response = await integration_client.post(
            PASSWORD_RESET_URL.format(user_id=target_user.id), headers=headers
        )

        row_counts_after = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert response.json()["error_code"] == InvalidAccessTokenError.error_code
        assert row_counts_after == row_counts_before

    @pytest.mark.parametrize(
        "role", NON_ADMIN_ROLES, ids=[role.name.lower() for role in NON_ADMIN_ROLES]
    )
    async def test_create_password_reset_request_non_system_admin_role_returns_403(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        role: UserRole,
    ) -> None:
        non_admin_user = await make_user(test_db_session, role=role)
        target_user = await make_user(test_db_session, role=UserRole.TEACHER)
        headers = await make_auth_header(test_db_session, non_admin_user)
        row_counts_before = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        response = await integration_client.post(
            PASSWORD_RESET_URL.format(user_id=target_user.id), headers=headers
        )

        row_counts_after = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert response.json()["error_code"] == AccessDeniedError.error_code
        assert row_counts_after == row_counts_before


class TestUserRestrictions:
    @pytest.mark.parametrize("unknown_user_id", UNKNOWN_USER_ID_CASES)
    async def test_create_password_reset_request_unknown_user_returns_404(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        unknown_user_id: int,
    ) -> None:
        headers = await make_auth_header(test_db_session, system_admin)
        row_counts_before = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        response = await integration_client.post(
            PASSWORD_RESET_URL.format(user_id=unknown_user_id), headers=headers
        )

        row_counts_after = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert response.json()["error_code"] == UserNotFoundError.error_code
        assert row_counts_after == row_counts_before

    async def test_create_password_reset_request_system_admin_target_returns_404(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
    ) -> None:
        target_admin = await make_user(test_db_session, role=UserRole.SYSTEM_ADMIN)
        headers = await make_auth_header(test_db_session, system_admin)
        row_counts_before = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        response = await integration_client.post(
            PASSWORD_RESET_URL.format(user_id=target_admin.id), headers=headers
        )

        row_counts_after = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert response.json()["error_code"] == UserNotFoundError.error_code
        assert row_counts_after == row_counts_before

    async def test_create_password_reset_request_pending_activation_user_returns_409(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
    ) -> None:
        pending_user = await make_user(
            test_db_session,
            role=UserRole.TEACHER,
            status=UserStatus.PENDING_ACTIVATION,
        )
        headers = await make_auth_header(test_db_session, system_admin)
        row_counts_before = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        response = await integration_client.post(
            PASSWORD_RESET_URL.format(user_id=pending_user.id), headers=headers
        )

        row_counts_after = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        assert response.status_code == status.HTTP_409_CONFLICT
        assert response.json()["error_code"] == UserPendingActivationError.error_code
        assert row_counts_after == row_counts_before


class TestPathValidation:
    @pytest.mark.parametrize("invalid_user_id", INVALID_USER_ID_CASES)
    async def test_create_password_reset_request_invalid_user_id_returns_422(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        invalid_user_id: int | str,
    ) -> None:
        headers = await make_auth_header(test_db_session, system_admin)
        row_counts_before = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        response = await integration_client.post(
            PASSWORD_RESET_URL.format(user_id=invalid_user_id), headers=headers
        )

        row_counts_after = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert response.json()["error_code"] == VALIDATION_ERROR_CODE
        assert row_counts_after == row_counts_before


class TestRateLimiting:
    async def test_create_password_reset_request_sixth_request_within_minute_returns_429(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        limiter_on: None,
    ) -> None:
        target_user = await make_user(test_db_session, role=UserRole.TEACHER)
        headers = await make_auth_header(test_db_session, system_admin)
        url = PASSWORD_RESET_URL.format(user_id=target_user.id)

        allowed_statuses = [
            (await integration_client.post(url, headers=headers)).status_code
            for _ in range(RATE_LIMIT_PER_MINUTE)
        ]
        limited_response = await integration_client.post(url, headers=headers)

        assert allowed_statuses == [status.HTTP_202_ACCEPTED] * RATE_LIMIT_PER_MINUTE
        assert limited_response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
        assert limited_response.json()["error_code"] == RATE_LIMIT_EXCEEDED_ERROR_CODE
