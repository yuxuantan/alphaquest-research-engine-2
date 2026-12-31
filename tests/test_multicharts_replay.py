import io
import json
from dataclasses import replace
from datetime import datetime, date
from decimal import Decimal as D

import pytest

from alphaquest.backtest_data import _iter_bars
from alphaquest.datasets import PAIRED_COLUMNS
from alphaquest.multicharts_parameters import AUDITS, translate
from alphaquest.multicharts_replay import simulate, breakout_stop
from alphaquest.strategy import EntryProtection, Position
from alphaquest.session_calendar import CT, load_calendar
from test_multicharts_parameters import example
from test_relative_strength import product_fixture, stamp


def run(outcome="target", cutoff=None, warm_before=None):
    chart, model = example(AUDITS["OFB_RelStrength_Signal"])
    chart.inputs["NumContracts"] = "3"
    model["InitCapital"] = "100000"
    raw = product_fixture(outcome=outcome)[0].decode()
    bars = _iter_bars(io.StringIO(raw), CT, len(raw.splitlines())-1, PAIRED_COLUMNS)
    if cutoff:
        bars = (b for b in bars if b.timestamp_utc <= cutoff)
    return simulate(chart, translate(chart, model), bars, load_calendar(), warm_before=warm_before)


@pytest.mark.parametrize("outcome,signal,price", [("target","Profit Target",20120), ("stop","Stop Loss",20088)])
def test_independent_replay(outcome, signal, price):
    report = run(outcome)
    entry, exit_ = report["events"]
    assert entry["signal"] == "RS.L" and entry["price"] == 20100
    assert entry["quantity"] == exit_["quantity"] == 3
    assert entry["at"] == exit_["at"] and datetime.fromisoformat(entry["open_at"]) == stamp(0)
    assert exit_["signal"] == signal and exit_["price"] == float(exit_["level"]) == price
    assert not report["open_trades"]


def test_open_pending_and_warmup():
    pending = run(cutoff=stamp(0))
    assert not pending["events"] and pending["pending"]["kind"] == "EntryIntent"
    opened = run("flat", stamp(1))
    json.dumps(opened)
    assert opened["open_trades"] == [1] and len(opened["events"]) == 1
    with pytest.raises(ValueError, match="Insufficient warmup"):
        run(warm_before=stamp(0))


def simulate_rows(signal, rows, back=None, **values):
    chart, model = example(AUDITS[signal])
    model["InitCapital"] = "100000"
    if back is not None:
        model["BarReference"] = str(back)
    chart.inputs.update({k: str(v) for k,v in values.items()})
    bars = [replace(b, bar_number=i) for i,b in enumerate(rows, 1)]
    return simulate(chart, translate(chart, model), bars, load_calendar())["events"]


def test_noise_reversal_and_same_minute_native_target():
    from test_noise import DAY, history, row
    rows = history(900, 915) + [
        row(DAY, 845), row(DAY, 900, close=1005), row(DAY, 901, 1006),
        row(DAY, 915, close=995), row(DAY, 916, 994, close=969)]
    legs = simulate_rows("OFB_Noise_Signal", rows, LookbackDays=1, MaxTradesPerDay=10)
    assert [e["signal"] for e in legs] == ["NoiseLong", "LongRevExit", "RevToShort", "Profit Target"]
    assert legs[1]["at"] == legs[2]["at"] == legs[3]["at"]
    assert legs[2]["open_at"].endswith("15:15:00Z")
    assert legs[3]["kind"] == "Limit" and legs[3]["price"] == 969


def test_orb_gap_protection():
    from test_overnight_bias_orb import session_bars, candle
    base = [(15, candle(100, 110, 90, 100)), (16, candle(100, 100, 100, 100)),
            (930, candle(100, 110, 90, 100)), (945, candle(108, 110, 90, 100)),
            (1600, candle(100, 110, 90, 100))]
    entry = [(945, candle(108, 110, 107, 108)), (1000, candle(108, 112, 107, 111)),
             (1001, candle(120, 130, 118, 121))]
    rows = [*session_bars(date(2026, 3, 2), base), *session_bars(date(2026, 3, 3), base[:3]+entry)]
    legs = simulate_rows("OFB_OvernightBiasORB_Signal", rows, back=1, ADXLen=1, BarAvgLen=1,
                         ATR_Days=1, ADXMin=0, MaxTradesPerDay=1, BreakSkipMult=20)
    assert [(e["signal"], e["price"]) for e in legs] == [("ORB_L", 120), ("L-TP-FB", 129)]


@pytest.mark.parametrize("magnified", [False, True])
def test_orb_december_30_chicago_reset_selects_short(magnified):
    """Synthetic analogue of Dec 30. Same chart closes as the C# host-double case."""
    from alphaquest.multicharts_market import audit_calendar
    from test_overnight_bias_orb import session_bars, candle
    chart, model = example(AUDITS["OFB_OvernightBiasORB_Signal"])
    model.update(InitCapital="100000", BarReference="1", LIBEnabled=str(int(magnified)),
                 LIBSize="1", LIBType="1")
    chart.inputs.update(ADXLen="1", ADXMin="0", BarAvgLen="1", ATR_Days="1")
    # Eastern input labels. Including the 23:00 CT low would give 8/22 > 33%.
    # The 00:00 CT candle sets the correct low, so the opening rank is 6/20.
    prior = [(930, candle(100, 110, 90, 100)), (945, candle(100, 110, 90, 100))]
    today = [(0, candle(100, 103, 88, 100)), (100, candle(100, 105, 90, 100)),
             (930, candle(100, 110, 94, 100)), (945, candle(96, 99, 95, 98)),
             (1000, candle(98, 98, 93, 94)), (1001, candle(94, 95, 93, 94)),
             (1015, candle(94, 95, 93, 94)), (1530, candle(94, 95, 91, 92)),
             (1531, candle(92, 93, 91, 92)), (1545, candle(92, 93, 91, 92))]
    rows = [*session_bars(date(2026, 12, 29), prior), *session_bars(date(2026, 12, 30), today)]
    bars = [replace(bar, bar_number=i) for i, bar in enumerate(rows, 1)]
    mapping = translate(chart, model, chart_bars=True)
    result = simulate(chart, mapping, bars, audit_calendar(chart.symbol))
    assert [(e["signal"], e["open_at"], e["price"]) for e in result["events"]] == [
        ("ORB_S", "2026-12-30T15:00:00Z", 94), ("XS", "2026-12-30T20:30:00Z", 92)]


def test_twin_oco_and_native_cap():
    from test_twin_continuation import breakout_rows
    legs = simulate_rows("OFB_TwinContinuation_Signal", breakout_rows(False), back=0,
                         UseMomentum=False, BO_PivotTF=15, BO_ATRPeriod=1)
    assert [e["signal"] for e in legs] == ["BO-L", "Profit Target"]
    assert legs[0]["kind"] == "Stop" and legs[0]["at"] == legs[1]["at"]
    position = Position(1, stamp(0), D(100), 1, "long")
    for distance, expected in [(5, "native"), (10, "ambiguous"), (15, "swing")]:
        plan = EntryProtection(stop_price=D(90), max_stop_distance=D(distance))
        assert breakout_stop(plan, position, D(".25")) == expected
