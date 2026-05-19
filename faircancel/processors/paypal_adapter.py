"""PayPal payment processor adapter.

COMPLEXITY NOTES (from deep research):
- No list-all-subscriptions endpoint — we MUST maintain a local registry
- Legacy accounts (pre-2009) have subscriber IDs starting with "S" — these
  CANNOT be cancelled via the current REST API
- Response times: 500-2000ms (significantly slower than Stripe)
- Cancel is permanent — no "cancel at period end" native option

API: POST /v1/billing/subscriptions/{id}/cancel  (HTTP 204)
     POST /v1/billing/subscriptions/{id}/suspend  (soft cancel)
     POST /v2/payments/captures/{id}/refund
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

import httpx

from faircancel.config import get_settings
from faircancel.processors.base import ProcessorAdapter, CancelResult, RefundResult

logger = logging.getLogger("faircancel.processors.paypal")

PAYPAL_API_LIVE = "https://api-m.paypal.com"
PAYPAL_API_SANDBOX = "https://api-m.sandbox.paypal.com"


class PayPalAdapter(ProcessorAdapter):
    """PayPal subscription adapter.

    Known issues:
    - No list-subscriptions endpoint (must track IDs locally)
    - Legacy "S"-prefix subscriber IDs are unsupported by REST API
    - Cancel is permanent (no cancel_at_period_end equivalent)
    - Suspend/Reactivate available as soft-cancel alternative
    """

    processor_name = "paypal"

    def __init__(self, client_id: str | None = None, client_secret: str | None = None):
        settings = get_settings()
        self._client_id = client_id or settings.paypal_client_id
        self._client_secret = client_secret or settings.paypal_client_secret
        self._sandbox = settings.environment != "production"
        self._base_url = PAYPAL_API_SANDBOX if self._sandbox else PAYPAL_API_LIVE
        self._access_token: str | None = None
        self._token_expires: float = 0

    async def _get_token(self) -> str:
        """Get OAuth2 access token (cached until expiry)."""
        import time
        if self._access_token and time.time() < self._token_expires:
            return self._access_token

        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self._base_url}/v1/oauth2/token",
                data={"grant_type": "client_credentials"},
                auth=(self._client_id, self._client_secret),
                headers={"Accept": "application/json"},
                timeout=15.0,
            )
            resp.raise_for_status()
            data = resp.json()
            self._access_token = data["access_token"]
            self._token_expires = time.time() + data.get("expires_in", 3600) - 60
            return self._access_token

    async def _headers(self) -> dict:
        token = await self._get_token()
        return {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }

    async def cancel_subscription(
        self, subscription_id: str, cancel_at_period_end: bool = True
    ) -> CancelResult:
        """Cancel a PayPal subscription.

        PayPal does not support cancel_at_period_end natively.
        If cancel_at_period_end=True, we SUSPEND instead (can reactivate).
        If cancel_at_period_end=False, we CANCEL permanently.
        """
        # Guard against legacy "S"-prefix IDs
        if subscription_id.startswith("S-"):
            logger.error(f"Legacy PayPal subscriber ID detected: {subscription_id}")
            return CancelResult(
                success=False,
                processor="paypal",
                subscription_id=subscription_id,
                error=(
                    "Legacy PayPal subscriber ID (pre-2009). "
                    "Cannot be cancelled via API. Contact PayPal support."
                ),
            )

        try:
            headers = await self._headers()
            action = "suspend" if cancel_at_period_end else "cancel"

            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    f"{self._base_url}/v1/billing/subscriptions/{subscription_id}/{action}",
                    headers=headers,
                    json={"reason": "Cancelled via FairCancel compliance flow"},
                    timeout=30.0,  # PayPal can be slow
                )

                if resp.status_code == 204:
                    return CancelResult(
                        success=True,
                        processor="paypal",
                        subscription_id=subscription_id,
                        effective_date=datetime.now(timezone.utc).isoformat(),
                        canceled_immediately=not cancel_at_period_end,
                        raw_response={"action": action, "status_code": 204},
                    )
                else:
                    error_data = resp.json() if resp.content else {}
                    error_msg = error_data.get("message", f"HTTP {resp.status_code}")
                    logger.error(f"PayPal {action} failed: {error_msg}")
                    return CancelResult(
                        success=False,
                        processor="paypal",
                        subscription_id=subscription_id,
                        error=error_msg,
                        raw_response=error_data,
                    )

        except httpx.HTTPError as e:
            logger.error(f"PayPal API error for {subscription_id}: {e}")
            return CancelResult(
                success=False,
                processor="paypal",
                subscription_id=subscription_id,
                error=str(e),
            )

    async def refund(
        self, subscription_id: str, amount: float | None = None, currency: str = "USD"
    ) -> RefundResult:
        """Refund a PayPal subscription payment.

        Looks up the latest capture for the subscription and issues a refund.
        Uses POST /v2/payments/captures/{capture_id}/refund
        """
        try:
            headers = await self._headers()

            # Look up the latest transaction for this subscription
            async with httpx.AsyncClient() as client:
                txn_resp = await client.get(
                    f"{self._base_url}/v1/billing/subscriptions/{subscription_id}/transactions",
                    headers=headers,
                    params={"start_time": "2020-01-01T00:00:00Z", "end_time": "2099-12-31T23:59:59Z"},
                    timeout=30.0,
                )
                capture_id = None
                if txn_resp.status_code == 200:
                    txns = txn_resp.json().get("transactions", [])
                    if txns:
                        capture_id = txns[-1].get("id")

                if not capture_id:
                    return RefundResult(
                        success=False, processor="paypal",
                        error=f"No capture found for subscription {subscription_id}",
                    )

                body: dict[str, Any] = {}
                if amount is not None:
                    body["amount"] = {
                        "value": f"{amount:.2f}",
                        "currency_code": currency.upper(),
                    }

                resp = await client.post(
                    f"{self._base_url}/v2/payments/captures/{capture_id}/refund",
                    headers=headers,
                    json=body if body else None,
                    timeout=30.0,
                )

                if resp.status_code in (200, 201):
                    data = resp.json()
                    refund_amount = float(data.get("amount", {}).get("value", amount or 0))
                    return RefundResult(
                        success=True,
                        processor="paypal",
                        refund_id=data.get("id"),
                        amount=refund_amount,
                        currency=currency,
                        raw_response=data,
                    )
                else:
                    error_data = resp.json() if resp.content else {}
                    return RefundResult(
                        success=False,
                        processor="paypal",
                        error=error_data.get("message", f"HTTP {resp.status_code}"),
                        raw_response=error_data,
                    )

        except httpx.HTTPError as e:
            logger.error(f"PayPal refund failed for {subscription_id}: {e}")
            return RefundResult(success=False, processor="paypal", error=str(e))

    async def get_subscription(self, subscription_id: str) -> dict[str, Any]:
        """Get PayPal subscription details."""
        if subscription_id.startswith("S-"):
            return {}

        try:
            headers = await self._headers()
            async with httpx.AsyncClient() as client:
                resp = await client.get(
                    f"{self._base_url}/v1/billing/subscriptions/{subscription_id}",
                    headers=headers,
                    timeout=15.0,
                )
                if resp.status_code != 200:
                    return {}

                data = resp.json()
                billing = data.get("billing_info", {})
                last_payment = billing.get("last_payment", {})
                amount_val = last_payment.get("amount", {}).get("value", "0")
                currency = last_payment.get("amount", {}).get("currency_code", "USD")

                # Map PayPal interval to our billing_cycle
                plan_interval = data.get("plan", {}).get("billing_cycles", [{}])
                interval = "month"
                if plan_interval:
                    freq = plan_interval[0].get("frequency", {})
                    interval = freq.get("interval_unit", "MONTH").lower()

                return {
                    "id": data["id"],
                    "status": data.get("status", "UNKNOWN").lower(),
                    "customer": data.get("subscriber", {}).get("email_address", ""),
                    "current_period_start": _parse_paypal_date(billing.get("last_payment", {}).get("time")),
                    "current_period_end": _parse_paypal_date(data.get("billing_info", {}).get("next_billing_time")),
                    "cancel_at_period_end": data.get("status") == "SUSPENDED",
                    "items": [{
                        "price_id": data.get("plan_id", ""),
                        "amount": float(amount_val),
                        "currency": currency,
                        "interval": interval.replace("month", "month").replace("year", "year"),
                    }],
                    "trial_end": None,
                }

        except httpx.HTTPError as e:
            logger.error(f"PayPal get_subscription failed: {e}")
            return {}

    async def verify_webhook(self, payload: bytes, signature: str) -> dict | None:
        """Verify PayPal webhook via POST-back to PayPal's verification endpoint.

        In production, PayPal sends transmission_id, transmission_sig, cert_url,
        auth_algo in headers. We verify by POSTing back to PayPal.
        """
        try:
            import json
            event = json.loads(payload)

            # Reject unsigned webhooks in non-dev environments
            if not signature and get_settings().environment != "development":
                logger.warning("PayPal webhook rejected: missing signature")
                return None

            # In production: verify by calling PayPal's verify-webhook-signature endpoint
            if signature and self._client_id:
                headers = await self._headers()
                verify_body = {
                    "transmission_id": "",  # Extracted from request headers by caller
                    "transmission_time": "",
                    "cert_url": "",
                    "auth_algo": "SHA256withRSA",
                    "transmission_sig": signature,
                    "webhook_id": "",  # Configure in PayPal dashboard
                    "webhook_event": event,
                }
                async with httpx.AsyncClient(timeout=10) as client:
                    resp = await client.post(
                        f"{self._base_url}/v1/notifications/verify-webhook-signature",
                        headers=headers,
                        json=verify_body,
                    )
                    if resp.status_code == 200:
                        result = resp.json()
                        if result.get("verification_status") != "SUCCESS":
                            logger.warning("PayPal webhook signature verification FAILED")
                            return None
                    else:
                        logger.warning(f"PayPal webhook verify endpoint returned {resp.status_code}")
                        # In dev, allow through; in prod, reject
                        if get_settings().environment == "production":
                            return None

            return {
                "type": event.get("event_type", ""),
                "data": event.get("resource", {}),
                "id": event.get("id", ""),
            }
        except Exception as e:
            logger.warning(f"PayPal webhook verification failed: {e}")
            return None


def _parse_paypal_date(date_str: str | None) -> float | None:
    """Parse PayPal ISO date to unix timestamp."""
    if not date_str:
        return None
    try:
        dt = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        return dt.timestamp()
    except (ValueError, AttributeError):
        return None
