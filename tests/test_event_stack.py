"""Synthetic, hand-priced Event Stack checks. No chart or account access."""
import base64
from dataclasses import replace
from datetime import datetime, date, timedelta, timezone
from decimal import Decimal as D
import os
from pathlib import Path
import subprocess

import pytest

from alphaquest.app import create_app
from alphaquest.execution import execute, Trade
from alphaquest.intratrade import IntratradeRisk
from alphaquest.multicharts_parameters import translate
from alphaquest.multicharts_parity import compare
from alphaquest.reporting import generate_report
from alphaquest.session_calendar import CT
from alphaquest.strategies.event_stack import EventStack, Parameters, excluded, validate_dataset
from alphaquest.strategy import Bar, ExecutionConfig
from research_fixtures import ResearchClient
from test_multicharts_replay import simulate_rows
from test_multicharts_reports import workbook
from test_multicharts_parameters import example
from alphaquest.multicharts_audit_contract import AUDITS
from scripts.compare_event_stack import check

CONFIG = ExecutionConfig(D(100000), D(".25"), D(2), 0, D(0))
SIGNAL = "OFB_EventStack_Signal"


def bars(rows):
    result = []
    for n, (stamp, o, h, l, c) in enumerate(rows, 1):
        at = datetime.fromisoformat(stamp).replace(tzinfo=CT)
        result.append(Bar(n, at.astimezone(timezone.utc), at.strftime("%m/%d/%Y"), at.strftime("%H:%M"),
                          *map(D, (o, h, l, c, 10, 5, 5)), ()))
    return result


def fixture():
    rows = [(f"2026-03-01T17:0{i}", 1000, 1000, 1000, 1000) for i in range(1, 6)]
    for offset in range(19):
        d = date(2026, 3, 2) + timedelta(days=offset)
        if d.weekday() >= 5:
            continue
        rows.append((f"{d}T08:30", 1000, 1000, 1000, 1000))
        if d.day == 20:
            rows.extend([("2026-03-20T08:31", 1000, 1100, 900, 1000),  # entry bar unprotected
                         ("2026-03-20T08:32", 1000, 1000, 890, 900),
                         ("2026-03-20T08:33", 900, 980, 900, 950)])
        rows.append((f"{d}T15:00", 1000, 1080, 980, 1000 if d.day == 20 else 1050))
    # Start a fresh cash range Monday. On the prior weak close the 15th TR was 210.
    rows.extend([
        ("2026-03-22T17:05", 1000, 1000, 1000, 1000),
        ("2026-03-22T17:06", 1000, 1000, 1000, 1000),
        ("2026-03-22T17:07", 1000, 1210, 1000, 1180),
        ("2026-03-22T17:08", 1100, 1100, 1050, 1050),
        ("2026-03-23T08:30", 1050, 1050, 1050, 1050),
        ("2026-03-23T08:31", 1050, 1080, 980, 1000),
        ("2026-03-23T15:00", 1000, 1020, 990, 1000),
        ("2026-03-23T15:10", 1000, 1000, 1000, 1000),
        ("2026-03-23T17:05", 950, 955, 945, 950),
        ("2026-03-23T17:06", 950, 955, 945, 950),
        ("2026-03-23T17:07", 950, 970, 945, 970),
        ("2026-03-24T15:00", 970, 1010, 940, 950),
        ("2026-03-24T15:10", 950, 950, 950, 950),
        ("2026-03-24T17:05", 915, 930, 890, 915),
        ("2026-03-24T17:06", 916, 920, 910, 916),
        ("2026-03-25T15:10", 915, 920, 910, 919),
        ("2026-04-28T17:05", 1000, 1000, 1000, 1000),
        ("2026-04-28T17:06", 1001, 1001, 1001, 1001),
        ("2026-04-29T12:55", 1010, 1010, 1010, 1010)])
    return bars(rows)


def legs():
    return simulate_rows(SIGNAL, fixture())


def run(rows, config=CONFIG, **params):
    strategy = EventStack(Parameters(max_bars_back=0, **params), execution_config=config)
    return list(execute(bars(rows), strategy, config, capture_risk=True))


def test_setup_labels_and_gross_comparison():
    events = legs()
    assert [(e["signal"], e["quantity"], e["price"]) for e in events] == [
        ("OPEX-", 6, 1000), ("SX-P", 3, 940), ("SX-S", 3, 975),
        ("MON+", 6, 1000), ("LX-P", 3, 1060), ("LX-S", 3, 1060),
        ("POST+", 6, 1050), ("LX-S", 6, 990),
        ("REB+", 6, 957.25), ("LX-T", 6, 950),
        ("REB+M", 6, 916), ("LX-T", 6, 919), ("FOMC+", 6, 1001), ("LX-F", 6, 1010)]
    assert [e["trade"] for e in events] == [1,1,1,2,2,2,3,3,4,4,5,5,6,6]
    assert events[1]["kind"] == "Limit" and events[8]["kind"] == "Stop"
    assert events[-1]["at"] == "2026-04-29T17:55:00Z"


@pytest.mark.skipif(os.name != "nt", reason="Windows Framework compiler")
def test_offline_csharp_orders_and_modeled_fills(tmp_path):
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    program = tmp_path / "EventStack.exe"
    sources = ["multicharts/AQOrderMirror" + part + ".cs" for part in
               ("Core", "Journal", "Attribution", "Binary", "History", "Pump", "Host")]
    sources.extend(["multicharts/AQMultiAccountRouting.cs", "multicharts/AQSignalAudit.cs",
                    "tests/multicharts_orb_validation/HostDoubles.cs", "tests/multicharts_account_routing/TradingDoubles.cs",
                    f"multicharts/signals/event_stack/{SIGNAL}.cs", "tests/multicharts_event_stack/Program.cs"])
    subprocess.run([compiler, "/nologo", "/nowarn:0436,0649,0169", "/define:AQ_ROUTING_TEST", "/r:System.Runtime.Serialization.dll",
                    "/r:System.IO.Compression.dll", "/r:System.Drawing.dll", "/out:" + str(program),
                    *map(Path, sources)], check=True)
    data = "".join(f"{b.timestamp_utc.astimezone(CT):%Y-%m-%dT%H:%M},{b.open},{b.high},{b.low},{b.close}\n"
                   for b in fixture())
    output = subprocess.run([program], input=data, capture_output=True, text=True, timeout=20,
                            env={**os.environ, "AQ_TEST_AUDIT_DIR": str(tmp_path)})
    assert output.returncode == 0, output.stderr
    actual = output.stdout.splitlines()
    expected = [f"{datetime.fromisoformat(e['at']).astimezone(CT):%Y-%m-%dT%H:%M},"
                f"{e['signal']},{e['side']},{e['quantity']},{e['price']:.2f}" for e in legs()]
    assert actual == expected
    for symbol, point, move in [("NQ TIP", "20", "25"), ("ALT", "1", "1")]:
        config = replace(CONFIG, tick_size=D(move)/100, point_value=D(point))
        strategy = EventStack(Parameters(), execution_config=config, instrument_symbol=symbol)
        trades = [e for e in execute(fixture(), strategy, config) if isinstance(e, Trade)]
        rebound = next(t for t in trades if t.entry_reason == "REB+")
        # ATR after two updates = (100 * 13 + 210) / 14, then (ATR * 13 + 100) / 14.
        # 1000 - 0.4 * ATR = 957.08163265... before the upward tick rounding.
        assert rebound.entry_fill_price == (D("957.25") if move == "25" else D("957.09"))
        output = subprocess.run([program, symbol, point, move], input=data, capture_output=True, text=True, timeout=20,
                                env={**os.environ, "AQ_TEST_AUDIT_DIR": str(tmp_path)})
        assert output.returncode == 0, output.stderr
        assert output.stdout.splitlines() == [line.replace("957.25", str(rebound.entry_fill_price)) for line in expected]
    print("Synthetic C# host vs AlphaQuest, matched legs", len(actual), *actual, sep="\n")


MONDAY = [("2026-03-08T17:05", 1000, 1000, 1000, 1000),
          ("2026-03-08T17:06", 1000, 1300, 800, 1000)]


@pytest.mark.parametrize("high,low,prices", [(1060, 930, [1060, 940]), (1070, 940, [940]), (1060, 940, [940])])
def test_target_then_runner_stop_or_full_stop(tmp_path, high, low, prices):
    config = replace(CONFIG, commission_per_contract_per_side=D(".8"))
    events = run(MONDAY + [("2026-03-08T17:07", 1000, high, low, 1000)], config, qty=5)
    trades = [e for e in events if isinstance(e, Trade)]
    assert [t.exit_fill_price for t in trades] == prices
    assert [t.contracts for t in trades] == ([2, 3] if len(prices) == 2 else [5])
    assert sum(t.total_commissions for t in trades) == 8
    assert [e.contracts for e in events if isinstance(e, IntratradeRisk)] == [e.contracts for e in trades]
    report = generate_report(events, tmp_path / "report", config, partial_exits=True, capture_risk=True)
    assert report["summary"]["total_net_pnl"] == (-128 if len(prices) == 2 else -608)


def test_holiday_and_warmup():
    for d in ["2026-01-19", "2026-04-03", "2026-06-19", "2026-11-26", "2026-11-27"]:
        assert excluded(date.fromisoformat(d))
    assert not excluded(date(2026, 4, 29))
    prior = [("2026-03-05T08:31", 1050, 1050, 1050, 1050), ("2026-03-05T15:00", 1050, 1050, 1050, 1050),
             ("2026-03-06T08:31", 1000, 1000, 1000, 1000), ("2026-03-06T15:00", 1000, 1000, 1000, 1000)]
    assert not any(isinstance(e, Trade) for e in run(prior + MONDAY, mon_trend_len=2))
    with pytest.raises(ValueError, match="open exposure"):
        run(prior + MONDAY)
    with pytest.raises(ValueError, match="one-minute"):
        validate_dataset(dict(interval_seconds=900))
    with pytest.raises(ValueError, match="symbol"):
        EventStack(Parameters(), execution_config=CONFIG, instrument_symbol=" ")


def test_mirroring_and_unsupported_orders_reject():
    chart, model = example(AUDITS[SIGNAL])
    chart.inputs["MultiAccountMirrorPreview"] = "True"
    with pytest.raises(ValueError, match="single-account"):
        translate(chart, model)
    with pytest.raises(ValueError, match="ticks"):
        EventStack(Parameters(stop_points=D("10.1")), execution_config=CONFIG)
    with pytest.raises(ValueError, match="HHMM"):
        Parameters(flat_time=1560)


def test_holiday_suppression_and_occupied_morning():
    # Jan 19 is both a holiday Monday and the session after the third Friday.
    holiday = bars([("2026-01-16T15:00", 1000, 1000, 1000, 1000),
                    ("2026-01-18T17:05", 1000, 1000, 1000, 1000),
                    ("2026-01-19T08:30", 1000, 1000, 1000, 1000),
                    ("2026-01-19T08:31", 1000, 1000, 1000, 1000)])
    assert not simulate_rows(SIGNAL, holiday, back=0, UseOpex=False)
    rows = bars([("2026-03-20T15:00", 1000, 1000, 1000, 1000),
                 ("2026-03-22T17:05", 1000, 1000, 1000, 1000),
                 ("2026-03-22T17:06", 1000, 1000, 1000, 1000),
                 ("2026-03-23T08:30", 1000, 1000, 1000, 1000),
                 ("2026-03-23T08:31", 1000, 1000, 930, 940),
                 ("2026-03-23T08:32", 1000, 1000, 1000, 1000)])
    assert [leg["signal"] for leg in simulate_rows(SIGNAL, rows, back=0, UseOpex=False)] == ["MON+", "LX-S"]


def test_native_historical_session_exit_precedes_next_session_orders():
    rows = bars(MONDAY + [("2026-03-09T09:00", 1000, 1000, 1000, 1000),
                          ("2026-03-09T17:01", 1010, 1010, 1010, 1010)])
    events = simulate_rows(SIGNAL, rows, back=0)
    assert [e["signal"] for e in events] == ["MON+", "End of Day Exit"]
    assert events[-1]["at"] == "2026-03-09T14:00:00Z" and events[-1]["price"] == 1000


def test_sparse_session_settles_only_remaining_contracts_and_never_at_truncated_eof():
    rows = MONDAY + [("2026-03-09T10:00", 1000, 1065, 990, 1050)]
    with pytest.raises(ValueError, match="open exposure"):
        run(rows)
    result = run(rows + [("2026-03-10T11:00", 800, 800, 800, 800)])
    assert [(t.exit_reason, t.exit_bar_number, t.contracts, t.exit_fill_price)
            for t in result if isinstance(t, Trade)] == [
                ("take_profit", 3, 3, 1060), ("session_close", 3, 3, 1050)]
    assert len([r for r in result if isinstance(r, IntratradeRisk)]) == 2
    assert result[-1].equity == 100660


def test_rebound_cutoff():
    initial = [("2026-03-09T08:31", 1050, 1100, 1000, 1050), ("2026-03-09T15:00", 1050, 1100, 1000, 1050),
               ("2026-03-10T08:31", 1050, 1100, 1000, 1050), ("2026-03-10T15:00", 1050, 1100, 1000, 1020),
               ("2026-03-10T17:01", 1020, 1020, 1000, 1020)]
    final = [("2026-03-11T13:00", 980, 990, 970, 980), ("2026-03-11T13:01", 980, 990, 970, 980)]
    assert not simulate_rows(SIGNAL, bars(initial + final), back=0, ATRLen=1)
    prior = [("2026-03-11T12:59", 985, 990, 970, 980)]
    assert [e["signal"] for e in simulate_rows(SIGNAL, bars(initial + prior + final), back=0, ATRLen=1)] == ["REB+M"]


def test_partial_then_close_and_exact_synthetic_reference():
    rows = bars(MONDAY + [("2026-03-09T15:10", 1000, 1060, 990, 1020)])
    events = simulate_rows(SIGNAL, rows, back=0)
    period = dict(start="2026-03-08T22:05:00Z", end="2026-03-09T20:10:00Z", open_trades=[])
    ref = dict(period, sha256="synthetic", events=[
        dict(trade=1, at=at, role=role, signal=signal, side=side, quantity=qty, price=price)
        for at, role, signal, side, qty, price in [
            ("2026-03-08T22:06:00Z", "Entry", "MON+", "Buy", 6, 1000),
            (period["end"], "Exit", "LX-P", "Sell", 3, 1060),
            (period["end"], "Exit", "LX-T", "Sell", 3, 1020)]])
    replay = dict(period, events=events, settings=dict(point_value="2", tick_size=".25"))
    result = compare(ref, replay)
    assert result["exact"] and D(result["replay_gross"]) == 480
    ref["events"][1]["quantity"] = 2
    assert not compare(ref, replay)["exact"]


@pytest.mark.parametrize("symbol,tick,point", [("MNQ",".25",2), ("NQ TIP",".25",20), ("ALT",".01",1)])
def test_normal_api_and_durable_partial_report(tmp_path, symbol, tick, point):
    rows = MONDAY + [("2026-03-08T17:07", 1000, 1060, 990, 1030),
                     ("2026-03-09T15:10", 1030, 1040, 990, 1020)]
    raw = "Date,Time,Open,High,Low,Close,Volume,UpVol,DownVol\n" + "".join(
        f"{b.date},{b.time},{b.open},{b.high},{b.low},{b.close},10,5,5\n" for b in bars(rows))
    with ResearchClient(create_app(tmp_path / "datasets.sqlite3")) as client:
        desc = next(s for s in client.get("/api/strategies").json() if s["id"] == "event_stack")
        values = {item["name"]: item["default"] for item in desc["parameters"]}
        values["max_bars_back"] = 0
        saved = client.post("/api/datasets", params=dict(filename="synthetic.csv", name="Synthetic "+symbol, symbol=symbol,
                            source_timezone="America/Chicago", tick_size=tick, point_value=str(point)), content=raw)
        assert saved.status_code == 201, saved.text
        response = client.post("/api/backtests", json=dict(dataset_id=saved.json()["id"], strategy_id="event_stack",
            strategy_parameters=values, report_detail="full", reuse_results=False, execution_settings=dict(
                initial_capital="100000", commission_per_contract_per_side="1.30", slippage_ticks=0)))
        assert response.status_code == 201, response.text
        report = response.json()
        assert D(report["summary"]["total_net_pnl"]) == 240 * point - D("15.60")
        path = "/api/backtests/" + report["id"]
        assert [t["contracts"] for t in client.get(path + "/trades").json()["items"]] == [3, 3]
        equity = client.get(path + "/equity")
        assert equity.status_code == 200, equity.text
        assert [D(r["equity"]) for r in equity.json()["items"]] == [
            100000, 100000 + 180 * point - D("7.80"), 100000 + 240 * point - D("15.60")]
        folder = tmp_path / "backtest_runs" / report["id"]
        chart, _ = example(AUDITS[SIGNAL])
        for final_price in (1020, 1021):
            book = workbook([1, 1, "EntryLong", "MON+", "2026-03-08T17:06", 1000, 6],
                            ["", 2, "ExitLong", "LX-P", "2026-03-08T17:07", 1060, 3],
                            ["", 3, "ExitLong", "LX-T", "2026-03-09T15:10", final_price, 3],
                            start="2026-03-08T17:05", end="2026-03-09T15:10", strategy=SIGNAL,
                            symbol=symbol, study_inputs=chart.inputs)
            result = check((folder / "report.json").read_bytes(), (folder / "trades.csv").read_bytes(),
                           base64.b64decode(book.xlsx))
            assert result["exact"] == (final_price == 1020)
            assert result["matched"] == (3 if final_price == 1020 else 2)
            assert result["diagnostic_only"]
