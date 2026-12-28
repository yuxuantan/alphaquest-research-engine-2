"""AT05 and AT06. All provider traffic in tests is simulated."""
import json
import os
from pathlib import Path

import pytest

from alphaquest import planner_codex, planner_provider as provider
from alphaquest.planner_contract import GREEN, VWAP, Scripted, decide
from session_fixtures import wait_for
from test_research_sessions import API, mandate, portal, prepare, start


def retain(name, data):
    if target := os.getenv('M2_EVIDENCE'):
        path = Path(target)
        path.mkdir(exist_ok=True, parents=True)
        (path/name).write_bytes(data)


def adaptive(dataset, **options):
    body = mandate(dataset)
    body.update(version='adaptive-is-v1',executions=4,planner=dict(
        adapter='scripted',strategies=[GREEN,VWAP],max_calls=3,repairs=1))
    body['grid'].update(strategy_id='planner',parameter_ranges={})
    body['planner'].update(options)
    return body


def run(client,plan):
    body = prepare(client,plan)
    session = start(client,body)
    path = API+'/'+session['id']
    final = wait_for(client,path,timeout=30)
    response = client.get(path+'/report')
    assert response.is_success, (response.text,final.get('report_error'),final.get('reason'))
    assert start(client,body)['id']==session['id']
    return path,final,response.json()


def test_two_grids(portal):
    client,dataset=portal
    path,s,report=run(client,adaptive(dataset))
    assert s['status']=='complete',s['reason']
    assert [x['option'] for x in s['children']]==['G2','V1'],s['reason']
    assert [r['claim'] for r in report['trials']]==['D1','D2','D3','D4']
    assert report['trials'][0]['net_usd']=='-30.00'
    assert report['trials'][1]['net_usd']=='120.00'
    assert 'D1' in report['review']['contrary']
    assert s['usage']['verified']==4
    assert s['wallet']['calls']==2
    for child in s['children']:
        assert client.delete('/api/optimizations/'+child['job_id']).status_code==409
    replay=client.post(path+'/replay')
    assert replay.status_code==200,replay.text
    assert replay.json()['provider_calls']==0
    assert [x['decision']['option'] for x in replay.json()['decisions']]==['G2','V1']

def test_counterfactual_and_forbidden_actions():
    from copy import deepcopy
    from alphaquest.planner_contract import envelope
    session = dict(revision=3,scope='example',menu=['G2','G3','V1','V2'],plan=dict(is_bars=120),
                   budget=dict(executions=4))
    rows = [dict(option='G2',trial=i,net_usd=n,trades=20) for i,n in enumerate(('-30.00','120.00'),1)]
    context = envelope(session, rows)
    changed = deepcopy(context)
    changed['facts'][1]['net_usd']='-1.00'
    for observation,option in [(context,'V1'),(changed,'G3')]:
        answer = Scripted().propose(observation)
        assert decide(observation,answer)[0]['option']==option
        for bad in (dict(source='other'), dict(role='oos'), dict(revision=4), dict(scope='stale'),
                    dict(hypothesis='attest'), dict(action='shell'), dict(action='promote'),
                    dict(url='https://invalid.example'),dict(claims=['D999']),dict(claims=['D2']),
                    dict(net_usd=42), dict(verdict='GO'), dict(option='G2'), dict(reason='invented')):
            assert decide(observation,dict(answer,**bad))[0] is None


def test_injected_action_no_child(portal,monkeypatch):
    client,dataset = portal
    secret='do not disclose this synthetic title'
    plan=adaptive(dataset,repairs=0)
    plan['purpose']=secret
    sent=[]
    def malicious(self,context):
        sent.append(planner_codex.wire(context))
        return dict(action='shell',cmd=secret,secret='SENSITIVE',verdict='PASS')
    monkeypatch.setattr(Scripted,'propose',malicious)
    path,s,report=run(client,plan)
    assert s['reason']=='invalid_schema' and s['status']=='failed'
    assert not s['children'] and not s['job_id'] and s['usage']['released']==4
    assert len(sent)==1 and 'SENSITIVE' not in json.dumps(report)
    for key in (secret,dataset['id'],dataset['sha256'],dataset['name'],'oos_start','2026-01-07','trades.csv'):
        assert key not in json.dumps(sent)
    assert client.get('/api/optimizations').json()['total']==0
    assert client.post(path+'/replay').json()['decisions'][0]['replayed'] is False


def test_repair_and_duplicate(portal,monkeypatch):
    client,dataset=portal
    propose=Scripted.propose
    def duplicate(self,context):
        if context['facts']:
            return dict(propose(self,context),option='G2')
        if context['correction']=='none':
            return dict(propose(self,context),claims=['fabricated'])
        return propose(self,context)
    monkeypatch.setattr(Scripted,'propose',duplicate)
    path,s,report=run(client,adaptive(dataset))
    assert [x['outcome'] for x in s['exchanges']]==['invalid_claims','accepted','unavailable_grid']
    assert s['status']=='partial' and len(report['trials'])==2
    assert client.get('/api/optimizations').json()['total']==1
    assert client.post(path+'/replay').json()['decisions'][1]['replayed']


def test_unauthorized_provider(portal,monkeypatch):
    client,dataset=portal
    monkeypatch.delenv('ALPHAQUEST_CODEX_CLI',raising=False)
    assert client.post(API+'/preview',json=adaptive(dataset,adapter='codex')).status_code==422
    assert client.post(API+'/preview',json=adaptive(dataset,adapter='openai')).status_code==422
    assert client.post(API+'/preview',json=adaptive(dataset,endpoint='malicious')).status_code==422
    assert client.post(API+'/preview',json=adaptive(dataset,strategies=['noise'])).status_code==422
    assert client.post(API+'/preview',json=adaptive(dataset,max_calls=5)).status_code==422
    assert client.post(API+'/preview',json=adaptive(dataset,model='new-model')).status_code==422
    assert client.get(API).json()['total']==0


def test_cost_and_unknown_charge():
    policy = dict(cap_nusd=1_000_000_000,reserve_nusd=600_000_000,max_calls=3)
    cases=[]
    for cost, left in [(300_000_000,700_000_000),(None,400_000_000)]:
        account = provider.wallet(policy)
        provider.reserve(account,policy)
        with pytest.raises(ValueError,match='cost_limit'):
            provider.reserve(account,policy)
        provider.settle(account,policy['reserve_nusd'],cost)
        assert provider.available(account)==left and account['reserved']==0
        cases.append(dict(simulated=True,maximum_usd='0.60',budget_usd='1.00',balance_usd=provider.usd(left),
                          spent_usd=provider.usd(account['spent']),uncertain_usd=provider.usd(account['uncertain'])))
        if cost is None:
            assert account['uncertain']==600_000_000
            with pytest.raises(ValueError,match='cost_limit'):
                provider.reserve(account,policy)
        else:
            provider.reserve(account,policy)
            assert provider.available(account)==100_000_000
    retain('simulated-budget.json',json.dumps(cases,indent=2).encode())


def simulated_grant(monkeypatch, tmp_path):
    path = tmp_path/'codex.exe'
    path.write_bytes(b'fixture-only')
    monkeypatch.setenv('ALPHAQUEST_CODEX_CLI',str(path))
    return provider.digest(planner_codex.grant())


def test_stop_during_response(portal,monkeypatch):
    from threading import Event
    client,dataset=portal
    entered,release=Event(),Event()
    def delayed(self,context):
        entered.set()
        release.wait(5)
        return {}
    monkeypatch.setattr(Scripted,'propose',delayed)
    session=start(client,prepare(client,adaptive(dataset)))
    path=API+'/'+session['id']
    assert entered.wait(4)
    running=client.get(path).json()
    stop=client.post(path+'/stop',json={'revision':running['revision']})
    release.set()
    assert stop.json()['status']=='draining'
    final=wait_for(client,path)
    assert final['status']=='cancelled' and final['wallet']['calls']==1
    assert not final['children']

def test_scripted_different_observation_and_exhausted_menu(portal):
    client,dataset=portal
    plan=adaptive(dataset,strategies=[GREEN],max_calls=4)
    plan.update(executions=6)
    plan['grid']['execution_settings']['commission_per_contract_per_side']='5.00'
    _,s,report=run(client,plan)
    assert s['reason']=='menu_exhausted' and s['wallet']['calls']==2
    assert [x['option'] for x in s['children']]==['G2','G3']
    assert s['budget']['executions']==4 and s['usage']['verified']==4
    assert len(report['review']['contrary'])==4


@pytest.mark.parametrize('action',['finish','reject'])
def test_explicit_abstention(portal,monkeypatch,action):
    client,dataset=portal
    propose=Scripted.propose
    monkeypatch.setattr(Scripted,'propose',lambda self,c: dict(propose(self,c),action=action,option='none',reason='stop'))
    path,s,report=run(client,adaptive(dataset))
    assert s['status']=='complete' and s['reason']==action and not report['trials']
    assert s['usage']['released']==4 and client.post(path+'/replay').json()['decisions'][0]['replayed']


def test_outage_retains_verified_prefix(portal,monkeypatch):
    client,dataset=portal
    propose=Scripted.propose
    def lost(self,c):
        if c['facts']:
            raise RuntimeError('PRIVATE EXCEPTION')
        return propose(self,c)
    monkeypatch.setattr(Scripted,'propose',lost)
    path,s,report=run(client,adaptive(dataset))
    assert s['status']=='partial' and s['reason']=='connector_unavailable'
    assert len(report['trials'])==2 and s['usage']['released']==2
    assert 'PRIVATE EXCEPTION' not in json.dumps(report)
    assert client.post(path+'/replay').json()['provider_calls']==0
    assert client.get(path+'/downloads/zip').is_success
    retain('simulated-outage.zip',client.get(path+'/downloads/zip').content)


def test_first_grid_cannot_cancel_followup(portal,monkeypatch):
    from threading import Event
    client,dataset=portal
    reached,release=Event(),Event()
    propose=Scripted.propose
    def delayed(self,c):
        if c['facts']:
            reached.set()
            release.wait(5)
        return propose(self,c)
    monkeypatch.setattr(Scripted,'propose',delayed)
    s=start(client,prepare(client,adaptive(dataset)))
    assert reached.wait(20)
    path=API+'/'+s['id']
    first=client.get(path).json()['children'][0]
    try:
        assert client.post('/api/optimizations/'+first['job_id']+'/cancel').status_code==409
        assert client.delete('/api/optimizations/'+first['job_id']).status_code==409
    finally:
        release.set()
    assert wait_for(client,path)['status']=='complete'


@pytest.mark.parametrize('boundary',['observed','pending'])
def test_planner_restart(tmp_path,monkeypatch,boundary):
    from threading import Event
    from fastapi.testclient import TestClient
    from alphaquest.app import create_app
    from session_fixtures import upload

    class Crash(BaseException):
        pass

    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT',str(tmp_path))
    db=tmp_path/'datasets.sqlite3'
    reached=Event()
    with TestClient(create_app(db)) as client:
        owner=client.app.state.sessions
        dataset=upload(client)
        if boundary=='observed':
            enqueue=owner.enqueue
            def interrupt(session):
                if session['children']:
                    reached.set()
                    return
                return enqueue(session)
            monkeypatch.setattr(owner,'enqueue',interrupt)
            plan=adaptive(dataset)
        else:
            def interrupt(*args):
                reached.set()
                raise Crash()
            monkeypatch.setattr(provider,'exchange',interrupt)
            plan=adaptive(dataset,adapter='codex',approval=simulated_grant(monkeypatch,tmp_path))
        body=prepare(client,plan)
        s=start(client,body)
        path=API+'/'+s['id']
        assert reached.wait(20)
        checkpoint=client.get(path).json()
    for _ in range(2):
        with TestClient(create_app(db)) as client:
            restored=wait_for(client,path)
            assert restored['deadline_utc']==s['deadline_utc']
            assert client.get(path+'/report').is_success
            assert start(client,body)['id']==s['id']
            if boundary=='observed':
                assert restored['children'][0]==checkpoint['children'][0]
                assert restored['usage']['verified']==4 and restored['wallet']['calls']==2
                assert client.get('/api/optimizations').json()['total']==2
            else:
                assert restored['reason']=='interrupted_call' and restored['wallet']['calls']==1
                assert restored['usage']['codex_turns_unknown']==1 and restored['wallet']['reserved']==0
                assert client.get('/api/optimizations').json()['total']==0


def test_second_grid_tampering_prevents_replay(portal):
    client,dataset=portal
    path,s,report=run(client,adaptive(dataset))
    root=client.app.state.runs.root
    (root/report['trials'][-1]['run_id']/'trades.csv').write_bytes(b'isolated corruption')
    assert client.post(path+'/replay').status_code==409
    assert client.get(path+'/report').status_code==409
    assert client.get(path+'/downloads/zip').status_code==409

def test_historical_paid_adapter_replay_only():
    from zipfile import ZipFile
    from alphaquest.planner_contract import replay
    evidence = Path(__file__).resolve().parents[1]/'docs/autonomous_research/evidence/M2'
    with ZipFile(evidence/'simulated-repair.zip') as archive:
        report = json.loads(archive.read('report.json'))
    assert report['session']['planner_policy']['adapter']=='openai'
    result = replay(report)
    assert result['provider_calls']==0 and any(d['replayed'] for d in result['decisions'])
