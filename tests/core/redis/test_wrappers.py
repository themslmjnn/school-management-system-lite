import json
from typing import Any
from unittest.mock import AsyncMock

import pytest
from redis.asyncio import Redis
from redis.exceptions import ConnectionError as RedisConnectionError
from structlog.testing import capture_logs

from school_management_system_lite.core.redis.wrappers import (
    delete_cache,
    get_cache,
    set_cache,
)

KEY = "test:cache:key"
OTHER_KEY = "test:cache:other"
UNTOUCHED_KEY = "test:cache:untouched"
TTL_SECONDS = 60
ERROR_MESSAGE = "redis is down"

JSON_VALUES = [
    pytest.param({"id": 1, "name": "Alice"}, id="dict"),
    pytest.param([1, 2, 3], id="list"),
    pytest.param("text", id="string"),
    pytest.param(0, id="zero"),
    pytest.param(False, id="false"),
]


def _build_failing_redis(method_name: str) -> AsyncMock:
    redis_client = AsyncMock(spec=Redis)

    getattr(redis_client, method_name).side_effect = RedisConnectionError(ERROR_MESSAGE)

    return redis_client


def _assert_single_warning(
    captured_logs: list[dict[str, Any]], event: str, **expected_fields: Any
) -> None:
    assert len(captured_logs) == 1

    log_entry = captured_logs[0]

    assert log_entry["event"] == event
    assert log_entry["log_level"] == "warning"

    for field_name, expected_value in expected_fields.items():
        assert log_entry[field_name] == expected_value


class TestGetCacheSuccess:
    @pytest.mark.parametrize("value", JSON_VALUES)
    async def test_get_cache_with_cached_value_returns_decoded_value(
        self, test_redis_client: Redis, value: Any
    ) -> None:
        await test_redis_client.set(KEY, json.dumps(value))

        result = await get_cache(test_redis_client, KEY)

        assert result == value
        assert type(result) is type(value)

    async def test_get_cache_with_missing_key_returns_none(
        self, test_redis_client: Redis
    ) -> None:
        with capture_logs() as captured_logs:
            result = await get_cache(test_redis_client, KEY)

        assert result is None
        assert captured_logs == []


class TestSetCacheSuccess:
    @pytest.mark.parametrize("value", JSON_VALUES)
    async def test_set_cache_with_value_stores_json_payload_with_ttl(
        self, test_redis_client: Redis, value: Any
    ) -> None:
        await set_cache(test_redis_client, KEY, value, TTL_SECONDS)

        stored_payload = await test_redis_client.get(KEY)
        remaining_ttl = await test_redis_client.ttl(KEY)

        assert stored_payload == json.dumps(value)
        assert 0 < remaining_ttl <= TTL_SECONDS

    async def test_set_cache_with_existing_key_overwrites_value(
        self, test_redis_client: Redis
    ) -> None:
        await set_cache(test_redis_client, KEY, {"version": 1}, TTL_SECONDS)

        await set_cache(test_redis_client, KEY, {"version": 2}, TTL_SECONDS)

        assert await get_cache(test_redis_client, KEY) == {"version": 2}

    async def test_set_cache_with_none_value_does_not_cache(
        self, test_redis_client: Redis
    ) -> None:
        await set_cache(test_redis_client, KEY, None, TTL_SECONDS)

        assert await test_redis_client.exists(KEY) == 0

    async def test_set_cache_then_get_cache_returns_same_value(
        self, test_redis_client: Redis
    ) -> None:
        payload = {"id": 7, "roles": ["teacher"], "address": None}

        await set_cache(test_redis_client, KEY, payload, TTL_SECONDS)
        result = await get_cache(test_redis_client, KEY)

        assert result == payload


class TestDeleteCacheSuccess:
    async def test_delete_cache_with_multiple_keys_removes_only_those_keys(
        self, test_redis_client: Redis
    ) -> None:
        for key in (KEY, OTHER_KEY, UNTOUCHED_KEY):
            await set_cache(test_redis_client, key, {"key": key}, TTL_SECONDS)

        await delete_cache(test_redis_client, KEY, OTHER_KEY)

        assert await test_redis_client.exists(KEY) == 0
        assert await test_redis_client.exists(OTHER_KEY) == 0
        assert await test_redis_client.exists(UNTOUCHED_KEY) == 1

    async def test_delete_cache_with_missing_key_does_not_log(
        self, test_redis_client: Redis
    ) -> None:
        with capture_logs() as captured_logs:
            await delete_cache(test_redis_client, KEY)

        assert captured_logs == []

    async def test_delete_cache_without_keys_does_not_call_redis(self) -> None:
        redis_client = AsyncMock(spec=Redis)

        await delete_cache(redis_client)

        redis_client.delete.assert_not_called()


class TestWithoutClient:
    async def test_get_cache_without_client_returns_none(self) -> None:
        with capture_logs() as captured_logs:
            result = await get_cache(None, KEY)

        assert result is None
        assert captured_logs == []

    async def test_set_cache_without_client_does_nothing(self) -> None:
        with capture_logs() as captured_logs:
            result = await set_cache(None, KEY, {"id": 1}, TTL_SECONDS)

        assert result is None
        assert captured_logs == []

    async def test_delete_cache_without_client_does_nothing(self) -> None:
        with capture_logs() as captured_logs:
            result = await delete_cache(None, KEY)

        assert result is None
        assert captured_logs == []


class TestRedisErrors:
    async def test_get_cache_with_redis_error_returns_none_and_logs_warning(
        self,
    ) -> None:
        redis_client = _build_failing_redis("get")

        with capture_logs() as captured_logs:
            result = await get_cache(redis_client, KEY)

        assert result is None
        _assert_single_warning(
            captured_logs,
            "redis_get_cache_failed",
            key=KEY,
            error=ERROR_MESSAGE,
        )

    async def test_set_cache_with_redis_error_does_not_raise_and_logs_warning(
        self,
    ) -> None:
        redis_client = _build_failing_redis("set")

        with capture_logs() as captured_logs:
            await set_cache(redis_client, KEY, {"id": 1}, TTL_SECONDS)

        _assert_single_warning(
            captured_logs,
            "redis_set_cache_failed",
            key=KEY,
            error=ERROR_MESSAGE,
        )

    async def test_delete_cache_with_redis_error_does_not_raise_and_logs_warning(
        self,
    ) -> None:
        redis_client = _build_failing_redis("delete")

        with capture_logs() as captured_logs:
            await delete_cache(redis_client, KEY, OTHER_KEY)

        _assert_single_warning(
            captured_logs,
            "redis_delete_cache_failed",
            keys=[KEY, OTHER_KEY],
            error=ERROR_MESSAGE,
        )


class TestInvalidCachedValue:
    async def test_get_cache_with_invalid_json_returns_none_and_logs_warning(
        self, test_redis_client: Redis
    ) -> None:
        await test_redis_client.set(KEY, "{not-valid-json")

        with capture_logs() as captured_logs:
            result = await get_cache(test_redis_client, KEY)

        assert result is None
        _assert_single_warning(
            captured_logs,
            "redis_get_cache_failed",
            key=KEY,
            failure_reason="invalid_cache_value",
        )


class TestSerializationErrors:
    async def test_set_cache_with_non_serializable_value_raises_type_error(
        self,
    ) -> None:
        redis_client = AsyncMock(spec=Redis)

        with pytest.raises(TypeError):
            await set_cache(redis_client, KEY, object(), TTL_SECONDS)

        redis_client.set.assert_not_called()
