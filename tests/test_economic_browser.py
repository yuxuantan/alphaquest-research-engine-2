"""D20 offline operator workflow, including a complete server restart."""
from contextlib import contextmanager
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import threading
import time
from zipfile import ZipFile

import psutil
from fastapi.testclient import TestClient
from alphaquest.app import create_app
from test_discovery_browser import server,browser,playwright
from test_economic_research import API,development,high_amplitude,run,recipe
from economic_campaign import history,qualified,ok


@contextmanager
def sample(root,measurements,label):
    stop=threading.Event()
    proc=psutil.Process()
    cpu={}
    rss=[]
    def collect():
        while not stop.is_set():
            total=0
            for p in [proc,*proc.children(recursive=True)]:
                try:
                    total+=p.memory_info().rss
                    t=p.cpu_times()
                    elapsed=t.user+t.system
                    cpu.setdefault(p.pid,[elapsed,elapsed])[1]=elapsed
                except (psutil.NoSuchProcess,psutil.AccessDenied):
                    continue
            rss.append(total)
            stop.wait(.3)
    def disk():
        return sum(f.stat().st_size for f in root.rglob('*') if f.is_file())
    size=disk()
    start=time.monotonic()
    thread=threading.Thread(target=collect)
    thread.start()
    try:yield
    finally:
        stop.set()
        thread.join()
        measurements[label]=dict(seconds=round(time.monotonic()-start,3),peak_tree_rss_bytes=max(rss),
            observed_cpu_seconds=round(sum(b-a for a,b in cpu.values()),2),retained_delta_bytes=disk()-size,
            root_bytes=disk(),free_bytes=psutil.disk_usage(str(root)).free)


def reopen(browser,url,sid,errors):
    page=browser.new_page(viewport=dict(width=1440,height=1100))
    page.set_default_timeout(35000)
    page.on('pageerror',lambda error:errors.append(str(error)))
    page.goto(url+'/#jobs?kind=research_session')
    page.locator(f'#jobs-rows tr[data-job-id="{sid}"] a').click()
    page.get_by_role('link',name='Open research session').click()
    panel=page.locator('#economics')
    panel.locator(':scope > summary').click()
    return page,panel


def test_operator(browser,tmp_path,monkeypatch):
    monkeypatch.delenv('ALPHAQUEST_CODEX_CLI',raising=False)
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT',str(tmp_path))
    out=Path(os.getenv('M7_EVIDENCE',tmp_path.parent/'review'))
    out.mkdir(parents=True,exist_ok=True)
    measures={}
    errors=[]
    keys={}
    with server(tmp_path) as (url,c):
        with sample(tmp_path,measures,'development'):
            parent,sid=development(c)
            unsupported=run(c,recipe(parent,target_ticks=4))['session']['id']
        page,panel=reopen(browser,url,unsupported,errors)
        panel.get_by_text('Save generated IS source').click()
        panel.get_by_text('No saved scaling declaration',exact=False).wait_for()
        panel.screenshot(path=out/'unsupported.png')
        (out/'unsupported.zip').write_bytes(c.get(API+'/'+unsupported+'/downloads/zip').content)
        page.close()
        path=API+'/'+sid+'/economics'
        page,panel=reopen(browser,url,sid,errors)
        panel.get_by_text('Save generated IS source').click()
        panel.get_by_text('Open generated backtest').click()
        page.get_by_text('Review development economics').wait_for()
        assert page.locator('#report-run-oos').is_hidden()
        page.screenshot(path=out/'backtest.png')
        page.get_by_text('Review development economics').click()
        panel.locator(':scope > summary').click()
        panel.locator('[name=cost]').fill('200')
        panel.locator('[name=time]').fill('15')
        panel.locator('[name=minimum]').fill('2000')
        def check():
            with page.expect_response(lambda r:r.url.endswith('/economics/preview')) as event:
                panel.get_by_text('Check economic sources').click()
            r=event.value
            assert r.ok,r.text()[:500]
            return r.json()
        with sample(tmp_path,measures,'generated'):
            preview=check()
            panel.get_by_text('Authorize and run').wait_for()
            panel.screenshot(path=out/'preview.png')
            with page.expect_response(lambda r:r.url.endswith('/economics') and r.request.method=='POST') as response:
                panel.get_by_text('Authorize and run').click()
            assert response.value.ok,response.value.text()[:400]
            keys['generated']=response.value.json()['id']
            panel.get_by_text('Download economic report').wait_for()
            page.close()
            wait(c,path,keys['generated'])
        page,panel=reopen(browser,url,sid,errors)
        panel.get_by_role('button',name='Exploratory IS',exact=False).click()
        panel.get_by_text('Download economic report').wait_for()
        panel.locator('.report').screenshot(path=out/'generated.png')
        assert panel.get_by_text('economic rejection',exact=True).count()==2
        page.close()
    with TestClient(create_app(tmp_path/'datasets.sqlite3')) as c:
        with sample(tmp_path,measures,'campaign'):
            sources=qualified(c)
    with server(tmp_path) as (url,c):
        for kind in ['contribution','qualified']:
            page,panel=reopen(browser,url,sid,errors)
            panel.locator('[name=route]').select_option(kind)
            playwright.expect(panel.locator('[name=candidate] option')).to_have_count(2,timeout=60000)
            if kind=='qualified':
                panel.locator('[name=emax]').fill('3')
                panel.locator('[name=fmax]').fill('3')
            else:
                panel.locator('[name=fee]').fill('80')
                panel.locator('[name=activation]').fill('20')
            with sample(tmp_path,measures,kind):
                preview=check()
                panel.get_by_text('Authorize and run').wait_for()
                panel.screenshot(path=out/(kind+'-check.png'))
                with page.expect_response(lambda r:r.url.endswith('/economics') and r.request.method=='POST') as response:
                    panel.get_by_text('Authorize and run').click()
                assert response.value.ok,response.value.text()[:400]
                keys[kind]=response.value.json()['id']
                panel.get_by_text('Download economic report').wait_for()
                page.wait_for_load_state('networkidle')
                page.close()
                wait(c,path,keys[kind],parent=True)
        original={kind:ok(c.get(path+'/'+key,timeout=60)) for kind,key in keys.items()}
        mc=original['qualified']['mandate']['source']['statistical_evidence']['monte_carlo']
        (out/'campaign-mc.zip').write_bytes(c.get(mc,timeout=60).content)
    with server(tmp_path) as (url,c):
        for kind,key in keys.items():
            page,panel=reopen(browser,url,sid,errors)
            panel.get_by_role('button',name=key[:8],exact=False).click()
            panel.get_by_text('Download economic report').wait_for()
            with page.expect_download() as download:
                panel.get_by_text('Download economic report').click()
            target=out/(kind+'.json')
            download.value.save_as(target)
            report=json.loads(target.read_bytes())
            assert report==original[kind] and report['status']=='complete'
            if kind=='qualified':
                # One of the 5,000 acquisitions remains unfunded at 90 days.
                playwright.expect(panel.locator('.report')).to_contain_text('99.98%')
            panel.locator('.report').screenshot(path=out/(kind+'.png'))
            page.close()
            proofs={phase+'-'+role:value[role]['proof'] for phase,value in report['phases'].items()
                    for role in ('is','oos') if role in value}
            if 'proof' in report:proofs['native']=report['proof']
            for label,proof in proofs.items():
                archive=c.get(proof['download'],timeout=60).content
                assert sha256(archive).hexdigest()==proof['archive_sha256']
                with ZipFile(io.BytesIO(archive)) as z:
                    assert z.testzip() is None
                    assert sha256(z.read('report.json')).hexdigest()==proof['sha256']
                (out/(kind+'-'+label+'.zip')).write_bytes(archive)
        for label,id in [('recipe',sid),('study',original['generated']['mandate']['source']['proof']['study']['id'])]:
            (out/(label+'.zip')).write_bytes(c.get(API+'/'+id+'/downloads/zip').content)
        (out/'capacity.json').write_text(json.dumps(measures,indent=2))
        (out/'SYNTHETIC-control.csv').write_bytes(high_amplitude())
        (out/'SYNTHETIC-pair.csv').write_bytes(history())
        assert not errors,errors


def wait(c,path,key,parent=False):
    end=time.monotonic()+480
    while True:
        if parent:
            data=ok(c.get('/api/prop-sim/'+key,timeout=60))
            if data.get('portfolio'):
                job=data['portfolio']['job']
                if job['status']=='complete':break
                assert job['status'] in ('queued','running'),job
            else:
                phases=data['automation']['phases']
                if all(p['stage']=='complete' for p in phases.values()):break
                assert not any(p['stage'] in ('error','cancelled','no_eligible_candidates') for p in phases.values()),phases
        else:
            status=ok(c.get(path+'/'+key))['status']
            if status=='complete':break
            assert status in ('running','queued')
        assert time.monotonic()<end
        time.sleep(.5)
