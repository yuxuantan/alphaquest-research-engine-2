"""D34 causal and portal checks, using the rehearsal namespace only."""
import csv
from copy import deepcopy
import io

import pytest

from alphaquest import qualification_diagnosis as diagnosis
from alphaquest import qualification_power as power
from alphaquest import qualification_suspension as study
from test_research_program import API, prepare, start, wait, portal


def mandate(repeats=1):
    return dict(version='research-suspension-v1',purpose='Synthetic early suspension',repeats=repeats)


def test_causal_trigger_and_reset():
    _,p=study.protocol(1)
    m=p['generator']['monitor']
    def fills(values):
        for i,x in enumerate(values):
            yield [2*i,'long',518,520,x+1000,x]
    assert not study.suspend(fills([-10000]*5),m)
    assert not study.suspend(fills([-3000]*5+[-2999]),m)
    def prefix():
        yield from fills([5000]+[-3000]*6)
        raise AssertionError('Consulted a future outcome')
    assert study.suspend(prefix(),m)==dict(index=12,loss_cents=-18000)
    assert study.suspend(fills([-3000]*6),m)==dict(index=10,loss_cents=-18000)
    assert not study.suspend(fills([-3000]),m)


def test_dates_and_interruption():
    scope,p=study.protocol(1)
    g=p['generator']
    assert len(scope['sessions'])==599 and p['history']['trials']==2160
    assert g['bank']=='rehearsal' and len(g['case_order'])==13
    days={'2023-02-14':(4,12),'2023-02-15':(4,12),'2023-02-16':(4,12)}
    shapes,truth=study.plant(days,g['scenarios']['long_band_expiry'])
    assert truth=={'2023-02-14'} and [m for _,m in shapes.values()]==[27,12,12]
    with pytest.raises(ValueError):
        study.protocol(5)
    with pytest.raises(ValueError,match='Incomplete'):
        study.summarize([],g)
    def cancel():
        raise RuntimeError('cancelled')
    with pytest.raises(RuntimeError,match='cancelled'):
        study.evaluate(p,scope,cancel,lambda *_:None)


def test_unchanged_control_and_causal_shared_fits():
    scope,p=study.protocol(1)
    g=p['generator']
    raw=study.generate(scope['sessions'],'rehearsal',1)
    shapes,_=study.plant(raw,g['scenarios']['long_strong'])
    bank=power.PatternBank(p,lambda:None)
    cache={}
    def run(data,shared):
        return study.compare(diagnosis.BandReplay(bank,data),scope,p,shared)
    first=run(shapes,cache)
    original=diagnosis.compare(diagnosis.BandReplay(bank,shapes),scope,p)
    for arm in ('baseline','longer','within'):
        assert [d['freeze'] for d in first[arm]]==[f['freeze'] for _,f in original[arm]]
    changed={d:((1,-12) if d>='2023-01-01' else v) for d,v in shapes.items()}
    second=run(changed,cache)
    assert second==run(changed,{})
    assert len(cache)==9
    for arm in study.ARMS:
        assert first[arm][0]['freeze']==second[arm][0]['freeze']
    assert second['combined'][0]['fills'][:6]==second['suspended'][0]['fills']
    assert second['suspended'][0]['trigger']['index']==5
    assert len(second['combined'][0]['fills'])>6


def test_session(portal):
    c,_=portal
    m=mandate()
    for change in [dict(repeats=19),dict(repeats=True),dict(repeats=1.0),dict(dataset_id='real'),
                   dict(threshold_ticks=-1),dict(seed=1),dict(planner='codex'),dict(reservation_id='final')]:
        assert c.post(API+'/preview',json=dict(m,**change)).status_code==422
    body=prepare(c,m)
    assert body['confirmed_executions']==24700
    assert prepare(c,mandate(99))['confirmed_executions']==2445300
    assert c.post(API,json=dict(body,mandate=mandate(99))).status_code==409
    s=start(c,body)
    assert start(c,body)['id']==s['id']
    path=API+'/'+s['id']
    session=wait(c,s['id'],150)['session']
    a=session['records']['assessment']
    assert session['status']=='complete',str(a)[:250]
    assert a['review']['verdict']=='INCONCLUSIVE' and not a['review']['release']
    assert not session['usage']['calls'] and len(a['calibration'])==65
    assert c.get(path+'/readiness').json()['operational']
    assert c.get(API+'/inventory').json()['rows']==[]
    assert c.get(path+'/final').json() is None
    groups=a['review']['scenarios']
    for side in ('long','short'):
        assert groups[side+'_strong']['combined']['clean']['count']==1
        assert groups[side+'_strong']['suspended']==groups[side+'_strong']['combined']
    rows=list(csv.DictReader(io.StringIO(c.get(path+'/downloads/csv').text)))
    assert len(rows)==66 and [r['arm'] for r in rows[1:6]]==list(study.ARMS)
    assert rows[1]['case']=='noise' and rows[1]['alerts']=='0'
    bad=deepcopy(a['calibration'])
    bad[-1]['skipped']+=1
    with pytest.raises(ValueError,match='mismatch'):
        study.summarize(bad,session['night']['qualification']['generator'])


def test_criteria_limits_and_empty_exposure():
    _,p=study.protocol(99)
    g=p['generator']
    template=dict(captures=100,net=10000,post_trades=100,post_net=-1000,
                  clean=dict(count=90,low=.80),acted=dict(high=.05))
    results={k:{a:deepcopy(template) for a in study.ARMS} for k in g['case_order']}
    pairs={k:dict(losses=5) for k in results}
    for case,arms in results.items():
        if case.endswith('_conditional'):
            for a in ('longer','within'):
                arms[a]['clean']['count']=89
            for a in ('combined','suspended'):
                arms[a]['clean']['low']=.50
        if g['scenarios'][case]['expires']:
            arms['suspended'].update(captures=95,post_trades=80,post_net=-999)
        else:
            arms['suspended'].update(captures=95,net=9500)
    def review():
        return study.criteria(results,pairs,g['targets'])
    assert len(review())==19 and all(review().values())
    results['long_conditional']['within']['clean']['count']=90
    results['short_conditional']['suspended']['clean']['low']=.499
    results['long_moderate']['suspended']['net']=9499
    pairs['short_moderate']['losses']=6
    results['long_temporary']['suspended']['post_net']=-1000
    results['short_temporary']['suspended']['post_trades']=81
    results['long_band_expiry']['combined']['post_trades']=0
    results['short_band_expiry']['combined']['captures']=0
    results['noise']['baseline']['acted']['high']=.051
    assert {k for k,v in review().items() if not v}=={
        'noise','long_gain','short_conditional_detection','long_moderate_retention','short_moderate_retention',
        'long_temporary','short_temporary','long_band_expiry','short_band_expiry'}


def test_trigger_on_last_fill_has_no_avoided_trade():
    _,p=study.protocol(1)
    monitor=p['generator']['monitor']
    fills=[[i,'long',518,520,-2000,-3000] for i in range(6)]
    trigger=study.suspend(fills,monitor)
    assert trigger==dict(index=5,loss_cents=-18000)
    row=dict(stress=dict(net=-18000,trades=6),skipped_net=0,skipped_post_net=0,
             post_trades=6,post_net=-18000,alerts=1,premature=0,skipped=0,skipped_before=0,captures=0,clean=False)
    pair=study.paired([row],[row])
    assert pair['alerts']==1 and pair['unchanged']==1
    assert not any(pair[k] for k in ('net_change','post_savings','skipped','premature_paths'))
