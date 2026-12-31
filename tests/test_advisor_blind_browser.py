"""AT52 read-only comparison through Research, with AT51 still available."""
from pathlib import Path

from alphaquest import advisor_blind, planner_codex
from test_market_research_browser import API, browser, server


def test_blind_comparison(browser, tmp_path, monkeypatch):
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT', str(tmp_path))
    monkeypatch.delenv('ALPHAQUEST_CODEX_CLI', raising=False)
    unexpected = []
    monkeypatch.setattr(planner_codex, 'exchange', lambda *a, **kw: unexpected.append('request'))
    with server(tmp_path) as (url, client):
        page = browser.new_page(viewport=dict(width=1440, height=1350))
        page.on('pageerror', lambda e: unexpected.append(str(e)))
        page.on('request', lambda r: unexpected.append(r.method) if r.method != 'GET' else None)
        page.goto(url+'/#research')
        box = page.locator('#fixed-sessions .blind-study')
        box.locator(':scope > summary').click()
        box.get_by_text('PASS · 24 of 24 answers correct for both').wait_for()
        assert box.locator('table').count() == 2
        assert box.locator('table').last.locator('tbody tr').count() == 12
        assert box.locator('table').first.get_by_text('8/8',exact=True).count() == 2
        assert box.locator('table').first.get_by_text('12/12',exact=True).count() == 2
        box.screenshot(path=tmp_path/'comparison.png')
        row = box.locator('tbody tr').filter(has_text='6 · Abstain')
        row.get_by_text('6 · Abstain', exact=True).click()
        assert 'The rejection stands' in row.inner_text()
        row.get_by_text('Claims and both answers',exact=True).click()
        assert '"D9"' in row.locator('pre').inner_text() and '"S3"' in row.locator('pre').inner_text()
        assert '"lead": "abstain"' in row.locator('pre').inner_text()
        for kind,label in [('receipt','comparison'),('protocol','frozen protocol')]:
            with page.expect_download() as download:
                box.get_by_text('Download '+label).click()
            download.value.save_as(tmp_path/(kind+'.json'))
        root=Path(__file__).resolve().parents[1]
        assert (tmp_path/'receipt.json').read_bytes()==(root/'alphaquest/advisor_blind_v1.json').read_bytes()
        assert (tmp_path/'protocol.json').read_bytes()==(root/'docs/autonomous_research/evidence/D42/protocol.json').read_bytes()
        assert client.get(API).json()['total']==0 and not unexpected
        page.close()
        path=API+'/advisor-study'
        assert client.get(path+'?study=other').status_code==422
        assert client.post(path+'?study=blind',json={}).status_code in (404,405)
        monkeypatch.setattr(advisor_blind,'RECEIPT_SHA256','0'*64)
        for query in ('','&download=receipt','&download=protocol'):
            assert client.get(path+'?study=blind'+query).status_code==409
        assert client.get(path).status_code==200
