"""Adyen payment processor adapter.

COMPLEXITY NOTES:
- Uses POST /Recurring/v68/disable to stop recurring payments
- Settlement delays can be up to 40 business days for refunds
- Refund processing requires tracking async settlement status
- Enterprise-oriented: clean API but unpredictable timing

API: POST /Recurring/v68/disable
     POST /v68/payments/{pspReference}/refunds
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

import httpx

from faircancel.config import get_settings
from faircancel.processors.base import ProcessorAdapter, CancelResult, RefundResult

logger = logging.getLogger("faircancel.processors.adyen")

ADYEN_API_LIVE = "https://pal-live.adyen.com/pal/servlet"
ADYEN_API_TEST = "https://pal-test.adyen.com/pal/servlet"
ADYEN_CHECKOUT_LIVE = "https://checkout-live.adyen.com/v68"
ADYEN_CHECKOUT_TEST = "https://checkout-test.adyen.com/v68"


class AdyenAdapter(ProcessorAdapter):
    """Adyen recurring payment adapter.

    Settlement notes:
    - Payments reach "Settled" within ~10 days after capture
    - Refunds can take up to 40 business days to reach customer
    - Reversed settlement if funds not received within 30 days
    - Shoppers can cancel recurring via their bank (irrecoverable)
    """

    processor_name = "adyen"

    def __init__(self, api_key: str | None = None, hmac_key: str | None = None,
                 merchant_account: str | None = None):
        settings = get_settings()
        self._api_key = api_key or settings.adyen_api_key
        self._hmac_key = hmac_key or settings.adyen_hmac_key  # Separate key for webhook HMAC
        self._merchant_account = merchant_account or settings.adyen_merchant_account
        self._test_mode = settings.environment != "production"
        self._recurring_url = ADYEN_API_TEST if self._test_mode else ADYEN_API_LIVE
        self._checkout_url = ADYEN_CHECKOUT_TEST if self._test_mode else ADYEN_CHECKOUT_LIVE

    def _headers(self) -> dict:
        return {
            "X-API-Key": self._api_key,
            "Content-Type": "application/json",
        }

    async def cancel_subscription(
        self, subscription_id: str, cancel_at_period_end: bool = True
    ) -> CancelResult:
        """Disable Adyen recurring payment details.

        Uses POST /Recurring/v68/disable.
        Adyen does not have a native "cancel at period end" — disabling
        the recurring detail prevents future charges immediately.

        Args:
            subscription_id: Format "shopperReference:recurringDetailReference"
                             or just "shopperReference" to disable all.
        """
        try:
            parts = subscription_id.split(":", 1)
            shopper_ref = parts[0]
            recurring_ref = parts[1] if len(parts) > 1 else None

            body: dict[str, Any] = {
                "merchantAccount": self._merchant_account,
                "shopperReference": shopper_ref,
            }
            if recurring_ref:
                body["recurringDetailReference"] = recurring_ref

            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    f"{self._recurring_url}/Recurring/v68/disable",
                    headers=self._headers(),
                    json=body,
                    timeout=15.0,
                )

                if resp.status_code == 200:
                    data = resp.json()
                    response_msg = data.get("response", "")
                    success = "successfully-disabled" in response_msg.lower()
                    return CancelResult(
                        success=success,
                        processor="adyen",
                        subscription_id=subscription_id,
                        effective_date=datetime.now(timezone.utc).isoformat(),
                        canceled_immediately=True,
                        raw_response=data,
                        error=None if success else response_msg,
                    )
                else:
                    error_data = resp.json() if resp.content else {}
                    return CancelResult(
                        success=False,
                        processor="adyen",
                        subscription_id=subscription_id,
                        error=error_data.get("message", f"HTTP {resp.status_code}"),
                        raw_response=error_data,
                    )

        except httpx.HTTPError as e:
            logger.error(f"Adyen disable failed for {subscription_id}: {e}")
            return CancelResult(
                success=False,
                processor="adyen",
                subscription_id=subscription_id,
                error=str(e),
            )

    async def refund(
        self, subscription_id: str, amount: float | None = None, currency: str = "USD"
    ) -> RefundResult:
        """Refund an Adyen payment.

        Uses POST /v68/payments/{pspReference}/refunds.
        The subscription_id should contain the pspReference (payment reference)
        as shopperReference:pspReference, or just the pspReference.
        NOTE: Refunds can take up to 40 business days to settle.
        """
        try:
            # Extract pspReference from subscription_id format
            parts = subscription_id.split(":", 1)
            psp_reference = parts[1] if len(parts) > 1 else parts[0]

            body: dict[str, Any] = {
                "merchantAccount": self._merchant_account,
            }
            if amount is not None:
                body["amount"] = {
                    "value": _to_adyen_amount(amount, currency),
                    "currency": currency.upper(),
                }

            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    f"{self._checkout_url}/payments/{psp_reference}/refunds",
                    headers=self._headers(),
                    json=body,
                    timeout=15.0,
                )

                if resp.status_code in (200, 201):
                    data = resp.json()
                    return RefundResult(
                        success=True,
                        processor="adyen",
                        refund_id=data.get("pspReference"),
                        amount=amount or 0,
                        currency=currency,
                        raw_response={
                            **data,
                            "_settlement_note": "Adyen refunds may take up to 40 business days",
                        },
                    )
                else:
                    error_data = resp.json() if resp.content else {}
                    return RefundResult(
                        success=False,
                        processor="adyen",
                        error=error_data.get("message", f"HTTP {resp.status_code}"),
                        raw_response=error_data,
                    )

        except httpx.HTTPError as e:
            logger.error(f"Adyen refund failed for {subscription_id}: {e}")
            return RefundResult(success=False, processor="adyen", error=str(e))

    async def get_subscription(self, subscription_id: str) -> dict[str, Any]:
        """Get recurring details for a shopper.

        Adyen doesn't have a subscription object like Stripe.
        We list recurring details for the shopper reference.
        """
        try:
            parts = subscription_id.split(":", 1)
            shopper_ref = parts[0]

            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    f"{self._recurring_url}/Recurring/v68/listRecurringDetails",
                    headers=self._headers(),
                    json={
                        "merchantAccount": self._merchant_account,
                        "shopperReference": shopper_ref,
                        "recurring": {"contract": "RECURRING"},
                    },
                    timeout=15.0,
                )

                if resp.status_code != 200:
                    return {}

                data = resp.json()
                details = data.get("details", [])
                if not details:
                    return {}

                detail = details[0].get("RecurringDetail", {})
                return {
                    "id": subscription_id,
                    "status": "active",
                    "customer": shopper_ref,
                    "current_period_start": None,
                    "current_period_end": None,
                    "cancel_at_period_end": False,
                    "items": [{
                        "price_id": detail.get("recurringDetailReference", ""),
                        "amount": 0,
                        "currency": "USD",
                        "interval": "month",
                    }],
                    "trial_end": None,
                }

        except httpx.HTTPError as e:
            logger.error(f"Adyen get_subscription failed: {e}")
            return {}

    async def verify_webhook(self, payload: bytes, signature: str) -> dict | None:
        """Verify Adyen webhook using HMAC-SHA256 signature.

        Adyen signs notifications with an HMAC key configured in the dashboard.
        The signature is sent in the 'additionalData.hmacSignature' field or
        in the 'x-adyen-hmac' header.
        """
        try:
            import json
            import base64
            event = json.loads(payload)
            items = event.get("notificationItems", [{}])
            if not items:
                return None
            item = items[0].get("NotificationRequestItem", {})

            # Verify HMAC signature if present
            hmac_sig = signature or item.get("additionalData", {}).get("hmacSignature", "")
            if hmac_sig and self._hmac_key:
                # Build signing string per Adyen spec
                signing_fields = [
                    item.get("pspReference", ""),
                    item.get("originalReference", ""),
                    item.get("merchantAccountCode", ""),
                    item.get("merchantReference", ""),
                    str(item.get("amount", {}).get("value", "")),
                    item.get("amount", {}).get("currency", ""),
                    item.get("eventCode", ""),
                    item.get("success", ""),
                ]
                sign_string = ":".join(signing_fields)
                import hmac as hmac_mod
                import hashlib
                try:
                    # Adyen HMAC key is hex-encoded
                    hmac_key = bytes.fromhex(self._hmac_key)
                    expected = base64.b64encode(
                        hmac_mod.new(hmac_key, sign_string.encode(), hashlib.sha256).digest()
                    ).decode()
                except (ValueError, TypeError):
                    # Don't leak key material in error messages
                    logger.error("Adyen HMAC key is malformed — cannot verify webhook")
                    return None
                if not hmac_mod.compare_digest(expected, hmac_sig):
                    logger.warning("Adyen webhook HMAC verification FAILED")
                    if get_settings().environment == "production":
                        return None
            elif get_settings().environment == "production":
                logger.warning("Adyen webhook rejected: no HMAC signature or key")
                return None

            return {
                "type": item.get("eventCode", ""),
                "data": item,
                "id": item.get("pspReference", ""),
            }
        except Exception as e:
            logger.warning(f"Adyen webhook verification failed: {e}")
            return None


ZERO_DECIMAL_CURRENCIES = {
    "BIF", "CLP", "DJF", "GNF", "JPY", "KMF", "KRW", "MGA",
    "PYG", "RWF", "UGX", "VND", "VUV", "XAF", "XOF", "XPF",
}


def _to_adyen_amount(amount: float, currency: str) -> int:
    """Convert to Adyen minor units (cents)."""
    if currency.upper() in ZERO_DECIMAL_CURRENCIES:
        return int(amount)
    return int(round(amount * 100))
