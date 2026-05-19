"""Map company onboarding data to ComplianceEngine jurisdiction codes.

Onboarding stores human-facing IDs (e.g. ``VISA``, ``MC``); :data:`JURISDICTION_RULES`
uses ``CARD-VISA`` / ``CARD-MC``. Primary :attr:`Company.jurisdiction` is used when
no list has been saved yet.
"""

from __future__ import annotations

from typing import Any

from faircancel.models.company import Company

# UI / API short codes → keys in JURISDICTION_RULES (engine.py)
JURISDICTION_CODE_ALIASES: dict[str, str] = {
    "VISA": "CARD-VISA",
    "MC": "CARD-MC",
}


def normalize_jurisdiction_code(code: str) -> str:
    """Strip and map onboarding aliases to engine jurisdiction keys."""
    c = (code or "").strip()
    if not c:
        return ""
    upper = c.upper()
    return JURISDICTION_CODE_ALIASES.get(upper, c)


def _iter_saved_jurisdictions(raw: Any) -> list[str]:
    """Normalize company.jurisdictions (JSONB) to a list of strings."""
    if raw is None:
        return []
    if isinstance(raw, list):
        return [str(x).strip() for x in raw if isinstance(x, (str, int)) and str(x).strip()]
    if isinstance(raw, dict):
        return [str(v).strip() for v in raw.values() if str(v).strip()]
    return []


def effective_compliance_jurisdictions(company: Company) -> list[str]:
    """Jurisdictions for :class:`~faircancel.compliance.engine.ComplianceEngine`.

    Uses the onboarding list when present; otherwise the primary ``jurisdiction``
    field (defaults to ``US`` in the model).
    """
    codes = [normalize_jurisdiction_code(c) for c in _iter_saved_jurisdictions(company.jurisdictions)]
    codes = [c for c in codes if c]

    if not codes:
        primary = normalize_jurisdiction_code(company.jurisdiction or "") or "US"
        return [primary]

    # Dedupe, preserve order
    seen: set[str] = set()
    out: list[str] = []
    for c in codes:
        if c not in seen:
            seen.add(c)
            out.append(c)
    return out


def refund_jurisdiction_for_company(effective: list[str], company: Company) -> str:
    """Single jurisdiction key for :class:`~faircancel.refund.calculator.RefundCalculator`.

    UK cooling-off and similar rules use the strictest applicable consumer regime
    when multiple regions are selected.
    """
    if "UK" in effective:
        return "UK"
    if "EU" in effective:
        return "EU"
    primary = (company.jurisdiction or "US").strip() or "US"
    return primary
