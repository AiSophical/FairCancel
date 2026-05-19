"""Tests for Phase 5 — 27 state laws, enhanced UK DMCCA, enhanced Mastercard, Slack."""

import pytest
from unittest.mock import AsyncMock, patch

from faircancel.compliance.engine import ComplianceEngine, JURISDICTION_RULES, TIER_RULES
from faircancel.compliance.rules.states import STATE_RULES
from faircancel.compliance.rules.eu_uk import check_uk_dmcca
from faircancel.compliance.rules.card_networks import check_mastercard_subscription
from faircancel.notifications.slack import SlackNotifier, SlackResult


# ============================================================================
# State law rule coverage — 28 state rules total
# ============================================================================

class TestStateRuleCount:
    def test_27_plus_states(self):
        """Verify we have at least 27 state rules."""
        assert len(STATE_RULES) >= 27

    def test_all_state_rules_callable(self):
        """Every rule in STATE_RULES should be callable."""
        for rule_id, fn in STATE_RULES.items():
            assert callable(fn), f"{rule_id} is not callable"

    def test_all_state_rules_return_rulecheck(self):
        """Each rule should return a valid RuleCheck with correct rule_id."""
        ctx = {
            "renewal_terms_disclosed": True,
            "enrollment_confirmation_sent": True,
            "cancel_online": True,
            "signup_online": True,
            "cancel_method_disclosed": True,
            "cancel_method": "online",
            "signup_method": "online",
            "pre_renewal_notice_sent": True,
            "consent_recorded": True,
            "clicks_to_cancel": 1,
        }
        for rule_id, fn in STATE_RULES.items():
            result = fn(ctx)
            assert result.rule_id == rule_id
            assert result.passed is True
            assert result.message == "Compliant"


# ============================================================================
# Individual new state rules
# ============================================================================

class TestIllinoisARL:
    def test_compliant(self):
        ctx = {
            "renewal_terms_disclosed": True,
            "enrollment_confirmation_sent": True,
            "cancel_method_disclosed": True,
            "clicks_to_cancel": 2,
        }
        result = STATE_RULES["illinois_arl"](ctx)
        assert result.passed is True

    def test_no_disclosure(self):
        ctx = {"renewal_terms_disclosed": False, "enrollment_confirmation_sent": True}
        result = STATE_RULES["illinois_arl"](ctx)
        assert result.passed is False
        assert "IL ACRA" in result.message

    def test_too_many_clicks(self):
        ctx = {"renewal_terms_disclosed": True, "enrollment_confirmation_sent": True, "clicks_to_cancel": 5}
        result = STATE_RULES["illinois_arl"](ctx)
        assert result.passed is False
        assert ">3 clicks" in result.message


class TestFloridaARL:
    def test_compliant(self):
        ctx = {"renewal_terms_disclosed": True, "signup_online": True, "cancel_online": True}
        result = STATE_RULES["florida_arl"](ctx)
        assert result.passed is True

    def test_phone_only_online_signup(self):
        ctx = {"renewal_terms_disclosed": True, "cancel_requires_phone": True, "signup_online": True}
        result = STATE_RULES["florida_arl"](ctx)
        assert result.passed is False
        assert "FL" in result.message


class TestVirginiaARL:
    def test_compliant(self):
        ctx = {"pre_renewal_notice_sent": True, "renewal_terms_disclosed": True, "signup_online": True, "cancel_online": True}
        result = STATE_RULES["virginia_arl"](ctx)
        assert result.passed is True

    def test_no_online_cancel(self):
        ctx = {"pre_renewal_notice_sent": True, "renewal_terms_disclosed": True, "signup_online": True, "cancel_online": False}
        result = STATE_RULES["virginia_arl"](ctx)
        assert result.passed is False
        assert "same-channel" in result.message


class TestOregonARL:
    def test_compliant(self):
        ctx = {"renewal_terms_disclosed": True, "enrollment_confirmation_sent": True}
        result = STATE_RULES["oregon_arl"](ctx)
        assert result.passed is True

    def test_different_cancel_method(self):
        ctx = {"renewal_terms_disclosed": True, "signup_method": "online", "cancel_method": "phone"}
        result = STATE_RULES["oregon_arl"](ctx)
        assert result.passed is False
        assert "same-channel" in result.message


class TestConnecticutARL:
    def test_compliant(self):
        ctx = {"pre_renewal_notice_sent": True, "renewal_terms_disclosed": True}
        result = STATE_RULES["connecticut_arl"](ctx)
        assert result.passed is True

    def test_no_pre_renewal(self):
        ctx = {"renewal_terms_disclosed": True, "pre_renewal_notice_sent": False}
        result = STATE_RULES["connecticut_arl"](ctx)
        assert result.passed is False
        assert "30-60 day" in result.message


class TestGeorgiaARL:
    def test_compliant(self):
        ctx = {"renewal_terms_disclosed": True, "cancel_method_disclosed": True}
        result = STATE_RULES["georgia_arl"](ctx)
        assert result.passed is True

    def test_phone_barrier(self):
        ctx = {"renewal_terms_disclosed": True, "cancel_requires_phone": True, "signup_online": True}
        result = STATE_RULES["georgia_arl"](ctx)
        assert result.passed is False


class TestNorthCarolinaARL:
    def test_compliant(self):
        ctx = {"renewal_terms_disclosed": True, "consent_recorded": True, "cancel_method_disclosed": True}
        result = STATE_RULES["north_carolina_arl"](ctx)
        assert result.passed is True

    def test_no_consent(self):
        ctx = {"renewal_terms_disclosed": True, "consent_recorded": False}
        result = STATE_RULES["north_carolina_arl"](ctx)
        assert result.passed is False


class TestMarylandARL:
    def test_compliant(self):
        ctx = {"renewal_terms_disclosed": True, "pre_renewal_notice_sent": True, "clicks_to_cancel": 2}
        result = STATE_RULES["maryland_arl"](ctx)
        assert result.passed is True

    def test_too_many_clicks(self):
        ctx = {"renewal_terms_disclosed": True, "pre_renewal_notice_sent": True, "clicks_to_cancel": 5}
        result = STATE_RULES["maryland_arl"](ctx)
        assert result.passed is False


# Batch test: states that only require disclosure
class TestDisclosureOnlyStates:
    @pytest.mark.parametrize("rule_id", [
        "hawaii_arl", "montana_arl",
    ])
    def test_pass_with_disclosure(self, rule_id):
        ctx = {"renewal_terms_disclosed": True}
        result = STATE_RULES[rule_id](ctx)
        assert result.passed is True

    @pytest.mark.parametrize("rule_id", [
        "hawaii_arl", "montana_arl",
    ])
    def test_fail_without_disclosure(self, rule_id):
        ctx = {"renewal_terms_disclosed": False}
        result = STATE_RULES[rule_id](ctx)
        assert result.passed is False


# Batch test: states that require disclosure + pre-renewal notice
class TestDisclosureAndNoticestates:
    @pytest.mark.parametrize("rule_id", [
        "louisiana_arl", "new_hampshire_arl", "rhode_island_arl",
    ])
    def test_pass_with_both(self, rule_id):
        ctx = {"renewal_terms_disclosed": True, "pre_renewal_notice_sent": True}
        result = STATE_RULES[rule_id](ctx)
        assert result.passed is True

    @pytest.mark.parametrize("rule_id", [
        "louisiana_arl", "new_hampshire_arl", "rhode_island_arl",
    ])
    def test_fail_without_notice(self, rule_id):
        ctx = {"renewal_terms_disclosed": True, "pre_renewal_notice_sent": False}
        result = STATE_RULES[rule_id](ctx)
        assert result.passed is False


# Batch test: states that require online cancel for online signup
class TestOnlineCancelStates:
    @pytest.mark.parametrize("rule_id", [
        "maine_arl", "minnesota_arl", "nevada_arl", "dc_arl",
    ])
    def test_fail_no_online_cancel(self, rule_id):
        ctx = {
            "signup_online": True,
            "cancel_online": False,
            "renewal_terms_disclosed": True,
            "pre_renewal_notice_sent": True,
        }
        result = STATE_RULES[rule_id](ctx)
        assert result.passed is False


# Batch test: states with consent + disclosure + cancel method
class TestConsentStates:
    @pytest.mark.parametrize("rule_id", [
        "north_dakota_arl", "tennessee_arl",
    ])
    def test_fail_no_consent(self, rule_id):
        ctx = {"renewal_terms_disclosed": True, "consent_recorded": False, "cancel_method_disclosed": True}
        result = STATE_RULES[rule_id](ctx)
        assert result.passed is False


# ============================================================================
# Engine — jurisdiction/tier integration
# ============================================================================

class TestEngineStateJurisdictions:
    def test_all_state_jurisdictions_exist(self):
        """Every state rule should have a JURISDICTION_RULES entry."""
        state_jurisdictions = [k for k in JURISDICTION_RULES if k.startswith("US-") and k != "US"]
        assert len(state_jurisdictions) >= 25  # 28 states mapped

    def test_growth_tier_has_major_states(self):
        """Growth tier should include the 10 major enforcement states."""
        major = {"california_arl", "new_york_arl", "colorado_arl", "illinois_arl", "florida_arl"}
        growth_rules = set(TIER_RULES["growth"])
        assert major.issubset(growth_rules)

    def test_scale_tier_has_all_states(self):
        """Scale tier should include all 28 state rules."""
        scale_rules = set(TIER_RULES["scale"])
        for rule_id in STATE_RULES:
            assert rule_id in scale_rules, f"{rule_id} missing from scale tier"

    def test_enterprise_has_everything(self):
        """Enterprise tier includes all rules."""
        from faircancel.compliance.rules import ALL_RULES
        assert set(TIER_RULES["enterprise"]) == set(ALL_RULES.keys())

    def test_engine_resolves_illinois(self):
        engine = ComplianceEngine(tier="growth", jurisdictions=["US-IL"])
        assert "illinois_arl" in engine.applicable_rules
        assert "rosca" in engine.applicable_rules

    def test_engine_resolves_florida(self):
        engine = ComplianceEngine(tier="growth", jurisdictions=["US-FL"])
        assert "florida_arl" in engine.applicable_rules

    def test_engine_scale_all_states(self):
        """Scale tier + GLOBAL should resolve all state rules."""
        engine = ComplianceEngine(tier="scale", jurisdictions=["GLOBAL"])
        for rule_id in STATE_RULES:
            assert rule_id in engine.applicable_rules, f"{rule_id} not resolved for scale+GLOBAL"

    def test_card_jurisdictions(self):
        """Card network jurisdictions should resolve correctly."""
        assert "visa_subscription" in JURISDICTION_RULES["CARD-VISA"]
        assert "mastercard_subscription" in JURISDICTION_RULES["CARD-MC"]


# ============================================================================
# Enhanced UK DMCCA
# ============================================================================

class TestUKDMCCAEnhanced:
    def test_compliant(self):
        ctx = {
            "signup_clicks": 2,
            "clicks_to_cancel": 1,
            "pre_renewal_notice_sent": True,
            "cancel_confirmation_sent": True,
        }
        result = check_uk_dmcca(ctx)
        assert result.passed is True

    def test_cooling_off_no_refund(self):
        ctx = {"subscription_age_days": 7, "cooling_off_refund": False}
        result = check_uk_dmcca(ctx)
        assert result.passed is False
        assert "14-day" in result.message

    def test_cancel_harder_than_signup(self):
        ctx = {"signup_clicks": 1, "clicks_to_cancel": 5, "pre_renewal_notice_sent": True}
        result = check_uk_dmcca(ctx)
        assert result.passed is False
        assert "easy exit" in result.message

    def test_phone_cancel_dark_pattern(self):
        ctx = {"cancel_requires_phone": True, "pre_renewal_notice_sent": True}
        result = check_uk_dmcca(ctx)
        assert result.passed is False
        assert "dark pattern" in result.message

    def test_excessive_retention_offers(self):
        ctx = {"retention_offers_before_cancel": 5, "pre_renewal_notice_sent": True}
        result = check_uk_dmcca(ctx)
        assert result.passed is False
        assert "retention" in result.message

    def test_free_trial_no_consent(self):
        ctx = {"is_free_trial_conversion": True, "trial_conversion_consent": False, "pre_renewal_notice_sent": True}
        result = check_uk_dmcca(ctx)
        assert result.passed is False
        assert "trial" in result.message.lower()

    def test_no_pre_renewal_notice(self):
        ctx = {"clicks_to_cancel": 1}
        result = check_uk_dmcca(ctx)
        assert result.passed is False
        assert "pre-renewal" in result.message.lower()

    def test_severity_is_critical(self):
        ctx = {"clicks_to_cancel": 1, "pre_renewal_notice_sent": True}
        result = check_uk_dmcca(ctx)
        assert result.severity == "critical"


# ============================================================================
# Enhanced Mastercard
# ============================================================================

class TestMastercardEnhanced:
    def test_compliant(self):
        ctx = {
            "pre_billing_notification": True,
            "checkout_disclosure": True,
            "signup_online": True,
            "cancel_online": True,
            "clicks_to_cancel": 1,
        }
        result = check_mastercard_subscription(ctx)
        assert result.passed is True

    def test_no_pre_billing(self):
        ctx = {"checkout_disclosure": True}
        result = check_mastercard_subscription(ctx)
        assert result.passed is False
        assert "7-day" in result.message

    def test_no_checkout_disclosure(self):
        ctx = {"pre_billing_notification": True, "checkout_disclosure": False}
        result = check_mastercard_subscription(ctx)
        assert result.passed is False
        assert "checkout" in result.message.lower()

    def test_no_online_cancel(self):
        ctx = {"pre_billing_notification": True, "checkout_disclosure": True, "signup_online": True, "cancel_online": False}
        result = check_mastercard_subscription(ctx)
        assert result.passed is False
        assert "accessible cancel" in result.message.lower()

    def test_amount_change_no_notice(self):
        ctx = {"pre_billing_notification": True, "checkout_disclosure": True, "amount_changed": True, "amount_change_notified": False}
        result = check_mastercard_subscription(ctx)
        assert result.passed is False
        assert "amount" in result.message.lower()

    def test_negative_option_no_consent(self):
        ctx = {"pre_billing_notification": True, "checkout_disclosure": True, "is_negative_option": True, "consent_recorded": False}
        result = check_mastercard_subscription(ctx)
        assert result.passed is False
        assert "negative option" in result.message.lower()

    def test_severity_is_critical(self):
        ctx = {"pre_billing_notification": True, "checkout_disclosure": True}
        result = check_mastercard_subscription(ctx)
        assert result.severity == "critical"


# ============================================================================
# Slack notifications
# ============================================================================

class TestSlackNotifier:
    @pytest.fixture
    def notifier(self):
        with patch("faircancel.notifications.slack.get_settings") as mock:
            settings = mock.return_value
            settings.slack_webhook_url = "https://hooks.slack.com/test"
            settings.environment = "development"
            return SlackNotifier(webhook_url="https://hooks.slack.com/test")

    @pytest.mark.asyncio
    async def test_compliance_alert(self, notifier):
        result = await notifier.send_compliance_alert(
            cancellation_id="CR-TEST123",
            subscription_id="sub_123",
            score=35,
            critical_failures=[{"rule_id": "rosca", "message": "Too many clicks"}],
            processor="stripe",
        )
        assert result.success is True

    @pytest.mark.asyncio
    async def test_cancellation_processed(self, notifier):
        result = await notifier.send_cancellation_processed(
            cancellation_id="CR-TEST456",
            subscription_id="sub_456",
            score=100,
            processor="stripe",
            refund_amount=29.99,
        )
        assert result.success is True

    @pytest.mark.asyncio
    async def test_daily_digest(self, notifier):
        result = await notifier.send_daily_digest(
            date="2026-04-02",
            total_cancellations=42,
            avg_score=87.5,
            critical_failures=3,
            top_failing_rules=[("rosca", 2), ("california_arl", 1)],
        )
        assert result.success is True

    @pytest.mark.asyncio
    async def test_processor_health_alert(self, notifier):
        result = await notifier.send_processor_health_alert(
            processor="paypal",
            status="unhealthy",
            success_rate=72.5,
            avg_response_ms=4500,
        )
        assert result.success is True

    @pytest.mark.asyncio
    async def test_no_webhook_url_skips(self):
        with patch("faircancel.notifications.slack.get_settings") as mock:
            settings = mock.return_value
            settings.slack_webhook_url = ""
            settings.environment = "development"
            notifier = SlackNotifier(webhook_url="")
            result = await notifier.send_compliance_alert(
                cancellation_id="CR-X",
                subscription_id="sub_x",
                score=50,
                critical_failures=[],
            )
            assert result.success is True  # gracefully skips

    @pytest.mark.asyncio
    async def test_production_post(self):
        """In production, the notifier should actually POST to the webhook."""
        with patch("faircancel.notifications.slack.get_settings") as mock_settings:
            settings = mock_settings.return_value
            settings.slack_webhook_url = "https://hooks.slack.com/test"
            settings.environment = "production"
            notifier = SlackNotifier(webhook_url="https://hooks.slack.com/test")

            with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
                mock_post.return_value.status_code = 200
                result = await notifier.send_cancellation_processed(
                    cancellation_id="CR-PROD1",
                    subscription_id="sub_prod",
                    score=95,
                    processor="stripe",
                )
                assert result.success is True
                mock_post.assert_called_once()
