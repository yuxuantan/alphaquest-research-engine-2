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
    from test_multicharts_quotemanager import binding as bind_export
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
    assert report["performance"]["expected"] == 2 and calls == [1]
    data.pop("MESZ6")
    retry = run(page, True)
    assert retry["id"] != report["id"] and calls == [1, 2]
    playwright.expect(panel).to_contain_text("QuoteManager · failed")
    page.locator("#audit-history").select_option(report["id"])
    playwright.expect(panel).to_contain_text("QuoteManager · exported")
    assert calls == [1, 2]


def test_independent_daily(page, portal, tmp_path, monkeypatch):
    data = capture()
    monkeypatch.setattr(api, "read_local", lambda: data)
    monkeypatch.setattr(api, "desktop_history", linked)
    launch(page, portal, tmp_path, monkeypatch)
    panel = page.locator("#audit-performance")
    first = run(page)
    playwright.expect(panel).to_contain_text("Replay · unqualified strategy")
    bind(tmp_path, first["performance"]["coverage"][0])
    good = run(page, True)
    assert good["performance"]["complete"]
    playwright.expect(panel).to_contain_text("Replay · qualified")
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
