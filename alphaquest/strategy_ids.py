"""Public strategy IDs and aliases retained for existing reports and links."""

VWAP_ADX = "vwap_pullback_adx"
_LEGACY_VWAP = "vwap_pullback_risk_sizing"


def canonical_strategy_id(strategy_id: str) -> str:
    return VWAP_ADX if strategy_id == _LEGACY_VWAP else strategy_id


def strategy_id_aliases(strategy_id: str) -> tuple[str, ...]:
    canonical = canonical_strategy_id(strategy_id)
    if canonical == VWAP_ADX:
        return canonical, _LEGACY_VWAP
    return (canonical,)
