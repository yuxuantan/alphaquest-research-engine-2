"""Normal isolated program, real workers, no model calls."""
import json
import os
from pathlib import Path
from zipfile import ZipFile

from test_market_research_browser import API, browser, server, wait
from test_multi_year_research import source
from review_program_results import check


def test_multi_year(browser,tmp_path,monkeypatch):
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT',str(tmp_path))
    monkeypatch.delenv('ALPHAQUEST_CODEX_CLI',raising=False)
    out=Path(os.environ.get('D26_EVIDENCE',tmp_path))
    out.mkdir(parents=True,exist_ok=True)
    errors=[]
    dense=bool(os.getenv('D26_DENSE'))
    with server(tmp_path) as (url,c):
        # Reconstructing uncaptured stops can hold the session lock during a full replay.
        c.timeout=300
        d=source(c,dense=dense)
        if dense:
            assert d['row_count']>300000
        page=browser.new_page(viewport=dict(width=1440,height=1400))
        page.set_default_timeout(120000)
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(url+'/#research')
        box=page.locator('#market-search')
        box.locator('summary').first.click()
        box.locator('[name=mode]').select_option('research-program-v1')
        box.locator('[name=source]').select_option(d['id'])
        for field,value in [('first','2022-01'),('train','2022-12'),('last','2023-12')]:
            box.locator(f'[name={field}]').fill(value)
        box.locator('[name=rounds]').select_option('1')
        box.locator('[name=limit]').fill('1500')
        box.locator('[name=development]').check()
        preview=box.get_by_text('Preview market search')
        approve=box.get_by_text('Authorize 12 executions and start')
        preview.click()
        approve.wait_for()
        box.locator('[name=walk]').select_option('rolling')
        assert not approve.count()
        with page.expect_response(lambda r:r.url.endswith(API+'/preview')) as result:
            preview.click()
        response=result.value
        assert response.ok,response.text()[:400]
        plan=response.json()
        assert plan['night']['scope']['walk_forward']=='rolling'
        assert plan['budget']['calls']==0 and plan['mandate']['observe_seconds']==0
        assert bool(plan['budget']['preparation_bytes'])==dense
        approve.wait_for()
        assert '12 monthly reviews from 2023-01 to 2023-12' in box.inner_text()
        (out/'preview.json').write_text(json.dumps(plan,indent=2))
        box.screenshot(path=out/'preview.png')
        with page.expect_response(lambda r:r.url.endswith(API) and r.request.method=='POST') as response:
            approve.click()
        assert response.value.ok,response.value.text()[:300]
        sid=response.value.json()['id']
        page.wait_for_url('**/#research/'+sid)
        page.close()
        report=wait(c,sid,3600)
        s=report['session']
        assert s['status']=='complete',str(s['records'])[:900]
        assert s['usage']['verified']==12
        for path in (tmp_path/'backtest_runs').glob('*/report.json'):
            selected=json.loads(path.read_text())['run_metadata']['selection']
            assert selected['row_count']==s['plan']['is_bars']
            assert selected['date_convention']=='cme_chicago_1700_v1'
            assert selected['start_utc']=='2022-01-03T05:01:00Z'
            assert selected['first_source_bar_number']>1
        if dense:
            assert s['plan']['is_bars']>300000 and s['usage']['economic_units_reserved']>0
        else:
            assert not report['review']['shortlist']
        folds=s['records']['assessment']['folds']
        assert len(folds)==12
        if dense:
            assert all(f['plan']['selected']=={'R1-momentum_2':3,'R1-reclaim_2':1} for f in folds)
        else:
            assert all(not f['plan']['selected'] for f in folds)
        assert folds[-1]['plan']['train_first'].startswith('2022-12')
        # Recutting the same source cannot recycle later results for discovery.
        changed=c.post(API+'/preview',json=dict(s['mandate'],training_end_month='2022-06'))
        assert changed.status_code==200,changed.text[:300]
        n=changed.json()['night']
        assert n['comparisons']==2 and len(n['prior'])==2
        assert all(x['same_engine'] and x['early']==dict(outcome='incomplete',reasons=['Different discovery cutoff'])
                   for x in n['prior'])
        assert not set(n['first']['choices']).intersection({'momentum','reclaim'})
        ready=c.get(API+'/'+sid+'/readiness').json()
        assert ready['operational'] and ready['verified']==12
        (out/'readiness.json').write_text(json.dumps(ready,indent=2))
    monkeypatch.delenv('ALPHAQUEST_RESEARCH_SESSION_ROOT')
    with server(tmp_path) as (url,c):
        page=browser.new_page(viewport=dict(width=1440,height=1400))
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(url+'/#jobs?kind=research_session&q='+sid)
        page.locator(f'#jobs-rows tr[data-job-id="{sid}"] a').click()
        page.get_by_role('link',name='Open research session').click()
        view=page.locator('#program-report')
        view.get_by_text('Walk-forward allocation',exact=True).wait_for()
        assert 'rolling 12 months' in view.inner_text()
        assert ('2023-12 · 3 × R1-momentum_2' if dense else '2023-12 · Cash') in view.inner_text()
        view.get_by_text('Verify evidence and readiness').click()
        view.get_by_text('Evidence verified · release pending').wait_for()
        view.screenshot(path=out/'report.png')
        with page.expect_download() as download:
            view.get_by_role('link',name='Program ZIP').click()
        download.value.save_as(tmp_path/'morning.zip')
        if out!=tmp_path:
            (out/'morning.zip').write_bytes((tmp_path/'morning.zip').read_bytes())
        with ZipFile(tmp_path/'morning.zip') as z:
            assert json.loads(z.read('report.json'))==report
        assert not errors
        page.close()
    (out/'reconciliation.json').write_text(json.dumps(check(tmp_path),indent=2,default=str))
