"""Live chart decisions, their observed calculation intervals and order reconciliation."""
from collections import Counter, defaultdict
from bisect import bisect_left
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
                                 and e.number == first.number and e.bar == first.bar and first.at <= e.at <= event.at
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
    if event.action == "native":
        names = {"StopLoss": "Stop Loss", "ProfitTarget": "Profit Target", "SessionExit": "End of Day Exit"}
        return (order.strategy == event.strategy and order.role == "Exit" and not order.manual
                and order.name == names.get(event.name) and order.symbol == (event.contract or event.symbol))
    if event.logical and order.bindings:
        return any(b.role == "leader" and b.instance == event.instance and b.logical_order == event.logical
                   for b in order.bindings)
    return (not order.manual and order.strategy == event.strategy and order.name == (event.wire or event.name))


def instruction_key(e):
    # Reaffirming the same protective instruction each bar keeps one working order.
    return (e.run, e.action, e.logical, e.name, e.side, e.role, e.kind, e.quantity, e.position,
            e.limit, e.stop, e.amount, e.mode)


def find_result(event, order, cutoff):
    if order.final and order.final >= cutoff:
        return "Boundary order"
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
    if order.final is None:
        return "Open partial fill" if order.filled else "Pending" if event.kind == "Market" else "Working"
    if order.filled == event.quantity:
        return "Matched"
    if order.filled:
        return "Partial fill" if order.filled < event.quantity else "Wrong terms"
    return "Resting order cancelled" if event.kind != "Market" and order.state == "Cancelled" else "Unfilled order"


def follower_rows(orders, capture, preview_tickets):
    """Use the frozen per-ticket allocation calculated by the router's own sizing code."""
    tickets = defaultdict(list)
    for key, order in orders.items():
        for b in order.bindings:
            tickets[b.instance, b.episode, b.logical_order, b.destination].append((key, order, b))
    for (instance, episode, logical, destination), records in tickets.items():
        leaders = {key: o for key, o, b in records if b.role == "leader"}
        if not leaders:
            continue
        profile, _, account = destination.partition("|")
        followers = {key: o for key, o, b in records if b.role == "follower"
                     and (o.profile, o.account) == (profile, account)}
        leader = next(iter(leaders.values()))
        facts = {(b.allocated_fill, b.ticket_filled, b.allocation, b.leader_filled,
                  b.follower_pending, b.follower_state) for _, _, b in records}
        b = records[0][2]
        expected, actual = b.allocated_fill, b.ticket_filled
        observed = sum(o.filled for o in followers.values())
        evidence = [logical, b.allocation or "Allocation unavailable", "Leader filled " + str(b.leader_filled)]
        linked = [*leaders.values(), *followers.values()]
        if (instance, logical) in preview_tickets:
            finding = "Preview only"
            expected = None
        elif (len(facts) != 1 or any(binding.intervention or binding.route_review for _, _, binding in records)
                or any(len({(x.instance, x.logical_order, x.role) for x in o.bindings}) != 1 for o in linked)):
            finding = "Ambiguous attribution"
            expected = actual = None
        elif any(o.generated < capture.start or o.final and o.final >= capture.end for o in linked):
            finding = "Boundary order"
            expected = actual = None
        elif expected is None or actual is None or b.leader_filled != sum(o.filled for o in leaders.values()):
            finding = "Coverage unknown"
            evidence.append("Incomplete or unsupported historical ticket allocation")
        elif any(o.state == "Rejected" for o in followers.values()):
            finding = "Rejected order"
        elif b.follower_pending or b.follower_state == "Pending" or any(not o.final for o in linked):
            finding = "Pending"
        elif actual != observed:
            finding = "Coverage unknown"
            evidence.append("Journal and physical follower fills differ")
        elif actual < expected and not followers and not history_covers(capture, profile, account, leader.generated):
            finding = "Coverage unknown"
            evidence.append("Follower account history unavailable")
        elif actual < expected:
            finding = "Follower shortfall"
        elif actual > expected:
            finding = "Excess follower fill"
        elif expected == 0:
            finding = "No follower fill due"
        elif any(o.side != leader.side or o.symbol != leader.symbol or o.kind != leader.kind
                 for o in followers.values()):
            finding = "Wrong terms"
        else:
            finding = "Matched"
        # A journal can establish a fill shortfall even when submission history is unavailable.
        submitted = next(iter(followers.values())).quantity if len(followers) == 1 else None
        if not followers and actual == 0 and history_covers(capture, profile, account, leader.generated):
            submitted = 0
        yield dict(profile=profile, account=account, instance=instance, strategy=leader.strategy, signal=b.signal,
                   episode=episode, logical_order=logical, symbol=leader.symbol, side=leader.side, role="Follower",
                   kind=leader.kind, expected=None, expected_fill=expected, submitted=submitted, filled=actual,
                   order_ids=[o.id for o in followers.values()], decision=None, finding=finding,
                   evidence=" · ".join([*evidence, "Leader " + ", ".join("#" + str(o.id) for o in leaders.values())]))


def compare_signals(capture, orders, conflicts):
    log = capture.signal_log
    coverage, rows = [], []
    issues = list(log.issues)
    records = list(frames(log))
    if any(e.at >= capture.end for e in log.events):
        raise ValueError("Signal evidence extends beyond the audit cutoff")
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
        elif not all((v or "").strip() for v in (a.profile, a.account, a.instance, a.symbol)):
            reason = "Missing chart ID, account, profile or instrument"
        elif log.issues:
            reason = "Unreadable recorder evidence"
        elif not a.minutes:
            reason = "Unsupported chart resolution"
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
    scopes = defaultdict(dict)
    for group, until, reason in intervals:
        a = group[0]
        runs = scopes[scope(a)[:3]]
        runs[a.run] = (runs.get(a.run, (a.at,))[0], until or min(capture.end, a.at + timedelta(minutes=max(1, a.minutes))))
    # Index physical creation times once. A busy chart can reaffirm protection on every bar.
    timeline = sorted(orders, key=lambda k: orders[k].generated)
    times = [orders[k].generated for k in timeline]
    planned = {}
    used = Counter()
    eligible = defaultdict(list)
    preview_tickets = set()
    working = {}
    for group, until, reason in intervals:
        a = group[0]
        stop = until or min(capture.end, a.at + timedelta(minutes=max(1, min(a.minutes, 1440)), seconds=15))
        if any(run != a.run and start < stop and end > a.at
               for run, (start, end) in scopes[scope(a)[:3]].items()):
            reason = "Overlapping chart identities"
        section = dict(profile=a.profile, account=a.account, strategy=a.strategy, instance=a.instance,
                       run=a.run, symbol=a.contract or a.symbol, start=stamp(max(a.at, capture.start)),
                       end=stamp(stop), reason=reason)
        if coverage and coverage[-1]["run"] == a.run and coverage[-1]["end"] == section["start"] and all(
                coverage[-1][k] == v for k, v in section.items() if k not in {"start", "end"}):
            coverage[-1]["end"] = section["end"]
        else:
            coverage.append(section)
        nearby = timeline[bisect_left(times, a.at - timedelta(seconds=1)):bisect_left(times, stop)]
        for key in nearby:
            o = orders[key]
            if (not reason and a.at <= o.generated < stop and o.profile == a.profile and o.account == a.account
                    and o.strategy == a.strategy and o.symbol == section["symbol"] and not o.manual):
                eligible[key].append(a)
        renewed = {}
        reversal = [e for e in group if e.reversal and e.action == "order"]
        combined = [key for key in nearby if reversal and orders[key].profile == a.profile
                    and orders[key].account == a.account and orders[key].quantity == sum(e.quantity for e in reversal)
                    and any(same_signal(e, orders[key]) for e in reversal)]
        for e in group:
            if e.action not in {"order", "native"}:
                continue
            if e.preview and e.logical:
                preview_tickets.add((e.instance, e.logical))
            identity = decision_id(e)
            if identity in planned:
                planned[identity]["gap"] = "Repeated decision across calculations"
                continue
            instruction = instruction_key(e)
            prior = working.get(instruction)
            candidates = []
            gap = reason
            if e.reversal and (combined or len(reversal) != 2):
                planned[identity] = dict(event=e, candidates=combined, until=until,
                                         gap="Combined or incomplete reversal requires leg attribution")
                used.update(combined)
                continue
            for key in nearby:
                order = orders[key]
                if order.profile != e.profile or not same_signal(e, order):
                    continue
                if not (e.at - timedelta(seconds=1) <= order.generated < stop):
                    continue
                if order.account == e.account:
                    candidates.append(key)
                elif not order.account:
                    gap = "Matching order has no assigned account"
            if e.kind != "Market":
                if prior and planned[prior]["renewed_until"] == a.at and not candidates:
                    keys = planned[prior]["candidates"]
                    if not keys or any(not orders[k].final or orders[k].final >= e.at for k in keys):
                        renewed[instruction] = prior
                        planned[prior]["renewed_until"] = until
                        continue
                renewed[instruction] = identity
            used.update(candidates)
            planned[identity] = dict(event=e, candidates=candidates, until=until, renewed_until=until, gap=gap)
        working = renewed
    for identity, plan in planned.items():
        e, keys, until, gap = (plan[k] for k in ("event", "candidates", "until", "gap"))
        order = orders[keys[0]] if len(keys) == 1 and used[keys[0]] == 1 else None
        if (keys and order is None) or gap in {"Overlapping chart identities", "Repeated decision across calculations",
                                              "Combined or incomplete reversal requires leg attribution"}:
            finding = "Ambiguous attribution"
            order = None
        elif e.action == "native":
            finding = "Native directive"
            gap = f"{e.name} {e.amount} {e.mode} · native activation and execution quantity unverified"
            if order:
                finding = "Native " + order.state
                if order.final and order.final >= capture.end:
                    finding = "Boundary order"
                elif order.state == "Rejected":
                    finding = "Rejected order"
        elif not all((e.name, e.kind, e.side, e.role, e.timing)) or e.quantity < 1:
            finding = "Coverage unknown"
            gap = "Incomplete order decision"
        elif order:
            finding = find_result(e, order, capture.end)
        elif e.role == "Exit" and e.kind != "Market" and not e.position:
            finding = "Conditional protection"
            gap = "Entry activation required before protective order is due"
        elif not until and gap == "Next chart calculation unobserved" and capture.end - e.at <= timedelta(minutes=e.minutes, seconds=15):
            finding = "Pending"
        elif gap or e.at < capture.start:
            finding = "Coverage unknown"
        else:
            finding = "Missing submission"
        absent = finding == "Missing submission"
        evidence = [gap or "Completed live calculations and retained account history"]
        if e.mirroring and e.action == "order" and (not order or not order.bindings):
            issues.append(f"{e.instance} · {e.name} has no bound historical follower allocation.")
        if order:
            evidence.append(f"Recorded {order.role} {order.side} {order.symbol} {order.kind} · {order.state}")
            if order.stop is not None:
                evidence.append(f"stop {order.stop}")
            if order.limit is not None:
                evidence.append(f"limit {order.limit}")
            if order.oco:
                evidence.append("OCO " + order.oco)
            if order.broker_event:
                evidence.append(order.broker_event.detail)
        rows.append(dict(id=identity, profile=e.profile, account=e.account, instance=e.instance, strategy=e.strategy,
            signal=e.name, symbol=e.contract or e.symbol, side=e.side, role=e.role, kind=e.kind, stop=e.stop, limit=e.limit,
            expected=e.quantity or None, expected_fill=e.quantity if e.kind == "Market" else None,
            submitted=order.quantity if order else 0 if absent else None,
            filled=order.filled if order and order.final and order.final < capture.end else 0 if absent else None,
            order_ids=[orders[k].id for k in keys], submitted_at=stamp(order.generated) if order else None,
            decision=stamp(e.at), timing=e.timing,
            due_by=stamp(e.at if e.timing == "close" else until), bar=e.bar, logical_order=e.logical,
            finding=finding, evidence=" · ".join(evidence)))
    for key, owners in eligible.items():
        o = orders[key]
        if key not in used and len(owners) == 1 and o.filled and o.final and o.final < capture.end and o.declaration:
            rows.append(dict(profile=o.profile, account=o.account, strategy=o.strategy, instance=owners[0].instance,
                             signal=o.name, symbol=o.symbol, side=o.side, role=o.role, kind=o.kind, expected=0,
                             submitted=o.quantity, filled=o.filled, order_ids=[o.id], decision=None,
                             finding="Unexpected execution", evidence="Named strategy fill without a recorded decision"))
    rows.extend(follower_rows(orders, capture, preview_tickets))
    # Materialize uncovered spans, including a chart last seen before this window.
    spans = defaultdict(list)
    for c in coverage:
        spans[c["profile"], c["account"], c["strategy"], c["instance"], c["symbol"]].append(c)
    for chart in {scope(group[0]) for group, _ in records}:
        profile, account, strategy, instance, symbol = chart
        cursor = capture.start
        for section in sorted(spans[chart], key=lambda c: datetime.fromisoformat(c["start"])) + [
                dict(start=stamp(capture.end), end=stamp(capture.end))]:
            if cursor < datetime.fromisoformat(section["start"]):
                coverage.append(dict(profile=profile, account=account, strategy=strategy, instance=instance,
                    symbol=symbol, run=None, start=stamp(cursor), end=section["start"], reason="Chart offline or unobserved"))
            cursor = max(cursor, datetime.fromisoformat(section["end"]))
    coverage.sort(key=lambda c: (datetime.fromisoformat(c["start"]), c["instance"] or "", c["strategy"],
                                 c["profile"] or "", c["account"] or "", c["symbol"]))
    if not coverage:
        issues.append("Chart coverage unknown for this window")
    return dict(rows=rows, coverage=coverage, issues=list(dict.fromkeys(issues)))
