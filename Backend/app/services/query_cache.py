"""Caches question embeddings in Redis so repeated questions skip the provider API call.

Keys are scoped per tenant and per embedding model: a cached vector is only reused for the
same tenant, so one tenant's traffic never affects (or reveals anything to) another.
"""

import array
import base64
import hashlib
import logging
import re
import uuid

from app.core.config import settings
from app.db.redis import redis_client

logger = logging.getLogger(__name__)

_PREFIX = "rag:qemb:"


def _key(tenant_id: uuid.UUID, model: str, query: str) -> str:
    normalized = re.sub(r"\s+", " ", query).strip()
    digest = hashlib.sha256(normalized.encode()).hexdigest()
    return f"{_PREFIX}{tenant_id}:{model}:{digest}"


async def get(tenant_id: uuid.UUID, model: str, query: str) -> list[float] | None:
    if settings.rag_query_cache_ttl_seconds <= 0:
        return None
    try:
        raw = await redis_client.get(_key(tenant_id, model, query))
    except Exception:
        logger.warning("Query embedding cache read failed", exc_info=True)
        return None  # the cache is an optimisation; never fail a search because of it
    if raw is None:
        return None
    return array.array("f", base64.b64decode(raw)).tolist()


async def put(tenant_id: uuid.UUID, model: str, query: str, vector: list[float]) -> None:
    if settings.rag_query_cache_ttl_seconds <= 0:
        return
    payload = base64.b64encode(array.array("f", vector).tobytes()).decode()
    try:
        await redis_client.set(
            _key(tenant_id, model, query), payload, ex=settings.rag_query_cache_ttl_seconds
        )
    except Exception:
        logger.warning("Query embedding cache write failed", exc_info=True)
