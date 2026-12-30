"""Known-truth experiments built in memory. No market source or holdout is opened."""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal as D
from math import sqrt
from random import Random

from . import qualification_search as search
from .optimization_cache import digest
from .qualification_replay import Experiment
from .session_calendar import CT, load_calendar
from .strategy import Bar

VERSION = 'synthetic-recovery-v1'
SCENARIOS = {
    'noise':'Symmetric price innovations with no planted edge.',
    'weak':'A long impulse with a small noisy positive continuation.',
    'strong':'A long impulse with a large persistent continuation.',
    'temporary':'The continuation disappears after May.',
    'conditional':'The continuation occurs only in wider opening ranges.',
    'cost':'A two-tick gross move is consumed by costs.',
}
TARGETS = dict(minimum_repeats=99, maximum_false_positive=0.05, minimum_strong_recovery=0.8,
               minimum_decay_abstention=0.8, confidence_z=1.96)
BARS = 32


def scope():
    calendar = load_calendar(symbol='NQ')
    days = []
    day = date(2023,1,1)
    while day<date(2023,7,1):
        plan = calendar.plan(day)
        if plan.cutoff and plan.cutoff>=datetime(day.year,day.month,day.day,9,5,tzinfo=CT):
            days.append(day.isoformat())
        day += timedelta(days=1)
    return dict(symbol='NQ',sessions=days,months=sorted({d[:7] for d in days}),training_months=4,
                walk_forward='rolling',selected_bars=len(days)*BARS,label='Generated synthetic conditions',
                sha256=digest([VERSION,days,SCENARIOS,BARS]))


def generate(days,case,seed):
    if case not in SCENARIOS:
        raise ValueError('Unknown calibration scenario.')
    tape, opportunities = {}, set()
    for i,day in enumerate(days):
        rng = Random(f'{VERSION}/{case}/{seed}/{day}')
        start = datetime.combine(date.fromisoformat(day),datetime.min.time(),CT)+timedelta(hours=8,minutes=31)
        wide = bool(i%2)
        enabled = (case in ('weak','strong') or case=='temporary' and day[:7]<='2023-05'
                   or case=='conditional' and wide)
        if enabled:
            opportunities.add(day)
        # Prices in ticks. The 08:37 close is known before the 08:38 entry.
        changes = [0]*BARS
        if case=='noise':
            changes[:13] = [rng.choice((-4,4)) for _ in range(13)]
        else:
            changes[6] = 8
            if case=='cost':
                changes[8] = 2
            elif enabled:
                changes[8] = rng.choice((-4,16)) if case=='weak' else rng.randint(20,36)
        tape[day] = []
        price = D(4000+rng.randrange(100))
        # Give both range groups several widths. A binary median can put all
        # days on the same side of a tie in odd-length training windows.
        width = (5 if wide else 1)+rng.randrange(3)
        for j,change in enumerate(changes):
            close = price+D(change)/4
            spread = D(width if j<6 else 1)/4
            stamp = start+timedelta(minutes=j)
            tape[day].append(Bar(j+1,stamp.astimezone(timezone.utc),day,stamp.strftime('%H:%M'),
                                  price,max(price,close)+spread,min(price,close)-spread,close,
                                  D(100),D(50),D(50),()))
            price = close
    return tape, opportunities


def trial(spec,window,case,seed,check):
    tape,truth = generate(window['sessions'],case,seed)
    replay = Experiment(tape,spec,'observed',0,check)
    # Ground truth is held outside the selection interface.
    result = search.run(replay,window,spec,detailed=True)
    decisions = []
    for fit in result['fits'][:-1]:
        out = fit['outer']
        selected = fit['selected']
        days = out['days']
        active = sum(day in truth for day in days)
        captures = off_signal = 0
        if selected:
            orders = replay.timing(selected,selected['hold'],days)
            for day,order in zip(days,orders,strict=True):
                if order and order[0]=='long' and order[1]==518:
                    if day in truth:
                        captures += 1
                    else:
                        off_signal += 1
        decisions.append(dict(month=out['month'],selected=selected and selected['id'],
                              freeze=fit['freeze'],verdicts=fit['verdicts'],opportunities=active,
                              captures=captures,off_signal=off_signal,stress=out['stress']))
    opportunities = sum(f['opportunities'] for f in decisions)
    hits = sum(f['captures'] for f in decisions)
    return dict(case=case,seed=seed,decisions=decisions,executions=result['executions'],
                stress=result['stress'],base=result['base'],cash_months=result['cash_months'],
                opportunities=opportunities,captures=hits,selected=result['selected'],
                detected=hits>0 and result['stress']['net']>0,acted=result['cash_months']<len(decisions))


def interval(count,n):
    z = TARGETS['confidence_z']
    p = count/n
    center = (p+z*z/(2*n))/(1+z*z/n)
    radius = z*sqrt(p*(1-p)/n+z*z/(4*n*n))/(1+z*z/n)
    return dict(count=count,total=n,rate=p,low=max(0.,center-radius),high=min(1.,center+radius))


def summarize(rows):
    by_case = {}
    for case in SCENARIOS:
        group = [r for r in rows if r['case']==case]
        n = len(group)
        by_case[case] = dict(acted=interval(sum(r['acted'] for r in group),n),
            detection=interval(sum(r['detected'] for r in group),n),
            positive=interval(sum(r['stress']['net']>0 for r in group),n),
            final_cash=interval(sum(not r['selected'] for r in group),n),
            sustained=interval(sum(r['detected'] and bool(r['selected']) for r in group),n),
            recovered_then_cash=interval(sum(r['captures']>0 and not r['selected'] for r in group),n),
            opportunities=sum(r['opportunities'] for r in group),captures=sum(r['captures'] for r in group),
            off_signal=sum(d['off_signal'] for r in group for d in r['decisions']),
            missed=sum(not r['detected'] for r in group if r['opportunities']))
    checks = dict(noise=by_case['noise']['acted']['high']<=TARGETS['maximum_false_positive'],
                  cost=by_case['cost']['acted']['high']<=TARGETS['maximum_false_positive'],
                  recovery=by_case['strong']['detection']['low']>=TARGETS['minimum_strong_recovery'],
                  sustained=by_case['strong']['sustained']['low']>=TARGETS['minimum_strong_recovery'],
                  decay=by_case['temporary']['recovered_then_cash']['low']>=TARGETS['minimum_decay_abstention'])
    enough = all(x['acted']['total']>=TARGETS['minimum_repeats'] for x in by_case.values())
    verdict = 'INCONCLUSIVE' if not enough else 'QUALIFIED FOR REVIEW' if all(checks.values()) else 'RESEARCH FURTHER'
    return dict(scenarios=by_case,checks=checks,verdict=verdict,release=False)


def evaluate(spec,window,check,notify):
    rows = []
    for seed in range(1,spec['repetitions']+1):
        for name in SCENARIOS:
            check()
            row = trial(spec,window,name,seed,check)
            rows.append(row)
            notify(len(rows),row)
    return dict(result='complete',calibration=rows,review=summarize(rows),
                executions=sum(r['executions'] for r in rows))
