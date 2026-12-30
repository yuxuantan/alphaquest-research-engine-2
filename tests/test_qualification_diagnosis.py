"""AT43. Only fabricated outcomes or the dedicated rehearsal namespace."""
import csv
import io
from copy import deepcopy

import pytest

from alphaquest import qualification_diagnosis as study
from alphaquest import qualification_power as power
from alphaquest.qualification_replay import Experiment
from alphaquest.qualification_search import run
from test_research_program import API, prepare, start, wait, portal


def mandate(repeats=1):
    return dict(version='research-diagnosis-v1', purpose='Synthetic missed signals', repeats=repeats)


def test_prospective_design():
    scope,p=study.protocol(1)
    g=p['generator']
    assert len(scope['months'])==28 and scope['training_months']==24
    assert g['bank']=='rehearsal' and len(g['case_order'])==11
    assert g['training']==dict(baseline=11,longer=23,expanded=11,within=11)
    assert p['history']['trials']==2160 and g['version']!=power.VERSION
    assert p['screen']==power.protocol(1)[1]['screen']
    with pytest.raises(ValueError):
        study.protocol(19)
    with pytest.raises(ValueError,match='Incomplete'):
        study.summarize([],g)
    def cancel():
        raise RuntimeError('stop')
    with pytest.raises(RuntimeError, match='stop'):
        study.evaluate(p,scope,cancel,lambda *_:None)


def test_bands_are_causal_and_native():
    scope,p=study.protocol(1)
    days=scope['sessions'][:12]
    shapes={day:(i//2+1, -4 if i%2 else 26) for i,day in enumerate(days)}
    replay=study.BandReplay(power.PatternBank(p,lambda:None), shapes)
    native=Experiment({d:power.bars(d,v) for d,v in shapes.items()},p,'observed',0,lambda:None)
    for d in study.additions():
        ordinary=study.rules.rule(d['family'],d['design'])
        for slip in [1,2]:
            path=native.path(ordinary,5,slip,days)
            assert replay.path(d,5,slip,days)==[x if (i>=6)==(d['band']=='wide') else None
                                               for i,x in enumerate(path)]
        assert replay.timing(d,5,days)==[x if (i>=6)==(d['band']=='wide') else None
                                        for i,x in enumerate(native.timing(ordinary,5,days))]
    assert len({d['rule'] for d in study.additions()})==4


def test_baseline_parity_and_future_invariance():
    scope,p=study.protocol(1)
    shocks=study.draws(scope['sessions'],'rehearsal',1)
    shapes,_=power.patterns(shocks,p['generator']['scenarios']['long_conditional'])
    bank=power.PatternBank(p,lambda:None)
    plans=study.compare(study.BandReplay(bank,shapes),scope,p)
    regular=dict(scope,training_months=12,months=scope['months'][-16:])
    actual=run(power.GeneratedReplay(bank,shapes),regular,p,detailed=True)
    assert [f['freeze'] for _,f in plans['baseline']]==[f['freeze'] for f in actual['fits']]
    assert len(plans['longer'][0][0])>len(plans['baseline'][0][0])
    for (_,left),(_,right) in zip(plans['expanded'],plans['within'],strict=True):
        for l,r in zip(left['candidates'],right['candidates'],strict=True):
            assert l['id']==r['id'] and l['training']==r['training'] and l['validation']==r['validation']
            if 'band' not in l:
                assert l==r
    altered={d:((1,-11) if d>='2023-01' else v) for d,v in shapes.items()}
    future=study.compare(study.BandReplay(bank,altered),scope,p)
    for arm in study.ARMS:
        assert plans[arm][0][1]['freeze']==future[arm][0][1]['freeze']


def test_status_and_overlap():
    assert study.diagnose({},None)=='absent'
    assert study.diagnose({'a':[]},'b')=='outranked'
    assert study.diagnose({'a':[]},'a')=='selected'
    matches={'a':['cost','sample'],'b':['cost'],'c':['cost']}
    assert study.diagnose(matches,None)=='blocked'
    row=dict(case='long_weak',decisions=[dict(matches=matches,status='blocked')],stress=dict(net=0),
             captures=0,opportunities=5,post_trades=0,post_net=0,inactive=0,mistimed=0,
             acted=False,detected=False,clean=False)
    m=study.metrics([row])
    assert m['alone']==dict(cost=1) and m['overlap']==dict(cost=1,sample=1)


def test_diagnosis_session(portal):
    c,_=portal
    m=mandate()
    for change in [dict(repeats=19),dict(repeats=True),dict(repeats=1.0),dict(dataset_id='real'),
                   dict(arms=['within']),dict(seed=1),dict(planner='codex'),dict(reservation_id='final')]:
        assert c.post(API+'/preview',json=dict(m,**change)).status_code==422
    body=prepare(c,m)
    assert body['confirmed_executions']==11*1472
    assert prepare(c,mandate(99))['confirmed_executions']==99*11*1472
    assert c.post(API,json=dict(body,mandate=mandate(99))).status_code==409
    s=start(c,body)
    assert start(c,body)['id']==s['id']
    path=API+'/'+s['id']
    session=wait(c,s['id'],120)['session']
    a=session['records']['assessment']
    assert session['status']=='complete',str(a)[:250]
    assert a['review']['verdict']=='INCONCLUSIVE' and not a['review']['release']
    assert not session['usage']['calls'] and len(a['calibration'])==44
    assert c.get(path+'/readiness').json()['operational']
    assert c.get(API+'/inventory').json()['rows']==[]
    assert c.get(path+'/final').json() is None
    groups=a['review']['scenarios']
    for side in ('long','short'):
        case=groups[side+'_conditional']
        assert case['baseline']['status']=={'absent':4}
        assert not case['expanded']['status'].get('absent')
        assert not case['within']['overlap'].get('coverage')
        assert groups[side+'_strong']['baseline']['clean']['count']==1
    rows=list(csv.DictReader(io.StringIO(c.get(path+'/downloads/csv').text)))
    assert len(rows)==45 and [r['arm'] for r in rows[1:5]]==list(study.ARMS)
    assert rows[1]['case']=='noise' and rows[1]['absent_months']=='0'
    bad=deepcopy(a['calibration'])
    bad[0]['arm']='within'
    with pytest.raises(ValueError,match='disordered'):
        study.summarize(bad,session['night']['qualification']['generator'])


def test_paired_criteria_with_fabricated_counts():
    # No price paths. Force every criterion to pass, then break one comparison at a time.
    _,p=study.protocol(99)
    g=p['generator']
    bank={}
    for seed in g['seeds']:
        for case in g['case_order']:
            for arm in study.ARMS:
                passes=(case.endswith('_strong') or case.endswith('_moderate') and arm=='longer'
                        or case.endswith('_conditional') and arm=='within' or case.endswith('_temporary'))
                bank[seed,case,arm]=dict(seed=seed,case=case,arm=arm,clean=passes,acted=passes,detected=passes,
                    stress=dict(net=int(passes)),decisions=[],captures=int(passes),opportunities=int(case!='noise'),
                    inactive=0,post_trades=0,post_net=0,mistimed=0,months_to_cash=0)
    def review():
        return study.summarize(list(bank.values()),g)
    result=review()
    assert all(result['checks'].values()) and result['verdict']=='QUALIFIED FOR REVIEW'
    assert not result['release']
    assert result['pairs']['long_conditional']['within_expanded']==dict(gains=99,losses=0)
    for i in range(1,100):
        bank[i,'short_moderate','baseline']['clean']=True
    tied=review()
    assert tied['verdict']=='RESEARCH FURTHER' and not tied['checks']['short_longer']
    assert tied['pairs']['short_moderate']['longer_baseline']==dict(gains=0,losses=0)
    bank[1,'noise','expanded']['acted']=True
    bank[1,'long_temporary','within']['post_net']=-1
    bank[1,'short_temporary','within']['post_trades']=1
    for i in range(1,50):
        bank[i,'long_conditional','within']['clean']=False
    failed=review()['checks']
    assert not any(failed[k] for k in ('noise','long_expiry','short_expiry','long_conditional'))
    assert failed['long_gains'] and failed['long_strong']
