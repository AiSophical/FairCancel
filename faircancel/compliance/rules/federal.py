"""Federal US compliance rules — ROSCA + FTC Section 5.

ROSCA is the primary enforcement mechanism since the FTC Click-to-Cancel
rule was vacated by the Eighth Circuit on July 8, 2025.
Penalties: $53,088/violation/day (2025 rate, adjusted annually).
"""

from __future__ import annotations
from dataclasses import dataclass


@dataclass
class RuleCheck:
    rule_id: str
    name: str
    jurisdiction: str
    passed: bool
    message: str
    severity: str  # critical / warning / info


def check_rosca(ctx: dict) -> RuleCheck:
    """ROSCA — Restore Online Shoppers' Confidence Act.

    Requirements:
    1. Clear disclosure of material terms before billing
    2. Express informed consent before charges
    3. Simple mechanism to stop recurring charges
    Data retention: 3 years minimum.
    """
    issues = []

    if (ctx.get("clicks_to_cancel") or 1) > 2:
        issues.append("Cancel requires more than 2 clicks — may violate 'simple mechanism' requirement")

    if (ctx.get("time_to_cancel_seconds") or 0) > 120:
        issues.append("Cancel flow takes >120s — may not qualify as 'simple mechanism'")

    if not ctx.get("consent_recorded"):
        issues.append("No record of express informed consent at signup")

    if not ctx.get("terms_disclosed"):
        issues.append("No record of material terms disclosure before billing")

    passed = len(issues) == 0
    return RuleCheck(
        rule_id="rosca",
        name="ROSCA (Restore Online Shoppers' Confidence Act)",
        jurisdiction="US-Federal",
        passed=passed,
        message="; ".join(issues) if issues else "Compliant",
        severity="critical",
    )


def check_ftc_section5(ctx: dict) -> RuleCheck:
    """FTC Act Section 5 — Unfair or Deceptive Acts or Practices.

    Broad authority. The FTC uses this to enforce against dark patterns
    in subscription cancellation flows even without the Click-to-Cancel rule.
    """
    issues = []

    if (ctx.get("clicks_to_cancel") or 1) > 1 and (ctx.get("signup_clicks") or 1) == 1:
        issues.append("Cancel flow has more steps than signup — potential dark pattern")

    if (ctx.get("retention_offers_before_cancel") or 0) > 2:
        issues.append("Excessive retention offers before allowing cancel — potential dark pattern")

    if ctx.get("cancel_requires_phone"):
        issues.append("Requiring phone call to cancel is a dark pattern per FTC enforcement")

    passed = len(issues) == 0
    return RuleCheck(
        rule_id="ftc_section5",
        name="FTC Act Section 5 — Unfair/Deceptive Practices",
        jurisdiction="US-Federal",
        passed=passed,
        message="; ".join(issues) if issues else "Compliant",
        severity="critical",
    )


FEDERAL_RULES = {
    "rosca": check_rosca,
    "ftc_section5": check_ftc_section5,
}
