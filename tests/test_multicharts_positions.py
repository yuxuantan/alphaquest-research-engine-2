import hashlib
import os
from pathlib import Path
import subprocess
from datetime import datetime, timezone

import pytest

from alphaquest.multicharts_workspace import discover
from alphaquest.multicharts_workbook import STRATEGIES, Workbook, parse_book
from test_multicharts_workspace import workspace
from test_multicharts_reports import actual, check, workbook


def audit_item(signal="OFB_RelStrength_Signal"):
    return discover(workspace(signal, "Primary"), "Test")[0][0]


@pytest.mark.parametrize("signal", sorted(STRATEGIES))
def test_isolated_rolling_copy(signal):
    item = audit_item(signal)
    raw = item.audit_copy()
    assert raw.count(b"IdName = '") == 2 and b"SignalObjectCount = '2'" in raw
    assert b"s_AQExpectedTrades" in raw and raw.count(item.chart.fingerprint.encode()) == 2
    assert b"RangeName = 'BACK'" in raw and b"ATOn = 'False'" in raw and b"NeedActivateAT = 'False'" in raw
    assert b"MCBroker" not in raw and b"Paper|B" not in raw and b"Primary" not in raw
    before = item.template
    item.template = before.replace("ATOn = 'False'", "ATOn = 'True'")
    with pytest.raises(ValueError):
        item.audit_copy()
    item.template = before.replace("Input_MultiAccountOrderMirroring]\n\tValue = 'False'",
                                   "Input_MultiAccountOrderMirroring]\n\tValue = 'True'")
    with pytest.raises(ValueError):
        item.audit_copy()
    changed = workspace(signal, "Primary").replace(b"CapacityId = '100'", b"CapacityId = '99'")
    assert discover(changed, "Test")[0][0].chart.fingerprint != item.chart.fingerprint


@pytest.mark.skipif(os.name != "nt", reason="Windows .NET Framework compiler")
def test_signal_rebuild_and_isolation(tmp_path):
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    program = tmp_path / "Check.exe"
    study = Path("multicharts/AQExpectedTrades.cs").read_text()
    start = study.index("System.Environment.GetFolderPath")
    stop = study.index(', "AlphaQuest"', start)
    (tmp_path / "Study.cs").write_text(study[:start] + "System.Environment.CurrentDirectory" + study[stop:])
    subprocess.run([str(compiler), "/nologo", f"/out:{program}", str(tmp_path / "Study.cs"),
                    str(Path("tests/multicharts_positions/Check.cs").resolve())], check=True)
    key = audit_item().chart.fingerprint
    subprocess.run([str(program), key], cwd=tmp_path, check=True)
    output = tmp_path / "AlphaQuest" / "ExpectedTrades" / (key + ".aqtrades")
    assert output.read_text().endswith("End\t1\n")
    parsed = parse_book(Workbook(chart=audit_item().chart, positions=output.read_text()))
    excel = parse_book(workbook())["events"]
    assert [{k: row[k] for k in excel[0]} for row in parsed["events"]] == excel
    initial = hashlib.sha256(output.read_bytes()).digest()
    subprocess.run([str(program), key], cwd=tmp_path, check=True)
    assert hashlib.sha256(output.read_bytes()).digest() == initial
    subprocess.run([str(program), key, "AT"], cwd=tmp_path, check=True)
    assert output.read_text().startswith("Error\t")


def history(key):
    return (f"AQPositions1\t{key}\tOFB_RelStrength_Signal\t2026-11-20T00:00:00\t2026-12-08T16:00:00\t1\t0\tATOff\tCharting\n"
            "Data\t1\tMNQZ6\tfeed\tCME\tMinute\t1\tExchange\tTrade\tDefault\t2026-12-08T16:00:00\n"
            "Data\t2\tMESZ6\tfeed\tCME\tMinute\t1\tExchange\tTrade\tDefault\t2026-12-08T16:00:00\n"
            "Input\tNumContracts\t2\nInput\tMultiAccountOrderMirroring\tFalse\n"
            "Input\tMultiAccountMirrorPreview\tFalse\nInput\tMultiAccountFollowers\t\nInput\tMultiAccountInstanceId\t\n"
            "Entry\t2026-12-07T06:00:00\tBuy\tRS.L\t2\t120\t301\tMarket\n"
            "Exit\t2026-12-07T07:00:00\tSell\tStop Loss\t2\t119\t361\tStop\nEnd\t1\n")


def simulated():
    chart = audit_item().chart
    chart.effective = datetime(2026, 11, 20, tzinfo=timezone.utc)
    return Workbook(chart=chart, positions=history(chart.fingerprint))


@pytest.mark.parametrize("old,new", [
    ("ATOff", "ATOn"), ("MESZ6", "ESZ6"), ("NumContracts\t2", "NumContracts\t1"),
    ("OrderMirroring\tFalse", "OrderMirroring\tTrue"), ("End\t1\n", ""), ("End\t1", "End\t2"),
    ("\t1\t0\tATOff", "\t0\t0\tATOff"), ("\tSell\t", "\tBuyToCover\t"),
    ("Stop Loss\t2", "Stop Loss\t1"), ("120\t301", "NaN\t301"),
    ("Entry\t2026-12-07T06:00:00", "Entry\t2026-11-01T01:00:00"),
    ("Default\t2026-12-08T16", "Default\t2026-12-08T15"),
    ("AQPositions1\t", "AQPositions1\t0"), ("Exit\t", "Entry\t2026-12-07T06:00:00\tBuy\tRS.L\t2\t120\t301\tMarket\nExit\t")
])
def test_bad_history_cannot_create_unexpected_execution(old, new):
    book = simulated()
    book.positions = book.positions.replace(old, new)
    result = check(actual(), books=[book])
    assert not result["complete"] and "sha256" not in result["coverage"][0]
    assert result["rows"][0]["finding"] == "Coverage unknown"


def test_missing_partial_rejection_unused_oco_and_stale_snapshot():
    book = simulated()
    assert check(books=[book])["rows"][0]["finding"] == "Missing execution"
    for state, qty, expected in [("Cancelled", 1, "Partial fill"), ("Rejected", 0, "Rejected order")]:
        report = check(actual(state=state, filled=qty), books=[book])
        assert report["rows"][0]["finding"] == expected
    stop = actual(id=18, role="Exit", kind="Stop", name="Stop Loss", side="Sell",
                  generated="2026-12-07T12:01:00Z", final="2026-12-07T13:00:01Z")
    sibling = dict(stop, id=19, kind="Limit", name="Profit Target", filled=0, state="Cancelled")
    report = check(actual(), stop, sibling, books=[book])
    assert report["totals"] == {"Matched": 2} and report["expected"] == 2
    book.positions = book.positions.replace("2026-12-08T16", "2026-12-07T07")
    later = actual(id=20, generated="2026-12-07T13:10:00Z", final="2026-12-07T13:10:05Z")
    result = check(actual(), stop, later, books=[book])
    assert not result["complete"] and result["rows"][-1]["finding"] == "Coverage unknown"


def test_open_short_and_empty_snapshot():
    book = simulated()
    empty = book.positions.split("Entry\t")[0].replace("\t1\t0\tATOff", "\t0\t0\tATOff")
    book.positions = empty + "End\t0\n"
    assert check(actual(), books=[book])["rows"][0]["finding"] == "Unexpected execution"
    book.positions = (empty.replace("\t0\t0\tATOff", "\t0\t2\tATOff") +
                      "Entry\t2026-12-07T06:00:00\tSellShort\tRS.S\t2\t120\t301\tMarket\nEnd\t1\n")
    report = parse_book(book)
    assert report["events"][0]["side"] == "Sell" and report["open_trades"] == [1]


def test_paper_cross_check_compares_prices_and_preserves_snapshot():
    from alphaquest.multicharts_positions import cross_check
    from test_multicharts_reports import ENTRY, EXIT

    book = simulated()
    original = book.model_dump_json()
    changed = workbook([*ENTRY[:5], 120.25, 2], EXIT)
    comparison = cross_check(book, changed.xlsx)
    assert comparison["matched"] == comparison["sdk_only"] == comparison["excel_only"] == 1
    assert comparison["sdk_examples"][0]["price"] == 120
    assert comparison["excel_examples"][0]["price"] == 120.25
    assert book.model_dump_json() == original
    with pytest.raises(ValueError, match="automation off"):
        cross_check(book, workbook(enabled="On").xlsx)

