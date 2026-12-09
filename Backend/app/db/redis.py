from redis.asyncio import Redis

from app.core.config import settings

# Connections are opened lazily from a shared pool.
redis_client: Redis = Redis.from_url(settings.redis_url, decode_responses=True)
