import re
from pathlib import Path

import pytest

from alphaquest.multicharts_alert_contract import DECLARATION, inspect_signal
from alphaquest.multicharts_audit_contract import AUDITS
from alphaquest.multicharts_workspace import discover
from alphaquest.multicharts_positions import parse_positions
from alphaquest.multicharts_performance import next_bar_open, risk_of_model_difference
from test_multicharts_workspace import workspace
from test_multicharts_positions import history


@pytest.mark.parametrize("signal", sorted(AUDITS))
def test_checked_out_declarations(signal):
    spec = AUDITS[signal]
    path = Path("multicharts/signals") / spec.strategy_id / (signal + ".cs")
    text = path.read_text(encoding="utf-8-sig")
    terms = inspect_signal(path)
    assert set(spec.entries) == {k for k, v in terms.items() if v["role"] == "Entry"}
    assert spec.exits - set(spec.native) == {k for k, v in terms.items() if v["role"] == "Exit"}
    assert set(spec.resting) == {k for k, v in terms.items() if v["kind"] != "Market"}
    assert set(spec.next_bar) == {m[3] for m in DECLARATION.finditer(text) if m[1] in (None, "MarketNextBar")}
    assert set(spec.this_bar) == {m[3] for m in DECLARATION.finditer(text) if m[1] == "MarketThisBar"}
    for key in spec.quantity_inputs:
        assert re.search(r"\bpublic\s+\w+\s+" + key + r"\b", text)
    for name, call in [("Stop Loss", "GenerateStopLoss"), ("Profit Target", "GenerateProfitTarget"),
                       ("End of Day Exit", "GenerateExitOnClose")]:
        assert (name in spec.native) == bool(re.search(r"\b"+call+r"\s*\(", text))
    for exit_name, entry in spec.reversals:
        assert exit_name in spec.exits and entry in spec.entries


@pytest.mark.parametrize("spec", AUDITS.values(), ids=AUDITS)
def test_sdk_pair_and_timing(spec):
    quantity = spec.quantity_inputs[0]
    items, issues = discover(workspace(spec.signal).replace(b"NumContracts", quantity.encode()), "Test")
    assert not issues
    chart = items[0].chart
    text = history(chart.fingerprint).replace("OFB_RelStrength_Signal", spec.signal).replace("NumContracts", quantity)
    if spec.series == 1:
        text = re.sub(r"Data\t2\t.*\n", "", text)
    entry = spec.entries[0]
    exit_name = spec.native[0] if "Stop Loss" in spec.native else spec.resting[0]
    text = text.replace("RS.L", entry).replace("Stop Loss", exit_name)
    opened, closed = parse_positions(chart, text)["events"]
    assert opened["quantity"] == closed["quantity"] == 2
    assert next_bar_open(chart, opened).isoformat() == "2026-12-07T11:59:00+00:00"
    assert not next_bar_open(chart, closed) and risk_of_model_difference(chart, closed)
