"""Billing endpoints — FairCancel's own signup, login, Stripe Checkout, and billing webhooks.

These endpoints handle FairCancel-as-a-product billing:
- POST /billing/signup     — Create company account, optionally start Stripe Checkout
- POST /billing/login      — Authenticate and return API key
- POST /billing/onboarding-complete — Save processor + jurisdiction choices
- POST /billing/portal     — Stripe Customer Portal for managing subscription
- POST /billing/webhooks   — FairCancel's billing webhooks from Stripe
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
import bcrypt
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from faircancel.api.v1.deps import get_current_company, SESSION_COOKIE
from faircancel.config import get_settings
from faircancel.database import get_db
from faircancel.models.company import Company, _generate_api_key

import hashlib


def _mask_email(email: str) -> str:
    """Mask email for logging — preserves domain, hashes local part (PII protection)."""
    local, _, domain = email.partition("@")
    prefix = hashlib.sha256(local.encode()).hexdigest()[:6]
    return f"{prefix}...@{domain}"

logger = logging.getLogger("faircancel.api.billing")
router = APIRouter(prefix="/billing", tags=["billing"])

TIER_PRICES = {
    "starter": 149,
    "growth": 349,
    "scale": 799,
    "enterprise": 2499,
}

# Password hashing — bcrypt direct (passlib is incompatible with bcrypt>=4.1)

def _hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def _verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode(), hashed.encode())


# Dummy bcrypt hash for constant-time login (prevents timing-based email enumeration)
_DUMMY_HASH = bcrypt.hashpw(b"dummy-constant-time-check", bcrypt.gensalt()).decode()

# Rate limiting — per-IP tracking (in-memory is fine for single-process)
_login_attempts: dict[str, list[float]] = defaultdict(list)
_signup_attempts: dict[str, list[float]] = defaultdict(list)
RATE_LIMIT_WINDOW = 300  # 5 minutes
RATE_LIMIT_MAX_LOGIN = 5
RATE_LIMIT_MAX_SIGNUP = 3


def _get_client_ip(request: Request) -> str:
    """Get the real client IP behind reverse proxies (nginx/Cloudflare).

    Priority: X-Real-IP (set by nginx) > X-Forwarded-For (first hop) > direct IP.
    This prevents rate-limit bypass via header spoofing — nginx overwrites
    X-Real-IP with $remote_addr which Cloudflare sets to the true client IP.
    """
    # X-Real-IP: set by nginx from $remote_addr (trustworthy behind our proxy)
    real_ip = request.headers.get("X-Real-IP")
    if real_ip:
        return real_ip.strip()
    # X-Forwarded-For: first IP is the client (if behind trusted proxy)
    xff = request.headers.get("X-Forwarded-For")
    if xff:
        return xff.split(",")[0].strip()
    # Direct connection (no proxy)
    return request.client.host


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

_COMMON_PASSWORDS = frozenset({
    "password", "12345678", "qwerty12", "abcdefgh", "letmein1",
    "changeme", "welcome1", "trustno1", "iloveyou", "admin123",
})


class SignupRequest(BaseModel):
    model_config = {"extra": "forbid"}

    company_name: str = Field(..., min_length=1, max_length=255)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    tier: str = Field("growth", pattern=r"^(starter|growth|scale|enterprise)$")

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        """NIST 800-63B inspired: reject trivially weak passwords."""
        if v.isdigit():
            raise ValueError("Password cannot be entirely numeric")
        if len(set(v)) < 4:
            raise ValueError("Password must contain at least 4 unique characters")
        if v.lower() in _COMMON_PASSWORDS:
            raise ValueError("Password is too common")
        return v


class SignupResponse(BaseModel):
    company_id: str
    api_key: str
    tier: str
    checkout_url: str | None = None


class LoginRequest(BaseModel):
    model_config = {"extra": "forbid"}

    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class LoginResponse(BaseModel):
    company_id: str
    api_key: str
    tier: str


class OnboardingRequest(BaseModel):
    model_config = {"extra": "forbid"}

    processor: str = Field("stripe", pattern=r"^(stripe|paypal|adyen|recurly)$")
    jurisdictions: list[str] = Field(default=[], max_length=50)


class NotificationSettingsRequest(BaseModel):
    model_config = {"extra": "forbid"}

    email_confirmation: bool = True
    daily_digest: bool = True
    compliance_alerts: bool = True


class PortalResponse(BaseModel):
    url: str


# ─── Endpoints ────────────────────────────────────────────────────────────────

@router.post("/signup", response_model=SignupResponse)
async def signup(req: SignupRequest, request: Request, db: AsyncSession = Depends(get_db)):
    """Create a new FairCancel company account."""
    _check_rate_limit(_get_client_ip(request), _signup_attempts, RATE_LIMIT_MAX_SIGNUP)

    if req.tier not in TIER_PRICES:
        raise HTTPException(status_code=400, detail=f"Invalid tier: {req.tier}")

    # Check for existing email — return identical timing + generic message
    # to prevent email enumeration (attacker can't tell if email exists)
    result = await db.execute(select(Company).where(Company.email == req.email))
    if result.scalar_one_or_none():
        # Burn same bcrypt time as a real signup would
        await asyncio.to_thread(_hash_password, req.password)
        raise HTTPException(
            status_code=400,
            detail="Unable to create account. Please check your details or try logging in.",
        )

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
                metadata={"faircancel_company_id": company_id_str},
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
                metadata={"faircancel_company_id": company_id_str},
                api_key=settings.stripe_billing_key,
            )
            checkout_url = session.url
        except stripe.StripeError as e:
            logger.warning(f"Stripe Checkout creation failed: {e}. Continuing with trial.")

    await db.commit()
    logger.info(f"Company created: {req.company_name} ({_mask_email(req.email)}), tier={req.tier}")

    response = JSONResponse(content=SignupResponse(
        company_id=company_id_str,
        api_key=api_key,
        tier=req.tier,
        checkout_url=checkout_url,
    ).model_dump())
    response.set_cookie(
        key=SESSION_COOKIE, value=api_key,
        httponly=True, secure=True, samesite="lax", max_age=86400 * 30,
        path="/",
    )
    return response


@router.post("/login", response_model=LoginResponse)
async def login(req: LoginRequest, request: Request, db: AsyncSession = Depends(get_db)):
    """Authenticate and return API key."""
    client_ip = _get_client_ip(request)
    _check_rate_limit(client_ip, _login_attempts, RATE_LIMIT_MAX_LOGIN)

    result = await db.execute(select(Company).where(Company.email == req.email))
    company = result.scalar_one_or_none()

    # Constant-time auth: always run bcrypt to prevent timing-based email enumeration
    if company:
        password_valid = await asyncio.to_thread(_verify_password, req.password, company.password_hash)
    else:
        # Dummy bcrypt check so response time is identical for non-existent users
        await asyncio.to_thread(_verify_password, req.password, _DUMMY_HASH)
        password_valid = False

    if company and password_valid:
        logger.info(f"Login successful: {_mask_email(req.email)}")
        response = JSONResponse(content=LoginResponse(
            company_id=str(company.id),
            api_key=company.api_key,
            tier=company.tier,
        ).model_dump())
        response.set_cookie(
            key=SESSION_COOKIE, value=company.api_key,
            httponly=True, secure=True, samesite="lax", max_age=86400 * 30,
            path="/",
        )
        return response

    logger.warning(f"Failed login attempt: {_mask_email(req.email)} from {client_ip}")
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
    # Full API key shown only during onboarding (user needs to copy it).
    # After onboarding, mask it to reduce exposure surface.
    key = company.api_key
    if company.onboarding_complete:
        display_key = f"{key[:8]}···{key[-4:]}"
    else:
        display_key = key  # Full key visible during onboarding setup

    return {
        "company_id": str(company.id),
        "company_name": company.name,
        "email": company.email,
        "tier": company.tier,
        "api_key": display_key,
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
        logger.error(f"Stripe billing portal error for {company.name}: {e}")
        raise HTTPException(
            status_code=502,
            detail="Unable to open billing portal. Please try again.",
        )


@router.post("/webhooks")
async def billing_webhooks(request: Request, db: AsyncSession = Depends(get_db)):
    """Handle FairCancel's own billing webhooks from Stripe.

    Events:
    - checkout.session.completed: Trial started with card on file
    - customer.subscription.updated: Tier change, payment status
    - customer.subscription.deleted: Subscription cancelled
    - invoice.payment_failed: Payment failed
    """
    settings = get_settings()
    if not settings.stripe_billing_key:
        raise HTTPException(status_code=501, detail="Billing not configured")
    if not settings.stripe_billing_webhook_secret:
        logger.error("STRIPE_BILLING_WEBHOOK_SECRET not configured — rejecting webhook")
        raise HTTPException(status_code=501, detail="Webhook secret not configured")

    payload = await request.body()
    sig = request.headers.get("stripe-signature")
    if not sig:
        raise HTTPException(status_code=400, detail="Missing Stripe-Signature header")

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
            company_id = session_obj.metadata.get("faircancel_company_id")
            if company_id:
                try:
                    company_uuid = uuid.UUID(company_id)
                except (ValueError, AttributeError):
                    logger.warning(f"Invalid company_id in checkout metadata: {company_id!r}")
                    return {"received": True}
                result = await db.execute(
                    select(Company).where(Company.id == company_uuid)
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
                # Whitelist valid Stripe subscription statuses
                _VALID_STATUSES = {
                    "trialing", "active", "past_due", "canceled",
                    "unpaid", "incomplete", "incomplete_expired", "paused",
                }
                status = sub.status if sub.status in _VALID_STATUSES else "unknown"
                company.billing_status = status
                logger.info(f"Billing status updated for {company.name}: {status}")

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
