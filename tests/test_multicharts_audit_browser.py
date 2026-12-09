import json

from test_backtests_browser import browser, page, playwright, portal
from test_multicharts_audit import capture, order


def test_import_review_download_and_reopen(page, portal):
    page.goto(portal["url"])
    page.get_by_role("link", name="Trade audit", exact=True).click()
    page.get_by_text("Import a file or check expected executions").click()
    data = capture(order(), order(account="Follower", manual=True, name="", declaration=None))
    page.locator("#audit-file").set_input_files(dict(name="test.json", mimeType="application/json",
                                                     buffer=json.dumps(data).encode()))
    page.get_by_role("button", name="Import saved capture").click()
    panel = page.locator("#audit-report")
    playwright.expect(panel).to_contain_text("1 matched")
    playwright.expect(panel).to_contain_text("No exact issued-signal link")
    panel.get_by_label("Show orders").select_option("Needs review")
    playwright.expect(panel.locator("tbody tr")).to_have_count(1)
    key = page.locator("#audit-history").input_value()
    with page.expect_download():
        panel.get_by_role("link", name="Download report and source evidence").click()
    page.reload()
    page.locator("#audit-history").select_option(key)
    playwright.expect(panel.locator("tbody tr")).to_have_count(2)
