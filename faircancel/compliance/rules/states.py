"""US state-level auto-renewal and subscription compliance rules.

27 states have active auto-renewal laws as of 2026.
Each check function validates a cancellation context against that state's
specific requirements and returns a RuleCheck.
"""

from __future__ import annotations
from faircancel.compliance.rules.federal import RuleCheck


# ---------------------------------------------------------------------------
# 1. California — Bus. & Prof. Code 17600-17606 (ARL)
# ---------------------------------------------------------------------------
def check_california_arl(ctx: dict) -> RuleCheck:
    """California Automatic Renewal Law (Bus. & Prof. Code 17600-17606).

    Requirements:
    - Clear and conspicuous disclosure of auto-renewal terms
    - Affirmative consent before charging
    - Online cancellation mechanism (if signup was online)
    - Acknowledgment/confirmation after enrollment
    Penalty: $2,500/violation.
    Effective: Updated July 2025.
    """
    issues = []

    if ctx.get("signup_online") and not ctx.get("cancel_online"):
        issues.append("Signup was online but cancel is not available online — CA ARL requires same-channel cancel")

    if not ctx.get("renewal_terms_disclosed"):
        issues.append("Auto-renewal terms not clearly disclosed at signup")

    if not ctx.get("enrollment_confirmation_sent"):
        issues.append("No enrollment confirmation sent to consumer")

    if ctx.get("cancel_requires_phone"):
        issues.append("Phone-only cancel violates CA ARL for online signups")

    passed = len(issues) == 0
    return RuleCheck(
        rule_id="california_arl",
        name="California Automatic Renewal Law (ARL)",
        jurisdiction="US-CA",
        passed=passed,
        message="; ".join(issues) if issues else "Compliant",
        severity="critical",
    )


# ---------------------------------------------------------------------------
# 2. New York — General Business Law Article 29-BB
# ---------------------------------------------------------------------------
def check_new_york_arl(ctx: dict) -> RuleCheck:
    """New York General Business Law Article 29-BB.

    Requirements:
    - Clear disclosure before auto-renewal
    - Notice before renewal (15-30 days)
    - Easy cancellation mechanism
    Effective: November 2025.
    """
    issues = []

    if (ctx.get("clicks_to_cancel") or 1) > 2:
        issues.append("Cancel requires >2 clicks — may not qualify as 'easy' under NY GBL")

    if not ctx.get("pre_renewal_notice_sent"):
        issues.append("No pre-renewal notice sent (NY requires 15-30 days before renewal)")

    passed = len(issues) == 0
    return RuleCheck(
        rule_id="new_york_arl",
        name="New York GBL Article 29-BB",
        jurisdiction="US-NY",
        passed=passed,
        message="; ".join(issues) if issues else "Compliant",
        severity="warning",
    )


# ---------------------------------------------------------------------------
# 3. Colorado — HB21-1239
# ---------------------------------------------------------------------------
def check_colorado_arl(ctx: dict) -> RuleCheck:
    """Colorado HB21-1239 — cancel must be same method as signup."""
    issues = []

    signup_method = ctx.get("signup_method", "online")
    cancel_method = ctx.get("cancel_method", "online")

    if signup_method == "online" and cancel_method not in ("online", "api", "widget"):
        issues.append("Cancel method differs from signup method — CO requires same-channel")

    passed = len(issues) == 0
    return RuleCheck(
        rule_id="colorado_arl",
        name="Colorado Auto-Renewal Law (HB21-1239)",
        jurisdiction="US-CO",
        passed=passed,
        message="; ".join(issues) if issues else "Compliant",
        severity="warning",
    )


# ---------------------------------------------------------------------------
# 4. Illinois — 815 ILCS 601 (Automatic Contract Renewal Act)
# ---------------------------------------------------------------------------
def check_illinois_arl(ctx: dict) -> RuleCheck:
    """Illinois Automatic Contract Renewal Act (815 ILCS 601).

    Requirements:
    - Clear and conspicuous disclosure of renewal terms
    - Written or electronic confirmation of renewal terms
    - Cancellation mechanism disclosed at time of enrollment
    - Max 3 clicks to cancel
    Penalty: Violation of Consumer Fraud Act — $50K/violation.
    Effective: January 2024.
    """
    issues = []

    if not ctx.get("renewal_terms_disclosed"):
        issues.append("Auto-renewal terms not disclosed — IL ACRA requires clear disclosure")

    if not ctx.get("enrollment_confirmation_sent"):
        issues.append("No confirmation of renewal terms sent — IL requires written/electronic confirmation")

    if not ctx.get("cancel_method_disclosed"):
        issues.append("Cancellation method not disclosed at enrollment — IL ACRA requires disclosure")

    if (ctx.get("clicks_to_cancel") or 1) > 3:
        issues.append("Cancel requires >3 clicks — IL ACRA requires reasonable cancel mechanism")

    passed = len(issues) == 0
    return RuleCheck(
        rule_id="illinois_arl",
        name="Illinois Automatic Contract Renewal Act",
        jurisdiction="US-IL",
        passed=passed,
        message="; ".join(issues) if issues else "Compliant",
        severity="critical",
    )


# ---------------------------------------------------------------------------
# 5. Virginia — Virginia Consumer Protection Act § 59.1-207.45+
# ---------------------------------------------------------------------------
def check_virginia_arl(ctx: dict) -> RuleCheck:
    """Virginia Consumer Protection Act — Auto-renewal provisions.

    Requirements:
    - Pre-renewal notice 30 days before renewal
    - Clear disclosure of renewal terms
    - Online cancel if online signup
    Effective: July 2025.
    """
    issues = []

    if not ctx.get("pre_renewal_notice_sent"):
        issues.append("No pre-renewal notice — VA requires 30-day advance notice")

    if not ctx.get("renewal_terms_disclosed"):
        issues.append("Renewal terms not disclosed — VA CPA requires clear disclosure")

    if ctx.get("signup_online") and not ctx.get("cancel_online"):
        issues.append("Online signup but no online cancel — VA requires same-channel")

    passed = len(issues) == 0
    return RuleCheck(
        rule_id="virginia_arl",
        name="Virginia Consumer Protection Act — Auto-Renewal",
        jurisdiction="US-VA",
        passed=passed,
        message="; ".join(issues) if issues else "Compliant",
        severity="warning",
    )


# ---------------------------------------------------------------------------
# 6. Oregon — ORS 646A.295
# ---------------------------------------------------------------------------
def check_oregon_arl(ctx: dict) -> RuleCheck:
    """Oregon ORS 646A.295 — Automatic renewal safeguards.

    Requirements:
    - Clear disclosure of auto-renewal terms
    - Same-channel cancellation
    - Confirmation of enrollment terms
    Effective: January 2024.
    """
    issues = []

    if not ctx.get("renewal_terms_disclosed"):
        issues.append("Renewal terms not disclosed — OR ORS 646A.295 requires clear disclosure")

    signup_method = ctx.get("signup_method", "online")
    cancel_method = ctx.get("cancel_method", "online")
    if signup_method == "online" and cancel_method not in ("online", "api", "widget"):
        issues.append("Cancel method differs from signup — OR requires same-channel cancel")

    if not ctx.get("enrollment_confirmation_sent"):
        issues.append("No enrollment confirmation — OR requires confirmation of renewal terms")

    passed = len(issues) == 0
    return RuleCheck(
        rule_id="oregon_arl",
        name="Oregon Auto-Renewal Safeguards (ORS 646A.295)",
        jurisdiction="US-OR",
        passed=passed,
        message="; ".join(issues) if issues else "Compliant",
        severity="warning",
    )


# ---------------------------------------------------------------------------
# 7. Florida — FL Stat § 501.165
# ---------------------------------------------------------------------------
def check_florida_arl(ctx: dict) -> RuleCheck:
    """Florida Automatic Renewal Law (FL Stat § 501.165).

    Requirements:
    - Clear and conspicuous disclosure before enrollment
    - Easy cancel mechanism
    - No phone-only cancel for online signups
    Penalty: Deceptive/unfair trade practice — $10K/violation.
    Effective: July 2025.
    """
    issues = []

    if not ctx.get("renewal_terms_disclosed"):
        issues.append("Renewal terms not disclosed — FL § 501.165 requires clear disclosure")

    if ctx.get("cancel_requires_phone") and ctx.get("signup_online"):
        issues.append("Phone-only cancel for online signup — FL requires accessible cancel mechanism")

    if (ctx.get("clicks_to_cancel") or 1) > 3:
        issues.append("Cancel requires >3 clicks — FL requires easy cancellation")

    passed = len(issues) == 0
    return RuleCheck(
        rule_id="florida_arl",
        name="Florida Automatic Renewal Law",
        jurisdiction="US-FL",
        passed=passed,
        message="; ".join(issues) if issues else "Compliant",
        severity="critical",
    )


# ---------------------------------------------------------------------------
# 8. Connecticut — CT Gen Stat § 42-228+
# ---------------------------------------------------------------------------
def check_connecticut_arl(ctx: dict) -> RuleCheck:
    """Connecticut Auto-Renewal Law (CT Gen Stat § 42-228).

    Requirements:
    - Pre-renewal notice 30-60 days before renewal
    - Full refund within 60 days if terms not properly disclosed
    - Clear disclosure at enrollment
    Effective: October 2024.
    """
    issues = []

    if not ctx.get("pre_renewal_notice_sent"):
        issues.append("No pre-renewal notice — CT requires 30-60 day advance notice")

    if not ctx.get("renewal_terms_disclosed"):
        issues.append("Renewal terms not disclosed — CT § 42-228 requires clear disclosure")

    passed = len(issues) == 0
    return RuleCheck(
        rule_id="connecticut_arl",
        name="Connecticut Auto-Renewal Law",
        jurisdiction="US-CT",
        passed=passed,
        message="; ".join(issues) if issues else "Compliant",
        severity="warning",
    )


# ---------------------------------------------------------------------------
# 9. Georgia — OCGA § 13-12-3
# ---------------------------------------------------------------------------
def check_georgia_arl(ctx: dict) -> RuleCheck:
    """Georgia Fair Business Practices Act — Auto-renewal (OCGA § 13-12-3).

    Requirements:
    - Disclosure of renewal terms at enrollment
    - Cancel method must be disclosed
    - Cannot impose unreasonable barriers to cancel
    Effective: July 2023.
    """
    issues = []

    if not ctx.get("renewal_terms_disclosed"):
        issues.append("Renewal terms not disclosed — GA OCGA § 13-12-3 requires disclosure")

    if not ctx.get("cancel_method_disclosed"):
        issues.append("Cancel method not disclosed at enrollment — GA requires disclosure")

    if ctx.get("cancel_requires_phone") and ctx.get("signup_online"):
        issues.append("Phone-only cancel is an unreasonable barrier — GA fair practices")

    passed = len(issues) == 0
    return RuleCheck(
        rule_id="georgia_arl",
        name="Georgia Auto-Renewal Disclosure",
        jurisdiction="US-GA",
        passed=passed,
        message="; ".join(issues) if issues else "Compliant",
        severity="warning",
    )


# ---------------------------------------------------------------------------
# 10. North Carolina — G.S. § 75-41
# ---------------------------------------------------------------------------
def check_north_carolina_arl(ctx: dict) -> RuleCheck:
    """North Carolina G.S. § 75-41 — Automatic renewal requirements.

    Requirements:
    - Written disclosure of automatic renewal offer terms
    - Affirmative consent documented
    - Cancel procedure clearly communicated
    Effective: October 2023.
    """
    issues = []

    if not ctx.get("renewal_terms_disclosed"):
        issues.append("Renewal terms not disclosed — NC G.S. § 75-41 requires written disclosure")

    if not ctx.get("consent_recorded"):
        issues.append("Affirmative consent not recorded — NC requires documented consent")

    if not ctx.get("cancel_method_disclosed"):
        issues.append("Cancel procedure not communicated — NC requires clear cancel instructions")

    passed = len(issues) == 0
    return RuleCheck(
        rule_id="north_carolina_arl",
        name="North Carolina Auto-Renewal Law",
        jurisdiction="US-NC",
        passed=passed,
        message="; ".join(issues) if issues else "Compliant",
        severity="warning",
    )


# ---------------------------------------------------------------------------
# 11. District of Columbia — DC Code § 28-3901+
# ---------------------------------------------------------------------------
def check_dc_arl(ctx: dict) -> RuleCheck:
    """District of Columbia Consumer Protection Procedures Act.

    Requirements:
    - Clear disclosure of renewal terms
    - Online cancel available if online signup
    - No deceptive practices in renewal
    Effective: March 2024.
    """
    issues = []

    if not ctx.get("renewal_terms_disclosed"):
        issues.append("Renewal terms not disclosed — DC CPPA requires clear disclosure")

    if ctx.get("signup_online") and not ctx.get("cancel_online"):
        issues.append("Online signup but no online cancel — DC consumer protection requires accessibility")

    passed = len(issues) == 0
    return RuleCheck(
        rule_id="dc_arl",
        name="DC Consumer Protection — Auto-Renewal",
        jurisdiction="US-DC",
        passed=passed,
        message="; ".join(issues) if issues else "Compliant",
        severity="warning",
    )


# ---------------------------------------------------------------------------
# 12. Hawaii — HRS § 481B
# ---------------------------------------------------------------------------
def check_hawaii_arl(ctx: dict) -> RuleCheck:
    """Hawaii Revised Statutes § 481B — Automatic renewal.

    Requirements:
    - Conspicuous disclosure of renewal terms
    - Written notice of renewal terms
    Effective: July 2023.
    """
    issues = []

    if not ctx.get("renewal_terms_disclosed"):
        issues.append("Renewal terms not conspicuously disclosed — HI HRS § 481B")

    passed = len(issues) == 0
    return RuleCheck(
        rule_id="hawaii_arl",
        name="Hawaii Auto-Renewal Disclosure",
        jurisdiction="US-HI",
        passed=passed,
        message="; ".join(issues) if issues else "Compliant",
        severity="warning",
    )


# ---------------------------------------------------------------------------
# 13. Iowa — Iowa Code § 714H
# ---------------------------------------------------------------------------
def check_iowa_arl(ctx: dict) -> RuleCheck:
    """Iowa Code § 714H — Consumer fraud, auto-renewal provisions.

    Requirements:
    - Clear disclosure of auto-renewal terms
    - Accessible cancellation mechanism
    Effective: July 2024.
    """
    issues = []

    if not ctx.get("renewal_terms_disclosed"):
        issues.append("Renewal terms not disclosed — IA Code § 714H requires clear terms")

    if (ctx.get("clicks_to_cancel") or 1) > 3:
        issues.append("Cancel requires >3 clicks — IA requires accessible cancel mechanism")

    passed = len(issues) == 0
    return RuleCheck(
        rule_id="iowa_arl",
        name="Iowa Auto-Renewal Consumer Protection",
        jurisdiction="US-IA",
        passed=passed,
        message="; ".join(issues) if issues else "Compliant",
        severity="warning",
    )


# ---------------------------------------------------------------------------
# 14. Louisiana — La. R.S. 51:1821
# ---------------------------------------------------------------------------
def check_louisiana_arl(ctx: dict) -> RuleCheck:
    """Louisiana R.S. 51:1821 — Automatic renewal notification.

    Requirements:
    - Pre-renewal notification required
    - Disclosure of terms at enrollment
    Effective: August 2024.
    """
    issues = []

    if not ctx.get("pre_renewal_notice_sent"):
        issues.append("No pre-renewal notice — LA R.S. 51:1821 requires advance notification")

    if not ctx.get("renewal_terms_disclosed"):
        issues.append("Renewal terms not disclosed — LA requires disclosure at enrollment")

    passed = len(issues) == 0
    return RuleCheck(
        rule_id="louisiana_arl",
        name="Louisiana Auto-Renewal Notification",
        jurisdiction="US-LA",
        passed=passed,
        message="; ".join(issues) if issues else "Compliant",
        severity="warning",
    )


# ---------------------------------------------------------------------------
# 15. Maine — ME Rev Stat Title 9-A § 8-403
# ---------------------------------------------------------------------------
def check_maine_arl(ctx: dict) -> RuleCheck:
    """Maine Title 9-A § 8-403 — Automatic renewal protections.

    Requirements:
    - Same-channel cancellation (online cancel for online signup)
    - Clear disclosure of renewal terms
    - Confirmation of enrollment
    Effective: September 2024.
    """
    issues = []

    if ctx.get("signup_online") and not ctx.get("cancel_online"):
        issues.append("Online signup but no online cancel — ME § 8-403 requires same-channel")

    if not ctx.get("renewal_terms_disclosed"):
        issues.append("Renewal terms not disclosed — ME requires clear disclosure")

    passed = len(issues) == 0
    return RuleCheck(
        rule_id="maine_arl",
        name="Maine Auto-Renewal Protections",
        jurisdiction="US-ME",
        passed=passed,
        message="; ".join(issues) if issues else "Compliant",
        severity="warning",
    )


# ---------------------------------------------------------------------------
# 16. Minnesota — MN Stat § 325G.06
# ---------------------------------------------------------------------------
def check_minnesota_arl(ctx: dict) -> RuleCheck:
    """Minnesota Stat § 325G.06 — Automatic renewal requirements.

    Requirements:
    - Pre-renewal notice required
    - Online cancel if online signup
    - Clear disclosure
    Effective: January 2025.
    """
    issues = []

    if not ctx.get("pre_renewal_notice_sent"):
        issues.append("No pre-renewal notice — MN § 325G.06 requires advance notice")

    if ctx.get("signup_online") and not ctx.get("cancel_online"):
        issues.append("Online signup without online cancel — MN requires online cancel option")

    if not ctx.get("renewal_terms_disclosed"):
        issues.append("Renewal terms not disclosed — MN requires clear disclosure")

    passed = len(issues) == 0
    return RuleCheck(
        rule_id="minnesota_arl",
        name="Minnesota Auto-Renewal Requirements",
        jurisdiction="US-MN",
        passed=passed,
        message="; ".join(issues) if issues else "Compliant",
        severity="warning",
    )


# ---------------------------------------------------------------------------
# 17. Montana — MT Code § 30-14-135
# ---------------------------------------------------------------------------
def check_montana_arl(ctx: dict) -> RuleCheck:
    """Montana Code § 30-14-135 — Automatic renewal disclosure.

    Requirements:
    - Disclosure of renewal terms before enrollment
    Effective: October 2023.
    """
    issues = []

    if not ctx.get("renewal_terms_disclosed"):
        issues.append("Renewal terms not disclosed — MT § 30-14-135 requires disclosure before enrollment")

    passed = len(issues) == 0
    return RuleCheck(
        rule_id="montana_arl",
        name="Montana Auto-Renewal Disclosure",
        jurisdiction="US-MT",
        passed=passed,
        message="; ".join(issues) if issues else "Compliant",
        severity="warning",
    )


# ---------------------------------------------------------------------------
# 18. Nebraska — NE Rev Stat § 87-303
# ---------------------------------------------------------------------------
def check_nebraska_arl(ctx: dict) -> RuleCheck:
    """Nebraska Rev Stat § 87-303 — Auto-renewal terms and cancel.

    Requirements:
    - Clear disclosure of renewal terms
    - Cancel procedure disclosed at enrollment
    Effective: September 2024.
    """
    issues = []

    if not ctx.get("renewal_terms_disclosed"):
        issues.append("Renewal terms not disclosed — NE § 87-303 requires clear terms")

    if not ctx.get("cancel_method_disclosed"):
        issues.append("Cancel procedure not disclosed — NE requires cancel method at enrollment")

    passed = len(issues) == 0
    return RuleCheck(
        rule_id="nebraska_arl",
        name="Nebraska Auto-Renewal Terms",
        jurisdiction="US-NE",
        passed=passed,
        message="; ".join(issues) if issues else "Compliant",
        severity="warning",
    )


# ---------------------------------------------------------------------------
# 19. Nevada — NRS § 598.9215
# ---------------------------------------------------------------------------
def check_nevada_arl(ctx: dict) -> RuleCheck:
    """Nevada NRS § 598.9215 — Auto-renewal online cancel requirement.

    Requirements:
    - Clear disclosure of renewal terms
    - Online cancel required if enrollment was online
    Effective: January 2025.
    """
    issues = []

    if not ctx.get("renewal_terms_disclosed"):
        issues.append("Renewal terms not disclosed — NV NRS § 598.9215 requires disclosure")

    if ctx.get("signup_online") and not ctx.get("cancel_online"):
        issues.append("Online enrollment but no online cancel — NV requires online cancel option")

    passed = len(issues) == 0
    return RuleCheck(
        rule_id="nevada_arl",
        name="Nevada Auto-Renewal Online Cancel",
        jurisdiction="US-NV",
        passed=passed,
        message="; ".join(issues) if issues else "Compliant",
        severity="warning",
    )


# ---------------------------------------------------------------------------
# 20. New Hampshire — NH RSA § 358-R
# ---------------------------------------------------------------------------
def check_new_hampshire_arl(ctx: dict) -> RuleCheck:
    """New Hampshire RSA § 358-R — Pre-renewal notice requirement.

    Requirements:
    - Pre-renewal notice before automatic charge
    - Disclosure of renewal terms
    Effective: January 2025.
    """
    issues = []

    if not ctx.get("pre_renewal_notice_sent"):
        issues.append("No pre-renewal notice — NH RSA § 358-R requires advance notice before charge")

    if not ctx.get("renewal_terms_disclosed"):
        issues.append("Renewal terms not disclosed — NH requires disclosure")

    passed = len(issues) == 0
    return RuleCheck(
        rule_id="new_hampshire_arl",
        name="New Hampshire Pre-Renewal Notice",
        jurisdiction="US-NH",
        passed=passed,
        message="; ".join(issues) if issues else "Compliant",
        severity="warning",
    )


# ---------------------------------------------------------------------------
# 21. New Mexico — NM Stat § 57-22A
# ---------------------------------------------------------------------------
def check_new_mexico_arl(ctx: dict) -> RuleCheck:
    """New Mexico Stat § 57-22A — Auto-renewal consumer protections.

    Requirements:
    - Clear disclosure of terms
    - Accessible cancellation (no unreasonable barriers)
    Effective: June 2024.
    """
    issues = []

    if not ctx.get("renewal_terms_disclosed"):
        issues.append("Renewal terms not disclosed — NM § 57-22A requires clear disclosure")

    if ctx.get("cancel_requires_phone") and ctx.get("signup_online"):
        issues.append("Phone-only cancel for online signup — NM prohibits unreasonable barriers")

    passed = len(issues) == 0
    return RuleCheck(
        rule_id="new_mexico_arl",
        name="New Mexico Auto-Renewal Protections",
        jurisdiction="US-NM",
        passed=passed,
        message="; ".join(issues) if issues else "Compliant",
        severity="warning",
    )


# ---------------------------------------------------------------------------
# 22. North Dakota — ND Cent Code § 51-37
# ---------------------------------------------------------------------------
def check_north_dakota_arl(ctx: dict) -> RuleCheck:
    """North Dakota Cent Code § 51-37 — Auto-renewal disclosure.

    Requirements:
    - Disclosure of auto-renewal terms
    - Consumer consent documented
    Effective: August 2024.
    """
    issues = []

    if not ctx.get("renewal_terms_disclosed"):
        issues.append("Renewal terms not disclosed — ND § 51-37 requires disclosure")

    if not ctx.get("consent_recorded"):
        issues.append("Consumer consent not documented — ND requires consent record")

    passed = len(issues) == 0
    return RuleCheck(
        rule_id="north_dakota_arl",
        name="North Dakota Auto-Renewal Disclosure",
        jurisdiction="US-ND",
        passed=passed,
        message="; ".join(issues) if issues else "Compliant",
        severity="warning",
    )


# ---------------------------------------------------------------------------
# 23. Ohio — ORC § 1345.23
# ---------------------------------------------------------------------------
def check_ohio_arl(ctx: dict) -> RuleCheck:
    """Ohio Rev Code § 1345.23 — Automatic renewal disclosure.

    Requirements:
    - Clear disclosure of automatic renewal terms
    - Confirmation sent after enrollment
    Effective: April 2024.
    """
    issues = []

    if not ctx.get("renewal_terms_disclosed"):
        issues.append("Renewal terms not disclosed — OH ORC § 1345.23 requires disclosure")

    if not ctx.get("enrollment_confirmation_sent"):
        issues.append("No enrollment confirmation — OH requires confirmation after enrollment")

    passed = len(issues) == 0
    return RuleCheck(
        rule_id="ohio_arl",
        name="Ohio Auto-Renewal Disclosure",
        jurisdiction="US-OH",
        passed=passed,
        message="; ".join(issues) if issues else "Compliant",
        severity="warning",
    )


# ---------------------------------------------------------------------------
# 24. Rhode Island — RI Gen Laws § 6-48
# ---------------------------------------------------------------------------
def check_rhode_island_arl(ctx: dict) -> RuleCheck:
    """Rhode Island Gen Laws § 6-48 — Auto-renewal protections.

    Requirements:
    - Clear disclosure of renewal terms
    - Pre-renewal notice before charge
    Effective: January 2025.
    """
    issues = []

    if not ctx.get("renewal_terms_disclosed"):
        issues.append("Renewal terms not disclosed — RI § 6-48 requires clear disclosure")

    if not ctx.get("pre_renewal_notice_sent"):
        issues.append("No pre-renewal notice — RI requires notice before automatic charge")

    passed = len(issues) == 0
    return RuleCheck(
        rule_id="rhode_island_arl",
        name="Rhode Island Auto-Renewal Protections",
        jurisdiction="US-RI",
        passed=passed,
        message="; ".join(issues) if issues else "Compliant",
        severity="warning",
    )


# ---------------------------------------------------------------------------
# 25. Tennessee — TN Code § 47-18-3302
# ---------------------------------------------------------------------------
def check_tennessee_arl(ctx: dict) -> RuleCheck:
    """Tennessee Code § 47-18-3302 — Automatic renewal requirements.

    Requirements:
    - Disclosure of renewal terms
    - Affirmative consent required
    - Cancel mechanism disclosed
    Effective: July 2024.
    """
    issues = []

    if not ctx.get("renewal_terms_disclosed"):
        issues.append("Renewal terms not disclosed — TN § 47-18-3302 requires disclosure")

    if not ctx.get("consent_recorded"):
        issues.append("Affirmative consent not recorded — TN requires documented consent")

    if not ctx.get("cancel_method_disclosed"):
        issues.append("Cancel mechanism not disclosed — TN requires cancel method at enrollment")

    passed = len(issues) == 0
    return RuleCheck(
        rule_id="tennessee_arl",
        name="Tennessee Auto-Renewal Requirements",
        jurisdiction="US-TN",
        passed=passed,
        message="; ".join(issues) if issues else "Compliant",
        severity="warning",
    )


# ---------------------------------------------------------------------------
# 26. Vermont — 9 V.S.A. § 2454a
# ---------------------------------------------------------------------------
def check_vermont_arl(ctx: dict) -> RuleCheck:
    """Vermont 9 V.S.A. § 2454a — Auto-renewal notice and cancel.

    Requirements:
    - Pre-renewal notice before automatic renewal
    - Easy cancellation mechanism
    Effective: July 2024.
    """
    issues = []

    if not ctx.get("pre_renewal_notice_sent"):
        issues.append("No pre-renewal notice — VT § 2454a requires advance notice")

    if (ctx.get("clicks_to_cancel") or 1) > 3:
        issues.append("Cancel requires >3 clicks — VT requires easy cancellation")

    passed = len(issues) == 0
    return RuleCheck(
        rule_id="vermont_arl",
        name="Vermont Auto-Renewal Notice",
        jurisdiction="US-VT",
        passed=passed,
        message="; ".join(issues) if issues else "Compliant",
        severity="warning",
    )


# ---------------------------------------------------------------------------
# 27. Wisconsin — WI Stat § 100.175
# ---------------------------------------------------------------------------
def check_wisconsin_arl(ctx: dict) -> RuleCheck:
    """Wisconsin Stat § 100.175 — Auto-renewal disclosure and cancel.

    Requirements:
    - Clear disclosure of renewal terms
    - Cancel instructions provided at enrollment
    - No unreasonable cancel barriers
    Effective: March 2024.
    """
    issues = []

    if not ctx.get("renewal_terms_disclosed"):
        issues.append("Renewal terms not disclosed — WI § 100.175 requires clear disclosure")

    if not ctx.get("cancel_method_disclosed"):
        issues.append("Cancel instructions not provided — WI requires cancel method at enrollment")

    if ctx.get("cancel_requires_phone") and ctx.get("signup_online"):
        issues.append("Phone-only cancel for online signup — WI prohibits unreasonable barriers")

    passed = len(issues) == 0
    return RuleCheck(
        rule_id="wisconsin_arl",
        name="Wisconsin Auto-Renewal Disclosure",
        jurisdiction="US-WI",
        passed=passed,
        message="; ".join(issues) if issues else "Compliant",
        severity="warning",
    )


# ---------------------------------------------------------------------------
# 14. Maryland — MD Comm Law § 14-13
# ---------------------------------------------------------------------------
def check_maryland_arl(ctx: dict) -> RuleCheck:
    """Maryland Commercial Law § 14-1321+ — Auto-renewal requirements.

    Requirements:
    - Clear disclosure of renewal terms
    - Pre-renewal notice before charge
    - Accessible cancel mechanism
    Penalty: Consumer Protection Act violation.
    Effective: October 2024.
    """
    issues = []

    if not ctx.get("renewal_terms_disclosed"):
        issues.append("Renewal terms not disclosed — MD § 14-1321 requires clear disclosure")

    if not ctx.get("pre_renewal_notice_sent"):
        issues.append("No pre-renewal notice — MD requires advance notice before renewal charge")

    if (ctx.get("clicks_to_cancel") or 1) > 3:
        issues.append("Cancel requires >3 clicks — MD requires accessible cancel")

    passed = len(issues) == 0
    return RuleCheck(
        rule_id="maryland_arl",
        name="Maryland Auto-Renewal Requirements",
        jurisdiction="US-MD",
        passed=passed,
        message="; ".join(issues) if issues else "Compliant",
        severity="warning",
    )


# ---------------------------------------------------------------------------
# Registry — all 27 state rules
# ---------------------------------------------------------------------------
STATE_RULES = {
    "california_arl": check_california_arl,
    "new_york_arl": check_new_york_arl,
    "colorado_arl": check_colorado_arl,
    "illinois_arl": check_illinois_arl,
    "virginia_arl": check_virginia_arl,
    "oregon_arl": check_oregon_arl,
    "florida_arl": check_florida_arl,
    "connecticut_arl": check_connecticut_arl,
    "georgia_arl": check_georgia_arl,
    "north_carolina_arl": check_north_carolina_arl,
    "dc_arl": check_dc_arl,
    "hawaii_arl": check_hawaii_arl,
    "iowa_arl": check_iowa_arl,
    "louisiana_arl": check_louisiana_arl,
    "maine_arl": check_maine_arl,
    "minnesota_arl": check_minnesota_arl,
    "montana_arl": check_montana_arl,
    "nebraska_arl": check_nebraska_arl,
    "nevada_arl": check_nevada_arl,
    "new_hampshire_arl": check_new_hampshire_arl,
    "new_mexico_arl": check_new_mexico_arl,
    "north_dakota_arl": check_north_dakota_arl,
    "ohio_arl": check_ohio_arl,
    "rhode_island_arl": check_rhode_island_arl,
    "tennessee_arl": check_tennessee_arl,
    "vermont_arl": check_vermont_arl,
    "wisconsin_arl": check_wisconsin_arl,
    "maryland_arl": check_maryland_arl,
}
