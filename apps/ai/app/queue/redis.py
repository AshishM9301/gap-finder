"""Redis clients: the plain client for events/pub-sub and the arq settings for the queue."""

from arq.connections import RedisSettings
from redis.asyncio import Redis

from app.core.config import get_settings


def redis_client() -> Redis:
    """Decoded strings for pub/sub payloads; the rows remain the durable copy."""
    return Redis.from_url(get_settings().redis_url, decode_responses=True)


def arq_redis_settings() -> RedisSettings:
    return RedisSettings.from_dsn(get_settings().redis_url)
