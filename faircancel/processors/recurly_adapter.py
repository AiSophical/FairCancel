"""Recurly payment processor adapter.

NOTES:
- Two distinct cancel operations: Cancel vs Terminate
  - Cancel: ends at next billing date (customer keeps access)
  - Terminate: immediately ends, optional refund (full/partial/none)
- Clean API, well-designed for compliance use cases
- Response time: 100-300ms

API: PUT  /subscriptions/{id}  (state=canceled)
     POST /subscriptions/{id}/terminate?refund={type}
"""

from __future__ import annotations

import base64
import logging
from datetime import datetime, timezone
from typing import Any

import httpx

from faircancel.config import get_settings
from faircancel.processors.base import ProcessorAdapter, CancelResult, RefundResult

logger = logging.getLogger("faircancel.processors.recurly")

RECURLY_API = "https://v3.recurly.com"


class RecurlyAdapter(ProcessorAdapter):
    """Recurly subscription adapter.

    Two cancel modes:
    - cancel_at_period_end=True  -> PUT with state=canceled (end of term)
    - cancel_at_period_end=False -> POST /terminate (immediate, with refund param)
    """

    processor_name = "recurly"

    def __init__(self, api_key: str | None = None):
        settings = get_settings()
        self._api_key = api_key or settings.recurly_api_key

    def _headers(self) -> dict:
        # Recurly expects Basic auth with api_key as username and empty password
        token = base64.b64encode(f"{self._api_key}:".encode()).decode()
        return {
            "Authorization": f"Basic {token}",
            "Accept": "application/vnd.recurly.v2021-02-25",
            "Content-Type": "application/json",
        }

    async def cancel_subscription(
        self, subscription_id: str, cancel_at_period_end: bool = True
    ) -> CancelResult:
        """Cancel a Recurly subscription.

        cancel_at_period_end=True: Cancel at end of current term
        cancel_at_period_end=False: Terminate immediately
        """
        try:
            async with httpx.AsyncClient() as client:
                if cancel_at_period_end:
                    # Cancel at period end
                    resp = await client.put(
                        f"{RECURLY_API}/subscriptions/{subscription_id}",
                        headers=self._headers(),
                        json={"timeframe": "term_end"},
                        timeout=10.0,
                    )
                else:
                    # Terminate immediately
                    resp = await client.delete(
                        f"{RECURLY_API}/subscriptions/{subscription_id}",
                        headers=self._headers(),
                        params={"refund": "none"},
                        timeout=10.0,
                    )

                if resp.status_code in (200, 201):
                    data = resp.json()
                    return CancelResult(
                        success=True,
                        processor="recurly",
                        subscription_id=subscription_id,
                        effective_date=(
                            data.get("current_term_ends_at")
                            or datetime.now(timezone.utc).isoformat()
                        ),
                        canceled_immediately=not cancel_at_period_end,
                        raw_response=data,
                    )
                else:
                    error_data = resp.json() if resp.content else {}
                    error_msg = error_data.get("error", {}).get("message", f"HTTP {resp.status_code}")
                    return CancelResult(
                        success=False,
                        processor="recurly",
                        subscription_id=subscription_id,
                        error=error_msg,
                        raw_response=error_data,
                    )

        except httpx.HTTPError as e:
            logger.error(f"Recurly cancel failed for {subscription_id}: {e}")
            return CancelResult(
                success=False,
                processor="recurly",
                subscription_id=subscription_id,
                error=str(e),
            )

    async def refund(
        self, subscription_id: str, amount: float | None = None, currency: str = "USD"
    ) -> RefundResult:
        """Refund via Recurly.

        Looks up the subscription's latest invoice and issues a refund on it.
        Recurly refunds are invoice-based, not subscription-based.
        """
        try:
            async with httpx.AsyncClient() as client:
                # Look up invoices for this subscription
                inv_resp = await client.get(
                    f"{RECURLY_API}/subscriptions/{subscription_id}/invoices",
                    headers=self._headers(),
                    params={"limit": 1, "sort": "created_at", "order": "desc"},
                    timeout=10.0,
                )
                if inv_resp.status_code != 200:
                    return RefundResult(
                        success=False, processor="recurly",
                        error=f"Could not fetch invoices for subscription {subscription_id}",
                    )
                invoices = inv_resp.json().get("data", [])
                if not invoices:
                    return RefundResult(
                        success=False, processor="recurly",
                        error=f"No invoices found for subscription {subscription_id}",
                    )
                invoice_id = invoices[0]["id"]

                body: dict[str, Any] = {"type": "amount"}
                if amount is not None:
                    body["amount"] = {"value": f"{amount:.2f}", "currency": currency.upper()}

                resp = await client.post(
                    f"{RECURLY_API}/invoices/{invoice_id}/refund",
                    headers=self._headers(),
                    json=body,
                    timeout=10.0,
                )

                if resp.status_code in (200, 201):
                    data = resp.json()
                    return RefundResult(
                        success=True,
                        processor="recurly",
                        refund_id=data.get("id"),
                        amount=amount or 0,
                        currency=currency,
                        raw_response=data,
                    )
                else:
                    error_data = resp.json() if resp.content else {}
                    return RefundResult(
                        success=False,
                        processor="recurly",
                        error=error_data.get("error", {}).get("message", f"HTTP {resp.status_code}"),
                        raw_response=error_data,
                    )

        except httpx.HTTPError as e:
            logger.error(f"Recurly refund failed for {subscription_id}: {e}")
            return RefundResult(success=False, processor="recurly", error=str(e))

    async def get_subscription(self, subscription_id: str) -> dict[str, Any]:
        """Get Recurly subscription details."""
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.get(
                    f"{RECURLY_API}/subscriptions/{subscription_id}",
                    headers=self._headers(),
                    timeout=10.0,
                )

                if resp.status_code != 200:
                    return {}

                data = resp.json()
                unit_amount = data.get("unit_amount", 0)
                currency = data.get("currency", "USD")
                plan = data.get("plan", {})

                return {
                    "id": data["id"],
                    "status": data.get("state", "unknown"),
                    "customer": data.get("account", {}).get("id", ""),
                    "current_period_start": _recurly_ts(data.get("current_period_started_at")),
                    "current_period_end": _recurly_ts(data.get("current_term_ends_at")),
                    "cancel_at_period_end": data.get("state") == "canceled",
                    "items": [{
                        "price_id": plan.get("id", ""),
                        "amount": float(unit_amount),
                        "currency": currency,
                        "interval": _map_interval(data.get("plan_interval_length", 1),
                                                   data.get("plan_interval_unit", "months")),
                    }],
                    "trial_end": _recurly_ts(data.get("trial_ends_at")),
                }

        except httpx.HTTPError as e:
            logger.error(f"Recurly get_subscription failed: {e}")
            return {}

    async def verify_webhook(self, payload: bytes, signature: str) -> dict | None:
        """Parse and verify Recurly webhook (XML-based notifications).

        Recurly signs webhooks with a shared secret via HTTP Basic Auth
        or HMAC signature header. In production, always verify.
        """
        try:
            import defusedxml.ElementTree as ET
            import hmac as hmac_mod
            import hashlib

            # Verify signature if provided (Recurly sends X-Recurly-Signature header)
            if signature and self._api_key:
                expected = hmac_mod.new(
                    self._api_key.encode(), payload, hashlib.sha256
                ).hexdigest()
                if not hmac_mod.compare_digest(expected, signature):
                    logger.warning("Recurly webhook signature verification FAILED")
                    if get_settings().environment == "production":
                        return None
            elif get_settings().environment == "production":
                logger.warning("Recurly webhook rejected: no signature in production")
                return None

            # Parse XML safely with size limit
            if len(payload) > 1_000_000:  # 1MB limit
                logger.warning("Recurly webhook payload too large")
                return None

            root = ET.fromstring(payload)
            event_type = root.tag  # e.g., "canceled_subscription_notification"
            sub_el = root.find(".//subscription")
            sub_id = sub_el.findtext("uuid", "") if sub_el is not None else ""
            return {
                "type": event_type,
                "data": {"subscription_id": sub_id},
                "id": sub_id,
            }
        except Exception as e:
            logger.warning(f"Recurly webhook verification failed: {e}")
            return None


def _recurly_ts(date_str: str | None) -> float | None:
    if not date_str:
        return None
    try:
        dt = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        return dt.timestamp()
    except (ValueError, AttributeError):
        return None


def _map_interval(length: int, unit: str) -> str:
    if unit == "months" and length == 12:
        return "year"
    if unit == "months" and length == 1:
        return "month"
    return "month"
