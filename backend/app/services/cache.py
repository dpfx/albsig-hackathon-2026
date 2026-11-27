"""Redis cache for the analysis endpoints.

The analysis reads all screw_results on every request; the data only changes with an import.
So each endpoint caches its result per data version and filter combination:

    analysis:<data version>|<path>?<sorted parameters>

The data version (services/imports.py data_version, role A) changes exactly when an import adds
rows. A key from older data is therefore never read again, even if the cache was not cleared;
old keys expire after TTL_SECONDS. After every import the listener still clears the cache (frees
memory right away) and pre-computes the default views for the new version (app/listeners.py).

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

from sqlalchemy.orm import Session

from app.config import settings
from app.services.imports import data_version

logger = logging.getLogger(__name__)

PREFIX = "analysis:"
TTL_SECONDS = 24 * 3600  # safety net; normally an import clears the cache earlier


@once
def get_client() -> redis.Redis | None:
    if not settings.redis_url:
        return None
    return redis.Redis.from_url(settings.redis_url, socket_timeout=0.5, socket_connect_timeout=0.5)


def cache_key(version: tuple | None, path: str, params: dict[str, Any]) -> str:
    query = urlencode(sorted((k, str(v)) for k, v in params.items() if v is not None))
    tag = f"{version[0]}-{version[1].isoformat()}" if version else "none"
    return f"{PREFIX}{tag}|{path}?{query}"


def cached(db: Session, path: str, params: dict[str, Any], compute: Callable[[], Any]) -> Any:
    """The cached result for path + params on the current data, or compute, store and return it
    (as JSON data)."""
    client = get_client()
    if client is None:
        return jsonable_encoder(compute())
    key = cache_key(data_version(db), path, params)
    try:
        hit = client.get(key)
        if hit is not None:
            return json.loads(hit)
    except RedisError:
        logger.warning("Redis not reachable, computing %s directly", path)
        return jsonable_encoder(compute())
    data = jsonable_encoder(compute())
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
