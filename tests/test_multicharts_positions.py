import hashlib
import json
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


def test_live_freshness_is_separate_from_requested_history(tmp_path, monkeypatch):
    from alphaquest.multicharts_export import position_status
    from alphaquest.multicharts_positions import snapshot_path
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    book = simulated()
    path = snapshot_path(book.chart)
    path.parent.mkdir(parents=True)
    def state(when):
        return position_status(book.chart, datetime.fromisoformat(when))["state"]
    assert state("2026-12-08T22:00Z") == "missing"
    path.write_text(book.positions, encoding="utf-8")
    assert state("2026-12-08T21:59Z") == "invalid"
    assert state("2026-12-08T22:30Z") == "closed"
    assert state("2026-12-08T23:00:30Z") == "closed"
    assert state("2026-12-08T23:01Z") == "stale"
    assert state("2026-12-09T15:00Z") == "stale"
    assert check(books=[book])["coverage"][0]["freshness"]["state"] == "current"


def test_chart_comparison_reports_all_differences_and_excludes_bad_evidence(tmp_path, monkeypatch):
    from alphaquest.multicharts_export import position_status
    from alphaquest.multicharts_positions import snapshot_path
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    book = simulated()
    path = snapshot_path(book.chart)
    path.parent.mkdir(parents=True)
    assert book.chart.mirroring  # audit copy intentionally disables this
    book.positions = (book.positions.replace("NumContracts\t2", "NumContracts\t4")
                      .replace("MESZ6", "MESH7").replace("Default", "RTH"))
    path.write_text(book.positions, encoding="utf-8")
    health = position_status(book.chart)
    assert health["state"] == "mismatch"
    changes = {d["field"]: (d["expected"], d["observed"]) for d in health["differences"]}
    assert changes == {"Data2 symbol": ("MESZ6", "MESH7"), "NumContracts": ("2", "4"),
                       "Data1 session": ("Default", "RTH"), "Data2 session": ("Default", "RTH")}
    report = check(actual(), books=[book])
    assert report["coverage"][0]["differences"] == health["differences"]
    assert report["rows"][0]["finding"] == "Coverage unknown" and not report["complete"]


def test_old_snapshot_is_diagnostic_only_after_configuration_change(tmp_path, monkeypatch):
    from alphaquest.multicharts_export import position_status
    from alphaquest.multicharts_positions import snapshot_path
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    old = audit_item().chart
    previous = dict(instance=old.instance, fingerprint=old.fingerprint, chart=old.model_dump(mode="json"))
    path = snapshot_path(old)
    path.parent.mkdir(parents=True)
    path.write_text(history(old.fingerprint), encoding="utf-8")
    current = discover(workspace(account="New").replace(b"MNQZ6", b"MNQH7"), "Test")[0][0].chart
    health = position_status(current, history=[previous])
    assert health["state"] == "mismatch" and "end" not in health
    assert health["previous"] == old.fingerprint
    assert {"account", "Data1 Symbol", "contract"} <= {d["field"] for d in health["differences"]}
    previous["instance"] = "other"
    assert position_status(current, history=[previous])["state"] == "missing"


@pytest.mark.parametrize("upgrade_observed", [False, True])
def test_legacy_chart_identity_recovers_first_observation_on_retry(tmp_path, monkeypatch, upgrade_observed):
    from alphaquest.datasets import DatasetStore
    from alphaquest.multicharts_export import collect, snapshot
    from alphaquest.multicharts_positions import snapshot_path
    from test_multicharts_reports import source

    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.delenv("ALPHAQUEST_MC_AUDIT_WORKSPACE", raising=False)
    path = tmp_path / "Test.wsp"
    path.write_bytes(workspace(account="Primary"))
    digest, _, items, _ = snapshot(path)
    item = items[0]
    chart = item.chart
    old = chart.model_copy(update={"fingerprint": ""})
    old.fingerprint = hashlib.sha256(json.dumps(old.model_dump(), sort_keys=True).encode()).hexdigest()
    store = DatasetStore(tmp_path / "audit.sqlite3")
    first = "2026-12-07T15:00:00+00:00"
    versions = [(old, first)]
    if upgrade_observed:
        versions.append((chart, "2026-12-08T00:01:00+00:00"))
    with store.connect() as db:
        for version, at in versions:
            db.execute("""INSERT INTO multicharts_chart_versions
                (workspace,instance,fingerprint,effective,observed,configuration,historical_template)
                VALUES(?,?,?,?,?,?,?)""", (version.workspace, version.instance, version.fingerprint, at, at,
                                            version.model_dump_json(), item.template.encode("latin1")))
    output = snapshot_path(chart)
    output.parent.mkdir(parents=True)
    output.write_bytes(history(chart.fingerprint).encode())
    for _ in range(2):
        p = collect(store, source(), path)
        assert not p.issues and len(p.books) == 1 and p.books[0].positions
        c = p.books[0].chart
        assert c.provisional_before_effective and c.effective == datetime.fromisoformat(first)
        report = check(actual(), books=p.books)
        assert report["expected"] == 2 and report["rows"][0]["provisional"] == "Matched"
        assert not check(books=p.books)["totals"].get("Discrepancy")
        extra = actual(id=90, name="Other", generated="2026-12-07T14:01:00Z", final="2026-12-07T14:02:00Z")
        assert check(extra, books=p.books)["rows"][-1]["finding"] == "Coverage unknown"
        later = dict(extra, generated="2026-12-07T16:01:00Z", final="2026-12-07T16:02:00Z")
        assert check(later, books=p.books)["rows"][-1]["finding"] == "Unexpected execution"
    with store.connect() as db:
        assert db.execute("SELECT COUNT(*) FROM multicharts_chart_versions").fetchone()[0] == len(versions)
    confirmed = collect(store, source(), path, confirmed_hash=digest, effective=datetime.fromisoformat("2026-12-07T14:00:00+00:00"))
    assert not confirmed.books[0].chart.provisional_before_effective
    assert check(books=confirmed.books)["expected"] == 0


def test_legacy_hash_cannot_alias_different_template_or_settings():
    from alphaquest.multicharts_export import compatible_history

    item = audit_item()
    old = item.chart.model_copy(update={"fingerprint": ""})
    old.fingerprint = hashlib.sha256(json.dumps(old.model_dump(), sort_keys=True).encode()).hexdigest()
    changed = old.model_copy(update={"account": "Other"})
    raw = item.template.encode("latin1")
    rows = [(old.fingerprint, "start", old.model_dump_json(), raw + b"\n", "observed"),
            (old.fingerprint, "start", changed.model_dump_json(), raw, "observed")]
    assert list(compatible_history(item, rows)) == rows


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

