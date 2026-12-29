"""AT22–23. Only explicitly authorized development observations guide contrasts."""
from copy import deepcopy
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from alphaquest import market_discovery as md, market_plan, market_metrics
from alphaquest.app import create_app
from alphaquest.optimization import combinations
from test_market_research import API, mandate, portal, prepare, start, upload, wait


def discover(dataset):
    return dict(mandate(dataset),version=md.VERSION)


def test_designs(portal):
    c,_=portal
    d=upload(c)
    plan=discover(d)
    for extra in (dict(design=0),dict(axes={}),dict(provider='codex'),dict(development_only=False)):
        assert c.post(API+'/preview',json=dict(plan,**extra)).status_code==422
    m=market_plan.Market(**plan)
    seen=set()
    for family, options in md.designs().items():
        for i,f in enumerate(options):
            base=market_plan.batch(m,family,d,i)
            stress=market_plan.batch(m,family+'_stress',d,i)
            assert base.grid.execution_settings.slippage_ticks==1
            assert stress.grid.execution_settings.slippage_ticks==2
            _,axes=market_plan.axes_for(base,d)
            assert axes==market_plan.axes_for(stress,d)[1]
            assert axes[f['axis']]==f['values']
            for params in combinations(axes):
                key=(f['strategy'],tuple(sorted(params.items())))
                assert key not in seen
                seen.add(key)
    assert len(seen)==24


@pytest.mark.parametrize('outcome,expected',[('sparse',2),('nonpositive',2),('positive',1),('incomplete',1)])
def test_contrast(outcome,expected):
    for options in md.designs().values():
        for i,x in enumerate(options):
            x['rule']=str(i)
        item=dict(rule='0',same_engine=True,early=dict(outcome=outcome))
        chosen,_=md.select(options,[item])
        assert chosen==options[expected]
        assert md.select(options,[dict(item,same_engine=False)])[0]==options[1]
        assert md.select(options,[dict(item,rule=str(i)) for i in range(4)])[0] is None


def test_adjustment():
    def sample(wins):
        return dict(trades=20,net='120',blocks={i:1 for i in range(8)},drawdown='0',
                    positive_blocks=wins,without_best='100')
    rows={f'{f}_{i}':dict(base=sample(8),stress=sample(8))
          for f in md.FAMILIES for i in (1,2,3)}
    order=market_metrics.rank(rows,md.FAMILIES,4)
    assert order[0]['holm']==6/256 and order[0]['adjusted']==24/256
    assert sum(r['selected'] for r in order)==2
    rows['vwap_2']['stress']=sample(7)
    center=next(r for r in market_metrics.rank(rows,md.FAMILIES,4) if r['member']=='vwap_2')
    assert center['holm']==9/256 and center['adjusted']==36/256
    assert center['blockers']==['adjusted sign test']


def test_memory(tmp_path,monkeypatch):
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT',str(tmp_path))
    db=tmp_path/'datasets.sqlite3'
    attempted=set()
    for index in range(4):
        with TestClient(create_app(db)) as c:
            if not index:
                m=discover(upload(c))
            result=c.post(API+'/preview',json=m)
            assert result.status_code==200,result.text[:300]
            n=result.json()['night']
            assert len(n['memory']['prior'])==2*index
            new={f['rule'] for f in n['families'].values()}
            assert len(new)==2 and not new & attempted
            attempted.update(new)
            body=prepare(c,m)
            sid=start(c,body)['id']
            sealed=wait(c,sid,180)
            s=sealed['session']
            assert s['status']=='complete',s['records']
            assert s['usage']['verified']==12 and s['usage']['calls']==0
            assert not sealed['review']['shortlist']
            assert start(c,body)['id']==sid
            assert c.post(API,json=dict(body,request_id=uuid4().hex)).status_code==409
            assert c.get(API).json()['total']==(index+1)*5
            m=dict(m,purpose=f'Another title {index}',minimum_receipts_usd=100+index)
    with TestClient(create_app(db)) as c:
        plan=c.post(API+'/preview',json=m).json()
        assert plan['night']['memory']['exhausted'] and not plan['night']['branches']
        assert plan['budget']['executions']==plan['budget']['prop_executions']==0
        assert c.post(API,json=prepare(c,m)).status_code==409
        assert c.get(API).json()['total']==20
        with c.app.state.runs.connect() as con:
            con.execute("""INSERT INTO research_sessions(id,request_id,created,status,payload)
                VALUES ('foreign','ignored','0','complete',json_set((SELECT payload FROM research_sessions
                WHERE id=?),'$.plan.role','validation'))""",(sid,))
        assert c.post(API+'/preview',json=m).json()==plan
        # Only a local disposable fixture is damaged.
        child=s['records']['orb']['child']
        (c.app.state.sessions.root/child/'trials.csv').write_text('changed')
        assert c.post(API+'/preview',json=m).status_code==409


def test_no_feedback():
    order=[dict(member='orb_2',early=dict(stress=dict(trades=21,net='0'),base=dict(trades=20,net='50')),
                blockers=['nonpositive early profit'])]
    before=dict(result='frozen',order=order,order_sha256=md.digest(order))
    after=deepcopy(before)
    after.update(late='private',phases='private',assessment='private')
    assert md.early_result(before,'orb')==md.early_result(after,'orb')==dict(
        outcome='nonpositive',trades=20,stressed_net='0',reasons=['nonpositive early profit'])


def test_partial(portal,monkeypatch):
    from alphaquest import night_run
    c,_=portal
    m=discover(upload(c))
    record=night_run.record
    def stop_after_first(owner,s,stage,value):
        record(owner,s,stage,value)
        if stage=='vwap':
            owner.stop(s['id'],None)
    monkeypatch.setattr(night_run,'record',stop_after_first)
    session=start(c,prepare(c,m))
    result=wait(c,session['id'],90)
    assert result['session']['status']=='cancelled'
    assert result['session']['usage']['verified']==3
    assert result['review']['shortlist']==[]
    next_plan=c.post(API+'/preview',json=m).json()['night']
    item,=next_plan['memory']['prior']
    assert item['family']=='vwap' and item['early']['outcome']=='incomplete'
    assert next_plan['families']['vwap']['rule']!=item['rule']
    assert next_plan['families']['orb']==session['night']['families']['orb']
