"""Chrome, isolated synthetic archive, ordinary Trade audit controls and worker."""
from datetime import timedelta

import pytest

from alphaquest.multicharts_audit import Binding
from alphaquest.multicharts_context import DesktopHistory
from test_backtests_browser import browser, page, playwright, portal
from test_multicharts_audit import binding
from test_multicharts_replay_api import api, desktop, fixture, bind, source, capture, linked
from test_multicharts_sync import sized


def launch(page, portal, root, monkeypatch, qty=2):
    fixture(root, monkeypatch, qty)
    for owner, key in [(desktop, "export"), (desktop.refresh, "open_workspace"),
                       (desktop.refresh, "ensure_history"), (desktop.refresh, "prepare")]:
        monkeypatch.setattr(owner, key, lambda *a, **kw: pytest.fail("Unexpected desktop operation"))
    page.goto(portal["url"] + "/#trade-audit")
    playwright.expect(page.locator("#audit-readiness")).to_contain_text("1 with minute sources configured")
    page.locator("#audit-configuration > summary").click()
    page.locator("#audit-effective").fill("2026-11-01T12:00")
    page.locator("#audit-configuration > summary").click()


def run(page, retry=False):
    with page.expect_response("**/multicharts-audits/capture") as saved:
        if retry:
            page.get_by_role("button", name="Recalculate this window").click()
        else:
            page.get_by_role("button", name="Import past 24 hours").click()
    assert saved.value.ok, saved.value.text()
    playwright.expect(page.locator("#audit-capture")).to_be_enabled()
    return saved.value.json()


def test_quotemanager_import_and_retry(page, portal, tmp_path, monkeypatch):
    from test_multicharts_quotemanager import binding as bind_export, without_minute
    _, data, calls, _ = bind_export(tmp_path, monkeypatch)
    page.goto(portal["url"] + "/#trade-audit")
    playwright.expect(page.locator("#audit-desktop")).to_contain_text("QuoteManager configured")
    page.locator("#audit-configuration > summary").click()
    page.locator("#audit-effective").fill("2026-11-01T12:00")
    page.locator("#audit-configuration > summary").click()
    assert not calls
    report = run(page)
    panel = page.locator("#audit-performance")
    playwright.expect(panel).to_contain_text("QuoteManager · exported")
    playwright.expect(panel).to_contain_text("Minute data covers each replay interval")
    playwright.expect(panel).to_contain_text("independently reviewed historical comparison")
    assert report["performance"]["expected"] == 2 and calls == [1]
    original = data["MESZ6"]
    data["MESZ6"] = without_minute(original, b"12/7/2026,22:00:00")
    skipped = run(page, True)
    assert not skipped["performance"]["complete"] and skipped["performance"]["expected"] == 2
    assert skipped["performance"]["totals"] == {"Needs review": 2}
    metrics = panel.locator(".audit-metrics")
    playwright.expect(metrics.locator('[data-finding="Matched"] strong')).to_have_text("2")
    playwright.expect(metrics.locator('[data-finding="Matched"]')).to_contain_text("Matched (provisional)")
    playwright.expect(metrics.locator('[data-finding="Needs review"] strong')).to_have_text("0")
    pnl = panel.locator("#audit-pnl")
    playwright.expect(pnl).to_contain_text("1 matched trade · 1 provisional")
    playwright.expect(pnl.locator(".audit-metrics strong")).to_have_text(
        ["$80.00", "$80.00", "$0.00", "$0.00", "$0.00"])
    playwright.expect(panel).to_contain_text("Incomplete audit")
    playwright.expect(panel.locator("#audit-executions summary")).to_have_text(
        ["Matched (provisional) · Replay unqualified"] * 2)
    playwright.expect(panel).to_contain_text("Provisional replay skips missing 4:00 PM Central closes")
    playwright.expect(panel).to_contain_text("MESZ6 · 2026-12-07")
    playwright.expect(panel).not_to_contain_text("Minute data covers each replay interval")
    playwright.expect(page.locator("#audit-overview")).to_contain_text("Replay · provisional")
    data["MESZ6"] = original.rsplit(b"\n", 2)[0] + b"\n"
    partial = run(page, True)
    assert not partial["performance"]["complete"] and partial["performance"]["expected"] == 2
    playwright.expect(panel).to_contain_text("Partial replay")
    playwright.expect(panel).not_to_contain_text("Minute data covers each replay interval")
    playwright.expect(panel).to_contain_text("MESZ6 · 1 missing minute")
    playwright.expect(panel).to_contain_text("Expected (partial)")
    playwright.expect(page.locator("#audit-overview")).to_contain_text("Replayed through")
    entries = page.locator('#audit-overview td[data-label="Expected entries"]')
    expected = panel.locator('.audit-metrics [data-finding="Expected"] strong')
    playwright.expect(entries).to_have_text("1 (partial)")
    # End coverage before the synthetic breakout, keeping the original audit window.
    data["MESZ6"] = data["MESZ6"].split(b"12/7/2026,15:00:00,")[0]
    empty = run(page, True)
    assert not empty["performance"]["complete"] and empty["performance"]["expected"] == 0
    playwright.expect(panel).to_contain_text("Incomplete audit")
    playwright.expect(entries).to_have_text("0 (partial)")
    playwright.expect(expected).to_have_text("0")
    data.pop("MESZ6")
    retry = run(page, True)
    assert retry["id"] != report["id"] and calls == [1, 2, 3, 4, 5]
    playwright.expect(panel).to_contain_text("QuoteManager · failed")
    playwright.expect(panel).not_to_contain_text("Minute data covers each replay interval")
    playwright.expect(entries).to_have_text("Unknown")
    playwright.expect(expected).to_have_text("Unknown")
    page.locator("#audit-history").select_option(empty["id"])
    playwright.expect(entries).to_have_text("0 (partial)")
    page.locator("#audit-history").select_option(skipped["id"])
    playwright.expect(panel).to_contain_text("MESZ6 · 2026-12-07")
    playwright.expect(entries).to_have_text("1 (partial)")
    playwright.expect(metrics.locator('[data-finding="Matched"] strong')).to_have_text("2")
    page.locator("#audit-history").select_option(report["id"])
    playwright.expect(panel).to_contain_text("QuoteManager · exported")
    playwright.expect(entries).to_have_text("1")
    playwright.expect(panel).not_to_contain_text("Provisional replay skips")
    assert calls == [1, 2, 3, 4, 5]


def test_provisional_match_and_unresolved_quantity_have_separate_filters(page, portal, tmp_path, monkeypatch):
    data = capture()
    data.rows[1].filled = data.rows[1].quantity = 1
    monkeypatch.setattr(api, "read_local", lambda: data)
    monkeypatch.setattr(api, "desktop_history", linked)
    launch(page, portal, tmp_path, monkeypatch)
    result = run(page)["performance"]
    assert [r["provisional"] for r in result["rows"]] == ["Matched", "Wrong quantity"]
    panel = page.locator("#audit-performance")
    playwright.expect(panel.locator("#audit-pnl")).to_contain_text("No complete matched trades")
    for status in ("Matched", "Needs review"):
        playwright.expect(panel.locator(f'.audit-metrics [data-finding="{status}"] strong')).to_have_text("1")
    rows = panel.locator("#audit-executions tbody tr")
    playwright.expect(rows).to_have_count(1)
    playwright.expect(rows).to_contain_text("Profit Target")
    field = panel.get_by_label("Comparison status")
    field.select_option("Matched")
    playwright.expect(rows).to_have_count(1)
    playwright.expect(rows).to_contain_text("Matched (provisional)")
    field.select_option("Needs review")
    playwright.expect(rows).to_have_count(1)
    rows.locator("summary").click()
    playwright.expect(rows).to_contain_text("Wrong quantity")


def test_independent_daily(page, portal, tmp_path, monkeypatch):
    data = capture()
    data.rows[0].price = 20100.25
    data.rows[1].price = data.rows[1].limit = 20120.25
    data.rows[1].declaration = None
    monkeypatch.setattr(api, "read_local", lambda: data)
    monkeypatch.setattr(api, "desktop_history", linked)
    launch(page, portal, tmp_path, monkeypatch)
    panel = page.locator("#audit-performance")
    first = run(page)
    assert "native_protection" not in first["rows"][1]
    playwright.expect(panel).to_contain_text("Replay · unqualified strategy")
    bind(tmp_path, first["performance"]["coverage"][0])
    good = run(page, True)
    assert good["performance"]["complete"]
    playwright.expect(panel.locator('.audit-metrics [data-finding="Matched"]')).not_to_contain_text("provisional")
    assert good["rows"][1]["native_protection"]["limit"] == 20120.25
    playwright.expect(panel.locator("#audit-pnl .audit-metrics strong")).to_have_text(
        ["$80.00", "$80.00", "$0.00", "-$1.00", "+$1.00"])
    orders = page.locator("#audit-report")
    playwright.expect(orders).to_contain_text("Native protection checks · 1 of 1 matched")
    target = orders.locator("tr").filter(has_text="Native protection").filter(has_text="Profit Target")
    target.get_by_text("Order evidence", exact=True).click()
    playwright.expect(target).to_contain_text("Qualified replay distance · entry #17")
    playwright.expect(panel).to_contain_text("Replay · qualified")
    playwright.expect(panel).not_to_contain_text("independently reviewed historical comparison")
    playwright.expect(page.locator("#audit-overview")).to_contain_text("Matched")
    data = source()
    run(page)
    playwright.expect(panel).to_contain_text("Missing execution")
    data = capture(1)
    run(page)
    playwright.expect(panel).to_contain_text("Wrong quantity")
    data = capture()
    data.rows[0].bindings = [Binding.model_validate(binding(instance="unique", signal="RS.L",
        role="leader", ticket_filled=0, allocated_fill=2, allocation="synthetic", leader_filled=2))]
    run(page)
    playwright.expect(panel).to_contain_text("Follower shortfall")
    data = source()
    data.start += timedelta(hours=16)
    monkeypatch.setattr(api, "desktop_history", lambda *a: DesktopHistory())
    run(page)
    playwright.expect(panel).to_contain_text("No trades expected")
    playwright.expect(panel).to_contain_text("Automation unverified")
    page.locator("#audit-history").select_option(good["id"])
    playwright.expect(panel).to_contain_text("Chart coverage available")
    (tmp_path/"MNQZ6.csv").write_text("stale")
    updated = run(page, True)
    assert updated["id"] != good["id"] and updated["end"] == good["end"]
    playwright.expect(panel).to_contain_text("insufficient market data")
    assert not list(tmp_path.rglob("AlphaQuest_Audit*"))


def test_resize_then_remove(page, portal, tmp_path, monkeypatch):
    monkeypatch.setattr(api, "read_local", lambda: capture(3))
    launch(page, portal, tmp_path, monkeypatch, 1)
    run(page)
    for qty, when in [(3,"09:00"), (0,"14:00")]:
        if qty:
            fixture(tmp_path, monkeypatch, qty, False)
        else:
            sized(tmp_path/"Test.wsp", 0)
        run(page)
        page.get_by_role("button", name="Review unconfirmed times (1)").click()
        row = page.locator("#audit-charts [data-unconfirmed]").first
        row.get_by_label("Effective time (Eastern)").fill("2026-12-07T"+when)
        row.get_by_role("button", name="Confirm time").click()
        playwright.expect(page.locator("#audit-status")).to_contain_text("Time recorded")
    result = run(page, True)["performance"]
    assert [r["expected"] for r in result["rows"]] == [3,3]
    assert [c["chart"]["inputs"]["NumContracts"] for c in result["coverage"]] == ["1","3"]
    assert all(c["replay"]["market"]["minutes"] for c in result["coverage"])
    playwright.expect(page.locator("#audit-overview tbody tr")).to_have_count(2)
