import base64
from datetime import datetime, timezone
from io import BytesIO
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED

import pytest

from fastapi.testclient import TestClient
from alphaquest.app import create_app
from alphaquest.multicharts_audit import Capture, reconcile
from alphaquest.multicharts_workbook import Chart, Workbook, parse_book, STRATEGIES, PerformanceSource
from test_multicharts_audit import capture, order, binding

RS = "OFB_RelStrength_Signal"
ENTRY = [1, 1, "EntryLong", "RS.L", "2026-12-07T06:00", 120, 2]
EXIT = ["", 2, "ExitLong", "Stop Loss", "2026-12-07T07:00", 119, 2]


def serial(value):
    return (datetime.fromisoformat(value) - datetime(1899, 12, 30)).total_seconds() / 86400


def workbook(*legs, strategy=RS, enabled="Off", end="2026-12-08T16:00", opened=0, closed=1,
             start="2026-11-20", study_inputs=None, **mapping):
    settings = [["Settings"], [strategy], ["Symbol Name", mapping.get("symbol", "MNQZ6")], ["Compression", "1 Minute"],
                ["Start Date", serial(start)], ["End Date", serial(end)],
                ["Backtesting Mode", "Classic"], ["Automate Trading (H)", enabled], ["NumContracts", 2]]
    settings.extend((study_inputs or {}).items())
    trades = [["Trade #", "Order #", "Type", "Signal", "Date", "Time", "Price", "Contracts"]]
    for number, order, kind, name, when, price, qty in legs or [ENTRY, EXIT]:
        trades.append([number, order, kind, name, serial(when), serial(when), price, qty])
    counts = [["Total # of Trades", closed], ["Total # of Open Trades", opened]]
    buf = BytesIO()
    with ZipFile(buf, "w", ZIP_DEFLATED) as z:
        book = ET.Element("workbook")
        sheets = ET.SubElement(book, "sheets")
        rel = ET.Element("Relationships")
        for i, (name, data) in enumerate([("Settings", settings), ("List of Trades", trades), ("Trade Analysis", counts)]):
            ET.SubElement(sheets, "sheet", name=name, attrib={"{urn:test}id": str(i)})
            target = f"worksheets/s{i}.xml"
            ET.SubElement(rel, "Relationship", Id=str(i), Target=target)
            root = ET.Element("worksheet")
            sheet = ET.SubElement(root, "sheetData")
            for n, values in enumerate(data, 1):
                row = ET.SubElement(sheet, "row")
                for j, v in enumerate(values):
                    if v != "":
                        ET.SubElement(ET.SubElement(row, "c", r=f"{chr(65+j)}{n}"), "v").text = str(v)
            z.writestr("xl/" + target, ET.tostring(root))
        z.writestr("xl/workbook.xml", ET.tostring(book))
        z.writestr("xl/_rels/workbook.xml.rels", ET.tostring(rel))
    chart = Chart(**dict(dict(instance="chart", strategy=strategy, profile="Paper", account="Primary",
                              symbol="MNQZ6", contract="MNQZ6", minutes=1, tick=.25, point_value=2,
                              effective=datetime(2026, 11, 20, tzinfo=timezone.utc)), **mapping))
    return Workbook(chart=chart, xlsx=base64.b64encode(buf.getvalue()).decode())


@pytest.mark.parametrize("strategy", sorted(STRATEGIES))
def test_exported_entry_and_unnumbered_exit(strategy):
    result = parse_book(workbook(strategy=strategy))
    assert [(r["side"], r["signal"], r["at"]) for r in result["events"]] == [
        ("Buy", "RS.L", "2026-12-07T12:00:00Z"), ("Sell", "Stop Loss", "2026-12-07T13:00:00Z")]
    assert result["events"][1]["trade"] == 1


def test_open_position_and_bad_sources():
    assert parse_book(workbook(ENTRY, opened=1, closed=0))["open_trades"] == [1]
    for source in [workbook(enabled="On"), workbook(ENTRY), workbook(ENTRY, ENTRY),
                   workbook(inputs={"NumContracts": "3"}), workbook(end="2026-11-21"),
                   workbook().model_copy(update={"xlsx": "abcd"})]:
        with pytest.raises(ValueError):
            parse_book(source)


def actual(**kw):
    return order(**dict(dict(strategy=RS, name="RS.L", price=120.5), **kw))


def source(*orders):
    data = capture(*orders)
    data["profiles"][0]["history_from"] = {k: data["start"] for k in ["Primary", "Follower"]}
    return Capture.model_validate(data)


def check(*orders, books=None):
    return reconcile(source(*orders), performance=PerformanceSource(books=books or [workbook()]))["performance"]


def test_adjacent_next_bar_entries_reserve_the_open_without_hiding_duplicates():
    book = workbook(ENTRY, ["", 2, "ExitLong", "Stop Loss", "2026-12-07T06:00", 119, 2],
                    [2, 3, "EntryLong", "RS.L", "2026-12-07T06:01", 120, 2], ["", 4, *EXIT[2:]], closed=2)
    first = actual(generated="2026-12-07T11:59:00.010Z", final="2026-12-07T11:59:00.100Z")
    second = actual(id=18, broker_id="A-18")
    rows = check(first, second, books=[book])["rows"]
    assert [rows[i]["finding"] for i in (0, 2)] == ["Matched", "Matched"]
    assert rows[0]["seconds_from_due"] == .1 and rows[0]["seconds"] == -59.9
    assert rows[2]["opening_match"] and "due_at" not in rows[1]
    rows = check(second, books=[book])["rows"]
    assert not rows[0]["orders"] and rows[2]["finding"] == "Matched"
    duplicate = actual(id=19, broker_id="A-19")
    assert check(first, second, duplicate, books=[book])["rows"][2]["finding"] == "Ambiguous attribution"


def test_next_bar_window_uses_the_open_and_preserves_close_evidence():
    capture = source(actual(generated="2026-12-07T11:59:00Z", final="2026-12-07T11:59:00.500Z"))
    capture.end = datetime.fromisoformat("2026-12-07T12:00:00Z")
    perf = PerformanceSource(books=[workbook()])
    row, = reconcile(capture, performance=perf)["performance"]["rows"]
    assert row["finding"] == "Matched" and row["at"] == "2026-12-07T12:00:00Z"
    assert row["due_at"] == "2026-12-07T11:59:00Z"
    capture.start, capture.end = capture.end, capture.captured
    assert [r["signal"] for r in reconcile(capture, performance=perf)["performance"]["rows"]] == ["Stop Loss"]


@pytest.mark.parametrize("updates, finding", [
    ({}, "Matched"), (dict(state="Rejected", filled=0), "Rejected order"),
    (dict(state="Cancelled", filled=1), "Partial fill"),
    (dict(quantity=1, filled=1), "Wrong quantity"), (dict(side="Sell"), "Wrong direction"),
    (dict(symbol="MNQH7"), "Wrong terms"), (dict(final=None, filled=0), "Pending"),
    (dict(generated="2026-12-06T23:00:00Z"), "Matched"),
    (dict(generated="2026-12-06T23:00:00Z", state="Cancelled", filled=1), "Boundary order")])
def test_reconciliation(updates, finding):
    rows = check(actual(**updates))["rows"]
    assert rows[0]["finding"] == finding
    if finding == "Matched":
        assert [rows[0][k] for k in ["submitted", "filled", "ticks", "dollars", "seconds"]] == [2, 2, 2, 2, 4]


def test_missing_unknown_unexpected_and_resting():
    result = check()
    assert [r["finding"] for r in result["rows"]] == ["Missing execution", "Execution model difference"]
    gap = source()
    gap.profiles[0].connection = "Disconnected"
    report = reconcile(gap, performance=PerformanceSource(books=[workbook()]))["performance"]
    assert not report["complete"]
    assert all(r["status"] == "Needs review" for r in report["rows"])
    assert check(books=[workbook(effective=None)])["rows"][0]["finding"] == "Coverage unknown"
    assert check(actual(), books=[workbook(), workbook(instance="second")])["rows"][0]["finding"] == "Ambiguous attribution"
    assert check(actual(), actual(id=18))["rows"][0]["finding"] == "Ambiguous attribution"
    stopped = actual(id=18, name="Stop Loss", role="Exit", kind="Stop", side="Sell", price=119,
                     generated="2026-12-07T12:01:00Z", final="2026-12-07T13:00:03Z")
    sibling = {**stopped, "id": 19, "name": "Profit Target", "kind": "Limit", "state": "Cancelled", "filled": 0}
    extra = actual(id=20, name="RS.S", generated="2026-12-07T18:00:00Z", final="2026-12-07T18:00:02Z")
    result = check(actual(), actual(), stopped, sibling, extra)
    assert result["totals"] == {"Matched": 2, "Discrepancy": 1}
    assert result["rows"][-1]["finding"] == "Unexpected execution"
    assert check(actual(), stopped, sibling)["complete"]
    assert not check(actual(), books=[workbook(end="2026-12-07T16:00")])["complete"]


def test_overnight_and_split_and_mirrored():
    early = [*ENTRY[:4], "2026-12-06T06:00", 120, 2]
    rows = check(books=[workbook(early, EXIT)])["rows"]
    assert len(rows) == 1 and rows[0]["role"] == "Exit"
    facts = dict(allocated_fill=2, ticket_filled=1, leader_filled=2, allocation="CopyLeader 1/1", signal="RS.L")
    split = actual(quantity=1, filled=1, bindings=[binding(role="leader", **facts)])
    follower = actual(id=19, account="Follower", manual=True, quantity=1, filled=1, bindings=[binding(**facts)])
    report = check(split, {**split, "id": 18}, follower)
    assert report["rows"][0]["finding"] == "Matched"
    assert report["followers"][0]["finding"] == "Follower shortfall"


def test_saved_performance_evidence_and_reimport(tmp_path):
    with TestClient(create_app(tmp_path/"audit.sqlite3")) as client:
        api = "/api/multicharts-audits/"
        data = dict(capture=source(actual()).model_dump(mode="json"),
                    performance=PerformanceSource(books=[workbook()]).model_dump(mode="json"))
        audit = client.post(api+"import", json=data).json()
        assert audit["performance"]["totals"]["Matched"] == 1
        saved = client.get(api+audit["id"]+"?download=true").json()
        assert saved["evidence"]["performance"] == data["performance"]
        assert client.post(api+"import", json=saved["evidence"]).json() == audit
        data["performance"]["books"][0]["xlsx"] = "invalid"
        report = client.post(api+"import", json=data).json()
        assert not report["performance"]["complete"]
        assert not report["performance"]["totals"].get("Discrepancy")



def test_no_double_missing_or_price_claim_from_uncertain_scope():
    report = check(books=[workbook(), workbook(instance="duplicate-chart")])
    assert {r["finding"] for r in report["rows"]} == {"Ambiguous attribution"}
    provisional = check(actual(), books=[workbook(effective=None)])["rows"][0]
    assert provisional["status"] == "Needs review" and provisional["provisional"] == "Matched"
    assert provisional["submitted"] == provisional["filled"] == 2
    assert check(actual(state="Cancelled", filled=0))["rows"][0]["finding"] == "Unfilled order"


def test_bar_timestamp_and_combined_reversal():
    entry = actual(generated="2026-12-07T11:59:00Z", final="2026-12-07T11:59:00.500Z")
    assert check(entry)["rows"][0]["seconds"] == -59.5
    short = [2, 3, "EntryShort", "RevToShort", EXIT[4], 119, 2]
    close = [*EXIT[:3], "LongRevExit", *EXIT[4:]]
    book = workbook(ENTRY, close, short, opened=1, strategy="OFB_Noise_Signal")
    combined = actual(id=18, name="RevToShort", strategy="OFB_Noise_Signal", side="Sell",
                      quantity=4, filled=4, generated="2026-12-07T13:00:00Z", final="2026-12-07T13:00:02Z")
    report = check({**entry, "strategy": "OFB_Noise_Signal"}, combined, books=[book])
    assert report["rows"][-1]["finding"] == "Combined reversal needs both legs"
    assert not report["totals"].get("Discrepancy")


def test_two_pinned_signals_share_an_account_only_with_unique_leader_evidence():
    books = [workbook(instance=i, inputs={"MultiAccountInstanceId": i}) for i in ("first", "second")]
    def entry(instance, number):
        return actual(id=number, broker_id=f"order-{number}", bindings=[
            binding(instance=instance, role="leader", logical_order=instance+"/entry", signal="RS.L",
                    allocated_fill=0, ticket_filled=0, leader_filled=2)])
    first, second = entry("first", 21), entry("second", 22)
    result = check(first, second, books=books)
    entries = [r for r in result["rows"] if r["role"] == "Entry"]
    assert [(r["book"], r["finding"], r["orders"][0]["id"]) for r in entries] == [
        (0, "Matched", 21), (1, "Matched", 22)]
    assert [r["finding"] for r in result["rows"] if r["role"] == "Exit"] == ["Ambiguous attribution"] * 2
    assert not result["complete"]
    for bad in [[], [dict(second["bindings"][0], route_review=True)],
                [dict(second["bindings"][0], intervention=True)],
                [dict(second["bindings"][0], leader_account="Other")],
                first["bindings"]+second["bindings"]]:
        rows = check(first, dict(second, bindings=bad), books=books)["rows"]
        assert rows[2]["finding"] == "Ambiguous attribution"
