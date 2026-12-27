"""AT05 and AT06. All provider traffic in tests is simulated."""
import json
import os
from pathlib import Path

import pytest

from alphaquest import planner_provider as provider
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
        sent.append(provider.wire(context))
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
    monkeypatch.delenv('ALPHAQUEST_PLANNER_APPROVAL',raising=False)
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


def test_response_filter():
    response = dict(status='completed',model=provider.MODEL,usage=dict(input_tokens=100,
        input_tokens_details=dict(cached_tokens=10),output_tokens=10),output=[dict(type='reasoning',secret='NO'),
        dict(type='message',content=[dict(type='output_text',text='{}')])])
    result = provider.parse_response(response)
    assert result['cost']==90*750+10*75+10*4500 and 'NO' not in json.dumps(result)
    for update,expected in [(dict(status='incomplete'),'truncated'),(dict(model='other'),'wrong_model'),
                            (dict(usage=None),'unknown_charge'),(dict(output=[dict(type='message',
                               content=[dict(type='refusal')])]),'refused')]:
        assert provider.parse_response(dict(response,**update))['outcome']==expected


def simulated_grant(monkeypatch):
    grant=provider.Approval(version='operator-openai-v1',revision=1,endpoint=provider.ENDPOINT,
        snapshot=provider.MODEL,transfer=provider.FIELDS,synthetic_rights='approved',
        retention='provider-terms-reviewed-store-false-local-sealed-history',credential='dedicated-connector-file',
        price='standard-0.75-0.075-4.50-per-million',max_call_nusd=provider.MAXIMUM,
        session_nusd=100_000_000,min_interval_seconds=1,timeout_seconds=2,max_calls=3)
    monkeypatch.setattr(provider,'approved',lambda:grant)
    return provider.digest(grant.model_dump())


@pytest.mark.parametrize('failure',['timeout','rate_limited','wrong_model','refused','truncated','unknown_charge'])
def test_simulated_failures(portal,monkeypatch,failure):
    import subprocess
    from types import SimpleNamespace
    client,dataset=portal
    approval=simulated_grant(monkeypatch)
    calls=[]
    def simulated(*args,**kwargs):
        calls.append(json.loads(kwargs['input']))
        assert kwargs['timeout']==2
        if failure=='timeout':
            raise subprocess.TimeoutExpired('redacted',2)
        response=dict(model=provider.MODEL,status='completed',
            usage=dict(input_tokens=10,output_tokens=5),output=[dict(type='message',
                content=[dict(type='refusal',text='private refusal')])])
        if failure=='rate_limited':
            response=dict(status='rate_limited',retry_after=60)
        if failure=='wrong_model':
            response['model']='new'
        if failure=='truncated':
            response['status']='incomplete'
        if failure=='unknown_charge':
            response.pop('usage')
        return SimpleNamespace(stdout=json.dumps(response).encode())
    monkeypatch.setattr(subprocess,'run',simulated)
    path,s,report=run(client,adaptive(dataset,adapter='openai',approval=approval))
    assert len(calls)==1 and calls[0]['store'] is False
    assert s['reason']==failure and not report['trials'] and 'private refusal' not in json.dumps(report)
    if failure in ('refused','truncated'):
        assert s['wallet']['spent']==30000 and not s['wallet']['uncertain']
    else:
        assert s['wallet']['uncertain']==provider.MAXIMUM and s['wallet']['reserved']==0
    if failure in ('timeout','refused'):
        retain('simulated-'+failure+'.zip', client.get(path+'/downloads/zip').content)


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
            plan=adaptive(dataset,adapter='openai',approval=simulated_grant(monkeypatch))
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
                assert restored['wallet']['uncertain']==provider.MAXIMUM and restored['wallet']['reserved']==0
                assert client.get('/api/optimizations').json()['total']==0


def test_second_grid_tampering_prevents_replay(portal):
    client,dataset=portal
    path,s,report=run(client,adaptive(dataset))
    root=client.app.state.runs.root
    (root/report['trials'][-1]['run_id']/'trades.csv').write_bytes(b'isolated corruption')
    assert client.post(path+'/replay').status_code==409
    assert client.get(path+'/report').status_code==409
    assert client.get(path+'/downloads/zip').status_code==409

def test_provider_boundary_successful_repair_no_network(portal,monkeypatch):
    """Exercise the actual adapter with a stubbed subprocess and a priced repair."""
    from types import SimpleNamespace
    from time import monotonic
    client,dataset=portal
    approval=simulated_grant(monkeypatch)
    timestamps=[]
    def simulated(*args,**kwargs):
        timestamps.append(monotonic())
        wire=json.loads(kwargs['input'])
        assert wire['model']==provider.MODEL and wire['store'] is False
        assert wire['text']['format']['strict'] is True and 'tools' not in wire
        context=json.loads(wire['input'])
        answer=Scripted().propose(context)
        if len(timestamps)==1:
            answer['claims']=['invented']
        else:
            assert context['correction']=='invalid_claims'
            answer.update(action='finish',reason='stop',option='none')
        data=dict(model=provider.MODEL,status='completed',usage=dict(input_tokens=100,output_tokens=10),
                  output=[dict(type='reasoning',content='NEVER RETAIN'),
                          dict(type='message',content=[dict(type='output_text',text=json.dumps(answer))])])
        return SimpleNamespace(stdout=json.dumps(data).encode())
    monkeypatch.setattr(provider.subprocess,'run',simulated)
    path,s,report=run(client,adaptive(dataset,adapter='openai',approval=approval))
    assert len(timestamps)==2 and timestamps[1]-timestamps[0]>=.95
    assert s['reason']=='finish' and s['wallet']['spent']==240000
    assert s['wallet']['reserved']==s['wallet']['uncertain']==0
    assert 'NEVER RETAIN' not in json.dumps(report)
    assert client.post(path+'/replay').json()['decisions'][1]['replayed']
    assert len(timestamps)==2
    retain('simulated-repair.zip',client.get(path+'/downloads/zip').content)
