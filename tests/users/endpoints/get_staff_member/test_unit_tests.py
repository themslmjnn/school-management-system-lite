import json

import pytest
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.core.redis.cache_keys import UsersCacheKeys
from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.schemas import (
    system_admin as user_admin_schemas,
)
from school_management_system_lite.users.services import (
    system_admin as user_admin_service,
)
from school_management_system_lite.users.utils.enums import UserRole, UserStatus
from school_management_system_lite.users.utils.exceptions import UserNotFoundError
from tests.factories import make_user

UNKNOWN_USER_ID = 999999

CACHE_TTL_SECONDS = 900
CACHED_FIRST_NAME = "Cached-Firstname"

STAFF_ROLES = [UserRole.DIRECTOR, UserRole.TEACHER]
NON_STAFF_ROLES = [UserRole.SYSTEM_ADMIN, UserRole.STUDENT]

STAFF_STATUSES = [
    UserStatus.PENDING_ACTIVATION,
    UserStatus.ACTIVE,
    UserStatus.INACTIVE,
]


class TestSuccessFlow:
    @pytest.mark.parametrize(
        "staff_status",
        STAFF_STATUSES,
        ids=[staff_status.value for staff_status in STAFF_STATUSES],
    )
    @pytest.mark.parametrize(
        "role",
        STAFF_ROLES,
        ids=[role.value for role in STAFF_ROLES],
    )
    async def test_get_staff_member_existing_staff_returns_staff_details(
        self,
        test_db_session: AsyncSession,
        role: UserRole,
        staff_status: UserStatus,
    ) -> None:
        staff = await make_user(test_db_session, role=role, status=staff_status)

        response = await user_admin_service.get_staff_member(
            test_db_session, None, staff.id
        )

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
        assert "password_hash" not in response.model_dump()


class TestCaching:
    async def test_get_staff_member_cache_miss_returns_database_data_and_caches_it(
        self,
        test_db_session: AsyncSession,
        test_redis_client: Redis,
        teacher: User,
    ) -> None:
        cache_key = UsersCacheKeys.staff_detailed_response_key_admin(teacher.id)

        response = await user_admin_service.get_staff_member(
            test_db_session, test_redis_client, teacher.id
        )

        cached_payload = await test_redis_client.get(cache_key)
        cache_ttl = await test_redis_client.ttl(cache_key)

        assert response.id == teacher.id
        assert cached_payload is not None
        assert json.loads(cached_payload) == response.model_dump(mode="json")
        assert 0 < cache_ttl <= CACHE_TTL_SECONDS

    async def test_get_staff_member_cache_hit_returns_cached_data_instead_of_database_data(
        self,
        test_db_session: AsyncSession,
        test_redis_client: Redis,
        teacher: User,
    ) -> None:
        cached_payload = user_admin_schemas.UserResponseAdminDetailed.model_validate(
            teacher
        ).model_dump(mode="json")
        cached_payload["first_name"] = CACHED_FIRST_NAME

        await test_redis_client.set(
            UsersCacheKeys.staff_detailed_response_key_admin(teacher.id),
            json.dumps(cached_payload),
            ex=CACHE_TTL_SECONDS,
        )

        response = await user_admin_service.get_staff_member(
            test_db_session, test_redis_client, teacher.id
        )

        assert response == user_admin_schemas.UserResponseAdminDetailed.model_validate(
            cached_payload
        )

    async def test_get_staff_member_student_cached_under_student_key_raises_user_not_found(
        self,
        test_db_session: AsyncSession,
        test_redis_client: Redis,
        student: User,
    ) -> None:
        student_payload = user_admin_schemas.UserResponseAdminDetailed.model_validate(
            student
        ).model_dump(mode="json")

        await test_redis_client.set(
            UsersCacheKeys.student_detailed_response_key_admin(student.id),
            json.dumps(student_payload),
            ex=CACHE_TTL_SECONDS,
        )

        with pytest.raises(UserNotFoundError):
            await user_admin_service.get_staff_member(
                test_db_session, test_redis_client, student.id
            )

    async def test_get_staff_member_non_staff_target_writes_nothing_to_cache(
        self,
        test_db_session: AsyncSession,
        test_redis_client: Redis,
        student: User,
    ) -> None:
        cache_key = UsersCacheKeys.staff_detailed_response_key_admin(student.id)

        with pytest.raises(UserNotFoundError):
            await user_admin_service.get_staff_member(
                test_db_session, test_redis_client, student.id
            )

        assert await test_redis_client.exists(cache_key) == 0


class TestRolesScope:
    @pytest.mark.parametrize(
        "role",
        NON_STAFF_ROLES,
        ids=[role.value for role in NON_STAFF_ROLES],
    )
    async def test_get_staff_member_non_staff_role_raises_user_not_found(
        self,
        test_db_session: AsyncSession,
        role: UserRole,
    ) -> None:
        non_staff_user = await make_user(test_db_session, role=role)

        with pytest.raises(UserNotFoundError):
            await user_admin_service.get_staff_member(
                test_db_session, None, non_staff_user.id
            )

    async def test_get_staff_member_unknown_id_raises_user_not_found(
        self,
        test_db_session: AsyncSession,
    ) -> None:
        with pytest.raises(UserNotFoundError):
            await user_admin_service.get_staff_member(
                test_db_session, None, UNKNOWN_USER_ID
            )
