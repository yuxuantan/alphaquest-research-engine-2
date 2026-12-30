"""D32 detector checks. Only the isolated rehearsal namespace is executed here."""
from copy import deepcopy
import csv
import io

import pytest

from alphaquest import qualification_power as power
from alphaquest.qualification_replay import Experiment
from alphaquest.qualification_search import run
from alphaquest.qualification_rules import rule
from test_research_program import API, prepare, start, wait, portal


def mandate(repeats=1):
    return dict(version='research-power-v1', purpose='Synthetic detection power', repeats=repeats)


def test_protocol():
    scope,p=power.protocol(1)
    _,study=power.protocol(99)
    assert p['generator']['bank']!='study' and study['generator']['bank']=='study'
    assert p['history']==study['history'] and p['history']['trials']==2160
    assert p['history']['planned']==150 and len(p['generator']['scenarios'])==13
    assert len(scope['months'])==16 and scope['training_months']==12
    assert not p['paired'] and not p['control_methods']
    shocks=power.draws(scope['sessions'],'rehearsal',1)
    for side,sign in (('long',1),('short',-1)):
        for drift in [6,8,10,14]:
            shapes,truth=power.patterns(shocks,power.CASES[f'{side}_{drift}'])
            assert truth==set(scope['sessions'])
            assert all(shapes[d][1]-shocks[d][1]==sign*drift for d in truth)
        _,truth=power.patterns(shocks,power.CASES[side+'_conditional'])
        assert truth=={d for d,(width,_) in shocks.items() if (width>=4)==(sign==1)}
    with pytest.raises(ValueError):
        power.protocol(5)


@pytest.mark.parametrize('name',['long_temporary','short_conditional'])
def test_native_search_parity(name):
    window,p=power.protocol(1)
    shapes,_=power.patterns(power.draws(window['sessions'],'rehearsal',1),power.CASES[name])
    tape={day:power.bars(day,shape) for day,shape in shapes.items()}
    native=Experiment(tape,p,'observed',0,lambda:None)
    fast=power.GeneratedReplay(power.PatternBank(p,lambda:None),shapes)
    assert run(native,window,p,detailed=True)==run(fast,window,p,detailed=True)


def test_stop_and_recovery_guard():
    scope,spec=power.protocol(1)
    def cancel():
        raise RuntimeError('cancelled')
    with pytest.raises(RuntimeError, match='cancelled'):
        power.evaluate(spec,scope,cancel,lambda *_:None)
    with pytest.raises(ValueError, match='Incomplete'):
        power.summarize([],spec['generator'])


def test_realized_anchor_costs():
    scope,p=power.protocol(1)
    days=scope['sessions'][:4]
    bank=power.PatternBank(p,lambda:None)
    for name,design,sign in [('impulse',0,1),('reversion',1,-1)]:
        r=rule(name,design)
        for drift in (0,6,8,10,14):
            shapes={day:(1+i,sign*drift+(-10 if i%2 else 10)) for i,day in enumerate(days)}
            replay=power.GeneratedReplay(bank,shapes)
            for slip in (1,2):
                assert replay.path(r,5,slip,days)==[(sign*m-1-2*slip)*500 for _,m in shapes.values()]
            assert replay.timing(r,5,days)==[('long' if sign>0 else 'short',518,522)]*4


def test_power_session(portal):
    c,_=portal
    m=mandate()
    for change in [dict(repeats=5),dict(repeats=True),dict(repeats=1.0),dict(dataset_id='real'),dict(controls='all'),
                   dict(approval='bypass'),dict(seed=1),dict(planner='codex'),dict(reservation_id='final')]:
        assert c.post(API+'/preview',json=dict(m,**change)).status_code==422
    body=prepare(c,m)
    assert body['confirmed_executions']==13*308
    assert prepare(c,mandate(99))['confirmed_executions']==99*13*308
    assert c.post(API,json=dict(body,mandate=mandate(99))).status_code==409
    s=start(c,body)
    assert start(c,body)['id']==s['id']
    path=API+'/'+s['id']
    report=wait(c,s['id'],120)
    session=report['session']
    a=session['records']['assessment']
    assert session['status']=='complete',str(a)[:250]
    assert a['review']['verdict']=='INCONCLUSIVE' and not a['review']['release']
    assert not session['usage']['calls'] and len(a['calibration'])==13
    assert c.get(path+'/readiness').json()['operational']
    assert c.get(API+'/inventory').json()['rows']==[]
    assert c.get(path+'/final').json() is None
    bank={r['case']:r for r in a['calibration']}
    assert not bank['noise']['acted']
    for side in ('long','short'):
        strong=bank[side+'_14']
        assert strong['detected'] and strong['captures']==strong['opportunities']>0
        expired=bank[side+'_temporary']
        assert expired['captures'] and expired['post_trades']>0
        assert expired['months_to_cash'] in (1,2,3,None)
    rows=list(csv.DictReader(io.StringIO(c.get(path+'/downloads/csv').text)))
    assert len(rows)==14 and rows[1]['case']=='noise' and rows[1]['post_trades']=='0'
    invalid=deepcopy(a['calibration'])
    invalid[-1]['seed']=2
    with pytest.raises(ValueError,match='seed'):
        power.summarize(invalid,session['night']['qualification']['generator'])


def test_detection_checks_require_separation_and_both_directions():
    # Fabricated outcomes exercise the decision boundaries without drawing the study bank.
    _,spec=power.protocol(99)
    g=spec['generator']
    rows=[]
    for seed in g['seeds']:
        for case in g['case_order']:
            rows.append(dict(case=case,seed=seed,decisions=[],opportunities=int(case!='noise'),
                             stress=dict(net=0),captures=0,captured_net=0,inactive=0,mistimed=0,
                             post_trades=0,post_net=0,acted=False,detected=False,months_to_cash=None))
    abstain=power.summarize(rows,g)
    assert abstain['verdict']=='RESEARCH FURTHER' and abstain['checks']['noise']
    assert abstain['scenarios']['long_temporary']['delays']=={}
    assert abstain['scenarios']['short_6']['missed']==99

    for row in rows:
        if row['case'] in ('long_6','long_14','short_14','short_6'):
            row.update(acted=True,detected=True,captures=1,captured_net=1,stress=dict(net=1))
    complete=power.summarize(rows,g)
    assert complete['verdict']=='QUALIFIED FOR REVIEW' and not complete['release']
    for row in rows:
        if row['case']=='short_6' and row['seed']>7:
            row.update(detected=False,captured_net=-1,stress=dict(net=-1))
    weak=power.summarize(rows,g)
    assert not weak['checks']['short_weak'] and weak['verdict']=='RESEARCH FURTHER'
    assert weak['scenarios']['short_6']['traded']['count']==99
    rows[0].update(acted=True,inactive=1,stress=dict(net=-1))
    assert not power.summarize(rows,g)['checks']['noise']
