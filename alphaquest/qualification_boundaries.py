"""D36 and D37. Training-only opening ranges and loss monitoring on generated prices."""
from collections import Counter, deque
from datetime import date, datetime, timedelta
from math import isqrt
from random import Random
from statistics import median

from . import qualification_diagnosis as diagnosis, qualification_policy as policy
from . import qualification_resilience as previous, qualification_rules as rules
from . import qualification_search as search, qualification_suspension as suspension
from .optimization_cache import digest
from .program_nested import measure, windows
from .session_calendar import CT, load_calendar

VERSION = 'training-boundaries-v1'
DISCOVERY = dict(longer=10, within=14, fixed=14, combined=22)
RECOVERY = dict(combined=22, suspended=22, legacy=22, recovery=22)
DIAGNOSTICS = ('alerts_after', 'delay_sum', 'months_exposed', 'months_alerted',
               'restarts_after', 'extra_post_trades', 'extra_post_net', 'extra_net')


def extend_calendar(scope):
    calendar = load_calendar(symbol='NQ')
    day = date(2019,3,1)
    prior = []
    while day<date(2021,1,1):
        cutoff = calendar.plan(day).cutoff
        if cutoff and cutoff>=datetime(day.year,day.month,day.day,9,5,tzinfo=CT):
            prior.append(day.isoformat())
        day += timedelta(days=1)
    days = prior+scope['sessions']
    scope.update(sessions=days,months=sorted({d[:7] for d in days}),training_months=46,
                 selected_bars=len(days)*previous.power.BARS)
    if len(scope['months'])!=50:
        raise ValueError('Incomplete synthetic training calendar.')


def protocol(repeats,experiment,stage,version='research-boundaries-v1'):
    if version not in ('research-boundaries-v1','research-horizon-v1'):
        raise ValueError('Unknown opening range study.')
    if stage not in ('study','confirmation'):
        raise ValueError('Unknown evaluation stage.')
    scope,spec = previous.protocol(repeats,experiment)
    discovery = experiment=='discovery'
    proposals = (DISCOVERY if discovery else RECOVERY).copy()
    g = spec['generator']
    widths = [1,2,3,4,5,6] if stage=='study' else [1,2,3,5,6,7]
    for case in g['scenarios'].values():
        if 'widths' in case:
            case['widths'] = [widths[i-1] for i in case['widths']]
    g.update(version=VERSION, stage=stage, bank='rehearsal' if repeats==1 else 'full',
             seed_schedule=f'{VERSION}/{stage}/{experiment}/{{bank}}/{{seed}}',
             training={a:11 if a=='within' else 22 for a in proposals}, validation_months=2,
             validation='Exclude the first session of each of two prior validation months and each test month.',
             arms=list(proposals),proposals=proposals,widths=widths,
             openings='Uniform half-width from the six declared values. Use only the first six completed minutes.',
             additions='Both sides of every training split with two distinct spans on each side, for each anchor.',
             coverage='Median distinct training span inside each learned band. Fixed controls retain the observed median.')
    if not discovery:
        g['shock'] = 12 if stage=='study' else 13
        g['signal'] = f"Up 16 ticks at 08:37. Enter at 08:38. Add fair ±{g['shock']} ticks and active drift at 08:39."
        g['adaptive'] = dict(loss_multiple=7, floor_round_trips=2, paper=3, wins=2,
            pause='Pause at a drawdown of seven training loss RMS, at least two stressed round trips.',
            restart='After three paper trades average at least the stressed training mean with two winners, resume next entry.')
    extended = version=='research-horizon-v1'
    if extended:
        extend_calendar(scope)
        g.update(version='evidence-horizon-v1', training={a:11 if a=='within' else 44 for a in proposals},
                 seed_schedule=f'evidence-horizon-v1/{stage}/{experiment}/{{bank}}/{{seed}}')
    spec['seed_schedule'] = g['seed_schedule']
    planned = {a:15*n for a,n in proposals.items()}
    spec['history'].update(reference='D31 reference plus every planned variation in this comparison.',
                           reference_trials=2160,planned_by_arm=planned,trials=2160+sum(planned.values()))
    if extended:
        prior = 2*sum(planned.values())
        spec['history'].update(previous=prior,trials=2160+prior+sum(planned.values()),
                               reference='D31 reference plus D36 and D37 and every new variation in this comparison.')
    label = 'Synthetic extended' if extended else 'Synthetic'
    scope.update(sha256=digest([g,scope['sessions']]),label=f'{label} {experiment} · {stage}')
    return scope,spec


def generate(days,g,seed):
    rng = Random(g['seed_schedule'].format(bank=g['bank'],seed=seed))
    if g['experiment']=='discovery':
        return {d:(rng.choice(g['widths']),rng.choice((0,3)),rng.choice((-1,1))*rng.choice((8,14))) for d in days}
    return {d:(rng.choice(g['widths']),0,rng.choice((-g['shock'],g['shock']))) for d in days}


class OpeningReplay(diagnosis.BandReplay):
    def __init__(self,bank,shapes):
        super().__init__(bank,shapes)
        self.spans = {}
        for day in shapes:
            opening = self.day_bars(day)
            self.spans[day] = int(4*(max(b.high for b in opening)-min(b.low for b in opening)))

    def filtered(self,method,rule,days,*args):
        if 'cutoff' not in rule:
            return super().filtered(method,rule,days,*args)
        allowed = [d for d in days if (self.spans[d]<=rule['cutoff'])==(rule['band']=='low')]
        source = rules.rule(rule['family'],rule['design'])
        values = dict(zip(allowed,method(source,*args,allowed),strict=True)) if allowed else {}
        return [values.get(d) for d in days]


def partitions(spans,train):
    levels = sorted({spans[d] for d in train})
    if len(levels)>6:
        raise ValueError('Opening range exceeds the declared search budget.')
    for cutoff in levels[1:-2]:
        for band in ('low','high'):
            inside = [x for x in levels if (x<=cutoff)==(band=='low')]
            middle = median(inside)
            yield cutoff,band,['active' if spans[d]>middle else 'quiet' for d in train]


def learned(replay,train,valid,base,spec):
    """Add training-defined proposals to the ordinary ten. Regroup before any validation veto."""
    rows,profiles = [],{}
    regime = rules.regimes(replay,train)
    stress = spec['costs']['stress']
    for candidate in base['candidates']:
        row = candidate.copy()
        row.pop('duplicate_of',None)
        rows.append(row)
        if row['hold']==5:
            definition = rules.rule(row['family'],row['design'])
            path = replay.path(definition,5,stress,train)
            profiles[row['rule']] = rules.signature(path,replay.timing(row,5,train),regime)
    for cutoff,band,local in partitions(replay.spans,train):
        for family,design in [('impulse',0),('reversion',1)]:
            source = rules.rule(family,design)
            rule = dict(source,band=band,cutoff=cutoff,rule=digest([spec['generator']['version'],source['rule'],band,cutoff]))
            for hold in spec['holds']:
                path = replay.path(rule,hold,stress,train)
                rows.append(dict(rule,id=f'{band}{cutoff}-{family}-{hold}',hold=hold,purpose='opening',
                                 training=measure(path),evidence=policy.evidence(path,local,spec)))
                if hold==5:
                    profiles[rule['rule']] = rules.signature(path,replay.timing(rule,hold,train),regime)
    if len(rows)>66 or len(rows)!=3*len(profiles):
        raise ValueError('Invalid training proposals.')
    rules.group(rows,profiles,spec)
    for row in rows:
        if 'cutoff' in row:
            row['validation'] = measure(replay.path(row,row['hold'],stress,valid[1:]))
    winner = policy.select(rows,spec)
    seal = digest([spec['generator']['version'],base['freeze'],rows,winner and winner['id']])
    return seal,winner


def calibration(path,spec):
    """Integer-cent ceiling of the loss RMS multiple. Never use validation or later losses."""
    observed = [v for v in path if v is not None]
    losses = [-v for v in observed if v<0]
    if not observed or sum(observed)<=0:
        raise ValueError('Missing positive training evidence.')
    cfg,costs = spec['generator']['adaptive'],spec['costs']
    floor = cfg['floor_round_trips']*2*(costs['commission']+costs['stress']*costs['tick'])
    squares = sum(v*v for v in losses)
    threshold = 1+isqrt((cfg['loss_multiple']**2*squares-1)//len(losses)) if losses else 0
    return dict(limit=max(floor,threshold),count=len(observed),net=sum(observed),losses=len(losses),squares=squares)


def monitor(fills,days,params,cfg):
    """A new monthly fit and each actual restart initialize a fresh booked drawdown."""
    kept,events = [],[]
    paper = deque(maxlen=cfg['paper'])
    decline = 0
    paused = False
    for fill in fills:
        day = days[fill[0]]
        if paused:
            paper.append(fill[-1])
            if (len(paper)==paper.maxlen and sum(v>0 for v in paper)>=cfg['wins']
                    and sum(paper)*params['count']>=len(paper)*params['net']):
                events[-1]['confirmation'] = day
                paused = False
            continue
        if events and 'restart' not in events[-1]:
            events[-1]['restart'] = day
            decline = 0
        kept.append(fill)
        decline = max(0,decline-fill[-1])
        if decline>=params['limit']:
            events.append(dict(day=day,index=fill[0],loss_cents=-decline))
            paused = True
            paper.clear()
    return kept,events


def folds(scope):
    for i,(train,valid,test) in enumerate(windows(scope)):
        # The existing search drops valid[0]. Also embargo the later validation month's first day.
        split = next(j for j,d in enumerate(train) if d[:7]==train[-1][:7])
        prior = train[:split]
        yield i,prior,train[split:]+valid[1:],test[1:]


def fit(replay,i,train,valid,spec):
    base,_ = search.fit(replay,i,train,valid,spec,lambda *_:None)
    seal,choice = learned(replay,train,valid,base,spec)
    selected = dict(combined=(seal,choice))
    if spec['generator']['experiment']=='discovery':
        fixed = dict(diagnosis.extensions(replay,train,valid,base,spec))['within']
        first = sorted({d[:7] for d in train})[-11]
        _,short = suspension.freeze(replay,i,[d for d in train if d[:7]>=first],valid,spec)
        selected.update(longer=(base['freeze'],base['selected']),within=short,fixed=(fixed['freeze'],fixed['selected']))
    return selected


def compare(replay,scope,spec,cache):
    g = spec['generator']
    plans = {a:[] for a in g['arms']}
    for i,train,valid,days in folds(scope):
        key = i,tuple(replay.shapes[d] for d in train+valid)
        if key not in cache:
            cache[key] = fit(replay,i,train,valid,spec)
        for arm,(seal,choice) in cache[key].items():
            d = dict(freeze=seal,selected=choice and choice['id'],month=days[0][:7] if days else 'final')
            if days:
                d['fills'] = suspension.schedule(replay,choice,days,spec)
            plans[arm].append(d)
        if g['experiment']=='recovery':
            for arm in ('suspended','legacy','recovery'):
                d = plans['combined'][-1].copy()
                if days:
                    if arm!='recovery':
                        d['fills'],d['events'] = previous.monitor(d['fills'],days,g['monitor'],arm=='legacy')
                    elif choice:
                        source = choice if 'cutoff' in choice else rules.rule(choice['family'],choice['design'])
                        path = replay.path(source,choice['hold'],spec['costs']['stress'],train)
                        d['params'] = calibration(path,spec)
                        d['fills'],d['events'] = monitor(d['fills'],days,d['params'],g['adaptive'])
                    else:
                        d['events'] = []
                plans[arm].append(d)
    return plans


def diagnostics(plans,months,case):
    """Post-hoc comparison with stopping at the first identical alert for the entire month."""
    counts = Counter()
    expiry = case.get('expires','9999')
    for ref,current in zip(plans['combined'][:-1],plans['recovery'][:-1],strict=True):
        days = months[current['month']]
        events = current['events']
        exposed = [f[0] for f in ref['fills'] if days[f[0]]>=expiry]
        alerts = [e for e in events if e['day']>=expiry]
        counts['months_exposed'] += bool(exposed)
        counts['alerts_after'] += len(alerts)
        counts['restarts_after'] += sum(e.get('restart','')>=expiry for e in events)
        if alerts:
            counts['months_alerted'] += 1
            counts['delay_sum'] += exposed.index(alerts[0]['index'])+1
        for fill in current['fills']:
            if events and fill[0]>events[0]['index']:
                counts['extra_net'] += fill[-1]
                if days[fill[0]]>=expiry:
                    counts['extra_post_net'] += fill[-1]
                    counts['extra_post_trades'] += 1
    return {k:counts[k] for k in DIAGNOSTICS}


def summarize(rows,g):
    review = previous.summarize(rows,g)
    if g['experiment']=='recovery':
        for i in range(0,len(rows),len(g['arms'])):
            ref = rows[i]['decisions']
            if len(ref)!=5:
                raise ValueError('Missing recovery choices.')
            for path in rows[i+1:i+len(g['arms'])]:
                for before,after in zip(ref,path['decisions'],strict=True):
                    if before['freeze']!=after['freeze'] or before['selected']!=after['selected']:
                        raise ValueError('Changed frozen decision.')
        for name,group in review['scenarios'].items():
            subset = [r for r in rows if r['case']==name and r['arm']=='recovery']
            group['recovery'].update({k:sum(r[k] for r in subset) for k in DIAGNOSTICS})
    return review


def evaluate(spec,scope,check,notify):
    g = spec['generator']
    bank = previous.VariedBank(spec,check)
    months = {days[0][:7]:days for _,_,_,days in folds(scope) if days}
    rows = []
    for seed in g['seeds']:
        cache = {}
        draws = generate(scope['sessions'],g,seed)
        for name in g['case_order']:
            check()
            case = g['scenarios'][name]
            shapes,active = previous.plant(draws,case)
            plans = compare(OpeningReplay(bank,shapes),scope,spec,cache)
            for arm in g['arms']:
                check()
                row = previous.score(seed,name,arm,plans,months,case,active,draws,spec)
                if arm=='recovery':
                    row.update(diagnostics(plans,months,case))
                rows.append(row)
                notify(len(rows),row)
    return dict(result='complete',calibration=rows,review=summarize(rows,g),
                executions=sum(r['executions'] for r in rows))
