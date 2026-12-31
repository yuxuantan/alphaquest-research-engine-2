import json
import os
from datetime import datetime, timezone, timedelta
from pathlib import Path
import subprocess

import pytest

from alphaquest.multicharts_audit import Capture, Order
from alphaquest.multicharts_signals import read_decisions

from test_backtests_browser import browser, page, playwright, portal
from test_multicharts_audit import binding, capture, order
from test_multicharts_signals import CLOCK, ENTRY, events, source


@pytest.fixture(autouse=True)
def isolated_audit_workspace(monkeypatch, tmp_path):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setenv("ALPHAQUEST_MC_AUDIT_WORKSPACE", "")
    monkeypatch.setenv("ALPHAQUEST_MC_AUDIT_AUTO_OPEN", "0")


def test_import_opens_once_reports_progress_and_reuses_history(page, portal, monkeypatch, tmp_path):
    from alphaquest import multicharts_export as desktop
    from alphaquest.multicharts_positions import snapshot_path
    from test_multicharts_positions import history
    from test_multicharts_reports import actual, source as retained
    from test_multicharts_workspace import workspace

    path = tmp_path / "Paper.wsp"
    path.write_bytes(workspace(account="Primary"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(desktop, "workspace_path", lambda: path)
    monkeypatch.setattr(desktop.refresh, "enabled", lambda p: p == path)
    chart = desktop.snapshot(path)[2][0].chart
    calls = []
    def read():
        calls.append("read")
        return retained(actual())
    def launch(digest):
        existing = "open" in calls
        calls.append("existing" if existing else "open")
        folder = tmp_path / "AlphaQuest" / "AuditWorkspaces" / digest
        assert chart.fingerprint.encode() in (folder / "AlphaQuest_Audit.wsp.disabled").read_bytes()
        return "existing" if existing else "opened 42"
    monkeypatch.setattr("alphaquest.multicharts_audit_api.read_local", read)
    monkeypatch.setattr(desktop.refresh, "open_workspace", launch)
    page.goto(portal["url"] + "/#trade-audit")
    playwright.expect(page.locator("#audit-desktop")).to_contain_text("Workspace launch blocked")
    assert not calls
    button = page.get_by_role("button", name="Import past 24 hours")
    button.click()
    status = page.locator("#audit-status")
    playwright.expect(status).to_contain_text("Waiting for OFB_RelStrength_Signal")
    playwright.expect(button).to_be_disabled()
    output = snapshot_path(chart)
    output.parent.mkdir(parents=True)
    output.write_text(history(chart.fingerprint), encoding="utf-8")
    playwright.expect(page.locator("#audit-performance")).to_contain_text("2 in-window executions")
    playwright.expect(page.locator("#audit-performance")).to_contain_text("could not verify Auto Trading for RelStrength")
    playwright.expect(button).to_be_enabled()
    assert calls == ["read", "open"]
    with page.expect_response("**/api/multicharts-audits/capture") as saved:
        page.get_by_role("button", name="Recalculate this window").click()
    assert saved.value.ok and saved.value.json()["end"] == "2026-12-08T00:00:00Z"
    assert calls == ["read", "open"]
    with page.expect_response("**/api/multicharts-audits/capture") as fresh:
        button.click()
    assert fresh.value.ok and calls == ["read", "open", "read", "existing"]
    assert not output.with_suffix(".aqtrades.refresh").exists()


def test_custom_dates_and_saved_window(page, portal, monkeypatch, tmp_path):
    from alphaquest import multicharts_export as desktop
    from alphaquest.multicharts_positions import snapshot_path
    from test_multicharts_workspace import workspace
    from test_multicharts_positions import history
    from test_multicharts_reports import source as retained, actual

    path = tmp_path / "Test.wsp"
    path.write_bytes(workspace(account="Primary"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(desktop, "workspace_path", lambda: path)
    chart = desktop.snapshot(path)[2][0].chart
    output = snapshot_path(chart)
    output.parent.mkdir(parents=True)
    output.write_bytes(history(chart.fingerprint).encode())
    calls = []

    def reader(start, end):
        calls.append((start, end))
        data = retained(actual())
        data.start, data.end, data.captured = start, end, end
        data.profiles[0].history_from["Primary"] = start
        return data

    monkeypatch.setattr("alphaquest.multicharts_audit_api.read_local", reader)
    page.goto(portal["url"] + "/#trade-audit")
    period = page.get_by_label("Audit range")
    playwright.expect(period).to_have_value("24h")
    period.select_option("custom")
    page.get_by_label("From (Eastern)").fill("2026-12-06")
    through = page.get_by_label("Through (Eastern)")
    through.fill("2026-12-05")
    button = page.get_by_role("button", name="Import date range")
    button.click()
    assert not through.evaluate("el => el.validity.valid") and not calls
    through.fill("2026-12-07")
    page.locator("#audit-configuration > summary").click()
    page.locator("#audit-effective").fill("2026-12-01T00:00")
    button.click()
    result = page.locator("#audit-performance")
    playwright.expect(result).to_contain_text("MultiCharts SDK positions")
    playwright.expect(result).to_contain_text("2 in-window executions")
    assert len(calls) == 1
    assert calls[0] == tuple(datetime(2026, 12, day, 5, tzinfo=timezone.utc) for day in (6, 8))
    saved = page.locator("#audit-history option:checked")
    playwright.expect(saved).to_contain_text("12/06/2026")
    playwright.expect(saved).to_contain_text("12/07/2026 ET")
    period.select_option("7d")
    playwright.expect(through).to_be_hidden()
    playwright.expect(page.get_by_role("button", name="Import past 7 days")).to_be_enabled()
    with page.expect_response("**/api/multicharts-audits/capture") as response:
        page.get_by_role("button", name="Recalculate this window").click()
    assert response.value.ok and "period" not in response.value.request.post_data_json
    playwright.expect(result).to_contain_text("2 in-window executions")
    assert len(calls) == 1
    page.set_viewport_size({"width": 390, "height": 840})
    assert result.locator("#audit-overview").evaluate("el => el.scrollWidth <= el.clientWidth")
    period.select_option("custom")
    assert page.locator("#audit-range").evaluate("el => el.scrollWidth <= el.clientWidth")
    page.get_by_label("From (Eastern)").fill("2026-11-01")
    through.fill("2026-11-01")
    button.click()
    playwright.expect(result).to_contain_text("Outside selected range")
    playwright.expect(result.locator(".audit-metrics")).to_contain_text("Unknown")
    assert calls[-1][1] - calls[-1][0] == timedelta(hours=25)


def test_automatic_position_history(page, portal, monkeypatch, tmp_path):
    import base64
    from zipfile import ZipFile
    from alphaquest import multicharts_export as desktop
    from alphaquest.multicharts_positions import snapshot_path
    from test_multicharts_workspace import workspace
    from test_multicharts_positions import history
    from test_multicharts_reports import source as retained, actual, workbook

    path = tmp_path / "Test.wsp"
    path.write_bytes(workspace(account="Primary"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(desktop, "workspace_path", lambda: path)
    monkeypatch.setattr(desktop, "export", lambda *a: pytest.fail("desktop automation"))
    monkeypatch.setattr("alphaquest.multicharts_audit_api.read_local", lambda: retained(actual()))
    chart = desktop.snapshot(path)[2][0].chart
    page.goto(portal["url"] + "/#trade-audit")
    playwright.expect(page.locator("#audit-desktop")).to_contain_text("0 of 1")
    page.locator("#audit-setup > summary").click()
    with page.expect_download() as setup:
        page.locator("#audit-bundle").click()
    with ZipFile(setup.value.path()) as package:
        assert "AQExpectedTrades.cs" in package.namelist()
        assert chart.fingerprint.encode() in package.read("AlphaQuest_Audit.wsp.disabled")
    page.locator("#audit-configuration > summary").click()
    page.locator("#audit-effective").fill("2026-12-01T00:00")
    page.get_by_role("button", name="Import past 24 hours").click()
    panel = page.locator("#audit-performance")
    playwright.expect(panel).to_contain_text("SDK snapshot missing")
    playwright.expect(panel.locator(".audit-metrics")).to_contain_text("Unknown")
    playwright.expect(panel.locator("#audit-overview")).to_contain_text("History unavailable")
    original = page.locator("#audit-history").input_value()
    output = snapshot_path(chart)
    output.parent.mkdir(parents=True)
    output.write_bytes(history(chart.fingerprint).encode())
    monkeypatch.setattr("alphaquest.multicharts_audit_api.read_local", lambda: pytest.fail("new capture"))
    page.get_by_role("button", name="Recalculate this window").click()
    playwright.expect(panel).to_contain_text("MultiCharts SDK positions")
    playwright.expect(panel).to_contain_text("Matched")
    playwright.expect(page.locator("#audit-desktop")).to_contain_text("0 of 1")
    playwright.expect(page.locator("#audit-health")).to_contain_text("Stale")
    assert panel.locator("#audit-overview tbody td").all_text_contents()[1:3] == ["1", "1"]
    panel.get_by_role("button", name="Inspect OFB_RelStrength_Signal on Primary").click()
    assert panel.locator("#audit-executions tbody tr").filter(has_text="RS.L").locator("td").all_text_contents()[3:6] == ["2", "2", "2"]
    panel.get_by_role("button", name="All charts", exact=True).click()
    panel.get_by_text("Report coverage and source evidence").click()
    assert not panel.get_by_text("Download Excel workbook").count()
    panel.get_by_label("Check saved SDK history against Excel").set_input_files(
        dict(name="check.xlsx", mimeType="application/octet-stream", buffer=base64.b64decode(workbook().xlsx)))
    playwright.expect(panel).to_contain_text("2 identical · 0 SDK only · 0 Excel only")
    with page.expect_download() as download:
        page.get_by_role("link", name="Download report and source evidence").click()
    saved = json.loads(download.value.path().read_bytes())
    assert saved["evidence"]["performance"]["books"][0]["positions"] == history(chart.fingerprint)
    output.write_text(history(chart.fingerprint).replace("NumContracts\t2", "NumContracts\t4"))
    page.get_by_role("button", name="Check charts").click()
    playwright.expect(page.locator("#audit-health")).to_contain_text("NumContracts · expected 2 · observed 4")
    playwright.expect(panel.locator("#audit-overview")).to_contain_text("RelStrength")
    page.locator("#audit-history").select_option(original)
    playwright.expect(panel).to_contain_text("SDK snapshot missing")


def test_desktop_timeline_and_manual_close(page, portal, monkeypatch, tmp_path):
    from alphaquest import multicharts_export as desktop
    from alphaquest.multicharts_context import desktop_history
    from alphaquest.multicharts_positions import snapshot_path
    from test_multicharts_context import CENTRAL, flatten
    from test_multicharts_reports import actual, source as retained
    from test_multicharts_positions import history
    from test_multicharts_workspace import workspace

    path = tmp_path / "Test.wsp"
    path.write_bytes(workspace(account="Primary"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(desktop, "workspace_path", lambda: path)
    chart = desktop.snapshot(path)[2][0].chart
    output = snapshot_path(chart)
    output.parent.mkdir(parents=True)
    output.write_bytes(history(chart.fingerprint).encode())
    folder = tmp_path / "17/Logs"
    (folder / "TradingServer").mkdir(parents=True)
    (folder / "MultiCharts64").mkdir()
    (folder / "TradingServer/ATOrderController_AB_42_Trace.txt").write_text(
        'A0-2844-07.12.2026/05:40:00.000 87;101;{{"MNQZ6";"CME"};"1 Minute"};100;5\n'
        '00-2844-07.12.2026/05:59:00.100 [id=101] ON ORDER ACCEPTED : IntID=8 B_ID=17 FEB_ID=-1\n'
        '00-2844-07.12.2026/06:03:00.000 [id=101] CActionManager::Stop(true)\n')
    (folder / "MultiCharts64/ATCenterProxy_AB_42_Trace.txt").write_text(
        "00-2CCC-07.12.2026/05:33:22.031 CProfile::_flush_new_state old=Sym=MESH7PaperMES0CME46465; Acc=Primary; "
        "new=Sym=MNQZ6PaperMNQ0CME46465; Acc=Primary; this=0xAA\n")
    monkeypatch.setattr("alphaquest.multicharts_audit_api.desktop_history",
                        lambda c, books: desktop_history(c, books, tmp_path, CENTRAL))
    monkeypatch.setattr("alphaquest.multicharts_audit_api.read_local", lambda: retained(
        actual(generated="2026-12-07T11:59:00.100Z", final="2026-12-07T11:59:00.200Z"),
        flatten(quantity=2, filled=2)))
    page.goto(portal["url"] + "/#trade-audit")
    page.get_by_role("button", name="Import past 24 hours").click()
    panel = page.locator("#audit-performance")
    panel.get_by_text("Desktop history", exact=False).first.click()
    playwright.expect(panel).to_contain_text("1 of 1 automation sessions linked")
    playwright.expect(panel.get_by_text("MESH7", exact=True)).to_be_visible()
    panel.get_by_role("button", name="Show all executions").click()
    panel.locator("#audit-executions tr").filter(has_text="RS.L").locator("summary").first.click()
    playwright.expect(panel.get_by_text("Automation · Active", exact=False)).to_be_visible()
    playwright.expect(panel.get_by_text("Next-bar open", exact=False)).to_contain_text("06:59:00 EST")
    page.get_by_text("1 possible entry", exact=False).click()
    playwright.expect(page.get_by_text("#17 · OFB_RelStrength_Signal · RS.L × 2", exact=False)).to_be_visible()
    with page.expect_download() as download:
        page.get_by_role("link", name="Download report and source evidence").click()
    saved = json.loads(download.value.path().read_bytes())
    assert saved["evidence"]["performance"]["desktop"]["sessions"][0]["order_id"] == 17
    assert saved["report"]["rows"][-1]["possible_entries"][0]["order_id"] == 17


def test_historical_excel_audit(page, portal, monkeypatch, tmp_path):
    import base64
    from test_multicharts_workspace import workspace
    from test_multicharts_reports import source as retained, actual, workbook
    path = tmp_path / "Test.wsp"
    path.write_bytes(workspace(account="Primary"))
    monkeypatch.setattr("alphaquest.multicharts_export.desktop_enabled", lambda: True)  # mock exporter only
    monkeypatch.setenv("ALPHAQUEST_MC_AUDIT_WORKSPACE", str(path))
    monkeypatch.setattr("alphaquest.multicharts_audit_api.read_local", lambda: retained(actual(state="Rejected", filled=0)))
    book = workbook()
    monkeypatch.setattr("alphaquest.multicharts_export.export", lambda item, end: book.xlsx)
    page.goto(portal["url"] + "/#trade-audit")
    page.locator("#audit-configuration > summary").click()
    playwright.expect(page.locator("#audit-charts")).to_contain_text("Primary")
    page.locator("#audit-effective").fill("2026-12-01T00:00")
    page.get_by_role("button", name="Import past 24 hours").click()
    result = page.locator("#audit-performance")
    playwright.expect(result).to_contain_text("Rejected order")
    playwright.expect(page.locator("#audit-charts")).to_contain_text("Saved configuration versions (1)")
    playwright.expect(result).to_contain_text("Execution model difference")
    playwright.expect(result.locator("#audit-overview")).to_contain_text("Rejected order")
    assert result.locator("#audit-executions tbody tr").first.locator("td").all_text_contents()[3:6] == ["2", "2", "0"]
    page.get_by_label("Comparison status").select_option("Discrepancy")
    playwright.expect(result.locator("#audit-executions tbody tr")).to_have_count(1)
    result.get_by_text("Report coverage and source evidence").click()
    with page.expect_download() as download:
        result.get_by_role("link", name="Download Excel workbook").click()
    assert download.value.path().read_bytes() == base64.b64decode(book.xlsx)
    with page.expect_download() as download:
        page.get_by_role("link", name="Download report and source evidence").click()
    saved = json.loads(download.value.path().read_bytes())
    key = saved["report"]["id"]
    page.get_by_text("Import a file or check expected executions").click()
    page.locator("#audit-chart").select_option("0")
    page.locator("#audit-effective").fill("2026-12-01T00:00")
    page.locator("#audit-workbook").set_input_files(dict(name="audit.xlsx", mimeType="application/octet-stream",
                                                       buffer=base64.b64decode(book.xlsx)))
    page.get_by_role("button", name="Recalculate this window").click()
    playwright.expect(result).to_contain_text("Uploaded backtest")
    page.locator("#audit-history").select_option(key)
    playwright.expect(result).to_contain_text("Saved MultiCharts workspace")
    playwright.expect(result).to_contain_text("Rejected order")


@pytest.mark.skipif(os.name != "nt", reason="Windows CLR chart doubles")
def test_live_relative_strength_without_mirroring(page, portal, tmp_path, monkeypatch):
    # Exercise actual CalcBar and MirrorSend. The isolated account deliberately retains no order.
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    program = tmp_path / "DecisionCheck.exe"
    shared = [f"multicharts/AQOrderMirror{name}.cs" for name in
              ["Core", "Journal", "Attribution", "Binary", "History", "Pump", "Host"]]
    sources = [*shared, "multicharts/AQSignalAudit.cs", "multicharts/AQMultiAccountRouting.cs",
                    "tests/multicharts_orb_validation/HostDoubles.cs", "tests/multicharts_account_routing/TradingDoubles.cs",
                    "tests/multicharts_relative_strength/Program.cs",
                    "multicharts/signals/relative_strength/OFB_RelStrength_Signal.cs"]
    subprocess.run([str(compiler), "/nologo", "/define:AQ_ROUTING_TEST,AQ_AUDIT_TEST",
                    "/r:System.Runtime.Serialization.dll", "/r:System.IO.Compression.dll", "/r:System.Drawing.dll",
                    "/out:" + str(program), *map(Path, sources)], check=True)
    subprocess.run([str(program)], env={**os.environ, "AQ_TEST_AUDIT_DIR": str(tmp_path)}, check=True, timeout=12)
    end = datetime.now(timezone.utc) + timedelta(seconds=1)
    start = end - timedelta(days=1)
    data = capture()
    data.update(start=start, end=end, captured=end, profiles=[dict(name="Paper Trader", accounts=["SIM 001"],
                connection="Connected", history_from={"SIM 001": start})])
    source = Capture.model_validate(data)
    source.signal_log = read_decisions(source, tmp_path)
    assert [e.name for e in source.signal_log.events if e.action == "order"] == ["RS.L"]
    monkeypatch.setattr("alphaquest.multicharts_audit_api.read_local", lambda: source)
    page.goto(portal["url"] + "/#trade-audit")
    page.get_by_role("button", name="Import past 24 hours").click()
    result = page.locator("#audit-automatic tbody tr")
    playwright.expect(result).to_have_count(1)
    playwright.expect(result).to_contain_text("RS.L")
    playwright.expect(result).to_contain_text("Missing submission")
    assert result.locator("td").all_text_contents()[4:8] == ["2", "2", "0", "0"]
    with page.expect_download() as download:
        page.get_by_role("link", name="Download report and source evidence").click()
    saved = json.loads(download.value.path().read_text(encoding="utf-8"))
    assert saved["report"]["automatic"]["coverage"]
    response = page.request.post(portal["url"] + "/api/multicharts-audits/import", data=saved["evidence"])
    assert response.json() == saved["report"]


def test_automatic_findings_and_coverage_through_portal(page, portal, monkeypatch):
    stop = {**ENTRY, "kind":"Stop", "stop":110, "name":"SL", "side":"Sell", "role":"Exit", "position":2}
    decisions = events([ENTRY], [ENTRY], [stop], [{**ENTRY, "logical":"chart/1/long"}], [])
    facts = dict(allocated_fill=2, ticket_filled=1, leader_filled=2, allocation="CopyLeader 1/1")
    def actual(minute, **terms):
        at = CLOCK + timedelta(minutes=minute)
        return order(id=20 + minute, generated=at, final=at + timedelta(seconds=2), **terms)
    data = source(decisions, actual(0, state="Rejected", filled=0, price=None),
                  actual(1, state="Cancelled", filled=1),
                  actual(2, name="SL", role="Exit", side="Sell", kind="Stop", stop=110,
                         state="Cancelled", filled=0, price=None, oco="pair"),
                  actual(3, bindings=[binding(role="leader", **facts)]),
                  actual(4, account="Follower", manual=True, quantity=1, filled=1, bindings=[binding(**facts)]))
    monkeypatch.setattr("alphaquest.multicharts_audit_api.read_local", lambda: data)
    page.goto(portal["url"] + "/#trade-audit")
    page.get_by_role("button", name="Import past 24 hours").click()
    panel = page.locator("#audit-automatic")
    for label in ["Rejected order", "Partial fill", "Resting order cancelled", "Follower shortfall"]:
        panel.get_by_label("Signal finding").select_option(label)
        playwright.expect(panel.locator("tbody tr")).to_have_count(1)
        playwright.expect(panel.locator("tbody tr")).to_contain_text(label)
    panel.get_by_label("Signal account").select_option("Paper / Follower")
    assert panel.locator("tbody tr td").all_text_contents()[5:8] == ["2", "1", "1"]
    panel.locator("summary").click()
    playwright.expect(panel).to_contain_text("Chart offline or unobserved")


def test_resting_entry_filled_after_window_start(page, portal):
    from test_multicharts_audit_review import twin_resting_fill
    data, performance = twin_resting_fill()
    response = page.request.post(portal["url"] + "/api/multicharts-audits/import", data=dict(
        capture=data.model_dump(mode="json"), performance=performance.model_dump(mode="json")))
    assert response.ok, response.text()
    report = response.json()
    assert report["filled_orders"] == 2 and report["version"].endswith("-fill-time-v1")
    page.goto(portal["url"] + "/#trade-audit")
    page.locator("#audit-history").select_option(report["id"])
    overview = page.locator("#audit-overview")
    for column in ("Expected entries", "Filled entries"):
        playwright.expect(overview.locator(f'td[data-label="{column}"]')).to_have_text("1")
    playwright.expect(overview).to_contain_text("1 submitted before the window and filled within it")
    panel = page.locator("#audit-report")
    playwright.expect(panel).to_contain_text("2 filled orders within the window")
    panel.get_by_label("Order population").select_option("In-window fill")
    playwright.expect(panel).to_contain_text("2 of 2 reviewed orders")


def test_pnl_sums_complete_matches_by_chart_and_trade(page, portal):
    from test_multicharts_audit_review import twin_resting_fill
    from test_multicharts_reports import ENTRY, actual, workbook

    data, performance = twin_resting_fill()
    for entry in data.rows[:2]:
        entry.price = 119.75
    data.rows[2].price = 114.50
    # Same trade number on a second chart, one long entry and two one-contract exits.
    performance.books.append(workbook(
        ENTRY, ["", 2, "ExitLong", "Profit Target", "2026-12-07T06:10", 121, 1],
        ["", 3, "ExitLong", "Stop Loss", "2026-12-07T06:20", 123, 1],
        [2, 4, "EntryLong", "RS.L", "2026-12-07T06:30", 124, 2], opened=1, instance="second"))
    legs = [actual(id=20, price=120.25),
            actual(id=21, name="Profit Target", role="Exit", side="Sell", kind="Limit", limit=121,
                   filled=1, quantity=1, price=121.5, generated="2026-12-07T12:01Z", final="2026-12-07T12:10Z"),
            actual(id=22, name="Stop Loss", role="Exit", side="Sell", kind="Stop", stop=123,
                   filled=1, quantity=1, price=122.75, generated="2026-12-07T12:11Z", final="2026-12-07T12:20Z"),
            actual(id=23, price=125, generated="2026-12-07T12:29Z", final="2026-12-07T12:29:01Z")]
    data.rows.extend(Order.model_validate(leg) for leg in legs)
    page.goto(portal["url"] + "/#trade-audit")

    def load():
        response = page.request.post(portal["url"] + "/api/multicharts-audits/import", data=dict(
            capture=data.model_dump(mode="json"), performance=performance.model_dump(mode="json")))
        assert response.ok, response.text()
        page.reload()
        page.locator("#audit-history").select_option(response.json()["id"])

    load()
    pnl = page.locator("#audit-pnl")
    totals = pnl.locator(".audit-metrics strong")
    playwright.expect(totals).to_have_text(["$18.00", "$18.00", "$0.00", "-$1.50", "+$1.50"])
    playwright.expect(pnl).to_contain_text("1 execution row excluded")
    pnl.locator("summary").click()
    playwright.expect(pnl.locator("table")).to_have_count(2)
    for table in pnl.locator("table").all():
        playwright.expect(table.locator("tbody tr")).to_have_count(2)
        assert table.locator("tbody tr").first.locator("td").all_text_contents()[2:] == [
            "$10.00", "$10.50", "+$0.50", "-$0.50", "+$1.00"]
        assert table.locator("tbody tr").last.locator("td").all_text_contents()[2:] == [
            "$8.00", "$7.50", "-$0.50", "-$1.00", "+$0.50"]
    data.rows[2].price = None
    load()
    playwright.expect(totals).to_have_text(["$8.00", "$7.50", "-$0.50", "-$1.00", "+$0.50"])
    performance.books[1].chart.point_value = None
    load()
    playwright.expect(pnl).to_contain_text("No complete matched trades")


def test_import_review_download_and_reopen(page, portal):
    page.goto(portal["url"])
    page.get_by_role("link", name="Trade audit", exact=True).click()
    page.get_by_text("Import a file or check expected executions").click()
    # The US Eastern clock turns back between submission and completion.
    submitted = "2026-11-01T05:59:59Z"
    data = capture(order(generated=submitted, final="2026-11-01T06:00:04Z", oco="group-1"),
                   order(id=19, role="Exit", kind="Stop", state="Cancelled", filled=0, price=None,
                         generated=submitted, final="2026-11-01T06:00:05Z", oco="group-1"),
                   order(account="Follower", manual=True, name="", declaration=None,
                         generated=submitted, final=None, state="PartiallyFilled", filled=1))
    data.update(start="2026-11-01T00:00:00Z", end="2026-11-02T00:00:00Z", captured="2026-11-02T00:00:03Z")
    page.locator("#audit-file").set_input_files(dict(name="test.json", mimeType="application/json",
                                                     buffer=json.dumps(data).encode()))
    page.get_by_role("button", name="Import saved capture").click()
    panel = page.locator("#audit-report")
    playwright.expect(panel).to_contain_text("1 matched")
    playwright.expect(panel).to_contain_text("Missing expected orders unknown (no execution plan)")
    playwright.expect(panel).to_contain_text("Follower coverage unknown (no linked route)")
    playwright.expect(panel.get_by_role("columnheader", name="Submitted / completed (Eastern)")).to_be_visible()
    timestamps = panel.locator("tbody tr").filter(has_text="Primary").locator("td").nth(2)
    playwright.expect(timestamps.locator("strong")).to_have_text("11/01/2026, 01:59:59 EDT")
    playwright.expect(timestamps.locator("div")).to_have_text("11/01/2026, 01:00:04 EST")
    playwright.expect(panel).to_contain_text("No exact issued-signal link")
    primary = panel.locator("tbody tr").filter(has_text="Primary").first
    primary.get_by_text("Order evidence", exact=True).click()
    playwright.expect(primary).to_contain_text("Named signal declaration")
    primary.get_by_text("Trade timeline", exact=True).click()
    playwright.expect(primary).to_contain_text("Native OCO group group-1")
    playwright.expect(primary).to_contain_text("Cancelled")
    panel.get_by_label("Show orders").select_option("Needs review")
    playwright.expect(panel.locator("tbody tr")).to_have_count(1)
    playwright.expect(panel.locator("tbody tr td").nth(2).locator("div")).to_have_text("Open")
    panel.get_by_label("Profile / account").select_option("Paper / Follower")
    panel.get_by_text("Investigation · Open", exact=True).click()
    panel.get_by_label("Review state").select_option("Investigated")
    panel.get_by_label("Investigation note").fill("Confirmed with account statement.")
    panel.get_by_label("Evidence reference (optional)").fill("Statement row 12")
    panel.get_by_role("button", name="Save investigation").click()
    playwright.expect(panel.get_by_text("Investigation · Investigated", exact=True)).to_be_visible()
    key = page.locator("#audit-history").input_value()
    with page.expect_download():
        panel.get_by_role("link", name="Download report and source evidence").click()
    page.reload()
    page.locator("#audit-history").select_option(key)
    playwright.expect(panel.locator("tbody tr")).to_have_count(2)
    panel.get_by_label("Investigation", exact=True).select_option("Investigated")
    playwright.expect(panel.locator("tbody tr")).to_have_count(1)
    panel.get_by_text("Investigation · Investigated", exact=True).click()
    playwright.expect(panel).to_contain_text("Confirmed with account statement. · Statement row 12")
    playwright.expect(panel).to_contain_text("Needs review")


def test_sync_after_reload_and_historical_attribution(page, portal, tmp_path, monkeypatch):
    from threading import Event
    from test_multicharts_sync import sized, two_entries
    path = tmp_path/"Test.wsp"
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setenv("ALPHAQUEST_MC_AUDIT_WORKSPACE", str(path))
    release = Event()
    calls = []

    def reader():
        calls.append(1)
        assert release.wait(20)
        return two_entries()

    monkeypatch.setattr("alphaquest.multicharts_audit_api.read_local", reader)
    sized(path, 1)
    page.goto(portal["url"] + "/#trade-audit")
    button = page.locator("#audit-capture")
    panel = page.locator("#audit-performance")
    button.click()
    try:
        playwright.expect(page.locator("#audit-status")).to_contain_text("Audit running")
        page.reload()
        playwright.expect(page.locator("#audit-status")).to_contain_text("Reading retained")
        playwright.expect(button).to_be_disabled()
    finally:
        release.set()
    playwright.expect(panel).to_contain_text("Added")
    playwright.expect(button).to_be_enabled()
    assert len(calls) == 1
    original = page.locator("#audit-history").input_value()
    for qty, field, when in [(1, "Added", "06T18"), (3, "Quantity", "07T09"), (0, "Removed", "07T14")]:
        if qty != 1:
            sized(path, qty)
            with page.expect_response("**/multicharts-audits/capture"):
                button.click()
        playwright.expect(panel).to_contain_text(field)
        page.get_by_role("button", name="Review unconfirmed times (1)").click()
        versions = page.locator("#audit-charts > details").last
        row = versions.locator("details").first
        row.get_by_label("Effective time (Eastern)").fill("2026-12-"+when+":00")
        row.get_by_role("button", name="Confirm time").click()
        playwright.expect(page.locator("#audit-status")).to_contain_text("Time recorded")
    # The original instance is gone and its local one-contract file has expired.
    for file in tmp_path.rglob("*.aqtrades"):
        if "NumContracts\t1\n" in file.read_text():
            file.unlink()
    page.locator("#audit-history").select_option(original)
    playwright.expect(panel).to_contain_text("Added")
    with page.expect_response("**/multicharts-audits/capture") as saved:
        page.get_by_role("button", name="Recalculate this window").click()
    rows = saved.value.json()["performance"]["rows"]
    assert [(r["expected"], r["finding"]) for r in rows if r["role"] == "Entry"] == [
        (1, "Matched"), (3, "Matched")]
    playwright.expect(panel.locator("#audit-overview tbody tr")).to_have_count(2)
    assert len(calls) == 3
    panel.get_by_text("Report coverage and source evidence").click()
    playwright.expect(panel.get_by_text("History from a saved audit. No new calculation.")).to_be_visible()
    with page.expect_download() as archived:
        panel.get_by_role("link", name="Download source audit " + original[:12]).click()
    assert json.loads(archived.value.path().read_bytes())["report"]["id"] == original
    with page.expect_download() as download:
        page.get_by_role("link", name="Download report and source evidence").click()
    evidence = json.loads(download.value.path().read_bytes())["evidence"]
    assert [book["chart"]["inputs"]["NumContracts"] for book in evidence["performance"]["books"]] == ["1","3"]
    assert not list((tmp_path/"AlphaQuest").rglob("*.wsp"))


def test_zero_trades_and_automation_gap(page, portal, tmp_path, monkeypatch):
    from test_multicharts_sync import sized
    from test_multicharts_reports import source as retained
    path = tmp_path/"Test.wsp"
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setenv("ALPHAQUEST_MC_AUDIT_WORKSPACE", str(path))
    monkeypatch.setattr("alphaquest.multicharts_audit_api.read_local", retained)
    sized(path, 1)
    file = next(tmp_path.rglob("*.aqtrades"))
    file.write_text(file.read_text().split("Entry\t")[0].replace("\t1\t0\tATOff", "\t0\t0\tATOff") + "End\t0\n")
    page.goto(portal["url"] + "/#trade-audit")
    page.locator("#audit-configuration > summary").click()
    page.locator("#audit-effective").fill("2026-12-01T00:00")
    page.locator("#audit-capture").click()
    panel = page.locator("#audit-performance")
    playwright.expect(panel).to_contain_text("Incomplete audit")
    overview = page.locator("#audit-overview")
    playwright.expect(overview).to_contain_text("No trades expected")
    playwright.expect(overview).to_contain_text("Automation unverified")
    file.write_text("Error\tData2 unavailable\n")
    panel.get_by_role("button", name="Recalculate this window").click()
    playwright.expect(overview).to_contain_text("History unavailable")
    playwright.expect(overview).not_to_contain_text("No trades expected")
    playwright.expect(panel).to_contain_text("Data2 unavailable")
