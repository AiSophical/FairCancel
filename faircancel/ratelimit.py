"""Per-tenant API rate limiting — Redis in production, in-memory fallback."""

from __future__ import annotations

import logging
import time
from collections import defaultdict

from fastapi import HTTPException

from faircancel.config import get_settings

logger = logging.getLogger("faircancel.ratelimit")

API_RATE_LIMIT_WINDOW_SEC = 60
API_RATE_LIMIT_MAX = 60

_memory_calls: dict[str, list[float]] = defaultdict(list)
_redis_client = None


def _check_api_rate_limit_memory(company_id: str) -> None:
    """In-process sliding window (single worker only)."""
    now = time.monotonic()
    calls = _memory_calls[company_id]
    _memory_calls[company_id] = [t for t in calls if now - t < API_RATE_LIMIT_WINDOW_SEC]
    if len(_memory_calls[company_id]) >= API_RATE_LIMIT_MAX:
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded. Max 60 requests per minute.",
        )
    _memory_calls[company_id].append(now)


async def _check_api_rate_limit_redis(company_id: str) -> None:
    import redis.asyncio as redis_async

    global _redis_client
    if _redis_client is None:
        _redis_client = redis_async.from_url(
            get_settings().redis_url,
            decode_responses=True,
            socket_connect_timeout=1.0,
            socket_timeout=2.0,
        )

    # Fixed 1-minute buckets (calendar minute)
    bucket = int(time.time()) // 60
    key = f"rl:api:{company_id}:{bucket}"
    n = await _redis_client.incr(key)
    if n == 1:
        await _redis_client.expire(key, API_RATE_LIMIT_WINDOW_SEC * 2)
    if n > API_RATE_LIMIT_MAX:
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded. Max 60 requests per minute.",
        )


async def check_api_rate_limit_async(company_id: str) -> None:
    """Enforce per-company rate limit (shared via Redis when configured)."""
    backend = (get_settings().rate_limit_backend or "auto").strip().lower()

    if backend == "memory":
        _check_api_rate_limit_memory(company_id)
        return

    if backend == "redis":
        await _check_api_rate_limit_redis(company_id)
        return

    # auto: Redis with in-memory fallback (e.g. local dev without Redis)
    try:
        await _check_api_rate_limit_redis(company_id)
    except Exception as e:
        logger.warning("API rate limit: Redis unavailable, using in-memory fallback: %s", e)
        _check_api_rate_limit_memory(company_id)
