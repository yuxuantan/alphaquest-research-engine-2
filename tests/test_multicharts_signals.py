from datetime import datetime, timedelta, timezone

import pytest

from alphaquest.multicharts_audit import Capture, reconcile
from alphaquest.multicharts_signals import read_decisions
from test_multicharts_audit import binding, capture, order

CLOCK = datetime(2026, 12, 7, 12, tzinfo=timezone.utc)
ENTRY = dict(action="order", name="long", role="Entry", side="Buy", quantity=2, kind="Market", timing="next")


def events(*groups, start=CLOCK, run="first"):
    records = []
    for number, instructions in enumerate(groups):
        at = start + timedelta(minutes=number)
        for action in [dict(action="begin"), *instructions, dict(action="complete")]:
            records.append(dict(run=run, instance="chart", number=number, sequence=len(records)+1,
                                profile="Paper", account="Primary", strategy="RS", symbol="MNQZ6",
                                at=at, bar=at.replace(tzinfo=None).isoformat(), minutes=1, **action))
    return records


def source(records, *orders):
    data = capture(*orders)
    data["profiles"][0]["history_from"] = {"Primary":data["start"], "Follower":data["start"]}
    data["signal_log"] = dict(events=records, issues=[])
    return Capture.model_validate(data)


def report(records, *orders):
    return reconcile(source(records, *orders))["automatic"]


@pytest.mark.parametrize("orders,finding", [
    ([], "Missing submission"),
    ([order()], "Matched"),
    ([order(), order(chart_symbol="duplicate")], "Matched"),
    ([order(filled=0, price=None, state="Rejected")], "Rejected order"),
    ([order(filled=1, state="Cancelled")], "Partial fill"),
    ([order(quantity=1, filled=1)], "Wrong terms"),
    ([order(side="Sell")], "Wrong terms"),
    ([order(), order(id=19)], "Ambiguous attribution"),
    ([order(final="2026-12-08T00:00:00Z")], "Boundary order"),
    ([order(account="")], "Coverage unknown"),
])
def test_submission_and_execution(orders, finding):
    records = events([ENTRY], [])
    rows = report(records + records, *orders)["rows"]
    assert len(rows) == 1 and rows[0]["finding"] == finding


def test_gap_cutoff_restart_and_unexpected():
    records = events([ENTRY], [])
    assert report(records[:2] + records[3:])["rows"][0]["finding"] == "Coverage unknown"
    assert report(events([ENTRY], start=CLOCK.replace(hour=23, minute=59, second=50)))["rows"][0]["finding"] == "Pending"
    assert report(events([], []), order())["rows"][0]["finding"] == "Unexpected execution"
    assert not report([], order())["rows"]
    disconnected = source(records)
    disconnected.profiles[0].connection = "Disconnected"
    assert reconcile(disconnected)["automatic"]["rows"][0]["finding"] == "Coverage unknown"
    overlapping = records + events([ENTRY], [], run="duplicate")
    assert report(overlapping, order())["rows"][0]["finding"] == "Ambiguous attribution"
    restarted = records + events([ENTRY], [], run="restart", start=CLOCK + timedelta(hours=1))
    assert [r["finding"] for r in report(restarted, order())["rows"]] == ["Matched", "Missing submission"]


def test_conditional_bracket_and_repeated_working_order():
    stop = {**ENTRY, "kind":"Stop", "name":"SL", "role":"Exit", "side":"Sell", "stop":116, "position":2}
    tp = {**stop, "name":"TP", "kind":"Limit", "limit":123, "stop":None}
    orders = [order(name="SL", kind="Stop", stop=116, side="Sell", role="Exit", filled=0,
                    state="Cancelled", price=None, oco="bracket", final=CLOCK + timedelta(seconds=88)),
              order(id=21, name="TP", side="Sell", role="Exit", kind="Limit", limit=123, price=123,
                    oco="bracket", final=CLOCK + timedelta(seconds=87))]
    rows = report(events([stop, tp], [stop, tp], []), *orders)["rows"]
    assert [(r["finding"], r["expected_fill"]) for r in rows] == [("Resting order cancelled", None), ("Matched", None)]
    assert report(events([{**stop, "position":0}], []))["rows"][0]["finding"] == "Conditional protection"
    assert report(events([{**ENTRY, "kind":"Stop", "stop":110}], []))["rows"][0]["finding"] == "Missing submission"


def test_native_directive_and_distinct_reversal_legs():
    directive = dict(action="native", name="StopLoss", amount=15, mode="PerContract", role="Exit")
    close = {**ENTRY, "role":"Exit", "name":"close"}
    rows = report(events([directive, close, ENTRY], []), order(), order(id=22, role="Exit", name="close"),
                  order(id=23, role="Exit", name="Stop Loss", kind="Stop", state="Cancelled", filled=0))["rows"]
    assert [r["finding"] for r in rows] == ["Native Cancelled", "Matched", "Matched"]
    assert rows[0]["expected_fill"] is None
    combined = report(events([{**close, "reversal":True}, {**ENTRY, "reversal":True}], []),
                      order(quantity=4, filled=4))
    assert [r["finding"] for r in combined["rows"]] == ["Ambiguous attribution"] * 2


def test_offline_chart_and_no_history_never_certify_absence():
    offline = report(events([], start=CLOCK - timedelta(days=1)), order())
    assert not offline["rows"]
    assert offline["coverage"][0]["reason"] == "Chart offline or unobserved"
    data = source(events([ENTRY], []))
    data.profiles[0].history_from = {}
    assert reconcile(data)["automatic"]["rows"][0]["finding"] == "Coverage unknown"


def test_frozen_ticket_shortfall_and_unavailable_history():
    facts = dict(allocated_fill=2, ticket_filled=1, leader_filled=2, allocation="CopyLeader 1/1")
    leader = order(bindings=[binding(role="leader", **facts)])
    follower = order(account="Follower", id=27, manual=True, quantity=1, filled=1, bindings=[binding(**facts)])
    rows = report(events([{**ENTRY, "logical":"chart/1/long"}], []), leader, follower)["rows"]
    assert [(r["finding"],r["expected_fill"],r["filled"]) for r in rows] == [
        ("Matched",2,2), ("Follower shortfall",2,1)]
    assert report([], leader)["rows"][0]["finding"] == "Coverage unknown"
    preview = events([{**ENTRY, "logical":"chart/1/long", "preview":True}], [])
    assert report(preview, leader, follower)["rows"][-1]["finding"] == "Preview only"


def test_reader_does_not_silently_skip_partial_write(tmp_path):
    data = source([])
    (tmp_path / "2026-12-07-run.jsonl").write_bytes(b'{"truncated":')
    log = read_decisions(data, tmp_path)
    assert "Unreadable decision" in log.issues[0]
