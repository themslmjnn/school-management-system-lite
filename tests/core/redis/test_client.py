from collections.abc import AsyncIterator

import pytest
import pytest_asyncio
from redis.asyncio import Redis
from redis.asyncio.connection import Connection
from redis.exceptions import ConnectionError as RedisConnectionError

from school_management_system_lite.core.config import Settings, get_settings
from school_management_system_lite.core.redis.client import build_redis_client


@pytest.fixture
def settings() -> Settings:
    return get_settings()


@pytest_asyncio.fixture
async def redis_client(settings: Settings) -> AsyncIterator[Redis]:
    client = build_redis_client(settings)

    yield client

    await client.aclose()


class TestConfiguration:
    async def test_build_redis_client_always_decodes_responses(
        self, redis_client: Redis
    ) -> None:
        connection_kwargs = redis_client.connection_pool.connection_kwargs

        assert connection_kwargs["decode_responses"] is True

    async def test_build_redis_client_uses_timeouts_from_settings(
        self, redis_client: Redis, settings: Settings
    ) -> None:
        connection_kwargs = redis_client.connection_pool.connection_kwargs

        assert (
            connection_kwargs["socket_connect_timeout"]
            == settings.REDIS_SOCKET_CONNECT_TIMEOUT
        )
        assert connection_kwargs["socket_timeout"] == settings.REDIS_SOCKET_TIMEOUT

    async def test_build_redis_client_uses_url_from_settings(
        self, redis_client: Redis, settings: Settings
    ) -> None:
        connection_kwargs = redis_client.connection_pool.connection_kwargs

        assert connection_kwargs["host"] == settings.REDIS_HOST
        assert connection_kwargs["port"] == settings.REDIS_PORT
        assert connection_kwargs["db"] == settings.REDIS_DB


class TestNoAutomaticRetries:
    async def test_ping_with_unreachable_redis_attempts_connection_once(
        self,
        redis_client: Redis,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        connection_attempts: list[int] = []

        async def failing_connect(self: Connection) -> None:
            connection_attempts.append(1)

            raise RedisConnectionError("redis is down")

        monkeypatch.setattr(Connection, "_connect", failing_connect)

        with pytest.raises(RedisConnectionError):
            await redis_client.ping()

        assert len(connection_attempts) == 1
