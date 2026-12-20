from datetime import datetime
from zoneinfo import ZoneInfo
import pytest

from alphaquest.multicharts_audit import reconcile
from alphaquest.multicharts_context import desktop_history
from alphaquest.multicharts_workbook import PerformanceSource
from test_multicharts_reports import actual, source, workbook


CENTRAL = ZoneInfo("America/Chicago")


def test_account_change_is_a_hint_not_a_chart_mapping(tmp_path):
    folder = tmp_path / "17/Logs/MultiCharts64"
    folder.mkdir(parents=True)
    path = folder / "ATCenterProxy_A_99_Trace.txt"
    line = ("00-2CCC-07.12.2026/06:03:22.031 CProfile::_flush_new_state "
            "old=Sym=MESH7PaperMES0CME46465; Acc=Primary; "
            "new=Sym=MNQZ6PaperMNQ0CME46465; Acc=Primary; this=0xAA\n")
    path.write_text(line.replace("Primary", "Other") + line + line.replace("07.", "06.") +
                    line.replace("Primary", "Other", 1), encoding="utf-16")
    capture = source(actual(symbol="MESH7"))
    perf = PerformanceSource(books=[workbook(effective=None)])
    perf.desktop = desktop_history(capture, perf.books, tmp_path, CENTRAL)
    assert len(perf.desktop.changes) == 1
    change = perf.desktop.changes[0]
    assert (change.previous, change.contract, change.line) == ("MESH7", "MNQZ6", 2)
    assert change.at.isoformat() == "2026-12-07T12:03:22.031000+00:00"
    path.unlink()
    saved = PerformanceSource.model_validate_json(perf.model_dump_json())
    result = reconcile(capture, performance=saved)["performance"]
    row = result["rows"][0]
    assert row["contract_change"] == 0 and row["provisional"] == "Wrong terms"
    assert row["status"] == "Needs review" and result["desktop"]["changes"][0]["file"] == path.name


@pytest.mark.parametrize("mode,finding", [
    ("active", "Missing execution"), ("inactive", "Automation inactive"),
    ("unlinked", "Automation unknown"), ("reused", "Automation unknown"),
    ("other_account", "Automation unknown"), ("truncated", "Automation unknown"),
])
def test_automation_at_submission_requires_linked_observations(tmp_path, mode, finding):
    folder = tmp_path / "17/Logs/TradingServer"
    folder.mkdir(parents=True)
    path = folder / "ATOrderController_AB_42_Trace.txt"
    start = 'A0-2844-07.12.2026/05:40:00.000 87;101;{{"MNQZ6";"CME"};"1 Minute"};100;5\n'
    accepted = '00-2844-07.12.2026/05:41:00.000 [id=101] ON ORDER ACCEPTED : IntID=8 B_ID=17 FEB_ID=-1\n'
    stop = '00-2844-07.12.2026/05:50:00.000 [id=101] CActionManager::Stop(true)\n'
    pulse = 'AZ-1478-07.12.2026/06:04:00.000 101;1442;122.5;121;60000;1392\n'
    again = start.replace("05:40", "06:01") + accepted.replace("05:41", "06:02").replace("B_ID=17", "B_ID=18")
    data = start + accepted
    if mode == "active":
        data += pulse + pulse.replace("07.12", "08.12") + stop.replace("07.12", "08.12")
    elif mode != "truncated":
        data += stop + (again.replace("101", "102") if mode == "reused" else again)
    if mode == "unlinked":
        data = data.replace("B_ID=18", "B_ID=99")
    path.write_text(data, encoding="utf-8")
    common = dict(kind="Stop", state="Cancelled", filled=0, name="Protect", role="Exit")
    capture = source(actual(**common, generated="2026-12-07T11:41:00Z"),
                     actual(**common, generated="2026-12-07T12:02:00Z", final="2026-12-07T12:04:00Z",
                            id=18, account="Follower" if mode == "other_account" else "Primary"))
    perf = PerformanceSource(books=[workbook(workspace="Test")])
    perf.desktop = desktop_history(capture, perf.books, tmp_path, CENTRAL)
    result = reconcile(capture, performance=perf)["performance"]
    row = result["rows"][0]
    assert row["finding"] == finding
    assert (row["status"] == "Discrepancy") == (mode == "active")
    assert result["desktop"]["sessions"][0]["accepted"]["line"] == 2
    if mode == "active":
        assert result["desktop"]["sessions"][0]["last"]["line"] == 3
        assert result["desktop"]["sessions"][0]["stop"] is None


@pytest.mark.parametrize("end,last,session,stale", [
    ("2026-12-19T05:00Z", "2026-12-18T16:00", "Default", False),
    ("2026-12-19T05:00Z", "2026-12-18T15:59", "Default", True),
    ("2026-12-20T23:00Z", "2026-12-18T16:00", "Default", False),
    ("2026-12-20T23:01Z", "2026-12-18T16:00", "Default", True),
    ("2026-12-19T05:00Z", "2026-12-18T16:00", "Custom", True),
    ("2026-12-17T22:45Z", "2026-12-17T16:00", "Default", False),
    ("2026-03-08T22:00Z", "2026-03-06T16:00", "Default", False),
])
def test_freshness_at_regular_close(end, last, session, stale):
    from alphaquest.multicharts_performance import regular_close
    capture = source()
    capture.end = capture.captured = datetime.fromisoformat(end)
    book = workbook(end=last, series=[dict(Exchange="CME", Symbol="MNQZ6", FieldName="Trade",
                                           SessionsName=session, SessionsId="0")])
    if end.startswith("2026-03"):
        assert regular_close(book.chart, capture.end).isoformat() == "2026-03-06T16:00:00-06:00"
        return
    info = reconcile(capture, performance=PerformanceSource(books=[book]))["performance"]["coverage"][0]
    assert ("Report ends early or data is stale" in info["issues"]) == stale
    assert ("session_close" in info) != stale


def flatten(**fields):
    return actual(**dict(dict(id=20, broker_id="X", manual=True, name="Close Position",
        strategy="Manual Trading", role="Exit", side="Sell", quantity=3, filled=3, declaration=None,
        generated="2026-12-07T12:02:00Z", final="2026-12-07T12:02:01Z"), **fields))


def test_manual_close_contributors_do_not_satisfy_a_strategy_exit():
    second = actual(id=19, broker_id="Y", name="MO-L", strategy="Twin", quantity=1, filled=1,
                    generated="2026-12-07T12:01:00Z", final="2026-12-07T12:01:01Z")
    report = reconcile(source(flatten(), second, actual(), actual()), performance=PerformanceSource(books=[workbook()]))
    manual = report["rows"][-1]
    assert manual["basis"] == "Manual position close" and manual["status"] == "Needs review"
    assert manual["signal"] is None and manual["strategy"] is None
    assert [(e["order_id"], e["filled"]) for e in manual["possible_entries"]] == [(17, 2), (19, 1)]
    assert report["performance"]["rows"][1]["orders"] == []


@pytest.mark.parametrize("change", [dict(account="Follower"), dict(symbol="MESZ6"),
    dict(quantity=3, filled=3), dict(side="Sell"), dict(generated="2026-12-06T23:59:00Z"),
    dict(state="Cancelled", quantity=4), dict(final="2026-12-07T12:02:00Z")])
def test_manual_close_fails_closed_on_incomplete_inventory(change):
    report = reconcile(source(actual(**change), flatten(quantity=2, filled=2)))
    assert "possible_entries" not in next(r for r in report["rows"] if r["order_id"] == 20)


def test_router_manual_exit_is_not_desktop_flatten():
    from test_multicharts_audit import binding
    report = reconcile(source(actual(), flatten(quantity=2, filled=2, bindings=[binding()])))
    assert report["rows"][-1]["basis"] == "Router follower"
