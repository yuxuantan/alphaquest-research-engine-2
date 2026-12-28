"""Normal Research workflow, publication, recovery, permissions and measured memory."""
from decimal import Decimal
import json
from threading import Event

from fastapi.testclient import TestClient
import pytest

from alphaquest.app import create_app
from event_study_fixtures import upload
from session_fixtures import wait_for
from test_event_study import mandate
from test_research_sessions import API, portal, prepare, start


def run(client, plan):
    body = prepare(client, plan)
    session = start(client,body)
    path = API+'/'+session['id']
    final = wait_for(client,path)
    assert final['status']=='complete',final
    assert start(client,body)['id']==final['id']
    r=client.get(path+'/report')
    assert r.status_code==200,r.text
    return r.json()


def test_study(portal):
    c,_ = portal
    data=upload(c,'three')
    plan=mandate(data)
    body=prepare(c,plan)
    assert c.post(API,json=dict(body,confirmed_executions=1)).status_code==409
    report=run(c,plan)
    s=report['session']
    assert s['usage']['verified']==1 and not s['job_id']
    assert report['summary']['primary']['pairs']==3
    assert Decimal(report['summary']['primary']['net_usd']['total'])==1
    assert c.post(API,json=body).status_code==409
    assert c.post(API,json=dict(body,request_id=s['request_id'],mandate=dict(plan,purpose='change'))).status_code==409
    assert c.delete('/api/datasets/'+data['id']).status_code==409
    path=API+'/'+s['id']
    for kind in ['csv','zip','json','matches','sessions','exclusions']:
        assert c.get(path+'/downloads/'+kind).is_success
    copy=run(c,dict(plan,purpose='rename',commission='0.5'))
    assert copy['original']['id']==s['id']
    assert not copy['session']['dispatches'] and not copy['session']['usage']['verified']
    assert copy['original']['projection']['action']=='hold'
    changed=c.post(API+'/preview',json=dict(plan,commission='1')).json()
    assert not changed['reuse'] and changed['previous_design']['id']==s['id']
    assert c.get('/api/optimizations').json()['total']==0
    (c.app.state.sessions.root/s['id']/'events.csv').write_text('corrupt')
    assert c.get(path+'/report').status_code==409
    assert c.post(API+'/preview',json=plan).status_code==409


def test_reserved_and_invisible_history(portal):
    from test_research_access import reservation_request
    c,_=portal
    data=upload(c,'three')
    plan=mandate(data)
    before=c.post(API+'/preview',json=plan).json()
    owner=c.app.state.sessions
    with owner.runs.connect() as db:
        for role in ('validation','oos','final','unknown'):
            db.execute('INSERT INTO research_sessions VALUES (?,?,NULL,?,?,?)',
                       (role,role,'0','complete','{"secret":"hidden"}'))
            db.execute('INSERT INTO event_studies VALUES (?,?,?,?,?,?)',
                       (role,role,data['sha256'],before['experiment_sha256'],None,'never read'))
    assert c.post(API+'/preview',json=plan).json()==before
    path='/api/datasets/'+data['id']+'/research-reservations'
    for day in ['2026-04-14','2026-04-06']:
        r=c.post(path,json=dict(reservation_request(),first_session=day,last_session=day))
        assert r.status_code==201,r.text
        if day=='2026-04-14':
            assert c.post(API+'/preview',json=plan).json()==before
    assert c.post(API+'/preview',json=plan).status_code==409


def test_stop_contention_and_deadline(portal,monkeypatch):
    from alphaquest.prop.parallel import CAPACITY
    import time
    c,_=portal
    owner=c.app.state.sessions
    m=mandate(upload(c,'three'))
    with owner.jobs.prop_analyses.runtime.reserve(CAPACITY,exact=True):
        sid=start(c,prepare(c,m))['id']
        path=API+'/'+sid
        for _ in range(100):
            if owner.get(sid).get('waiting_for_workers'):
                break
            time.sleep(.03)
        assert owner.get(sid)['waiting_for_workers']
        assert c.post(path+'/stop',json={'revision':1}).status_code==409
        owner.deadlines[sid]=(sid,time.monotonic()-1)
        owner.tick()
        assert wait_for(c,path)['reason']=='deadline'
        assert owner.get(sid)['usage']['released']==1
    import alphaquest.event_sessions as sessions
    ready,release=Event(),Event()
    original=sessions.selected
    def pause(*args):
        ready.set()
        assert release.wait(10)
        return original(*args)
    monkeypatch.setattr(sessions,'selected',pause)
    sid=start(c,prepare(c,m))['id']
    assert ready.wait(10)
    path=API+'/'+sid
    assert c.post(path+'/stop',json=dict(revision=owner.get(sid)['revision'])).json()['status']=='draining'
    release.set()
    assert wait_for(c,path)['status']=='cancelled'
    assert c.get(path+'/report').json()['summary'] is None


@pytest.mark.parametrize('phase',['queued','dispatched','renamed'])
def test_recovery(tmp_path,monkeypatch,phase):
    from alphaquest import event_sessions
    from alphaquest.research_sessions import save
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT',str(tmp_path))
    db=tmp_path/'datasets.sqlite3'
    with TestClient(create_app(db)) as c:
        owner=c.app.state.sessions
        reached=Event()
        with monkeypatch.context() as patch:
            if phase=='renamed':
                def interrupt(owner,session):
                    with owner.runs.connect() as conn:
                        raw,=conn.execute('SELECT payload FROM event_publication').fetchone()
                    event_sessions.evidence.write_report(owner,session,json.loads(raw))
                    reached.set()
                patch.setattr(event_sessions,'publish',interrupt)
            else:
                patch.setattr(owner,'enqueue',lambda s:None)
            s=start(c,prepare(c,mandate(upload(c,'three'))))
            if phase=='renamed':
                assert reached.wait(15)
            if phase=='dispatched':
                s.update(status='running',dispatches={'study':s['experiment_sha256']})
                with owner.runs.connect() as conn:
                    save(conn,s,'study_dispatched')
        path=API+'/'+s['id']
    with TestClient(create_app(db)) as c:
        final=wait_for(c,path)
        assert final['deadline_utc']==s['deadline_utc']
        assert final['usage']['uncertain']==int(phase=='dispatched')
        assert final['status']==('failed' if phase=='dispatched' else 'complete')
        assert len([e for e in final['events'] if e['event']=='study_dispatched'])==1
        original=c.get(path+'/downloads/zip')
        assert original.is_success
    monkeypatch.delenv('ALPHAQUEST_RESEARCH_SESSION_ROOT')
    with TestClient(create_app(db)) as c:
        assert c.get(path+'/downloads/zip').content==original.content
        assert c.post(API+'/preview',json=s['mandate']).status_code==409


def test_m3_link_and_exact_reconstruction(portal):
    from discovery_fixture import upload as opening
    from test_discovery_sessions import plan,run as discover
    c,_=portal
    data=opening(c)
    discover(c,plan(c,data))
    parent=discover(c,plan(c,data,second=True))
    revision=parent['decisions'][0]['revision']
    original=API+'/'+parent['id']
    archive=c.get(original+'/downloads/zip').content
    m=mandate(data,trigger='inside_range',latest='09:10',parent=revision)
    assert c.post(API+'/preview',json=dict(m,latest='09:15')).status_code==409
    report=run(c,m)
    assert report['summary']['result']=='inconclusive'
    assert c.get(original+'/studies').json()[revision][0]['id']==report['session']['id']
    assert c.get(original+'/downloads/zip').content==archive
    direct=run(c,mandate(data,trigger='below_vwap'))
    assert direct['session']['study']['rule_id']=='3607f4c7e38e0ff1efe93fd6ac0d9b824b7cd5f5590e169a3babb8de1344ff34'
    assert direct['summary']['primary']['pairs']==0
    assert direct['summary']['result']=='inconclusive'
    assert direct['session']['usage']['calls']==0


def test_reservation_after_preview_and_corrupt_snapshot(portal,monkeypatch):
    from test_research_access import reservation_request
    c,_=portal
    data=upload(c,'three')
    body=prepare(c,mandate(data))
    guard=c.app.state.research_access
    path='/api/datasets/'+data['id']+'/research-reservations'
    r=c.post(path,json=dict(reservation_request(),first_session='2026-04-06',last_session='2026-04-06'))
    assert r.status_code==201
    assert c.post(API,json=body).status_code==409
    with guard.analyses.connect() as db:
        payload=r.json()
        payload['status']='CONSUMED'
        db.execute("UPDATE research_holdout_reservations SET status='CONSUMED',payload=? WHERE id=?",
                   (json.dumps(payload),payload['id']))
    assert c.post(API+'/preview',json=mandate(data)).status_code==409
    other=upload(c,'positive')
    original=prepare(c,mandate(other))
    monkeypatch.setattr(c.app.state.store,'iter_csv',lambda dataset_id:iter([b'tamper']))
    assert c.post(API,json=original).status_code in (409,422)


def test_reused_standalone_link(portal):
    from discovery_fixture import upload as opening
    from test_discovery_sessions import plan,run as discover
    c,_=portal
    data=opening(c)
    m=mandate(data,trigger='inside_range',latest='09:10')
    first=run(c,m)
    discover(c,plan(c,data))
    parent=discover(c,plan(c,data,second=True))
    revision=parent['decisions'][0]['revision']
    reused=run(c,dict(m,parent=revision))
    assert reused['original']['id']==first['session']['id']
    links=c.get(API+'/'+parent['id']+'/studies').json()
    assert links[revision]==[reused['original']]
