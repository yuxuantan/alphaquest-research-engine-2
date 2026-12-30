"""D34. Synthetic paired tests of combined training and monthly suspension."""
from collections import deque
from random import Random

from . import qualification_diagnosis as diagnosis, qualification_policy as policy
from . import qualification_power as power, qualification_search as search
from .optimization_cache import digest
from .program_nested import measure, windows
from .qualification_calibration import interval

VERSION = 'early-suspension-v1'
ARMS = ('baseline', 'longer', 'within', 'combined', 'suspended')


def protocol(repeats):
    scope, spec = diagnosis.protocol(repeats)
    g = spec['generator']
    cases = g['scenarios']
    for side in ('long', 'short'):
        expiry = cases[side+'_temporary']['expires']
        cases[side+'_temporary']['expires'] = expiry+'-01'
        cases[side+'_band_expiry'] = dict(cases[side+'_conditional'], expires=expiry+'-15')
    for field in ('match','reasons','decay'):
        del g[field]
    g.update(version=VERSION, case_order=list(cases), arms=list(ARMS),
             seed_schedule=VERSION+'/{bank}/{seed}. Shared daily width and shock across cases and approaches.',
             signal='Up 16 ticks at 08:37. Enter at 08:38. Add fair ±12 ticks and active signed drift at 08:39.',
             expiry='Drift stops before the first bar of the stated Chicago date. Inactive days have zero drift.',
             training={a:11 if a in ('baseline','within') else 23 for a in ARMS},
             proposals={a:10 if a in ('baseline','longer') else 14 for a in ARMS},
             coverage='Every added rule checks both regimes inside its own declared opening range.',
             monitor=dict(trades=6, threshold_ticks=-36, threshold_cents=-36*spec['costs']['tick'],
                          rule='At or below threshold after a completed trade, stop new entries until the next monthly fit. Reset each month.'),
             premature='An alert suppresses at least one later scheduled entry before expiry.',
             targets=dict(minimum_repeats=99, maximum_noise=.05, minimum_persistent=.80, minimum_conditional=.50,
                          retention=.95, max_lost=5, minimum_reduction=.20,
                          interval='Individual 95% Wilson bounds across seeds, z = 1.96.',
                          combined='Beat both single changes on conditional clean detections for each side.',
                          expiry='Reduce post-expiry entries and improve post-expiry net. Retain earlier captures and at least full unguarded net.'))
    spec['history']['planned_by_arm'] = {a:15*n for a,n in g['proposals'].items()}
    spec['seed_schedule'] = g['seed_schedule']
    scope.update(sha256=digest([g,scope['sessions']]),label='Synthetic early suspension')
    return scope,spec


def generate(days, bank, seed):
    rng = Random(f'{VERSION}/{bank}/{seed}')
    return {day:(rng.randint(1,6),rng.choice((-12,12))) for day in days}


def plant(draws, case):
    """A date-level cutoff allows signals to disappear between monthly reviews."""
    expiry = case['expires']
    if not expiry:
        return power.patterns(draws,case)
    shapes,active = power.patterns(draws,dict(case,expires=None))
    for day in tuple(active):
        if day>=expiry:
            active.remove(day)
            shapes[day] = draws[day]
    return shapes,active


def suspend(fills, monitor):
    """Only completed stressed trades enter the window. Nothing after an alert is read."""
    last = deque(maxlen=monitor['trades'])
    for index, *_, stress in fills:
        last.append(stress)
        if len(last)==last.maxlen and sum(last)<=monitor['threshold_cents']:
            return dict(index=index, loss_cents=sum(last))
    return None


def freeze(replay, i, train, valid, spec):
    base,_ = search.fit(replay,i,train,valid,spec,lambda *_:None)
    within = dict(diagnosis.extensions(replay,train,valid,base,spec))['within']
    return [(f['freeze'],f['selected']) for f in (base,within)]


def schedule(replay, choice, days, spec):
    if choice is None:
        return []
    if 'band' in choice:
        if not choice['eligible'] or choice['verdict']!=policy.QUALIFIED:
            raise ValueError('Unqualified opening rule.')
        base,stress = (replay.path(choice,choice['hold'],k,days) for k in (1,2))
    else:
        base,stress = search.apply(replay,choice,days)
    orders = replay.timing(choice,choice['hold'],days)
    fills = []
    for index,(order,b,s) in enumerate(zip(orders,base,stress,strict=True)):
        if (order is None)!=(s is None) or (b is None)!=(s is None):
            raise ValueError('Unreconciled native fill.')
        if order:
            fills.append([index,*order,b,s])
    return fills


def compare(replay, scope, spec, cache):
    """Share only exact training and validation prefixes within a single seed."""
    short = dict(scope,months=scope['months'][-16:],training_months=12)
    decisions = {a:[] for a in ARMS}
    for i,(regular,extended) in enumerate(zip(windows(short),windows(scope),strict=True)):
        train,valid,test = regular
        if extended[1:]!=regular[1:]:
            raise ValueError('Unpaired review dates.')
        key = (i,tuple(replay.shapes[d] for d in extended[0]+valid))
        if key not in cache:
            current,within = freeze(replay,i,train,valid,spec)
            longer,combined = freeze(replay,i,extended[0],valid,spec)
            cache[key] = dict(baseline=current,longer=longer,within=within,combined=combined)
        for arm,(seal,choice) in cache[key].items():
            d = dict(freeze=seal,selected=choice and choice['id'],month=test[0][:7] if test else 'final')
            if test:
                d['fills'] = schedule(replay,choice,test[1:],spec)
            decisions[arm].append(d)
        # A guarded path is a prefix of the same native, session-flat opportunity schedule.
        guarded = decisions['combined'][-1].copy()
        if test:
            fills = guarded['fills']
            trigger = suspend(fills,spec['generator']['monitor'])
            if trigger:
                trigger['day'] = test[1+trigger['index']]
                guarded.update(trigger=trigger,fills=[f for f in fills if f[0]<=trigger['index']])
        decisions['suspended'].append(guarded)
    return decisions


def score(seed,name,arm,decisions,months,case,active,spec):
    """Attach planted labels only after the schedules and suspension decisions are frozen."""
    captures = captured_net = inactive = mistimed = post_trades = post_net = 0
    alerts = premature = skipped = skipped_before = skipped_net = skipped_post_net = 0
    expiry = case['expires']
    base,stress = [],[]
    cash = 0
    path = decisions[arm]
    for d,ref in zip(path[:-1],decisions['combined'][:-1],strict=True):
        days = months[d['month']]
        cash += d['selected'] is None
        if 'trigger' in d:
            alerts += 1
            omitted = ref['fills'][len(d['fills']):]
            before = 0
            for index,*_,value in omitted:
                skipped += 1
                skipped_net += value
                if expiry and days[index]>=expiry:
                    skipped_post_net += value
                else:
                    before += 1
            premature += before>0
            skipped_before += before
        for index,side,entry,_,b,s in d['fills']:
            day = days[index]
            base.append(b)
            stress.append(s)
            if day not in active:
                inactive += 1
            elif side==case['side'] and entry==518:
                captures += 1
                captured_net += s
            else:
                mistimed += 1
            if expiry and day>=expiry:
                post_trades += 1
                post_net += s
    detected = captures>0 and captured_net>0
    return dict(seed=seed,case=name,arm=arm,decisions=path,selected=path[-1]['selected'],cash_months=cash,
                executions=2*spec['history']['planned_by_arm'][arm]+2*(4-cash),
                base=measure(base),stress=measure(stress),acted=bool(stress),detected=detected,
                clean=detected and sum(stress)>0 and inactive==post_trades and not mistimed,
                opportunities=sum(day in active for days in months.values() for day in days),
                captures=captures,captured_net=captured_net,inactive=inactive,mistimed=mistimed,
                post_trades=post_trades,post_net=post_net,alerts=alerts,premature=premature,
                skipped=skipped,skipped_before=skipped_before,skipped_net=skipped_net,skipped_post_net=skipped_post_net)


def paired(reference,guarded):
    totals = dict(improved=0,worse=0,unchanged=0,gains=0,losses=0,alerts=0,premature=0,
                  premature_paths=0,skipped=0,skipped_before=0,net_change=0,post_savings=0,lost_captures=0)
    for left,right in zip(reference,guarded,strict=True):
        diff = right['stress']['net']-left['stress']['net']
        savings = right['post_net']-left['post_net']
        if (diff!=-right['skipped_net'] or savings!=-right['skipped_post_net'] or
                left['stress']['trades']-right['stress']['trades']!=right['skipped'] or
                left['post_trades']-right['post_trades']!=right['skipped']-right['skipped_before']):
            raise ValueError('Suspension schedule mismatch.')
        totals['improved' if diff>0 else 'worse' if diff<0 else 'unchanged'] += 1
        totals['gains'] += right['clean'] and not left['clean']
        totals['losses'] += left['clean'] and not right['clean']
        totals['net_change'] += diff
        totals['post_savings'] += savings
        totals['lost_captures'] += left['captures']-right['captures']
        totals['premature_paths'] += right['premature']>0
        for k in ('alerts','premature','skipped','skipped_before'):
            totals[k] += right[k]
    return totals


def criteria(results,pairs,t):
    checks = dict(noise=all(x['acted']['high']<=t['maximum_noise'] for x in results['noise'].values()))
    for side in ('long_', 'short_'):
        conditional = results[side+'conditional']
        checks[side+'gain'] = conditional['combined']['clean']['count']>max(
            conditional[a]['clean']['count'] for a in ('longer','within'))
        for kind in ('moderate','strong','conditional','temporary','band_expiry'):
            key = side+kind
            c,s = results[key]['combined'],results[key]['suspended']
            retained = c['captures']>0 and s['captures']/c['captures']>=t['retention']
            if kind in ('temporary','band_expiry'):
                checks[key] = (retained and c['post_trades']>0 and
                    (c['post_trades']-s['post_trades'])/c['post_trades']>=t['minimum_reduction']
                    and s['post_net']>c['post_net'] and s['net']>=c['net'])
            else:
                floor = t['minimum_conditional'] if kind=='conditional' else t['minimum_persistent']
                checks[key+'_detection'] = min(c['clean']['low'],s['clean']['low'])>=floor
                checks[key+'_retention'] = (retained and c['net']>0 and s['net']/c['net']>=t['retention']
                                            and pairs[key]['losses']<=t['max_lost'])
    return checks


def summarize(rows,g):
    expected = [(seed,name,a) for seed in g['seeds'] for name in g['case_order'] for a in ARMS]
    if [(r['seed'],r['case'],r['arm']) for r in rows]!=expected:
        raise ValueError('Incomplete, repeated or disordered suspension study.')
    results,pairs = {},{}
    for name in g['case_order']:
        group = {a:[r for r in rows if r['case']==name and r['arm']==a] for a in ARMS}
        pairs[name] = paired(group['combined'],group['suspended'])
        results[name] = {a:dict(net=sum(r['stress']['net'] for r in values),
            trades=sum(r['stress']['trades'] for r in values),
            **{k:sum(r[k] for r in values) for k in ('captures','opportunities','inactive','mistimed','post_trades','post_net')},
            **{k:interval(sum(r[k] for r in values),len(values)) for k in ('acted','detected','clean')})
            for a,values in group.items()}
    checks = criteria(results,pairs,g['targets'])
    verdict = (policy.INCONCLUSIVE if len(g['seeds'])<g['targets']['minimum_repeats'] else
               policy.QUALIFIED if all(checks.values()) else policy.FURTHER)
    return dict(scenarios=results,pairs=pairs,checks=checks,verdict=verdict,release=False,
                cash=dict(trades=0,net=0,detected=0))


def evaluate(spec,scope,check,notify):
    g = spec['generator']
    bank = power.PatternBank(spec,check)
    months = {m:[d for d in scope['sessions'] if d[:7]==m][1:] for m in scope['months'][-4:]}
    rows = []
    for seed in g['seeds']:
        cache = {}
        draws = generate(scope['sessions'],g['bank'],seed)
        for name in g['case_order']:
            check()
            case = g['scenarios'][name]
            shapes,active = plant(draws,case)
            replay = diagnosis.BandReplay(bank,shapes)
            plans = compare(replay,scope,spec,cache)
            for arm in ARMS:
                check()
                row = score(seed,name,arm,plans,months,case,active,spec)
                rows.append(row)
                notify(len(rows),row)
    return dict(result='complete',calibration=rows,review=summarize(rows,g),
                executions=sum(r['executions'] for r in rows))
