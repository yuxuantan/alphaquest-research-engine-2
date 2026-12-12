"""Investigation views derived from a saved report and its original source capture."""
from collections import Counter, defaultdict

from .multicharts_audit import Capture, compare_plan, stamp


def physical(profile, account, number, generated):
    return (profile, account if (account or "").strip() else "", number, generated)


def row_identity(row):
    return physical(row["profile"], row["account"], row["order_id"], row["generated"])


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
    for row in report["rows"]:
        key = row_identity(row)
        if row["filled"]:
            if row["in_window"]:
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
                      plan=plan_links.get(key), decision=live.get(key))
        native.append(record)
    unknown = sum(not orders[row_identity(r)].bindings and row_identity(r) not in plan_links
                  and row_identity(r) not in live for r in report["rows"])
    return dict(filled=filled, boundary=boundary, failures=groups, coverage=coverage, orders=native,
                unknown_coverage=unknown, captured=stamp(capture.captured),
                missing=sum(r["finding"].startswith("Missing") for r in report["expected_findings"]),
                ambiguous=sum(r["finding"].startswith("Ambiguous") for r in report["expected_findings"]),
                routes=len(report["route_findings"]), conflicts=len(excluded),
                evidence_only=len(orders) - len(report["rows"]))
