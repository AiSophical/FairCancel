"""EU and UK compliance rules — DSA, GDPR Art.17, UK DMCCA."""

from __future__ import annotations
from faircancel.compliance.rules.federal import RuleCheck


def check_eu_dsa_withdrawal(ctx: dict) -> RuleCheck:
    """EU Consumer Rights Directive — Withdrawal Button (Directive 2023/2673).

    Amends Directive 2011/83/EU to require a prominent "withdrawal button"
    for any contract concluded through an online interface.
    Deadline: June 19, 2026.
    Requirement: Cancellation must be as easy as subscription signup.
    Note: Often misattributed to the DSA; this is Consumer Rights Directive.
    """
    issues = []

    signup_steps = ctx.get("signup_clicks", 1)
    cancel_steps = ctx.get("clicks_to_cancel", 1)

    if cancel_steps > signup_steps:
        issues.append(
            f"Cancel requires {cancel_steps} clicks vs {signup_steps} for signup — "
            "EU Consumer Rights Directive requires cancel as easy as signup"
        )

    passed = len(issues) == 0
    return RuleCheck(
        rule_id="eu_dsa_withdrawal",
        name="EU Consumer Rights Directive — Withdrawal Button (2023/2673)",
        jurisdiction="EU",
        passed=passed,
        message="; ".join(issues) if issues else "Compliant",
        severity="critical",
    )


def check_gdpr_art17(ctx: dict) -> RuleCheck:
    """GDPR Article 17 — Right to Erasure.

    Upon cancellation, personal data must be deleted within 30 days
    (unless legal retention requirements override).
    """
    issues = []

    if not ctx.get("data_deletion_scheduled"):
        issues.append("Data deletion not scheduled after cancellation — GDPR Art.17 requires erasure within 30 days")

    if ctx.get("data_deletion_days") and ctx["data_deletion_days"] > 30:
        issues.append(
            f"Data deletion scheduled in {ctx['data_deletion_days']} days — exceeds GDPR 30-day limit"
        )

    passed = len(issues) == 0
    return RuleCheck(
        rule_id="gdpr_art17",
        name="GDPR Article 17 — Right to Erasure",
        jurisdiction="EU",
        passed=passed,
        message="; ".join(issues) if issues else "Compliant",
        severity="critical",
    )


def check_uk_dmcca(ctx: dict) -> RuleCheck:
    """UK Digital Markets, Competition and Consumers Act (DMCCA).

    Subscription provisions (Part 4) — effective Autumn 2026.
    Requirements:
    - 14-day cooling-off period for new subscriptions (full refund)
    - Easy exit: cancel must be no harder than signup
    - Pre-renewal reminder notice required
    - No dark patterns or friction in cancel flow
    - Confirmation email after cancellation
    - Free trial → paid conversion requires explicit consent
    Penalty: Up to 10% of global turnover (CMA enforcement).
    """
    issues = []

    # Cooling-off period: 14 days, full refund required
    if ctx.get("subscription_age_days") and ctx["subscription_age_days"] <= 14:
        if not ctx.get("cooling_off_refund"):
            issues.append("Subscription within 14-day cooling-off period — full refund required under UK DMCCA")

    # Easy exit: cancel no harder than signup
    signup_clicks = ctx.get("signup_clicks", 1)
    cancel_clicks = ctx.get("clicks_to_cancel", 1)
    if cancel_clicks > signup_clicks + 1:
        issues.append(
            f"Cancel ({cancel_clicks} clicks) significantly harder than signup ({signup_clicks}) — "
            "DMCCA requires easy exit"
        )

    if cancel_clicks > 2:
        issues.append("Cancel requires >2 clicks — may not meet UK DMCCA easy exit requirement")

    # Pre-renewal reminder
    if not ctx.get("pre_renewal_notice_sent"):
        issues.append("No pre-renewal reminder — DMCCA requires notice before automatic renewal")

    # Dark pattern check
    if ctx.get("cancel_requires_phone"):
        issues.append("Phone-only cancel is a friction barrier — DMCCA prohibits dark patterns in exit flow")

    if (ctx.get("retention_offers_before_cancel") or 0) > 2:
        issues.append("Excessive retention offers before cancel — DMCCA prohibits exit friction")

    # Cancellation confirmation
    if not ctx.get("cancel_confirmation_sent", False):
        issues.append("No cancellation confirmation sent — DMCCA requires post-cancel confirmation")

    # Free trial conversion
    if ctx.get("is_free_trial_conversion") and not ctx.get("trial_conversion_consent"):
        issues.append("Free trial → paid without explicit consent — DMCCA requires opt-in for conversion")

    passed = len(issues) == 0
    return RuleCheck(
        rule_id="uk_dmcca",
        name="UK DMCCA — Subscription Easy Exit",
        jurisdiction="UK",
        passed=passed,
        message="; ".join(issues) if issues else "Compliant",
        severity="critical",
    )


EU_UK_RULES = {
    "eu_dsa_withdrawal": check_eu_dsa_withdrawal,
    "gdpr_art17": check_gdpr_art17,
    "uk_dmcca": check_uk_dmcca,
}
