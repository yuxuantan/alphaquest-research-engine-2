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
    def replay(self):
        return REPLAY[self.strategy_id]

    @property
    def exits(self):
        return (set(self.next_bar + self.this_bar + self.resting) - set(self.entries)) | set(self.native)


PROTECTION = ("Stop Loss", "Profit Target")
SESSION = ("End of Day Exit",)

AUDITS = {spec.signal: spec for spec in (
    StrategyAudit("event_stack", "OFB_EventStack_Signal", 1, ("Qty",),
                  ("FOMC+", "MON+", "OPEX-", "POST+", "REB+M", "REB+"),
                  ("FOMC+", "MON+", "OPEX-", "POST+", "REB+M"),
                  this_bar=("LX-N", "SX-N", "LX-F", "LX-T", "SX-T"),
                  resting=("LX-S", "SX-S", "LX-P", "SX-P", "REB+"), native=SESSION,
                  mirroring=False, oco="TP1 reduces exposure. Stop applies to remaining contracts."),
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


@dataclass(frozen=True)
class ReplayContract:
    minutes: int
    inputs: str  # Exact C# names. Case and underscores fold only for Python field lookup.
    protection: str
    minimum_sessions: tuple[str, ...] = ()
    eastern: tuple[str, ...] = ()
    constants: tuple[tuple[str, object], ...] = ()
    cosmetic: tuple[str, ...] = ("showValidation",)


REPLAY = {
    "event_stack": ReplayContract(1,
        "UseFomc UseMonday UseOpex UseRebound UsePostOpex StopPoints TP1Points BETrigger BEOffset "
        "TrailStart TrailDist IBSMax DipATR ATRLen FirstEntryTime RebLastTime MornEntryTime FomcExitTime "
        "FlatTime MonTrendLen Qty", "event_stack", ("mon_trend_len", "atr_len"), cosmetic=()),
    "relative_strength": ReplayContract(1,
        "DecideHHMM ZMin BetaDays StopFrac TgtFrac AtrDays TradeDir NumContracts "
        "RthStartHHMM RthEndHHMM FlatHHMM SkipHolidays", "native", ("beta_days", "atr_days")),
    "noise": ReplayContract(15,
        "LookbackDays VolatilityMultiplier EMALength StopLossPoints ContractsPerTrade RewardRisk "
        "LongTrade ShortTrade MaxTradesPerDay MaxStopsPerDay FirstEvalTime LastEntryTime FlatSignalTime",
        "native", ("lookback_days",)),
    "overnight_bias_orb": ReplayContract(15,
        "SessStart OREnd LastEntry FlatTime SessEnd MaxTradesPerDay BiasLongMin BiasShortMax ADXLen "
        "ADXMin BreakSkipMult BarAvgLen MinORx MaxORx ORMedianDays ATR_k ATR_Days TakeProfitRR NumContracts",
        "orb", ("or_median_days", "atr_days"), ("SessStart", "OREnd", "LastEntry", "FlatTime", "SessEnd"),
        (("use_session_calendar", True), ("chart_session_close", 1700))),
    "twin_continuation": ReplayContract(1,
        "UseBreakout UseMomentum Qty BO_TargetMult BO_MaxStopMult BO_ATRPeriod BO_VolCap BO_VolLookback "
        "BO_SessionOpen BO_SessionClose BO_LastFill BO_ExitTime BO_PivotTF MO_BasisLen MO_RangeLen "
        "MO_SignalLen MO_Trigger MO_WindowStart MO_WindowEnd MO_ExitTime MO_StopPoints MO_Warmup "
        "MO_FullBarsOnly MO_AllowLong MO_AllowShort ClockShift ImmediateProtection", "twin",
        constants=(("use_session_calendar", True), ("replay_data_gaps", False), ("debug_log", False)),
        cosmetic=("DebugLog", "ShowTradeValidation", "ValidationHistoryLimit")),
    "vwap_pullback_adx": ReplayContract(1,
        "UseVolSizing PositionSize MM_Capital_USD MM_Risk_Pct Max_Contracts TradeLongs TradeShorts MinRR "
        "MaxStopPoints UseADXElev ADXElev_Thr UseADXDecay ADXDecay_LB ADX_Len RetestMode StopMode "
        "MaxTradesPerDay StopSwingLen TargetSwingLen BufferMode BufferAmount ORStartTime OREndTime "
        "VwapStartTime VwapEndTime EntryStartTime EntryEndTime DayResetTime UseEODFlat UseExternalCalendar "
        "EODFlatTime CloseBufferMinutes", "vwap",
        constants=(("use_order_flow", False), ("minimum_delta_pct", "10"), ("maximum_unknown_volume_pct", "10"),
                   ("minimum_trade_records", 1), ("plot_trade_levels", False)),
        cosmetic=("ShowTradeValidation", "ValidationHistoryBars", "PlotTradeLevels")),
}
