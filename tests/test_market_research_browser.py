"""M9 normal product journey with a sparse synthetic no-signal control."""
from hashlib import sha256
import json
import os
from pathlib import Path
from zipfile import ZipFile

from test_overnight_browser import browser,playwright,server,sample
from test_market_research import upload,wait,API


def test_stop(browser,tmp_path,monkeypatch):
    from test_market_research import mandate,prepare,start
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT',str(tmp_path))
    with server(tmp_path) as (url,c):
        page=browser.new_page()
        sid=start(c,prepare(c,mandate(upload(c))))['id']
        path=API+'/'+sid+'/stop'
        # Force one stale revision at the real API boundary.
        page.route('**'+path,lambda route:route.continue_(post_data='{"revision":0}'),times=1)
        responses=[]
        page.on('response',lambda r:responses.append(r.status) if r.url.endswith(path) else None)
        page.goto(url+'/#research/'+sid)
        with page.expect_response(lambda r:r.url.endswith(path) and r.ok):
            page.get_by_text('Stop session',exact=True).click()
        assert responses[0]==409
        r=wait(c,sid,60)
        assert r['session']['status']=='cancelled' and not r['review']['shortlist']
        page.close()


def test_search(browser,tmp_path,monkeypatch):
    monkeypatch.delenv('ALPHAQUEST_CODEX_CLI',raising=False)
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT',str(tmp_path))
    out=Path(os.getenv('M9_EVIDENCE',tmp_path.parent/'review'))
    out.mkdir(parents=True,exist_ok=True)
    stats={}
    errors=[]
    with server(tmp_path) as (url,c):
        d=upload(c)
        page=browser.new_page(viewport=dict(width=1440,height=1150))
        page.on('pageerror',lambda error:errors.append(str(error)))
        page.goto(url+'/#research')
        box=page.locator('#market-search')
        box.locator('summary').first.click()
        box.locator('[name=source]').select_option(d['id'])
        box.locator('[name=development]').check()
        preview=box.get_by_text('Preview market search')
        approve=box.get_by_text('Authorize 12 executions and start')
        preview.click()
        approve.wait_for()
        box.locator('[name=seconds]').fill('600')
        assert not approve.count()
        preview.click()
        approve.wait_for()
        box.screenshot(path=out/'preview.png')
        with sample(tmp_path,stats,'session'):
            with page.expect_response(lambda r:r.url.endswith(API) and r.request.method=='POST') as response:
                approve.click()
            assert response.value.ok,response.value.text()[:400]
            sid=response.value.json()['id']
            page.wait_for_url('**/#research/'+sid)
            page.get_by_text('Stop session',exact=True).wait_for()
            page.close()
            result=wait(c,sid,180)
        assert result['session']['status']=='complete'
    with server(tmp_path) as (url,c):
        page=browser.new_page(viewport=dict(width=1440,height=1400))
        page.on('pageerror',lambda error:errors.append(str(error)))
        page.goto(url+'/#jobs?kind=research_session')
        page.locator(f'#jobs-rows tr[data-job-id="{sid}"] a').click()
        page.get_by_role('link',name='Open research session').click()
        view=page.locator('#morning')
        view.get_by_role('heading',name='No candidate cleared every check').wait_for()
        assert view.locator('tbody tr').count()==6
        page.locator('#fixed-sessions .panel').screenshot(path=out/'morning.png')
        with page.expect_download() as download:
            view.get_by_text('Download morning ZIP').click()
        download.value.save_as(out/'morning.zip')
        with ZipFile(out/'morning.zip') as z:
            assert json.loads(z.read('report.json'))==result
            assert sha256(z.read('trials.csv')).hexdigest()==result['files']['trials.csv']['sha256']
        view.get_by_text('Backtest grids and independent account evidence').click()
        view.get_by_role('link',name='momentum stress').click()
        page.get_by_text('Trigger 100',exact=True).wait_for()
        page.get_by_text('Open parent market research').click()
        view.get_by_text('Frozen development order').wait_for()
        page.close()
        for key,row in result['session']['records'].items():
            if 'child' in row:
                blob=c.get(API+'/'+row['child']+'/downloads/zip').content
                (out/(key+'.zip')).write_bytes(blob)
    assert not errors,errors
    (out/'capacity.json').write_text(json.dumps(stats,indent=2))
