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
