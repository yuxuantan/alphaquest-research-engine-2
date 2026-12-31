"""AT57. Generated workspaces, no provider sign-in, network or real user credentials."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
import json
from threading import Barrier
import time
from uuid import uuid4

from fastapi.testclient import TestClient
import httpx
import pytest

from alphaquest.app import create_app
from scripts.aq_drive import Blocked, cipher
from scripts.aq_drive.chain import Chain
from scripts.aq_drive.google import Drive, SCOPE, TOKEN, UPLOAD
from scripts.aq_drive.portal import managed
from scripts.aq_drive.workspace import enroll, profile
from test_research_program import API, start, prepare, program
from test_multi_year_research import source


class Memory:
    def __init__(self):
        self.data = {}

    def read(self,key):
        return self.data[key]

    def save(self,key,value):
        self.data[key]=value


class FakeDrive:
    def __init__(self, other=None):
        self.vault = Memory()
        self.files = {} if not other else other.files
        self.account = 'test-account'
        self.used = 0
        self.online = True
        self.barrier = None
        self.lose = None

    def about(self):
        if not self.online:
            raise OSError('offline')
        return dict(account=self.account,used=self.used,limit=15_000_000_000)

    def generate(self):
        return uuid4().hex

    folder = generate

    def upload(self,key,folder,stream,size):
        if self.barrier:
            self.barrier.wait(timeout=5)
        raw = stream.read()
        assert len(raw)==size
        self.files.setdefault(key,(folder,raw))
        if self.lose=='archive' and size>16384 or self.lose=='record' and size<=16384:
            self.lose = None
            raise OSError('lost response')

    def metadata(self,key):
        if key in self.files:
            folder,data=self.files[key]
            return dict(size=len(data),parents=[folder],sha256Checksum=sha256(data).hexdigest())

    def download(self,key,dst,size):
        dst.write(self.files[key][1])


@pytest.fixture
def pair(tmp_path,monkeypatch):
    monkeypatch.delenv('ALPHAQUEST_CODEX_CLI',raising=False)
    # Only bypass checkout location for generated pytest workspaces.
    monkeypatch.setattr('scripts.aq_drive.workspace.REPO',tmp_path/'unrelated')
    seed = tmp_path/'seed'
    root = seed/'library'
    root.mkdir(parents=True)
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT',str(root))
    with TestClient(create_app(root/'datasets.sqlite3')) as c:
        source(c)
    monkeypatch.delenv('ALPHAQUEST_RESEARCH_SESSION_ROOT')
    a = FakeDrive()
    x = enroll(tmp_path/'one',a,source=seed)
    x.initialize()
    y = enroll(tmp_path/'two',FakeDrive(a),pairing=x.pairing())
    return x,y


def test_race():
    a = FakeDrive()
    b = FakeDrive(a)
    a.barrier=b.barrier=Barrier(2)
    chains = [Chain(d,'rootid','folderid',d.account,b'q'*32,str(i)) for i,d in enumerate([a,b])]
    def claim(c):
        try:
            c.append('claim')
            return True
        except Blocked:
            return False
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sum(pool.map(claim,chains))==1
    assert len(a.files)==1
    for c in chains:
        c.refresh()
    assert chains[0].tip==chains[1].tip


def test_switch_and_fence(pair):
    x,y=pair
    one = x.activate()
    assert len(x.chain.records)==4
    with pytest.raises(Blocked,match='other machine'):
        y.activate()
    (one/'notes').mkdir()
    (one/'notes/decision.txt').write_text('synthetic decision 241')
    x.publish(True)
    assert all(b'synthetic decision 241' not in data and not data.startswith(b'PK')
               for folder,data in x.chain.drive.files.values())
    two = y.activate()
    assert (two/'notes/decision.txt').read_text()=='synthetic decision 241'
    with pytest.raises(Blocked):
        x.activate()
    y.publish(True)
    assert x.activate()!=one
    assert x.chain.tip['head']['generation']==3
    recovered = x.recover(1)
    assert (x.home/recovered/'library/datasets.sqlite3').is_file()
    assert x.chain.tip['head']['generation']==3


@pytest.mark.parametrize('lost',['record','archive'])
def test_restart_after_lost_response(pair,lost):
    x,y=pair
    x.activate()
    x.chain.drive.lose=lost
    with pytest.raises(OSError):
        x.publish(True)
    assert x.state['pending']['sha256']
    with pytest.raises(Blocked):
        y.activate()
    restarted = profile(x.home,x.chain.drive)
    restarted.resume()
    assert y.activate().is_dir()
    assert len([r for r in y.chain.records if r['action']=='publish'])==2


def test_offline_quota_and_identity(pair):
    x,y=pair
    d=x.chain.drive
    d.account='wrong'
    with pytest.raises(Blocked,match='Wrong Drive'):
        x.activate()
    d.account='test-account'
    x.activate()
    d.used=12_000_000_000
    with pytest.raises(Blocked,match='Storage limit'):
        x.publish(True)
    assert x.local(2).exists()
    d.online=False
    with pytest.raises(OSError):
        x.resume()
    with pytest.raises(Blocked):
        y.activate()
    d.online=True
    d.used=0
    x.resume()
    assert y.activate().is_dir()


def test_missing_history_and_bad_ciphertext(pair):
    x,y=pair
    d=x.chain.drive
    key=x.chain.tip['head']['file']
    folder,raw=d.files[key]
    d.files[key]=(folder,raw[:-1])
    with pytest.raises(Blocked,match='encrypted'):
        y.activate()
    with pytest.raises(Blocked,match='encrypted'):
        x.activate()
    d.files[key]=(folder,raw)
    del d.files[x.chain.root]
    with pytest.raises(Blocked,match='missing'):
        profile(y.home,y.chain.drive).activate()


def test_lost_release_ack_after_other_device_published(pair,monkeypatch):
    x,y=pair
    x.activate()
    append=x.chain.append
    def interrupt(action,*args):
        if action=='release':
            x.chain.drive.lose='record'
        append(action,*args)
    monkeypatch.setattr(x.chain,'append',interrupt)
    with pytest.raises(OSError):
        x.publish(True)
    assert x.state['release'] and x.state['pending'] is None
    y.activate()
    y.publish(False)
    restarted=profile(x.home,x.chain.drive)
    restarted.resume()
    assert restarted.state['active'] is None
    assert restarted.chain.tip==y.chain.tip and y.chain.tip['owner']==y.chain.device


@pytest.mark.parametrize('size',[0,12,cipher.BLOCK,cipher.BLOCK+1])
def test_envelopes(size):
    raw=BytesIO()
    cipher.seal(b'j'*32,b'id',BytesIO(b'x'*size),raw)
    value=raw.getvalue()
    out=BytesIO()
    cipher.unseal(b'j'*32,b'id',BytesIO(value),out)
    assert out.getvalue()==b'x'*size
    for key,ctx,bad in [(b'k'*32,b'id',value),(b'j'*32,b'else',value),
                        (b'j'*32,b'id',value[:-1]),(b'j'*32,b'id',value+b'x')]:
        with pytest.raises(Blocked):
            cipher.unseal(key,ctx,BytesIO(bad),BytesIO())


def test_resume_transport(monkeypatch):
    monkeypatch.setattr('scripts.aq_drive.google.time.sleep',lambda _:None)
    ranges=[]
    def send(req):
        if str(req.url)==TOKEN:
            return httpx.Response(200,json=dict(scope=SCOPE,expires_in=3600,access_token='synthetic'))
        assert req.headers['Authorization']=='Bearer synthetic'
        if req.method=='POST':
            return httpx.Response(200,headers={'Location':UPLOAD+'?upload_id=abc'})
        ranges.append(req.headers['Content-Range'])
        if len(ranges)==1:
            raise httpx.ReadTimeout('interrupted')
        if len(ranges)==2:
            return httpx.Response(308,headers={'Range':'bytes=0-2'})
        assert req.content==b'def'
        return httpx.Response(200)
    vault=Memory()
    vault.save('oauth',json.dumps(dict(account='test',refresh_token='dummy')))
    d=Drive(vault,client=httpx.Client(transport=httpx.MockTransport(send)))
    d.upload('randomid','folderid',BytesIO(b'abcdef'),6)
    assert ranges==['bytes 0-5/6','bytes */6','bytes 3-5/6']


def settled(c):
    for _ in range(1000):
        status = c.get('/storage/status').json()
        if not status['working']:
            assert not status['error'],status
            return status
        time.sleep(.05)
    raise AssertionError('Timed out')


def test_autosave_no_browser(pair):
    x,y=pair
    with TestClient(managed(x,.1),base_url='http://127.0.0.1') as c:
        assert settled(c)['active']
        assert 'Research storage' in c.get('/').text
        assert c.post('/storage/release').status_code==403
        assert c.post(API+'/recurrence',json={}).status_code==409
        assert c.post(API,json={'mandate':{'development_only':False}}).status_code==409
        assert c.post('/api/datasets',json={}).status_code==409
        assert c.get('/storage/status',headers={'Host':'example.org'}).status_code==403
        d=c.get('/api/datasets').json()[0]
        m=program(d,discovery='qualified',first_month='2023-07',training_end_month='2023-10',
                  last_month='2023-12',controls='matched',null_runs=19)
        body=prepare(c,m)
        x.chain.drive.online=False
        assert c.post(API,json=body).status_code==409
        x.chain.drive.online=True
        sid=start(c,body)['id']
        for _ in range(300):
            if len(x.chain.records)>=6:
                break
            time.sleep(.1)
        assert len(x.chain.records)==6
        assert not settled(c)['active']
        assert c.get(API).status_code==409
    with TestClient(managed(y,.1),base_url='http://127.0.0.1') as c:
        assert settled(c)['active']
        report=c.get(API+'/'+sid+'/report').json()
        assert report['session']['records']['assessment']['review']['verdict']=='REJECT'
        assert len(c.get(API+'/inventory').json()['rows'])==30
        assert c.get(API).json()['total']==1
        assert c.get(API+'/'+sid+'/downloads/zip').content.startswith(b'PK')

def test_desktop_pkce_and_denied_scopes():
    from base64 import urlsafe_b64encode
    from threading import Thread
    from urllib.parse import urlsplit, parse_qs
    from scripts.aq_drive.google import authorization
    observed={}
    def browser(url):
        params=parse_qs(urlsplit(url).query)
        assert params['scope']==[SCOPE] and params['code_challenge_method']==['S256']
        observed['challenge']=params['code_challenge'][0]
        def redirect():
            with httpx.Client(trust_env=False) as c:
                endpoint=params['redirect_uri'][0]
                observed['wrong']=c.get(endpoint,params=dict(code='bad',state='untrusted')).status_code
                observed['ok']=c.get(endpoint,params=dict(code='fake',state=params['state'][0])).status_code
        observed['thread']=Thread(target=redirect)
        observed['thread'].start()
        return True
    result=authorization(dict(client_id='demo',client_secret='fake'),launch=browser,timeout=5)
    observed['thread'].join()
    assert observed['wrong']==400 and observed['ok']==200
    assert result['code']=='fake'
    assert urlsafe_b64encode(sha256(result['code_verifier'].encode()).digest()).rstrip(b'=').decode()==observed['challenge']
    d=Drive(Memory(),client=httpx.Client(transport=httpx.MockTransport(lambda req:
        httpx.Response(200,json=dict(scope='https://www.googleapis.com/auth/drive')))))
    with pytest.raises(Blocked,match='scope'):
        d.token({})


def test_no_bearer_redirect():
    def send(req):
        assert req.url.host=='www.googleapis.com'
        return httpx.Response(200,headers={'Location':'https://example.org/upload/drive/v3/files'})
    d=Drive(Memory(),client=httpx.Client(transport=httpx.MockTransport(send)))
    d.expiry=float('inf')
    with pytest.raises(Blocked,match='destination'):
        d.upload('slotid','folderid',BytesIO(b'123'),3)


def test_replay_cannot_release_wrong_owner(pair):
    x,y=pair
    x.activate()
    x.publish(True)
    y.activate()
    with pytest.raises(Blocked,match='ownership'):
        x.publish(True)
    assert y.chain.tip['owner']==y.chain.device


def test_offline_handoff_retains_owner_and_retries(pair):
    x,y=pair
    cmd={'X-AQ-Storage':'1'}
    with TestClient(managed(x,.1),base_url='http://127.0.0.1') as c:
        assert settled(c)['active']
        x.chain.drive.online=False
        assert c.post('/storage/release',headers=cmd).status_code==202
        for _ in range(100):
            if c.get('/storage/status').json()['pending']:
                break
            time.sleep(.03)
        assert x.state['intent']=='release'
        for _ in range(200):
            if not c.get('/storage/status').json()['working']:
                break
            time.sleep(.03)
        assert x.local(2).is_file() and x.state['pending']['sha256']
        with pytest.raises(Blocked):
            y.activate()
    x.chain.drive.online=True
    with TestClient(managed(profile(x.home,x.chain.drive),.1),base_url='http://127.0.0.1') as c:
        assert not settled(c)['active']
    assert y.activate().is_dir()
    assert y.chain.tip['head']['generation']==2

def test_completed_session_survives_supervisor_restart(pair):
    x,y = pair
    with TestClient(managed(x,.1),base_url='http://127.0.0.1') as c:
        assert settled(c)['active']
        # Stop just the polling loop so the session settles before the next launch.
        c.app.state.supervisor.stopping=True
        d=c.get('/api/datasets').json()[0]
        m=program(d,discovery='qualified',first_month='2023-07',training_end_month='2023-10',
                  last_month='2023-12',controls='matched',null_runs=19)
        sid=start(c,prepare(c,m))['id']
        for _ in range(300):
            if c.get(API+'/'+sid+'/report').status_code==200:
                break
            time.sleep(.1)
        assert c.get(API+'/'+sid+'/report').status_code==200
    with TestClient(managed(profile(x.home,x.chain.drive),.1),base_url='http://127.0.0.1') as c:
        for _ in range(300):
            status=c.get('/storage/status').json()
            if status['phase']=='Ready for handoff':
                break
            time.sleep(.1)
        assert status['phase']=='Ready for handoff',status
        assert len(status['history'])==2
    assert y.activate().is_dir()


def test_newer_generation_during_open_remains_unclaimed(pair,monkeypatch):
    x,y = pair
    begin = x.begin
    def race(expected):
        y.activate()
        y.publish(True)
        begin(expected)
    monkeypatch.setattr(x,'begin',race)
    with pytest.raises(Blocked,match='newer generation'):
        x.activate()
    assert x.chain.tip['owner'] is None and x.chain.tip['head']['generation']==2


def test_mac_windows_handoff_guard(pair,monkeypatch,tmp_path):
    from scripts.aq_drive import compatibility as bridge
    from scripts import research_backup as snapshots
    from alphaquest.optimization_cache import digest
    from copy import deepcopy
    x,y=pair
    old=bridge.engine_provenance()
    real=snapshots.runtime()
    local=deepcopy(old)
    local[0]=old[0].split()[0]+' (other build)'
    local[2]=[(name.replace('\\','/'),value) for name,value in reversed(old[2])]
    foreign=dict(real,platform='darwin' if real['platform']=='win32' else 'win32',engine=digest(local))
    monkeypatch.setattr(snapshots,'runtime',lambda:foreign)
    monkeypatch.setattr(bridge,'engine_provenance',lambda:local)
    with pytest.raises(ValueError,match='Runtime mismatch'):
        y.activate()
    assert not x.chain.tip['owner']
    if x.chain.tip['head']['portable'] is None:
        pytest.skip('Requires the reference Python backend')
    y.allow_platform=True
    assert y.activate().is_dir()
    assert not bridge.migration_allowed(real,bridge.fingerprint(old),dict(foreign,lock='wrong'),local)
    for index in (1,2,3):
        wrong=deepcopy(local)
        if index==3:
            wrong[3]['name']='compiled'
        else:
            wrong[index].append(('unexpected','extra'))
        assert not bridge.migration_allowed(real,bridge.fingerprint(old),dict(foreign,engine=digest(wrong)),wrong)
