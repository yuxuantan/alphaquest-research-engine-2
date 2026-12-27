"""AT05. Normal Research workflow, isolated synthetic catalogue, actual Chrome."""
import json
import os
from pathlib import Path
import socket
from threading import Thread
import time

import httpx
import uvicorn

from alphaquest.app import create_app
from alphaquest.planner_contract import Scripted
from session_fixtures import upload, wait_for
from test_backtests_browser import browser, playwright
from test_research_sessions import API


def test_adaptive_research(browser,tmp_path,monkeypatch):
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT',str(tmp_path))
    monkeypatch.delenv('ALPHAQUEST_PLANNER_APPROVAL',raising=False)
    app=create_app(tmp_path/'datasets.sqlite3')
    server=uvicorn.Server(uvicorn.Config(app,log_level='error',loop='asyncio'))
    out=Path(os.getenv('M2_EVIDENCE',tmp_path/'outputs'))
    out.mkdir(parents=True,exist_ok=True)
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
        assert form.locator('[name=adapter] option').count()==1
        assert form.locator('[name=strategies]:checked').count()==2
        form.locator('[name=commission]').fill(commission)
        form.get_by_role('button',name='Preview plan').click()
        playwright.expect(form.locator('#session-preview')).to_contain_text('Up to 4 runs')
        if tag=='comparison':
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
            for tag,cost,choices in [('comparison','0.50',['G2','V1']),('sensitivity','5.00',['G2','G3']),
                                     ('blocked','0.50',[])]:
                if tag=='blocked':
                    monkeypatch.setattr(Scripted,'propose',lambda *_:dict(action='run_shell',verdict='GO'))
                page=open_page('#research')
                sid=launch(page,cost,tag)
                page.close()
                path=API+'/'+sid
                after=client.get(path).json()
                if tag!='blocked':
                    assert after['status'] in ('queued','running')
                final=wait_for(client,path,timeout=45)
                assert [c['option'] for c in final['children']]==choices,final.get('reason')
                report=client.get(path+'/report').json()
                assert len(report['trials'])==len(choices)*2
                page=open_page('#jobs?kind=research_session')
                page.locator(f'#jobs-rows tr[data-job-id="{sid}"] a').click()
                page.get_by_role('link',name='Open research session').click()
                panel=page.locator('#fixed-sessions')
                panel.get_by_role('button',name='Replay decisions offline').click()
                playwright.expect(panel.get_by_role('status')).to_contain_text(f'{len(choices)} decisions reproduced')
                panel.screenshot(path=out/(tag+'.png'))
                with page.expect_download() as download:
                    panel.get_by_role('link',name='Download ZIP').click()
                download.value.save_as(out/(tag+'.zip'))
                if choices:
                    for row in report['trials']:
                        assert panel.get_by_role('link',name=row['claim'],exact=True).get_attribute('href')=='#backtests/report/'+row['run_id']
                    page.set_viewport_size(dict(width=390,height=844))
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                    panel.get_by_role('link',name='D3',exact=True).click()
                    page.wait_for_url('**/#backtests/report/'+report['trials'][2]['run_id'])
                    playwright.expect(page.get_by_role('region',name='Manage report')).to_contain_text('Compact report')
                else:
                    assert final['status']=='failed' and final['reason']=='invalid_schema'
                    assert client.get('/api/optimizations').json()['total']==4
                page.close()
                trace.append(dict(session=sid,status_at_close=after['status'],outcome=final['status'],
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
