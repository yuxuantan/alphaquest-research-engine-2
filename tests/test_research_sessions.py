"""M1 contract tests using the public portal and ordinary reports."""
from hashlib import sha256
import json
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from alphaquest.app import create_app
from session_fixtures import grid_request, reference, upload, wait_for

API = '/api/research-sessions'
REFERENCE = [
    (30, '-30.00', 'ff11fd78cd84c852259c4ed1062a5e878e11825bc050902324966569f0cbf1c9'),
    (24, '120.00', 'd1e476ebe43980528bc8e4ecca3ba8847a68f45f754a6b449bbdcb3df827d0a6'),
    (20, '20.00', '6397da2b10d6207657637c497fea5311fad5b08705ecf6a81501959d39008a4c'),
    (24, '72.00', '643a4de529c8ef41734155d42d48e437382b9b738b35547fe5799241efbd7afc'),
    (20, '-20.00', '468f0fd8109e33ef68b0cf05ec0fcd328da67ab659c4dafa20a29462881629ec'),
    (18, '54.00', 'd67af39b7ae453b1b1634c617a4b550c7ebad53c983c3d3ac4176dc11e8f2811')]


def mandate(dataset, workers=1):
    return dict(version='fixed-is-v1', purpose='Synthetic six-trial control', grid=grid_request(dataset, workers),
                executions=6, duration_seconds=180, reserve_seconds=15, worker_memory_mib=1024, storage_mib=64)


def prepare(client, plan):
    response = client.post(API+'/preview', json=plan)
    assert response.status_code == 200, response.text
    preview = response.json()
    return dict(request_id=str(uuid4()), preview_sha256=preview['preview_sha256'],
                mandate=plan, confirmed_executions=preview['budget']['executions'])


def start(client, body):
    response = client.post(API, json=body)
    assert response.status_code == 202, response.text
    return response.json()


@pytest.fixture
def portal(tmp_path, monkeypatch):
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT', str(tmp_path))
    with TestClient(create_app(tmp_path/'datasets.sqlite3')) as client:
        yield client, upload(client)


def results(client, job_id):
    items = client.get('/api/optimizations/'+job_id+'/results').json()['items']
    return [(x['parameters'], x['metrics'], sha256((client.app.state.runs.root/x['run_id']/'trades.csv').read_bytes()).hexdigest())
            for x in items]


def test_six_trials(portal):
    client, dataset = portal
    plan = mandate(dataset)
    assert client.get(API+'/settings').json()['datasets']
    manual = reference(client, plan['grid'])
    expected = results(client, manual['id'])
    assert [(m['trades_taken'], str(m['total_net_pnl']), h) for _,m,h in expected] == REFERENCE
    body = prepare(client, plan)
    session = start(client, body)
    assert start(client, body)['id'] == session['id']
    path = API+'/'+session['id']
    final = wait_for(client, path)
    assert final['status'] == 'complete', (final.get('reason'), final.get('report_error'))
    assert results(client, session['job_id']) == expected
    report = client.get(path+'/report')
    assert report.status_code == 200, report.text
    assert len(report.json()['trials']) == 6

def test_preview_boundaries_and_conflicts(portal, monkeypatch):
    from alphaquest import session_limits
    client, dataset = portal
    plan = mandate(dataset)
    for patch in (dict(executions=5), dict(storage_mib=14), dict(worker_memory_mib=511),
                  dict(duration_seconds=74), dict(executions=True), dict(model='unknown'),
                  dict(grid=dict(plan['grid'],automatic_prop=True)),dict(grid=dict(plan['grid'],reuse_results=True))):
        assert client.post(API+'/preview',json=dict(plan,**patch)).status_code == 422
    assert session_limits.execution_count(6,paired_stress=True) == 12
    exact = prepare(client, dict(plan,duration_seconds=75,storage_mib=15,worker_memory_mib=512))
    assert client.post(API,json=dict(exact,confirmed_executions=5)).status_code == 409
    assert client.post(API,json=dict(exact,preview_sha256='0'*64)).status_code == 409
    monkeypatch.setattr(session_limits,'HOST_FLOOR',10**20)
    assert client.post(API,json=exact).status_code == 422
    assert client.get(API).json()['total'] == 0


def test_worker_write_ceiling(tmp_path):
    from alphaquest.session_limits import bounded_output
    file = tmp_path/'test.csv'
    with bounded_output(tmp_path,4) as usage, file.open('wb') as target:
        target.write(b'1234')
        with pytest.raises(ValueError,match='quota'):
            target.write(b'5')
    assert file.read_bytes() == b'1234' and usage['worker_written_bytes'] == 4


def test_reservation_race(portal):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from alphaquest.research_sessions import reservation, ResearchConflict
    client, _ = portal
    barrier = Barrier(2)
    def offer(action):
        with client.app.state.runs.connect() as db:
            barrier.wait(timeout=5)
            db.execute('BEGIN IMMEDIATE')
            try:
                reservation(db,'synthetic',action,4,6)
            except ResearchConflict:
                return False
            return True
    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(offer,['a','b'])) == [False,True]


def test_protected_session_rejects(portal):
    client, dataset = portal
    r = client.post('/api/datasets/'+dataset['id']+'/research-reservations',json=dict(
        request_id=uuid4().hex,first_session='2026-01-05',last_session='2026-01-05',
        market_domain='CME:NASDAQ100',external_access='declared_not_inspected'))
    assert r.status_code == 201,r.text
    assert client.post(API+'/preview', json=mandate(dataset)).status_code == 409


def test_contention(portal):
    import time
    from alphaquest.prop.parallel import CAPACITY
    client, dataset = portal
    runtime = client.app.state.prop_analyses.runtime
    with runtime.reserve(CAPACITY,exact=True):
        session = start(client,prepare(client,mandate(dataset)))
        path = API+'/'+session['id']
        until = time.monotonic()+5
        while not client.get(path).json().get('waiting_for_workers'):
            assert time.monotonic()<until
            time.sleep(.02)
        assert runtime.occupied == CAPACITY and not client.get(path).json()['dispatches']
    assert wait_for(client,path)['status']=='complete'


@pytest.mark.parametrize('reason',['operator','deadline'])
def test_queued_stop_and_deadline(portal,monkeypatch,reason):
    from datetime import timedelta
    from alphaquest import research_sessions
    client, dataset = portal
    owner = client.app.state.sessions
    monkeypatch.setattr(owner.jobs.executor,'submit',lambda *args: None)
    body = prepare(client,mandate(dataset))
    session = start(client,body)
    assert client.post(API,json=dict(body,confirmed_executions=1)).status_code == 409
    assert client.post(API,json=dict(body,request_id=str(uuid4()))).status_code == 409
    path = API+'/'+session['id']
    assert client.post(path+'/stop',json={'revision':0}).status_code == 409
    if reason=='deadline':
        future = research_sessions.now()+timedelta(seconds=165)
        monkeypatch.setattr(research_sessions,'now',lambda:future)
        owner.tick()
    for _ in range(2):
        assert client.post(path+'/stop',json={'revision':1}).status_code == 200
    owner.execute(session['id'],1)
    final = wait_for(client,path)
    assert final['status']=='cancelled' and final['reason']==reason and not final['dispatches']
    assert final['usage']['released']==6
    assert client.get(path+'/report').json()['trials']==[]
    assert len(client.get(path+'/downloads/csv').content.splitlines())==1
    assert client.post('/api/optimizations/'+session['job_id']+'/resume').status_code==409


def test_manual_consumer_and_evidence(portal,monkeypatch):
    from threading import Event
    import io
    import zipfile
    client,dataset=portal
    state=client.app.state
    owner=state.sessions
    manual=grid_request(dataset)
    manual['sample_split'].update(is_end='2026-01-05',oos_start='2026-01-06')
    entered,release=Event(),Event()
    run=owner.jobs.run
    def paused(*args):
        entered.set()
        release.wait(timeout=10)
        return run(*args)
    monkeypatch.setattr(owner.jobs,'run',paused)
    control=client.post('/api/optimizations',json=manual).json()
    assert entered.wait(5)
    def selection():
        with state.runs.connect() as db:
            return [db.execute('SELECT * FROM '+table).fetchall() for table in ('research_plans','campaign_workflows','oos_attempts')]
    before=selection()
    body=prepare(client,mandate(dataset))
    first=start(client,body)
    assert client.delete('/api/optimizations/'+first['job_id']).status_code==409
    assert client.delete('/api/datasets/'+dataset['id']).status_code==409
    assert client.post(API+'/'+first['id']+'/stop',json={'revision':1}).is_success
    release.set()
    assert wait_for(client,'/api/optimizations/'+control['id'])['status']=='complete'
    original=results(client,control['id'])
    session=start(client,dict(body,request_id=str(uuid4())))
    assert session['job_id']!=first['job_id']
    path=API+'/'+session['id']
    assert wait_for(client,path)['status']=='complete'
    assert before==selection()
    report=client.get(path+'/report').json()
    with zipfile.ZipFile(io.BytesIO(client.get(path+'/downloads/zip').content)) as archive:
        assert archive.read('report.json')==client.get(path+'/downloads/json').content
        assert archive.read('trials.csv')==client.get(path+'/downloads/csv').content
    rid=report['trials'][0]['run_id']
    denial=client.delete('/api/backtests/'+rid)
    assert denial.status_code==409 and session['id'] in denial.text
    (state.runs.root/rid/'trades.csv').write_bytes(b'corrupt isolated child')
    for suffix in ('/report','/downloads/json','/downloads/zip'):
        assert client.get(path+suffix).status_code==409
    assert original==results(client,control['id'])
    assert client.get(API+'?offset=1&limit=1').json()['items'][0]['id']==first['id']

@pytest.mark.parametrize('boundary', ['intent','bound','changed','checkpoint','uncertain','published','settled','stopped'])
def test_restart_boundaries(tmp_path,monkeypatch,boundary):
    """Interrupt only the coordinator at actual durable boundaries, then start the app twice."""
    from threading import Event
    from alphaquest import research_sessions

    class Crash(BaseException):
        pass

    path=tmp_path/'datasets.sqlite3'
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT',str(tmp_path))
    with TestClient(create_app(path)) as client:
        owner=client.app.state.sessions
        dataset=upload(client)
        body=prepare(client,mandate(dataset))
        reached=Event()

        def crash(*args):
            reached.set()
            raise Crash()

        if boundary=='intent':
            create=owner.jobs.create
            def abort(*args,**kwargs):
                create(*args,**kwargs)
                raise ValueError('rollback before binding')
            with monkeypatch.context() as patch:
                patch.setattr(owner.jobs,'create',abort)
                assert client.post(API,json=body).status_code==422
            with owner.runs.connect() as db:
                for table in ('session_events','research_sessions','session_actions','optimizations'):
                    assert db.execute('SELECT COUNT(*) FROM '+table).fetchone()[0]==0
        if boundary in ('bound','intent','changed'):
            monkeypatch.setattr(owner,'enqueue',lambda *args:reached.set())
        elif boundary in ('checkpoint','uncertain'):
            dispatch=owner.dispatch
            def interrupt(job_id,trial,run_id):
                if trial==2:
                    if boundary=='uncertain':
                        dispatch(job_id,trial,run_id)
                    crash()
                return dispatch(job_id,trial,run_id)
            monkeypatch.setattr(owner,'dispatch',interrupt)
        elif boundary=='published':
            monkeypatch.setattr(owner,'settle',crash)
        elif boundary=='settled':
            monkeypatch.setattr(owner,'export',crash)
        elif boundary=='stopped':
            def stop_before_dispatch(job_id,trial,run_id):
                owner.stop(owner.deadlines[job_id][0],None)
                crash()
            monkeypatch.setattr(owner,'dispatch',stop_before_dispatch)
        session=start(client,body)
        sid=session['id']
        assert reached.wait(30)
        snapshot=owner.get(sid)
        if boundary=='changed':
            with client.app.state.store.connect() as db:
                db.execute("UPDATE dataset_chunks SET data=x'00' WHERE dataset_id=?",(dataset['id'],))
        if boundary in ('checkpoint','uncertain'):
            assert owner.jobs.get(session['job_id'])['completed_trials']==1
        if boundary=='published':
            assert owner.jobs.get(session['job_id'])['status']=='complete'
    expected={'changed':'failed','uncertain':'partial','stopped':'cancelled'}.get(boundary,'complete')
    for iteration in range(2):
        with TestClient(create_app(path)) as client:
            item=wait_for(client,API+'/'+sid)
            assert item['status']==expected, item.get('reason')
            assert item['deadline_utc']==session['deadline_utc']
            assert snapshot['dispatches'].items()<=item['dispatches'].items()
            assert item['job_id']==session['job_id']==start(client,body)['job_id']
            assert item['usage']['verified']=={'complete':6,'failed':0,'partial':1,'cancelled':0}[expected]
            assert item['usage']['uncertain']==int(boundary=='uncertain')
            assert client.get(API+'/'+sid+'/report').status_code==200
            assert client.get('/api/jobs?status=active').json()['total']==0
            with client.app.state.runs.connect() as db:
                assert db.execute('SELECT SUM(executions) FROM session_actions').fetchone()[0]==6
                assert db.execute('SELECT COUNT(*) FROM optimizations').fetchone()[0]==1
            if iteration:
                assert checks==item['checks']
            checks=item['checks']


def test_rollback_and_lease(tmp_path,monkeypatch):
    from alphaquest.research_sessions import root_lease
    path=tmp_path/'datasets.sqlite3'
    with TestClient(create_app(path)) as client:
        dataset=upload(client)
        plan=mandate(dataset)
        ordinary=reference(client,plan['grid'])
        before=results(client,ordinary['id'])
        assert client.post(API+'/preview',json=plan).status_code==409
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT',str(tmp_path))
    with TestClient(create_app(path)) as client:
        with pytest.raises(RuntimeError,match='owned'):
            with root_lease(tmp_path):
                pass
        body=prepare(client,plan)
        session=start(client,body)
        final=wait_for(client,API+'/'+session['id'])
        assert final['status']=='complete'
    monkeypatch.delenv('ALPHAQUEST_RESEARCH_SESSION_ROOT')
    with TestClient(create_app(path)) as client:
        assert client.post(API,json=dict(body,request_id=str(uuid4()))).status_code==409
        assert client.get(API+'/'+session['id']+'/report').is_success
        assert results(client,ordinary['id'])==before
        assert client.get('/api/jobs?kind=research_session').json()['total']==1

def test_failed_publication_has_no_false_claims(portal,monkeypatch):
    client,dataset=portal
    owner=client.app.state.sessions
    def unavailable(*args):
        raise ValueError('Injected failure at publication')
    monkeypatch.setattr(owner.jobs,'publish',unavailable)
    session=start(client,prepare(client,mandate(dataset)))
    path=API+'/'+session['id']
    final=wait_for(client,path)
    assert final['status']=='failed' and 'publication' in final['reason']
    assert final['usage']['uncertain']==1 and final['usage']['released']==5
    assert client.get(path+'/report').json()['trials']==[]
    (owner.root/session['id']/'trials.csv').write_bytes(b'changed')
    assert client.get(path+'/downloads/zip').status_code==409
