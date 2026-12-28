"""AT07. Two real portal lifetimes, fresh browser pages, ordinary downloads."""
from contextlib import contextmanager
import csv
from decimal import Decimal
from hashlib import sha256
import json
import os
from pathlib import Path
import socket
from threading import Thread
import time
from zipfile import ZipFile

import httpx
import uvicorn

from alphaquest.app import create_app
from alphaquest.planner_codex import wire
from alphaquest.optimization_cache import digest
from discovery_fixture import minutes, upload
from session_fixtures import wait_for
from test_backtests_browser import browser, playwright
from test_research_sessions import API


@contextmanager
def server(root):
    app = create_app(root/'datasets.sqlite3')
    target = uvicorn.Server(uvicorn.Config(app, log_level='error', loop='asyncio'))
    sock = socket.socket()
    sock.bind(('127.0.0.1', 0))
    url = f'http://127.0.0.1:{sock.getsockname()[1]}'
    thread = Thread(target=target.run, kwargs={'sockets':[sock]}, daemon=True)
    thread.start()
    try:
        end = time.monotonic()+15
        while not target.started:
            assert time.monotonic()<end and thread.is_alive()
            time.sleep(.01)
        with httpx.Client(base_url=url,timeout=15) as client:
            yield url,client
    finally:
        target.should_exit=True
        thread.join(timeout=20)
        sock.close()
        assert not thread.is_alive()


def review(browser, root, out, adapter):
    out.mkdir(parents=True, exist_ok=False)
    (out/'SYNTHETIC-OPEN.csv').write_bytes(minutes())
    trace = []
    errors = []
    for n in (1,2):
        with server(root) as (url,client):
            if n==1:
                upload(client)
            page = browser.new_page(viewport=dict(width=1350,height=1080))
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(url+'/#research')
            panel = page.locator('#fixed-sessions')
            panel.locator('[name=mode]').select_option('discovery')
            panel.locator('[name=reference]').first.check()
            if n==2:
                panel.locator('[name=purpose]').fill('Retest continuation renamed')
                panel.locator('[name=reference]').nth(1).check()
                panel.locator('[name=reference]').nth(2).check()
            panel.locator('[name=adapter]').select_option(adapter)
            panel.get_by_role('button',name='Preview plan').click()
            preview = panel.locator('#session-preview')
            playwright.expect(preview).to_contain_text('New comparison' if n==1 else 'Verified match')
            if adapter=='codex':
                playwright.expect(preview).to_contain_text('ChatGPT allowance')
                preview.locator('summary',has_text='Codex permissions').click()
            panel.locator('form').screenshot(path=out/f'preview-{n}.png')
            with page.expect_response(lambda r:r.url==url+API and r.request.method=='POST') as response:
                panel.get_by_role('button',name='Start session').click()
            sid=response.value.json()['id']
            page.close()
            path=API+'/'+sid
            at_close=client.get(path).json()['status']
            final=wait_for(client,path,timeout=195)
            print(n, sid, final['status'], final['reason'], final.get('usage'))
            # Terminal settlement precedes publication by a short atomic rename.
            for _ in range(100):
                if final.get('checks') or final.get('report_error'):
                    break
                time.sleep(.05)
                final=client.get(path).json()
            assert final['checks']
            arc = out/f'session-{n}.zip'
            arc.write_bytes(client.get(path+'/downloads/zip').content)
            assert sha256(arc.read_bytes()).hexdigest()==final['checks']['analysis.zip']
            with ZipFile(arc) as archive:
                assert sha256(archive.read('report.json')).hexdigest()==final['checks']['report.json']
                report=json.loads(archive.read('report.json'))
                for file in ('hypotheses.csv','trials.csv'):
                    assert sha256(archive.read(file)).hexdigest()==report['files'][file]['sha256']
            assert final['status']=='complete' and len(final['exchanges'])==1
            call=final['exchanges'][0]
            if adapter=='codex':
                assert final['usage']['codex_turns_requested']==1
                request=wire(call['context'])
                assert digest(request)==call['request_sha256']
                (out/f'request-{n}.json').write_text(json.dumps(request,indent=2),encoding='utf-8')
            assert final['usage']['verified']==(2 if n==1 else 0)
            assert final['usage']['uncertain']==0
            assert client.get('/api/optimizations').json()['total']==1
            a,b=final['decisions']
            if n==1:
                assert a['result']=='rejected' and b['result']=='family_limit'
                for trial in report['trials']:
                    raw=client.get('/api/backtests/'+trial['run_id']+'/exports/trades')
                    assert raw.is_success
                    (out/(trial['claim']+'.csv')).write_bytes(raw.content)
                    trade,=csv.DictReader(raw.text.splitlines())
                    assert [Decimal(trade[k]) for k in ('entry_fill_price','exit_fill_price','total_commissions',
                                                       'net_pnl')]==[102,96,1,-13]
                    assert Decimal(trial['net_usd'])==-13
            else:
                assert (a['action'],b['action'],b['result'])==('investigate','reuse','rejected')
                assert b['evidence_session']==trace[0]['id']
                assert call['proposal']['claims']==['D1','D2']
                assert client.get(API+'/'+trace[0]['id']+'/downloads/zip').content==(out/'session-1.zip').read_bytes()
            page = browser.new_page(viewport=dict(width=1350,height=1080))
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(url+'/#jobs?kind=research_session')
            page.locator(f'#jobs-rows tr[data-job-id="{sid}"] a').click()
            page.get_by_role('link',name='Open research session').click()
            panel=page.locator('#fixed-sessions')
            panel.get_by_role('button',name='Replay decisions offline').click()
            playwright.expect(panel.get_by_role('status')).to_contain_text('1 decision reproduced')
            playwright.expect(panel).to_contain_text('execute · rejected' if n==1 else 'reuse · rejected')
            if n==2:
                playwright.expect(panel).to_contain_text('Unverified')
                playwright.expect(panel).to_contain_text('awaiting event study')
            panel.screenshot(path=out/f'report-{n}.png')
            if n==2:
                panel.locator('summary',has_text='Search prior investigations').click()
                query=panel.get_by_role('searchbox',name='Filter prior investigations')
                query.fill('unseen')
                playwright.expect(panel).to_contain_text('No matching development investigations')
                query.fill('opening vwap_pullback_adx touch rejected')
                match=panel.get_by_role('link',name='mnq-opening-range-v1',exact=False)
                assert match.get_attribute('href')=='#research/'+trace[0]['id']
                panel.screenshot(path=out/'search.png')
            for label, filename in [('Download ZIP',arc.name), ('Download hypotheses CSV',f'hypotheses-{n}.csv')]:
                with page.expect_download() as download:
                    panel.get_by_role('link',name=label,exact=True).click()
                if filename==arc.name:
                    assert download.value.path().read_bytes()==arc.read_bytes()
                else:
                    download.value.save_as(out/filename)
                    assert sha256((out/filename).read_bytes()).hexdigest()==report['files']['hypotheses.csv']['sha256']
            page.set_viewport_size(dict(width=390,height=844))
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            if n==1:
                panel.get_by_role('link',name='D1',exact=True).click()
                playwright.expect(page.get_by_role('region',name='Manage report')).to_contain_text('Compact report')
            else:
                panel.get_by_role('link',name='Open original evidence').click()
                playwright.expect(panel).to_contain_text('execute · rejected')
            page.close()
            trace.append(dict(id=sid,adapter=adapter,at_close=at_close,engine=final['engine'],
                              checks=final['checks'],usage=final['usage'],funnel=report['funnel'],
                              replay=client.post(path+'/replay').json()))
        assert not errors
        (out/'trace.json').write_text(json.dumps(trace,indent=2),encoding='utf-8')


def test_two_nights(browser,tmp_path,monkeypatch):
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT',str(tmp_path))
    monkeypatch.delenv('ALPHAQUEST_CODEX_CLI',raising=False)
    review(browser,tmp_path,Path(os.getenv('M3_CONTROL', tmp_path/'output')),'scripted')
