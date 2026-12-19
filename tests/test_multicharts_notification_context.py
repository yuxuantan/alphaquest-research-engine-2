from datetime import timedelta
from pathlib import Path
import json
import os
import subprocess

import pytest

from alphaquest import multicharts_alerts as alerts
from alphaquest.multicharts_alert_contract import check, inspect_signal
from alphaquest.multicharts_audit import SignalLog
from alphaquest.multicharts_fill_context import FillCapture
from alphaquest.multicharts_signals import read_decisions
from test_multicharts_alerts import snapshot, queued
from test_multicharts_audit import binding, order
from test_multicharts_signals import CLOCK, ENTRY, events

META = dict(chart=1, strategy_id="55", resolution="15 Minutes", currency="USD",
            point_value=2, instrument_currency=0)


def enriched(*orders, log=None, terms=None):
    payload = snapshot(*orders, seconds=3600).model_dump()
    payload.update(format="alphaquest-multicharts-fills-v2", terms=terms or [META] * len(orders))
    result = FillCapture.from_reader(payload)
    if log is not None:
        result.signal_log = SignalLog(events=log, issues=[])
    return result


def trade(**updates):
    return order(**dict(dict(strategy="OFB_Future_Signal", price=25000, name="LongEntry", declaration=None, chart_symbol="MNQZ6"),
                        **updates))


def close(**updates):
    return trade(**dict(dict(id=18, price=25050, name="LongTP", kind="Limit", limit=25050,
                             role="Exit", side="Sell", generated=CLOCK + timedelta(seconds=7),
                             final=CLOCK + timedelta(minutes=42, seconds=4)), **updates))


def recorded():
    return events([
        dict(ENTRY, name="LongEntry", trigger="Range break", diagnostics="ADX 28.4"),
        dict(ENTRY, role="Exit", side="Sell", kind="Stop", name="LongSL", stop=24975),
        dict(ENTRY, role="Exit", side="Sell", kind="Limit", name="LongTP", limit=25050),
    ], start=CLOCK)


def context(log=None, **kw):
    return enriched(trade(), close(), log=log, **kw)


def message(c, n=0):
    return alerts.message(c.rows[n], c.rows[n].filled, c)


def test_new_strategy_planned_and_realized_amounts_and_restart(tmp_path):
    log = recorded()
    for item in log:
        item.update(strategy="OFB_Future_Signal", minutes=15)
    c = context(log)
    entry, exit_msg = message(c), message(c, 1)
    assert "Timeframe 15 Minutes" in entry and "Range break | ADX 28.4" in entry
    assert "Stop 24975 | Risk USD 100.00 | Target 25050 | Reward USD 200.00 | 2.00R" in entry
    assert "LongTP | Long profit target" in exit_msg
    assert "Entry 25000 | +50.0000 pts | Gross USD +200.00 | +2.00R | Held 0:42:00" in exit_msg
    path = tmp_path / "state.db"
    db = alerts.open_state(path)
    alerts.record(db, snapshot(seconds=1))
    alerts.record(db, c)
    db.close()
    db = alerts.open_state(path)
    alerts.record(db, c)
    assert queued(db) == [entry, exit_msg]
    db.close()


def test_partial_exit_cumulative_not_last_fill_and_overclose_guard():
    first = close(filled=1, state="PartiallyFilled", final=None)
    c = enriched(trade(), first)
    assert "Gross USD +100.00" in message(c, 1) and "Held" not in message(c, 1)
    db = alerts.open_state(":memory:")
    alerts.record(db, snapshot(seconds=1))
    alerts.record(db, c)
    alerts.record(db, enriched(trade(), close(price=25055)))
    assert "Sell 1" in queued(db)[-1] and "Gross USD +220.00" in queued(db)[-1]
    assert "Gross" not in message(enriched(trade(filled=1, quantity=1), close()), 1)
    assert "Gross" not in message(enriched(trade(), trade(id=99), close()), 2)


def test_cancelled_partial_entry_and_split_exit_quantity():
    partial = trade(state="Cancelled", filled=1)
    result = message(enriched(partial, close(quantity=1, filled=1)), 1)
    assert "Gross USD +100.00" in result and "Held" not in result
    first = close(quantity=1, filled=1, final=CLOCK + timedelta(minutes=3))
    second = close(id=21, quantity=1, filled=1, price=25020)
    assert "Gross USD +40.00" in message(enriched(trade(), first, second), 2)
    assert "Gross" not in message(enriched(trade(), first, close(id=21)), 2)


@pytest.mark.parametrize("change", [
    {"account": "Other"}, {"symbol": "Other"}, {"manual": True}, {"strategy": "Other"},
    {"workspace": "Other"}, {"side": "Buy"}, {"price": None}, {"final": CLOCK},
])
def test_incompatible_exit_never_supplies_profit(change):
    assert "Exit order |" not in message(enriched(trade(), close(**change)), 1)


def test_unrelated_chart_and_unknown_or_mapped_cash():
    assert "Exit order |" not in message(context(terms=[META, dict(META, chart=2)]), 1)
    for changes in (dict(currency="EUR"), dict(instrument_currency=5), dict(point_value=20)):
        msg = message(context(terms=[dict(META, **changes)] * 2), 1)
        assert "pts" in msg and "Gross" not in msg
    assert "Gross" not in message(enriched(trade(chart_symbol="NQ"), close()), 1)


def test_native_stop_per_contract_short_loss_and_bad_decisions():
    log = events([dict(ENTRY, name="ShortEntry", side="Sell", trigger="Range"),
                  dict(name="StopLoss", action="native", mode="PerContract", amount=50, role="Exit")])
    for e in log:
        e.update(strategy="OFB_Future_Signal")
    c = enriched(trade(name="ShortEntry", side="Sell"),
                 close(name="ShortSL", price=25025, side="Buy", kind="Stop", limit=None, stop=25025), log=log)
    assert "Stop 25025 | Risk USD 100.00" in message(c)
    assert "Gross USD -100.00 | -1.00R" in message(c, 1)
    for bad in (log[:-1], log + [dict(e, run="second") for e in log],
                [dict(e, account="Other") for e in log], [dict(e, reversal=True) for e in log]):
        c.signal_log = SignalLog(events=bad, issues=[])
        assert "Plan" not in message(c) and "Range" not in message(c)


def test_router_match_by_episode_and_account_with_own_quantity_and_price():
    def link(name, role, side, kind, actor):
        return binding(role=actor, order_role=role, signal=name, logical_order="chart/1/" + name,
                       side=side, kind=kind, leader_profile="Paper", leader_account="Primary")
    e = ("LongEntry", "Entry", "Buy", "Market")
    x = ("LongTP", "Exit", "Sell", "Limit")
    manual = dict(account="Follower", manual=True, strategy="Manual Trading", quantity=1, filled=1)
    c = enriched(trade(bindings=[link(*e, "leader")]), close(bindings=[link(*x, "leader")]),
                 trade(**manual, price=25001, bindings=[link(*e, "follower")]),
                 close(**manual, role="Entry", price=25051, bindings=[link(*x, "follower")]),
                 terms=[META, META, None, None])
    msg = message(c, 3)
    assert "LONG EXIT" in msg and "Entry 25001" in msg and "Gross USD +100.00" in msg
    c.rows[3].bindings[0].episode = "chart/2"
    assert "Gross" not in message(c, 3)


def test_legacy_and_new_declarations(tmp_path):
    target = tmp_path / "report.json"
    check(alerts.ROOT / "multicharts/signals", target)
    data = json.loads(target.read_text())
    assert len(data["signals"]) >= 5 and data["synthetic"]
    path = tmp_path / "OFB_New_Signal.cs"
    path.write_text('''class OFB_New_Signal {
        string AuditBrokerSymbol;
        void Start() {
            multiAccount.MirrorMarketNextBar(Contracts.UserSpecified, "ShortEntry", EOrderAction.SellShort);
            multiAccount.MirrorStop(Contracts.UserSpecified, "ShortSL", EOrderAction.BuyToCover);
            using (var mirrorDecision = multiAccount.BeginMirrorDecision()) {
                multiAccount.DecisionContext("Break", "ATR", atr);
                multiAccount.MirrorSend(entry, 1);
                mirrorDecision.Complete();
            }
        }
    }''')
    assert len(inspect_signal(path)) == 2
    valid = path.read_text()
    path.write_text(valid.replace("mirrorDecision.Complete();", """
            multiAccount.MirrorLimit(Contracts.UserSpecified, orderName, EOrderAction.BuyToCover);
            mirrorDecision.Complete();"""))
    with pytest.raises(ValueError, match="literal name"):
        inspect_signal(path)
    path.write_text(valid.replace("ShortSL", "LongSL"))
    with pytest.raises(ValueError, match="wrong action"):
        inspect_signal(path)
    path.write_text(path.read_text().replace("LongSL", "ShortSL").replace("DecisionContext", "SkipContext"))
    with pytest.raises(ValueError, match="DecisionContext"):
        inspect_signal(path)


def test_health_outage_threshold(tmp_path):
    path = tmp_path / "db"
    db = alerts.open_state(path)
    alerts.update_health(db, 1, 2, True, "failed")
    assert not queued(db) and alerts.health(path, 3)["state"] == "retrying"
    alerts.update_health(db, 1, 121, True, "failed")
    assert not queued(db)
    alerts.update_health(db, 1, 122, True, "failed")
    assert len(queued(db)) == 1 and "offline" in queued(db)[0]
    db.close()


def test_health_missing_db_does_not_create_any_state(tmp_path):
    import sqlite3
    path = tmp_path / "not-installed"
    with pytest.raises(sqlite3.OperationalError):
        alerts.health(path, 0)
    assert not path.exists()


def test_health_recovery_reopens_pending(tmp_path):
    path = tmp_path / "db"
    db = alerts.open_state(path)
    alerts.update_health(db, 1, 2, True, "failed")
    alerts.update_health(db, 1, 122, True, "failed")
    db.close()
    db = alerts.open_state(path)
    alerts.update_health(db, 124, 130, True, "failed")
    assert len(queued(db)) == 1
    alerts.update_health(db, 124, 131, False, "ok")
    alerts.update_health(db, 124, 132, False, "ok")
    assert len(queued(db)) == 2 and "recovered" in queued(db)[-1]
    assert alerts.health(path, 133)["state"] == "waiting"
    assert alerts.health(path, 270)["state"] == "stalled"
    db.close()


@pytest.mark.skipif(os.name != "nt", reason="Windows .NET Framework compiler")
@pytest.mark.parametrize("name", ["relative_strength", "noise", "orb_validation", "overnight_bias_orb"])
def test_real_signal_doubles(name, tmp_path):
    root = alerts.ROOT
    folder = root / "tests" / ("multicharts_" + name)
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    common = [root / "multicharts" / ("AQOrderMirror" + part + ".cs")
              for part in ("Core", "Journal", "Attribution", "Binary", "History", "Pump", "Host")]
    sources = [*common, root / "multicharts/AQMultiAccountRouting.cs", root / "multicharts/AQSignalAudit.cs",
               root / "tests/multicharts_orb_validation/HostDoubles.cs",
               root / "tests/multicharts_account_routing/TradingDoubles.cs", folder / "Program.cs"]
    signals = {"orb_validation": "vwap_pullback_adx"}
    sources.extend((root / "multicharts/signals" / signals.get(name, name)).glob("*.cs"))
    if name == "overnight_bias_orb":
        wrapper = tmp_path / "Entry.cs"
        wrapper.write_text("class Entry {static void Main() {OvernightBiasOrbHostChecks.Run();}}")
        sources.append(wrapper)
    program = tmp_path / "Signal.exe"
    flags = "AQ_ROUTING_TEST" + (",AQ_AUDIT_TEST" if name == "relative_strength" else "")
    subprocess.run([compiler, "/nologo", "/define:" + flags, "/r:System.Runtime.Serialization.dll",
                    "/r:System.IO.Compression.dll", "/r:System.Drawing.dll", "/out:" + str(program),
                    *sources], check=True)
    subprocess.run([program, root / "calendars"], check=True,
                   env={**os.environ, "AQ_TEST_AUDIT_DIR": str(tmp_path)}, timeout=30)
    if name == "relative_strength":
        from datetime import datetime, timezone
        c = snapshot()
        c.end = datetime.now(timezone.utc) + timedelta(seconds=2)
        c.start = c.end - timedelta(days=1)
        log = read_decisions(c, tmp_path)
        sent, = [e for e in log.events if e.action == "order"]
        assert sent.trigger == "NQ vs ES" and "Z " in sent.diagnostics and "Beta " in sent.diagnostics
