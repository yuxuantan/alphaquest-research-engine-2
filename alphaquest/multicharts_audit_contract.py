"""Reviewed audit semantics for maintained signals. No trading callbacks or broker logic."""
from dataclasses import dataclass


@dataclass(frozen=True)
class StrategyAudit:
    strategy_id: str
    signal: str
    series: int
    quantity_inputs: tuple[str, ...]
    entries: tuple[str, ...]
    next_bar: tuple[str, ...]
    this_bar: tuple[str, ...] = ()
    resting: tuple[str, ...] = ()
    native: tuple[str, ...] = ()
    reversals: tuple[tuple[str, str], ...] = ()
    mirroring: bool = True
    # Unused bracket siblings are lifecycle evidence. Never infer a second fill.
    oco: str = "executed legs only"
    execution: str = "regular exchange-time minute bars, synchronized series, no IOG"

    @property
    def exits(self):
        return (set(self.next_bar + self.this_bar + self.resting) - set(self.entries)) | set(self.native)


PROTECTION = ("Stop Loss", "Profit Target")
SESSION = ("End of Day Exit",)

AUDITS = {spec.signal: spec for spec in (
    StrategyAudit("relative_strength", "OFB_RelStrength_Signal", 2, ("NumContracts",),
                  ("RS.L", "RS.S"), ("RS.L", "RS.S"), this_bar=("RS.LF", "RS.SF"), native=PROTECTION),
    StrategyAudit("noise", "OFB_Noise_Signal", 1, ("ContractsPerTrade",),
                  ("NoiseLong", "NoiseShort", "RevToLong", "RevToShort"),
                  ("NoiseLong", "NoiseShort", "RevToLong", "RevToShort", "LongRevExit", "ShortRevExit",
                   "LongEMAExit", "ShortEMAExit", "FlatLong1430", "FlatShort1430"),
                  native=PROTECTION, reversals=(("LongRevExit", "RevToShort"), ("ShortRevExit", "RevToLong"))),
    StrategyAudit("overnight_bias_orb", "OFB_OvernightBiasORB_Signal", 1, ("NumContracts",),
                  ("ORB_L", "ORB_S"), ("ORB_L", "ORB_S", "XL", "XS"),
                  resting=("L-SL", "L-TP", "S-SL", "S-TP", "L-SL-FB", "L-TP-FB", "S-SL-FB", "S-TP-FB"),
                  native=SESSION),
    StrategyAudit("twin_continuation", "OFB_TwinContinuation_Signal", 1, ("Qty",),
                  ("MO-L", "MO-S", "BO-L", "BO-S"),
                  ("MO-L", "MO-S", "MO-LX", "MO-SX", "BO-L0", "BO-S0"),
                  this_bar=("MO-LX2", "MO-SX2", "BO-LX", "BO-SX"),
                  resting=("BO-L", "BO-S", "MO-LS", "MO-SS", "BO-LS", "BO-LT", "BO-SS", "BO-ST"),
                  native=PROTECTION + SESSION),
    StrategyAudit("vwap_pullback_adx", "OFB_VwapPullbackADX_Signal", 1,
                  ("PositionSize", "Max_Contracts", "UseVolSizing", "MM_Capital_USD", "MM_Risk_Pct"),
                  ("Long", "Short"), ("Long", "Short", "EOD.L", "EOD.S"),
                  resting=("Long SL", "Long TP", "Short SL", "Short TP"), native=SESSION),
)}
