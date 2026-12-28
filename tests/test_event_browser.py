"""AT08–09 in Chrome. Real imports, worker, history and sealed downloads. No CLI."""
import csv
from decimal import Decimal as D
from hashlib import sha256
import json
import os
from pathlib import Path
from zipfile import ZipFile

from discovery_fixture import upload as opening
from event_study_fixtures import source, upload, CASES
from session_fixtures import wait_for
from test_discovery_browser import server, browser, playwright
from test_discovery_sessions import plan, run as discover
from test_research_sessions import API


def inspect(file, checks, case):
    assert sha256(file.read_bytes()).hexdigest()==checks['analysis.zip']
    with ZipFile(file) as archive:
        raw=archive.read('report.json')
        assert sha256(raw).hexdigest()==checks['report.json']
        result=json.loads(raw)
        for name, record in result['files'].items():
            assert sha256(archive.read(name)).hexdigest()==record['sha256']
        if case=='repeat':
            assert result['original']['projection']['action']=='skip_repeat'
            return
        rows=list(csv.DictReader(archive.read('events.csv').decode().splitlines()))
        summary=result['summary']
        assert summary['result']=={'positive':'advance','equal':'rejected'}.get(case,'inconclusive')
        assert result['local_projection']['action']=={'positive':'review_only','equal':'skip_repeat'}.get(case,'hold')
        for h in (3,5,10):
            labels=[r for r in rows if int(r['horizon'])==h and r.get('entry')]
            pairs=[r for r in labels if r.get('control_entry')]
            group=summary['horizons'][str(h)]['all_events']
            assert len(pairs)==group['pairs'] and len(labels)==group['labels']
            sign=-1 if case in ('short','linked','reconstruction') else 1
            def net(row, prefix=''):
                return sign*(D(row[prefix+'endpoint'])-D(row[prefix+'entry']))-D('.5')
            for row in labels:
                assert net(row)*2==D(row['net_usd'])
            if pairs:
                diffs=[net(row)-net(row,'control_') for row in pairs]
                assert sum(diffs)/len(diffs)==D(group['difference']['mean'])
        p=summary['primary']
        if case=='three':
            assert D(p['net_usd']['total'])==1 and D(p['difference_usd']['total'])==-2
            assert D(p['difference']['mean'])==-D(1)/3
        if case=='cut':
            assert p['pairs']==2 and p['event_exclusions']=={'beyond_window':1}
            assert D(p['net']['total'])==0 and D(p['difference']['mean'])==D('-.5')
        if case=='short':
            assert D(p['net_usd']['mean'])==3
        if case=='reconstruction':
            assert result['session']['study']['rule_id']=='3607f4c7e38e0ff1efe93fd6ac0d9b824b7cd5f5590e169a3babb8de1344ff34'


def test_studies(browser,tmp_path,monkeypatch):
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT',str(tmp_path))
    monkeypatch.delenv('ALPHAQUEST_CODEX_CLI',raising=False)
    out=Path(os.getenv('M4_EVIDENCE',tmp_path/'downloads'))
    out.mkdir(parents=True,exist_ok=False)
    errors=[]
    trace={}
    def fresh():
        page=browser.new_page(viewport=dict(width=1300,height=1050))
        page.set_default_timeout(10000)
        page.on('pageerror',lambda e:errors.append(str(e)))
        return page,page.locator('#fixed-sessions')
    with server(tmp_path) as (url,c):
        datasets={case:upload(c,case) for case in CASES}
        for case in CASES:
            (out/f'SYNTHETIC-{case}.csv').write_bytes(source(case))
        datasets['reconstruction']=data=opening(c)
        discover(c,plan(c,data))
        parent=discover(c,plan(c,data,second=True))
        parent_path=API+'/'+parent['id']
        (out/'parent.zip').write_bytes(c.get(parent_path+'/downloads/zip').content)
        for case in ('linked','reconstruction','three','cut','short','positive','equal','repeat','fragile','gap','concentrated','empty'):
            page,panel=fresh()
            if case=='linked':
                page.goto(url+'/#research/'+parent['id'])
                panel.get_by_role('button',name='Preview event study').click()
                playwright.expect(panel.locator('[name=trigger]')).to_have_value('inside_range')
            else:
                page.goto(url+'/#research')
                panel.locator('[name=mode]').select_option('study')
                data=datasets[{'cut':'three','repeat':'equal'}.get(case,case)]
                panel.locator('[name=dataset]').select_option(data['id'])
                panel.locator('[name=trigger]').select_option('below_vwap' if case in ('reconstruction','short') else 'continuation')
                if case=='cut':
                    panel.locator('[name=endpoint]').fill('09:16')
                if case=='repeat':
                    panel.locator('[name=purpose]').fill('A renamed comparison')
            panel.get_by_role('button',name='Preview plan').click()
            playwright.expect(panel.locator('#session-preview')).to_contain_text('Verified measurement' if case=='repeat' else 'One development study')
            if case=='three':
                panel.locator('form').screenshot(path=out/'preview.png')
            with page.expect_response(lambda r:r.url==url+API and r.request.method=='POST') as response:
                panel.get_by_role('button',name='Start session').click()
            sid=response.value.json()['id']
            page.close()
            path=API+'/'+sid
            at_close=c.get(path).json()['status']
            s=wait_for(c,path)
            assert s['status']=='complete' and s['usage']['calls']==0
            assert s['usage']['verified']==int(case!='repeat')
            page,panel=fresh()
            page.goto(url+'/#jobs?kind=research_session')
            page.locator(f'#jobs-rows tr[data-job-id="{sid}"] a').click()
            page.get_by_role('link',name='Open research session').click()
            playwright.expect(panel).to_contain_text('Verified reuse' if case=='repeat' else 'Mean points by horizon')
            if case in ('three','cut','equal','positive','linked'):
                panel.screenshot(path=out/f'{case}.png')
            with page.expect_download() as download:
                panel.get_by_role('link',name='Download ZIP').click()
            archive=out/f'{case}.zip'
            download.value.save_as(archive)
            inspect(archive,s['checks'],case)
            if case=='three':
                with page.expect_download() as download:
                    panel.get_by_role('link',name='Events CSV').click()
                assert download.value.path().read_bytes()==c.get(path+'/downloads/csv').content
            page.set_viewport_size(dict(width=390,height=844))
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            page.close()
            trace[case]=dict(id=sid,at_close=at_close,engine=s['engine'],usage=s['usage'],checks=s['checks'],
                             started=s['created_at_utc'],finished=s['finished_at_utc'])
        assert c.get('/api/optimizations').json()['total']==1
    with server(tmp_path) as (url,c):
        page,panel=fresh()
        page.goto(url+'/#research/'+parent['id'])
        panel.get_by_role('link',name='Measured later').click()
        playwright.expect(panel).to_contain_text('INCONCLUSIVE')
        assert c.get(parent_path+'/downloads/zip').content==(out/'parent.zip').read_bytes()
        for case,item in trace.items():
            assert c.get(API+'/'+item['id']+'/downloads/zip').content==(out/f'{case}.zip').read_bytes()
        page.close()
    assert not errors
    (out/'trace.json').write_text(json.dumps(trace,indent=2),encoding='utf-8')
