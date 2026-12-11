"""Live chart decisions, their observed calculation intervals and order reconciliation."""
from collections import Counter, defaultdict
from datetime import datetime, timedelta
import hashlib
import json
import math
import os
from pathlib import Path

from .multicharts_audit import SignalEvent, SignalLog, stamp


def read_decisions(capture, root=None):
    directory = root or Path(os.environ["LOCALAPPDATA"]) / "AlphaQuest" / "SignalAudit"
    events, issues = [], []
    # A preceding bar can own a submission just inside the window.
    lower = capture.start - timedelta(days=1)
    try:
        for path in sorted(directory.glob("*.jsonl")):
            if not stamp(lower)[:10] <= path.name[:10] <= stamp(capture.end)[:10]:
                continue
            try:
                with path.open("rb") as stream:
                    for number, line in enumerate(stream, 1):
                        try:
                            if not line.endswith(b"\n"):
                                raise ValueError("Incomplete append")
                            event = SignalEvent.model_validate_json(line)
                        except ValueError:
                            issues.append(f"Unreadable decision record in {path.name} at line {number}")
                            continue
                        if lower <= event.at < capture.end:
                            events.append(event)
            except OSError:
                issues.append(f"Cannot read signal log {path.name}")
    except OSError:
        issues.append("Cannot enumerate live signal logs")
    if not events:
        issues.append("No live chart calculations recorded. Check recorder installation and chart activity.")
    return SignalLog(events=events, issues=issues)


def scope(event):
    return event.profile, event.account, event.strategy, event.instance, event.contract or event.symbol


def frames(log):
    """Only complete, uninterrupted calculation frames can certify absence."""
    runs = defaultdict(dict)
    broken = set()
    for event in log.events:
        prior = runs[event.run].setdefault(event.sequence, event)
        if prior != event:
            broken.add(event.run)
    for run, indexed in runs.items():
        group = []
        for seq in sorted(indexed):
            event = indexed[seq]
            if event.action == "begin" and group:
                yield group, False
                group = []
            group.append(event)
            if event.action in {"complete", "fault"}:
                first = group[0]
                valid = (run not in broken and first.action == "begin" and event.action == "complete"
                         and all(e.sequence == first.sequence + i and scope(e) == scope(first)
                                 and e.number == first.number and e.bar == first.bar and e.at >= first.at
                                 for i, e in enumerate(group)))
                yield group, valid
                group = []
        if group:
            yield group, False


def contiguous(left, right):
    a, b = left[0], right[0]
    try:
        delta = datetime.fromisoformat(b.bar) - datetime.fromisoformat(a.bar)
    except (ValueError, TypeError):
        return False
    return (a.run == b.run and scope(a) == scope(b) and b.sequence == left[-1].sequence + 1
            and b.number == a.number + 1 and a.minutes == b.minutes and 0 < a.minutes <= 1440
            and delta == timedelta(minutes=a.minutes) and left[-1].at <= b.at
            and b.at - a.at <= delta + timedelta(seconds=15))


def history_covers(capture, profile, account, at):
    return any(p.name == profile and account in p.accounts and p.connection.removeprefix("eTM_CC_") == "Connected"
               and (p.history_from or {}).get(account, capture.end) <= at for p in capture.profiles)


def decision_id(event):
    # Stable across callback retries and reloads of a pinned chart.
    key = [*scope(event), event.bar, event.name, event.action, event.logical]
    return hashlib.sha256(json.dumps(key, ensure_ascii=False).encode()).hexdigest()


def same_signal(event, order):
    if event.logical and order.bindings:
        return any(b.role == "leader" and b.instance == event.instance and b.logical_order == event.logical
                   for b in order.bindings)
    return (not order.manual and order.strategy == event.strategy and order.name == (event.wire or event.name))


def find_result(event, order, cutoff):
    if order.final is None or order.final >= cutoff:
        return "Pending" if not order.filled else "Boundary fill"
    if order.state in {"Rejected", "Ignored"}:
        return "Rejected order"
    terms = [(event.side, order.side), (event.role, order.role), (event.kind, order.kind),
             (event.quantity, order.quantity), (event.contract or event.symbol, order.symbol)]
    if any(wanted != actual for wanted, actual in terms):
        return "Wrong terms"
    for price in ("stop", "limit"):
        expected, actual = getattr(event, price), getattr(order, price)
        if expected is not None and (actual is None or not math.isclose(expected, actual, rel_tol=1e-14)):
            return "Wrong terms"
    if order.filled == event.quantity:
        return "Matched"
    if order.filled:
        return "Partial fill" if order.filled < event.quantity else "Wrong terms"
    return "Resting order cancelled" if event.kind != "Market" and order.state == "Cancelled" else "Unfilled order"


def compare_signals(capture, orders, conflicts):
    log = capture.signal_log
    coverage, rows = [], []
    issues = list(log.issues)
    records = list(frames(log))
    intervals = []
    for i, (group, valid) in enumerate(records):
        a = group[0]
        following, complete = records[i + 1] if i + 1 < len(records) else ([], False)
        adjacent = valid and complete and contiguous(group, following)
        until = following[0].at if adjacent else None
        if a.at < capture.start and (not until or until < capture.start):
            continue
        reason = ""
        if not valid:
            reason = "Incomplete calculation or recorder sequence gap"
        elif not all((a.profile, a.account, a.instance, a.symbol)):
            reason = "Missing chart ID, account, profile or instrument"
        elif log.issues:
            reason = "Unreadable recorder evidence"
        elif not adjacent:
            reason = "Next chart calculation unobserved"
        elif not history_covers(capture, a.profile, a.account, max(a.at, capture.start)):
            reason = "Retained account history does not establish coverage"
        elif any(k[:2] == (a.profile, a.account) for k in conflicts):
            reason = "Conflicting order history"
        intervals.append((group, until, reason))
        if a.legacy:
            issues.append("Legacy derived follower routing has no verified ticket allocation.")
    # Simultaneous charts sharing a strategy/account cannot be attributed by proximity.
    scopes = defaultdict(list)
    for group, until, reason in intervals:
        scopes[scope(group[0])[:3]].append((group[0], until))
    planned = {}
    used = Counter()
    eligible = defaultdict(list)
    for group, until, reason in intervals:
        a = group[0]
        stop = until or capture.end
        if any(other.run != a.run and other.at < stop and (end or capture.end) > a.at
               for other, end in scopes[scope(a)[:3]]):
            reason = "Overlapping chart identities"
        if not until and not reason:
            reason = "Next chart calculation unobserved"
        section = dict(profile=a.profile, account=a.account, strategy=a.strategy, instance=a.instance,
                       run=a.run, symbol=a.contract or a.symbol, start=stamp(max(a.at, capture.start)),
                       end=stamp(stop), reason=reason)
        if coverage and coverage[-1]["run"] == a.run and coverage[-1]["end"] == section["start"] and all(
                coverage[-1][k] == v for k, v in section.items() if k not in {"start", "end"}):
            coverage[-1]["end"] = section["end"]
        else:
            coverage.append(section)
        for key, o in orders.items():
            if (not reason and a.at <= o.generated < stop and o.profile == a.profile and o.account == a.account
                    and o.strategy == a.strategy and o.symbol == section["symbol"] and not o.manual):
                eligible[key].append(a)
        for e in group:
            if e.action not in {"order", "native"}:
                continue
            identity = decision_id(e)
            if identity in planned:
                planned[identity]["gap"] = "Repeated decision across calculations"
                continue
            candidates = []
            if e.action == "order":
                for key, order in orders.items():
                    if (order.profile == e.profile and order.account == e.account and same_signal(e, order)
                            and e.at - timedelta(seconds=1) <= order.generated < stop):
                        candidates.append(key)
            used.update(candidates)
            planned[identity] = dict(event=e, candidates=candidates, until=until, gap=reason)
    for identity, plan in planned.items():
        e, keys, until, gap = (plan[k] for k in ("event", "candidates", "until", "gap"))
        order = orders[keys[0]] if len(keys) == 1 and used[keys[0]] == 1 else None
        if e.action == "native":
            finding = "Native directive"
        elif not all((e.name, e.kind, e.side, e.role, e.timing)) or e.quantity < 1:
            finding = "Coverage unknown"
            gap = "Incomplete order decision"
        elif keys and order is None or gap in {"Overlapping chart identities", "Repeated decision across calculations"}:
            finding = "Ambiguous attribution"
            order = None
        elif order:
            finding = find_result(e, order, capture.end)
        elif not until and gap == "Next chart calculation unobserved" and capture.end - e.at <= timedelta(minutes=e.minutes, seconds=15):
            finding = "Pending"
        elif gap or e.at < capture.start:
            finding = "Coverage unknown"
        else:
            finding = "Missing submission"
        absent = finding == "Missing submission"
        rows.append(dict(id=identity, profile=e.profile, account=e.account, instance=e.instance, strategy=e.strategy,
            signal=e.name, symbol=e.contract or e.symbol, side=e.side, role=e.role, kind=e.kind, stop=e.stop, limit=e.limit,
            expected=e.quantity or None, expected_fill=e.quantity if e.kind == "Market" else None,
            submitted=order.quantity if order else 0 if absent else None,
            filled=order.filled if order and order.final and order.final < capture.end else 0 if absent else None,
            order_ids=[orders[k].id for k in keys], decision=stamp(e.at), timing=e.timing, due_by=stamp(until),
            finding=finding, evidence=gap or "Completed live calculations and retained account history"))
    for key, owners in eligible.items():
        o = orders[key]
        if key not in used and len(owners) == 1 and o.filled and o.final and o.final < capture.end and o.declaration:
            rows.append(dict(profile=o.profile, account=o.account, strategy=o.strategy, instance=owners[0].instance,
                             signal=o.name, symbol=o.symbol, side=o.side, role=o.role, kind=o.kind, expected=0,
                             submitted=o.quantity, filled=o.filled, order_ids=[o.id], decision=None,
                             finding="Unexpected execution", evidence="Named strategy fill without a recorded decision"))
    return dict(rows=rows, coverage=coverage, issues=list(dict.fromkeys(issues)))
