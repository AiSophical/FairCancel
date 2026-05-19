from faircancel.compliance.rules.federal import FEDERAL_RULES
from faircancel.compliance.rules.states import STATE_RULES
from faircancel.compliance.rules.eu_uk import EU_UK_RULES
from faircancel.compliance.rules.card_networks import CARD_NETWORK_RULES

ALL_RULES = {**FEDERAL_RULES, **STATE_RULES, **EU_UK_RULES, **CARD_NETWORK_RULES}

__all__ = ["FEDERAL_RULES", "STATE_RULES", "EU_UK_RULES", "CARD_NETWORK_RULES", "ALL_RULES"]
