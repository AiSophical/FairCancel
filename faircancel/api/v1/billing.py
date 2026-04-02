"""Billing endpoints — SubGuard's own signup, login, Stripe Checkout, and billing webhooks.

These endpoints handle SubGuard-as-a-product billing:
- POST /billing/signup     — Create company account, optionally start Stripe Checkout
- POST /billing/login      — Authenticate and return API key
- POST /billing/onboarding-complete — Save processor + jurisdiction choices
- POST /billing/portal     — Stripe Customer Portal for managing subscription
- POST /billing/webhooks   — SubGuard's billing webhooks from Stripe
"""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from collections import defaultdict
from datetime import datetime, timezone, timedelta

import stripe
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from passlib.context import CryptContext
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from subguard.api.v1.deps import get_current_company, SESSION_COOKIE
from subguard.config import get_settings
from subguard.database import get_db
from subguard.models.company import Company, _generate_api_key

logger = logging.getLogger("subguard.api.billing")
router = APIRouter(prefix="/billing", tags=["billing"])

TIER_PRICES = {
    "starter": 149,
    "growth": 349,
    "scale": 799,
    "enterprise": 2499,
}

# Password hashing — bcrypt with automatic salt
_pwd_ctx = CryptContext(schemes=["bcrypt"], deprecated="auto")


def _hash_password(password: str) -> str:
    return _pwd_ctx.hash(password)


def _verify_password(password: str, hashed: str) -> bool:
    return _pwd_ctx.verify(password, hashed)


# Rate limiting — per-IP tracking (in-memory is fine for single-process)
_login_attempts: dict[str, list[float]] = defaultdict(list)
_signup_attempts: dict[str, list[float]] = defaultdict(list)
RATE_LIMIT_WINDOW = 300  # 5 minutes
RATE_LIMIT_MAX_LOGIN = 5
RATE_LIMIT_MAX_SIGNUP = 3


def _check_rate_limit(ip: str, attempts: dict[str, list[float]], max_attempts: int) -> None:
    now = time.monotonic()
    attempts[ip] = [t for t in attempts[ip] if now - t < RATE_LIMIT_WINDOW]
    if len(attempts[ip]) >= max_attempts:
        raise HTTPException(
            status_code=429,
            detail=f"Too many attempts. Try again in {RATE_LIMIT_WINDOW // 60} minutes.",
        )
    attempts[ip].append(now)


def _get_stripe_price(tier: str) -> str | None:
    """Get Stripe Price ID for a tier."""
    settings = get_settings()
    return {
        "starter": settings.stripe_price_starter,
        "growth": settings.stripe_price_growth,
        "scale": settings.stripe_price_scale,
        "enterprise": settings.stripe_price_enterprise,
    }.get(tier)


# ─── Schemas ──────────────────────────────────────────────────────────────────

class SignupRequest(BaseModel):
    company_name: str = Field(..., min_length=1, max_length=255)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    tier: str = Field("growth", pattern=r"^(starter|growth|scale|enterprise)$")


class SignupResponse(BaseModel):
    company_id: str
    api_key: str
    tier: str
    checkout_url: str | None = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class LoginResponse(BaseModel):
    company_id: str
    api_key: str
    tier: str


class OnboardingRequest(BaseModel):
    processor: str = Field("stripe", pattern=r"^(stripe|paypal|adyen|recurly)$")
    jurisdictions: list[str] = Field(default=[], max_length=50)


class NotificationSettingsRequest(BaseModel):
    email_confirmation: bool = True
    daily_digest: bool = True
    compliance_alerts: bool = True


class PortalResponse(BaseModel):
    url: str


# ─── Endpoints ────────────────────────────────────────────────────────────────

@router.post("/signup", response_model=SignupResponse)
async def signup(req: SignupRequest, request: Request, db: AsyncSession = Depends(get_db)):
    """Create a new SubGuard company account."""
    _check_rate_limit(request.client.host, _signup_attempts, RATE_LIMIT_MAX_SIGNUP)

    if req.tier not in TIER_PRICES:
        raise HTTPException(status_code=400, detail=f"Invalid tier: {req.tier}")

    # Check for existing email
    result = await db.execute(select(Company).where(Company.email == req.email))
    if result.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Email already registered")

    api_key = _generate_api_key()
    # Hash password in thread pool (bcrypt is CPU-bound)
    password_hash = await asyncio.to_thread(_hash_password, req.password)

    company = Company(
        id=uuid.uuid4(),
        name=req.company_name,
        email=req.email,
        password_hash=password_hash,
        api_key=api_key,
        tier=req.tier,
        billing_status="trialing",
        trial_ends_at=datetime.now(timezone.utc) + timedelta(days=14),
        processor="stripe",
        jurisdictions=[],
        onboarding_complete=False,
    )
    db.add(company)

    # Create Stripe Checkout session if billing key is configured
    checkout_url = None
    settings = get_settings()
    price_id = _get_stripe_price(req.tier)
    company_id_str = str(company.id)

    if settings.stripe_billing_key and price_id:
        try:
            customer = await asyncio.to_thread(
                stripe.Customer.create,
                email=req.email,
                name=req.company_name,
                metadata={"subguard_company_id": company_id_str},
                api_key=settings.stripe_billing_key,
            )
            company.stripe_customer_id = customer.id

            session = await asyncio.to_thread(
                stripe.checkout.Session.create,
                customer=customer.id,
                payment_method_types=["card"],
                line_items=[{"price": price_id, "quantity": 1}],
                mode="subscription",
                subscription_data={"trial_period_days": 14},
                success_url=f"{settings.app_url}/onboarding?session_id={{CHECKOUT_SESSION_ID}}",
                cancel_url=f"{settings.app_url}/signup",
                metadata={"subguard_company_id": company_id_str},
                api_key=settings.stripe_billing_key,
            )
            checkout_url = session.url
        except stripe.StripeError as e:
            logger.warning(f"Stripe Checkout creation failed: {e}. Continuing with trial.")

    await db.commit()
    logger.info(f"Company created: {req.company_name} ({req.email}), tier={req.tier}")

    response = JSONResponse(content=SignupResponse(
        company_id=company_id_str,
        api_key=api_key,
        tier=req.tier,
        checkout_url=checkout_url,
    ).model_dump())
    response.set_cookie(
        key=SESSION_COOKIE, value=api_key,
        httponly=True, samesite="lax", max_age=86400 * 30,
    )
    return response


@router.post("/login", response_model=LoginResponse)
async def login(req: LoginRequest, request: Request, db: AsyncSession = Depends(get_db)):
    """Authenticate and return API key."""
    _check_rate_limit(request.client.host, _login_attempts, RATE_LIMIT_MAX_LOGIN)

    result = await db.execute(select(Company).where(Company.email == req.email))
    company = result.scalar_one_or_none()

    if company and await asyncio.to_thread(_verify_password, req.password, company.password_hash):
        response = JSONResponse(content=LoginResponse(
            company_id=str(company.id),
            api_key=company.api_key,
            tier=company.tier,
        ).model_dump())
        response.set_cookie(
            key=SESSION_COOKIE, value=company.api_key,
            httponly=True, samesite="lax", max_age=86400 * 30,
        )
        return response

    raise HTTPException(status_code=401, detail="Invalid email or password")


@router.post("/onboarding-complete")
async def onboarding_complete(
    req: OnboardingRequest,
    company: Company = Depends(get_current_company),
    db: AsyncSession = Depends(get_db),
):
    """Save processor and jurisdiction choices after onboarding."""
    company.processor = req.processor
    company.jurisdictions = req.jurisdictions
    company.onboarding_complete = True
    await db.commit()

    logger.info(
        f"Onboarding complete: {company.name}, "
        f"processor={req.processor}, jurisdictions={req.jurisdictions}"
    )
    return {"status": "ok"}


@router.get("/me")
async def get_me(company: Company = Depends(get_current_company)):
    """Return current session info (authenticates via httpOnly cookie or header)."""
    return {
        "company_id": str(company.id),
        "company_name": company.name,
        "email": company.email,
        "tier": company.tier,
        "api_key": company.api_key,
        "processor": company.processor,
        "jurisdictions": company.jurisdictions or [],
        "onboarding_complete": company.onboarding_complete,
        "notification_settings": company.notification_settings or {
            "email_confirmation": True,
            "daily_digest": True,
            "compliance_alerts": True,
        },
    }


@router.put("/notifications")
async def update_notifications(
    req: NotificationSettingsRequest,
    company: Company = Depends(get_current_company),
    db: AsyncSession = Depends(get_db),
):
    """Update notification preferences."""
    company.notification_settings = req.model_dump()
    await db.commit()
    return {"status": "ok"}


@router.post("/logout")
async def logout():
    """Clear session cookie."""
    response = JSONResponse(content={"status": "ok"})
    response.delete_cookie(SESSION_COOKIE)
    return response


@router.post("/portal", response_model=PortalResponse)
async def billing_portal(
    company: Company = Depends(get_current_company),
):
    """Create a Stripe Customer Portal session for subscription management."""
    if not company.stripe_customer_id:
        raise HTTPException(status_code=400, detail="No billing account linked")

    settings = get_settings()

    try:
        session = await asyncio.to_thread(
            stripe.billing_portal.Session.create,
            customer=company.stripe_customer_id,
            return_url=f"{settings.app_url}/settings",
            api_key=settings.stripe_billing_key,
        )
        return PortalResponse(url=session.url)
    except stripe.StripeError as e:
        raise HTTPException(status_code=502, detail=str(e))


@router.post("/webhooks")
async def billing_webhooks(request: Request, db: AsyncSession = Depends(get_db)):
    """Handle SubGuard's own billing webhooks from Stripe.

    Events:
    - checkout.session.completed: Trial started with card on file
    - customer.subscription.updated: Tier change, payment status
    - customer.subscription.deleted: Subscription cancelled
    - invoice.payment_failed: Payment failed
    """
    settings = get_settings()
    if not settings.stripe_billing_key:
        raise HTTPException(status_code=501, detail="Billing not configured")

    payload = await request.body()
    sig = request.headers.get("stripe-signature", "")

    try:
        event = stripe.Webhook.construct_event(
            payload, sig, settings.stripe_billing_webhook_secret
        )
    except (stripe.SignatureVerificationError, ValueError):
        raise HTTPException(status_code=400, detail="Invalid signature")

    event_type = event.type
    logger.info(f"Billing webhook: {event_type}")

    match event_type:
        case "checkout.session.completed":
            session_obj = event.data.object
            company_id = session_obj.metadata.get("subguard_company_id")
            if company_id:
                result = await db.execute(
                    select(Company).where(Company.id == uuid.UUID(company_id))
                )
                company = result.scalar_one_or_none()
                if company:
                    company.stripe_subscription_id = session_obj.subscription
                    company.billing_status = "trialing"
                    logger.info(f"Checkout completed for {company.name}")

        case "customer.subscription.updated":
            sub = event.data.object
            result = await db.execute(
                select(Company).where(Company.stripe_subscription_id == sub.id)
            )
            company = result.scalar_one_or_none()
            if company:
                company.billing_status = sub.status
                logger.info(f"Billing status updated for {company.name}: {sub.status}")

        case "customer.subscription.deleted":
            sub = event.data.object
            result = await db.execute(
                select(Company).where(Company.stripe_subscription_id == sub.id)
            )
            company = result.scalar_one_or_none()
            if company:
                company.billing_status = "canceled"
                company.is_active = False
                logger.info(f"Subscription canceled for {company.name}")

        case "invoice.payment_failed":
            invoice = event.data.object
            customer_id = invoice.customer
            result = await db.execute(
                select(Company).where(Company.stripe_customer_id == customer_id)
            )
            company = result.scalar_one_or_none()
            if company:
                company.billing_status = "past_due"
                logger.warning(f"Payment failed for {company.name}")

    await db.commit()
    return {"received": True}
