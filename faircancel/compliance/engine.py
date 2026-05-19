"""Compliance Rule Engine — evaluates cancellation requests against all applicable rules.

The engine determines which rules apply based on jurisdiction and company tier,
runs all applicable checks, and produces a compliance score (0-100).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from faircancel.compliance.rules import ALL_RULES
from faircancel.compliance.rules.federal import RuleCheck
from faircancel.compliance.rules.states import STATE_RULES

# US state ARL rule IDs — used when jurisdiction "US" is selected (nationwide scope)
_US_STATE_RULE_IDS = frozenset(STATE_RULES.keys())


# All state rule IDs for convenience
_ALL_STATE_RULES = [
    "california_arl", "new_york_arl", "colorado_arl", "illinois_arl",
    "virginia_arl", "oregon_arl", "florida_arl", "connecticut_arl",
    "georgia_arl", "north_carolina_arl", "dc_arl", "hawaii_arl",
    "iowa_arl", "louisiana_arl", "maine_arl", "minnesota_arl",
    "montana_arl", "nebraska_arl", "nevada_arl", "new_hampshire_arl",
    "new_mexico_arl", "north_dakota_arl", "ohio_arl", "rhode_island_arl",
    "tennessee_arl", "vermont_arl", "wisconsin_arl", "maryland_arl",
]

# Top-enforcement states (highest penalties / most active AGs)
_MAJOR_STATE_RULES = [
    "california_arl", "new_york_arl", "colorado_arl", "illinois_arl",
    "florida_arl", "virginia_arl", "oregon_arl", "connecticut_arl",
    "georgia_arl", "north_carolina_arl",
]

# Which rules apply to which tiers
TIER_RULES = {
    "starter": ["rosca", "ftc_section5", "california_arl"],
    "growth": [
        "rosca", "ftc_section5",
        *_MAJOR_STATE_RULES,
        "eu_dsa_withdrawal", "gdpr_art17",
    ],
    "scale": [
        "rosca", "ftc_section5",
        *_ALL_STATE_RULES,
        "eu_dsa_withdrawal", "gdpr_art17", "uk_dmcca",
        "visa_subscription", "mastercard_subscription",
    ],
    "enterprise": list(ALL_RULES.keys()),
}

# Which rules apply per jurisdiction (additional filtering)
_FEDERAL_US = ["rosca", "ftc_section5"]

JURISDICTION_RULES = {
    "US":    _FEDERAL_US,
    "US-CA": [*_FEDERAL_US, "california_arl"],
    "US-NY": [*_FEDERAL_US, "new_york_arl"],
    "US-CO": [*_FEDERAL_US, "colorado_arl"],
    "US-IL": [*_FEDERAL_US, "illinois_arl"],
    "US-VA": [*_FEDERAL_US, "virginia_arl"],
    "US-OR": [*_FEDERAL_US, "oregon_arl"],
    "US-FL": [*_FEDERAL_US, "florida_arl"],
    "US-CT": [*_FEDERAL_US, "connecticut_arl"],
    "US-GA": [*_FEDERAL_US, "georgia_arl"],
    "US-NC": [*_FEDERAL_US, "north_carolina_arl"],
    "US-DC": [*_FEDERAL_US, "dc_arl"],
    "US-HI": [*_FEDERAL_US, "hawaii_arl"],
    "US-IA": [*_FEDERAL_US, "iowa_arl"],
    "US-LA": [*_FEDERAL_US, "louisiana_arl"],
    "US-ME": [*_FEDERAL_US, "maine_arl"],
    "US-MN": [*_FEDERAL_US, "minnesota_arl"],
    "US-MT": [*_FEDERAL_US, "montana_arl"],
    "US-NE": [*_FEDERAL_US, "nebraska_arl"],
    "US-NV": [*_FEDERAL_US, "nevada_arl"],
    "US-NH": [*_FEDERAL_US, "new_hampshire_arl"],
    "US-NM": [*_FEDERAL_US, "new_mexico_arl"],
    "US-ND": [*_FEDERAL_US, "north_dakota_arl"],
    "US-OH": [*_FEDERAL_US, "ohio_arl"],
    "US-RI": [*_FEDERAL_US, "rhode_island_arl"],
    "US-TN": [*_FEDERAL_US, "tennessee_arl"],
    "US-VT": [*_FEDERAL_US, "vermont_arl"],
    "US-WI": [*_FEDERAL_US, "wisconsin_arl"],
    "US-MD": [*_FEDERAL_US, "maryland_arl"],
    "EU":    ["eu_dsa_withdrawal", "gdpr_art17"],
    "UK":    ["uk_dmcca"],
    "CARD-VISA": ["visa_subscription"],
    "CARD-MC":   ["mastercard_subscription"],
    "GLOBAL": list(ALL_RULES.keys()),
}


@dataclass
class ComplianceResult:
    """Result of running all applicable compliance checks."""
    checks: list[RuleCheck] = field(default_factory=list)
    score: int = 100  # 0-100
    passed: bool = True
    critical_failures: list[RuleCheck] = field(default_factory=list)
    warnings: list[RuleCheck] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "score": self.score,
            "passed": self.passed,
            "total_checks": len(self.checks),
            "critical_failures": len(self.critical_failures),
            "warnings": len(self.warnings),
            "checks": {c.rule_id: {"rule_id": c.rule_id, "name": c.name, "jurisdiction": c.jurisdiction, "passed": c.passed, "message": c.message, "severity": c.severity} for c in self.checks},
        }


class ComplianceEngine:
    """Evaluates cancellation requests against applicable compliance rules.

    Args:
        tier: Company tier (starter/growth/scale/enterprise)
        jurisdictions: List of applicable jurisdictions
    """

    def __init__(self, tier: str = "starter", jurisdictions: list[str] | None = None):
        self._tier = tier
        self._jurisdictions = jurisdictions or ["US"]
        self._applicable_rules = self._resolve_rules()

    def _resolve_rules(self) -> dict[str, callable]:
        """Determine which rules apply based on tier and jurisdiction.

        **Tier** caps which rules the subscription may evaluate (TIER_RULES).

        **Jurisdictions** narrow by geography: explicit codes (``US-CA``, ``EU``,
        ``CARD-VISA``, …) union their rule sets from JURISDICTION_RULES.

        **Special case — ``US``:** Selecting ``US`` means operating under US
        federal law *and* any US state ARL checks included in the current tier
        (e.g. Growth → major states; Scale → all mapped states). EU/UK/card
        network rules still require their respective jurisdiction codes.
        """
        tier_rules = set(TIER_RULES.get(self._tier, TIER_RULES["starter"]))

        jurisdiction_rules: set[str] = set()
        for j in self._jurisdictions:
            jurisdiction_rules.update(JURISDICTION_RULES.get(j, ()))

        # Nationwide US: federal (via JURISDICTION_RULES["US"] in the loop) plus
        # every US state rule the tier entitles — not only ROSCA/FTC.
        if "US" in self._jurisdictions:
            jurisdiction_rules.update(tier_rules & _US_STATE_RULE_IDS)

        if not jurisdiction_rules:
            applicable_ids = tier_rules
        else:
            applicable_ids = tier_rules & jurisdiction_rules

        return {rid: ALL_RULES[rid] for rid in applicable_ids if rid in ALL_RULES}

    def evaluate(self, context: dict) -> ComplianceResult:
        """Run all applicable rules against a cancellation context.

        Args:
            context: Dict with cancellation metadata:
                - clicks_to_cancel: int
                - time_to_cancel_seconds: int
                - signup_clicks: int
                - consent_recorded: bool
                - terms_disclosed: bool
                - cancel_online: bool
                - signup_online: bool
                - data_deletion_scheduled: bool
                - ... (see individual rules for full list)

        Returns:
            ComplianceResult with score, pass/fail, and individual check results
        """
        result = ComplianceResult()

        for rule_id, check_fn in self._applicable_rules.items():
            check = check_fn(context)
            result.checks.append(check)

            if not check.passed:
                if check.severity == "critical":
                    result.critical_failures.append(check)
                else:
                    result.warnings.append(check)

        # Score calculation:
        # - Start at 100
        # - Each critical failure: -25 points
        # - Each warning: -10 points
        # - Minimum: 0
        if result.checks:
            deduction = len(result.critical_failures) * 25 + len(result.warnings) * 10
            result.score = max(0, 100 - deduction)

        result.passed = len(result.critical_failures) == 0
        return result

    @property
    def applicable_rules(self) -> list[str]:
        return list(self._applicable_rules.keys())
