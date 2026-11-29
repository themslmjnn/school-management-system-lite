from datetime import datetime

import pytest
from fastapi import status
from httpx import AsyncClient
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.utils.enums import UserRole
from tests.factories import make_user
from tests.helpers import make_auth_header


class TestSuccess:
    @pytest.mark.parametrize(
        "role",
        [UserRole.DIRECTOR, UserRole.TEACHER],
        ids=["director", "teacher"],
    )
    async def test_get_staff_existing_staff_returns_200_with_details(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        role: UserRole,
    ) -> None:
        staff = await make_user(test_db_session, role=role)
        header = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            f"/admin/users/staff/{staff.id}", headers=header
        )

        assert response.status_code == status.HTTP_200_OK

        response_body = response.json()
        created_at = datetime.fromisoformat(response_body.pop("created_at"))

        assert created_at == staff.created_at
        # Exact equality also catches leaked fields such as password_hash.
        assert response_body == {
            "id": staff.id,
            "first_name": staff.first_name,
            "last_name": staff.last_name,
            "middle_name": staff.middle_name,
            "role": staff.role.value,
            "status": staff.status.value,
            "date_of_birth": staff.date_of_birth.isoformat(),
            "address": staff.address,
            "phone_number": staff.phone_number,
            "email": staff.email,
        }


class TestAuth:
    async def test_get_staff_unauthenticated_request_returns_401(
        self, integration_client: AsyncClient
    ) -> None:
        response = await integration_client.get("/admin/users/staff/9999999")

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    @pytest.mark.parametrize(
        "role",
        [UserRole.DIRECTOR, UserRole.TEACHER, UserRole.STUDENT],
        ids=["director", "teacher", "student"],
    )
    async def test_get_staff_non_admin_caller_returns_403(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        role: UserRole,
    ) -> None:
        caller = await make_user(test_db_session, role=role)
        header = await make_auth_header(test_db_session, caller)

        response = await integration_client.get(
            "/admin/users/staff/9999999", headers=header
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN


class TestRolesScope:
    @pytest.mark.parametrize(
        "role",
        [UserRole.SYSTEM_ADMIN, UserRole.STUDENT],
        ids=["system_admin", "student"],
    )
    async def test_get_staff_non_staff_target_returns_404(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        role: UserRole,
    ) -> None:
        non_staff_user = await make_user(test_db_session, role=role)
        header = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            f"/admin/users/staff/{non_staff_user.id}", headers=header
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert response.json()["error_code"] == "USER_NOT_FOUND"

    @pytest.mark.parametrize(
        "unknown_user_id",
        [999999, 2147483647],
        ids=["unknown_id", "upper_id_limit"],
    )
    async def test_get_staff_unknown_id_returns_404(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        unknown_user_id: int,
    ) -> None:
        header = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            f"/admin/users/staff/{unknown_user_id}", headers=header
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert response.json()["error_code"] == "USER_NOT_FOUND"


class TestPathValidation:
    @pytest.mark.parametrize(
        "invalid_user_id",
        ["0", "-1", "2147483648", "abc"],
        ids=["zero", "negative", "above_upper_limit", "not_an_integer"],
    )
    async def test_get_staff_invalid_user_id_returns_422(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        invalid_user_id: str,
    ) -> None:
        header = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            f"/admin/users/staff/{invalid_user_id}", headers=header
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


class TestCaching:
    async def test_get_staff_repeated_request_returns_cached_response(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        test_redis_client: Redis | None,
        system_admin: User,
        teacher: User,
    ) -> None:
        if test_redis_client is None:
            pytest.skip("Redis is not available")

        header = await make_auth_header(test_db_session, system_admin)
        url = f"/admin/users/staff/{teacher.id}"

        first_response = await integration_client.get(url, headers=header)

        teacher.first_name = "Changed-Firstname"
        await test_db_session.flush()

        second_response = await integration_client.get(url, headers=header)

        assert first_response.status_code == status.HTTP_200_OK
        assert second_response.status_code == status.HTTP_200_OK
        assert second_response.json() == first_response.json()
