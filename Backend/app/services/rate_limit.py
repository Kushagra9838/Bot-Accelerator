"""Fixed-window rate limiting in Redis."""

import logging
import time

from app.db.redis import redis_client

logger = logging.getLogger(__name__)


async def hit(bucket: str, limit: int, window_seconds: int = 60) -> int | None:
    """Counts a request. Returns seconds until the window resets if over the limit, else None."""
    if limit <= 0:
        return None
    window = int(time.time() // window_seconds)
    key = f"ratelimit:{bucket}:{window}"
    try:
        async with redis_client.pipeline(transaction=True) as pipe:
            count, _ = await pipe.incr(key).expire(key, window_seconds + 5).execute()
    except Exception:
        logger.warning("Rate limiter unavailable; allowing request", exc_info=True)
        return None  # fail open: the limiter must not take the API down with it
    if count > limit:
        return window_seconds - int(time.time() % window_seconds)
    return None
