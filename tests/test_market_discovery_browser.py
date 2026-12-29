"""AT24. Two ordinary approvals in separate temporary portal lifetimes."""
from hashlib import sha256
import json
import os
from pathlib import Path
from zipfile import ZipFile

from test_market_research_browser import API, browser, server, upload, wait


def test_discover(browser,tmp_path,monkeypatch):
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT',str(tmp_path))
    monkeypatch.delenv('ALPHAQUEST_CODEX_CLI',raising=False)
    out=Path(os.getenv('M10_EVIDENCE',tmp_path.parent/'proof'))
    out.mkdir(parents=True,exist_ok=True)
    errors=[]
    previous=None
    for i in (1,2):
        with server(tmp_path) as (url,c):
            if i==1:
                d=upload(c)
            page=browser.new_page(viewport=dict(width=1440,height=1400))
            page.on('pageerror',lambda error:errors.append(str(error)))
            page.goto(url+'/#research')
            box=page.locator('#market-search')
            box.locator('summary').first.click()
            box.locator('[name=mode]').select_option('market-discovery-v1')
            box.locator('[name=source]').select_option(d['id'])
            box.locator('[name=development]').check()
            box.get_by_text('Preview market search').click()
            approve=box.get_by_text('Authorize 12 executions and start')
            approve.wait_for()
            if previous:
                box.get_by_text('Research memory · 2 of 8 designs already attempted').wait_for()
                box.get_by_text('Designs and prior evidence (2 prior grids)').click()
                assert box.locator(f'a[href="#research/{previous}"]').count()==2
                assert box.locator('article').first.inner_text().startswith('VWAP touch · short')
            box.screenshot(path=out/f'proposal-{i}.png')
            with page.expect_response(lambda r:r.url.endswith(API) and r.request.method=='POST') as request:
                approve.click()
            assert request.value.ok,request.value.text()[:300]
            sid=request.value.json()['id']
            page.wait_for_url('**/#research/'+sid)
            page.close()
            proof=wait(c,sid,180)
            s=proof['session']
            assert s['status']=='complete' and s['usage']['verified']==12
            prior=s['night']['memory']['prior']
            assert not proof['review']['shortlist'] and len(prior)==2*(i-1)
            assert all(p['session']==previous for p in prior)
            previous=sid
            page=browser.new_page(viewport=dict(width=1440,height=1400))
            page.on('pageerror',lambda error:errors.append(str(error)))
            page.goto(url+'/#research/'+sid)
            view=page.locator('#morning')
            view.get_by_text('Tested hypotheses',exact=True).wait_for()
            assert view.locator('tbody tr').count()==6
            assert view.get_by_role('link',name='Breakout 3R').count()==1
            page.locator('#fixed-sessions .panel').screenshot(path=out/f'morning-{i}.png')
            with page.expect_download() as download:
                view.get_by_text('Download morning ZIP').click()
            download.value.save_as(out/f'morning-{i}.zip')
            with ZipFile(out/f'morning-{i}.zip') as z:
                assert json.loads(z.read('report.json'))==proof
                assert sha256(z.read('trials.csv')).hexdigest()==proof['files']['trials.csv']['sha256']
            for k,row in s['records'].items():
                if 'child' in row:
                    archive=c.get(API+'/'+row['child']+'/downloads/zip')
                    assert archive.status_code==200
                    (out/f'{k}-{i}.zip').write_bytes(archive.content)
            view.get_by_text('Backtest grids and independent account evidence').click()
            view.get_by_role('link',name='orb stress').click()
            page.get_by_text('Target 3R',exact=True).wait_for()
            page.close()
    assert not errors,errors
