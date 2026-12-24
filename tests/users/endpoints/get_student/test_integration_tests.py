from datetime import datetime

import pytest
from fastapi import status
from httpx import AsyncClient
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.auth.utils import exceptions as auth_exceptions
from school_management_system_lite.core.exceptions.exceptions import AccessDeniedError
from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.utils.enums import UserRole
from school_management_system_lite.users.utils.exceptions import UserNotFoundError
from tests.factories import make_user
from tests.helpers import make_auth_header

UNKNOWN_USER_ID = 999999
MAX_USER_ID = 2147483647

CHANGED_FIRST_NAME = "Changed-Firstname"

VALIDATION_ERROR_CODE = "VALIDATION_ERROR"

RATE_LIMIT_EXCEEDED_ERROR_CODE = "RATE_LIMIT_EXCEEDED"
RATE_LIMIT_PER_MINUTE = 10

NON_STUDENT_ROLES = [UserRole.SYSTEM_ADMIN, UserRole.DIRECTOR, UserRole.TEACHER]
NON_ADMIN_ROLES = [UserRole.DIRECTOR, UserRole.TEACHER, UserRole.STUDENT]


class TestSuccessFlow:
    async def test_get_student_existing_student_returns_200_with_details(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        no_redis: None,
        system_admin: User,
        student: User,
    ) -> None:
        header = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            f"/admin/users/students/{student.id}", headers=header
        )

        assert response.status_code == status.HTTP_200_OK

        response_body = response.json()
        created_at = datetime.fromisoformat(response_body.pop("created_at"))

        assert created_at == student.created_at
        assert response_body == {
            "id": student.id,
            "first_name": student.first_name,
            "last_name": student.last_name,
            "middle_name": student.middle_name,
            "role": student.role.value,
            "status": student.status.value,
            "date_of_birth": student.date_of_birth.isoformat(),
            "address": student.address,
            "phone_number": student.phone_number,
            "email": student.email,
        }


class TestCacheHandling:
    async def test_get_student_repeated_request_returns_cached_response(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        test_redis_client: Redis,
        system_admin: User,
        student: User,
    ) -> None:
        original_first_name = student.first_name

        header = await make_auth_header(test_db_session, system_admin)

        url = f"/admin/users/students/{student.id}"

        first_response = await integration_client.get(url, headers=header)

        student.first_name = CHANGED_FIRST_NAME
        await test_db_session.flush()

        second_response = await integration_client.get(url, headers=header)

        assert first_response.status_code == status.HTTP_200_OK
        assert second_response.status_code == status.HTTP_200_OK
        assert second_response.json() == first_response.json()
        assert second_response.json()["first_name"] == original_first_name


class TestAuth:
    async def test_get_student_without_access_token_returns_401(
        self, integration_client: AsyncClient
    ) -> None:
        response = await integration_client.get(
            f"/admin/users/students/{UNKNOWN_USER_ID}"
        )

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert (
            response.json()["error_code"]
            == auth_exceptions.InvalidAccessTokenError.error_code
        )

    @pytest.mark.parametrize(
        "role",
        NON_ADMIN_ROLES,
        ids=[role.value for role in NON_ADMIN_ROLES],
    )
    async def test_get_student_non_admin_caller_returns_403(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        role: UserRole,
    ) -> None:
        caller = await make_user(test_db_session, role=role)

        header = await make_auth_header(test_db_session, caller)

        response = await integration_client.get(
            f"/admin/users/students/{UNKNOWN_USER_ID}", headers=header
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert response.json()["error_code"] == AccessDeniedError.error_code


class TestRolesScope:
    @pytest.mark.parametrize(
        "role",
        NON_STUDENT_ROLES,
        ids=[role.value for role in NON_STUDENT_ROLES],
    )
    async def test_get_student_non_student_target_returns_404(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        no_redis: None,
        system_admin: User,
        role: UserRole,
    ) -> None:
        non_student_user = await make_user(test_db_session, role=role)

        header = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            f"/admin/users/students/{non_student_user.id}", headers=header
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert response.json()["error_code"] == UserNotFoundError.error_code

    @pytest.mark.parametrize(
        "unknown_user_id",
        [UNKNOWN_USER_ID, MAX_USER_ID],
        ids=["unknown_id", "upper_id_limit"],
    )
    async def test_get_student_unknown_id_returns_404(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        no_redis: None,
        system_admin: User,
        unknown_user_id: int,
    ) -> None:
        header = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            f"/admin/users/students/{unknown_user_id}", headers=header
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert response.json()["error_code"] == UserNotFoundError.error_code


class TestPathValidation:
    @pytest.mark.parametrize(
        "invalid_user_id",
        ["0", "-1", str(MAX_USER_ID + 1), "abc"],
        ids=["zero", "negative", "above_upper_limit", "not_an_integer"],
    )
    async def test_get_student_invalid_user_id_returns_422(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        invalid_user_id: str,
    ) -> None:
        header = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            f"/admin/users/students/{invalid_user_id}", headers=header
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert response.json()["error_code"] == VALIDATION_ERROR_CODE


class TestRateLimiting:
    async def test_get_student_eleventh_request_within_minute_returns_429(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        limiter_on: None,
        no_redis: None,
        system_admin: User,
        student: User,
    ) -> None:
        header = await make_auth_header(test_db_session, system_admin)

        url = f"/admin/users/students/{student.id}"

        allowed_statuses = [
            (await integration_client.get(url, headers=header)).status_code
            for _ in range(RATE_LIMIT_PER_MINUTE)
        ]

        limited_response = await integration_client.get(url, headers=header)

        assert allowed_statuses == [status.HTTP_200_OK] * RATE_LIMIT_PER_MINUTE
        assert limited_response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
        assert limited_response.json()["error_code"] == RATE_LIMIT_EXCEEDED_ERROR_CODE
