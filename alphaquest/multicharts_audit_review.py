"""Investigation views derived from a saved report and its original source capture."""
from collections import Counter, defaultdict
from datetime import datetime

from .multicharts_audit import Capture, compare_plan, physical, row_identity, stamp
from .multicharts_signals import history_covers


def consensus(values):
    distinct = set(values)
    return next(iter(distinct)) if len(distinct) == 1 else None


def route_coverage(orders):
    routes = defaultdict(list)
    for key, order in orders.items():
        ownership = {(b.instance, b.episode, b.logical_order, b.role, b.signal) for b in order.bindings}
        if len(ownership) == 1:
            for b in order.bindings:
                routes[b.instance, b.episode, b.logical_order, b.signal, b.destination].append((key, order, b))
    result = []
    for (instance, episode, logical, signal, dest), records in sorted(routes.items()):
        bindings = [b for _, _, b in records]
        leaders = {(o.profile, o.account) for _, o, b in records if b.role == "leader"}
        leaders.update((b.leader_profile, b.leader_account) for b in bindings if b.leader_profile and b.leader_account)
        profile, _, account = dest.partition("|")
        legs = [("Follower", profile, account)]
        legs.extend(("Leader", p, a) for p,a in sorted(leaders))
        for role, p, a in legs:
            physicals = {key: o for key, o, b in records if b.role.lower() == role.lower() and (o.profile, o.account) == (p, a)}
            observed = sum(o.filled for o in physicals.values())
            avg = (sum(o.filled * o.price for o in physicals.values() if o.filled) / observed
                   if observed and all(o.price is not None for o in physicals.values() if o.filled) else None)
            if role == "Follower":
                expected = consensus(b.allocated_fill for b in bindings)
                actual = consensus(b.ticket_filled for b in bindings)
                source = "Router ticket allocation and journal fills"
            else:
                expected = consensus(b.quantity for _, _, b in records if b.role == "leader") if len(physicals) == 1 else None
                actual = observed if physicals else None
                source = "Leader accepted order and captured fills"
            finding = "Quantity unknown" if expected is None or actual is None else (
                "Quantity agrees" if expected == actual else "Shortfall" if expected > actual else "Excess fill")
            if role == "Leader" and physicals and not observed:
                finding = "Submitted without fill"
                if all(o.state == "Cancelled" and o.kind in {"Limit", "Stop", "StopLimit"} for o in physicals.values()):
                    finding = "Resting order cancelled"
            if role == "Follower" and actual is not None and actual != observed:
                avg = None
                finding += " · journal and captured fills differ"
            item = dict(strategy=instance, episode=episode, logical=logical, signal=signal,
                        role=role, profile=p, account=a, expected=expected, actual=actual, price=avg,
                        source=source, finding=finding)
            if item not in result:
                result.append(item)
    return result


def strategy_overview(report, capture, orders):
    """Summarize saved findings, including old reports, without rerunning attribution."""
    performance = report.get("performance")
    if not performance:
        return []
    grouped = defaultdict(list)
    for row in performance["rows"]:
        grouped[row["book"]].append(row)
    summary = []
    for index, info in enumerate(performance["coverage"]):
        chart = info["chart"]
        start, end = capture.start, capture.end
        effective = None
        if chart.get("effective") and not chart.get("provisional_before_effective"):
            effective = datetime.fromisoformat(chart["effective"])
            start = max(start, effective)
        if chart.get("until"):
            end = min(end, datetime.fromisoformat(chart["until"]))
        available = (info.get("sha256") and start < end and datetime.fromisoformat(info["start"]) < end
                     and datetime.fromisoformat(info["end"]) >= start)
        partial = available and (info.get("freshness", {}).get("state") in ("partial", "gaps")
                                 or "Report ends early or data is stale" in info["issues"]
                                 or "Report begins after the interval started" in info["issues"])
        rows = grouped[index]
        entries = sum(r["role"] == "Entry" and r["expected"] is not None for r in rows)
        counts = Counter(r["finding"] for r in rows)
        discrepancy = Counter(r["finding"] for r in rows if r["status"] == "Discrepancy")
        review = Counter(r["finding"] for r in rows if r["status"] == "Needs review"
                         and r.get("provisional") != "Matched")
        provisional = sum(r.get("provisional") == "Matched" for r in rows)
        # A physical order may appear under several ambiguous candidates. Count once.
        filled, other, earlier = set(), set(), set()
        for r in rows:
            for order in r["orders"]:
                if (order.get("role") != "Entry" or not order.get("filled") or not order.get("final")
                        or order.get("account") != chart["account"] or not order.get("symbol")):
                    continue
                key = physical(chart["profile"], order["account"], order["id"], order["generated"])
                retained = orders.get(key)
                if not retained or not retained.in_window(start, end):
                    continue
                # Count by completion without transferring an older configuration's order.
                if effective and retained.generated < effective:
                    continue
                if order["symbol"] != chart["contract"]:
                    other.add(key)
                    continue
                filled.add(key)
                if retained.generated < capture.start:
                    earlier.add(key)
        unlinked = "No chart-linked automation session in retained traces"
        linked = any(s.get("book") == index and s.get("order_id") is not None for s in
                     (performance.get("desktop") or {}).get("sessions", []))
        gaps = [gap for gap in info["issues"] if gap != unlinked] + performance["issues"]
        actual_known = (not capture.warnings and history_covers(capture, chart["profile"], chart["account"], start)
                        and "Overlapping chart attribution" not in info["issues"]
                        and "Conflicting retained order records" not in info["issues"])
        automation_label = "Automation unverified"
        if counts["Automation inactive"]:
            automation_label = "Automation inactive at expected execution"
        elif linked:
            automation_label = ("Automation partially linked" if counts["Automation unknown"]
                                else "Automation session linked")
        history_label = ("History unavailable" if not available else "Partial history" if partial
                         else "Simulated history available")
        account_label = "Account history available" if actual_known else "Account coverage unknown"
        if discrepancy:
            status, reason = "Discrepancy", discrepancy.most_common(1)[0][0]
        elif not available:
            status = "Needs review"
            reason = ("Configuration mismatch" if info.get("differences") else
                      "Outside selected range" if info.get("sha256") else "History unavailable")
        elif partial:
            status, reason = "Needs review", "Partial history"
        elif review or provisional or gaps or other:
            status = "Needs review"
            reason = (review.most_common(1)[0][0] if review else "Provisional matches" if provisional
                      else "Other contract" if other else gaps[0])
        elif counts["Pending"]:
            status, reason = "Pending", "Pending"
        else:
            status, reason = "Matched", "Matched" if rows else "No trades expected"
        if not actual_known and status == "Matched":
            status, reason = "Needs review", "Account coverage unknown"
        if not linked and performance.get("desktop") is not None and status == "Matched":
            status = "Needs review"
        uncertain = bool(gaps or review or provisional or not available or counts["Pending"])
        summary.append(dict(book=index, status=status, reason=reason, provisional=provisional,
            automation=automation_label, history=history_label, account_coverage=account_label,
            expected_entries=entries if available and (entries or not partial and chart.get("effective")
                                                         and not chart.get("provisional_before_effective")) else None,
            actual_entries=len(filled) if filled or actual_known else None,
            earlier_submissions=len(earlier), other_contract_entries=len(other), partial=bool(partial),
            missing=counts.get("Missing execution", None if uncertain else 0),
            unexpected=counts.get("Unexpected execution", None if uncertain else 0),
            discrepancies=sum(discrepancy.values()), reviews=sum(review.values())))
    priority = {"Discrepancy": 0, "Needs review": 1, "Pending": 2, "Matched": 3}
    return sorted(summary, key=lambda s: (priority[s["status"]], -s["discrepancies"], -s["reviews"]))


def investigation(report, evidence):
    capture = Capture.model_validate(evidence["capture"])
    excluded = {row_identity(row) for row in report["conflicts"]}
    orders = {}
    for order in capture.rows:
        key = physical(order.profile, order.account, order.id, stamp(order.generated))
        if (key not in excluded and key not in orders and order.generated < capture.end
                and (not order.final or order.final >= capture.start)):
            orders[key] = order
    filled = Counter()
    failures = defaultdict(list)
    boundary = 0
    revised = 0
    for row in report["rows"]:
        key = row_identity(row)
        if row["filled"]:
            inside = orders[key].in_window(capture.start, capture.end)
            revised += inside != row["in_window"]
            if inside:
                filled[row["status"]] += 1
            else:
                boundary += 1
        else:
            failures[key[:2]].append(row)
    groups = []
    for (profile, account), rows in sorted(failures.items(), key=lambda pair: -len(pair[1])):
        periods = []
        signals = Counter()
        for row in sorted(rows, key=lambda r: (r["final"] or r["generated"], r["order_id"])):
            time = row["final"] or row["generated"]
            order = orders[row_identity(row)]
            reason = order.broker_event.detail if order.broker_event and order.broker_event.event == "Rejected" else "Reason unavailable"
            signals[(row["strategy"], row["signal"])] += 1
            if not periods or (periods[-1]["state"], periods[-1]["reason"]) != (row["state"], reason):
                periods.append(dict(state=row["state"], reason=reason, first=time, count=0))
            periods[-1].update(last=time, count=periods[-1]["count"] + 1)
        groups.append(dict(profile=profile, account=account, count=len(rows), periods=periods,
                           signals=[dict(strategy=s, signal=n, count=v) for (s,n),v in signals.most_common()]))
    coverage = route_coverage(orders)
    plan_links = {}
    if evidence["expected_csv"]:
        associations = []
        scratch = [{**r, "discrepancies": [], "evidence_gaps": []} for r in report["rows"]]
        compare_plan(scratch, evidence["expected_csv"], capture.start, capture.end, associations)
        for line, i, ambiguous in associations:
            row = report["rows"][i] if i is not None else None
            if row:
                plan_links[row_identity(row)] = line
            coverage.append(dict(strategy=line["strategy"], signal=line["signal"], logical=line["from_utc"],
                episode=line["until_utc"], role="Plan", profile=line["profile"], account=line["account"],
                expected=int(line["quantity"]), actual=None if ambiguous else row["filled"] if row else 0,
                price=row["price"] if row else None, source="Expected execution CSV",
                finding="Ambiguous" if ambiguous else row["status"] if row else "Missing expected order"))
    indices = {row_identity(row): i for i, row in enumerate(report["rows"])}
    live = {physical(r["profile"], r["account"], r["order_ids"][0], r["submitted_at"]): r
            for r in report.get("automatic", {}).get("rows", []) if r.get("submitted_at") and len(r["order_ids"]) == 1}
    native = []
    for key, order in orders.items():
        record = order.model_dump(mode="json", exclude={"chart_symbol", "generated", "final"})
        record.update(generated=stamp(order.generated), final=stamp(order.final), row=indices.get(key),
                      in_window=order.in_window(capture.start, capture.end),
                      plan=plan_links.get(key), decision=live.get(key))
        native.append(record)
    unknown = sum(not orders[row_identity(r)].bindings and row_identity(r) not in plan_links
                  and row_identity(r) not in live for r in report["rows"])
    return dict(filled=filled, filled_orders=sum(filled.values()), revised_fill_counts=revised,
                boundary=boundary, failures=groups, coverage=coverage, orders=native,
                strategies=strategy_overview(report, capture, orders),
                unknown_coverage=unknown, captured=stamp(capture.captured),
                missing=sum(r["finding"].startswith("Missing") for r in report["expected_findings"]),
                ambiguous=sum(r["finding"].startswith("Ambiguous") for r in report["expected_findings"]),
                routes=len(report["route_findings"]), conflicts=len(excluded),
                evidence_only=len(orders) - len(report["rows"]))
