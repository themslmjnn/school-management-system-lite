import json
from unittest.mock import AsyncMock

import pytest
from pytest_mock import MockerFixture
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.core.redis.cache_keys import UsersCacheKeys
from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.schemas import (
    system_admin as user_schemas_admin,
)
from school_management_system_lite.users.services import (
    system_admin as user_service_admin,
)
from school_management_system_lite.users.utils.enums import UserRole, UserStatus
from school_management_system_lite.users.utils.exceptions import UserNotFoundError
from tests.factories import make_user

UNKNOWN_USER_ID = 999999


class TestSuccess:
    @pytest.mark.parametrize(
        "staff_status",
        [UserStatus.PENDING_ACTIVATION, UserStatus.ACTIVE, UserStatus.INACTIVE],
        ids=["pending_activation", "active", "inactive"],
    )
    @pytest.mark.parametrize(
        "role",
        [UserRole.DIRECTOR, UserRole.TEACHER],
        ids=["director", "teacher"],
    )
    async def test_get_staff_existing_staff_returns_staff_details(
        self,
        test_db_session: AsyncSession,
        role: UserRole,
        staff_status: UserStatus,
    ) -> None:
        staff = await make_user(test_db_session, role=role, status=staff_status)

        response = await user_service_admin.get_staff(test_db_session, None, staff.id)

        assert response.id == staff.id
        assert response.first_name == staff.first_name
        assert response.last_name == staff.last_name
        assert response.middle_name == staff.middle_name
        assert response.role == staff.role
        assert response.status == staff.status
        assert response.date_of_birth == staff.date_of_birth
        assert response.address == staff.address
        assert response.phone_number == staff.phone_number
        assert response.email == staff.email
        assert response.created_at == staff.created_at


class TestRolesScope:
    @pytest.mark.parametrize(
        "role",
        [UserRole.SYSTEM_ADMIN, UserRole.STUDENT],
        ids=["system_admin", "student"],
    )
    async def test_get_staff_non_staff_role_raises_user_not_found(
        self,
        test_db_session: AsyncSession,
        mock_users_set_cache_system_admin: AsyncMock,
        role: UserRole,
    ) -> None:
        non_staff_user = await make_user(test_db_session, role=role)

        with pytest.raises(UserNotFoundError):
            await user_service_admin.get_staff(test_db_session, None, non_staff_user.id)

        mock_users_set_cache_system_admin.assert_not_awaited()

    async def test_get_staff_unknown_id_raises_user_not_found(
        self,
        test_db_session: AsyncSession,
        mock_users_set_cache_system_admin: AsyncMock,
    ) -> None:
        with pytest.raises(UserNotFoundError):
            await user_service_admin.get_staff(test_db_session, None, UNKNOWN_USER_ID)

        mock_users_set_cache_system_admin.assert_not_awaited()


class TestCaching:
    async def test_get_staff_cache_miss_returns_database_data_and_caches_it(
        self,
        test_db_session: AsyncSession,
        test_redis_client: Redis | None,
        mock_users_get_cache_system_admin: AsyncMock,
        mock_users_set_cache_system_admin: AsyncMock,
        teacher: User,
    ) -> None:
        response = await user_service_admin.get_staff(
            test_db_session, test_redis_client, teacher.id
        )

        expected_key = UsersCacheKeys.detailed_staff_response_key_admin(teacher.id)

        assert response.id == teacher.id

        mock_users_get_cache_system_admin.assert_awaited_once_with(
            test_redis_client, expected_key
        )
        mock_users_set_cache_system_admin.assert_awaited_once_with(
            test_redis_client,
            expected_key,
            response.model_dump(mode="json"),
            900,
        )

    async def test_get_staff_cache_hit_returns_cached_data_without_database_lookup(
        self,
        test_db_session: AsyncSession,
        test_redis_client: Redis | None,
        mock_users_get_cache_system_admin: AsyncMock,
        mock_users_set_cache_system_admin: AsyncMock,
        mocker: MockerFixture,
        teacher: User,
    ) -> None:
        cached_response = user_schemas_admin.UserResponseDetailedAdmin.model_validate(
            teacher
        )
        mock_users_get_cache_system_admin.return_value = cached_response.model_dump(
            mode="json"
        )
        mock_get_by_id = mocker.patch(
            "school_management_system_lite.users.services.system_admin.user_base_repository.get_by_id",
            new_callable=AsyncMock,
        )

        response = await user_service_admin.get_staff(
            test_db_session, test_redis_client, teacher.id
        )

        expected_key = UsersCacheKeys.detailed_staff_response_key_admin(teacher.id)

        assert response == cached_response

        mock_users_get_cache_system_admin.assert_awaited_once_with(
            test_redis_client, expected_key
        )
        mock_get_by_id.assert_not_awaited()
        mock_users_set_cache_system_admin.assert_not_awaited()

    async def test_get_staff_entry_under_student_key_is_ignored(
        self,
        test_db_session: AsyncSession,
        test_redis_client: Redis | None,
        student: User,
    ) -> None:
        if test_redis_client is None:
            pytest.skip("Redis is not available")

        # Cached student data has no role, unlike the staff response.
        cached_student = user_schemas_admin.UserResponseDetailedAdmin.model_validate(
            student
        ).model_dump(mode="json", exclude={"role"})

        await test_redis_client.set(
            UsersCacheKeys.detailed_student_response_key_admin(student.id),
            json.dumps(cached_student),
            ex=900,
        )

        with pytest.raises(UserNotFoundError):
            await user_service_admin.get_staff(
                test_db_session, test_redis_client, student.id
            )
