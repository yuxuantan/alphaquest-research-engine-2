from dataclasses import replace
from datetime import timedelta
from decimal import Decimal as D
import pytest
from alphaquest import qualification_rules as rules
from alphaquest.qualification_replay import Experiment
from alphaquest.session_calendar import CT
from test_qualification_policy import settings
from test_sequence_discovery import tape


def test_budget_and_coverage():
    for paired in (True,False):
        p=settings(paired=paired)
        names=set()
        for i in range(4):
            choices=rules.explore(i,p)
            assert len({x['family'] for x in choices})==6 and sum(x['long'] for x in choices)==3
            names.update(x['family'] for x in choices)
            more=rules.adapt(choices)
            assert len({x['rule'] for x in choices+[c for _,c in more]})==10
        assert names==set(p['families'])


def test_native_times_and_controls():
    bars=tape()
    # Keep enough rows for the longest possible exit.
    bars.extend(replace(bars[-1],timestamp_utc=bars[-1].timestamp_utc+timedelta(minutes=i)) for i in (1,2,3))
    day='2023-03-13'
    market={day:bars}
    p=settings()
    source=Experiment(market,p,'observed',0,lambda:None)
    choice=rules.rule('impulse',0)
    actual=source.path(choice,5,2,[day])
    assert actual==[1500] and source.timing(choice,5,[day])==[('long',518,522)]
    for method in ('direction','exit','blocks','timing','reflection','matched'):
        experiment=Experiment(market,p,method,2,lambda:None,source)
        if method=='matched':
            assert experiment.path(choice,5,2,[day])[0] in (1500,-6500)
            assert experiment.timing(choice,5,[day])==source.timing(choice,5,[day])
        assert [b.timestamp_utc for b in experiment.day_bars(day)]==[b.timestamp_utc for b in bars]
        assert experiment.terms(day,True,5)==experiment.terms(day,True,5)
    with pytest.raises(ValueError):
        Experiment(market,p,'matched',1,lambda:None)


def test_relative_and_missing_pair():
    h=tape()[:6]
    b=tape()[6]
    local=b.timestamp_utc.astimezone(CT)
    with pytest.raises(ValueError,match='ESClose'):
        rules.trigger('relative',True,h,b,local)
    h=[replace(x,es_close=D(100)) for x in h]
    assert rules.trigger('relative',True,h,replace(b,es_close=D(101)),local)
    assert not rules.trigger('relative',True,h,replace(b,es_close=D(104)),local)


def test_redundancy():
    dates=['active','quiet']*10
    def profile(side,delay,hold):
        return rules.signature(list(range(20)),[(side,510+delay,510+delay+hold)]*20,dates)
    left=profile('long',0,5)
    assert rules.similarity(left,profile('long',1,5),settings())['duplicate']
    assert not rules.similarity(left,profile('short',0,5),settings())['duplicate']
    assert not rules.similarity(left,profile('long',0,7),settings())['duplicate']
