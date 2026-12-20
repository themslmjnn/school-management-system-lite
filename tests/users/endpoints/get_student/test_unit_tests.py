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

NON_STUDENT_ROLES = [UserRole.SYSTEM_ADMIN, UserRole.DIRECTOR, UserRole.TEACHER]

STUDENT_STATUSES = [
    UserStatus.PENDING_ACTIVATION,
    UserStatus.ACTIVE,
    UserStatus.INACTIVE,
    UserStatus.EXPELLED,
    UserStatus.WITHDRAWN,
    UserStatus.GRADUATED,
]


class TestSuccessFlow:
    @pytest.mark.parametrize(
        "student_status",
        STUDENT_STATUSES,
        ids=[student_status.value for student_status in STUDENT_STATUSES],
    )
    async def test_get_student_existing_student_returns_student_details(
        self,
        test_db_session: AsyncSession,
        student_status: UserStatus,
    ) -> None:
        student = await make_user(
            test_db_session, role=UserRole.STUDENT, status=student_status
        )

        response = await user_admin_service.get_student(
            test_db_session, None, student.id
        )

        assert response.id == student.id
        assert response.first_name == student.first_name
        assert response.last_name == student.last_name
        assert response.middle_name == student.middle_name
        assert response.role == student.role
        assert response.status == student.status
        assert response.date_of_birth == student.date_of_birth
        assert response.address == student.address
        assert response.phone_number == student.phone_number
        assert response.email == student.email
        assert response.created_at == student.created_at
        assert "password_hash" not in response.model_dump()


class TestCaching:
    async def test_get_student_cache_miss_returns_database_data_and_caches_it(
        self,
        test_db_session: AsyncSession,
        test_redis_client: Redis,
        student: User,
    ) -> None:
        cache_key = UsersCacheKeys.student_detailed_response_key_admin(student.id)

        response = await user_admin_service.get_student(
            test_db_session, test_redis_client, student.id
        )

        cached_payload = await test_redis_client.get(cache_key)
        cache_ttl = await test_redis_client.ttl(cache_key)

        assert response.id == student.id
        assert cached_payload is not None
        assert json.loads(cached_payload) == response.model_dump(mode="json")
        assert 0 < cache_ttl <= CACHE_TTL_SECONDS

    async def test_get_student_cache_hit_returns_cached_data_instead_of_database_data(
        self,
        test_db_session: AsyncSession,
        test_redis_client: Redis,
        student: User,
    ) -> None:
        cached_payload = user_admin_schemas.UserResponseAdminDetailed.model_validate(
            student
        ).model_dump(mode="json")
        cached_payload["first_name"] = CACHED_FIRST_NAME

        await test_redis_client.set(
            UsersCacheKeys.student_detailed_response_key_admin(student.id),
            json.dumps(cached_payload),
            ex=CACHE_TTL_SECONDS,
        )

        response = await user_admin_service.get_student(
            test_db_session, test_redis_client, student.id
        )

        assert response == user_admin_schemas.UserResponseAdminDetailed.model_validate(
            cached_payload
        )

    async def test_get_student_staff_cached_under_staff_key_raises_user_not_found(
        self,
        test_db_session: AsyncSession,
        test_redis_client: Redis,
        teacher: User,
    ) -> None:
        teacher_payload = user_admin_schemas.UserResponseAdminDetailed.model_validate(
            teacher
        ).model_dump(mode="json")

        await test_redis_client.set(
            UsersCacheKeys.staff_detailed_response_key_admin(teacher.id),
            json.dumps(teacher_payload),
            ex=CACHE_TTL_SECONDS,
        )

        with pytest.raises(UserNotFoundError):
            await user_admin_service.get_student(
                test_db_session, test_redis_client, teacher.id
            )

    async def test_get_student_non_student_target_writes_nothing_to_cache(
        self,
        test_db_session: AsyncSession,
        test_redis_client: Redis,
        teacher: User,
    ) -> None:
        cache_key = UsersCacheKeys.student_detailed_response_key_admin(teacher.id)

        with pytest.raises(UserNotFoundError):
            await user_admin_service.get_student(
                test_db_session, test_redis_client, teacher.id
            )

        assert await test_redis_client.exists(cache_key) == 0


class TestRolesScope:
    @pytest.mark.parametrize(
        "role",
        NON_STUDENT_ROLES,
        ids=[role.value for role in NON_STUDENT_ROLES],
    )
    async def test_get_student_non_student_role_raises_user_not_found(
        self,
        test_db_session: AsyncSession,
        role: UserRole,
    ) -> None:
        non_student_user = await make_user(test_db_session, role=role)

        with pytest.raises(UserNotFoundError):
            await user_admin_service.get_student(
                test_db_session, None, non_student_user.id
            )

    async def test_get_student_unknown_id_raises_user_not_found(
        self,
        test_db_session: AsyncSession,
    ) -> None:
        with pytest.raises(UserNotFoundError):
            await user_admin_service.get_student(test_db_session, None, UNKNOWN_USER_ID)
