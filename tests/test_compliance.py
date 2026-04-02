"""Tests for the Compliance Rule Engine."""

import pytest
from subguard.compliance.engine import ComplianceEngine
from subguard.compliance.rules.federal import check_rosca, check_ftc_section5
from subguard.compliance.rules.states import check_california_arl
from subguard.compliance.rules.eu_uk import check_eu_dsa_withdrawal, check_gdpr_art17
from subguard.compliance.rules.card_networks import check_visa_subscription


# --- Individual rule tests ---

class TestROSCA:
    def test_compliant_cancel(self):
        ctx = {
            "clicks_to_cancel": 1,
            "time_to_cancel_seconds": 30,
            "consent_recorded": True,
            "terms_disclosed": True,
        }
        result = check_rosca(ctx)
        assert result.passed is True
        assert result.rule_id == "rosca"

    def test_too_many_clicks(self):
        ctx = {"clicks_to_cancel": 5, "consent_recorded": True, "terms_disclosed": True}
        result = check_rosca(ctx)
        assert result.passed is False
        assert "more than 2 clicks" in result.message

    def test_too_slow(self):
        ctx = {
            "clicks_to_cancel": 1,
            "time_to_cancel_seconds": 300,
            "consent_recorded": True,
            "terms_disclosed": True,
        }
        result = check_rosca(ctx)
        assert result.passed is False
        assert ">120s" in result.message

    def test_no_consent(self):
        ctx = {"clicks_to_cancel": 1, "consent_recorded": False, "terms_disclosed": True}
        result = check_rosca(ctx)
        assert result.passed is False

    def test_no_terms_disclosure(self):
        ctx = {"clicks_to_cancel": 1, "consent_recorded": True, "terms_disclosed": False}
        result = check_rosca(ctx)
        assert result.passed is False


class TestFTCSection5:
    def test_compliant(self):
        ctx = {"clicks_to_cancel": 1, "signup_clicks": 1}
        result = check_ftc_section5(ctx)
        assert result.passed is True

    def test_dark_pattern_more_steps(self):
        ctx = {"clicks_to_cancel": 5, "signup_clicks": 1}
        result = check_ftc_section5(ctx)
        assert result.passed is False
        assert "dark pattern" in result.message

    def test_phone_required(self):
        ctx = {"cancel_requires_phone": True}
        result = check_ftc_section5(ctx)
        assert result.passed is False

    def test_excessive_retention(self):
        ctx = {"retention_offers_before_cancel": 5}
        result = check_ftc_section5(ctx)
        assert result.passed is False


class TestCaliforniaARL:
    def test_compliant(self):
        ctx = {
            "signup_online": True,
            "cancel_online": True,
            "renewal_terms_disclosed": True,
            "enrollment_confirmation_sent": True,
        }
        result = check_california_arl(ctx)
        assert result.passed is True

    def test_no_online_cancel(self):
        ctx = {
            "signup_online": True,
            "cancel_online": False,
            "renewal_terms_disclosed": True,
            "enrollment_confirmation_sent": True,
        }
        result = check_california_arl(ctx)
        assert result.passed is False
        assert "same-channel" in result.message

    def test_phone_only(self):
        ctx = {"signup_online": True, "cancel_requires_phone": True}
        result = check_california_arl(ctx)
        assert result.passed is False


class TestEUDSA:
    def test_compliant(self):
        ctx = {"signup_clicks": 2, "clicks_to_cancel": 1}
        result = check_eu_dsa_withdrawal(ctx)
        assert result.passed is True

    def test_cancel_harder_than_signup(self):
        ctx = {"signup_clicks": 1, "clicks_to_cancel": 3}
        result = check_eu_dsa_withdrawal(ctx)
        assert result.passed is False


class TestGDPR:
    def test_compliant(self):
        ctx = {"data_deletion_scheduled": True, "data_deletion_days": 15}
        result = check_gdpr_art17(ctx)
        assert result.passed is True

    def test_no_deletion(self):
        ctx = {"data_deletion_scheduled": False}
        result = check_gdpr_art17(ctx)
        assert result.passed is False

    def test_too_slow_deletion(self):
        ctx = {"data_deletion_scheduled": True, "data_deletion_days": 45}
        result = check_gdpr_art17(ctx)
        assert result.passed is False


class TestVisa:
    def test_compliant(self):
        ctx = {"checkout_disclosure": True, "receipt_includes_cancel_instructions": True}
        result = check_visa_subscription(ctx)
        assert result.passed is True

    def test_no_disclosure(self):
        ctx = {"checkout_disclosure": False}
        result = check_visa_subscription(ctx)
        assert result.passed is False


# --- Engine tests ---

class TestComplianceEngine:
    def test_starter_tier_rules(self):
        engine = ComplianceEngine(tier="starter", jurisdictions=["US"])
        rules = engine.applicable_rules
        assert "rosca" in rules
        assert "ftc_section5" in rules

    def test_starter_ca(self):
        engine = ComplianceEngine(tier="starter", jurisdictions=["US-CA"])
        rules = engine.applicable_rules
        assert "california_arl" in rules

    def test_growth_tier_includes_eu(self):
        engine = ComplianceEngine(tier="growth", jurisdictions=["EU"])
        rules = engine.applicable_rules
        assert "eu_dsa_withdrawal" in rules
        assert "gdpr_art17" in rules

    def test_scale_tier_includes_visa(self):
        engine = ComplianceEngine(tier="scale", jurisdictions=["GLOBAL"])
        rules = engine.applicable_rules
        assert "visa_subscription" in rules

    def test_full_compliant_evaluation(self):
        engine = ComplianceEngine(tier="starter", jurisdictions=["US"])
        ctx = {
            "clicks_to_cancel": 1,
            "time_to_cancel_seconds": 10,
            "consent_recorded": True,
            "terms_disclosed": True,
        }
        result = engine.evaluate(ctx)
        assert result.passed is True
        assert result.score == 100
        assert len(result.critical_failures) == 0

    def test_failing_evaluation(self):
        engine = ComplianceEngine(tier="starter", jurisdictions=["US"])
        ctx = {
            "clicks_to_cancel": 10,
            "time_to_cancel_seconds": 300,
            "consent_recorded": False,
            "terms_disclosed": False,
            "cancel_requires_phone": True,
        }
        result = engine.evaluate(ctx)
        assert result.passed is False
        assert result.score <= 50
        assert len(result.critical_failures) > 0

    def test_score_calculation(self):
        engine = ComplianceEngine(tier="starter", jurisdictions=["US-CA"])
        ctx = {
            "clicks_to_cancel": 1,
            "consent_recorded": True,
            "terms_disclosed": True,
            "signup_online": True,
            "cancel_online": True,
            "renewal_terms_disclosed": True,
            "enrollment_confirmation_sent": True,
        }
        result = engine.evaluate(ctx)
        assert result.score == 100
