"""Tests for billing endpoints — signup, login, onboarding.

Uses in-memory SQLite via async_db fixture from conftest.py.
"""

import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from faircancel.api.v1.billing import TIER_PRICES, _login_attempts, _signup_attempts
from faircancel.database import Base, get_db
from faircancel.main import app
from faircancel.models.company import Company


@pytest.fixture(autouse=True)
def clear_rate_limits():
    """Reset rate limiters between tests."""
    _login_attempts.clear()
    _signup_attempts.clear()
    yield
    _login_attempts.clear()
    _signup_attempts.clear()


@pytest.fixture
async def db():
    """In-memory async SQLite DB for each test."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as session:
        yield session
    await engine.dispose()


@pytest.fixture
async def client(db):
    """Async HTTP client with DB dependency override."""
    async def _override():
        yield db

    app.dependency_overrides[get_db] = _override
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.pop(get_db, None)


class TestSignup:
    @pytest.mark.asyncio
    async def test_signup_success(self, client):
        resp = await client.post("/api/v1/billing/signup", json={
            "company_name": "TestCo",
            "email": "test@example.com",
            "password": "securepass123",
            "tier": "growth",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["tier"] == "growth"
        assert data["api_key"].startswith("sg_live_")
        assert data["company_id"]
        assert data["checkout_url"] is None

    @pytest.mark.asyncio
    async def test_signup_invalid_tier(self, client):
        resp = await client.post("/api/v1/billing/signup", json={
            "company_name": "TestCo",
            "email": "test@example.com",
            "password": "pass1234pass",
            "tier": "mega",
        })
        assert resp.status_code == 422  # Pydantic validates tier pattern

    @pytest.mark.asyncio
    async def test_signup_duplicate_email(self, client):
        payload = {
            "company_name": "TestCo",
            "email": "dupe@example.com",
            "password": "pass1234",
            "tier": "starter",
        }
        await client.post("/api/v1/billing/signup", json=payload)
        resp = await client.post("/api/v1/billing/signup", json=payload)
        # Returns generic 400 (not 409) to prevent email enumeration
        assert resp.status_code == 400
        assert "Unable to create account" in resp.json()["detail"]

    @pytest.mark.asyncio
    async def test_all_tiers_valid(self, client):
        for tier in TIER_PRICES:
            _signup_attempts.clear()
            resp = await client.post("/api/v1/billing/signup", json={
                "company_name": f"Co-{tier}",
                "email": f"{tier}@test.com",
                "password": "pass1234",
                "tier": tier,
            })
            assert resp.status_code == 200
            assert resp.json()["tier"] == tier


class TestLogin:
    @pytest.mark.asyncio
    async def test_login_success(self, client):
        await client.post("/api/v1/billing/signup", json={
            "company_name": "TestCo",
            "email": "login@example.com",
            "password": "mypassword",
            "tier": "starter",
        })
        resp = await client.post("/api/v1/billing/login", json={
            "email": "login@example.com",
            "password": "mypassword",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["api_key"].startswith("sg_live_")
        assert data["tier"] == "starter"

    @pytest.mark.asyncio
    async def test_login_wrong_password(self, client):
        await client.post("/api/v1/billing/signup", json={
            "company_name": "TestCo",
            "email": "wrong@example.com",
            "password": "correct",
            "tier": "starter",
        })
        resp = await client.post("/api/v1/billing/login", json={
            "email": "wrong@example.com",
            "password": "incorrect",
        })
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_login_unknown_email(self, client):
        resp = await client.post("/api/v1/billing/login", json={
            "email": "nobody@example.com",
            "password": "anything",
        })
        assert resp.status_code == 401


class TestOnboarding:
    @pytest.mark.asyncio
    async def test_onboarding_complete(self, client, db):
        signup = await client.post("/api/v1/billing/signup", json={
            "company_name": "OnboardCo",
            "email": "onboard@test.com",
            "password": "pass1234",
            "tier": "growth",
        })
        api_key = signup.json()["api_key"]

        resp = await client.post("/api/v1/billing/onboarding-complete",
            headers={"X-API-Key": api_key},
            json={"processor": "paypal", "jurisdictions": ["US", "EU", "VISA"]},
        )
        assert resp.status_code == 200

        # Verify via DB
        result = await db.execute(select(Company).where(Company.api_key == api_key))
        company = result.scalar_one_or_none()
        assert company is not None
        assert company.processor == "paypal"
        assert company.jurisdictions == ["US", "EU", "VISA"]
        assert company.onboarding_complete is True

    @pytest.mark.asyncio
    async def test_onboarding_bad_api_key(self, client):
        resp = await client.post("/api/v1/billing/onboarding-complete",
            headers={"X-API-Key": "sg_live_invalid"},
            json={"processor": "stripe", "jurisdictions": ["US"]},
        )
        assert resp.status_code == 401


class TestBillingPortal:
    @pytest.mark.asyncio
    async def test_portal_no_stripe_customer(self, client):
        signup = await client.post("/api/v1/billing/signup", json={
            "company_name": "PortalCo",
            "email": "portal@test.com",
            "password": "pass1234",
            "tier": "growth",
        })
        api_key = signup.json()["api_key"]

        resp = await client.post("/api/v1/billing/portal",
            headers={"X-API-Key": api_key},
        )
        assert resp.status_code == 400
        assert "No billing account" in resp.json()["detail"]
