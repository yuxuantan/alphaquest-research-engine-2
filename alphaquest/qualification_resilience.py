"""D35. Two independent synthetic studies with the D34 selector held fixed."""
from collections import deque
from dataclasses import replace
from random import Random

from . import qualification_diagnosis as diagnosis, qualification_policy as policy
from . import qualification_power as power, qualification_suspension as suspension
from .optimization_cache import digest
from .program_nested import measure, windows
from .qualification_calibration import interval
from .qualification_replay import Experiment

VERSION = 'discovery-recovery-v1'
DISCOVERY = ('baseline', 'longer', 'within', 'combined')
RECOVERY = ('combined', 'suspended', 'recovery')
TOTALS = ('opportunities','captures','inactive','mistimed','early','late','early_inactive','late_inactive',
          'post_trades','post_net','gap_trades','gap_net','restored','alerts','confirmations','restarts',
          'skipped','skipped_before','premature')


def scenarios(discovery):
    cases = {'noise':dict(side=None, drift=0)}
    for side in ('long','short'):
        prefix = side+'_'
        narrow = (side=='long')==discovery
        band = [1,2,3] if narrow else [4,5,6]
        strong = dict(side=side,drift=15)
        cases[prefix+'moderate'] = dict(side=side,drift=9)
        if discovery:
            cases[prefix+'strong'] = strong
            cases[prefix+'volatile'] = dict(side=side,drift=9,volatile=True)
        cases[prefix+'conditional'] = dict(strong,widths=band)
        if discovery:
            cases[prefix+'shifted'] = dict(strong,widths=[1,2] if narrow else [5,6])
        else:
            for day in ('01','15'):
                for key in ('all','band'):
                    case = strong if key=='all' else cases[prefix+'conditional']
                    cases[prefix+key+'_'+day] = dict(case,expires='2023-03-'+day)
            cases[prefix+'interrupted'] = dict(strong,gap=['2023-02-01','2023-02-15'])
    return cases


def protocol(repeats, experiment):
    if experiment not in ('discovery','recovery'):
        raise ValueError('Unknown study.')
    scope,spec = suspension.protocol(repeats)
    discovery = experiment=='discovery'
    arms = DISCOVERY if discovery else RECOVERY
    cases = scenarios(discovery)
    g = spec['generator']
    g.update(version=VERSION, experiment=experiment, arms=list(arms), scenarios=cases, case_order=list(cases),
             training={a:11 if a in ('baseline','within') else 23 for a in arms},
             proposals={a:10 if a in ('baseline','longer') else 14 for a in arms},
             seed_schedule=f'{VERSION}/{experiment}/{{bank}}/{{seed}}. Paired daily draws within each seed.',
             openings='Uniform half-width 1–6 ticks. Wide starts at 4. Drift applies only on specified widths and dates.',
             detection='Correct active entry one minute after the impulse and positive aggregate stressed net on captures.')
    t = g['targets']
    if discovery:
        for key in ('monitor','premature','expiry'):
            del g[key]
        for key in ('retention','max_lost','minimum_reduction','expiry'):
            del t[key]
        g['signal'] = ('Equal chances of +16 at 08:37 or +20 at 08:40 CT. After the next open, apply fair '
                       'signed 8 or 14 ticks (16 for volatile) plus active drift one minute later.')
        t.update(minimum_capture=.50, minimum_precision=.80,
                 shifted='Require both fractions and positive aggregate stressed net.')
    else:
        for key in ('minimum_persistent','minimum_conditional','combined'):
            del t[key]
        g['monitor'].update(shadows=3, positives=2,
            recovery='While paused, require positive stressed sum and two winners in three completed paper trades. '
                     'Restart on the next opportunity with an empty window. Reset monthly.')
        t.update(savings=.75, moderate='Skip fewer and earn more than monthly suspension.',
                 interrupted='Save during gap vs unpaused. Beat monthly pause on restored February captures and full net.')
    spec['history']['planned_by_arm'] = {a:15*n for a,n in g['proposals'].items()}
    spec['seed_schedule'] = g['seed_schedule']
    scope.update(sha256=digest([g,scope['sessions']]),label='Synthetic '+experiment)
    return scope,spec


def generate(days,g,seed):
    rng = Random(f"{VERSION}/{g['experiment']}/{g['bank']}/{seed}")
    if g['experiment']=='discovery':
        return {d:(rng.randint(1,6),rng.choice((0,3)),rng.choice((-1,1))*rng.choice((8,14))) for d in days}
    return {d:(rng.randint(1,6),0,rng.choice((-12,12))) for d in days}


def plant(draws,case):
    shapes,active = {},set()
    gap = case.get('gap')
    for day,(width,delay,shock) in draws.items():
        if case.get('volatile'):
            shock = 16 if shock>0 else -16
        if (case['side'] and ('widths' not in case or width in case['widths'])
                and ('expires' not in case or day<case['expires']) and not (gap and gap[0]<=day<gap[1])):
            active.add(day)
            shock += case['drift'] if case['side']=='long' else -case['drift']
        shapes[day] = width,(shock,delay)
    return shapes,active


def bars(day,shape):
    width,(move,delay) = shape
    tape = power.bars(day,(width,move))
    if not delay:
        return tape
    # Extend the opening range by three minutes. Raise the impulse by one
    # point and carry that change through all subsequent prices.
    result = tape[:6]
    for i,stamp in enumerate(tape[6:],6):
        b = tape[i-delay]
        result.append(replace(stamp,open=b.open+(i>9),low=b.low+(i>9),
                              high=b.high+(i>=9),close=b.close+(i>=9)))
    return result


class VariedBank(power.PatternBank):
    def path(self,shape,day,rule,hold,slip):
        if shape not in self.native:
            self.native[shape] = day,Experiment({day:bars(day,shape)},self.spec,'observed',0,self.check)
        return super().path(shape,day,rule,hold,slip)


def monitor(fills,days,settings,recover):
    """Decide admission before using the current outcome. Each call starts a new month."""
    live = deque(maxlen=settings['trades'])
    paper = deque(maxlen=settings['shadows'])
    kept,events = [],[]
    paused = False
    for fill in fills:
        day = days[fill[0]]
        if paused:
            paper.append(fill[-1])
            if (recover and len(paper)==paper.maxlen and sum(paper)>0
                    and sum(v>0 for v in paper)>=settings['positives']):
                events[-1]['confirmation'] = day
                paused = False
                live.clear()
            continue
        if events and not live:
            events[-1]['restart'] = day
        kept.append(fill)
        live.append(fill[-1])
        if len(live)==live.maxlen and sum(live)<=settings['threshold_cents']:
            events.append(dict(day=day,index=fill[0],loss_cents=sum(live)))
            paused = True
            paper.clear()
    return kept,events


def compare(replay,scope,spec,cache):
    g = spec['generator']
    short = dict(scope,months=scope['months'][-16:],training_months=12)
    decisions = {a:[] for a in g['arms']}
    for i,(regular,extended) in enumerate(zip(windows(short),windows(scope),strict=True)):
        train,valid,test = extended
        if regular[1:]!=extended[1:]:
            raise ValueError('Unpaired dates.')
        key = i,tuple(replay.shapes[d] for d in train+valid)
        if key not in cache:
            longer,combined = suspension.freeze(replay,i,train,valid,spec)
            if g['experiment']=='discovery':
                base,within = suspension.freeze(replay,i,regular[0],valid,spec)
                cache[key] = dict(baseline=base,longer=longer,within=within,combined=combined)
            else:
                cache[key] = dict(combined=combined)
        for arm,(seal,choice) in cache[key].items():
            d = dict(freeze=seal,selected=choice and choice['id'],month=test[0][:7] if test else 'final')
            if test:
                d['fills'] = suspension.schedule(replay,choice,test[1:],spec)
            decisions[arm].append(d)
        if g['experiment']=='recovery':
            for arm in ('suspended','recovery'):
                d = decisions['combined'][-1].copy()
                if test:
                    d['fills'],d['events'] = monitor(d['fills'],test[1:],g['monitor'],arm=='recovery')
                decisions[arm].append(d)
    return decisions


def score(seed,name,arm,plans,months,case,active,draws,spec):
    """Only here may a scoring date, planted band or expiry meet a frozen decision."""
    stats = dict.fromkeys(TOTALS,0)
    base,stress = [],[]
    captured_net = skipped_net = skipped_post_net = cash = 0
    path = plans[arm]
    expiry = case.get('expires','9999')
    gap = case.get('gap')
    for d,ref in zip(path[:-1],plans['combined'][:-1],strict=True):
        days = months[d['month']]
        cash += d['selected'] is None
        stats['opportunities'] += sum(day in active for day in days)
        if 'events' in d:
            kept = {f[0] for f in d['fills']}
            missed = {days[f[0]]:f[-1] for f in ref['fills'] if f[0] not in kept}
            stats['skipped'] += len(missed)
            stats['skipped_before'] += sum(day<expiry for day in missed)
            skipped_net += sum(missed.values())
            skipped_post_net += sum(v for day,v in missed.items() if day>=expiry)
            for event in d['events']:
                stats['alerts'] += 1
                stats['confirmations'] += 'confirmation' in event
                stats['restarts'] += 'restart' in event
                stats['premature'] += any(event['day']<day<min(expiry,event.get('restart','9999')) for day in missed)
        for index,side,entry,_,b,s in d['fills']:
            day = days[index]
            delay = draws[day][1]
            timing = 'late' if delay else 'early'
            base.append(b)
            stress.append(s)
            if day not in active:
                stats['inactive'] += 1
                stats[timing+'_inactive'] += 1
            elif side==case['side'] and entry==518+delay:
                stats['captures'] += 1
                stats[timing] += 1
                captured_net += s
                if gap and gap[1]<=day<'2023-03-01':
                    stats['restored'] += 1
            else:
                stats['mistimed'] += 1
            if day>=expiry:
                stats['post_trades'] += 1
                stats['post_net'] += s
            if gap and gap[0]<=day<gap[1]:
                stats['gap_trades'] += 1
                stats['gap_net'] += s
    detected = stats['captures']>0 and captured_net>0
    return dict(seed=seed,case=name,arm=arm,decisions=path,selected=path[-1]['selected'],cash_months=cash,
                executions=2*spec['history']['planned_by_arm'][arm]+2*(4-cash),
                base=measure(base),stress=measure(stress),acted=bool(stress),detected=detected,
                clean=detected and sum(stress)>0 and stats['inactive']==stats['post_trades'] and not stats['mistimed'],
                captured_net=captured_net,skipped_net=skipped_net,skipped_post_net=skipped_post_net,**stats)


def criteria(results,pairs,g):
    t = g['targets']
    checks = dict(noise=all(x['acted']['high']<=t['maximum_noise'] for x in results['noise'].values()))
    for name,group in results.items():
        if name=='noise':
            continue
        c = group['combined']
        kind = name.split('_',1)[1]
        if g['experiment']=='discovery':
            if kind=='shifted':
                checks[name] = (c['net']>0 and c['opportunities']>0 and c['trades']>0
                                and c['captures']/c['opportunities']>=t['minimum_capture']
                                and c['captures']/c['trades']>=t['minimum_precision'])
            else:
                floor = t['minimum_persistent'] if kind in ('moderate','strong') else t['minimum_conditional']
                checks[name] = c['clean']['low']>=floor
                if kind=='conditional':
                    checks[name+'_gain'] = c['clean']['count']>max(group[a]['clean']['count'] for a in ('longer','within'))
            continue
        s,r = group['suspended'],group['recovery']
        retained = c['captures']>0 and r['captures']/c['captures']>=t['retention']
        if kind in ('moderate','conditional'):
            checks[name] = (retained and c['net']>0 and r['net']/c['net']>=t['retention']
                            and pairs[name]['combined']['losses']<=t['max_lost'])
            if kind=='moderate':
                checks[name+'_restart'] = r['skipped']<s['skipped'] and r['net']>s['net']
        elif kind=='interrupted':
            checks[name] = r['restored']>s['restored'] and r['net']>s['net'] and r['gap_net']>c['gap_net']
        else:
            saved = r['post_net']-c['post_net']
            checks[name] = (retained and c['post_trades']>0 and r['net']>=c['net'] and saved>0
                            and saved>=t['savings']*(s['post_net']-c['post_net'])
                            and (c['post_trades']-r['post_trades'])/c['post_trades']>=t['minimum_reduction'])
    return checks


def paired(left,right):
    differences = [b['stress']['net']-a['stress']['net'] for a,b in zip(left,right,strict=True)]
    return dict(net_change=sum(differences),improved=sum(v>0 for v in differences),worse=sum(v<0 for v in differences),
                unchanged=differences.count(0),gains=sum(b['clean'] and not a['clean'] for a,b in zip(left,right)),
                losses=sum(a['clean'] and not b['clean'] for a,b in zip(left,right)))


def summarize(rows,g):
    expected = [(seed,name,a) for seed in g['seeds'] for name in g['case_order'] for a in g['arms']]
    if [(r['seed'],r['case'],r['arm']) for r in rows]!=expected:
        raise ValueError('Incomplete or disordered study.')
    results,pairs = {},{}
    for name in g['case_order']:
        group = {a:[r for r in rows if r['case']==name and r['arm']==a] for a in g['arms']}
        if g['experiment']=='recovery':
            for arm in ('suspended','recovery'):
                suspension.paired(group['combined'],group[arm])
                for ref,row in zip(group['combined'],group[arm],strict=True):
                    for before,after in zip(ref['decisions'],row['decisions'],strict=True):
                        if before['freeze']!=after['freeze'] or before['selected']!=after['selected']:
                            raise ValueError('Changed frozen decision.')
        target = g['arms'][-1]
        pairs[name] = {a:paired(group[a],group[target]) for a in g['arms'][:-1]}
        results[name] = {a:dict(net=sum(r['stress']['net'] for r in values),
            trades=sum(r['stress']['trades'] for r in values),
            **{k:sum(r[k] for r in values) for k in TOTALS},
            **{k:interval(sum(r[k] for r in values),len(values)) for k in ('acted','detected','clean')})
            for a,values in group.items()}
    checks = criteria(results,pairs,g)
    verdict = (policy.INCONCLUSIVE if len(g['seeds'])<g['targets']['minimum_repeats'] else
               policy.QUALIFIED if all(checks.values()) else policy.FURTHER)
    return dict(scenarios=results,pairs=pairs,checks=checks,verdict=verdict,release=False,
                cash=dict(trades=0,net=0,detected=0))


def evaluate(spec,scope,check,notify):
    g = spec['generator']
    bank = VariedBank(spec,check)
    months = {m:[d for d in scope['sessions'] if d[:7]==m][1:] for m in scope['months'][-4:]}
    rows = []
    for seed in g['seeds']:
        cache = {}
        draws = generate(scope['sessions'],g,seed)
        for name in g['case_order']:
            check()
            case = g['scenarios'][name]
            shapes,active = plant(draws,case)
            plans = compare(diagnosis.BandReplay(bank,shapes),scope,spec,cache)
            for arm in g['arms']:
                check()
                row = score(seed,name,arm,plans,months,case,active,draws,spec)
                rows.append(row)
                notify(len(rows),row)
    return dict(result='complete',calibration=rows,review=summarize(rows,g),
                executions=sum(r['executions'] for r in rows))
