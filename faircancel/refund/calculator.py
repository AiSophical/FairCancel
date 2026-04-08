"""Refund calculator — proration, multi-currency, and FX-aware.

Handles:
- Annual plans: pro-rata refund for remaining days
- Monthly plans: cancel at period end (no refund)
- Trials: full refund
- UK cooling-off (14 days): full refund
- Zero-decimal currencies (JPY, KRW)
- Minimum refund amounts per currency
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP


@dataclass
class RefundDecision:
    """The calculated refund decision."""
    refund_type: str  # full / prorated / cancel_at_period_end / none
    amount: float
    currency: str
    days_remaining: int | None = None
    days_total: int | None = None
    effective_date: str | None = None  # When the cancellation takes effect
    note: str = ""


# Minimum refund amounts by currency (processor minimums)
MIN_REFUND = {
    "USD": 0.50, "EUR": 0.50, "GBP": 0.30, "CAD": 0.50,
    "AUD": 0.50, "JPY": 50, "KRW": 500,
}

ZERO_DECIMAL = {"JPY", "KRW", "VND", "BIF", "CLP", "DJF", "GNF", "PYG", "RWF", "UGX", "VUV"}


class RefundCalculator:
    """Calculates the appropriate refund for a cancelled subscription."""

    def calculate(
        self,
        amount: float,
        currency: str,
        billing_cycle: str,
        period_start: datetime,
        period_end: datetime,
        cancel_date: datetime | None = None,
        trial_active: bool = False,
        subscription_age_days: int | None = None,
        jurisdiction: str = "US",
    ) -> RefundDecision:
        cancel_date = cancel_date or datetime.now(timezone.utc)
        currency = currency.upper()

        # Trial: full refund always
        if trial_active:
            return RefundDecision(
                refund_type="full",
                amount=amount,
                currency=currency,
                effective_date=cancel_date.isoformat(),
                note="Trial subscription — full refund",
            )

        # UK cooling-off: full refund within 14 days
        if jurisdiction == "UK" and subscription_age_days is not None and subscription_age_days <= 14:
            return RefundDecision(
                refund_type="full",
                amount=amount,
                currency=currency,
                effective_date=cancel_date.isoformat(),
                note="UK DMCCA 14-day cooling-off period — full refund",
            )

        # Annual plan: pro-rata refund for remaining days
        if billing_cycle == "annual":
            days_total = (period_end - period_start).days
            if days_total <= 0:
                return RefundDecision(
                    refund_type="none",
                    amount=0.0,
                    currency=currency,
                    note="Invalid billing period — unable to calculate prorated refund",
                )

            days_used = (cancel_date - period_start).days
            days_remaining = max(0, days_total - days_used)

            if days_remaining == 0:
                return RefundDecision(
                    refund_type="none",
                    amount=0.0,
                    currency=currency,
                    days_remaining=0,
                    days_total=days_total,
                    note="Annual plan — no days remaining",
                )

            # Use Decimal for currency precision (avoids float rounding errors)
            refund_amount = float(
                (Decimal(str(amount)) * days_remaining / days_total)
                .quantize(
                    Decimal("1") if currency in ZERO_DECIMAL else Decimal("0.01"),
                    rounding=ROUND_HALF_UP,
                )
            )

            min_amount = MIN_REFUND.get(currency, 0.50)
            if refund_amount < min_amount:
                return RefundDecision(
                    refund_type="none",
                    amount=0.0,
                    currency=currency,
                    days_remaining=days_remaining,
                    days_total=days_total,
                    note=f"Prorated amount {refund_amount} below minimum {min_amount} {currency}",
                )

            return RefundDecision(
                refund_type="prorated",
                amount=refund_amount,
                currency=currency,
                days_remaining=days_remaining,
                days_total=days_total,
                effective_date=cancel_date.isoformat(),
                note=f"Annual plan — {days_remaining}/{days_total} days remaining",
            )

        # Monthly / weekly: cancel at period end, no refund
        return RefundDecision(
            refund_type="cancel_at_period_end",
            amount=0.0,
            currency=currency,
            effective_date=period_end.isoformat(),
            note=f"{billing_cycle.title()} plan — cancel at end of current period",
        )


def _round_currency(amount: float, currency: str) -> float:
    if currency in ZERO_DECIMAL:
        return float(int(amount))
    return round(amount, 2)
