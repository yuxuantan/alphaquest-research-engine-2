"""Read-only fill monitor. Only the MultiCharts indicator can issue an alert."""
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import threading
import time
from datetime import timedelta
from zoneinfo import ZoneInfo

from .multicharts_audit import review_order, stamp
from .multicharts_fill_context import FillCapture, details, physical
from .multicharts_signals import read_decisions

ROOT = Path(__file__).resolve().parents[1]
READER = ROOT / "build/multicharts-alerts/ReadMultiChartsFillsV2.exe"
EASTERN = ZoneInfo("America/New_York")

STRATEGIES = {
    "OFB_Noise_Signal": "Noise",
    "OFB_OvernightBiasORB_Signal": "Overnight Bias ORB",
    "OFB_RelStrength_Signal": "Relative Strength",
    "OFB_TwinContinuation_Signal": "Twin Continuation",
    "OFB_VwapPullbackADX_Signal": "VWAP Pullback ADX",
}

STANDARD = {
    "LongEntry": ("Buy", "Entry", "Long setup"),
    "ShortEntry": ("Sell", "Entry", "Short setup"),
    "LongSL": ("Sell", "Exit", "Long stop loss"),
    "ShortSL": ("Buy", "Exit", "Short stop loss"),
    "LongTP": ("Sell", "Exit", "Long profit target"),
    "ShortTP": ("Buy", "Exit", "Short profit target"),
    "TimeExit": (None, "Exit", "Scheduled exit"),
    "ReversalExit": (None, "Exit", "Opposite signal"),
    "TrailingExit": (None, "Exit", "Trailing stop exit"),
}
for suffix in ("TimeExit", "ReversalExit", "TrailingExit"):
    for direction, exit_side in (("Long", "Sell"), ("Short", "Buy")):
        STANDARD[direction + suffix] = (exit_side, "Exit", STANDARD[suffix][2])

# Explain named instructions only. Never reconstruct indicator values from a fill.
REASONS = {
    "Noise": {
        "NoiseLong": "Close above upper noise band", "NoiseShort": "Close below lower noise band",
        "RevToLong": "Reversal to long", "RevToShort": "Reversal to short",
        **{side + "RevExit": "Opposite signal" for side in ("Long", "Short")},
        **{side + "EMAExit": "EMA / noise trail" for side in ("Long", "Short")},
        **{"Flat" + side + "1430": "Scheduled flatten" for side in ("Long", "Short")},
    },
    "Relative Strength": {
        "RS.L": "Positive NQ vs ES residual", "RS.S": "Negative NQ vs ES residual",
        "RS.LF": "Timed flatten", "RS.SF": "Timed flatten",
    },
    "Overnight Bias ORB": {
        "ORB_L": "Break above opening range", "ORB_S": "Break below opening range",
        "XL": "Timed flatten", "XS": "Timed flatten",
        **{side + "-" + leg + suffix: label + (" (fill bar)" if suffix else "")
           for side in "LS" for leg, label in (("SL", "Stop loss"), ("TP", "Profit target"))
           for suffix in ("", "-FB")},
    },
    "Twin Continuation": {
        **{"BO-" + side + code: "Breakout / " + label for side in "LS"
           for code, label in (("", "Entry"), ("S", "Stop loss"), ("T", "Profit target"),
                               ("X", "Timed exit"), ("0", "Invalid stop exit"))},
        **{"MO-" + side + code: "Momentum / " + label for side in "LS"
           for code, label in (("", "Entry"), ("S", "Stop loss"), ("X", "Timed exit"), ("X2", "Date change"))},
    },
    "VWAP Pullback ADX": {
        **{side + code: label for side in ("Long", "Short")
           for code, label in (("", "VWAP pullback"), (" SL", "Stop loss"), (" TP", "Profit target"))},
        "EOD.L": "End of day", "EOD.S": "End of day",
    },
}


def clean(value):
    return " ".join((value or "").split())[:64]


def price(value):
    return f"{value:.10f}".rstrip("0").rstrip(".") if value is not None else "unavailable"


def message(order, delta, capture, rows=None):
    review = review_order(order, capture.start, capture.end)
    signal = review["signal"] or ""
    role = review["role"]
    strategy = order.strategy if not order.manual else None
    route = ""
    if order.bindings and not signal:
        role, strategy = None, "Multiple router links"
        signal = " / ".join(sorted({b.signal for b in order.bindings if not b.signal.startswith("operator-close:")}))
    elif order.bindings:
        binding = order.bindings[0]
        route = f" | {binding.role} {clean(binding.instance)[:8]}"
        if any(b.intervention for b in order.bindings):
            route += " (intervention)"
        if binding.role == "follower":
            # The SDK calls unmanaged sells 'Entry' even for protective exits.
            roles = {b.order_role for b in order.bindings}
            role = binding.order_role if len(roles) == 1 else None
            owners = {o.strategy for o in capture.rows if not o.manual and o.strategy
                      for b in o.bindings if b.role == "leader" and b.instance == binding.instance
                      and b.episode == binding.episode}
            strategy = next(iter(owners)) if len(owners) == 1 else None
    elif order.manual or order.strategy == "Manual Trading":
        # A manual buy or sell can open, reduce or reverse a position.
        strategy, signal = "Manual / unlinked", order.name or ""
        role = "Exit" if order.role == "Exit" else None
    strategy = STRATEGIES.get(strategy, strategy) or "Unattributed"
    if signal.startswith("operator-close:"):
        signal = "Operator close"
    signal = re.sub(r"^native:(StopLoss|ProfitTarget|SessionExit)(?:#\d+)?$", r"\1", signal)
    reason = REASONS.get(strategy, {}).get(signal)
    if signal in STANDARD and strategy != "Manual / unlinked":
        side, expected_role, description = STANDARD[signal]
        if expected_role == role and (not side or side == order.side):
            reason = description
    action = {("Entry", "Buy"): "LONG ENTRY", ("Entry", "Sell"): "SHORT ENTRY",
              ("Exit", "Sell"): "LONG EXIT", ("Exit", "Buy"): "SHORT EXIT"}.get((role, order.side), "FILL")
    if strategy == "Noise" and signal in {"RevToLong", "RevToShort"}:
        action = "REVERSAL"
    account = "***" + clean(order.account)[-4:] if order.account else "unassigned"
    if order.account and any(other != order.account and clean(other)[-4:] == clean(order.account)[-4:]
                             for p in capture.profiles if p.name == order.profile
                             for other in (*p.accounts, *p.retained_accounts)):
        account += "-" + hashlib.sha256(order.account.encode()).hexdigest()[:6]
    terms = clean(order.kind)
    for key in ("stop", "limit"):
        if key in order.kind.lower() and getattr(order, key) is not None:
            terms += (" " if key == order.kind.lower() else f" {key} ") + price(getattr(order, key))
    partial = " PARTIAL" if order.filled < order.quantity else ""
    completed = order.final and order.state == "Filled"
    clock = order.final if completed else capture.captured
    lines = [
        f"{action}{partial} | {clean(order.symbol or order.chart_symbol) or '?'} | {clean(order.side)} {delta}",
        f"{clean(strategy)}" + (f" | {clean(signal)}" if signal else "") + (f" | {reason}" if reason else ""),
        f"{order.filled}/{order.quantity} filled | avg {price(order.price)} | {terms}",
        f"{clean(order.profile)} {account}{route}",
        f"#{order.id} | {clean(order.state)} | " + ("Completed" if completed else "Seen")
        + clock.astimezone(EASTERN).strftime(" %b %d %H:%M:%S %Z"),
    ]
    if rows is None:
        rows = list({physical(o): o for o in capture.rows}.values())
    if rows:
        lines[3:3] = details(order, rows, capture.signal_log)
    return "\n".join(lines)


def open_state(path):
    db = sqlite3.connect(path)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS seen (physical TEXT PRIMARY KEY, filled INTEGER, last_seen REAL);
        CREATE TABLE IF NOT EXISTS pending (id INTEGER PRIMARY KEY AUTOINCREMENT, body TEXT);
        CREATE TABLE IF NOT EXISTS monitor (id INTEGER PRIMARY KEY, baseline REAL, last_scan REAL);
        CREATE TABLE IF NOT EXISTS reader_health (
            id INTEGER PRIMARY KEY, started REAL, attempt REAL, failure_since REAL, diagnostic TEXT, warned INTEGER);
    """)
    return db


def record(db, capture, load_log=None):
    """Atomically checkpoint cumulative counts and queue only newly observed volume."""
    if capture.end - capture.start != timedelta(days=1) or capture.captured < capture.end:
        raise ValueError("Invalid capture window")
    previous = db.execute("SELECT baseline,last_scan FROM monitor WHERE id=1").fetchone()
    now = capture.end.timestamp()
    baseline = previous[0] if previous else now
    rows = {}
    conflicts = set()
    for order in capture.rows:
        if not order.filled:
            continue
        identity = [*physical(order)[:3], stamp(order.generated)]
        key = hashlib.sha256(json.dumps(identity).encode()).hexdigest()
        if key in rows and rows[key].model_dump(exclude={"chart_symbol"}) != order.model_dump(exclude={"chart_symbol"}):
            conflicts.add(key)
        rows[key] = order
    unique = list(rows.values()) if not conflicts else []
    with db:
        for key, order in sorted(rows.items(), key=lambda item: (item[1].final or capture.captured, item[1].id)):
            if key in conflicts:
                continue
            prior = db.execute("SELECT filled FROM seen WHERE physical=?", (key,)).fetchone()
            count = prior[0] if prior else 0
            if previous and order.filled > count and (not order.final or order.final.timestamp() >= baseline):
                # Audit evidence is optional. Load once per batch, only when there is new volume.
                if load_log and capture.signal_log is None:
                    try:
                        capture.signal_log = load_log(capture)
                    except (OSError, ValueError):
                        pass
                    load_log = None
                body = message(order, order.filled - count, capture, unique)
                db.execute("INSERT INTO pending(body) VALUES(?)", (body,))
            db.execute("INSERT OR REPLACE INTO seen VALUES(?,?,?)", (key, max(count, order.filled), now))
        db.execute("DELETE FROM seen WHERE last_seen < ?", (now - 7 * 86400,))
        db.execute("INSERT OR REPLACE INTO monitor VALUES(1,?,?)", (baseline, now))
    if conflicts:
        return f"Conflicting records for {len(conflicts)} orders. Check Trade audit. Other fills still monitored."
    if not previous:
        return "Initial baseline saved. Watching all accounts."
    if previous[1] < capture.start.timestamp():
        return "Gap exceeds the 24-hour reader window. Check older executions manually."
    return "Watching all accounts."


def read_fills():
    result = subprocess.run([str(READER), "--fills"], capture_output=True, timeout=45,
                            creationflags=subprocess.CREATE_NO_WINDOW, check=True)
    payload = json.loads(result.stdout)
    return FillCapture.from_reader(payload)


def health(path, now):
    """Read-only status usable even when the workspace or MultiCharts is closed."""
    from contextlib import closing
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        row = db.execute("""SELECT h.started,h.attempt,h.failure_since,h.diagnostic,m.last_scan,
                            (SELECT count(*) FROM pending) FROM reader_health h
                            LEFT JOIN monitor m ON h.id=m.id WHERE h.id=1""").fetchone()
    if not row:
        return dict(state="starting")
    started, attempt, failure, diagnostic, last, pending = row
    age = now - attempt
    state = ("stalled" if age > 120 or age < -5 else "retrying" if failure is not None
             else "waiting" if pending else "watching")
    return dict(state=state, started=started, last_scan=last, seconds_since_attempt=round(age),
                pending=pending, failure_since=failure, diagnostic=diagnostic)


def update_health(db, started, now, error, status):
    prior = db.execute("SELECT failure_since,warned FROM reader_health WHERE id=1").fetchone()
    since = prior[0] if prior and prior[0] is not None else now
    warned = bool(prior and prior[1])
    offline = error and (warned or now - since >= 120)
    with db:
        db.execute("INSERT OR REPLACE INTO reader_health VALUES (1,?,?,?,?,?)",
                   (started, now, since if error else None, status, offline))
        if offline and not warned:
            db.execute("INSERT INTO pending(body) VALUES(?)",
                       ("AQ monitor offline | Capture failed for 2 minutes. Check MultiCharts and the reader.",))
        elif warned and not offline:
            db.execute("INSERT INTO pending(body) VALUES(?)",
                       ("AQ monitor recovered | Order history is readable again. Review any missed activity.",))


def watch(db, stop, accepted):
    last_status = None
    started = time.time()
    next_scan = 0
    while not stop.is_set():
        if time.monotonic() >= next_scan:
            error = False
            try:
                capture = read_fills()
                status = record(db, capture, read_decisions)
                if capture.warnings:
                    status += " Some mirror journals unavailable."
            except (KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError) as exc:
                error = True
                status = f"Capture failed ({type(exc).__name__}). Check MultiCharts and the reader. Retrying."
            update_health(db, started, time.time(), error, status)
            if last_status != status:
                prefix = "Reader started. " if last_status is None else ""
                print("STATUS " + prefix + status, flush=True)
                last_status = status
            next_scan = time.monotonic() + 3
        row = db.execute("SELECT id,body FROM pending ORDER BY id LIMIT 1").fetchone()
        if row is None:
            stop.wait(0.5)
            continue
        # Single outstanding message. A restart before the ACK can repeat it.
        accepted.clear()
        print("ALERT " + row[1].replace("\n", "\t"), flush=True)
        while not accepted.wait(1):
            if stop.is_set():
                return
        with db:
            db.execute("DELETE FROM pending WHERE id=?", (row[0],))


def main():
    import msvcrt
    root = Path(os.environ["LOCALAPPDATA"]) / "AlphaQuest" / "FillAlerts"
    if sys.argv[1:] == ["--health"]:
        try:
            result = health(root / "alerts.sqlite3", time.time())
        except sqlite3.Error:
            result = dict(state="unavailable")
        print(json.dumps(result))
        return 0 if result["state"] in {"watching", "waiting"} else 1
    root.mkdir(parents=True, exist_ok=True)
    sys.stdout.reconfigure(encoding="utf-8")
    stop, accepted = threading.Event(), threading.Event()

    def commands():
        try:
            for line in sys.stdin:
                if line.strip() == "ACK":
                    accepted.set()
        finally:
            stop.set()

    with (root / "monitor.lock").open("a+b") as lock:
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            print("STATUS Another fill monitor is active. Use one chart only.", flush=True)
            return
        threading.Thread(target=commands, daemon=True).start()
        db = open_state(root / "alerts.sqlite3")
        try:
            watch(db, stop, accepted)
        finally:
            db.close()


if __name__ == "__main__":
    sys.exit(main())
