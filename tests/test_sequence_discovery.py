"""D27 admission, causality, engine timing and deterministic generation."""
from dataclasses import replace
from datetime import datetime, timedelta
from decimal import Decimal as D

import pytest
from alphaquest import program_synthesis as synth, program_plan
from alphaquest.execution import execute, Trade
from alphaquest.research import ResearchConflict
from alphaquest.strategies import research_sequence as seq
from alphaquest.strategies.registry import get_strategy, list_strategies
from test_research_program import API, portal, program, prepare, upload
from test_twin_continuation import config, prices, CT


def tape():
    start = datetime(2023, 3, 13, 8, 31, tzinfo=CT)
    bars = [prices(i+1, start+timedelta(minutes=i)) for i in range(12)]
    bars[5] = replace(bars[5], open=D(99))
    bars[6] = replace(bars[6], high=D(103), close=D(102))
    for i in range(7, 12):
        bars[i] = prices(i+1, start+timedelta(minutes=i), 102, 105, 101, 104)
    return bars


def trades(bars, **options):
    bars = [replace(bar,bar_number=i) for i,bar in enumerate(bars,1)]
    strategy = seq.DEFINITION.create(seq.Parameters(**options), config())
    return [event for event in execute(bars, strategy, config(), capture_decisions=True) if isinstance(event, Trade)]


def test_submission_and_counterexamples():
    bars = tape()
    t, = trades(bars)
    assert (t.entry_time_utc, t.exit_time_utc) == (bars[7].timestamp_utc, bars[11].timestamp_utc)
    assert (t.entry_fill_price, t.exit_fill_price, t.net_pnl) == (D('102.25'), D('103.75'), D('28'))
    changed = bars.copy()
    changed[7] = replace(bars[7], low=D('98.75'))
    stopped, = trades(changed)
    assert stopped.entry_fill_price == t.entry_fill_price and stopped.exit_reason == 'stop_loss'
    assert stopped.exit_time_utc == t.entry_time_utc and stopped.exit_fill_price == D('98.50')
    # Open at the precommitted stop cancels. No later signal is admitted.
    changed[7] = replace(changed[7], open=D('98.75'))
    assert not trades(changed)
    # A wick and close exactly on the range boundary satisfy neither trigger.
    boundary = bars[:6]+[replace(bars[6], close=D(101))]
    assert not trades(boundary)
    assert not trades(boundary, breakout=False, long=False)
    short, = trades(bars[:6]+[replace(bars[6], close=D(100))]+bars[7:], breakout=False, long=False)
    assert short.side=='short' and short.exit_reason=='stop_loss'
    assert not trades(bars[:5]+[replace(bars[5],open=D(100))]+bars[6:7])
    assert not trades(bars[:7]+bars[8:])
    with pytest.raises(ValueError, match='Missing minute'):
        trades(bars[:8]+bars[9:])
    with pytest.raises(ValueError, match='Incomplete'):
        trades(bars[:9])


def test_order_and_isolation():
    bars = tape()
    bars[4] = replace(bars[4], open=D(99))
    bars[5] = replace(bars[5], volume=D(150))
    assert len(trades(bars, pattern=13))==1
    assert not trades(bars[:7], pattern=31)
    assert not trades(bars[:4]+bars[5:7])
    assert not trades(bars[:7], pattern=2)
    assert seq.matches(4,bars[5],bars[6]) and seq.matches(5,bars[5],bars[6])
    assert seq.matches(6,bars[6],bars[5])
    assert seq.STRATEGY_ID not in {x['id'] for x in list_strategies()}
    saved = get_strategy(seq.STRATEGY_ID)
    with pytest.raises(ValueError, match='approved autonomous'):
        saved.validate_source(seq.Parameters(), {})
    with pytest.raises(ValueError, match='approved autonomous'):
        saved.create(seq.Parameters(), config())
    with pytest.raises(ValueError, match='native'):
        saved.sizing.require(seq.Parameters(),'percentage_risk')
    for bad in [dict(pattern=0),dict(pattern=17),dict(pattern=101),dict(pattern=111111),
                dict(hold_minutes=4),dict(lookback=5),dict(long=1),dict(pattern=True)]:
        with pytest.raises(ValueError):
            seq.Parameters(**bad)
    for family, index in [('unknown',10),('breakout',16),('breakout',-1),('breakout',False)]:
        with pytest.raises(ResearchConflict):
            synth.compile_rule(family,index)


def evidence(choice, outcome):
    return [dict(family=k,sequence=r['design'],rule=r['rule'],same_engine=True,
                 early=dict(outcome=outcome)) for k,r in choice['rules'].items()]


def test_unseen_rules_and_feedback():
    prior=[]
    for _ in range(30):
        pair=synth.choose(prior)
        prior.extend(evidence(pair,'positive'))
    assert len({p['rule'] for p in prior})==60
    assert any(len(str(p['sequence']))==6 for p in prior)
    first=synth.choose([])
    positive=evidence(first,'positive')
    assert synth.choose(positive)['choices']=={'breakout':130,'rejection':131}
    assert synth.choose(evidence(first,'nonpositive'))['choices']=={'breakout':11,'rejection':10}
    assert synth.choose(evidence(first,'sparse'))['choices']=={'breakout':20,'rejection':21}
    # Unsupported feedback can exclude an attempt, but cannot guide a child.
    assert synth.choose([dict(p,same_engine=False) for p in positive])==synth.choose(evidence(first,'incomplete'))
    assert synth.choose([dict(p,late='negative',receipts=99999) for p in positive])==synth.choose(positive)
    with pytest.raises(ResearchConflict,match='verified grid'):
        synth.choose([dict(positive[0],sequence=21)])


def test_program_binding_and_catalogue_exhaustion(portal,monkeypatch):
    client,_=portal
    m=program(upload(client))
    old=client.post(API+'/preview',json=m).json()['night']
    prior=[dict(rule=x['rule'],family=k,same_engine=True,early=dict(outcome='sparse'))
           for k,rules in old['catalogue'].items() for x in rules]
    monkeypatch.setattr(program_plan.memory,'history',lambda *a:prior)
    assert client.post(API+'/preview',json=m).status_code==409
    generated=dict(m,discovery='compose')
    plan=client.post(API+'/preview',json=generated)
    assert plan.status_code==200,plan.text[:250]
    data=plan.json()
    assert data['night']['comparisons']==12 and data['budget']['executions']==24
    assert data['night']['first']==synth.choose([]) and not data['night']['catalogue']
    for extra in [dict(rounds=10,duration_seconds=28800,observe_seconds=28800),
                  dict(planner='codex'),dict(discovery='unknown'),dict(code='print(1)'),dict(choices={})]:
        assert client.post(API+'/preview',json=dict(generated,**extra)).status_code==422
    request=prepare(client,generated)
    prior.clear()
    assert client.post(API,json=request).status_code==409
    assert client.post(API,json=dict(request,mandate=m)).status_code==409
    assert not client.get(API).json()['total']


def test_mirrored_signals_and_strict_minute_inputs():
    bars = tape()
    mirrored = [replace(b,open=200-b.open,close=200-b.close,low=200-b.high,high=200-b.low)
                for b in bars]
    t, = trades(mirrored, pattern=2, long=False)
    assert t.side=='short' and t.net_pnl==28
    mirrored[6] = replace(mirrored[6], close=D(100))
    t, = trades(mirrored, pattern=2, breakout=False)
    assert t.side=='long' and t.exit_reason=='stop_loss'
    with pytest.raises(ValueError,match='minute'):
        seq.validate_dataset(dict(interval_seconds=300))
    with pytest.raises(ValueError,match='minute'):
        seq.validate_dataset(dict(tick_data=True))


def test_close_and_volume_equality_are_not_confirmations():
    flat = tape()[0]
    for operator in seq.OPERATORS:
        assert not seq.matches(operator,flat,flat)
    p = seq.Parameters(breakout=False)
    assert not seq.trigger(p, flat, D(99), D(101))
    assert not seq.trigger(replace(p,long=False), flat, D(99), D(101))
