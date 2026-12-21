from datetime import datetime

import pytest
from fastapi import status
from httpx import AsyncClient
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.auth.utils import exceptions as auth_exceptions
from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.utils.enums import UserRole, UserStatus
from tests.factories import make_user
from tests.helpers import make_auth_header

PROFILE_URL = "/users/me"

CHANGED_FIRST_NAME = "Changed-Firstname"

RATE_LIMIT_EXCEEDED_ERROR_CODE = "RATE_LIMIT_EXCEEDED"
RATE_LIMIT_PER_MINUTE = 10

ALL_ROLES = list(UserRole)


async def _use_up_rate_limit(client: AsyncClient, headers: dict[str, str]) -> list[int]:
    return [
        (await client.get(PROFILE_URL, headers=headers)).status_code
        for _ in range(RATE_LIMIT_PER_MINUTE)
    ]


class TestSuccessFlow:
    @pytest.mark.parametrize(
        "role",
        ALL_ROLES,
        ids=[role.value for role in ALL_ROLES],
    )
    async def test_get_my_profile_authenticated_user_returns_200_with_own_profile(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        no_redis: None,
        role: UserRole,
    ) -> None:
        user = await make_user(test_db_session, role=role)
        headers = await make_auth_header(test_db_session, user)

        response = await integration_client.get(PROFILE_URL, headers=headers)

        assert response.status_code == status.HTTP_200_OK

        response_body = response.json()
        created_at = datetime.fromisoformat(response_body.pop("created_at"))

        assert created_at == user.created_at
        assert response_body == {
            "first_name": user.first_name,
            "last_name": user.last_name,
            "middle_name": user.middle_name,
            "date_of_birth": user.date_of_birth.isoformat(),
            "address": user.address,
            "phone_number": user.phone_number,
            "email": user.email,
        }


class TestCaching:
    async def test_get_my_profile_repeated_request_returns_cached_response(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        test_redis_client: Redis,
        teacher: User,
    ) -> None:
        original_first_name = teacher.first_name

        headers = await make_auth_header(test_db_session, teacher)

        first_response = await integration_client.get(PROFILE_URL, headers=headers)

        teacher.first_name = CHANGED_FIRST_NAME
        await test_db_session.flush()

        second_response = await integration_client.get(PROFILE_URL, headers=headers)

        assert first_response.status_code == status.HTTP_200_OK
        assert second_response.status_code == status.HTTP_200_OK
        assert second_response.json() == first_response.json()
        assert second_response.json()["first_name"] == original_first_name


class TestAuth:
    @pytest.mark.parametrize(
        "headers",
        [{}, {"Authorization": "Bearer invalid-token"}],
        ids=["without_token", "invalid_token"],
    )
    async def test_get_my_profile_without_valid_access_token_returns_401(
        self,
        integration_client: AsyncClient,
        headers: dict[str, str],
    ) -> None:
        response = await integration_client.get(PROFILE_URL, headers=headers)

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert (
            response.json()["error_code"]
            == auth_exceptions.InvalidAccessTokenError.error_code
        )

    async def test_get_my_profile_inactive_user_returns_401(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
    ) -> None:
        user = await make_user(
            test_db_session, role=UserRole.TEACHER, status=UserStatus.INACTIVE
        )

        headers = await make_auth_header(test_db_session, user)

        response = await integration_client.get(PROFILE_URL, headers=headers)

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert (
            response.json()["error_code"]
            == auth_exceptions.UserInactiveError.error_code
        )


class TestRateLimiting:
    async def test_get_my_profile_eleventh_request_within_minute_returns_429(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        limiter_on: None,
        no_redis: None,
        teacher: User,
    ) -> None:
        headers = await make_auth_header(test_db_session, teacher)

        allowed_statuses = await _use_up_rate_limit(integration_client, headers)

        limited_response = await integration_client.get(PROFILE_URL, headers=headers)

        assert allowed_statuses == [status.HTTP_200_OK] * RATE_LIMIT_PER_MINUTE
        assert limited_response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
        assert limited_response.json()["error_code"] == RATE_LIMIT_EXCEEDED_ERROR_CODE

    async def test_get_my_profile_other_user_after_limit_reached_returns_200(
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

        limited_response = await integration_client.get(
            PROFILE_URL, headers=teacher_headers
        )

        other_response = await integration_client.get(
            PROFILE_URL, headers=director_headers
        )

        assert limited_response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
        assert limited_response.json()["error_code"] == RATE_LIMIT_EXCEEDED_ERROR_CODE
        assert other_response.status_code == status.HTTP_200_OK
