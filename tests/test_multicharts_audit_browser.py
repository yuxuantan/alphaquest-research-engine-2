import json

from test_backtests_browser import browser, page, playwright, portal
from test_multicharts_audit import capture, order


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
