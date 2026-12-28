"""AT05. Normal Research workflow, isolated synthetic catalogue, actual Chrome."""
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
from alphaquest.planner_contract import Scripted
from session_fixtures import upload, wait_for
from test_backtests_browser import browser, playwright
from test_research_sessions import API


def test_adaptive_research(browser,tmp_path,monkeypatch):
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT',str(tmp_path))
    monkeypatch.delenv('ALPHAQUEST_CODEX_CLI',raising=False)
    review(browser,tmp_path,monkeypatch)


def test_codex_research_simulated(browser,tmp_path,monkeypatch):
    from test_codex_planner import FakeRPC, install
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT',str(tmp_path))
    install(monkeypatch,tmp_path,FakeRPC(),FakeRPC(),FakeRPC(limits=dict(ordinaryUsageAllowed=False)))
    review(browser,tmp_path,monkeypatch,comparison='simulated')


def review(browser,tmp_path,monkeypatch,comparison=None):
    app=create_app(tmp_path/'datasets.sqlite3')
    server=uvicorn.Server(uvicorn.Config(app,log_level='error',loop='asyncio'))
    target='M21_EVIDENCE' if comparison else 'M2_EVIDENCE'
    out=Path(os.getenv(target,tmp_path/'outputs'))
    out.mkdir(parents=True,exist_ok=not comparison)
    sock=socket.socket()
    sock.bind(('127.0.0.1',0))
    url=f'http://127.0.0.1:{sock.getsockname()[1]}'
    thread=Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True)
    thread.start()
    errors=[]

    def open_page(route):
        page=browser.new_page(viewport=dict(width=1440,height=1150))
        page.on('pageerror',lambda error:errors.append(str(error)))
        page.set_default_timeout(10000)
        page.goto(url+'/'+route)
        return page

    def launch(page,commission,tag):
        form=page.locator('#fixed-sessions')
        form.locator('[name=mode]').select_option('adaptive')
        if comparison:
            if comparison=='simulated' and tag!='scripted':
                form.locator('[name=purpose]').fill('Simulated Codex responses · synthetic comparison')
            form.locator('[name=calls]').fill('2')
            form.locator('[name=repairs]').fill('0')
            if tag!='scripted':
                form.locator('[name=adapter]').select_option('codex')
                playwright.expect(form).to_contain_text('No API key fallback')
        else:
            assert form.locator('[name=adapter] option:enabled').count()==1
        assert form.locator('[name=strategies]:checked').count()==2
        form.locator('[name=commission]').fill(commission)
        form.get_by_role('button',name='Preview plan').click()
        playwright.expect(form.locator('#session-preview')).to_contain_text('Up to 4 runs')
        if tag=='codex':
            playwright.expect(form.locator('#session-preview')).to_contain_text('ChatGPT allowance')
            form.locator('summary',has_text='Codex permissions').click()
        if tag in ('comparison','codex'):
            form.screenshot(path=out/'preview.png')
        with page.expect_response(lambda r:r.url==url+API and r.request.method=='POST') as response:
            form.get_by_role('button',name='Start session').click()
        return response.value.json()['id']

    try:
        end=time.monotonic()+15
        while not server.started:
            assert time.monotonic()<end and thread.is_alive()
            time.sleep(.01)
        with httpx.Client(base_url=url) as client:
            upload(client)
            trace=[]
            cases=[('comparison','0.50',['G2','V1']),('sensitivity','5.00',['G2','G3']),
                                     ('blocked','0.50',[])]
            if comparison:
                cases=[('scripted','0.50',['G2','V1']),('codex','0.50',None)]
                if comparison=='simulated':
                    cases.append(('paused','0.50',[]))
            for tag,cost,choices in cases:
                if tag=='blocked':
                    monkeypatch.setattr(Scripted,'propose',lambda *_:dict(action='run_shell',verdict='GO'))
                page=open_page('#research')
                sid=launch(page,cost,tag)
                if tag=='paused':
                    panel=page.locator('#fixed-sessions')
                    playwright.expect(panel).to_contain_text('Paused · quota exhausted')
                    panel.screenshot(path=out/'pause.png')
                    panel.get_by_role('button',name='Stop session').click()
                    playwright.expect(panel).to_contain_text('Session ended · operator')
                    page.close()
                    continue
                page.close()
                path=API+'/'+sid
                after=client.get(path).json()
                if tag!='blocked':
                    assert after['status'] in ('queued','running')
                final=wait_for(client,path,timeout=195 if comparison else 45)
                if tag=='codex':
                    print('Codex outcome',final['status'],final['reason'],final['usage'])
                    choices=[child['option'] for child in final['children']]
                    assert final['usage']['codex_turns_requested']==2
                    assert final['status']=='complete' and choices[0]=='G2'
                    assert final['exchanges'][1]['proposal']['claims']==['D1','D2']
                assert [c['option'] for c in final['children']]==choices,final.get('reason')
                report=client.get(path+'/report').json()
                assert len(report['trials'])==len(choices)*2
                if comparison:
                    assert [(r['trades'],float(r['net_usd'])) for r in report['trials'][:2]]==[(30,-30),(24,120)]
                    assert final['wallet']['calls']==2 and final['usage']['external_usd']=='0.00'
                    if tag=='scripted' or comparison=='simulated':
                        assert choices==['G2','V1'] and not any(r['trades'] for r in report['trials'][2:])
                page=open_page('#jobs?kind=research_session')
                page.locator(f'#jobs-rows tr[data-job-id="{sid}"] a').click()
                page.get_by_role('link',name='Open research session').click()
                panel=page.locator('#fixed-sessions')
                panel.get_by_role('button',name='Replay decisions offline').click()
                decisions=sum(x['proposal'] is not None for x in final['exchanges'])
                playwright.expect(panel.get_by_role('status')).to_contain_text(f'{decisions} decisions reproduced')
                if tag=='codex':
                    playwright.expect(panel).to_contain_text('2 Codex turns requested')
                panel.screenshot(path=out/(tag+'.png'))
                with page.expect_download() as download:
                    panel.get_by_role('link',name='Download ZIP').click()
                download.value.save_as(out/(tag+'.zip'))
                with ZipFile(out/(tag+'.zip')) as archive:
                    assert json.loads(archive.read('report.json'))==report
                    assert archive.read('trials.csv')
                if choices:
                    for row in report['trials']:
                        assert panel.get_by_role('link',name=row['claim'],exact=True).get_attribute('href')=='#backtests/report/'+row['run_id']
                    if len(choices)>1:
                        page.set_viewport_size(dict(width=390,height=844))
                        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                        panel.get_by_role('link',name='D3',exact=True).click()
                        page.wait_for_url('**/#backtests/report/'+report['trials'][2]['run_id'])
                        playwright.expect(page.get_by_role('region',name='Manage report')).to_contain_text('Compact report')
                else:
                    assert final['status']=='failed' and final['reason']=='invalid_schema'
                    assert client.get('/api/optimizations').json()['total']==4
                page.close()
                trace.append(dict(session=sid,adapter=final['planner_policy']['adapter'],verification=comparison,
                    usage=final['usage'],reported_tokens=[x['tokens'] for x in final['exchanges']],
                    status_at_close=after['status'],outcome=final['status'],
                    reason=final['reason'],cost_per_side=cost,choices=choices,checks=final['checks'],
                    claims=[{k:r[k] for k in ('claim','option','trades','net_usd','run_id')} for r in report['trials']],
                    replay=client.post(path+'/replay').json()))
            (out/'trace.json').write_text(json.dumps(trace,indent=2),encoding='utf-8')
            assert not errors
    finally:
        server.should_exit=True
        thread.join(timeout=20)
        sock.close()
        assert not thread.is_alive()
