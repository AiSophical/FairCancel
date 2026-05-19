"""Integration tests — cancel flow, auth, webhook processing, edge cases.

Tests the full end-to-end flows that are critical for production.
"""

import time
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from httpx import AsyncClient, ASGITransport
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from faircancel.api.v1.billing import _login_attempts, _signup_attempts
from faircancel.database import Base, get_db
from faircancel.main import app
from faircancel.models.company import Company
from faircancel.processors.base import CancelResult, RefundResult


@pytest.fixture(autouse=True)
def clear_rate_limits():
    _login_attempts.clear()
    _signup_attempts.clear()
    yield
    _login_attempts.clear()
    _signup_attempts.clear()


@pytest.fixture
async def db():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as session:
        yield session
    await engine.dispose()


@pytest.fixture
async def client(db):
    async def _override():
        yield db

    app.dependency_overrides[get_db] = _override
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.pop(get_db, None)


@pytest.fixture
async def authed_client(client):
    """Client with a signed-up company."""
    resp = await client.post("/api/v1/billing/signup", json={
        "company_name": "IntegrationCo",
        "email": "integ@test.com",
        "password": "securepass123",
        "tier": "growth",
    })
    api_key = resp.json()["api_key"]
    return client, api_key


# ─── Auth Edge Cases ─────────────────────────────────────────────────────────

class TestAuth:
    @pytest.mark.asyncio
    async def test_missing_api_key_header(self, client):
        resp = await client.post("/api/v1/cancel", json={
            "subscription_id": "sub_123",
            "user_id": "u1",
            "processor": "stripe",
        })
        assert resp.status_code == 401  # No API key or session cookie

    @pytest.mark.asyncio
    async def test_invalid_api_key(self, client):
        resp = await client.post("/api/v1/cancel",
            headers={"X-API-Key": "sg_live_invalid_key"},
            json={
                "subscription_id": "sub_123",
                "user_id": "u1",
                "processor": "stripe",
            })
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_disabled_account(self, client, db):
        # Create and disable account
        resp = await client.post("/api/v1/billing/signup", json={
            "company_name": "DisabledCo",
            "email": "disabled@test.com",
            "password": "securepass123",
            "tier": "starter",
        })
        api_key = resp.json()["api_key"]

        # Disable the company directly in DB
        result = await db.execute(select(Company).where(Company.api_key == api_key))
        company = result.scalar_one()
        company.is_active = False
        await db.commit()

        resp = await client.post("/api/v1/cancel",
            headers={"X-API-Key": api_key},
            json={
                "subscription_id": "sub_123",
                "user_id": "u1",
                "processor": "stripe",
            })
        assert resp.status_code == 403


# ─── Full Cancel Flow ────────────────────────────────────────────────────────

class TestCancelFlow:
    @pytest.mark.asyncio
    async def test_cancel_full_flow(self, authed_client):
        """End-to-end: signup → cancel → verify response."""
        client, api_key = authed_client

        mock_adapter = AsyncMock()
        mock_adapter.get_subscription.return_value = {
            "id": "sub_123",
            "status": "active",
            "current_period_start": int(time.time()),
            "current_period_end": int(time.time()) + 86400 * 30,
            "items": [{"amount": 29.99, "currency": "USD", "interval": "month"}],
            "trial_end": None,
        }
        mock_adapter.cancel_subscription.return_value = CancelResult(
            success=True, processor="stripe", subscription_id="sub_123",
            effective_date="2026-05-01T00:00:00+00:00", canceled_immediately=False,
            raw_response={"status": "active"},
        )

        with patch("faircancel.processors.registry.ProcessorRegistry.get", return_value=mock_adapter), \
             patch("faircancel.processors.registry.ProcessorRegistry.supported", return_value=["stripe", "paypal", "adyen", "recurly"]):
            resp = await client.post("/api/v1/cancel",
                headers={"X-API-Key": api_key},
                json={
                    "processor": "stripe",
                    "subscription_id": "sub_123",
                    "user_id": "u1",
                    "user_email": "user@example.com",
                    "clicks_to_cancel": 1,
                    "time_to_cancel_seconds": 10,
                    "source": "api",
                })

            assert resp.status_code == 200
            data = resp.json()
            assert data["status"] == "completed"
            assert data["cancellation_id"].startswith("CR-")
            assert data["compliance_score"] >= 0
            assert data["compliance_passed"] is True
            assert data["audit_hash"]
            assert data["refund"] is not None

    @pytest.mark.asyncio
    async def test_cancel_unsupported_processor(self, authed_client):
        client, api_key = authed_client

        with patch("faircancel.processors.registry.ProcessorRegistry.supported", return_value=["stripe", "paypal", "adyen", "recurly"]):
            resp = await client.post("/api/v1/cancel",
                headers={"X-API-Key": api_key},
                json={
                    "processor": "unknown",
                    "subscription_id": "sub_123",
                    "user_id": "u1",
                })
            # Pydantic rejects non-matching processor pattern OR endpoint returns 400
            assert resp.status_code in (400, 422)

    @pytest.mark.asyncio
    async def test_cancel_subscription_not_found(self, authed_client):
        client, api_key = authed_client

        mock_adapter = AsyncMock()
        mock_adapter.get_subscription.return_value = {}  # Not found

        with patch("faircancel.processors.registry.ProcessorRegistry.get", return_value=mock_adapter), \
             patch("faircancel.processors.registry.ProcessorRegistry.supported", return_value=["stripe", "paypal", "adyen", "recurly"]):
            resp = await client.post("/api/v1/cancel",
                headers={"X-API-Key": api_key},
                json={
                    "processor": "stripe",
                    "subscription_id": "sub_notfound",
                    "user_id": "u1",
                })
            assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_cancel_processor_failure(self, authed_client):
        client, api_key = authed_client

        mock_adapter = AsyncMock()
        mock_adapter.get_subscription.return_value = {
            "id": "sub_123",
            "current_period_start": int(time.time()),
            "current_period_end": int(time.time()) + 86400 * 30,
            "items": [{"amount": 29.99, "currency": "USD", "interval": "month"}],
            "trial_end": None,
        }
        mock_adapter.cancel_subscription.return_value = CancelResult(
            success=False, processor="stripe", subscription_id="sub_123",
            error="Stripe API error",
        )

        with patch("faircancel.processors.registry.ProcessorRegistry.get", return_value=mock_adapter), \
             patch("faircancel.processors.registry.ProcessorRegistry.supported", return_value=["stripe", "paypal", "adyen", "recurly"]):
            resp = await client.post("/api/v1/cancel",
                headers={"X-API-Key": api_key},
                json={
                    "processor": "stripe",
                    "subscription_id": "sub_123",
                    "user_id": "u1",
                })
            assert resp.status_code == 502


# ─── Billing Validation ──────────────────────────────────────────────────────

class TestBillingValidation:
    @pytest.mark.asyncio
    async def test_signup_short_password(self, client):
        resp = await client.post("/api/v1/billing/signup", json={
            "company_name": "TestCo",
            "email": "short@test.com",
            "password": "abc",  # Too short (min 8)
            "tier": "starter",
        })
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_signup_invalid_email(self, client):
        resp = await client.post("/api/v1/billing/signup", json={
            "company_name": "TestCo",
            "email": "not-an-email",
            "password": "securepass123",
            "tier": "starter",
        })
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_signup_empty_company_name(self, client):
        resp = await client.post("/api/v1/billing/signup", json={
            "company_name": "",
            "email": "empty@test.com",
            "password": "securepass123",
            "tier": "starter",
        })
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_onboarding_invalid_processor(self, authed_client):
        client, api_key = authed_client
        resp = await client.post("/api/v1/billing/onboarding-complete",
            headers={"X-API-Key": api_key},
            json={"processor": "not_a_processor", "jurisdictions": ["US"]},
        )
        assert resp.status_code == 422


# ─── Refund Edge Cases ───────────────────────────────────────────────────────

class TestRefundEdgeCases:
    def test_zero_day_period(self):
        from datetime import datetime, timezone
        from faircancel.refund.calculator import RefundCalculator

        calc = RefundCalculator()
        now = datetime.now(timezone.utc)
        result = calc.calculate(
            amount=100, currency="USD", billing_cycle="annual",
            period_start=now, period_end=now,  # Zero-day period
        )
        assert result.refund_type == "none"
        assert result.amount == 0.0

    def test_negative_period(self):
        from datetime import datetime, timezone, timedelta
        from faircancel.refund.calculator import RefundCalculator

        calc = RefundCalculator()
        now = datetime.now(timezone.utc)
        result = calc.calculate(
            amount=100, currency="USD", billing_cycle="annual",
            period_start=now, period_end=now - timedelta(days=10),  # Inverted
        )
        assert result.refund_type == "none"
        assert result.amount == 0.0

    def test_zero_amount(self):
        from datetime import datetime, timezone, timedelta
        from faircancel.refund.calculator import RefundCalculator

        calc = RefundCalculator()
        now = datetime.now(timezone.utc)
        result = calc.calculate(
            amount=0, currency="USD", billing_cycle="annual",
            period_start=now, period_end=now + timedelta(days=365),
        )
        assert result.amount == 0.0


# ─── Compliance Engine Edge Cases ────────────────────────────────────────────

class TestComplianceEdgeCases:
    def test_empty_context(self):
        from faircancel.compliance import ComplianceEngine
        engine = ComplianceEngine(tier="starter", jurisdictions=["US"])
        result = engine.evaluate({})
        assert isinstance(result.score, int)
        assert 0 <= result.score <= 100

    def test_none_values_in_context(self):
        from faircancel.compliance import ComplianceEngine
        engine = ComplianceEngine(tier="starter", jurisdictions=["US"])
        ctx = {"clicks_to_cancel": None, "consent_recorded": None}
        result = engine.evaluate(ctx)
        assert isinstance(result.score, int)

    def test_dmcca_fail_closed(self):
        """DMCCA cancel_confirmation_sent defaults to False (fail-closed)."""
        from faircancel.compliance.rules.eu_uk import check_uk_dmcca
        result = check_uk_dmcca({})  # Empty context — no cancel_confirmation_sent key
        assert not result.passed
        assert "confirmation" in result.message.lower()
