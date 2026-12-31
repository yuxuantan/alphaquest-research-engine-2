"""Compare chart backtest fills with retained orders, independently of live decisions."""
import re
from collections import Counter, defaultdict
from datetime import datetime, time, timedelta

from .multicharts_audit import stamp
from .multicharts_context import automation
from .multicharts_positions import SettingsMismatch
from .multicharts_signals import follower_rows, history_covers
from .multicharts_workbook import parse_book
from .multicharts_replay_history import summary
from .multicharts_audit_contract import AUDITS
from .session_calendar import CT


def next_bar_open(chart, event):
    if event.get("open_at"):
        return datetime.fromisoformat(event["open_at"])
    if event["signal"] in AUDITS[chart.strategy].next_bar:
        return datetime.fromisoformat(event["at"]) - timedelta(minutes=chart.minutes)


def regular_close(chart, end):
    """Last required close during a regular CME equity-index session break."""
    series = chart.series[0] if chart.series else {}
    if (series.get("Exchange") != "CME" or series.get("SessionsName") != "Default"
            or series.get("SessionsId") != "0" or series.get("FieldName") != "Trade"
            or series.get("Symbol") != chart.contract
            or not re.fullmatch(r"M?(?:NQ|ES)(?:[HMUZ]\d{1,4})?", chart.contract)):
        return None
    local = end.astimezone(CT)
    day = local.date()
    if day.weekday() >= 5:
        if day.weekday() == 6 and local.time() > time(17):
            return None
        day -= timedelta(days=day.weekday() - 4)
    elif local.time() < time(16) or (day.weekday() < 4 and local.time() > time(17)):
        return None
    return datetime.combine(day, time(16), CT)


def freshness(chart, last, cutoff):
    """Assess the last completed bar, using the audit cutoff or the live check time."""
    close = regular_close(chart, cutoff)
    required = close or cutoff - timedelta(minutes=chart.minutes)
    # At reopening the first bar does not exist until its close.
    if not close:
        close = regular_close(chart, required + timedelta(microseconds=1))
        if close:
            required = close
    state = "stale" if last < required else "closed" if close and last < cutoff else "current"
    return dict(state=state, required=stamp(required), checked=stamp(cutoff),
                session_close=stamp(close) if close else None)


def status(finding):
    if finding in {"Matched", "No follower fill due"}:
        return "Matched"
    if finding == "Pending":
        return "Pending"
    if finding in {"Wrong terms", "Wrong contract", "Wrong account", "Rejected order", "Missing execution", "Unexpected execution",
                   "Wrong direction", "Wrong quantity", "Partial fill", "Unfilled order",
                   "Follower shortfall", "Excess follower fill"}:
        return "Discrepancy"
    return "Needs review"


def scope(chart, order):
    if order.manual or order.profile != chart.profile or order.strategy != chart.strategy:
        return False
    if order.account and order.account != chart.account:
        return False
    if order.workspace and chart.workspace and order.workspace != chart.workspace:
        return False
    if order.bindings:
        pinned = chart.inputs.get("MultiAccountInstanceId")
        return any(b.role == "leader" and (not pinned or b.instance == pinned) for b in order.bindings)
    return True


def pinned_leader(chart, order, signal):
    """A unique historical ticket identifies the chart even on a shared account."""
    pinned = chart.inputs.get("MultiAccountInstanceId")
    return bool(pinned and pinned == chart.instance and order.bindings
                and len({(b.episode, b.logical_order) for b in order.bindings}) == 1
                and all(b.role == "leader" and b.instance == pinned and b.signal == signal
                        and not b.intervention and not b.route_review
                        and b.leader_profile in (None, chart.profile)
                        and b.leader_account in (None, chart.account) for b in order.bindings))


def names(order):
    return {order.name, *(b.signal for b in order.bindings if b.role == "leader")}


def near(event, order, chart):
    # MC reports the bar clock. A resting order can have been placed much earlier.
    at = datetime.fromisoformat(event["at"])
    left = at - timedelta(minutes=event.get("bar_minutes", 1) if event.get("qualification") else chart.minutes,
                          seconds=1)
    right = at + timedelta(seconds=60)
    if order.kind != "Market" and order.filled and order.final:
        return left <= order.final < right
    return (left <= order.generated < right or order.final and left <= order.final < right or
            order.generated < left and not order.final and order.kind != "Market")


def risk_of_model_difference(chart, event):
    # A simulated resting or unknown order cannot prove a broker trigger.
    spec = AUDITS[chart.strategy]
    return event["signal"] not in spec.this_bar + spec.next_bar


def order_detail(o):
    return dict(id=o.id, broker_id=o.broker_id, generated=stamp(o.generated), final=stamp(o.final),
                state=o.state, submitted=o.quantity, filled=o.filled, price=o.price, symbol=o.symbol,
                signal=o.name, side=o.side, kind=o.kind, account=o.account, role=o.role,
                reason=o.broker_event.detail if o.broker_event else None)


def compare_fill(row, chart, event, orders, capture):
    at = datetime.fromisoformat(event["at"])
    qty = event["quantity"]
    submitted = sum(o.quantity for o in orders)
    filled = sum(o.filled for o in orders)
    row.update(submitted=submitted, filled=filled)
    if any(not o.account or not o.symbol for o in orders):
        return "Ambiguous attribution"
    if any(o.crosses_window(capture.start, capture.end) for o in orders):
        return "Boundary order"
    if any(o.state in {"Rejected", "Ignored"} for o in orders):
        return "Rejected order"
    if any(o.side != event["side"] for o in orders):
        return "Wrong direction"
    if event.get("qualification") and any(o.symbol != chart.contract for o in orders):
        return "Wrong contract"
    if any(o.symbol != chart.contract or o.role != event["role"] for o in orders):
        return "Wrong terms"
    if submitted != qty or any(o.filled > o.quantity for o in orders):
        return "Wrong quantity"
    if any(not o.final for o in orders):
        return "Pending"
    if filled and all(o.price is not None for o in orders if o.filled):
        price = sum((o.price or 0) * o.filled for o in orders) / filled
        delta = (price - event["price"]) * (1 if event["side"] == "Buy" else -1)
        row.update(actual_price=price, difference=delta,
                   ticks=delta / chart.tick if chart.tick else None,
                   dollars=delta * chart.point_value * filled if chart.point_value else None,
                   seconds=(max(o.final for o in orders) - at).total_seconds())
    if not filled:
        return "Execution model difference" if risk_of_model_difference(chart, event) else "Unfilled order"
    if filled < qty:
        return "Partial fill"
    return "Matched"


def compare_reports(source, capture, orders, conflicts, progress=None):
    issues = list(source.issues)
    coverage, rows, proposed, intervals = [], [], [], []
    owners, uses = defaultdict(list), Counter()
    opening_claims = set()
    carry = {}
    partial_ends = {}
    omitted_bars = {}
    candidates = []
    if not source.books:
        issues.append("No historical strategy reports available.")
    if capture.warnings:
        issues.append("Reader warnings restrict conclusions about absent executions.")
    for index, book in enumerate(source.books):
        chart = book.chart
        info = dict(chart=chart.model_dump(mode="json"), issues=[], events=0)
        if book.archived_from:
            info["archived_from"] = book.archived_from
        coverage.append(info)
        gaps = info["issues"]
        if book.replay:
            review = info["replay"] = summary(book.replay)
            if review["state"] != "qualified":
                gaps.append("Independent replay: " + review["state"])
                gaps.extend(review["issues"])
        if source.desktop and not any(s.book == index for s in source.desktop.sessions):
            gaps.append("No chart-linked automation session in retained traces")
        if chart.legacy_history:
            gaps.append("Legacy SDK key. Installed source unverified. Executions are provisional.")
        if not chart.profile or not chart.account or not chart.contract:
            gaps.append("Incomplete account or contract mapping")
        if chart.until and chart.effective and chart.until <= chart.effective:
            gaps.append("Invalid configuration interval")
        independent = book.replay and book.replay.get("result")
        start = (capture.start if chart.provisional_before_effective and not independent else
                 max(capture.start, chart.effective or capture.start))
        end = min(capture.end, chart.until or capture.end)
        intervals.append((start, end))
        if not chart.effective:
            gaps.append("Configuration effective time unknown")
        elif chart.effective > capture.start and not chart.confirmed and not any(
                b.chart.instance == chart.instance and b.chart.until == chart.effective for b in source.books):
            gaps.append("Earlier comparisons are provisional. Settings were first observed during this window."
                        if chart.provisional_before_effective else "Configuration starts inside or after this window")
        if end < capture.end and not chart.removed_at_end and not any(
                b.chart.instance == chart.instance and b.chart.effective == end for b in source.books):
            gaps.append("Configuration ends inside or before this window")
        if not history_covers(capture, chart.profile, chart.account, start):
            gaps.append("Retained connected account history does not span the interval")
        if any(k[:2] == (chart.profile, chart.account) for k in conflicts):
            gaps.append("Conflicting retained order records")
        for key, o in orders.items():
            if scope(chart, o) and start <= (o.final or o.generated) < end:
                owners[key].append(index)
        try:
            report = parse_book(book)
        except SettingsMismatch as exc:
            gaps.append(str(exc))
            info["differences"] = exc.differences
            continue
        except ValueError as exc:
            gaps.append(str(exc)[:320])
            continue
        lo, hi = map(datetime.fromisoformat, (report["start"], report["end"]))
        info.update({k: v for k, v in report.items() if k != "events"})
        if lo > start:
            gaps.append("Report begins after the interval started")
        info["freshness"] = freshness(chart, hi, end)
        market = info.get("replay", {}).get("market", {})
        tail = market.get("missing_tail")
        if independent and market.get("omitted_closes"):
            width = timedelta(minutes=report["settings"]["bar_minutes"])
            closes = map(datetime.fromisoformat, market["omitted_closes"])
            omitted_bars[index] = [(t - width, t) for t in closes if start < t <= hi]
        if independent and tail:
            partial_ends[index] = hi
            info["freshness"].update(state="partial", required=tail["last_required"], through=report["end"])
            gaps.append(f"Partial replay through {report['end']}. First missing minute {tail['first_missing']}.")
            if report.get("pending"):
                gaps.append("Pending simulated order at the last completed bar. Subsequent execution unknown.")
        elif index in omitted_bars:
            info["freshness"].update(state="gaps", required=report["end"])
        elif independent:
            # The acquisition calendar already checked every required close,
            # including scheduled early closes and maintenance breaks.
            info["freshness"].update(state="covered", required=report["end"])
        elif info["freshness"]["state"] == "closed":
            info["session_close"] = info["freshness"]["session_close"]
        elif info["freshness"]["state"] == "stale":
            gaps.append("Report ends early or data is stale")
        transition = chart.until if chart.until and start <= chart.until < capture.end else None
        if transition and index in partial_ends:
            gaps.append("Missing market data before a configuration change. Position at transition unknown.")
            carry[index] = capture.end
        if transition and report.get("pending"):
            gaps.append("Simulated order spans a configuration change. Verify cancellation or restart.")
            carry[index] = capture.end
        if transition and any(scope(chart, o) and o.generated < transition and
                              (not o.final or o.final >= transition) for o in orders.values()):
            gaps.append("Order spans a configuration change. Verify the original submission.")
        if chart.mirroring and not any(b.instance == chart.instance and b.role == "leader"
                                       for o in orders.values() for b in o.bindings):
            gaps.append("No historical follower allocation linked to this chart")
        entries = {}
        for event in report["events"]:
            at = datetime.fromisoformat(event["at"])
            due = next_bar_open(chart, event)
            when = due or at
            if event["role"] == "Entry":
                entries[event["trade"]] = when
            entered = entries.get(event["trade"])
            if (transition and entered and entered < transition <= when
                    and (not chart.effective or entered >= chart.effective)):
                # Preserve the same late-fill tolerance used by near().
                carry[index] = max(carry.get(index, transition), at + timedelta(seconds=60))
            if not start <= when < end:
                continue
            if (chart.effective and entered and entered < chart.effective <= when
                    and event["role"] == "Exit"):
                gaps.append("Exit belongs to a position opened before this configuration. Verify manually.")
                continue
            spec = AUDITS[chart.strategy]
            if event["signal"] not in (spec.entries if event["role"] == "Entry" else spec.exits):
                gaps.append("Execution name or role outside the reviewed strategy contract")
            candidates.append((index, event, due, when))
        for trade in report["open_trades"]:
            if entries[trade] < end:
                gaps.append("Open simulated position at the report cutoff")
                if transition and (not chart.effective or entries[trade] >= chart.effective):
                    carry[index] = capture.end
        if index in carry:
            gaps.append("Position spans a configuration change. Verify the original exit and quantity.")

    # A fresh simulation can start flat despite a position from the preceding
    # version. Never assign its replacement size to that position or its exit.
    uncertain_until = {}
    for previous, limit in carry.items():
        old = source.books[previous].chart
        for i, book in enumerate(source.books):
            c = book.chart
            if (old.instance == c.instance
                    and old.until <= intervals[i][0] < limit):
                uncertain_until[i] = max(uncertain_until.get(i, limit), limit)
                coverage[i]["issues"].append("Earlier position may still be open. Verify its exit before comparing sizes.")

    def uncertain(i, at):
        return i in uncertain_until and at < uncertain_until[i]

    def within_replay(i, order):
        # Do not extend a bar's matching tolerance into an unreplayed interval.
        end = partial_ends.get(i)
        if end is not None and (order.generated >= end or order.final is None or order.final >= end):
            return False
        return not any(order.generated < hi and (order.final is None or order.final >= lo)
                       for lo, hi in omitted_bars.get(i, ()))

    withheld = set()
    for index, event, due, when in candidates:
        chart = source.books[index].chart
        if uncertain(index, when):
            withheld.add((index, event["trade"]))
        if (index, event["trade"]) in withheld:
            continue
        coverage[index]["events"] += 1
        matches = [k for k, o in orders.items() if scope(chart, o) and within_replay(index, o)
                   and not uncertain(index, o.final or o.generated)
                   and event["signal"] in names(o) and near(event, o, chart)]
        executed = [k for k in matches if orders[k].filled or orders[k].state in {"Rejected", "Ignored"}]
        if executed:
            matches = executed
        if due:
            for k in matches:
                if orders[k].kind == "Market" and -1 <= (orders[k].generated - due).total_seconds() < 3:
                    opening_claims.add((index, k, due))
        proposed.append((index, event, matches))
    # An order at the open can also fall in the previous bar's grace
    # period. Reserve it across the whole chart before counting candidates.
    reserved = {(i, k) for i, k, _ in opening_claims}
    for i, event, matches in proposed:
        due = next_bar_open(source.books[i].chart, event)
        matches[:] = [k for k in matches if (i, k) not in reserved or (i, k, due) in opening_claims]
        uses.update(matches)
    # Concurrent configurations need positive ownership proof per fill. Distinct
    # IDs alone do not establish who submitted an unbound order.
    peers = defaultdict(list)
    for i, book in enumerate(source.books):
        c = book.chart
        for j, peer in enumerate(source.books[:i]):
            d = peer.chart
            if ((c.profile, c.account, c.strategy) == (d.profile, d.account, d.strategy)
                    and (not c.workspace or not d.workspace or c.workspace == d.workspace)
                    and max(intervals[i][0], intervals[j][0]) < min(intervals[i][1], intervals[j][1])):
                peers[i].append(j)
                peers[j].append(i)
                if (not c.inputs.get("MultiAccountInstanceId") or not d.inputs.get("MultiAccountInstanceId")
                        or c.instance == d.instance):
                    for n in (i, j):
                        coverage[n]["issues"].append("Overlapping chart attribution")
    for key, indexes in owners.items():
        if len(indexes) > 1:
            for i in indexes:
                coverage[i]["issues"].append("Overlapping chart attribution")
    for info in coverage:
        info["issues"] = list(dict.fromkeys(info["issues"]))
    for i, event, matches in proposed:
        c = source.books[i].chart
        info = coverage[i]
        at = datetime.fromisoformat(event["at"])
        evidence = [orders[k] for k in matches]
        row = dict(book=i, expected=event["quantity"], **event, orders=[order_detail(o) for o in evidence],
                   submitted=None, filled=None)
        due = next_bar_open(c, event)
        if due:
            row["due_at"] = stamp(due)
            row["opening_match"] = bool(matches) and all((i, k, due) in opening_claims for k in matches)
        if source.desktop:
            row["automation"] = automation(source.desktop, i, due or at - timedelta(
                minutes=1 if event.get("qualification") else c.minutes), due or at)
            # A profile object is not a chart ID. Show evidence of a conflicting
            # instrument without changing the symbol of the simulated fill.
            switches = [j for j, change in enumerate(source.desktop.changes)
                        if (change.profile, change.account, change.contract) == (c.profile, c.account, c.contract)
                        and (due or at) < change.at and any(o.symbol == change.previous for o in evidence)]
            if switches:
                row["contract_change"] = switches[0]
        # Combine split fills only with one exact routing identity and the right total.
        logical = [{(b.instance, b.logical_order) for b in o.bindings if b.role == "leader"} for o in evidence]
        split = (logical and len(logical[0]) == 1 and all(v == logical[0] for v in logical)
                 and sum(o.quantity for o in evidence) == event["quantity"])
        overlapping = any(intervals[j][0] <= (due or at) < intervals[j][1] for j in peers[i])
        attributed = bool(matches) and all(owners[k] == [i] and pinned_leader(c, orders[k], event["signal"])
                                           for k in matches)
        if (any(uses[k] > 1 or len(owners[k]) > 1 for k in matches) or len(matches) > 1 and not split
                or (overlapping or "Overlapping chart attribution" in info["issues"]) and not attributed):
            finding = "Ambiguous attribution"
        elif not c.profile or not c.account or not c.contract or any(
                k[:2] == (c.profile, c.account) for k in conflicts):
            finding = "Coverage unknown"
        elif evidence:
            finding = compare_fill(row, c, event, evidence, capture)
            if due and "seconds" in row:
                row["seconds_from_due"] = (max(o.final for o in evidence) - due).total_seconds()
            if not c.effective or (due or at) < c.effective or any(o.generated < c.effective or c.until and o.final and o.final >= c.until
                                      for o in evidence):
                row["provisional"] = finding
                finding = "Coverage unknown"
            if finding == "Wrong quantity" and any(j == i and e["at"] == event["at"]
                                                   and e["role"] != event["role"] and e["side"] == event["side"]
                                                   for j, e, _ in proposed):
                finding = "Combined reversal needs both legs"
        elif at + timedelta(seconds=60) > partial_ends.get(i, intervals[i][1]):
            finding = "Pending"
        elif (not c.effective or capture.warnings or not history_covers(capture, c.profile, c.account, due or at - timedelta(minutes=c.minutes))
              or (due or at - timedelta(minutes=c.minutes)) < max(intervals[i][0], c.effective)
              or any(not o.account and event["signal"] in names(o) for o in orders.values())):
            finding = "Coverage unknown"
        elif any(scope(c, o) and o.filled and within_replay(i, o) and not uncertain(i, o.final or o.generated)
                 and (near(event, o, c) or not uses[k] and event["signal"] in names(o))
                 for k, o in orders.items()):
            finding = "Timing or signal difference"
        elif risk_of_model_difference(c, event):
            finding = "Execution model difference"
        else:
            finding = "Missing execution"
        if event.get("qualification"):
            if not evidence:
                other = [(k, o) for k, o in orders.items() if o.profile == c.profile and o.strategy == c.strategy
                         and o.account and o.account != c.account and not o.manual and within_replay(i, o)
                         and near(event, o, c)
                         and event["signal"] in names(o) and o.symbol == c.contract]
                if other:
                    row["other_accounts"] = [order_detail(o) for _, o in other]
                    # A nearby fill can be an independent account's trade.
                    key, candidate = other[0]
                    finding = ("Wrong account" if len(other) == 1 and not owners.get(key)
                               and pinned_leader(c, candidate, event["signal"]) else "Ambiguous attribution")
            row["submission"] = ("Retained submission" if evidence else
                                 "No matching retained submission" if finding == "Missing execution"
                                 else "Submission unconfirmed")
            if finding == "Matched" and any(o.kind != event["kind"] for o in evidence):
                finding = "Execution model difference"
            if finding == "Matched" and due and not row["opening_match"]:
                finding = "Timing difference"
        if source.desktop:
            state = row["automation"]
            if state["state"] == "Active" and state["contract"] != c.contract:
                if not evidence or row.get("provisional") == "Wrong terms":
                    finding = "Live contract differs"
            elif not evidence and state["state"] == "Inactive":
                finding = "Automation inactive"
            elif finding == "Missing execution" and state["state"] != "Active":
                finding = "Automation unknown"
        if event.get("qualification") and event["qualification"] != "qualified":
            row.setdefault("provisional", finding)
            finding = "Replay unqualified"
        elif c.legacy_history and finding != "Coverage unknown":
            if evidence:
                row["provisional"] = finding
            finding = "Coverage unknown"
        if finding == "Missing execution":
            row.update(submitted=0, filled=0)
        row.update(finding=finding, status=status(finding))
        rows.append(row)
    for k, o in orders.items():
        if uses[k] or not o.filled or o.manual or not o.strategy:
            continue
        indices = owners[k]
        if len(indices) != 1:
            issues.append(f"#{o.id} {o.strategy} has no unique historical chart mapping.")
            continue
        i = indices[0]
        c, info = source.books[i].chart, coverage[i]
        if (not within_replay(i, o) or info.get("replay", {}).get("state") not in (None, "qualified") and info.get("replay", {}).get("market")
                or c.legacy_history or not info.get("sha256") or not c.effective or not o.account
                or not o.in_window(*intervals[i]) or o.generated < c.effective
                or (any(intervals[j][0] <= o.final < intervals[j][1] for j in peers[i])
                    and not pinned_leader(c, o, o.name))
                or uncertain(i, o.final)
                or any("position opened before" in gap for gap in info["issues"])
                or "Overlapping chart attribution" in info["issues"]):
            finding = "Coverage unknown"
        elif (capture.warnings or not history_covers(capture, c.profile, c.account, o.filled_at or o.generated)
              or not datetime.fromisoformat(info["start"]) <= o.final <= datetime.fromisoformat(info["end"])
              or info.get("source") and o.final + timedelta(minutes=c.minutes) > datetime.fromisoformat(info["end"])
              or any(key[:2] == k[:2] for key in conflicts) or o.symbol != c.contract
              or not o.name or o.final + timedelta(minutes=c.minutes) >= intervals[i][1]):
            finding = "Coverage unknown"
        elif any(r["book"] == i and r["finding"] in {"Timing or signal difference", "Ambiguous attribution"}
                 for r in rows):
            finding = "Ambiguous attribution"
        else:
            finding = "Unexpected execution"
        context = {}
        if source.desktop:
            state = automation(source.desktop, i, o.generated, o.generated)
            context["automation"] = state
            if within_replay(i, o) and state.get("contract") == o.symbol and o.symbol != c.contract and finding == "Coverage unknown":
                finding = "Live contract differs"
        rows.append(dict(book=i, signal=o.name, role=o.role, side=o.side, at=None, expected=None, **context,
                         orders=[order_detail(o)], submitted=o.quantity, filled=o.filled,
                         finding=finding, status=status(finding)))
    preview = {(e.instance, e.logical) for e in capture.signal_log.events if e.preview and e.logical} if capture.signal_log else set()
    if progress:
        progress("Checking follower accounts against historical allocations...")
    followers = list(follower_rows(orders, capture, preview))
    for row in followers:
        row["status"] = status(row["finding"])
    totals = Counter(r["status"] for r in rows)
    return dict(workspace_status=source.workspace_status, changes=[c.model_dump() for c in source.changes], origin=source.origin, workspace_sha256=source.workspace_sha256,
                desktop=source.desktop.model_dump(mode="json") if source.desktop else None,
                coverage=coverage, issues=list(dict.fromkeys(issues)), rows=rows, followers=followers,
                complete=bool(coverage) and not issues and not any(info["issues"] for info in coverage)
                and not any(r["status"] == "Needs review" for r in rows + followers),
                expected=len(proposed), totals=dict(totals))
