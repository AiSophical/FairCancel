"""Stripe payment processor adapter.

Handles subscription cancellation, refunds, and webhook verification.
Rate limit: 25 req/s per account. Response time: 30-50ms typical.

All sync Stripe SDK calls are wrapped in asyncio.to_thread() to avoid
blocking the event loop. Per-call api_key avoids the global race condition
between processor keys and FairCancel billing keys.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any

import stripe

from faircancel.config import get_settings
from faircancel.processors.base import ProcessorAdapter, CancelResult, RefundResult

logger = logging.getLogger("faircancel.processors.stripe")


class StripeAdapter(ProcessorAdapter):
    processor_name = "stripe"

    def __init__(self, api_key: str | None = None):
        settings = get_settings()
        self._api_key = api_key or settings.stripe_secret_key
        self._webhook_secret = settings.stripe_webhook_secret
        # Do NOT set stripe.api_key globally — pass per-call to avoid race conditions

    async def cancel_subscription(
        self, subscription_id: str, cancel_at_period_end: bool = True
    ) -> CancelResult:
        """Cancel a Stripe subscription.

        Args:
            subscription_id: Stripe subscription ID (sub_xxx)
            cancel_at_period_end: If True, cancel at end of current period.
                                  If False, cancel immediately.
        """
        try:
            if cancel_at_period_end:
                sub = await asyncio.to_thread(
                    stripe.Subscription.modify,
                    subscription_id,
                    cancel_at_period_end=True,
                    api_key=self._api_key,
                )
                return CancelResult(
                    success=True,
                    processor="stripe",
                    subscription_id=subscription_id,
                    effective_date=datetime.fromtimestamp(
                        sub.current_period_end, tz=timezone.utc
                    ).isoformat(),
                    canceled_immediately=False,
                    raw_response={"status": sub.status, "cancel_at_period_end": True},
                )
            else:
                sub = await asyncio.to_thread(
                    stripe.Subscription.cancel,
                    subscription_id,
                    api_key=self._api_key,
                )
                return CancelResult(
                    success=True,
                    processor="stripe",
                    subscription_id=subscription_id,
                    effective_date=datetime.now(timezone.utc).isoformat(),
                    canceled_immediately=True,
                    raw_response={"status": sub.status},
                )

        except stripe.StripeError as e:
            logger.error(f"Stripe cancel failed for {subscription_id}: {e}")
            return CancelResult(
                success=False,
                processor="stripe",
                subscription_id=subscription_id,
                error=str(e),
            )

    async def refund(
        self, subscription_id: str, amount: float | None = None, currency: str = "USD"
    ) -> RefundResult:
        """Issue a Stripe refund for the latest invoice on a subscription.

        Args:
            subscription_id: Stripe subscription ID (sub_xxx)
            amount: Amount in major currency units (e.g., 47.50 for $47.50).
                    None = full refund.
            currency: ISO 4217 currency code
        """
        try:
            # Look up the latest invoice for this subscription to find the charge
            invoices = await asyncio.to_thread(
                stripe.Invoice.list,
                subscription=subscription_id, limit=1,
                api_key=self._api_key,
            )
            if not invoices.data:
                return RefundResult(
                    success=False, processor="stripe",
                    error=f"No invoices found for subscription {subscription_id}",
                )
            charge_id = invoices.data[0].charge
            if not charge_id:
                return RefundResult(
                    success=False, processor="stripe",
                    error=f"No charge on latest invoice for {subscription_id}",
                )

            params: dict[str, Any] = {"charge": charge_id, "api_key": self._api_key}
            if amount is not None:
                params["amount"] = _to_stripe_amount(amount, currency)

            refund = await asyncio.to_thread(stripe.Refund.create, **params)
            return RefundResult(
                success=True,
                processor="stripe",
                refund_id=refund.id,
                amount=amount or (refund.amount / _currency_divisor(currency)),
                currency=currency,
                raw_response={"status": refund.status, "id": refund.id},
            )

        except stripe.StripeError as e:
            logger.error(f"Stripe refund failed for {subscription_id}: {e}")
            return RefundResult(
                success=False,
                processor="stripe",
                error=str(e),
            )

    async def get_subscription(self, subscription_id: str) -> dict[str, Any]:
        """Retrieve a Stripe subscription."""
        try:
            sub = await asyncio.to_thread(
                stripe.Subscription.retrieve,
                subscription_id,
                api_key=self._api_key,
            )
            return {
                "id": sub.id,
                "status": sub.status,
                "customer": sub.customer,
                "current_period_start": sub.current_period_start,
                "current_period_end": sub.current_period_end,
                "cancel_at_period_end": sub.cancel_at_period_end,
                "items": [
                    {
                        "price_id": item.price.id,
                        "amount": item.price.unit_amount / _currency_divisor(item.price.currency),
                        "currency": item.price.currency,
                        "interval": item.price.recurring.interval if item.price.recurring else None,
                    }
                    for item in sub["items"]["data"]
                ],
                "trial_end": sub.trial_end,
            }
        except stripe.StripeError as e:
            logger.error(f"Stripe get_subscription failed for {subscription_id}: {e}")
            return {}

    async def verify_webhook(self, payload: bytes, signature: str) -> dict | None:
        """Verify a Stripe webhook signature and return the parsed event."""
        try:
            event = stripe.Webhook.construct_event(payload, signature, self._webhook_secret)
            return {
                "type": event.type,
                "data": event.data.object,
                "id": event.id,
            }
        except (stripe.SignatureVerificationError, ValueError) as e:
            logger.warning(f"Stripe webhook verification failed: {e}")
            return None


# Zero-decimal currencies (amount is already in smallest unit)
ZERO_DECIMAL_CURRENCIES = {
    "BIF", "CLP", "DJF", "GNF", "JPY", "KMF", "KRW", "MGA",
    "PYG", "RWF", "UGX", "VND", "VUV", "XAF", "XOF", "XPF",
}


def _currency_divisor(currency: str) -> int:
    return 1 if currency.upper() in ZERO_DECIMAL_CURRENCIES else 100


def _to_stripe_amount(amount: float, currency: str) -> int:
    """Convert a human amount to Stripe's smallest-unit amount."""
    if currency.upper() in ZERO_DECIMAL_CURRENCIES:
        return int(amount)
    return int(round(amount * 100))
