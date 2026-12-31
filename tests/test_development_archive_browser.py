"""AT55. Compare the received review to the actual Research page download after a cold reopen."""
import json
from concurrent.futures import ThreadPoolExecutor

from scripts import export_development_handoff as mac
from scripts.receive_development_handoff import receive
from test_development_archive import FIXTURE, API
from test_market_research_browser import browser, server


def test_receiver_in_research(browser, tmp_path, monkeypatch):
    monkeypatch.delenv('ALPHAQUEST_CODEX_CLI', raising=False)
    folder = tmp_path/'source'
    mac.export(None, FIXTURE, folder, csv_path=FIXTURE/'SYNTHETIC.csv')
    archive = tmp_path/'transfer.zip'
    target = tmp_path/'recipient'
    # The synchronous Playwright fixture already owns the main thread's event loop.
    with ThreadPoolExecutor(max_workers=1) as worker:
        expected = worker.submit(receive, archive, mac.pack(folder, archive), target, synthetic=True).result()
    root = target/'library'
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT', str(root))
    errors = []
    with server(root) as (url, client):
        page = browser.new_page(viewport=dict(width=1440, height=1180))
        page.on('pageerror', lambda exc: errors.append(str(exc)))
        page.set_default_timeout(12000)
        page.goto(url+'/#research')
        box = page.locator('#market-search')
        box.locator('summary').first.click()
        handoff = box.locator('.research-handoff')
        handoff.locator('summary').first.click()
        for field, name in [('reportFile','report'), ('readyFile','readiness'), ('previousFile','after')]:
            handoff.locator(f'[name={field}]').set_input_files(target/(name+'.json'))
        handoff.locator('[name=consent]').check()
        handoff.get_by_text('Check transfer', exact=True).click()
        handoff.get_by_text('30 new grids', exact=False).wait_for()
        handoff.screenshot(path=tmp_path/'review.png')
        with page.expect_download() as download:
            handoff.get_by_text('Download transfer check').click()
        download.value.save_as(tmp_path/'download.json')
        assert json.loads((tmp_path/'download.json').read_bytes()) == expected
        assert client.get(API+'/inventory').json()['rows'] == []
        assert client.get(API).json()['total'] == 0
        page.close()
    assert not errors
