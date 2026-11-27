"""Redis cache for the analysis endpoints.

The analysis reads all screw_results on every request; the data only changes with an import.
So each endpoint caches its result per filter combination (key: path + sorted parameters), and
every import event clears all entries and pre-computes the default views (app/listeners.py).

The cache only speeds things up: if Redis is missing or fails, the result is computed directly.
"""

import json
import logging
from collections.abc import Callable
from functools import cache as once
from typing import Any
from urllib.parse import urlencode

import redis
from fastapi.encoders import jsonable_encoder
from redis.exceptions import RedisError

from app.config import settings

logger = logging.getLogger(__name__)

PREFIX = "analysis:"
TTL_SECONDS = 24 * 3600  # safety net; normally an import clears the cache earlier


@once
def get_client() -> redis.Redis | None:
    if not settings.redis_url:
        return None
    return redis.Redis.from_url(settings.redis_url, socket_timeout=0.5, socket_connect_timeout=0.5)


def cache_key(path: str, params: dict[str, Any]) -> str:
    query = urlencode(sorted((k, str(v)) for k, v in params.items() if v is not None))
    return f"{PREFIX}{path}?{query}"


def cached(path: str, params: dict[str, Any], compute: Callable[[], Any]) -> Any:
    """The cached result for path + params, or compute it, store it and return it (as JSON data)."""
    client = get_client()
    key = cache_key(path, params)
    if client is not None:
        try:
            hit = client.get(key)
            if hit is not None:
                return json.loads(hit)
        except RedisError:
            logger.warning("Redis not reachable, computing %s directly", path)
            client = None
    data = jsonable_encoder(compute())
    if client is not None:
        try:
            client.set(key, json.dumps(data), ex=TTL_SECONDS)
        except RedisError:
            logger.warning("Redis not reachable, %s not cached", path)
    return data


def clear() -> int:
    """Delete all analysis entries. Returns how many were deleted (0 without Redis)."""
    client = get_client()
    if client is None:
        return 0
    try:
        keys = list(client.scan_iter(match=f"{PREFIX}*"))
        if keys:
            client.delete(*keys)
        return len(keys)
    except RedisError:
        logger.warning("Redis not reachable, cache not cleared")
        return 0
