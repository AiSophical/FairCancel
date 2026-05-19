"""Card network subscription compliance rules — Visa, Mastercard."""

from __future__ import annotations
from faircancel.compliance.rules.federal import RuleCheck


def check_visa_subscription(ctx: dict) -> RuleCheck:
    """Visa Subscription Transaction Rules.

    April 2026 update primarily affects issuers (subscription management controls,
    cardholder stop options). Merchant requirements (consent on stored credentials,
    free trial disclosure) have been active since 2020-2022.
    Requirements for merchants:
    - Clear subscription disclosure at checkout
    - Transaction receipt with cancel instructions
    - Negative option billing restrictions
    Penalty: Non-compliance assessment, merchant account suspension.
    """
    issues = []

    if not ctx.get("checkout_disclosure"):
        issues.append("No subscription disclosure at checkout — Visa requires clear terms")

    if not ctx.get("receipt_includes_cancel_instructions"):
        issues.append("Transaction receipt missing cancel instructions — required by Visa rules")

    passed = len(issues) == 0
    return RuleCheck(
        rule_id="visa_subscription",
        name="Visa Subscription Transaction Rules",
        jurisdiction="CARD-VISA",
        passed=passed,
        message="; ".join(issues) if issues else "Compliant",
        severity="critical",
    )


def check_mastercard_subscription(ctx: dict) -> RuleCheck:
    """Mastercard Recurring Payment Rules (Standards Manual, Section 5.11).

    Requirements:
    - Pre-billing notification at least 7 days before charge
    - Clear disclosure of recurring nature at checkout
    - Easy cancellation mechanism (online if signup was online)
    - Transaction amount disclosure (if amount changes)
    - Negative option billing: explicit cardholder consent
    Penalty: Non-compliance assessment fees, account monitoring, merchant termination.
    Effective: Updated April 2026.
    """
    issues = []

    # Pre-billing notification
    if not ctx.get("pre_billing_notification"):
        issues.append("No pre-billing notification — Mastercard requires 7-day advance notice")

    # Checkout disclosure
    if not ctx.get("checkout_disclosure"):
        issues.append("No recurring payment disclosure at checkout — Mastercard requires clear terms")

    # Easy cancel
    if ctx.get("signup_online") and not ctx.get("cancel_online"):
        issues.append("Online signup without online cancel — Mastercard requires accessible cancel")

    if (ctx.get("clicks_to_cancel") or 1) > 3:
        issues.append("Cancel requires >3 clicks — Mastercard requires easy cancellation")

    # Amount change notification
    if ctx.get("amount_changed") and not ctx.get("amount_change_notified"):
        issues.append("Recurring amount changed without notification — Mastercard requires disclosure")

    # Negative option consent
    if ctx.get("is_negative_option") and not ctx.get("consent_recorded"):
        issues.append("Negative option billing without explicit consent — Mastercard prohibits this")

    passed = len(issues) == 0
    return RuleCheck(
        rule_id="mastercard_subscription",
        name="Mastercard Recurring Payment Rules",
        jurisdiction="CARD-MC",
        passed=passed,
        message="; ".join(issues) if issues else "Compliant",
        severity="critical",
    )


CARD_NETWORK_RULES = {
    "visa_subscription": check_visa_subscription,
    "mastercard_subscription": check_mastercard_subscription,
}
