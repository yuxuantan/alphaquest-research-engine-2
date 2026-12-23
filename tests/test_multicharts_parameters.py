"""Synthetic declarations checked against every maintained signal."""
from dataclasses import fields
from datetime import datetime
from pathlib import Path
import re

import pytest

from alphaquest.multicharts_parameters import MODEL, AUDITS, fold, translate, history_start, settings
from alphaquest.multicharts_workspace import discover
from alphaquest.strategies.registry import get_strategy
from test_multicharts_workspace import workspace


def example(spec):
    item = discover(workspace(spec.signal), "Live")[0][0]
    c = item.chart
    c.minutes = spec.replay.minutes
    for series in c.series:
        series["ResolutionSizeId"] = str(c.minutes)
    p = get_strategy(spec.strategy_id).module.Parameters()
    defaults = {fold(f.name): getattr(p, f.name) for f in fields(p)}
    c.inputs = {k: str(defaults[fold(k)] - 100 if k in spec.replay.eastern else defaults[fold(k)])
                for k in spec.replay.inputs.split()}
    if spec.replay.protection == "vwap":
        c.inputs.update(UseChartSessionExit="False", SessionCalendarDirectory="fixture")
    return c, dict(MODEL, Commission="0", LIBEnabled="0", BarReference=str(getattr(p, "max_bars_back", 1)))


@pytest.mark.parametrize("spec", AUDITS.values(), ids=AUDITS)
def test_complete(spec):
    chart, model = example(spec)
    source = Path("multicharts/signals") / spec.strategy_id / (spec.signal + ".cs")
    inputs = set(re.findall(r"\[Input\]\s*public \w+ (\w+)", source.read_text(encoding="utf-8-sig")))
    assert inputs == (chart.inputs.keys() | set(spec.replay.cosmetic) |
                      {"MultiAccountFollowers", "MultiAccountInstanceId", "MultiAccountMirrorPreview",
                       "MultiAccountOrderMirroring", "AuditBrokerSymbol", "ExecutionMaxGapTicks"})
    chart.inputs[spec.quantity_inputs[0]] = "3"
    translated = translate(chart, model)
    assert any(r.get("value") == 3 and r["kind"] == "sizing" for r in translated["rows"])
    if spec.replay.eastern:
        assert translated["values"]["sess_start"] == 930
    with pytest.raises(ValueError, match="IOG"):
        translate(chart, dict(model, IOGEnabled="1"))
    chart.inputs["Unknown"] = "0"
    with pytest.raises(ValueError, match="Unknown"):
        translate(chart, model)
    del chart.inputs["Unknown"], chart.inputs[spec.quantity_inputs[0]]
    with pytest.raises(ValueError, match="Missing"):
        translate(chart, model)


def test_dates():
    _, ranges = settings(discover(workspace(), "Live")[0][0].template)
    first = history_start(ranges, 2, datetime.fromisoformat("2026-12-08T18:00Z"))
    assert first.isoformat() == "2026-08-30T05:00:00+00:00"
