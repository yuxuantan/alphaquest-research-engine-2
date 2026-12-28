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


def test_at08_and_at09(portal):
    from decimal import Decimal as D
    from alphaquest.event_measurement import measure
    s, data = sample(portal)
    summary, files = measure(s,data)
    primary = summary['primary']
    assert [D(r['net']) for r in files['events'] if r['horizon']==5]==[D('2.5'),D('-2.5'),D('.5')]
    assert D(primary['net_usd']['total'])==1 and primary['net']['positive']==2
    assert D(primary['net']['mean'])==D(1)/6
    assert D(primary['control_net']['mean'])==D('.5')
    assert D(primary['difference']['mean'])==-D(1)/3
    assert D(primary['difference_usd']['total'])==-2
    assert D(primary['stressed']['mean'])==-D(1)/3
    assert summary['result']=='inconclusive'
    for day in s['schedule']:
        day['end']='09:16'
    cut,files = measure(s,data)
    assert cut['primary']['pairs']==2 and D(cut['primary']['net']['total'])==0
    assert D(cut['primary']['difference']['mean'])==D('-.5')
    assert cut['primary']['event_exclusions']=={'beyond_window':1}
    assert cut['horizons']['3']['all_events']['pairs']==3
    assert all(h['common_pairs']['pairs']==1 for h in cut['horizons'].values())
    assert summary['groups']['regime']['wide']['pairs']==0


@pytest.mark.parametrize('case,result,reason', [
    ('equal','rejected','no_matched_advantage'),
    ('positive','advance','exploratory_review_only'),
    ('fragile','inconclusive','cost_sensitive'),
    ('concentrated','inconclusive','block_sensitive'),
    ('gap','inconclusive','insufficient_complete_pairs'),
    ('empty','inconclusive','no_eligible_event')])
def test_routing(portal,case,result,reason):
    from alphaquest.event_measurement import measure
    summary,files = measure(*sample(portal,case))
    assert (summary['result'],summary['reason'])==(result,reason)
    assert summary['primary']['pairs']=={'empty':0,'gap':11}.get(case,12)
    if case=='gap':
        assert summary['primary']['event_exclusions']=={'missing_next_open':1}


def test_missing_control_never_rematched_and_zero_net_rejects(portal):
    from decimal import Decimal as D
    from alphaquest.event_measurement import measure
    s,data=sample(portal,'positive',commission='1',slippage_ticks=2)
    baseline,tables=measure(s,data)
    assert baseline['reason']=='nonpositive_after_costs'
    assert D(baseline['primary']['net']['mean'])==0
    control=tables['matches'][-1]['control_day']
    del data[control]['09:20']
    after,changed=measure(s,data)
    assert after['primary']['pairs']==11 and after['primary']['labels']==12
    assert after['primary']['pair_exclusions']=={'control_missing_path_minute':1}
    assert changed['matches']==tables['matches']
    assert after['result']=='inconclusive'


def test_short_clock_and_cutoff_boundaries(portal):
    from dataclasses import replace
    from alphaquest.event_detection import detect,label
    s,data=sample(portal,'short',trigger='below_vwap')
    session=s['schedule'][1]
    bars=data[session['day']]
    first=detect(s,session,bars)[0][0]
    assert detect(dict(s,rule=dict(s['rule'],latest='09:02')),session,bars)[0][0]==first
    assert not detect(dict(s,rule=dict(s['rule'],latest='09:01')),session,bars)[0]
    bars['09:07']=data[s['schedule'][2]['day']]['09:07']
    assert label(first,bars,'09:25',5,-1)['reason']=='clock_mismatch'
    bars['09:01']=replace(bars['09:01'],close=101)
    assert not detect(dict(s,rule=dict(s['rule'],latest='09:02')),session,bars)[0]
