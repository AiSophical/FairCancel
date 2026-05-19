"""API dependencies — auth, database session, rate limiting."""

from __future__ import annotations

from fastapi import Header, HTTPException, Depends, Request, Cookie
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from faircancel.database import get_db
from faircancel.models.company import Company
from faircancel.ratelimit import check_api_rate_limit_async

# Cookie name for dashboard sessions
SESSION_COOKIE = "sg_session"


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
    await check_api_rate_limit_async(str(company.id))
    return company
