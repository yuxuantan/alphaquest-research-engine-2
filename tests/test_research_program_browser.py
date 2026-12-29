"""AT25/29. Close the browser after approval, inspect sealed program on a new server."""
import json
import os
from pathlib import Path
from zipfile import ZipFile

from test_market_research_browser import API, browser, server, upload, wait


def readback(browser,url,sid,out,errors,expected=12):
    page=browser.new_page(viewport=dict(width=1540,height=1350))
    page.on('pageerror',lambda error:errors.append(str(error)))
    page.goto(url+'/#jobs?kind=research_session&q='+sid)
    page.locator(f'#jobs-rows tr[data-job-id="{sid}"] a').click()
    page.get_by_role('link',name='Open research session').click()
    view=page.locator('#program-report')
    view.get_by_text('Walk-forward allocation',exact=True).wait_for()
    assert view.locator('tbody tr').count()==expected
    details=view.locator('tbody details').first
    details.locator('summary').click()
    assert details.locator('ul').is_visible()
    details.locator('summary').click()
    view.get_by_text('Verify evidence and readiness').click()
    view.get_by_text('Evidence verified · release pending').wait_for()
    view.get_by_text('Compare ',exact=False).filter(has_text='training allocations').first.click()
    assert view.locator('article details[open] li').first.is_visible()
    page.locator('#fixed-sessions .panel').screenshot(path=out/'program.png')
    with page.expect_download() as download:
        view.get_by_role('link',name='Program ZIP').click()
    download.value.save_as(out/'download.zip')
    view.get_by_role('link',name='Open round 1',exact=True).click()
    page.locator('#morning').get_by_text('Frozen development order').wait_for()
    page.get_by_text('Open parent program').click()
    view.get_by_text('Walk-forward allocation',exact=True).wait_for()
    page.close()


def test_program(browser,tmp_path,monkeypatch):
    monkeypatch.delenv('ALPHAQUEST_CODEX_CLI',raising=False)
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT',str(tmp_path))
    out=Path(os.getenv('D24_EVIDENCE',tmp_path.parent/'evidence'))
    out.mkdir(exist_ok=True,parents=True)
    errors=[]
    with server(tmp_path) as (url,c):
        d=upload(c)
        page=browser.new_page(viewport=dict(width=1440,height=1200))
        page.on('pageerror',lambda error:errors.append(str(error)))
        page.goto(url+'/#research')
        box=page.locator('#market-search')
        box.locator('summary').first.click()
        box.locator('[name=mode]').select_option('research-program-v1')
        box.locator('[name=source]').select_option(d['id'])
        box.locator('[name=observe]').select_option('30')
        box.locator('[name=development]').check()
        preview=box.get_by_text('Preview market search')
        approve=box.get_by_text('Authorize 24 executions and start')
        preview.click()
        approve.wait_for()
        box.locator('[name=limit]').fill('12000')
        assert not approve.count()
        preview.click()
        approve.wait_for()
        box.screenshot(path=out/'preview.png')
        with page.expect_response(lambda r:r.url.endswith(API) and r.request.method=='POST') as response:
            approve.click()
        assert response.value.ok,response.value.text()[:200]
        sid=response.value.json()['id']
        page.wait_for_url('**/#research/'+sid)
        page.get_by_text('Stop session',exact=True).wait_for()
        page.close()
        report=wait(c,sid,240)
        assert report['session']['status']=='complete',report['session']['records']
        assert report['session']['usage']['verified']==24
        assert report['session']['records']['assessment']['allocation_net']=={'base':'0','stress':'0'}
        from time import monotonic,sleep
        until=monotonic()+40
        while True:
            check=c.get(API+'/'+sid+'/readiness').json()
            if check['observation']['status']!='observing':
                break
            assert monotonic()<until
            sleep(1)
        assert check['operational'] and not check['elapsed_window'] and not check['release']
        (out/'readiness.json').write_text(json.dumps(check,indent=2))
    with server(tmp_path) as (url,c):
        readback(browser,url,sid,out,errors)
        with ZipFile(out/'download.zip') as z:
            assert json.loads(z.read('report.json'))==report
        assert not errors,errors
