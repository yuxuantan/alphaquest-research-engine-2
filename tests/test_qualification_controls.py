"""Checks on fixed-seed search parity, time isolation and policy boundaries."""
from copy import deepcopy
from dataclasses import replace
from datetime import timedelta

from alphaquest import qualification_calibration as calibration, qualification_policy as policy
from alphaquest import qualification_search as search
from alphaquest.qualification_replay import Experiment
from test_qualification_policy import settings


def test_all_six_equal_search_and_monthly_freezes():
    window=calibration.scope()
    days=window['sessions']
    # Sparse synthetic coverage, with extra flat minutes for the randomized time control.
    selected=[day for m in window['months'] for day in [d for d in days if d.startswith(m)][:2]]
    tape={day:[] for day in days}
    tape.update(calibration.generate(selected,'strong',1)[0])
    for d in selected:
        bars=tape[d]
        last=bars[-1]
        bars.extend(replace(last,timestamp_utc=last.timestamp_utc+timedelta(minutes=i)) for i in range(1,126))
    config=settings(controls=list(policy.METHODS),repetitions=1)
    events=[]
    a=search.assess(tape,window,config,lambda:None,lambda *_:None,lambda i,row:events.append(i))
    assert events==list(range(1,7))
    assert a['executions']==7*180
    assert set(a['comparisons'])==set(policy.METHODS)
    assert all(row['executions']==180 and row['cash_months']==2 for row in a['nulls'])
    assert all(v['outer_stress']['plus_one']==1 for v in a['comparisons'].values())
    assert a['review']['verdict']==policy.REJECT
    assert a['nulls'][-1]['paired_net']==0
    assert len({r['trace_sha256'] for r in a['nulls']})>1
    # Alter every outer minute without touching the initial fit.
    earlier={day:bars if day<'2023-05' else bars[:3] for day,bars in tape.items()}
    other=search.run(Experiment(earlier,config,'observed',0,lambda:None),window,config,detailed=True)
    assert other['fits'][0]['freeze']==a['observed']['fits'][0]['freeze']
    assert other['fits'][-1]['freeze']!=a['observed']['fits'][-1]['freeze']


def test_procedure_review_boundaries():
    p=settings(fits=7,controls=list(policy.METHODS),repetitions=999)
    o=dict(fits=[{}]*7,selected='a',cash_months=3,stress=dict(net=1))
    comparisons={name:dict(outer_stress=dict(plus_one=.05)) for name in policy.METHODS}
    comparisons['matched']['paired']=dict(median=0,plus_one=.05)
    assert search.review(o,comparisons,p)==dict(verdict=policy.QUALIFIED,reasons=[],release=False)
    for change in [dict(fits=[{}]*6),dict(cash_months=4),dict(selected=None)]:
        assert search.review(dict(o,**change),comparisons,p)['verdict']==policy.INCONCLUSIVE
    assert search.review(o,comparisons,dict(p,repetitions=99))['verdict']==policy.INCONCLUSIVE
    assert search.review(o,{'matched':comparisons['matched']},p)['verdict']==policy.INCONCLUSIVE
    for method in policy.METHODS:
        weaker=deepcopy(comparisons)
        weaker[method]['outer_stress']['plus_one']=.051
        assert search.review(o,weaker,p)['verdict']==policy.REJECT
    comparisons['matched']['paired']['median']=1
    assert search.review(o,comparisons,p)['verdict']==policy.REJECT


def test_no_credit_for_always_holding_cash_after_decay():
    rows=[]
    for case in calibration.SCENARIOS:
        signal=case in ('strong','temporary')
        rows.extend(dict(case=case,acted=signal,detected=signal,stress=dict(net=int(signal)),
                         opportunities=int(signal),captures=int(signal),selected='impulse' if case=='strong' else None,decisions=[]) for _ in range(99))
    assert calibration.summarize(rows)['verdict']==policy.QUALIFIED
    for r in rows:
        if r['case']=='temporary':
            r.update(acted=False,detected=False,captures=0)
    result=calibration.summarize(rows)
    assert not result['checks']['decay'] and result['verdict']==policy.FURTHER
