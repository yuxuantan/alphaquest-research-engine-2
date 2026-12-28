"""AT10 and AT11 through Datasets, Research and Job history in a temporary portal."""
import csv
from decimal import Decimal as D
from hashlib import sha256
import json
import os
from pathlib import Path
from zipfile import ZipFile

from alphaquest.strategies.opening_recipe import restore
from recipe_fixture import source, upload
from session_fixtures import wait_for
from test_discovery_browser import server, browser, playwright
from test_research_sessions import API


def inspect(file,s,case):
    assert sha256(file.read_bytes()).hexdigest()==s['checks']['analysis.zip']
    with ZipFile(file) as z:
        report=json.loads(z.read('report.json'))
        assert sha256(z.read('report.json')).hexdigest()==s['checks']['report.json']
        for name,attrs in report['files'].items():
            assert sha256(z.read(name)).hexdigest()==attrs['sha256']
        if case=='study':
            assert report['summary']['result']=='advance' and report['summary']['primary']['pairs']==12
            return
        if case in ('refused','reuse'):
            assert not s['dispatches'] and not report['files']
            assert s['reason']==('rejected' if case=='refused' else 'verified_reuse')
            return
        definition=json.loads(z.read('definition.json'))
        assert definition==s['recipe']['definition']
        p=restore(definition)
        assert p.latest==('09:10' if case=='late' else '09:15')
        manifest=json.loads(z.read('native.json'))
        assert manifest['reconciliation']['observed_bar_count']==1320
        assert manifest['run_metadata']['definition_sha256']==definition['definition_sha256']
        assert 'automatic_prop_analysis' not in manifest['run_metadata']
        trades=list(csv.DictReader(z.read('trades.csv').decode().splitlines()))
        trace=list(csv.DictReader(z.read('trace.csv').decode().splitlines()))
        signals=[r for r in trace if r['action']=='submit']
        assert len(signals)==len(trades)==(6 if case=='late' else 12)
        assert sum(r['action']=='late_signal' for r in trace)==(6 if case=='late' else 0)
        assert D(signals[0]['close'])==100 and D(signals[0]['stop'])==99
        assert all(D(r['entry_fill_price'])==102 for r in trades)
        assert int(trades[0]['entry_bar_number'])==88 and int(trades[0]['exit_bar_number'])==89
        assert trades[1]['entry_bar_number']==trades[1]['exit_bar_number']
        assert D(trades[0]['gross_pnl'])==-6
        assert [D(r['net_pnl']) for r in trades]==[-7,-7]+[3]*(len(trades)-2)
        expected=-2 if case=='late' else 16
        assert D(manifest['summary']['final_equity'])==50000+expected
        assert D(report['summary']['total_net_pnl'])==expected
        if case=='late':
            assert [p['outcome'] for p in s['recipe']['proposals']]==['rejected','accepted']


def test_generated(browser,tmp_path,monkeypatch):
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT',str(tmp_path))
    monkeypatch.delenv('ALPHAQUEST_CODEX_CLI',raising=False)
    out=Path(os.getenv('M5_EVIDENCE',tmp_path/'downloads'))
    out.mkdir(parents=True,exist_ok=False)
    (out/'SYNTHETIC-recipe.csv').write_bytes(source())
    sessions={}
    errors=[]
    def fresh():
        page=browser.new_page(viewport=dict(width=1300,height=1050))
        page.set_default_timeout(10000)
        page.on('pageerror',lambda e:errors.append(str(e)))
        return page,page.locator('#fixed-sessions')
    with server(tmp_path) as (url,c):
        dataset=upload(c)
        for case in ('study','native','refused','late','reuse'):
            page,panel=fresh()
            if case=='study':
                page.goto(url+'/#research')
                panel.locator('[name=mode]').select_option('study')
                panel.locator('[name=dataset]').select_option(dataset['id'])
                panel.locator('[name=trigger]').select_option('continuation')
                panel.get_by_role('button',name='Preview plan').click()
                label='Start session'
            else:
                page.goto(url+'/#research/'+sessions['study']['id'])
                panel.get_by_text('Generate a research strategy').click()
                if case in ('refused','late'):
                    panel.locator('[name=sizing]').select_option('percentage_risk')
                if case=='late':
                    panel.locator('[name=repair]').select_option('yes')
                    panel.locator('[name=submission]').select_option('by_0910')
                panel.get_by_role('button',name='Preview strategy').click()
                label={'refused':'Save decision','reuse':'Record reuse'}.get(case,'Run exploratory backtest')
                if case=='late':
                    playwright.expect(panel.locator('#recipe-preview')).to_contain_text('Revision 2')
                    panel.locator('#recipe-controls').screenshot(path=out/'preview.png')
            with page.expect_response(lambda r:r.url==url+API and r.request.method=='POST') as response:
                panel.get_by_role('button',name=label).click()
            sid=response.value.json()['id']
            page.close()
            path=API+'/'+sid
            at_close=c.get(path).json()['status']
            s=wait_for(c,path)
            assert s['status']=='complete' and s['usage']['calls']==0
            assert s['usage']['verified']==int(case not in ('refused','reuse'))
            page,panel=fresh()
            page.goto(url+'/#jobs?kind=research_session')
            page.locator(f'#jobs-rows tr[data-job-id="{sid}"] a').click()
            page.get_by_role('link',name='Open research session').click()
            expected={'study':'Advance to exploratory review','refused':'Revision 1 · rejected',
                      'native':'12 trades · USD 16.00 net','late':'6 trades · USD -2.00 net','reuse':'Open verified original'}
            playwright.expect(panel).to_contain_text(expected[case])
            if case in ('native','late'):
                playwright.expect(panel).to_contain_text('stop loss')
                panel.get_by_text('Signal decisions · Chicago time').click()
                if case=='late':
                    playwright.expect(panel).to_contain_text('late signal')
            if case!='reuse':
                panel.screenshot(path=out/f'{case}.png')
            with page.expect_download() as download:
                panel.get_by_role('link',name='Download ZIP').click()
            file=out/f'{case}.zip'
            download.value.save_as(file)
            inspect(file,s,case)
            if case in ('native','late'):
                for label,name in [('Signal trace','trace'),('Trades','trades')]:
                    with page.expect_download() as download:
                        panel.get_by_role('link',name=label+' CSV').click()
                    target=out/f'{case}-{name}.csv'
                    download.value.save_as(target)
                    with ZipFile(file) as z:
                        assert target.read_bytes()==z.read(name+'.csv')
            page.set_viewport_size(dict(width=390,height=844))
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            page.close()
            sessions[case]=dict(id=sid,engine=s['engine'],at_close=at_close,usage=s['usage'],
                                checks=s['checks'],start=s['created_at_utc'],end=s['finished_at_utc'])
    with server(tmp_path) as (url,c):
        page,panel=fresh()
        page.goto(url+'/#research/'+sessions['reuse']['id'])
        panel.get_by_role('link',name='Open verified original').click()
        playwright.expect(panel).to_contain_text('12 trades · USD 16.00 net')
        panel.get_by_role('link',name='Open source study').click()
        playwright.expect(panel).to_contain_text('Advance to exploratory review')
        for case,item in sessions.items():
            assert c.get(API+'/'+item['id']+'/downloads/zip').content==(out/f'{case}.zip').read_bytes()
        page.close()
    assert not errors
    (out/'sessions.json').write_text(json.dumps(sessions,indent=2),encoding='utf-8')
