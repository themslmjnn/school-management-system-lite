import asyncio
from unittest.mock import AsyncMock

import pytest
from fastapi import status
from httpx import AsyncClient
from pytest_mock import MockerFixture
from redis.asyncio import Redis
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.auth.utils import exceptions as auth_exceptions
from school_management_system_lite.core.config import get_settings
from school_management_system_lite.core.exceptions.exceptions import AccessDeniedError
from school_management_system_lite.core.redis.cache_keys import UserCacheKeys
from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.utils import exceptions as user_exceptions
from school_management_system_lite.users.utils.enums import UserRole, UserStatus
from tests.factories import make_user
from tests.helpers import make_auth_header

UNKNOWN_USER_ID = 999999
MAX_USER_ID = 2147483647

VALIDATION_ERROR_CODE = "VALIDATION_ERROR"
INTERNAL_SERVER_ERROR_CODE = "INTERNAL_SERVER_ERROR"

RATE_LIMIT_PER_MINUTE = 5
RATE_LIMIT_EXCEEDED_ERROR_CODE = "RATE_LIMIT_EXCEEDED"

REACTIVATABLE_ROLES = (UserRole.DIRECTOR, UserRole.TEACHER, UserRole.STUDENT)
NON_ADMIN_ROLES = (UserRole.DIRECTOR, UserRole.TEACHER, UserRole.STUDENT)

INELIGIBLE_STATUSES = [
    pytest.param(
        UserStatus.ACTIVE,
        user_exceptions.AccountAlreadyActiveError.error_code,
        id="active",
    ),
    pytest.param(
        UserStatus.PENDING_ACTIVATION,
        user_exceptions.AccountPendingActivationError.error_code,
        id="pending_activation",
    ),
]


def _reactivate_url(user_id: int | str) -> str:
    return f"/admin/users/{user_id}/account/reactivate"


def _reactivation_cache_keys(user_id: int) -> tuple[str, ...]:
    return (
        UserCacheKeys.student_detailed_response_key_admin(user_id),
        UserCacheKeys.staff_detailed_response_key_admin(user_id),
    )


async def _seed_cache(redis_client: Redis, cache_keys: tuple[str, ...]) -> None:
    for cache_key in cache_keys:
        await redis_client.set(cache_key, "cached")


def _fail_user_commit(mocker: MockerFixture) -> None:
    original_commit = AsyncSession.commit

    async def _commit(session: AsyncSession) -> None:
        if any(isinstance(instance, User) for instance in session.dirty):
            raise SQLAlchemyError("Commit failed")

        await original_commit(session)

    mocker.patch.object(AsyncSession, "commit", _commit)


class TestSuccessFlow:
    @pytest.mark.parametrize(
        "target_role",
        REACTIVATABLE_ROLES,
        ids=[role.value for role in REACTIVATABLE_ROLES],
    )
    async def test_reactivate_account_of_eligible_user_returns_204_and_saves_changes(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        no_redis: None,
        mock_send_admin_account_reactivation_email: AsyncMock,
        system_admin: User,
        target_role: UserRole,
    ) -> None:
        target_user = await make_user(
            test_db_session, role=target_role, status=UserStatus.INACTIVE
        )

        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.patch(
            _reactivate_url(target_user.id), headers=headers
        )
        await asyncio.sleep(0)

        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert response.content == b""

        await test_db_session.refresh(target_user)

        mock_send_admin_account_reactivation_email.assert_awaited_once_with(
            target_user.email, get_settings()
        )


class TestCacheHandling:
    async def test_reactivate_account_of_inactive_user_removes_cached_keys(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        test_redis_client: Redis,
        mock_send_admin_account_reactivation_email: AsyncMock,
        system_admin: User,
    ) -> None:
        target_user = await make_user(
            test_db_session,
            role=UserRole.TEACHER,
            status=UserStatus.INACTIVE,
        )
        cache_keys = _reactivation_cache_keys(target_user.id)

        await _seed_cache(test_redis_client, cache_keys)

        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.patch(
            _reactivate_url(target_user.id), headers=headers
        )

        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert await test_redis_client.exists(*cache_keys) == 0


class TestAuth:
    async def test_reactivate_account_without_token_returns_401(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        no_redis: None,
    ) -> None:
        target_user = await make_user(
            test_db_session,
            role=UserRole.TEACHER,
            status=UserStatus.INACTIVE,
        )

        response = await integration_client.patch(_reactivate_url(target_user.id))

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert (
            response.json()["error_code"]
            == auth_exceptions.InvalidAccessTokenError.error_code
        )

        await test_db_session.refresh(target_user)

        assert target_user.status == UserStatus.INACTIVE

    @pytest.mark.parametrize(
        "caller_role",
        NON_ADMIN_ROLES,
        ids=[role.value for role in NON_ADMIN_ROLES],
    )
    async def test_reactivate_account_by_non_admin_returns_403(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        no_redis: None,
        caller_role: UserRole,
    ) -> None:
        caller = await make_user(test_db_session, role=caller_role)
        target_user = await make_user(
            test_db_session,
            role=UserRole.TEACHER,
            status=UserStatus.INACTIVE,
        )
        headers = await make_auth_header(test_db_session, caller)

        response = await integration_client.patch(
            _reactivate_url(target_user.id), headers=headers
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert response.json()["error_code"] == AccessDeniedError.error_code

        await test_db_session.refresh(target_user)

        assert target_user.status == UserStatus.INACTIVE


class TestUnexpectedFailureHandling:
    async def test_reactivate_account_with_failed_commit_returns_500_and_changes_nothing(
        self,
        test_db_session: AsyncSession,
        server_error_client: AsyncClient,
        no_redis: None,
        mocker: MockerFixture,
        mock_send_admin_account_reactivation_email: AsyncMock,
        system_admin: User,
    ) -> None:
        target_user = await make_user(
            test_db_session,
            role=UserRole.TEACHER,
            status=UserStatus.INACTIVE,
        )
        headers = await make_auth_header(test_db_session, system_admin)

        await test_db_session.commit()

        _fail_user_commit(mocker)

        response = await server_error_client.patch(
            _reactivate_url(target_user.id), headers=headers
        )

        assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
        assert response.json()["error_code"] == INTERNAL_SERVER_ERROR_CODE

        await test_db_session.refresh(target_user)

        assert target_user.status == UserStatus.INACTIVE
        mock_send_admin_account_reactivation_email.assert_not_called()


class TestEligibleUsers:
    @pytest.mark.parametrize(
        "unknown_user_id",
        [UNKNOWN_USER_ID, MAX_USER_ID],
        ids=["unknown_id", "upper_id_limit"],
    )
    async def test_reactivate_account_of_unknown_user_returns_404(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        no_redis: None,
        system_admin: User,
        unknown_user_id: int,
    ) -> None:
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.patch(
            _reactivate_url(unknown_user_id), headers=headers
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert (
            response.json()["error_code"]
            == user_exceptions.UserNotFoundError.error_code
        )

    async def test_reactivate_account_of_own_admin_returns_404(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        no_redis: None,
        system_admin: User,
    ) -> None:
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.patch(
            _reactivate_url(system_admin.id), headers=headers
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert (
            response.json()["error_code"]
            == user_exceptions.UserNotFoundError.error_code
        )

    async def test_reactivate_account_of_another_admin_returns_404(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        no_redis: None,
        system_admin: User,
    ) -> None:
        other_admin = await make_user(
            test_db_session,
            role=UserRole.SYSTEM_ADMIN,
            status=UserStatus.INACTIVE,
        )

        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.patch(
            _reactivate_url(other_admin.id), headers=headers
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert (
            response.json()["error_code"]
            == user_exceptions.UserNotFoundError.error_code
        )

        await test_db_session.refresh(other_admin)

        assert other_admin.status == UserStatus.INACTIVE


class TestEligibleStatuses:
    @pytest.mark.parametrize(
        ("target_status", "expected_error_code"), INELIGIBLE_STATUSES
    )
    async def test_reactivate_account_of_ineligible_user_returns_409(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        no_redis: None,
        mock_send_admin_account_reactivation_email: AsyncMock,
        system_admin: User,
        target_status: UserStatus,
        expected_error_code: str,
    ) -> None:
        target_user = await make_user(test_db_session, status=target_status)

        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.patch(
            _reactivate_url(target_user.id), headers=headers
        )

        assert response.status_code == status.HTTP_409_CONFLICT
        assert response.json()["error_code"] == expected_error_code

        await test_db_session.refresh(target_user)

        assert target_user.status == target_status
        mock_send_admin_account_reactivation_email.assert_not_called()


class TestPathValidation:
    @pytest.mark.parametrize(
        "invalid_user_id",
        ["0", "-1", str(MAX_USER_ID + 1), "abc"],
        ids=["zero", "negative", "above_upper_limit", "not_an_integer"],
    )
    async def test_reactivate_account_with_invalid_user_id_returns_422(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        no_redis: None,
        system_admin: User,
        invalid_user_id: str,
    ) -> None:
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.patch(
            _reactivate_url(invalid_user_id), headers=headers
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

        response_body = response.json()

        assert response_body["error_code"] == VALIDATION_ERROR_CODE
        assert response_body["errors"][0]["field"] == "path -> user_id"


class TestRateLimiting:
    async def test_reactivate_account_sixth_request_within_minute_returns_429(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        limiter_on: None,
        no_redis: None,
        mock_send_admin_account_reactivation_email: AsyncMock,
        system_admin: User,
    ) -> None:
        target_users = [
            await make_user(
                test_db_session, role=UserRole.TEACHER, status=UserStatus.INACTIVE
            )
            for _ in range(RATE_LIMIT_PER_MINUTE + 1)
        ]
        headers = await make_auth_header(test_db_session, system_admin)

        responses = [
            await integration_client.patch(
                _reactivate_url(target_user.id), headers=headers
            )
            for target_user in target_users
        ]

        allowed_statuses = [response.status_code for response in responses[:-1]]
        limited_response = responses[-1]

        assert allowed_statuses == [status.HTTP_204_NO_CONTENT] * RATE_LIMIT_PER_MINUTE
        assert limited_response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
        assert limited_response.json()["error_code"] == RATE_LIMIT_EXCEEDED_ERROR_CODE

        await test_db_session.refresh(target_users[-1])

        assert target_users[-1].status == UserStatus.INACTIVE
