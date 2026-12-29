"""M7 isolated pilot. No credential, qualification overrides or provider calls."""
from decimal import Decimal
from uuid import uuid4

import pytest
from recipe_fixture import source, upload
from test_recipe_sessions import portal, recipe, run, mandate, API
from alphaquest.economic_sources import generated
from alphaquest.research import ResearchConflict


def high_amplitude():
    return source().replace(b'102,104,101,104',b'102,252,101,252').replace(b'102,104,99,104',b'102,252,99,252')


def development(c, high=True):
    if high:
        response=c.post('/api/datasets',params=dict(name='SYNTHETIC opening control',filename='SYNTHETIC-control.csv',
            symbol='MNQ',source_timezone='America/Chicago',tick_size='0.25',point_value='2',disclosure='metadata_only'),
            content=high_amplitude())
        assert response.status_code==201,response.text
        data=response.json()
    else:
        data=upload(c)
    parent=run(c,mandate(data))['session']
    result=run(c,recipe(parent))
    assert Decimal(result['summary']['total_net_pnl'])==10*(299 if high else 3)-14
    return parent,result['session']['id']


def test_admission(portal):
    c,_=portal
    parent,sid=development(c)
    state=c.app.state
    item=generated(state,sid,publish=True)
    assert item==generated(state,sid,publish=True)
    rid=item['source_backtest_id']
    assert c.get('/api/backtests/'+rid).status_code==200
    assert c.get('/api/backtests/'+rid+'/oos').status_code==409
    assert c.post('/api/backtests/'+rid+'/oos',json=dict(request_id=str(uuid4()))).status_code==409
    record=state.runs.get(rid)
    assert record['run_metadata']['research']['phase']=='is'
    assert state.runs.root.joinpath(rid,'trades.csv').read_bytes()==state.sessions.root.joinpath(sid,'trades.csv').read_bytes()
    from alphaquest.strategies.registry import get_strategy, STRATEGIES
    strategy=record['run_metadata']['strategy']
    assert strategy['id'] not in STRATEGIES
    with pytest.raises(ValueError,match='No execution'):
        get_strategy(strategy['id']).validate_source(None, item['dataset'])
    unsupported=run(c,recipe(parent,target_ticks=4))['session']
    with pytest.raises(ValueError,match='scaling'):
        generated(state,unsupported['id'],publish=True)
    assert not c.get('/api/prop-sim/candidates').json()['items']
    (state.runs.root/rid/'trades.csv').write_bytes(b'changed')
    with pytest.raises(ResearchConflict):
        generated(state,sid,publish=True)


def config(**changes):
    return {**dict(request_id=uuid4().hex,workers=1,simulations=16,seed=42,start_date='2026-01-05',
        block_weekdays=5,funded_horizon_calendar_days=30,commission_per_mnq_side='0.50',
        evaluation_minimum_micros=3,evaluation_maximum_micros=4,funded_minimum_micros=3,funded_maximum_micros=4,
        evaluation_trade_handling=dict(account_limit_action='skip'),funded_trade_handling=dict(account_limit_action='skip')),
        **changes}


def post(c,url,body):
    r=c.post(url,json=body)
    assert r.is_success,r.text[:1000]
    return r.json()


def authorize(c,url,proposal):
    preview=post(c,url+'/preview',proposal)
    return preview,dict(proposal=proposal,preview_sha256=preview['preview_sha256'],confirmed_work=preview['maximum_work'])


def test_independent(portal):
    import time
    from alphaquest.research_campaigns import FreezeRequest
    c,_=portal
    _,sid=development(c)
    url=API+'/'+sid+'/economics'
    source=post(c,url+'/source',{})
    proposal=dict(route='generated',configuration=config())
    preview,approval=authorize(c,url,proposal)
    assert preview['jobs']==2 and all(v['maximum_frozen']==0 for v in preview['phases'].values())
    assert c.post(url,json=dict(approval,confirmed_work=1)).status_code==409
    assert c.post(url+'/preview',json=dict(proposal,configuration=config(automatic=True))).status_code==422
    assert c.post(url+'/preview',json=dict(proposal,configuration=config(commission_per_mnq_side='1'))).status_code==422
    saved=post(c,url,approval)
    assert post(c,url,approval)==saved
    campaigns=c.app.state.campaigns
    for phase,cid in preview['campaign_ids'].items():
        end=time.monotonic()+90
        while (row:=campaigns.get(cid))['status'] in ('queued','running'):
            assert time.monotonic()<end
            time.sleep(.1)
        assert row['status']=='complete',row['analysis']
        result=campaigns.report(cid)['calculations']
        assert len(result['candidates'])==2
        with pytest.raises(ResearchConflict,match='Exploratory'):
            campaigns.freeze(cid,FreezeRequest(candidate_ids=[result['candidates'][0]['candidate_id']],rationale='blocked'))
        assert not campaigns.assessments(cid)
    assert c.get(url).json()==[preview]
    review=c.get(url+'/'+saved['id'])
    assert review.status_code==200,review.text[:800]
    assert review.json()['execution']['status']=='incomparable'
    assert review.json()['status']=='complete'
    assert all('oos' not in row for row in review.json()['phases'].values())
