"""AT51 public research view. Readback only, with provider access disabled."""
from pathlib import Path

from alphaquest import advisor_study, planner_codex
from test_market_research_browser import API, browser, server


def test_saved_pair(browser, tmp_path, monkeypatch):
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT', str(tmp_path))
    monkeypatch.delenv('ALPHAQUEST_CODEX_CLI', raising=False)
    calls = []
    monkeypatch.setattr(planner_codex, 'exchange', lambda *a, **kw: calls.append('provider'))
    with server(tmp_path) as (url, client):
        assert client.get(API).json()['total'] == 0
        page = browser.new_page(viewport=dict(width=1440, height=1350))
        page.on('pageerror', lambda e: calls.append(str(e)))
        page.on('request', lambda r: calls.append(r.method) if r.method != 'GET' else None)
        page.goto(url+'/#research')
        box = page.locator('#fixed-sessions .advisor-study')
        box.locator(':scope > summary').click()
        box.get_by_text('PASS · 16 of 16 priorities matched').wait_for()
        assert box.locator('tbody tr').count() == 8
        assert '16/16 decisions preserved' in box.inner_text()
        assert '8/8 consistent pairs' in box.inner_text()
        box.screenshot(path=tmp_path/'study.png')
        row = box.locator('tbody tr').filter(has_text='K4 · Did not beat cash')
        row.get_by_text('K4 · Did not beat cash', exact=True).click()
        row.get_by_text('Synthetic claims and model replies', exact=True).click()
        row.get_by_text('Expected evidence · stress + limits').wait_for()
        assert 'cash_benchmark' in row.locator('pre').inner_text()
        assert 'With no trades this was a tie' in box.inner_text()
        for kind, label in [('receipt','verified responses'),('protocol','frozen protocol')]:
            with page.expect_download() as download:
                box.get_by_text('Download '+label).click()
            download.value.save_as(tmp_path/(kind+'.json'))
        root = Path(__file__).resolve().parents[1]
        assert (tmp_path/'receipt.json').read_bytes() == (root/'alphaquest/advisor_study_v1.json').read_bytes()
        frozen = root/'docs/autonomous_research/evidence/D41/protocol.json'
        assert (tmp_path/'protocol.json').read_bytes() == frozen.read_bytes()
        assert client.get(API).json()['total'] == 0 and not calls
        page.close()
        path = API+'/advisor-study'
        assert client.post(path, json={}).status_code in (404, 405)
        assert client.get(path+'?download=run').status_code == 422
        monkeypatch.setattr(advisor_study, 'RECEIPT_SHA256', '0'*64)
        for query in ('','?download=receipt','?download=protocol'):
            assert client.get(path+query).status_code == 409
