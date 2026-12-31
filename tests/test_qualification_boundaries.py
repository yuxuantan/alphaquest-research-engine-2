"""D36 rehearsals and causal boundary checks."""
import csv
from copy import deepcopy
import io

import pytest

from alphaquest import qualification_boundaries as study
from test_research_program import API, prepare, start, wait, portal


def mandate(experiment,repeats=1):
    return dict(version='research-boundaries-v1',stage='study',purpose='Synthetic '+experiment,experiment=experiment,repeats=repeats)


@pytest.mark.parametrize('experiment,limit,n',[('discovery',20152,44),('recovery',40080,60)])
@pytest.mark.parametrize('version',['research-boundaries-v1','research-horizon-v1'])
def test_session(portal,experiment,limit,n,version):
    c,_=portal
    m=dict(mandate(experiment),version=version)
    for change in [dict(repeats=19),dict(repeats=True),dict(repeats=1.0),dict(dataset_id='real'),
                   dict(threshold_ticks=-1),dict(experiment='both'),dict(stage='other'),dict(planner='codex'),dict(reservation_id='final')]:
        assert c.post(API+'/preview',json=dict(m,**change)).status_code==422
    body=prepare(c,m)
    assert body['confirmed_executions']==limit
    assert prepare(c,dict(m,repeats=99))['confirmed_executions']==limit*99
    other_version='research-horizon-v1' if version=='research-boundaries-v1' else 'research-boundaries-v1'
    assert c.post(API,json=dict(body,mandate=dict(m,version=other_version))).status_code==409
    other='discovery' if experiment=='recovery' else 'recovery'
    assert c.post(API,json=dict(body,mandate=dict(m,experiment=other))).status_code==409
    assert c.post(API,json=dict(body,mandate=dict(m,stage='confirmation'))).status_code==409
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


def test_prior_folds_and_distinct_coverage():
    scope,p=study.protocol(1,'discovery','study')
    assert p['history']['trials']==3060
    _,train,valid,test=next(study.folds(scope))
    assert train[-1]<'2022-11' and valid[0][:7]=='2022-11' and valid[-1]<'2023-01'
    assert test[0][:7]=='2023-01'
    for month in ['2022-11','2022-12','2023-01']:
        first=next(d for d in scope['sessions'] if d.startswith(month))
        assert first not in valid[1:]+test
    widths=dict(enumerate([2,4,4,4,6,10,12,14,16]))
    cuts=list(study.partitions(widths,list(widths)[:-1]))
    assert [(c,b) for c,b,_ in cuts]==[(v,b) for v in [4,6,10] for b in ['low','high']]
    assert cuts[0][2][:4]==['quiet','active','active','active']
    assert list(study.partitions(widths,[0,1,2]))==[]
    with pytest.raises(ValueError):
        list(study.partitions(widths,list(widths)))


def test_monitor_threshold_and_paper():
    _,p=study.protocol(1,'recovery','confirmation')
    assert p['history']['trials']==3480
    cfg=p['generator']['adaptive']
    assert study.calibration([2000,1000,None],p)['limit']==5000
    assert study.calibration([5000,-1000,-2000],p)['limit']==11068
    with pytest.raises(ValueError):
        study.calibration([-50,50],p)
    params=study.calibration([11000,-1000],p)
    assert params['limit']==7000
    days=[str(i) for i in range(12)]
    values=[5000,-4000,1000,-4000,3500,3500,3500,8000,-7000]
    fills=[[i,'long',518,520,x+1000,x] for i,x in enumerate(values)]
    kept,events=study.monitor(fills,days,params,cfg)
    assert [f[0] for f in kept]==[0,1,2,3,8]
    assert events==[dict(day='3',index=3,loss_cents=-7000,confirmation='7',restart='8'),
                    dict(day='8',index=8,loss_cents=-7000)]
    assert 'restart' not in study.monitor(fills[:-1],days,params,cfg)[1][0]


def test_disjoint_banks_and_closed_inputs():
    scopes=[study.protocol(n,'discovery',stage) for n in (1,99) for stage in ('study','confirmation')]
    assert len({s['sha256'] for s,p in scopes})==4
    with pytest.raises(ValueError):
        study.protocol(1,'recovery','unknown')
    with pytest.raises(ValueError):
        study.protocol(19,'discovery','study')
    def cancel():
        raise RuntimeError('cancelled')
    with pytest.raises(RuntimeError,match='cancelled'):
        study.evaluate(scopes[0][1],scopes[0][0],cancel,lambda *_:None)


def test_future_prices_cannot_move_cutoff_or_calibration():
    scope,p=study.protocol(1,'recovery','confirmation')
    g=p['generator']
    raw=study.generate(scope['sessions'],g,1)
    # Ensure a noncash conditional choice so this exercises a real monitor freeze.
    shapes={d:(w,(15 if w>=5 else 0,0)) for d,(w,_,_) in raw.items()}
    bank=study.previous.VariedBank(p,lambda:None)
    changed={d:(s if d<'2023-01-17' else (1,(-13,0))) for d,s in shapes.items()}
    first,second=[study.compare(study.OpeningReplay(bank,data),scope,p,{}) for data in (shapes,changed)]
    for arm in study.RECOVERY:
        left,right=first[arm][0],second[arm][0]
        assert left['selected']==right['selected'] and left['freeze']==right['freeze']
        assert [f for f in left['fills'] if f[0]<6]==[f for f in right['fills'] if f[0]<6]
    assert first['recovery'][0]['params']==second['recovery'][0]['params']
    assert first['combined'][0]['selected'].startswith('high')


def test_validation_only_vetoes_and_does_not_move_training_values(monkeypatch):
    scope,p=study.protocol(1,'recovery','study')
    g=p['generator']
    _,train,valid,_=next(study.folds(scope))
    raw=study.generate(scope['sessions'],g,1)
    shapes={day:(w,(15 if w<=2 else 0,0)) for day,(w,_,_) in raw.items()}
    bank=study.previous.VariedBank(p,lambda:None)
    snapshots=[]
    select=study.policy.select
    def inspect(rows,spec):
        if len(rows)==66:
            snapshots.append([{k:r.get(k) for k in ('id','rule','training','evidence','duplicate_of')} for r in rows])
        return select(rows,spec)
    monkeypatch.setattr(study.policy,'select',inspect)
    def decide(data):
        return study.fit(study.OpeningReplay(bank,data),0,train,valid,p)['combined'][1]
    winner=decide(shapes)
    assert winner['cutoff']==4 and winner['band']=='low'
    changed=dict(shapes)
    for day in valid:
        changed[day]=(shapes[day][0],(-12,0))
    assert decide(changed) is None
    assert len(snapshots)==2 and snapshots[0]==snapshots[1]


def test_restarted_trade_can_trigger_again_and_is_never_rewritten():
    _,p=study.protocol(1,'recovery','study')
    cfg=p['generator']['adaptive']
    params=study.calibration([11000,-1000],p)
    days=[f'2023-01-{d:02d}' for d in range(1,10)]
    def schedule(values):
        return [[i,'long',518,520,x+1000,x] for i,x in enumerate(values)]
    values=[-7000,5000,5000,5000,-7000]
    kept,events=study.monitor(schedule(values),days,params,cfg)
    assert [f[0] for f in kept]==[0,4]
    assert events[0]['restart']==events[1]['day']==days[4]
    for suffix in [[0,0,0,0],[9000,9000,9000,-7000]]:
        more,alerts=study.monitor(schedule(values+suffix),days,params,cfg)
        assert more[:2]==kept and alerts[0]==events[0]


@pytest.mark.parametrize('kind,charge',[('discovery',4860),('recovery',6120)])
def test_horizon(kind,charge):
    s,p=study.protocol(99,kind,'confirmation','research-horizon-v1')
    prior,old=study.protocol(99,kind,'confirmation')
    assert len(s['sessions'])==1074 and s['sessions'][-599:]==prior['sessions']
    assert p['screen']==old['screen'] and p['generator']['targets']==old['generator']['targets']
    assert p['history']['trials']==charge==2160+3*sum(p['history']['planned_by_arm'].values())
    assert p['seed_schedule']!=old['seed_schedule']
    for (_,train,valid,test),(_,short,validation,outer) in zip(study.folds(s),study.folds(prior),strict=True):
        assert len({d[:7] for d in train})==44
        assert train[-len(short):]==short and valid==validation and test==outer
        assert train[-1]<valid[0] and (not test or valid[-1]<test[0])
