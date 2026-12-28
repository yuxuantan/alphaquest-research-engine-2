"""AT10/11 independent order, cash and availability expectations."""
from dataclasses import asdict, replace
from decimal import Decimal as D
from io import StringIO
import json
import pytest

from alphaquest.backtest_data import _iter_bars
from alphaquest.execution import execute, Trade
from alphaquest.session_calendar import CT
from alphaquest.strategies import opening_recipe as rule
from alphaquest.strategies.registry import get_strategy
from alphaquest.strategy import ExecutionConfig
from recipe_fixture import source

CONFIG = ExecutionConfig(D(50000), D('.25'), D(2), 0, D('.5'))


def bars():
    return list(_iter_bars(StringIO(source().decode()), CT, 1375))[:1320]


def replay(data, config=CONFIG, **changes):
    record = rule.compile_recipe(asdict(rule.Parameters(**changes)))
    p = rule.restore(json.loads(json.dumps(record)))
    strategy = rule.DEFINITION.create(p,config,instrument_symbol='MNQ')
    events = list(execute(data,strategy,config,capture_decisions=True))
    return [e for e in events if isinstance(e,Trade)], strategy.trace


def test_recipe_contract():
    values = asdict(rule.Parameters())
    saved = rule.compile_recipe(values)
    for bad in [dict(trigger='exec()'),dict(stop_ticks=0),dict(target_ticks=-1),dict(hold_minutes=True),
                dict(lookup='future'),dict(trigger={'trigger':'inside_range'}),dict(tick_window=True),
                dict(contracts=1.0),dict(contracts=2),dict(latest='09:21')]:
        with pytest.raises(ValueError):
            rule.compile_recipe({**values,**bad})
    with pytest.raises(ValueError):
        rule.compile_recipe({k:v for k,v in values.items() if k!='stop_ticks'})
    assert saved['definition_sha256'] != rule.compile_recipe(dict(values,stop_ticks=2))['definition_sha256']
    with pytest.raises(ValueError):
        rule.restore(dict(saved,compiler_sha256='old'))
    for mode in ('fixed_contracts','percentage_risk','native_fixed_contracts'):
        with pytest.raises(ValueError,match='Account sizing'):
            rule.SIZING_SUPPORT.require(rule.Parameters(),mode)
    with pytest.raises(ValueError):
        get_strategy(rule.STRATEGY_ID)


def test_orders():
    data = bars()
    assert replay(data[:55])[0] == []
    trades,trace = replay(data)
    assert len(trades)==12 and sum(t.net_pnl for t in trades)==16
    first, second, third = trades[:3]
    assert (first.entry_bar_number,first.exit_bar_number,first.entry_fill_price,first.exit_fill_price,
            first.gross_pnl,first.net_pnl)==(88,89,102,99,-6,-7)
    assert second.entry_bar_number==second.exit_bar_number and second.net_pnl==-7
    assert third.exit_reason=='recipe_time_exit' and third.net_pnl==3
    assert replay(data[:110])[1]==trace[:len(replay(data[:110])[1])]
    trades,trace = replay(data,latest='09:10')
    assert len(trades)==6 and sum(r['action']=='late_signal' for r in trace)==6
    assert replay(data[:110],target_ticks=4)[0][0].net_pnl==1
    assert replay(data[:110],replace(CONFIG,slippage_ticks=1))[0][0].net_pnl==-8
    data[87]=replace(data[87],open=D(99),low=D(98))
    trades,trace=replay(data[:110])
    assert not trades and trace[-1]['action']=='gap_cancel'
    with pytest.raises(ValueError):
        replay(data[:87]+data[88:110])
    with pytest.raises(ValueError,match='Truncated'):
        replay(data[:109])


def test_short_and_prefix():
    data=bars()[:110]
    for trigger in ('inside_range','below_vwap'):
        data[86]=replace(data[86],low=D('97.5'),close=D('97.5'))
        trades,trace=replay(data,trigger=trigger)
        assert not trades and trace[-1]['action']=='gap_cancel'
        data[87]=replace(data[87],open=D(98),low=D(97))
        trades,trace2=replay(data,trigger=trigger)
        assert trace2==trace[:-1]
        assert trades[0].side=='short' and trades[0].exit_fill_price==D('101.25')
        data=bars()[:110]


def test_coverage_and_private_inputs():
    data=bars()[:110]
    strategy = rule.DEFINITION.create(rule.Parameters(),CONFIG,instrument_symbol='MNQ')
    with pytest.raises(ValueError,match='public minute'):
        strategy.on_bar(replace(data[0],tick_window=object()),None)
    with pytest.raises(ValueError,match='Incomplete session'):
        strategy.on_bar(data[1],None)
    with pytest.raises(ValueError,match='signal stop'):
        replay(data[:86]+[replace(data[86],low=D('99.13'))]+data[87:])
    # Flatten on an earlier calendar cutoff, even if the requested horizon is longer.
    from types import SimpleNamespace
    from datetime import timedelta
    class Early:
        def plan(self,day,flat):
            stamp = data[0].timestamp_utc if day == data[0].timestamp_utc.astimezone(CT).date() else data[55].timestamp_utc
            return SimpleNamespace(cutoff=stamp+timedelta(minutes=33))
    strategy.calendar=Early()
    block=data[55:89]
    block=[replace(b,bar_number=i+1,low=D(100) if i==33 else b.low) for i,b in enumerate(block)]
    trades=[e for e in execute(block,strategy,CONFIG) if isinstance(e,Trade)]
    assert len(trades)==1 and trades[0].exit_reason=='recipe_time_exit' and trades[0].exit_bar_number==34
