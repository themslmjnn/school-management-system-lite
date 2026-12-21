import json
from unittest.mock import AsyncMock

import pytest
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.core.redis.cache_keys import UsersCacheKeys
from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.schemas import (
    shared as user_schemas_shared,
)
from school_management_system_lite.users.services import (
    shared as user_service_shared,
)
from school_management_system_lite.users.utils.enums import UserRole
from school_management_system_lite.users.utils.exceptions import UserNotFoundError
from tests.factories import make_user

UNKNOWN_USER_ID = 999999

CACHE_TTL_SECONDS = 900
CACHED_FIRST_NAME = "Cached-Firstname"

ALL_ROLES = list(UserRole)


@pytest.fixture
def redis_stand_in() -> AsyncMock:
    return AsyncMock(spec=Redis)


class TestSuccessFlow:
    @pytest.mark.parametrize(
        "role",
        ALL_ROLES,
        ids=[role.value for role in ALL_ROLES],
    )
    async def test_get_my_profile_existing_user_returns_own_profile(
        self, test_db_session: AsyncSession, role: UserRole
    ) -> None:
        user = await make_user(test_db_session, role=role)

        response = await user_service_shared.get_my_profile(
            test_db_session, None, user.id
        )

        assert response.model_dump() == {
            "first_name": user.first_name,
            "last_name": user.last_name,
            "middle_name": user.middle_name,
            "date_of_birth": user.date_of_birth,
            "address": user.address,
            "phone_number": user.phone_number,
            "email": user.email,
            "created_at": user.created_at,
        }

    async def test_get_my_profile_empty_optional_fields_returns_none(
        self, test_db_session: AsyncSession, teacher: User
    ) -> None:
        teacher.middle_name = None
        teacher.address = None
        await test_db_session.flush()

        response = await user_service_shared.get_my_profile(
            test_db_session, None, teacher.id
        )

        assert response.middle_name is None
        assert response.address is None


class TestCaching:
    async def test_get_my_profile_cache_miss_returns_database_data_and_caches_it(
        self,
        test_db_session: AsyncSession,
        test_redis_client: Redis,
        teacher: User,
    ) -> None:
        cache_key = UsersCacheKeys.detailed_response_key_self(teacher.id)

        response = await user_service_shared.get_my_profile(
            test_db_session, test_redis_client, teacher.id
        )

        cached_payload = await test_redis_client.get(cache_key)
        cache_ttl = await test_redis_client.ttl(cache_key)

        assert response.email == teacher.email
        assert cached_payload is not None
        assert json.loads(cached_payload) == response.model_dump(mode="json")
        assert 0 < cache_ttl <= CACHE_TTL_SECONDS

    async def test_get_my_profile_cache_hit_returns_cached_data_instead_of_database_data(
        self,
        test_db_session: AsyncSession,
        test_redis_client: Redis,
        teacher: User,
    ) -> None:
        cached_payload = user_schemas_shared.UserSelfResponseDetailed.model_validate(
            teacher
        ).model_dump(mode="json")
        cached_payload["first_name"] = CACHED_FIRST_NAME

        await test_redis_client.set(
            UsersCacheKeys.detailed_response_key_self(teacher.id),
            json.dumps(cached_payload),
            ex=CACHE_TTL_SECONDS,
        )

        response = await user_service_shared.get_my_profile(
            test_db_session, test_redis_client, teacher.id
        )

        assert response == user_schemas_shared.UserSelfResponseDetailed.model_validate(
            cached_payload
        )

    async def test_get_my_profile_after_another_user_is_cached_returns_own_profile(
        self,
        test_db_session: AsyncSession,
        test_redis_client: Redis,
        teacher: User,
        director: User,
    ) -> None:
        await user_service_shared.get_my_profile(
            test_db_session, test_redis_client, teacher.id
        )

        response = await user_service_shared.get_my_profile(
            test_db_session, test_redis_client, director.id
        )

        assert response.email == director.email
        assert response.phone_number == director.phone_number


class TestFailureHandling:
    async def test_get_my_profile_redis_errors_returns_database_profile(
        self,
        test_db_session: AsyncSession,
        redis_stand_in: AsyncMock,
        teacher: User,
    ) -> None:
        redis_stand_in.get = AsyncMock(side_effect=RedisError("get failed"))
        redis_stand_in.set = AsyncMock(side_effect=RedisError("set failed"))

        response = await user_service_shared.get_my_profile(
            test_db_session, redis_stand_in, teacher.id
        )

        assert response.email == teacher.email


class TestRejectedRequests:
    async def test_get_my_profile_unknown_user_raises_user_not_found_and_caches_nothing(
        self,
        test_db_session: AsyncSession,
        test_redis_client: Redis,
    ) -> None:
        cache_key = UsersCacheKeys.detailed_response_key_self(UNKNOWN_USER_ID)

        with pytest.raises(UserNotFoundError):
            await user_service_shared.get_my_profile(
                test_db_session, test_redis_client, UNKNOWN_USER_ID
            )

        assert await test_redis_client.exists(cache_key) == 0
