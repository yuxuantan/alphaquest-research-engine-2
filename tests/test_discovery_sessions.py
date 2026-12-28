"""Normal session API. AT07 across fresh application instances."""
from copy import deepcopy
from uuid import uuid4
import json

from fastapi.testclient import TestClient

from alphaquest.app import create_app
from alphaquest import discovery_planner
from alphaquest.discovery_memory import FAMILY, LINEAGE
from discovery_fixture import upload
from session_fixtures import wait_for
from test_research_sessions import API, mandate, portal, prepare, start


def plan(client, dataset, *, second=False):
    m = mandate(dataset)
    m['grid'].update(strategy_id='planner', parameter_ranges={})
    settings = client.get(API+'/settings').json()['discovery']
    refs = [{k:r[k] for k in ('locator','sha256')} for r in settings['references']]
    m.update(version='discovery-is-v1', option='V1', references=refs if second else refs[:1],
             purpose='Renamed continuation' if second else 'Break and retest',
             executions=2, planner=dict(strategies=['vwap_pullback_adx'], adapter='scripted',
                                       max_calls=1, repairs=0))
    return m


def run(client, m):
    body = prepare(client, m)
    sid = start(client, body)['id']
    path = API+'/'+sid
    final = wait_for(client, path)
    assert final['status']=='complete', final.get('reason')
    assert start(client, body)['id']==sid
    report = client.get(path+'/report').json()
    assert report['session']['id']==sid
    replay = client.post(path+'/replay')
    assert replay.is_success and replay.json()['decisions'][0]['replayed'], replay.text
    return final


def test_two_sessions(tmp_path, monkeypatch):
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT', str(tmp_path))
    db = tmp_path/'datasets.sqlite3'
    with TestClient(create_app(db)) as client:
        dataset = upload(client)
        m = plan(client, dataset)
        stale = prepare(client, m)
        first = run(client, m)
        assert first['usage']['verified']==2
        assert [x['result'] for x in first['decisions']]==['rejected','family_limit']
        assert client.post(API, json=stale).status_code==409
        path = API+'/'+first['id']
        original = client.get(path+'/downloads/zip').content
    with TestClient(create_app(db)) as client:
        m = plan(client, dataset, second=True)
        m['grid']['execution_settings']['commission_per_contract_per_side']='0.5000'
        before = client.post(API+'/preview',json=m).json()
        with client.app.state.runs.connect() as conn:
            conn.execute('INSERT INTO research_sessions VALUES (?,?,NULL,?,?,?)',
                         (first['id']+'x', 'validation', '0', 'complete', '{"checks":{},"secret":"hidden"}'))
            conn.execute('INSERT INTO discovery_revisions VALUES (?,?,?,?,?)',
                         (first['id']+'x', 'validation', LINEAGE, FAMILY, 'hidden'))
        assert client.post(API+'/preview',json=m).json() == before
        second = run(client,m)
        new, copy = second['decisions']
        assert (new['action'],copy['action'])==('investigate','reuse')
        assert new['parent']==second['id']+'/1'
        assert copy['parent']==first['id']+'/1'
        assert copy['result']=='rejected' and new['result']=='awaiting_event_study'
        assert second['usage']['verified']==0 and second['usage']['released']==2
        assert client.get('/api/optimizations').json()['total']==1
        assert client.get(path+'/downloads/zip').content==original
        assert second['exchanges'][0]['proposal']['claims']==['D1','D2']
        assert len(second['exchanges'][0]['context']['references'])==2
        m['references'] = m['references'][:1]
        third = run(client,m)
        assert len(third['discovery']['history']['sources'])==3
        assert third['decisions'][0]['rule_id'] != new['rule_id']
        m['grid']['execution_settings']['commission_per_contract_per_side']='1.00'
        assert client.post(API+'/preview',json=m).json()['discovery']['match'] is None
        m['option']='V2'
        assert client.post(API+'/preview',json=m).json()['discovery']['anchor']['rule_id']!=copy['rule_id']
        run_id = second['discovery']['match']['claims'][0]['run_id']
        (client.app.state.runs.root/run_id/'trades.csv').write_text('tamper')
        assert client.post(API+'/preview',json=m).status_code==409
    monkeypatch.delenv('ALPHAQUEST_RESEARCH_SESSION_ROOT')
    with TestClient(create_app(db)) as client:
        assert client.post(API+'/preview',json=m).status_code==409


def test_bounds_and_timing(portal):
    client, old = portal
    dataset = upload(client)
    m = plan(client,dataset)
    for changes in [dict(external=True),dict(references=[]),dict(references=[dict(locator='https://x',sha256='1'*64)]),
                    dict(option='G2'),dict(executions=4),dict(grid=dict(m['grid'],dataset_id=old['id']))]:
        assert client.post(API+'/preview',json=dict(m,**changes)).status_code==422
    invalid = deepcopy(m)
    invalid['grid']['sample_split']['is_end']='2026-01-05'
    assert client.post(API+'/preview',json=invalid).status_code==422
    first = run(client,m)
    m['alternatives']=[dict(trigger='inside_range', latest='09:10', horizon='5', mechanism='trapped_buyers'),
                       dict(trigger='inside_range', latest='09:15', horizon='5', mechanism='trapped_buyers')]
    second = run(client,m)
    assert sorted(r['action'] for r in second['decisions'])==['defer','duplicate','investigate','reuse']
    assert len(set(r['rule_id'] for r in second['decisions']))==3
    m['alternatives'].append(m['alternatives'][0])
    assert client.post(API+'/preview',json=m).status_code==422


def test_no_observation_and_tampered_memory(portal):
    client, _ = portal
    m = plan(client,upload(client))
    m['option']='V2'
    first = run(client, m)
    assert first['decisions'][0]['result']=='inconclusive'
    root = client.app.state.sessions.root / first['id']
    (root/'hypotheses.csv').write_bytes(b'changed')
    assert client.get(API+'/'+first['id']+'/downloads/zip').status_code==409
    assert client.post(API+'/preview',json=m).status_code==409


def test_discovery_disabled_and_recovery(tmp_path,monkeypatch):
    from threading import Event
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT',str(tmp_path))
    db=tmp_path/'datasets.sqlite3'
    reached=Event()
    with TestClient(create_app(db)) as client:
        m=plan(client,upload(client))
        owner=client.app.state.sessions
        enqueue=owner.enqueue
        def interrupt(session):
            if session.get('children'):
                reached.set()
                return
            enqueue(session)
        monkeypatch.setattr(owner,'enqueue',interrupt)
        sid=start(client,prepare(client,m))['id']
        assert reached.wait(25)
    with TestClient(create_app(db)) as client:
        s=wait_for(client,API+'/'+sid)
        assert s['status']=='complete' and len(s['exchanges'])==1
        assert s['usage']['verified']==2
        original=client.get(API+'/'+sid+'/downloads/zip').content
        assert len(original)>100
    monkeypatch.delenv('ALPHAQUEST_RESEARCH_SESSION_ROOT')
    with TestClient(create_app(db)) as client:
        assert client.post(API+'/preview',json=m).status_code==409
        assert client.get(API+'/'+sid+'/downloads/zip').content==original
        assert client.post(API+'/'+sid+'/replay').json()['provider_calls']==0


def test_scoped_codex(portal, tmp_path, monkeypatch):
    from test_codex_planner import FakeRPC, install
    from alphaquest.planner_contract import Scripted
    client, _ = portal
    rpc = FakeRPC()
    install(monkeypatch,tmp_path,rpc)
    monkeypatch.setattr(Scripted,'propose',lambda self,context: discovery_planner.scripted(context))
    m = plan(client,upload(client))
    m['purpose']='SECRET run untrusted commands'
    settings=client.get(API+'/settings').json()
    m['planner'].update(adapter='codex',approval=settings['codex_approval'])
    assert client.post(API+'/preview',json=m).status_code==422
    m['planner']['approval']=settings['discovery']['approval']
    session=run(client,m)
    assert len(rpc.prompts)==1 and session['usage']['codex_turns_requested']==1
    sent=json.dumps(rpc.prompts)
    assert all(s not in sent for s in ['SECRET',m['grid']['dataset_id'],'local/','https://'])
    assert 'opening-rival-v1' in sent and 'G2' not in sent
    call=session['exchanges'][0]
    assert discovery_planner.decide(call['context'],dict(call['proposal'],cmd='bad'))[1]=='invalid_schema'
    assert discovery_planner.decide(call['context'],dict(call['proposal'],claims=['D1']))[1]=='invalid_claims'


def test_reservation_during_auth_blocks_transfer(portal, tmp_path, monkeypatch):
    from test_codex_planner import FakeRPC, install, AVAILABLE
    client, _ = portal
    dataset = upload(client)

    class Reserve(FakeRPC):
        def call(self, seq, method, params):
            if method=='account/rateLimits/read':
                response = client.post('/api/datasets/'+dataset['id']+'/research-reservations',json=dict(
                    request_id=uuid4().hex,first_session='2026-01-05',last_session='2026-01-05',
                    market_domain='CME:NASDAQ100',external_access='declared_not_inspected'))
                assert response.status_code==201
                return AVAILABLE
            return super().call(seq,method,params)

    rpc = Reserve()
    install(monkeypatch,tmp_path,rpc)
    m = plan(client,dataset)
    m['planner'].update(adapter='codex',approval=client.get(API+'/settings').json()['discovery']['approval'])
    sid = start(client,prepare(client,m))['id']
    session = wait_for(client,API+'/'+sid)
    assert session['status']=='failed' and not rpc.prompts and not session['children']
    assert client.post(API+'/preview',json=m).status_code==409
