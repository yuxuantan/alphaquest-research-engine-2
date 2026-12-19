from datetime import timedelta
import os
from pathlib import Path
import subprocess
import sys
import threading

import pytest

from alphaquest import multicharts_alerts as alerts
from alphaquest.multicharts_audit import Capture
from test_multicharts_audit import binding, capture, order


def snapshot(*rows, seconds=10):
    c = Capture.model_validate(capture(*rows))
    # Use a separate clock for observation, generation and completion.
    shift = timedelta(hours=12) - timedelta(seconds=seconds)
    return c.model_copy(update={k: getattr(c, k) - shift for k in ("start", "end", "captured")})


def queued(db):
    return [r[0] for r in db.execute("SELECT body FROM pending ORDER BY id")]


def test_silent_baseline_rolling_partial_restart_aliases_and_order_reuse(tmp_path):
    path = tmp_path / "state.db"
    db = alerts.open_state(path)
    partial = order(filled=1, state="PartiallyFilled", final=None)
    alerts.record(db, snapshot(order(id=14), partial, seconds=3))
    assert not queued(db)
    finished = order(price=123.25)
    alerts.record(db, snapshot(finished, {**finished, "chart_symbol": "MNQ"}, order(id=18, filled=0)))
    first, = queued(db)
    assert "Buy 1" in first and "2/2 filled | avg 123.25" in first
    assert "Completed Dec 07 07:00:04 EST" in first
    db.close()
    db = alerts.open_state(path)
    alerts.record(db, snapshot(finished, order(generated="2026-12-07T12:00:01Z"), order(account="Other"),
                               order(profile="Broker"), order(id=19, final="2026-12-07T12:00:02Z")))
    assert len(queued(db)) == 4
    alerts.record(db, snapshot(partial))
    alerts.record(db, snapshot(finished))
    assert len(queued(db)) == 4
    db.close()


def test_partial_cancelled_unlinked_manual_conflicts_and_unfilled():
    db = alerts.open_state(":memory:")
    alerts.record(db, snapshot(seconds=1))
    manual = order(manual=True, name="", strategy="Manual Trading", account="SENSITIVE1234",
                   filled=1, state="Cancelled", side="Sell")
    status = alerts.record(db, snapshot(manual, order(id=19), order(id=19, price=5),
                                        order(id=20, filled=0, state="Rejected")))
    assert "Conflicting" in status
    msg, = queued(db)
    assert "FILL PARTIAL" in msg and "Manual / unlinked" in msg and "Sell 1" in msg
    assert "SENSITIVE" not in msg and "***1234" in msg and "Cancelled | Seen" in msg
    alerts.record(db, snapshot(manual, order(id=19)))
    assert len(queued(db)) == 2


def test_mirror_follower_exit_uses_exact_leader_not_similar_order():
    link = binding(order_role="Exit", signal="BO-LT", side="Sell", kind="Limit")
    follower = order(id=19, account="Follower", manual=True, name="", strategy="Manual Trading",
                     kind="Limit", limit=120, role="Entry", side="Sell", bindings=[link])
    leader = order(name="AQwire", strategy="OFB_TwinContinuation_Signal", role="Exit", side="Sell",
                   bindings=[{**link, "role": "leader"}])
    other = order(id=18, strategy="OFB_Noise_Signal", bindings=[binding(role="leader", episode="unrelated")])
    c = snapshot(follower, other, leader)
    msg = alerts.message(c.rows[0], 2, c)
    assert "LONG EXIT" in msg and "Twin Continuation | BO-LT | Breakout / Profit target" in msg
    assert "follower chart" in msg and "Limit 120" in msg
    c = snapshot(follower, other)
    assert "Unattributed | BO-LT" in alerts.message(c.rows[0], 2, c)
    follower["bindings"].append(binding(order_role="Entry", signal="other"))
    c = snapshot(follower, leader)
    assert alerts.message(c.rows[0], 2, c).startswith("FILL |")


@pytest.mark.parametrize("strategy,name,label", [
    ("Noise", "ShortEMAExit", "EMA / noise trail"),
    ("Noise", "RevToShort", "REVERSAL"),
    ("Noise", "Profit Target", "Noise | Profit Target"),
    ("RelStrength", "RS.S", "Negative NQ vs ES residual"),
    ("OvernightBiasORB", "S-SL-FB", "Stop loss (fill bar)"),
    ("TwinContinuation", "MO-LX", "Momentum / Timed exit"),
    ("VwapPullbackADX", "EOD.L", "End of day"),
    ("Other", "Unlisted\nALERT injected", "OFB_Other_Signal | Unlisted ALERT injected"),
])
def test_signal_specific_terms(strategy, name, label):
    c = snapshot(order(strategy=f"OFB_{strategy}_Signal", name=name, kind="Stop", stop=119.5))
    msg = alerts.message(c.rows[0], 2, c)
    assert label in msg and "Stop 119.5" in msg and len(msg.splitlines()) == 5


@pytest.mark.parametrize("ack", [True, False])
def test_monitor_handoff_requires_ack(monkeypatch, ack):
    db = alerts.open_state(":memory:")
    alerts.record(db, snapshot(seconds=1))
    stop, accepted = threading.Event(), threading.Event()
    output = []

    def emit(line, **options):
        output.append(line)
        if line.startswith("ALERT "):
            if ack:
                accepted.set()
            stop.set()

    monkeypatch.setattr(alerts, "read_fills", lambda: snapshot(order()))
    monkeypatch.setattr(alerts, "print", emit, raising=False)
    alerts.watch(db, stop, accepted)
    assert output[-1].startswith("ALERT LONG ENTRY") and output[-1].count("\t") == 4
    assert bool(queued(db)) != ack


@pytest.mark.skipif(sys.platform != "win32", reason="MultiCharts is Windows-only")
def test_indicator_worker_pipe(tmp_path):
    # Inject only the SDK capture. Use the actual process, Windows lock, state, alert and ACK.
    root = alerts.ROOT
    indicator = (root / "multicharts/AQTradeFillAlerts.cs").read_text()
    indicator = indicator.replace("__ALPHAQUEST_ROOT__", str(root)).replace(
        r'Path.Combine(Root, @".venv\Scripts\python.exe")',
        '@"' + sys.executable + '"')
    bootstrap = tmp_path / "fixture.py"
    sample = snapshot(order(name="NoiseLong", strategy="OFB_Noise_Signal"),
                      order(id=18, role="Exit", side="Sell", name="Profit Target", strategy="OFB_Noise_Signal"))
    bootstrap.write_text(
        "from alphaquest import multicharts_alerts as a\n"
        "from alphaquest.multicharts_audit import Capture\n"
        f"c = Capture.model_validate_json({sample.model_dump_json()!r})\n"
        "a.read_fills = lambda: c\n"
        "a.main()\n")
    indicator = indicator.replace("-E -s -m alphaquest.multicharts_alerts",
                                  r"""-E -s -c \"import os;exec(open(os.environ['AQ_FIXTURE']).read())\"""")
    source = tmp_path / "Indicator.cs"
    source.write_text(indicator)
    exe = tmp_path / "Check.exe"
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    subprocess.run([compiler, "/nologo", f"/out:{exe}", source,
                    root / "tests/multicharts_fill_alerts/Host.cs"], check=True)
    directory = tmp_path / "AlphaQuest/FillAlerts"
    directory.mkdir(parents=True)
    db = alerts.open_state(directory / "alerts.sqlite3")
    alerts.record(db, snapshot(seconds=1))
    env = {**os.environ, "LOCALAPPDATA": str(tmp_path), "AQ_FIXTURE": str(bootstrap)}
    subprocess.run([exe], env=env, check=True, timeout=18)
    assert not queued(db)
    assert db.execute("SELECT COUNT(*) FROM seen").fetchone()[0] == 2
    db.close()
