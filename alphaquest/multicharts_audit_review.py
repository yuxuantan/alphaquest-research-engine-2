"""Investigation views derived from a saved report and its original source capture."""
from collections import Counter, defaultdict

from .multicharts_audit import Capture, stamp


def physical(profile, account, number, generated):
    return (profile, (account or "").strip() or "", number, generated)


def row_identity(row):
    return physical(row["profile"], row["account"], row["order_id"], row["generated"])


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
    return dict(filled=filled, boundary=boundary, failures=groups,
                missing=sum(r["finding"].startswith("Missing") for r in report["expected_findings"]),
                ambiguous=sum(r["finding"].startswith("Ambiguous") for r in report["expected_findings"]),
                routes=len(report["route_findings"]), conflicts=len(excluded),
                evidence_only=len(orders) - len(report["rows"]))
