"""Tests for the Refund Calculator."""

import pytest
from datetime import datetime, timezone, timedelta

from faircancel.refund.calculator import RefundCalculator


@pytest.fixture
def calc():
    return RefundCalculator()


class TestRefundCalculator:
    def test_trial_full_refund(self, calc):
        now = datetime.now(timezone.utc)
        result = calc.calculate(
            amount=99.00,
            currency="USD",
            billing_cycle="monthly",
            period_start=now - timedelta(days=5),
            period_end=now + timedelta(days=25),
            trial_active=True,
        )
        assert result.refund_type == "full"
        assert result.amount == 99.00

    def test_monthly_cancel_at_period_end(self, calc):
        now = datetime.now(timezone.utc)
        period_end = now + timedelta(days=15)
        result = calc.calculate(
            amount=29.00,
            currency="USD",
            billing_cycle="monthly",
            period_start=now - timedelta(days=15),
            period_end=period_end,
        )
        assert result.refund_type == "cancel_at_period_end"
        assert result.amount == 0.0
        assert result.effective_date == period_end.isoformat()

    def test_annual_prorated_refund(self, calc):
        now = datetime.now(timezone.utc)
        period_start = now - timedelta(days=100)
        period_end = period_start + timedelta(days=365)
        result = calc.calculate(
            amount=199.00,
            currency="USD",
            billing_cycle="annual",
            period_start=period_start,
            period_end=period_end,
        )
        assert result.refund_type == "prorated"
        assert result.days_remaining == 265
        assert result.days_total == 365
        expected = round(199.00 * 265 / 365, 2)
        assert result.amount == expected

    def test_annual_no_days_remaining(self, calc):
        now = datetime.now(timezone.utc)
        result = calc.calculate(
            amount=199.00,
            currency="USD",
            billing_cycle="annual",
            period_start=now - timedelta(days=365),
            period_end=now,
        )
        assert result.refund_type == "none"
        assert result.amount == 0.0

    def test_uk_cooling_off_full_refund(self, calc):
        now = datetime.now(timezone.utc)
        result = calc.calculate(
            amount=49.00,
            currency="GBP",
            billing_cycle="monthly",
            period_start=now - timedelta(days=5),
            period_end=now + timedelta(days=25),
            subscription_age_days=5,
            jurisdiction="UK",
        )
        assert result.refund_type == "full"
        assert result.amount == 49.00
        assert "cooling-off" in result.note

    def test_uk_after_cooling_off(self, calc):
        now = datetime.now(timezone.utc)
        result = calc.calculate(
            amount=49.00,
            currency="GBP",
            billing_cycle="monthly",
            period_start=now - timedelta(days=20),
            period_end=now + timedelta(days=10),
            subscription_age_days=20,
            jurisdiction="UK",
        )
        assert result.refund_type == "cancel_at_period_end"

    def test_zero_decimal_currency_jpy(self, calc):
        now = datetime.now(timezone.utc)
        result = calc.calculate(
            amount=10000,
            currency="JPY",
            billing_cycle="annual",
            period_start=now - timedelta(days=100),
            period_end=now + timedelta(days=265),
        )
        assert result.refund_type == "prorated"
        # JPY should be integer, no decimals
        assert result.amount == float(int(result.amount))

    def test_below_minimum_refund(self, calc):
        now = datetime.now(timezone.utc)
        result = calc.calculate(
            amount=10.00,
            currency="USD",
            billing_cycle="annual",
            period_start=now - timedelta(days=364),
            period_end=now + timedelta(days=1),
        )
        # Only 1 day remaining out of 365 = ~$0.03
        assert result.refund_type == "none"
        assert result.amount == 0.0
        assert "below minimum" in result.note

    def test_weekly_cancel_at_period_end(self, calc):
        now = datetime.now(timezone.utc)
        result = calc.calculate(
            amount=9.99,
            currency="USD",
            billing_cycle="weekly",
            period_start=now - timedelta(days=3),
            period_end=now + timedelta(days=4),
        )
        assert result.refund_type == "cancel_at_period_end"
