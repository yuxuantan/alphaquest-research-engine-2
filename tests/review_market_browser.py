"""Opt-in readback of a completed local M9 run. Keep the screenshot private."""
import json
import os
from pathlib import Path
from zipfile import ZipFile

from test_market_research_browser import browser,server


def test_market_readback(browser,monkeypatch):
    root=Path(os.environ['M9_REOPEN']).resolve(strict=True)
    with ZipFile(root/'morning.zip') as z:
        report=json.loads(z.read('report.json'))
    s=report['session']
    assert s['action']=='market_research' and s['status']=='complete'
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT',str(root))
    monkeypatch.delenv('ALPHAQUEST_CODEX_CLI',raising=False)
    with server(root) as (url,c):
        page=browser.new_page(viewport=dict(width=1440,height=1400))
        errors=[]
        page.on('pageerror',lambda error:errors.append(str(error)))
        page.goto(url+'/#research/'+s['id'])
        view=page.locator('#morning')
        view.get_by_role('heading',name='Frozen development order').wait_for()
        assert view.locator('tbody tr').count()==6
        page.locator('#fixed-sessions .panel').screenshot(path=root/'morning.png')
        view.get_by_text('Backtest grids and independent account evidence').click()
        for name in ['Economics JSON','Evaluation ZIP','Funded ZIP']:
            link=view.get_by_role('link',name=name).first
            with page.expect_download() as download:
                link.click()
            response=c.get(link.get_attribute('href'))
            assert response.status_code==200 and download.value.path().read_bytes()==response.content
        view.get_by_role('link',name='VWAP swing 5',exact=True).click()
        page.get_by_text('Exploratory development only',exact=True).wait_for()
        assert page.locator('#report-run-oos').is_hidden()
        page.close()
        assert not errors,errors
