from alphaquest.multicharts_audit import Capture, reconcile
from alphaquest.multicharts_audit_review import investigation
from alphaquest.multicharts_audit_trace import attach_broker_events
from test_multicharts_audit import EXPECTED, binding, capture, order, plan


def twin_resting_fill():
    """Synthetic overnight stop placed before the rolling window, filled during it."""
    from test_multicharts_reports import source, actual, workbook
    from alphaquest.multicharts_workbook import PerformanceSource
    signal = "OFB_TwinContinuation_Signal"
    book = workbook([1, 1, "EntryShort", "BO-S", "2026-12-07T10:25", 120, 1],
                    ["", 2, "ExitShort", "BO-ST", "2026-12-07T12:14", 115, 1], strategy=signal)
    entry = actual(strategy=signal, name="BO-S", kind="Stop", stop=120, side="Sell", quantity=1,
                   filled=1, price=120, generated="2026-12-06T23:15:00Z", final="2026-12-07T16:24:13Z",
                   declaration=dict(side="Sell", role="Entry", kind="Stop", source_sha256="a"*64))
    target = actual(id=18, strategy=signal, name="BO-ST", kind="Limit", limit=115, role="Exit",
                    quantity=1, filled=1, price=115, generated="2026-12-07T16:25:00Z", final="2026-12-07T18:13:21Z",
                    declaration=dict(side="Buy", role="Exit", kind="Limit", source_sha256="a"*64))
    return source(entry, entry, target), PerformanceSource(books=[book])


def test_overnight_entry_counts_by_fill_on_saved_and_new_reports():
    from copy import deepcopy
    data, performance = twin_resting_fill()
    report = reconcile(data, performance=performance)
    assert report["filled_orders"] == 2 and report["duplicates"] == 1
    assert report["performance"]["totals"] == {"Matched": 2}
    evidence = dict(capture=data.model_dump(mode="json"), expected_csv="")
    view = investigation(report, evidence)
    strategy, = view["strategies"]
    assert strategy["actual_entries"] == strategy["expected_entries"] == strategy["earlier_submissions"] == 1
    assert view["boundary"] == view["revised_fill_counts"] == 0

    # Historical row and verdict stay intact. Only the derived counts change.
    report["filled_orders"] = 1
    report["rows"][0].update(in_window=False, status="Needs review")
    report["performance"]["rows"][0].update(finding="Boundary order", status="Needs review")
    saved = deepcopy(report)
    old_view = investigation(report, evidence)
    assert old_view["filled_orders"] == 2 and old_view["revised_fill_counts"] == 1
    assert old_view["strategies"][0]["actual_entries"] == 1
    assert old_view["strategies"][0]["status"] == "Needs review"
    assert report == saved


def test_strategy_overview_counts_entries_and_ranks_exceptions():
    from alphaquest.multicharts_workbook import PerformanceSource
    from test_multicharts_reports import actual, source, workbook
    books = [workbook(), workbook(account="Follower", instance="second")]
    close = actual(id=19, name="Stop Loss", kind="Stop", role="Exit", side="Sell",
                   generated="2026-12-07T12:02:00Z", final="2026-12-07T13:00:01Z")
    more = actual(account="Follower", id=20, name="Other", generated="2026-12-07T18:00:00Z",
                  final="2026-12-07T18:00:03Z")
    data = source(actual(), actual(), close, more)
    report = reconcile(data, performance=PerformanceSource(books=books))
    first, second = investigation(report, {"capture": data.model_dump(mode="json"), "expected_csv": ""})["strategies"]
    assert first["book"] == 1 and first["status"] == "Discrepancy"
    assert first["expected_entries"] == first["actual_entries"] == 1
    assert first["missing"] == first["unexpected"] == 1
    assert second["book"] == 0 and second["status"] == "Matched"
    assert second["expected_entries"] == second["actual_entries"] == 1
    assert second["missing"] == second["unexpected"] == 0


def test_overview_preserves_unknowns_and_separates_contracts():
    from alphaquest.multicharts_workbook import PerformanceSource
    from test_multicharts_reports import actual, source, workbook
    data = source(actual(), actual(symbol="MESH7", id=21))
    book = workbook().model_copy(update={"xlsx": ""})
    report = reconcile(data, performance=PerformanceSource(books=[book]))
    summary, = investigation(report, {"capture": data.model_dump(mode="json"), "expected_csv": ""})["strategies"]
    assert summary["reason"] == "History unavailable"
    assert summary["actual_entries"] == summary["other_contract_entries"] == 1
    assert summary["expected_entries"] is None
    assert summary["missing"] is None and summary["unexpected"] is None


def test_failures_group_by_full_account_and_exact_trace(tmp_path):
    failed = order(profile="Rithmic", id=20, filled=0, state="Rejected", price=None)
    data = Capture.model_validate(capture(order(), failed, {**failed, "chart_symbol": "alias"},
                                          {**failed, "account": "", "id": 21}))
    path = tmp_path / "proxy.txt"
    line = ("OrderRejectStatus: Contr= MNQZ6.CME, Time= 07.12.26 12:00:04, OrderNum= 123, "
            "Text= Account is done for day, UserMsg= 20, OrderType= STP, User= private,")
    path.write_text(line + "\n" + line.replace("MNQZ6", "ESZ6").replace("20,", "21,"), encoding="utf-16")
    attach_broker_events(data, [path])
    evidence = data.model_dump(mode="json")
    assert "broker_event" not in evidence["rows"][0]
    assert "private" not in str(evidence)
    view = investigation(reconcile(data), {"capture": evidence, "expected_csv": ""})
    assert view["filled"] == {"Matched": 1}
    assert [(g["account"], g["periods"][0]["reason"]) for g in view["failures"]] == [
        ("", "Reason unavailable"), ("Primary", "Account is done for day")]
    path.write_text(line + "\n" + line.replace("Account is done for day", "Conflicting reason"), encoding="utf-8")
    clean = Capture.model_validate(capture(failed))
    attach_broker_events(clean, [path])
    assert clean.rows[0].broker_event is None


def test_journal_coverage_missing_follower_plan_and_cancelled_exit_evidence():
    route = binding(role="leader", allocated_fill=2, ticket_filled=0)
    data = Capture.model_validate(capture(order(bindings=[route]), order(bindings=[route], chart_symbol="alias"),
        order(id=18, role="Exit", state="Cancelled", kind="Stop", filled=0, price=None, oco="bracket")))
    csv = plan(EXPECTED.replace(",RS,", ",chart,"), EXPECTED.replace("Primary", "Other"))
    report = reconcile(data, csv)
    view = investigation(report, {"capture":data.model_dump(mode="json"), "expected_csv":csv})
    assert [(c["role"], c["expected"], c["actual"], c["price"]) for c in view["coverage"]] == [
        ("Follower", 2, 0, None), ("Leader", 2, 2, 120), ("Plan", 2, 2, 120), ("Plan", 2, 0, None)]
    assert view["coverage"][0]["finding"] == "Shortfall"
    assert view["evidence_only"] == 1 and view["orders"][1]["oco"] == "bracket"
    assert view["orders"][0]["plan"]["account"] == "Primary"
    assert view["missing"] == 1


def test_liquidation_requires_unique_order_and_explicit_actor(tmp_path):
    manual = order(profile="Rithmic", manual=True, side="Sell", strategy=None, declaration=None)
    path = tmp_path / "proxy.txt"
    line = ("OrderStatus: Contr= MNQZ6.CME, Time= 07.12.26 12:00:04, OrderNum= 17, status= complete, "
            "BS= S, CompletionReason= F, OrderType= M, User= LucidTradingLiq,")
    for rows, trace, expected in [([manual], line, True), ([manual], line.replace("LucidTradingLiq", "Trader"), False),
                                  ([manual, {**manual, "account":"Other"}], line, False)]:
        data = Capture.model_validate(capture(*rows))
        path.write_text(trace, encoding="utf-8")
        attach_broker_events(data, [path])
        assert bool(data.rows[0].broker_event) == expected
        assert reconcile(data)["rows"][0]["status"] == "Needs review"


def test_execution_result_separate_from_history_and_automation():
    from alphaquest.multicharts_context import DesktopHistory
    from alphaquest.multicharts_workbook import PerformanceSource
    from test_multicharts_positions import simulated
    from test_multicharts_reports import source, actual

    book = simulated()
    book.chart.mirroring = False
    book.positions = book.positions.split("Entry\t")[0].replace("\t1\t0\tATOff", "\t0\t0\tATOff") + "End\t0\n"

    def assess(data):
        report = reconcile(data, performance=PerformanceSource(books=[book], desktop=DesktopHistory()))
        assert not report["performance"]["complete"]
        row, = investigation(report, {"capture":data.model_dump(mode="json"), "expected_csv":""})["strategies"]
        assert row["automation"] == "Automation unverified"
        return row

    empty = assess(source())
    assert empty["status"] == "Needs review" and empty["reason"] == "No trades expected"
    assert empty["expected_entries"] == empty["actual_entries"] == 0
    data = source()
    data.profiles[0].history_from = {}
    assert assess(data)["account_coverage"] == "Account coverage unknown"
    assert assess(data)["reason"] != "No trades expected"
    assert assess(source(actual()))["reason"] == "Unexpected execution"
    book.positions = book.positions.replace("2026-12-08T16", "2026-12-07T11")
    assert assess(source())["reason"] == "Partial history"
    book.positions = ""
    assert assess(source())["reason"] == "History unavailable"
