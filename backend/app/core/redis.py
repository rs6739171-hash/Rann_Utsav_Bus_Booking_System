from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.config import get_settings

settings = get_settings()

redis_client: Redis = Redis.from_url(
    settings.REDIS_URL,
    encoding="utf-8",
    decode_responses=True,
)


async def get_redis() -> Redis:
    """FastAPI dependency returning the shared async Redis client."""
    return redis_client


async def check_redis_connection() -> bool:
    """Verify Redis connectivity with PING."""
    try:
        return bool(await redis_client.ping())
    except (RedisError, OSError):
        return False
