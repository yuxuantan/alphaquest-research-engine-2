"""M4 causal measurement and admission oracles on the public synthetic bank."""
import pytest
from pydantic import ValidationError

from alphaquest.event_plan import Study, validate
from event_study_fixtures import CASES, upload
from test_research_sessions import portal


def mandate(dataset, **changes):
    return {**dict(version='event-study-is-v1', purpose='After an upside break', dataset_id=dataset['id'],
                   trigger='continuation', latest='09:15', primary=5, clock='America/Chicago',
                   benchmark='paired', endpoint='09:25', commission='0.50', slippage_ticks=0,
                   duration_seconds=180, reserve_seconds=15, storage_mib=64, worker_memory_mib=1024),
            **changes}


def test_admission(portal, monkeypatch):
    client, other = portal
    state = client.app.state
    for case in CASES:
        data = upload(client, case)
        plan = validate(state, Study(**mandate(data)))[0]
        assert plan['plan']['is_bars'] == data['row_count']-55
        assert plan['budget']['executions']==0
        assert len(plan['study']['schedule']) in (6,24)
    def unexpected(*args):
        pytest.fail('Scanned a source before contract checks.')
    monkeypatch.setattr(state.store,'iter_csv',unexpected)
    for change in [dict(clock='UTC'),dict(benchmark=None),dict(primary=6),dict(trigger='python'),
                   dict(volume='future'),dict(worker_memory_mib=True),dict(parent='url')]:
        with pytest.raises(ValidationError):
            Study(**mandate(data,**change))
    for spec in [mandate(other),mandate(data,storage_mib=11),mandate(data,duration_seconds=24)]:
        with pytest.raises(ValueError):
            validate(state, Study(**spec))


def sample(portal, case='three', **kwargs):
    from alphaquest.event_detection import selected
    client, _ = portal
    data = upload(client, case)
    spec = validate(client.app.state, Study(**mandate(data,**kwargs)))[0]
    return spec['study'], selected(client.app.state, spec)


def test_prefix_and_exclusions(portal):
    from dataclasses import replace
    from alphaquest.event_detection import match, label, detect
    spec, data = sample(portal)
    events, _, _ = match(spec, data, lambda:None)
    assert len(events)==3 and len({x['control']['day'] for x in events})==3
    signal = events[0]['signal']
    day = signal['day']
    assert day=='2026-04-07' and signal['at']=='09:02'
    assert len(data)==6 and '2026-04-14' not in data
    bars = data[day]
    assert label(signal,bars,'09:07',5,1)['gross']=='3'
    assert label(signal,bars,'09:06',5,1)['reason']=='beyond_window'
    for clock, reason in [('09:03','missing_next_open'),('09:07','missing_path_minute')]:
        assert label(signal,{k:v for k,v in bars.items() if k!=clock},'09:25',5,1)['reason']==reason
    bars['09:07'] = replace(bars['09:07'],close=0)
    assert match(spec,data,lambda:None)[0]==events
    for daily in data.values():
        for k in list(daily):
            if k>'09:02':
                del daily[k]
    assert match(spec,data,lambda:None)[0][0]==events[0]
    bars['08:31'] = replace(bars['08:31'],volume=0)
    assert detect(spec,spec['schedule'][1],bars)[2][0]['reason']=='invalid_volume'


def test_short_later_close_and_overlaps(portal):
    from dataclasses import replace
    from alphaquest.event_detection import match, label
    spec,data = sample(portal,'short',trigger='below_vwap')
    events,_,_ = match(spec,data,lambda:None)
    signal = events[0]['signal']
    bars = data[signal['day']]
    assert signal['at']=='09:02' and signal['minutes_since_break']==1
    assert label(signal,bars,'09:25',5,-1)['gross']=='2'
    bars['09:03'] = replace(bars['09:03'],close=98)
    after,issues,_ = match(spec,data,lambda:None)
    assert after==events
    assert issues[0]['reason']=='later_trigger' and issues[0]['overlap_minutes']=='3,5,10'
    for key in ('09:03','09:04'):
        del data[events[0]['control']['day']][key]
    assert match(spec,data,lambda:None)[0]==events
