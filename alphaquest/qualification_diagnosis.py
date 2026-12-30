"""D33 paired, synthetic-only comparisons of coverage, evidence and screening."""
from collections import Counter
from datetime import date, datetime, timedelta
from random import Random

from . import qualification_policy as policy, qualification_power as power
from . import qualification_rules as rules, qualification_search as search
from .optimization_cache import digest
from .program_nested import measure, windows
from .qualification_calibration import interval
from .session_calendar import CT, load_calendar

VERSION = 'missed-signals-v1'
ARMS = ('baseline', 'longer', 'expanded', 'within')
REASONS = {
    'Insufficient training evidence': 'sample',
    'Insufficient validation trades': 'sample',
    'Weak evidence over cash after multiplicity adjustment': 'adjusted',
    'Limited regime coverage': 'coverage',
    'Additional slippage consumes the edge': 'cost',
    'Drawdown cap exceeded': 'risk',
    'Nonpositive stressed training result': 'training',
    'Nonpositive stressed validation result': 'validation',
    'Unstable across training periods': 'stability',
    'Profit concentrated in one trade': 'concentration',
    'Fragile neighboring horizons': 'neighbors',
    'Loss concentrated in one opening range regime': 'regime_loss',
    'Economically redundant': 'duplicate',
}


def protocol(repeats):
    scope, spec = power.protocol(repeats)
    calendar = load_calendar(symbol='NQ')
    prior = []
    day = date(2021, 1, 1)
    while day.year == 2021:
        cutoff = calendar.plan(day).cutoff
        if cutoff and cutoff >= datetime(2021, day.month, day.day, 9, 5, tzinfo=CT):
            prior.append(day.isoformat())
        day += timedelta(days=1)
    days = prior + scope['sessions']
    cases = dict(noise=dict(side=None, drift=0, regime=None, expires=None))
    for side, band, expiry in [('long', 'wide', '2023-02'), ('short', 'narrow', '2023-03')]:
        for label, drift in [('weak', 6), ('moderate', 9), ('strong', 15),
                             ('conditional', 15), ('temporary', 15)]:
            cases[f'{side}_{label}'] = dict(side=side, drift=drift,
                regime=band if label=='conditional' else None,
                expires=expiry if label=='temporary' else None)
    g = spec['generator']
    g.update(version=VERSION, scenarios=cases, case_order=list(cases), arms=list(ARMS),
             seed_schedule=VERSION+'/{bank}/{seed}. One shared opening width and shock per day.',
             signal='Up 16 ticks at 08:37. Enter at 08:38. At 08:39 add fair ±11 ticks and signed active drift.',
             training={a:23 if a=='longer' else 11 for a in ARMS},
             proposals={a:14 if a in ('expanded','within') else 10 for a in ARMS},
             additions='Both opening bands for each six-minute impulse long and reversion short. Wide span ≥8 ticks.',
             coverage='Within changes only the two regime evidence buckets of added rules to the median inside their band.',
             match='Exact active training dates, side and 08:38 entry. Exclude expired, noise and terminal decisions.',
             reasons=REASONS.copy(),
             clean='Detection plus positive full stressed net and no inactive or mistimed entry before expiry.',
             targets=dict(minimum_repeats=99, maximum_noise=.05, minimum_strong=.8, minimum_conditional=.5,
                          interval='Individual 95% Wilson, z = 1.96. Rates use clean detections. Noise uses any trade.',
                          gains='More gains than losses on each side for longer vs baseline at +4 and within vs baseline and expanded on conditional.',
                          expiry='Within must not increase post-expiry entries or reduce post-expiry net vs baseline on either side.'))
    spec['history']['planned_by_arm'] = {a:15*n for a,n in g['proposals'].items()}
    del spec['history']['planned']
    spec['seed_schedule'] = g['seed_schedule']
    spec['limitations'] = ('Paired synthetic diagnostics. Arms share daily shocks. No historical policy change, '
                           'model requests, final access or release.')
    scope.update(sessions=days, months=sorted({d[:7] for d in days}), selected_bars=len(days)*power.BARS,
                 sha256=digest([g, days]), label='Synthetic missed signals', training_months=24)
    return scope, spec


def draws(days, bank, seed):
    rng = Random(f'{VERSION}/{bank}/{seed}')
    return {day:(rng.randint(1,6), rng.choice((-11,11))) for day in days}


class BandReplay(power.GeneratedReplay):
    """Each added rule admits whole sessions using the six completed pre-trigger bars."""
    def __init__(self, bank, shapes):
        super().__init__(bank, shapes)
        bands = {}
        self.band = {}
        for day, (width, _) in shapes.items():
            if width not in bands:
                opening = self.day_bars(day)
                span = max(b.high for b in opening)-min(b.low for b in opening)
                bands[width] = 'wide' if span >= 2 else 'narrow'
            self.band[day] = bands[width]

    def filtered(self, method, rule, days, *args):
        if 'band' not in rule:
            return method(rule, *args, days)
        allowed = [d for d in days if self.band[d]==rule['band']]
        source = rules.rule(rule['family'], rule['design'])
        values = dict(zip(allowed, method(source, *args, allowed), strict=True)) if allowed else {}
        return [values.get(day) for day in days]

    def path(self, rule, hold, slip, days):
        return self.filtered(super().path, rule, days, hold, slip)

    def timing(self, rule, hold, days):
        return self.filtered(super().timing, rule, days, hold)


def additions():
    for band in ('wide', 'narrow'):
        for family, design in [('impulse',0), ('reversion',1)]:
            original = rules.rule(family, design)
            yield dict(original, band=band, rule=digest([VERSION, original['rule'], band]))


def extensions(replay, train, valid, base, spec):
    """Keep adaptive proposals fixed. Recompute similarity on the combined training set."""
    regime = rules.regimes(replay, train)
    stress = spec['costs']['stress']
    rows, profiles, local = [], {}, {}
    for candidate in base['candidates']:
        row = candidate.copy()
        row.pop('duplicate_of', None)
        rows.append(row)
        if row['hold']==5:
            definition = rules.rule(row['family'],row['design'])
            path = replay.path(definition,5,stress,train)
            profiles[row['rule']] = rules.signature(path,replay.timing(row,5,train),regime)
    for band in ('wide','narrow'):
        allowed = [day for day in train if replay.band[day]==band]
        buckets = dict(zip(allowed, rules.regimes(replay, allowed), strict=True))
        local[band] = [buckets.get(day,'missing') for day in train]
    inside = {}
    for definition in additions():
        for hold in spec['holds']:
            key = f"band-{definition['band']}-{definition['family']}-{hold}"
            path = replay.path(definition,hold,stress,train)
            rows.append(dict(definition, id=key, hold=hold, purpose='band', training=measure(path),
                             evidence=policy.evidence(path,regime,spec)))
            inside[key] = policy.evidence(path,local[definition['band']],spec)['regimes']
            if hold==5:
                profiles[definition['rule']] = rules.signature(path,replay.timing(definition,5,train),regime)
    if len(rows)!=42 or len(profiles)!=14:
        raise ValueError('Unexpected diagnostic proposal count.')
    rules.group(rows,profiles,spec)
    for row in rows:
        if 'band' in row:
            row['validation'] = measure(replay.path(row,row['hold'],stress,valid[1:]))
    for arm in ('expanded','within'):
        candidates = [r.copy() for r in rows]
        if arm=='within':
            for r in candidates:
                if 'band' in r:
                    r['evidence'] = dict(r['evidence'], regimes=inside[r['id']])
        winner = policy.select(candidates,spec)
        yield arm, dict(candidates=candidates, selected=winner,
                        verdicts=dict(Counter(r['verdict'] for r in candidates)),
                        freeze=digest([arm,base['freeze'],candidates,winner and winner['id']]))


def matching(replay, train, fit, side, active):
    """Retrospective schedule audit only. No access to the next test outcomes."""
    expected = [(side,518) if d in active else None for d in train]
    matches = {}
    for row in fit['candidates']:
        orders = replay.timing(row,row['hold'],train)
        if all((o and o[:2])==e for o,e in zip(orders, expected, strict=True)):
            reasons = ('Economically redundant' if r.startswith('Economically redundant with ') else r
                       for r in row['reasons'])
            matches[row['id']] = sorted({REASONS[r] for r in reasons})
    return matches


def diagnose(matches, selected):
    if not matches:
        return 'absent'
    if selected in matches:
        return 'selected'
    return 'outranked' if any(not reasons for reasons in matches.values()) else 'blocked'


def compare(replay, scope, spec):
    """Freeze each fit before evaluating that month's held-out sessions."""
    short = dict(scope, months=scope['months'][-16:], training_months=12)
    arms = {a:[] for a in ARMS}
    for i, (regular, extended) in enumerate(zip(windows(short),windows(scope),strict=True)):
        train, valid, test = regular
        if extended[1:]!=regular[1:]:
            raise ValueError('Mismatched test dates.')
        base, _ = search.fit(replay,i,train,valid,spec,lambda *_:None)
        longer, _ = search.fit(replay,i,extended[0],valid,spec,lambda *_:None)
        plans = dict(baseline=base,longer=longer,**dict(extensions(replay,train,valid,base,spec)))
        for arm, fit in plans.items():
            choice = fit['selected']
            if test:
                days = test[1:]
                if choice and 'band' in choice:
                    if not choice['eligible']:
                        raise ValueError('Ineligible opening rule.')
                    base_path, stress = (replay.path(choice,choice['hold'],cost,days) for cost in (1,2))
                else:
                    base_path, stress = search.apply(replay,choice,days)
                fit['outer'] = dict(month=test[0][:7],days=days,daily_base=base_path,daily_stress=stress)
            arms[arm].append((extended[0] if arm=='longer' else train,fit))
    return arms


def score(replay, plans, spec, active, name, seed, arm):
    scenario = spec['generator']['scenarios'][name]
    fits = [fit for _,fit in plans]
    cash = sum(f['selected'] is None for f in fits[:-1])
    variations = spec['history']['planned_by_arm'][arm]
    if sum(len(f['candidates']) for f in fits)!=variations:
        raise ValueError('Incomplete diagnostic arm.')
    result = dict(fits=fits,cash_months=cash,executions=2*variations+2*(4-cash),
                  selected=fits[-1]['selected'] and fits[-1]['selected']['id'])
    for key in ('stress','base'):
        result[key] = measure([x for fit in fits[:-1] for x in fit['outer']['daily_'+key]])
    row = power.score(result,replay,active,scenario,seed,name)
    row.update(arm=arm, clean=row['detected'] and row['stress']['net']>0 and
               row['inactive']==row['post_trades'] and not row['mistimed'])
    for (train,fit),d in zip(plans,row['decisions'],strict=True):
        if 'outer' in fit and active.intersection(fit['outer']['days']):
            d['matches'] = matching(replay,train,fit,scenario['side'],active)
            d['status'] = diagnose(d['matches'],d['selected'])
    for key in ('absent','selected','blocked','outranked'):
        row[key+'_months'] = sum(d.get('status')==key for d in row['decisions'])
    return row


def metrics(group):
    n = len(group)
    counts, alone, overlap, delays = (Counter() for _ in range(4))
    for row in group:
        for d in row['decisions']:
            if 'matches' not in d:
                continue
            counts[d['status']] += 1
            if d['status']=='blocked':
                reasons = d['matches'].values()
                overlap.update({v for r in reasons for v in r})
                alone.update({r[0] for r in reasons if len(r)==1})
        if row['case'].endswith('_temporary') and row['captures']:
            delay = row['months_to_cash']
            delays['censored' if delay is None else str(delay)] += 1
    return dict(status=dict(counts), alone=dict(alone), overlap=dict(overlap), delays=dict(delays),
                net=sum(r['stress']['net'] for r in group),
                **{k:sum(r[k] for r in group) for k in ('captures','opportunities','post_trades','post_net','inactive','mistimed')},
                **{k:interval(sum(r[k] for r in group),n) for k in ('acted','detected','clean')})


def summarize(rows, g):
    expected = [(s,c,a) for s in g['seeds'] for c in g['case_order'] for a in ARMS]
    if [(r['seed'],r['case'],r['arm']) for r in rows]!=expected:
        raise ValueError('Incomplete, repeated or disordered diagnostic comparison.')
    groups = {(c,a):[] for c in g['case_order'] for a in ARMS}
    for r in rows:
        groups[r['case'],r['arm']].append(r)
    results = {c:{a:metrics(groups[c,a]) for a in ARMS} for c in g['case_order']}
    pairs = {}
    for case in results:
        pairs[case] = {}
        for a,b in [('longer','baseline'),('expanded','baseline'),('within','baseline'),('within','expanded')]:
            matched = [(x['clean'], y['clean']) for x,y in zip(groups[case,a],groups[case,b],strict=True)]
            pairs[case][a+'_'+b] = dict(gains=matched.count((True,False)),losses=matched.count((False,True)))
    t = g['targets']
    checks = {'noise':all(x['acted']['high']<=t['maximum_noise'] for x in results['noise'].values())}
    for side in ('long_', 'short_'):
        strong = results[side+'strong']
        checks[side+'strong'] = all(x['clean']['low']>=t['minimum_strong'] for x in strong.values())
        longer = pairs[side+'moderate']['longer_baseline']
        checks[side+'longer'] = longer['gains']>longer['losses']
        conditional = pairs[side+'conditional']
        checks[side+'gains'] = all(conditional[k]['gains']>conditional[k]['losses']
                                   for k in ('within_baseline','within_expanded'))
        checks[side+'conditional'] = results[side+'conditional']['within']['clean']['low']>=t['minimum_conditional']
        expiry = results[side+'temporary']
        checks[side+'expiry'] = (expiry['within']['post_trades']<=expiry['baseline']['post_trades']
                                 and expiry['within']['post_net']>=expiry['baseline']['post_net'])
    verdict = (policy.INCONCLUSIVE if len(g['seeds'])<t['minimum_repeats'] else
               policy.QUALIFIED if all(checks.values()) else policy.FURTHER)
    return dict(scenarios=results,pairs=pairs,checks=checks,verdict=verdict,release=False,
                cash=dict(trades=0,net=0,detected=0))


def evaluate(spec, scope, check, notify):
    g = spec['generator']
    bank = power.PatternBank(spec,check)
    rows = []
    for seed in g['seeds']:
        shocks = draws(scope['sessions'],g['bank'],seed)
        for name in g['case_order']:
            check()
            shapes, active = power.patterns(shocks,g['scenarios'][name])
            replay = BandReplay(bank,shapes)
            plans = compare(replay,scope,spec)
            for arm in ARMS:
                check()
                row = score(replay,plans[arm],spec,active,name,seed,arm)
                rows.append(row)
                notify(len(rows),row)
    return dict(result='complete',calibration=rows,review=summarize(rows,g),
                executions=sum(r['executions'] for r in rows))
