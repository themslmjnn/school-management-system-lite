from redis.asyncio import Redis
from redis.backoff import NoBackoff
from redis.retry import Retry

from school_management_system_lite.core.config import Settings


def build_redis_client(settings: Settings) -> Redis:
    retry = Retry(NoBackoff(), retries=0)

    return Redis.from_url(
        url=settings.REDIS_URL,
        decode_responses=True,
        socket_connect_timeout=settings.REDIS_SOCKET_CONNECT_TIMEOUT,
        socket_timeout=settings.REDIS_SOCKET_TIMEOUT,
        retry=retry,
    )
