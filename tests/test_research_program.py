"""D24 isolated tests. Provider calls in this module are test doubles only."""
from datetime import datetime,timezone,timedelta
from decimal import Decimal as D
import json
from threading import Event
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from alphaquest.app import create_app
from alphaquest import (market_metrics,night_run,planner_codex,program_analysis as analysis,
                        program_plan as plan,program_readiness)
from alphaquest.optimization_cache import digest
from alphaquest.research import ResearchConflict
from test_market_research import API,mandate,portal,prepare,start,upload,wait


def program(d,**options):
    return dict(dict(mandate(d),version='research-program-v1',rounds=2,drawdown_limit_usd=15000),**options)


def test_program_limits(portal):
    c,_=portal
    d=upload(c)
    m=program(d)
    for extra in [dict(rounds=5),dict(rounds=0),dict(drawdown_limit_usd=0),dict(choices={}),
                  dict(development_only=False),dict(version='program-round-v1'),dict(observe_seconds=300)]:
        assert c.post(API+'/preview',json=dict(m,**extra)).status_code==422
    body=prepare(c,m)
    assert body['confirmed_executions']==24
    assert c.post(API,json=dict(body,confirmed_executions=12)).status_code==409
    assert c.post(API,json=dict(body,mandate=dict(m,rounds=3))).status_code==409
    assert c.get(API).json()['total']==0
    result=c.post(API+'/preview',json=m).json()
    assert result['budget']['prop_executions']==1776
    assert len({r['rule'] for rules in result['night']['catalogue'].values() for r in rules})==20


def test_exhaustion(portal,monkeypatch):
    c,_=portal
    m=program(upload(c),rounds=4)
    preview=c.post(API+'/preview',json=m).json()
    assert preview['budget']['executions']==48
    catalogue=preview['night']['catalogue']
    prior=[]
    for left in range(10,0,-1):
        assert plan.capacity(plan.options(catalogue,prior))==left
        pair=plan.choose(catalogue,prior)['choices']
        assert len(pair)==2
        for family,index in pair.items():
            rule=catalogue[family][index]['rule']
            assert rule not in {r['rule'] for r in prior}
            prior.append(dict(rule=rule,same_engine=True,early=dict(outcome='sparse')))
    monkeypatch.setattr(plan.memory,'history',lambda *args:prior[:-2])
    reduced=c.post(API+'/preview',json=m).json()
    assert reduced['budget']['executions']==12 and reduced['night']['comparisons']==10
    monkeypatch.setattr(plan.memory,'history',lambda *args:prior)
    assert c.post(API+'/preview',json=m).status_code==409


def test_program_stop(portal):
    from alphaquest.session_plan import Start
    c,_=portal
    owner=c.app.state.sessions
    body=prepare(c,program(upload(c),rounds=4))
    with owner.lock:
        sid=owner.start(Start(**body))['id']
        owner.stop(sid,None)
    s=wait(c,sid,15)['session']
    assert s['status']=='cancelled' and s['usage']['released']==48
    assert not s['records'] and not s['turns']
    health=c.get(API+'/'+sid+'/readiness').json()
    assert health['reconciled'] and not health['operational'] and not health['release']


def test_deadline(portal):
    from alphaquest.session_plan import Start
    from time import monotonic
    c,_=portal
    owner=c.app.state.sessions
    body=prepare(c,program(upload(c)))
    with owner.lock:
        sid=owner.start(Start(**body))['id']
        owner.deadlines[sid]=(sid,monotonic()-1)
        owner.tick()
    r=wait(c,sid,15)
    assert r['session']['status']=='partial' and not r['review']['shortlist']
    assert r['session']['usage']['released']==24 and not r['session']['records']


def test_signed_contract(portal,monkeypatch):
    c,_=portal
    d=upload(c)
    monkeypatch.setattr(planner_codex,'grant',lambda:dict(model='simulated'))
    m=program(d,planner='codex',approval=digest(plan.grant()))
    assert c.post(API+'/preview',json=dict(m,rounds=3)).status_code==409
    assert c.post(API+'/preview',json=dict(m,approval='changed')).status_code==409
    preview=c.post(API+'/preview',json=m).json()
    ctx=preview['night']['initial_context']
    assert set(ctx)=={'version','role','available','prior'}
    assert set(ctx['available'][0])=={'family','description','contrast','selective'}
    assert not ctx['prior'] and d['id'] not in json.dumps(ctx)
    assert planner_codex.wire(ctx)['outputSchema']['additionalProperties'] is False
    candidate=dict(first='pivot',first_contrast=False,first_selective=True,
                   second='momentum',second_contrast=True,second_selective=False,rationale='diversity')
    assert plan.parse(candidate,ctx)['choices']=={'pivot':1,'momentum':2}
    for invalid in (dict(first='momentum'),dict(first_contrast=1),dict(code='forbidden')):
        with pytest.raises((ValueError,ResearchConflict)):
            plan.parse(dict(candidate,**invalid),ctx)
    with pytest.raises(ResearchConflict):
        plan.parse(candidate,dict(ctx,available=[]))
    def reject(*args,**kwargs):
        assert kwargs['before_turn']()
        raise TimeoutError
    monkeypatch.setattr(planner_codex,'exchange',reject)
    sid=start(c,prepare(c,m))['id']
    s=wait(c,sid,15)['session']
    assert s['status']=='partial' and len(s['turns'])==1
    assert s['usage']['unknown_turns']==1 and s['usage']['released']==24
    monkeypatch.setattr(plan,'SYNTHETIC','other')
    assert c.post(API+'/preview',json=dict(m,approval=digest(plan.grant()))).status_code==409


def test_selection_firewall():
    opts=plan.grammar()
    for family,items in opts.items():
        for i,item in enumerate(items):
            item.update(rule=family+str(i),design=i)
    prior=[dict(rule='pivot0',same_engine=True,early=dict(outcome='sparse'))]
    other=[dict(prior[0],account='never transfer',late=9000,assessment='forbidden')]
    assert plan.context(opts,prior)==plan.context(opts,other)
    assert plan.choose(opts,prior)==plan.choose(opts,other)
    assert plan.capacity(dict(a=[1,2],b=[],c=[]))==0
    assert plan.capacity(dict(a=[1,2,3],b=[1],c=[1]))==2


def test_walk():
    months=[f'2023-{i:02d}' for i in range(1,7)]
    days=[m+f'-{i:02d}' for m in months for i in range(1,7)]
    def replay(a,b):
        return {k:{r:(dict(zip(days,values)),dict.fromkeys(days,1)) for r in ('base','stress')}
                for k,values in [('a',a),('b',b)]}
    meta={k:dict(family=k,center=True,eligible_early=True) for k in 'ab'}
    a=[D(10),D(-5)]*18
    b=[D(-4),D(9)]*18
    folds=analysis.walk(replay(a,b),meta,days,months,4)
    first=folds[0]
    assert len(first['plan']['candidates'])==6
    assert first['plan']['selected']=={'a':2,'b':2}
    assert first['plan']['single']=={}
    assert first['test_sessions']==5 and first['embargo']=='2023-05-01'
    assert D(first['outcomes']['selected']['stress']['net'])==48
    changed=a[:24]+[D(-100)]*12
    later=analysis.walk(replay(changed,b),meta,days,months,4)
    assert first['freeze']==later[0]['freeze'] and first['plan']==later[0]['plan']
    assert later[0]['concerns'] and later[1]['plan']['selected']=={}
    cash=analysis.walk(replay([D(0)]*36,[D(0)]*36),meta,days,months,10)
    assert all(f['plan']['selected']=={} and f['plan']['pair'] is None for f in cash)


def test_multiple_testing():
    days=[f'2023-{m:02d}-{d:02d}' for m in range(1,5) for d in range(1,9)]
    stats=market_metrics.measure([(d,None,None,D(1)) for d in days],days,quarters=True)
    assert len(stats['blocks'])==16 and stats['positive_blocks']==16
    row={k:dict(base=stats,stress=stats) for k in ('a_1','a_2','a_3','b_1','b_2','b_3')}
    ranked=market_metrics.rank(row,['a','b'],4,16)
    assert ranked[0]['adjusted']==24/65536
    assert sum(x['selected'] for x in ranked)==2


def test_heartbeat():
    now=datetime.now(timezone.utc)
    v=dict(start=now.isoformat(),owner='x',monotonic=20,duration=30,samples=1,elapsed=0,max_gap=0)
    assert program_readiness.sample(v,'x',now+timedelta(seconds=31),51)['status']=='observed'
    for owner,t,clock in [('y',5,25),('x',91,111),('x',31,23)]:
        assert program_readiness.sample(v,owner,now+timedelta(seconds=t),clock)['status']=='interrupted'


def test_resume(tmp_path,monkeypatch):
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT',str(tmp_path))
    db=tmp_path/'datasets.sqlite3'
    record=night_run.record
    stopped=Event()
    def interrupt(owner,s,stage,value):
        record(owner,s,stage,value)
        if stage=='round_1':
            owner.closing=True
            stopped.set()
    with TestClient(create_app(db)) as c:
        monkeypatch.setattr(night_run,'record',interrupt)
        m=program(upload(c))
        body=prepare(c,m)
        sid=start(c,body)['id']
        assert stopped.wait(120)
        first=c.app.state.sessions.get(sid)['records']['round_1']
        assert first['executions']==12
    monkeypatch.setattr(night_run,'record',record)
    with TestClient(create_app(db)) as c:
        r=wait(c,sid,180)
        s=r['session']
        assert s['status']=='complete',s['records']
        assert s['generation']==2 and s['records']['round_1']==first
        assert s['usage']['verified']==24 and s['usage']['calls']==0
        assert c.get(API).json()['total']==11
        assert start(c,body)['id']==sid
        assert c.post(API,json=dict(body,request_id=uuid4().hex)).status_code==409
        assert c.get(API+'/'+sid+'/readiness').json()['operational']
        saved=c.get(API+'/'+sid+'/downloads/zip')
    monkeypatch.delenv('ALPHAQUEST_RESEARCH_SESSION_ROOT')
    with TestClient(create_app(db)) as c:
        assert c.post(API+'/preview',json=m).status_code==409
        assert c.get(API+'/'+sid+'/downloads/zip').content==saved.content
        owner=c.app.state.sessions
        (owner.root/first['child']/'analysis.zip').write_bytes(b'altered')
        assert c.get(API+'/'+sid+'/readiness').status_code==409
