"""API dependencies — auth, database session, rate limiting."""

from __future__ import annotations

import time
from collections import defaultdict

from fastapi import Header, HTTPException, Depends, Request, Cookie
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from subguard.database import get_db
from subguard.models.company import Company

# Per-company API rate limiting (in-memory, single-process)
_api_calls: dict[str, list[float]] = defaultdict(list)
API_RATE_LIMIT_WINDOW = 60  # 1 minute
API_RATE_LIMIT_MAX = 60  # 60 requests/minute per company

# Cookie name for dashboard sessions
SESSION_COOKIE = "sg_session"


def _check_api_rate_limit(company_id: str) -> None:
    """Enforce per-company rate limit on API endpoints."""
    now = time.monotonic()
    calls = _api_calls[company_id]
    _api_calls[company_id] = [t for t in calls if now - t < API_RATE_LIMIT_WINDOW]
    if len(_api_calls[company_id]) >= API_RATE_LIMIT_MAX:
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded. Max 60 requests per minute.",
        )
    _api_calls[company_id].append(now)


async def get_current_company(
    request: Request,
    x_api_key: str | None = Header(None, alias="X-API-Key"),
    db: AsyncSession = Depends(get_db),
) -> Company:
    """Authenticate via X-API-Key header OR httpOnly session cookie."""
    api_key = x_api_key or request.cookies.get(SESSION_COOKIE)
    if not api_key:
        raise HTTPException(status_code=401, detail="Missing API key or session")
    result = await db.execute(select(Company).where(Company.api_key == api_key))
    company = result.scalar_one_or_none()
    if not company:
        raise HTTPException(status_code=401, detail="Invalid API key")
    if not company.is_active:
        raise HTTPException(status_code=403, detail="Account disabled")
    _check_api_rate_limit(str(company.id))
    return company
