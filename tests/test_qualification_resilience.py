"""D35 rehearsals and causal boundary checks."""
import csv
from copy import deepcopy
import io

import pytest

from alphaquest import qualification_resilience as study
from alphaquest import qualification_rules as rules
from test_research_program import API, prepare, start, wait, portal


def mandate(experiment,repeats=1):
    return dict(version='research-resilience-v1',purpose='Synthetic '+experiment,experiment=experiment,repeats=repeats)


def test_causal_restart():
    _,p=study.protocol(1,'recovery')
    settings=p['generator']['monitor']
    days=[f'2023-02-{i:02d}' for i in range(1,25)]
    def run(values,recover=True):
        fills=[[i,'long',518,520,v+1000,v] for i,v in enumerate(values)]
        return study.monitor(fills,days,settings,recover)
    losses=[-3000]*6
    assert not run(losses[:-1]+[-2999])[1]
    values=losses+[5000,-1000,-1000,1000,0,1000]
    assert not run(values[:-1])[1][0].get('confirmation')
    kept,events=run(values)
    assert len(kept)==6 and events==[dict(day=days[5],index=5,loss_cents=-18000,confirmation=days[11])]
    kept,events=run(values+losses)
    assert [f[0] for f in kept]==[*range(6),*range(12,18)]
    assert events[0]['restart']==days[12] and events[1]['day']==days[17]
    assert len(run(values+losses,False)[0])==6
    assert run([1000])[1]==[]
    assert 'confirmation' not in run(losses+[1000,1000,-2000])[1][0]


def test_native_clock():
    _,p=study.protocol(1,'discovery')
    day='2023-03-14'
    bank=study.VariedBank(p,lambda:None)
    for delay in (0,3):
        shape=5,(13,delay)
        tape=study.bars(day,shape)
        assert len(tape)==28 and all(b.high-b.low==2.5 and b.close==4000 for b in tape[:6+delay])
        assert tape[6+delay].close==4004+(delay>0)
        for family,design,side,net in [('impulse',0,'long',4000),('reversion',1,'short',-9000)]:
            assert bank.path(shape,day,rules.rule(family,design),3,2)==(net,(side,518+delay,520+delay))


@pytest.mark.parametrize('experiment,limit,n',[('discovery',16192,44),('recovery',19260,45)])
def test_session(portal,experiment,limit,n):
    c,_=portal
    m=mandate(experiment)
    for change in [dict(repeats=19),dict(repeats=True),dict(repeats=1.0),dict(dataset_id='real'),
                   dict(threshold_ticks=-1),dict(experiment='both'),dict(planner='codex'),dict(reservation_id='final')]:
        assert c.post(API+'/preview',json=dict(m,**change)).status_code==422
    body=prepare(c,m)
    assert body['confirmed_executions']==limit
    assert prepare(c,mandate(experiment,99))['confirmed_executions']==limit*99
    other='discovery' if experiment=='recovery' else 'recovery'
    assert c.post(API,json=dict(body,mandate=mandate(other))).status_code==409
    s=start(c,body)
    assert start(c,body)['id']==s['id']
    path=API+'/'+s['id']
    session=wait(c,s['id'],180)['session']
    a=session['records']['assessment']
    assert session['status']=='complete',str(a)[:250]
    assert a['review']['verdict']=='INCONCLUSIVE' and not a['review']['release']
    assert not session['usage']['calls'] and len(a['calibration'])==n
    assert c.get(path+'/readiness').json()['operational']
    assert c.get(API+'/inventory').json()['rows']==[]
    assert c.get(path+'/final').json() is None
    g=session['night']['qualification']['generator']
    rows=list(csv.DictReader(io.StringIO(c.get(path+'/downloads/csv').text)))
    assert len(rows)==n+1 and [r['arm'] for r in rows[1:1+len(g['arms'])]]==g['arms']
    assert rows[1]['case']=='noise' and rows[1]['alerts']=='0' and rows[1]['restarts']=='0'
    with pytest.raises(ValueError,match='Incomplete'):
        study.summarize(a['calibration'][:-1],g)
    if experiment=='recovery':
        bad=deepcopy(a['calibration'])
        bad[-1]['decisions'][0]['freeze']='changed'
        with pytest.raises(ValueError,match='Changed'):
            study.summarize(bad,g)


def test_prefix_and_calendar():
    scope,spec=study.protocol(1,'recovery')
    g=spec['generator']
    draws=study.generate(scope['sessions'],g,1)
    shapes,truth=study.plant(draws,g['scenarios']['short_interrupted'])
    assert '2023-02-14' not in truth and '2023-02-15' in truth
    assert '2023-03-15' not in study.plant(draws,g['scenarios']['long_all_15'])[1]
    cache={}
    bank=study.VariedBank(spec,lambda:None)
    def plans(data):
        return study.compare(study.diagnosis.BandReplay(bank,data),scope,spec,cache)
    first=plans(shapes)
    changed={d:(v if d<'2023-01-18' else (3,(12,0))) for d,v in shapes.items()}
    second=plans(changed)
    for arm in study.RECOVERY:
        left,right=first[arm][0],second[arm][0]
        assert left['freeze']==right['freeze']
        assert [f for f in left['fills'] if f[0]<7]==[f for f in right['fills'] if f[0]<7]
    assert len(cache)==9
    def cancel():
        raise RuntimeError('cancelled')
    with pytest.raises(RuntimeError,match='cancelled'):
        study.evaluate(spec,scope,cancel,lambda *_:None)
    with pytest.raises(ValueError):
        study.protocol(1,'both')


def test_discovery_gates():
    _,p=study.protocol(99,'discovery')
    g=p['generator']
    sample=dict(acted=dict(high=.05),clean=dict(low=.8,count=90),net=1,opportunities=80,captures=40,trades=50)
    groups={k:{a:deepcopy(sample) for a in g['arms']} for k in g['case_order']}
    for side in ['long','short']:
        groups[side+'_conditional']['combined']['clean']=dict(low=.5,count=91)
    assert all(study.criteria(groups,{},g).values())
    groups['short_conditional']['combined']['clean']['count']=90
    groups['long_shifted']['combined']['trades']=51
    groups['short_shifted']['combined'].update(trades=0,captures=0,opportunities=0,net=0)
    groups['noise']['longer']['acted']['high']=.051
    assert {k for k,v in study.criteria(groups,{},g).items() if not v}=={
        'short_conditional_gain','short_shifted','long_shifted','noise'}


def test_recovery_gates():
    _,p=study.protocol(99,'recovery')
    g=p['generator']
    sample=dict(acted=dict(high=.05),net=1000,post_net=-100,captures=100,post_trades=100,restored=10,gap_net=-10,skipped=10)
    groups={k:{a:deepcopy(sample) for a in g['arms']} for k in g['case_order']}
    pairs={k:dict(combined=dict(losses=5)) for k in groups}
    for group in groups.values():
        group['recovery'].update(post_net=-25,post_trades=80,captures=95,skipped=9,restored=11,gap_net=-9)
        group['suspended'].update(post_net=0,net=999)
    assert all(study.criteria(groups,pairs,g).values())
    groups['short_band_15']['recovery']['post_net']-=1
    groups['long_all_01']['combined']['post_trades']=0
    groups['long_interrupted']['recovery']['gap_net']=-10
    groups['short_moderate']['recovery']['skipped']=10
    pairs['long_conditional']['combined']['losses']=6
    assert {k for k,v in study.criteria(groups,pairs,g).items() if not v}=={
        'short_band_15','long_all_01','long_interrupted','short_moderate_restart','long_conditional'}
