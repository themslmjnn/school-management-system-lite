from datetime import datetime

import pytest
from fastapi import status
from httpx import AsyncClient
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.utils.enums import UserRole, UserStatus
from tests.factories import make_user
from tests.helpers import make_auth_header


class TestSuccess:
    @pytest.mark.parametrize(
        "role",
        [UserRole.SYSTEM_ADMIN, UserRole.DIRECTOR, UserRole.TEACHER],
        ids=["system-admin", "director", "teacher"],
    )
    async def test_get_my_profile_non_student_role_returns_own_profile(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        role: UserRole,
    ) -> None:
        user = await make_user(test_db_session, role=role)
        headers = await make_auth_header(test_db_session, user)

        response = await integration_client.get("/users/me", headers=headers)

        assert response.status_code == status.HTTP_200_OK

        profile = response.json()
        created_at = datetime.fromisoformat(profile.pop("created_at"))

        assert created_at == user.created_at
        assert profile == {
            "id": user.id,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "middle_name": user.middle_name,
            "date_of_birth": user.date_of_birth.isoformat(),
            "address": user.address,
            "phone_number": user.phone_number,
            "email": user.email,
        }


class TestAuth:
    @pytest.mark.parametrize(
        "headers",
        [{}, {"Authorization": "Bearer invalid-token"}],
        ids=["missing-token", "invalid-token"],
    )
    async def test_get_my_profile_without_valid_token_returns_401(
        self,
        integration_client: AsyncClient,
        headers: dict[str, str],
    ) -> None:
        response = await integration_client.get("/users/me", headers=headers)

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert response.json()["error_code"] == "INVALID_ACCESS_TOKEN"

    async def test_get_my_profile_inactive_user_returns_401(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
    ) -> None:
        user = await make_user(
            test_db_session, role=UserRole.TEACHER, status=UserStatus.INACTIVE
        )
        headers = await make_auth_header(test_db_session, user)

        response = await integration_client.get("/users/me", headers=headers)

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert response.json()["error_code"] == "ACCOUNT_INACTIVE"

    async def test_get_my_profile_student_returns_403(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        student: User,
    ) -> None:
        headers = await make_auth_header(test_db_session, student)

        response = await integration_client.get("/users/me", headers=headers)

        assert response.status_code == status.HTTP_403_FORBIDDEN


class TestCaching:
    async def test_get_my_profile_repeat_request_returns_cached_profile(
        self,
        test_db_session: AsyncSession,
        test_redis_client: Redis | None,
        integration_client: AsyncClient,
        teacher: User,
    ) -> None:
        if test_redis_client is None:
            pytest.skip("Redis is not running")

        headers = await make_auth_header(test_db_session, teacher)
        first_response = await integration_client.get("/users/me", headers=headers)

        # Change the database without invalidating the cache.
        teacher.first_name = "Changed-Firstname"
        
        await test_db_session.flush()

        second_response = await integration_client.get("/users/me", headers=headers)

        assert first_response.status_code == status.HTTP_200_OK
        assert second_response.status_code == status.HTTP_200_OK
        assert second_response.json() == first_response.json()