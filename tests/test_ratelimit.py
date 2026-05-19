"""Tests for API rate limiting (memory backend)."""

import pytest
from fastapi import HTTPException

from faircancel.ratelimit import API_RATE_LIMIT_MAX, check_api_rate_limit_async, _memory_calls


@pytest.fixture(autouse=True)
def clear_memory_rl():
    _memory_calls.clear()
    yield
    _memory_calls.clear()


@pytest.mark.asyncio
async def test_memory_backend_allows_under_limit(monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_BACKEND", "memory")
    from faircancel.config import get_settings

    get_settings.cache_clear()

    for _ in range(API_RATE_LIMIT_MAX):
        await check_api_rate_limit_async("company-a")


@pytest.mark.asyncio
async def test_memory_backend_429_after_max(monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_BACKEND", "memory")
    from faircancel.config import get_settings

    get_settings.cache_clear()

    for _ in range(API_RATE_LIMIT_MAX):
        await check_api_rate_limit_async("company-b")

    with pytest.raises(HTTPException) as exc:
        await check_api_rate_limit_async("company-b")
    assert exc.value.status_code == 429
