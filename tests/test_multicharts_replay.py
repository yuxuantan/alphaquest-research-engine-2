import io
import json
from datetime import datetime

import pytest

from alphaquest.backtest_data import _iter_bars
from alphaquest.datasets import PAIRED_COLUMNS
from alphaquest.multicharts_parameters import AUDITS, translate
from alphaquest.multicharts_replay import simulate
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
