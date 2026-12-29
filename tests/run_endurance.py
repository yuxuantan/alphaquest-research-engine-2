"""D25 one-shot qualification. Run with -u, never -O. No recurring starts."""
from contextlib import contextmanager, ExitStack, closing
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import shutil
import sqlite3
import subprocess
import sys
import time
from uuid import uuid4
from zoneinfo import ZoneInfo

import httpx
import psutil
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright

from alphaquest.app import create_app
from alphaquest.optimization_cache import engine_identity
from alphaquest.program_readiness import history
from overnight_campaign import prepare_all
from review_program_allocation import fixture
from test_market_research import upload as flat
from test_overnight import API, development, upload
from test_overnight_browser import launch, export, reopen
from test_research_program_browser import readback

HERE=Path(__file__).resolve().parent
HOURS=28800
GIB=1024**3
LOCAL=ZoneInfo('Asia/Singapore')


def stamp():
    now=datetime.now(timezone.utc)
    return dict(utc=now.isoformat(),local=now.astimezone(LOCAL).isoformat(),mono=time.monotonic())


def save(path,data):
    with path.open('x') as f:
        json.dump(data,f,indent=2,default=str)


def log(folder,event,**values):
    item=dict(**stamp(),event=event,**values)
    with (folder/'events.jsonl').open('a') as f:
        print(json.dumps(item),file=f)
    print(folder.name,item['utc'],event,values,flush=True)
    return item


def capacity(folder,rounds):
    spare=resource.getrlimit(resource.RLIMIT_NPROC)[0]-len(psutil.pids())
    mem=psutil.virtual_memory().available
    space=shutil.disk_usage(folder).free
    data=dict(**stamp(),engine=engine_identity(),cpus=os.cpu_count(),available=mem,
              free=space,spare=spare,busy_pct=psutil.cpu_percent(interval=1))
    save(folder/'capacity.json',data)
    assert spare>=100 and mem>=3*GIB and os.cpu_count()>=4,data
    assert space>(rounds*2.04+2.5)*GIB,data


@contextmanager
def chrome(errors):
    with sync_playwright() as runtime:
        browser=runtime.chromium.launch(channel='chrome',headless=True)
        try:
            yield browser
        finally:
            browser.close()
            assert not browser.is_connected()


class Portal:
    def __init__(self,root,mode):
        self.root=root
        self.mode=mode
        self.process=None
        self.client=None
        self.generation=0

    def start(self):
        self.generation+=1
        self.token=uuid4().hex
        with (self.root/'server.log').open('ab') as f:
            self.process=subprocess.Popen([sys.executable,'-u',str(HERE/'endurance_portal.py'),
                                           str(self.root),self.mode,self.token],stdout=f,stderr=f)
        log(self.root.parent,'spawn',role=self.root.name,pid=self.process.pid,mode=self.mode)
        port=self.root/(self.token+'.port')
        until=time.monotonic()+60
        while not port.exists() or not port.stat().st_size:
            if self.process.poll() is not None:
                return
            assert time.monotonic()<until
            time.sleep(.05)
        self.url='http://127.0.0.1:'+port.read_text()
        self.client=httpx.Client(base_url=self.url,timeout=90,trust_env=False)
        log(self.root.parent,'ready',role=self.root.name,pid=self.process.pid,url=self.url)

    def recover(self):
        code=self.process.poll()
        if code is None:
            return
        log(self.root.parent,'exit',role=self.root.name,pid=self.process.pid,code=code)
        assert self.mode=='fault' and self.generation<=3 and code==70+self.generation
        if self.client:
            self.client.close()
            self.client=None
        self.start()

    def close(self):
        if self.client:
            self.client.close()
        if self.process:
            (self.root/(self.token+'.stop')).touch()
            try:
                self.process.wait(45)
            except subprocess.TimeoutExpired:
                self.process.terminate()
                self.process.wait(30)
            log(self.root.parent,'shutdown',pid=self.process.pid,code=self.process.returncode)
            assert self.process.returncode==0

    def __enter__(self):
        try:
            self.start()
            assert self.client
            return self
        except BaseException:
            self.close()
            raise

    def __exit__(self,*args):
        self.close()


def setup(folder,n):
    ids={}
    for role in ('opening','program'):
        root=folder/role
        root.mkdir()
        os.environ['ALPHAQUEST_RESEARCH_SESSION_ROOT']=str(root)
        with TestClient(create_app(root/'datasets.sqlite3')) as c:
            if role=='opening':
                if n==1:
                    ids[role]=prepare_all(c)['dataset_id']
                else:
                    ids[role]=(upload(c,'equal') if n==2 else development(c))['id']
            elif n==1:
                raw=fixture()
                r=c.post('/api/datasets',params=dict(name='SYNTHETIC opposing losses',filename='control.csv',
                    symbol='NQ',source_timezone='America/Chicago',tick_size='0.25',point_value='20',
                    disclosure='metadata_only'),content=raw)
                assert r.status_code==201,r.text[:300]
                ids[role]=r.json()['id']
            else:
                ids[role]=flat(c)['id']
            assert not c.get(API+'/recurrence').json()
    os.environ.pop('ALPHAQUEST_RESEARCH_SESSION_ROOT')
    save(folder/'datasets.json',ids)
    return ids


def program_launch(browser,portal,data,rounds):
    page=browser.new_page(viewport=dict(width=1440,height=1250))
    page.set_default_timeout(90000)
    page.on('pageerror',lambda e:log(portal.root.parent,'pageerror',error=str(e)))
    page.goto(portal.url+'/#research')
    box=page.locator('#market-search')
    box.locator('summary').first.click()
    box.locator('[name=mode]').select_option('research-program-v1')
    box.locator('[name=source]').select_option(data)
    box.locator('[name=rounds]').select_option(str(rounds))
    box.locator('[name=seconds]').fill(str(HOURS))
    box.locator('[name=observe]').select_option(str(HOURS))
    box.locator('[name=limit]').fill('1500')
    box.locator('[name=development]').check()
    with page.expect_response(lambda r:r.url.endswith(API+'/preview')) as result:
        box.get_by_text('Preview market search').click()
    preview=result.value.json()
    save(portal.root/'preview.json',preview)
    assert result.value.ok and preview['budget']['calls']==0
    assert shutil.disk_usage(portal.root).free>preview['budget']['reserved_bytes']+2.5*GIB
    button=box.get_by_text(f'Authorize {12*rounds} executions and start')
    button.wait_for()
    box.screenshot(path=portal.root/'preview.png')
    with page.expect_response(lambda r:r.url.endswith(API) and r.request.method=='POST') as response:
        button.click()
    assert response.value.ok,response.value.text[:300]
    sid=response.value.json()['id']
    page.wait_for_url('**/#research/'+sid)
    page.close()
    return sid


def database(root):
    return closing(sqlite3.connect((root/'backtests.sqlite3').as_uri()+'?mode=ro',uri=True,timeout=5))


def progress(root):
    with database(root) as db:
        return db.execute("""SELECT id,status,json_extract(payload,'$.pending.stage'),
            json_extract(payload,'$.revision'),json_extract(payload,'$.usage.verified')
            FROM research_sessions WHERE status IN ('running','queued','draining')
            OR json_extract(payload,'$.parent_night') IS NULL""").fetchall()


def retained(folder):
    total=0
    for base,dirs,files in os.walk(folder):
        for name in files:
            try:
                total+=(Path(base)/name).stat().st_size
            except FileNotFoundError:
                continue
    return total


def observe(folder,portals,start):
    cpu={}
    previous=start
    disk_at=0
    psutil.cpu_percent()
    with (folder/'samples.jsonl').open('x',buffering=1) as f:
        while True:
            current=stamp()
            elapsed=current['mono']-start['mono']
            wall=(datetime.fromisoformat(current['utc'])-datetime.fromisoformat(start['utc'])).total_seconds()
            delta=current['mono']-previous['mono']
            assert 0<=delta<=90 and abs(wall-elapsed)<=5,(elapsed,wall,delta)
            procs=[]
            states={}
            for portal in portals:
                portal.recover()
                states[portal.root.name]=progress(portal.root)
                try:
                    parent=psutil.Process(portal.process.pid)
                    for p in [parent,*parent.children(recursive=True)]:
                        try:
                            with p.oneshot():
                                key=(p.pid,p.create_time())
                                t=p.cpu_times()
                                cpu[key]=t.user+t.system
                                procs.append([portal.root.name,p.pid,p.name(),p.status(),cpu[key],p.memory_info().rss])
                        except psutil.NoSuchProcess:
                            continue
                except psutil.NoSuchProcess:
                    portal.recover()
            if elapsed>=disk_at:
                current['retained']=retained(folder)
                disk_at=elapsed+300
            current.update(gap=delta,elapsed=elapsed,wall=wall,host_busy=psutil.cpu_percent(),
                           tree_cpu=sum(cpu.values()),rss=sum(p[-1] for p in procs),processes=procs,
                           free=shutil.disk_usage(folder).free,available=psutil.virtual_memory().available,
                           progress=states)
            print(json.dumps(current),file=f)
            previous=current
            if min(elapsed,wall)>=HOURS+10:  # include the final portal tick
                break
            active=any(row[1] in ('running','queued','draining') for rows in states.values() for row in rows)
            time.sleep(1 if active else 10)
    log(folder,'observed',wall=wall,elapsed=elapsed)


def evidence(portal,sid):
    root=portal.root
    c=portal.client
    path=API+'/'+sid
    r=c.get(path+'/report')
    assert r.status_code==200,r.text[:300]
    s=r.json()['session']
    blob=c.get(path+'/downloads/zip')
    blob.raise_for_status()
    (root/'morning.zip').write_bytes(blob.content)
    log(root.parent,'published',role=root.name,status=s['status'],sid=sid,usage=s['usage'])
    assert not c.get(API+'/recurrence').json()
    with database(root) as db:
        db.execute('BEGIN')
        value,seal=db.execute('SELECT payload,seal FROM research_observations WHERE session_id=?',(sid,)).fetchone()
        value=json.loads(value)
        save(root/'heartbeat.json',dict(summary=value,seal=seal,history=history(db,sid,value)))
        save(root/'reservations.json',db.execute('SELECT * FROM session_actions').fetchall())
    if root.name=='opening':
        export(c,root,'opening',s)
    else:
        r=c.get(path+'/readiness')
        save(root/'readiness.json',r.json())
        if s['night']['rounds']==10:
            check=c.post(API+'/preview',json=s['mandate'])
            save(root/'exhaustion.json',dict(status=check.status_code,body=check.json()))


def disabled(folder,ids,label):
    errors=[]
    with chrome(errors) as browser:
        for role,sid in ids.items():
            root=folder/role
            out=root/label
            out.mkdir()
            with Portal(root,'read') as portal:
                c=portal.client
                assert not c.get(API+'/settings').json()['enabled']
                s=c.get(API+'/'+sid).json()
                assert c.post(API+'/preview',json=s['mandate']).status_code==409
                if role=='opening':
                    reopen(browser,portal.url,out,'download',sid,errors)
                else:
                    readback(browser,portal.url,sid,out,errors,6*s['night']['rounds'])
                assert (out/'download.zip').read_bytes()==(root/'morning.zip').read_bytes()
                assert not c.get(API+'/recurrence').json()
                log(folder,label,role=role,sid=sid,unchanged=True,disabled=True)
    assert not errors,errors


def window(folder,n):
    folder.mkdir()
    rounds=2 if n==3 else 10
    capacity(folder,rounds)
    data=setup(folder,n)
    log(folder,'prepared',datasets=data)
    assert engine_identity()==json.loads((folder/'capacity.json').read_text())['engine']
    errors=[]
    with ExitStack() as stack:
        p=stack.enter_context(Portal(folder/'program','offline'))
        m=stack.enter_context(Portal(folder/'opening',{1:'signed',2:'offline',3:'fault'}[n]))
        with chrome(errors) as browser:
            program=program_launch(browser,p,data['program'],rounds)
            log(folder,'program',sid=program)
            opening=launch(browser,m.url,m.root,'opening',data['opening'],errors,
                           signed=n!=2,full=n==1,duration=HOURS)
            log(folder,'opening',sid=opening)
        ids=dict(program=program,opening=opening)
        save(folder/'sessions.json',ids)
        start=log(folder,'browser_closed',errors=errors)
        observe(folder,[p,m],start)
        for portal in (m,p):
            evidence(portal,ids[portal.root.name])
    log(folder,'browser_reopen')
    disabled(folder,ids,'readback')
    assert not any(json.loads(row)['event']=='pageerror' for row in (folder/'events.jsonl').read_text().splitlines())
    assert not errors,errors
    log(folder,'finished')


def main():
    if not __debug__ or sys.platform!='darwin':
        raise RuntimeError('Use ordinary Mac Python with assertions enabled.')
    os.environ.pop('ALPHAQUEST_CODEX_CLI',None)
    os.environ.pop('ALPHAQUEST_QUALIFICATION_SEED_LIBRARY',None)
    root=Path(sys.argv[1]).resolve()
    assert root.parent==HERE.parent/'build'
    commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
    if sys.argv[2:] == ['--signed-once']:
        assert Path(os.environ['D25_CLI']).is_file()
        root.mkdir()
        save(root/'run.json',dict(**stamp(),pid=os.getpid(),commit=commit))
        first_window=1
    elif sys.argv[2:] == ['--resume-offline']:
        assert (root/'signed.lock').exists()
        assert json.loads((root/'run.json').read_text())['commit']==commit
        first_window=2
        while first_window<=3 and (root/str(first_window)).exists():
            first_window+=1
        assert all(json.loads((root/str(i)/'events.jsonl').read_text().splitlines()[-1])['event']=='finished'
                   for i in range(1,first_window))
    else:
        raise ValueError('Require separate signed authorization or resume only untouched offline windows.')
    for n in range(first_window,4):
        window(root/str(n),n)
    first=root/'1'
    disabled(first,json.loads((first/'sessions.json').read_text()),'next-night')
    log(root,'complete')


if __name__=='__main__':
    main()
