from redis.asyncio import Redis

from school_management_system_lite.core.config import Settings


def build_redis_client(settings: Settings) -> Redis:
    return Redis.from_url(
        url=settings.REDIS_URL,
        decode_responses=True,
        socket_connect_timeout=settings.REDIS_SOCKET_CONNECT_TIMEOUT,
        socket_timeout=settings.REDIS_SOCKET_TIMEOUT,
    )
