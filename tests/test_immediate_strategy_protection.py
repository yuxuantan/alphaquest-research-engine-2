"""Independent prices and saved evidence for entry-fill protection, including one-leg plans."""
from dataclasses import asdict, replace
from decimal import Decimal as D
from hashlib import sha256
import io
import json

import pytest

from alphaquest.decision_capture import DecisionEvent, DecisionRecorder, LEGACY_VERSION, SIDE_CAR, read_decision_evidence
from alphaquest.execution import Trade, execute
from alphaquest.reporting import generate_report, json_value
from alphaquest.strategy import CloseIntent, EntryIntent, EntryProtection, StopEntriesIntent
from test_native_decisions import CONFIG, bar, source, strategy
from test_vwap_pullback import CONFIG as VWAP_CONFIG, parameters, scenario, replay
from test_relative_strength import CONFIG as RS_CONFIG, Parameters as RSParameters, RelativeStrength


class Orders:
    def __init__(self, entry):
        self.entry = entry

    def on_bar(self, bar, position):
        return self.entry if bar.bar_number == 1 else None

    def on_finish(self, bar, position):
        return CloseIntent('end_of_data') if position else None


@pytest.mark.parametrize('short', [False, True])
@pytest.mark.parametrize('stop,target', [(True, True), (True, False), (False, True), (False, False)])
@pytest.mark.parametrize('touch', ['stop', 'target'])
def test_fill_bar_optional_legs_exact_tick_rounding_costs_and_verified_evidence(tmp_path, short, stop, target, touch):
    # Actual entry is 100.25 long / 99.75 short. 2.1/3.1 point distances
    # round outward to 98/103.5 long and 102/96.5 short on a .25 grid.
    plan = EntryProtection(stop_distance=D('2.1') if stop else None,
                           target_distance=D('3.1') if target else None) if stop or target else None
    entry = EntryIntent(2, 'test', side='short' if short else 'long', timing='next_open', protection=plan)
    low, high = (D(97), D(101)) if touch == 'stop' else (D(99), D(104))
    if short:
        low, high = 200-high, 200-low
    rows = [bar(1), replace(bar(2), low=low, high=high)]
    plain = list(execute(rows, Orders(entry), CONFIG, capture_risk=True))
    captured = list(execute(rows, Orders(entry), CONFIG, capture_risk=True, capture_decisions=True))
    assert [asdict(v) for v in captured if type(v) is not DecisionEvent] == [asdict(v) for v in plain]
    trade, = [v for v in captured if type(v) is Trade]
    active_touch = stop if touch == 'stop' else target
    expected_reference = ((D(102) if short else D(98)) if touch == 'stop' else
                          (D('96.5') if short else D('103.5'))) if active_touch else D(100)
    expected_fill = expected_reference + (D('.25') if short else D('-.25')) if not active_touch or touch == 'stop' else expected_reference
    assert trade.entry_bar_number == trade.exit_bar_number == 2
    assert trade.entry_fill_price == (D('99.75') if short else D('100.25'))
    assert trade.exit_reference_price == expected_reference and trade.exit_fill_price == expected_fill
    assert trade.exit_reason == (('stop_loss' if touch == 'stop' else 'take_profit') if active_touch else 'end_of_data')
    assert trade.net_pnl == (expected_fill-trade.entry_fill_price) * (-1 if short else 1) * 2 * CONFIG.point_value - 4*CONFIG.commission_per_contract_per_side
    attached = [v for v in captured if type(v) is DecisionEvent and v.reason == 'entry_fill_protection']
    assert len(attached) == int(stop or target)
    if attached:
        assert attached[0].stop_price == ((D(102) if short else D(98)) if stop else None)
        assert attached[0].target_price == ((D('96.5') if short else D('103.5')) if target else None)
    report = generate_report(captured, tmp_path/'report', CONFIG, capture_risk=True, capture_decisions=True)
    record = read_decision_evidence(tmp_path/'report'/SIDE_CAR, report['execution_decisions'],
                                   [json.loads(json.dumps(asdict(trade), default=json_value))], report['execution_settings'])
    assert len(record['trades']['1']['bracket_submissions']) == int(stop or target)
    assert bool(record['trades']['1']['stop_updates']) == stop


@pytest.mark.parametrize('policy', ['multicharts', 'reject', 'adverse_first', 'favorable_first'])
@pytest.mark.parametrize('short', [False, True])
def test_target_only_stop_entry_activates_without_inventing_a_stop(policy, short):
    plan = EntryProtection(target_distance=D(5), ambiguity_policy=policy)
    entry = EntryIntent(1, 'stop entry', side='short' if short else 'long', timing='next_open', protection=plan)
    price = D(90) if short else D(110)
    rows = [bar(1), replace(bar(2), high=D(120), low=D(80), close=D(100))]
    # No costs: entry 110/90, target 115/85; the target lies beyond the entry trigger.
    cfg = replace(CONFIG, slippage_ticks=0, commission_per_contract_per_side=D(0))
    events = list(execute(rows, Orders(StopEntriesIntent(((entry, price),))), cfg))
    trade, = [v for v in events if type(v) is Trade]
    assert trade.exit_reason == 'take_profit' and trade.exit_fill_price == (D(85) if short else D(115))
    assert trade.net_pnl == 5 * cfg.point_value


@pytest.mark.parametrize('short', [False, True])
@pytest.mark.parametrize('ohlc,reason,exit_price', [
    ((115,140,80,116), 'take_profit', '130'),
    ((115,142,89,116), 'stop_loss', '90'),
    ((85,100,80,95), 'stop_loss', '85'),
    ((135,140,134,136), 'take_profit', '135'),
])
def test_real_vwap_entry_bar_fixed_anchors_gap_priority_and_two_touch_path(short, ohlc, reason, exit_price):
    rows = scenario(short=short)
    values = tuple(map(D, ohlc))
    if short:
        o,h,l,c = values
        values = 200-o, 200-l, 200-h, 200-c
    rows[122] = replace(rows[122], open=values[0], high=values[1], low=values[2], close=values[3])
    cfg = replace(VWAP_CONFIG, slippage_ticks=0, commission_per_contract_per_side=D(0))
    state, trades, events = replay(rows, parameters(trade_longs=not short, trade_shorts=short), cfg)
    trade, = trades
    assert trade.entry_bar_number == trade.exit_bar_number == 123
    expected = 200-D(exit_price) if short else D(exit_price)
    assert trade.exit_reason == reason and trade.exit_fill_price == expected
    assert state.active_stop == (D(110) if short else D(90))
    assert state.active_target == (D(70) if short else D(130))


def test_legacy_decision_sidecar_stays_readable_without_rewriting(tmp_path):
    events = list(execute(source(), strategy(), CONFIG, capture_decisions=True))
    trades = {v.trade_number:v for v in events if type(v) is Trade}
    stream = io.StringIO()
    settings = json.loads(json.dumps(asdict(CONFIG), default=json_value))
    recorder = DecisionRecorder(stream, settings, version=LEGACY_VERSION)
    for event in events:
        if type(event) is DecisionEvent:
            recorder.observe(event, trades.get(event.trade_number) if event.kind == 'trade_close' else None)
    description = recorder.finish(len(trades))
    path = tmp_path/SIDE_CAR
    original = stream.getvalue().encode()
    path.write_bytes(original)
    description['sha256'] = sha256(original).hexdigest()
    record = read_decision_evidence(path, description,
        [json.loads(json.dumps(asdict(v), default=json_value)) for v in trades.values()], settings)
    assert record['header']['version'] == LEGACY_VERSION
    assert record['header']['bracket_activation'] == 'next_observed_bar_only'
    assert path.read_bytes() == original


@pytest.mark.parametrize('stop,target', [('0.6','1'), ('0','1'), ('0.6','0'), ('0','0')])
def test_relative_strength_freezes_prior_range_and_keeps_disabled_legs(stop, target):
    state = RelativeStrength(RSParameters(stop_frac=D(stop), tgt_frac=D(target)), execution_config=RS_CONFIG)
    state.average_range = 20.0
    plan = state._entry_protection()
    if plan is None:
        assert stop == target == '0'
    else:
        state.average_range = 200.0  # Later range observations cannot move a prepared plan.
        assert plan.stop_distance == (D(12) if D(stop) > 0 else None)
        assert plan.target_distance == (D(20) if D(target) > 0 else None)


def test_relative_strength_enabled_protection_rejects_unavailable_distances():
    state = RelativeStrength(RSParameters(), execution_config=RS_CONFIG)
    with pytest.raises(ValueError, match='positive prior RTH range'):
        state._entry_protection()


@pytest.mark.parametrize('stop', [True, False])
def test_recorded_tick_fill_and_activation_use_the_same_actual_instant(tmp_path, stop):
    from test_tick_datasets import save, bars, CONFIG as TICK_CONFIG, START
    from datetime import timedelta
    store, dataset = save(tmp_path, [(0,100,1,0), (30,100,0,1), (60,100,1,0),
                                    (61,102,0,1), (62,104,0,1), (63,98,1,0), (120,100,1,0)])
    plan = EntryProtection(stop_distance=D(2) if stop else None, target_distance=D(2))
    entry = EntryIntent(1, 'ordered trade', timing='next_open', protection=plan)
    events = list(execute(bars(store,dataset), Orders(entry), TICK_CONFIG, capture_risk=True, capture_decisions=True))
    trade, = [v for v in events if type(v) is Trade]
    activation, = [v for v in events if type(v) is DecisionEvent and v.reason == 'entry_fill_protection']
    assert trade.entry_time_utc == activation.timestamp_utc == START+timedelta(seconds=60)
    assert trade.exit_time_utc == START+timedelta(seconds=61)
    assert trade.exit_fill_price == 102 and trade.net_pnl == 40
    report = generate_report(events, tmp_path/'report', TICK_CONFIG, capture_risk=True, capture_decisions=True,
                             metadata={'dataset': dataset})
    verified = read_decision_evidence(tmp_path/'report'/SIDE_CAR, report['execution_decisions'],
        [json.loads(json.dumps(asdict(trade), default=json_value))], report['execution_settings'])
    assert verified['trades']['1']['bracket_submissions'][0]['timestamp_utc'] == '2026-01-05T14:31:00Z'


@pytest.mark.parametrize('invalid', [
    dict(target_distance=D(2), max_stop_distance=D(1)),
    dict(stop_price=D(90), stop_distance=D(2)),
    dict(target_price=D(110), target_distance=D(2)),
    {},
])
def test_one_leg_plans_still_reject_conflicting_or_absent_bases(invalid):
    with pytest.raises(ValueError):
        EntryProtection(**invalid)


def test_v2_evidence_rejects_an_unknown_activation_reason(tmp_path):
    entry = EntryIntent(1, 'test', timing='next_open', protection=EntryProtection(stop_distance=D(2)))
    events = list(execute([bar(1), bar(2,low='95')], Orders(entry), CONFIG, capture_decisions=True))
    invalid = [replace(v,reason='pretend_fill') if type(v) is DecisionEvent and v.reason == 'entry_fill_protection' else v for v in events]
    with pytest.raises(ValueError, match='unknown bracket activation'):
        generate_report(invalid, tmp_path/'invalid', CONFIG, capture_decisions=True)
