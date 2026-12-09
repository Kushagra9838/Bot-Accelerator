"""Revoked access tokens, stored in Redis until they would have expired anyway."""

import time

from app.db.redis import redis_client

_PREFIX = "auth:revoked:"


async def revoke(jti: str, expires_at: int) -> None:
    ttl = max(expires_at - int(time.time()), 1)
    await redis_client.set(f"{_PREFIX}{jti}", "1", ex=ttl)


async def is_revoked(jti: str) -> bool:
    return bool(await redis_client.exists(f"{_PREFIX}{jti}"))
