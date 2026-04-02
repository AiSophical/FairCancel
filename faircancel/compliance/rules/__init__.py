from subguard.compliance.rules.federal import FEDERAL_RULES
from subguard.compliance.rules.states import STATE_RULES
from subguard.compliance.rules.eu_uk import EU_UK_RULES
from subguard.compliance.rules.card_networks import CARD_NETWORK_RULES

ALL_RULES = {**FEDERAL_RULES, **STATE_RULES, **EU_UK_RULES, **CARD_NETWORK_RULES}

__all__ = ["FEDERAL_RULES", "STATE_RULES", "EU_UK_RULES", "CARD_NETWORK_RULES", "ALL_RULES"]
