from unittest.mock import AsyncMock

import pytest
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.core.redis.cache_keys import UsersCacheKeys
from school_management_system_lite.users.schemas import (
    shared as user_schemas_shared,
)
from school_management_system_lite.users.services import (
    shared as user_service_shared,
)
from school_management_system_lite.users.utils.enums import UserRole
from school_management_system_lite.users.utils.exceptions import UserNotFoundError
from tests.factories import make_user


@pytest.fixture
def redis_stand_in() -> AsyncMock:
    return AsyncMock(spec=Redis)


class TestSuccess:
    @pytest.mark.parametrize(
        "role",
        [UserRole.SYSTEM_ADMIN, UserRole.DIRECTOR, UserRole.TEACHER],
        ids=["system-admin", "director", "teacher"],
    )
    async def test_get_my_profile_non_student_role_returns_own_profile(
        self, test_db_session: AsyncSession, role: UserRole
    ) -> None:
        user = await make_user(test_db_session, role=role)

        response = await user_service_shared.get_my_profile(
            test_db_session, None, user.id
        )

        assert response.id == user.id
        assert response.first_name == user.first_name
        assert response.last_name == user.last_name
        assert response.middle_name == user.middle_name
        assert response.date_of_birth == user.date_of_birth
        assert response.address == user.address
        assert response.phone_number == user.phone_number
        assert response.email == user.email
        assert response.created_at == user.created_at


class TestRejectedRequests:
    async def test_get_my_profile_student_raises_user_not_found(
        self,
        test_db_session: AsyncSession,
        mock_users_set_cache_shared: AsyncMock,
    ) -> None:
        student = await make_user(test_db_session, role=UserRole.STUDENT)

        with pytest.raises(UserNotFoundError):
            await user_service_shared.get_my_profile(test_db_session, None, student.id)

        mock_users_set_cache_shared.assert_not_awaited()

    async def test_get_my_profile_unknown_user_raises_user_not_found(
        self,
        test_db_session: AsyncSession,
        mock_users_set_cache_shared: AsyncMock,
    ) -> None:
        with pytest.raises(UserNotFoundError):
            await user_service_shared.get_my_profile(test_db_session, None, 999999)

        mock_users_set_cache_shared.assert_not_awaited()


class TestCaching:
    async def test_get_my_profile_cache_miss_caches_database_profile(
        self,
        test_db_session: AsyncSession,
        redis_stand_in: AsyncMock,
        mock_users_get_cache_shared: AsyncMock,
        mock_users_set_cache_shared: AsyncMock,
    ) -> None:
        user = await make_user(test_db_session, role=UserRole.TEACHER)

        response = await user_service_shared.get_my_profile(
            test_db_session, redis_stand_in, user.id
        )

        assert response.id == user.id
        assert response.email == user.email

        mock_users_set_cache_shared.assert_awaited_once_with(
            redis_stand_in,
            UsersCacheKeys.detailed_response_key_self(user.id),
            response.model_dump(mode="json"),
            900,
        )

    async def test_get_my_profile_cache_hit_returns_cached_profile(
        self,
        test_db_session: AsyncSession,
        redis_stand_in: AsyncMock,
        mock_users_get_cache_shared: AsyncMock,
        mock_users_set_cache_shared: AsyncMock,
    ) -> None:
        user = await make_user(test_db_session, role=UserRole.TEACHER)
        cached_profile = user_schemas_shared.UserSelfResponseDetailed.model_validate(
            user
        ).model_copy(update={"first_name": "Cached-Firstname"})

        mock_users_get_cache_shared.return_value = cached_profile.model_dump(
            mode="json"
        )

        response = await user_service_shared.get_my_profile(
            test_db_session, redis_stand_in, user.id
        )

        assert response == cached_profile

        mock_users_get_cache_shared.assert_awaited_once_with(
            redis_stand_in,
            UsersCacheKeys.detailed_response_key_self(user.id),
        )
        mock_users_set_cache_shared.assert_not_awaited()

    async def test_get_my_profile_redis_errors_returns_database_profile(
        self,
        test_db_session: AsyncSession,
        redis_stand_in: AsyncMock,
    ) -> None:
        user = await make_user(test_db_session, role=UserRole.TEACHER)

        redis_stand_in.get = AsyncMock(side_effect=RedisError("get failed"))
        redis_stand_in.set = AsyncMock(side_effect=RedisError("set failed"))

        response = await user_service_shared.get_my_profile(
            test_db_session, redis_stand_in, user.id
        )

        assert response.id == user.id
        assert response.email == user.email

        redis_stand_in.get.assert_awaited_once()
        redis_stand_in.set.assert_awaited_once()
