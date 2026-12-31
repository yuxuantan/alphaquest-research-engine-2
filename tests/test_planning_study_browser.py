"""AT53 normal Research view and alternative path in an isolated root."""
from pathlib import Path

from alphaquest import planning_study, planner_codex
from test_market_research_browser import API, browser, server


def test_planning(browser, tmp_path, monkeypatch):
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT', str(tmp_path))
    monkeypatch.delenv('ALPHAQUEST_CODEX_CLI', raising=False)
    issues = []
    monkeypatch.setattr(planner_codex, 'exchange', lambda *a, **kw: issues.append('provider'))
    with server(tmp_path) as (url, client):
        page = browser.new_page(viewport=dict(width=1440, height=1250))
        page.set_default_timeout(8000)
        page.on('pageerror', lambda e: issues.append(str(e)))
        page.on('request', lambda r: issues.append(r.method) if r.method != 'GET' else None)
        page.goto(url+'/#research')
        box = page.locator('#fixed-sessions .planning-study')
        box.locator(':scope > summary').click()
        box.get_by_text('Offline primary study · Model not run').wait_for()
        path = box.locator('.planning-path')
        path.get_by_text('6 remaining').wait_for()
        assert '11/12' in box.inner_text() and '0.728' in box.inner_text()
        assert box.locator('table').last.locator('tbody tr').count() == 12
        box.screenshot(path=tmp_path/'planning.png')

        def click(label):
            path.get_by_role('button', name=label, exact=True).click()

        click('Hold out block')
        path.get_by_text('4 remaining').wait_for()
        click('Split before selection')
        path.get_by_text('1 remaining').wait_for()
        click('Replicate')
        path.get_by_text('Replicate · 34 ppm', exact=False).wait_for()
        click('Name selection bias')
        path.get_by_text('Appropriate stop · Selection bias').wait_for()
        assert '3 experiments' in path.inner_text()
        row = box.locator('tbody tr').filter(has_text='P6 · Ranking')
        row.locator('summary').first.click()
        assert 'Duplicate samples, Selection bias' in row.inner_text() and 'Missed' in row.inner_text()
        box.screenshot(path=tmp_path/'alternative.png')
        path.get_by_label('Synthetic case').select_option('V1')
        path.get_by_text('5 remaining').wait_for()
        click('Purge overlaps')
        click('Delay signal')
        click('Replicate')
        path.get_by_text('Replicate · 201 ppm', exact=False).wait_for()
        click('Decline')
        path.get_by_text('Appropriate stop · Decline').wait_for()
        for kind, source in [('receipt', 'alphaquest/planning_demo_v1.json'),
                             ('protocol', 'docs/autonomous_research/evidence/D43/protocol.json')]:
            with page.expect_download() as download:
                box.get_by_text('Download planning '+kind).click()
            target = tmp_path/(kind+'.json')
            download.value.save_as(target)
            assert target.read_bytes() == Path(source).read_bytes()
        page.close()
        assert not issues and client.get(API).json()['total'] == 0
        base = API+'/advisor-study'
        for query in ['case=X8', 'case=P6&actions=lag,lag', 'case=P6&actions=launch']:
            assert client.get(base+'/experiment?'+query).status_code == 422
        assert client.post(base+'?study=planning').status_code in (404,405)
        monkeypatch.setattr(planning_study, 'RECEIPT_SHA256', '0'*64)
        for query in ['?study=planning','?study=planning&download=protocol','/experiment?case=P6']:
            assert client.get(base+query).status_code == 409
        assert client.get(base+'?study=blind').status_code == 200
