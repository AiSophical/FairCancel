"""Tests for payment processor adapters, registry, and orchestrator."""

import asyncio
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from datetime import datetime, timezone

from faircancel.processors.base import ProcessorAdapter, CancelResult, RefundResult
from faircancel.processors.registry import ProcessorRegistry
from faircancel.processors.stripe_adapter import StripeAdapter
from faircancel.processors.paypal_adapter import PayPalAdapter
from faircancel.processors.adyen_adapter import AdyenAdapter
from faircancel.processors.recurly_adapter import RecurlyAdapter
from faircancel.processors.orchestrator import (
    ProcessorOrchestrator,
    CircuitState,
    _is_permanent_error,
    CB_FAILURE_THRESHOLD,
)


# --- Registry Tests ---

class TestProcessorRegistry:
    def setup_method(self):
        ProcessorRegistry.reset()

    def test_supported_processors(self):
        supported = ProcessorRegistry.supported()
        assert "stripe" in supported
        assert "paypal" in supported
        assert "adyen" in supported
        assert "recurly" in supported
        assert len(supported) == 4

    def test_get_stripe(self):
        adapter = ProcessorRegistry.get("stripe")
        assert isinstance(adapter, StripeAdapter)

    def test_get_paypal(self):
        adapter = ProcessorRegistry.get("paypal")
        assert isinstance(adapter, PayPalAdapter)

    def test_get_adyen(self):
        adapter = ProcessorRegistry.get("adyen")
        assert isinstance(adapter, AdyenAdapter)

    def test_get_recurly(self):
        adapter = ProcessorRegistry.get("recurly")
        assert isinstance(adapter, RecurlyAdapter)

    def test_unsupported_processor_raises(self):
        with pytest.raises(ValueError, match="Unsupported processor"):
            ProcessorRegistry.get("braintree")

    def test_adapter_caching(self):
        adapter1 = ProcessorRegistry.get("stripe")
        adapter2 = ProcessorRegistry.get("stripe")
        assert adapter1 is adapter2

    def test_reset_clears_cache(self):
        adapter1 = ProcessorRegistry.get("stripe")
        ProcessorRegistry.reset()
        adapter2 = ProcessorRegistry.get("stripe")
        assert adapter1 is not adapter2


# --- PayPal Adapter Tests ---

class TestPayPalAdapter:
    def setup_method(self):
        self.adapter = PayPalAdapter(client_id="test_id", client_secret="test_secret")

    @pytest.mark.asyncio
    async def test_legacy_s_prefix_rejected(self):
        result = await self.adapter.cancel_subscription("S-12345")
        assert result.success is False
        assert "Legacy PayPal" in result.error

    @pytest.mark.asyncio
    async def test_legacy_s_prefix_get_subscription(self):
        result = await self.adapter.get_subscription("S-12345")
        assert result == {}

    @pytest.mark.asyncio
    async def test_cancel_at_period_end_uses_suspend(self):
        """cancel_at_period_end=True should use /suspend endpoint."""
        with patch("httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client_cls.return_value.__aexit__ = AsyncMock(return_value=None)

            # Mock token response
            token_resp = MagicMock()
            token_resp.status_code = 200
            token_resp.json.return_value = {"access_token": "test_token", "expires_in": 3600}
            token_resp.raise_for_status = MagicMock()

            # Mock cancel response
            cancel_resp = MagicMock()
            cancel_resp.status_code = 204

            mock_client.post = AsyncMock(side_effect=[token_resp, cancel_resp])

            result = await self.adapter.cancel_subscription("I-123456", cancel_at_period_end=True)
            assert result.success is True
            assert result.canceled_immediately is False

            # Verify the suspend endpoint was called
            call_args = mock_client.post.call_args_list[1]
            assert "/suspend" in call_args[0][0]

    @pytest.mark.asyncio
    async def test_immediate_cancel_uses_cancel(self):
        """cancel_at_period_end=False should use /cancel endpoint."""
        with patch("httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client_cls.return_value.__aexit__ = AsyncMock(return_value=None)

            token_resp = MagicMock()
            token_resp.status_code = 200
            token_resp.json.return_value = {"access_token": "test_token", "expires_in": 3600}
            token_resp.raise_for_status = MagicMock()

            cancel_resp = MagicMock()
            cancel_resp.status_code = 204

            mock_client.post = AsyncMock(side_effect=[token_resp, cancel_resp])

            result = await self.adapter.cancel_subscription("I-123456", cancel_at_period_end=False)
            assert result.success is True
            assert result.canceled_immediately is True

            call_args = mock_client.post.call_args_list[1]
            assert "/cancel" in call_args[0][0]

    @pytest.mark.asyncio
    async def test_webhook_parse(self):
        import json
        payload = json.dumps({
            "event_type": "BILLING.SUBSCRIPTION.CANCELLED",
            "resource": {"id": "I-123"},
            "id": "WH-001",
        }).encode()
        with patch.object(self.adapter, "_headers", new_callable=AsyncMock, return_value={"Authorization": "Bearer test"}):
            result = await self.adapter.verify_webhook(payload, "")
        assert result is not None
        assert result["type"] == "BILLING.SUBSCRIPTION.CANCELLED"
        assert result["id"] == "WH-001"


# --- Adyen Adapter Tests ---

class TestAdyenAdapter:
    def setup_method(self):
        self.adapter = AdyenAdapter(api_key="test_key", merchant_account="TestMerchant")

    @pytest.mark.asyncio
    async def test_subscription_id_parsing(self):
        """subscription_id format: shopperReference:recurringDetailReference"""
        with patch("httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client_cls.return_value.__aexit__ = AsyncMock(return_value=None)

            resp = MagicMock()
            resp.status_code = 200
            resp.json.return_value = {"response": "[detail-successfully-disabled]"}
            mock_client.post = AsyncMock(return_value=resp)

            result = await self.adapter.cancel_subscription("SHOP123:REC456")
            assert result.success is True
            assert result.canceled_immediately is True

            # Verify both shopperReference and recurringDetailReference were sent
            call_body = mock_client.post.call_args.kwargs["json"]
            assert call_body["shopperReference"] == "SHOP123"
            assert call_body["recurringDetailReference"] == "REC456"

    @pytest.mark.asyncio
    async def test_shopper_only_id(self):
        """Just shopperReference (disable all recurring for this shopper)."""
        with patch("httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client_cls.return_value.__aexit__ = AsyncMock(return_value=None)

            resp = MagicMock()
            resp.status_code = 200
            resp.json.return_value = {"response": "[detail-successfully-disabled]"}
            mock_client.post = AsyncMock(return_value=resp)

            result = await self.adapter.cancel_subscription("SHOP123")
            assert result.success is True

            call_body = mock_client.post.call_args.kwargs["json"]
            assert call_body["shopperReference"] == "SHOP123"
            assert "recurringDetailReference" not in call_body

    @pytest.mark.asyncio
    async def test_adyen_amount_conversion(self):
        from faircancel.processors.adyen_adapter import _to_adyen_amount
        assert _to_adyen_amount(47.50, "USD") == 4750
        assert _to_adyen_amount(47.50, "EUR") == 4750
        assert _to_adyen_amount(1000, "JPY") == 1000  # Zero-decimal
        assert _to_adyen_amount(5000, "KRW") == 5000  # Zero-decimal

    @pytest.mark.asyncio
    async def test_webhook_parse(self):
        import json
        payload = json.dumps({
            "notificationItems": [{
                "NotificationRequestItem": {
                    "eventCode": "CANCELLATION",
                    "pspReference": "PSP123",
                }
            }]
        }).encode()
        result = await self.adapter.verify_webhook(payload, "")
        assert result is not None
        assert result["type"] == "CANCELLATION"
        assert result["id"] == "PSP123"


# --- Recurly Adapter Tests ---

class TestRecurlyAdapter:
    def setup_method(self):
        self.adapter = RecurlyAdapter(api_key="test_key")

    @pytest.mark.asyncio
    async def test_cancel_at_period_end_uses_put(self):
        """cancel_at_period_end=True uses PUT with timeframe=term_end."""
        with patch("httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client_cls.return_value.__aexit__ = AsyncMock(return_value=None)

            resp = MagicMock()
            resp.status_code = 200
            resp.json.return_value = {"id": "sub123", "current_term_ends_at": "2026-05-01T00:00:00Z"}
            mock_client.put = AsyncMock(return_value=resp)

            result = await self.adapter.cancel_subscription("sub123", cancel_at_period_end=True)
            assert result.success is True
            assert result.canceled_immediately is False
            mock_client.put.assert_called_once()

    @pytest.mark.asyncio
    async def test_immediate_cancel_uses_delete(self):
        """cancel_at_period_end=False uses DELETE (terminate)."""
        with patch("httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client_cls.return_value.__aexit__ = AsyncMock(return_value=None)

            resp = MagicMock()
            resp.status_code = 200
            resp.json.return_value = {"id": "sub123"}
            mock_client.delete = AsyncMock(return_value=resp)

            result = await self.adapter.cancel_subscription("sub123", cancel_at_period_end=False)
            assert result.success is True
            assert result.canceled_immediately is True
            mock_client.delete.assert_called_once()

    @pytest.mark.asyncio
    async def test_xml_webhook_parse(self):
        payload = b"""<?xml version="1.0" encoding="UTF-8"?>
        <canceled_subscription_notification>
          <subscription>
            <uuid>abc-def-123</uuid>
          </subscription>
        </canceled_subscription_notification>"""
        result = await self.adapter.verify_webhook(payload, "")
        assert result is not None
        assert result["type"] == "canceled_subscription_notification"
        assert result["data"]["subscription_id"] == "abc-def-123"

    @pytest.mark.asyncio
    async def test_interval_mapping(self):
        from faircancel.processors.recurly_adapter import _map_interval
        assert _map_interval(1, "months") == "month"
        assert _map_interval(12, "months") == "year"
        assert _map_interval(3, "months") == "month"  # Quarterly -> month fallback

    @pytest.mark.asyncio
    async def test_recurly_timestamp_parsing(self):
        from faircancel.processors.recurly_adapter import _recurly_ts
        assert _recurly_ts(None) is None
        assert _recurly_ts("") is None
        ts = _recurly_ts("2026-01-15T12:00:00Z")
        assert ts is not None
        assert isinstance(ts, float)


# --- Circuit Breaker Tests ---

class TestCircuitBreaker:
    def test_initial_state_closed(self):
        cs = CircuitState()
        assert cs.is_open is False
        assert cs.should_allow() is True

    def test_opens_after_threshold(self):
        cs = CircuitState()
        for _ in range(CB_FAILURE_THRESHOLD):
            cs.record_failure()
        assert cs.is_open is True
        assert cs.should_allow() is False

    def test_success_resets(self):
        cs = CircuitState()
        for _ in range(CB_FAILURE_THRESHOLD):
            cs.record_failure()
        assert cs.is_open is True
        cs.record_success()
        assert cs.is_open is False
        assert cs.failures == 0


# --- Permanent Error Detection ---

class TestPermanentError:
    def test_none_is_not_permanent(self):
        assert _is_permanent_error(None) is False

    def test_not_found_is_permanent(self):
        assert _is_permanent_error("Subscription not found") is True

    def test_unauthorized_is_permanent(self):
        assert _is_permanent_error("Unauthorized access") is True

    def test_legacy_paypal_is_permanent(self):
        assert _is_permanent_error("Legacy PayPal subscriber ID") is True

    def test_timeout_is_not_permanent(self):
        assert _is_permanent_error("Timeout after 10s") is False

    def test_http_500_is_not_permanent(self):
        assert _is_permanent_error("HTTP 500") is False


# --- Orchestrator Tests ---

class TestOrchestrator:
    def setup_method(self):
        self.orch = ProcessorOrchestrator()

    @pytest.mark.asyncio
    async def test_cancel_success_records_health(self):
        mock_adapter = AsyncMock(spec=ProcessorAdapter)
        mock_adapter.cancel_subscription.return_value = CancelResult(
            success=True,
            processor="stripe",
            subscription_id="sub_123",
            effective_date="2026-01-01",
            canceled_immediately=False,
        )
        with patch.object(ProcessorRegistry, "get", return_value=mock_adapter):
            result = await self.orch.cancel_subscription("stripe", "sub_123")
            assert result.success is True

            health = self.orch.get_health("stripe")
            assert health.total_calls == 1
            assert health.total_failures == 0
            assert health.status == "healthy"

    @pytest.mark.asyncio
    async def test_circuit_breaker_blocks_after_failures(self):
        mock_adapter = AsyncMock(spec=ProcessorAdapter)
        mock_adapter.cancel_subscription.return_value = CancelResult(
            success=False, processor="paypal", subscription_id="I-123", error="HTTP 500"
        )

        with patch.object(ProcessorRegistry, "get", return_value=mock_adapter):
            # Exhaust retries multiple times to trigger circuit breaker
            for _ in range(CB_FAILURE_THRESHOLD):
                await self.orch.cancel_subscription("paypal", "I-123")

            # Next call should be blocked by circuit breaker
            result = await self.orch.cancel_subscription("paypal", "I-123")
            assert result.success is False
            assert "Circuit breaker open" in result.error

    @pytest.mark.asyncio
    async def test_refund_success(self):
        mock_adapter = AsyncMock(spec=ProcessorAdapter)
        mock_adapter.refund.return_value = RefundResult(
            success=True, processor="stripe", refund_id="re_123",
            amount=47.50, currency="USD",
        )
        with patch.object(ProcessorRegistry, "get", return_value=mock_adapter):
            result = await self.orch.refund("stripe", "ch_123", amount=47.50)
            assert result.success is True
            assert result.refund_id == "re_123"

    @pytest.mark.asyncio
    async def test_permanent_error_no_retry(self):
        mock_adapter = AsyncMock(spec=ProcessorAdapter)
        mock_adapter.cancel_subscription.return_value = CancelResult(
            success=False, processor="stripe", subscription_id="sub_123",
            error="No such subscription",
        )
        with patch.object(ProcessorRegistry, "get", return_value=mock_adapter):
            result = await self.orch.cancel_subscription("stripe", "sub_123")
            assert result.success is False
            # Should only be called once (no retries for permanent errors)
            assert mock_adapter.cancel_subscription.call_count == 1

    def test_get_all_health(self):
        health_list = self.orch.get_all_health()
        assert len(health_list) == 4
        names = {h.processor for h in health_list}
        assert names == {"stripe", "paypal", "adyen", "recurly"}
        for h in health_list:
            assert h.status == "healthy"
            assert h.circuit_open is False
