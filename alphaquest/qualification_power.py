"""Paired generated markets for measuring the frozen selector's detection power."""
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from random import Random

from . import qualification_policy, qualification_search
from .optimization_cache import digest
from .qualification_calibration import interval
from .qualification_replay import Experiment
from .session_calendar import CT, load_calendar
from .strategy import Bar

VERSION = 'paired-power-v1'
BARS = 28
FULL = 99
REFERENCE_TRIALS = 2160
CASES = {'noise': dict(side=None, drift=0, regime=None, expires=None)}
for side, regime, expiry in [('long', 'wide', '2023-02'), ('short', 'narrow', '2023-03')]:
    for drift in (6, 8, 10, 14):
        CASES[f'{side}_{drift}'] = dict(side=side, drift=drift, regime=None, expires=None)
    CASES[f'{side}_conditional'] = dict(side=side, drift=14, regime=regime, expires=None)
    CASES[f'{side}_temporary'] = dict(side=side, drift=14, regime=None, expires=expiry)


def protocol(repeats):
    """Bind the seed namespace, signal law and diagnostic criteria to the preview."""
    if type(repeats) is not int or repeats not in (1, FULL):
        raise ValueError('Choose one rehearsal or the complete 99-seed study.')
    calendar = load_calendar(symbol='NQ')
    days = []
    day = date(2022, 1, 1)
    while day < date(2023, 5, 1):
        cutoff = calendar.plan(day).cutoff
        if cutoff and cutoff >= datetime(day.year, day.month, day.day, 9, 5, tzinfo=CT):
            days.append(day.isoformat())
        day += timedelta(days=1)
    spec = qualification_policy.snapshot(symbol='NQ', paired=False, fits=5, previous=0, limit=15000,
                                         controls=[], repetitions=repeats, calibration=True)
    history = spec['history']
    history.update(planned=history['trials'], trials=REFERENCE_TRIALS,
                   reference='D31 testing adjustment held fixed for all synthetic markets.')
    generator = spec['generator'] = dict(
        version=VERSION, bank='rehearsal' if repeats == 1 else 'study', scenarios={k:dict(v) for k,v in CASES.items()},
        case_order=list(CASES), seeds=list(range(1, repeats+1)), bars_per_session=BARS,
        seed_schedule='paired-power-v1 / bank / seed. One width and one shock per session shared across cases.',
        signal='08:37 upward move of 16 ticks. Enter at 08:38. At 08:39 add a fair ±10 tick shock and active signed drift.',
        openings='Uniform integer half-width 1–6 ticks. Wide starts at 4. Conditional drift follows this label.',
        detection='At least one correct 08:38 entry on an active day and positive total stressed net on those entries.',
        decay='From first expired test month to first cash decision including terminal fit. Require pre-expiry capture.',
        fills=['session_index_in_test_month_after_embargo', 'side', 'entry_CT_minute', 'exit_CT_minute',
               'base_cents', 'stress_cents'],
        targets=dict(minimum_repeats=FULL, maximum_noise=.05, minimum_strong=.80,
                     weak='Each weak detection lower bound must exceed the noise trading upper bound.',
                     interval='Individual Wilson 95% bounds across seeds, z = 1.96.'))
    spec['seed_schedule'] = generator['seed_schedule']
    spec['limitations'] = ('Synthetic selector diagnostics only. Cases share shocks within a seed. '
                           'No historical data, full control qualification, AI or release approval.')
    scope = dict(symbol='NQ', sessions=days, months=sorted({d[:7] for d in days}), training_months=12,
                 walk_forward='rolling', selected_bars=len(days)*BARS, label='Synthetic detection power',
                 sha256=digest([generator, days]))
    return scope, spec


def draws(days, bank, seed):
    rng = Random(f'{VERSION}/{bank}/{seed}')
    return {day: (rng.randint(1, 6), rng.choice((-10, 10))) for day in days}


def patterns(shocks, scenario):
    """Keep the ground truth out of the replay and selection interfaces."""
    shapes, truth = {}, set()
    for day, (width, shock) in shocks.items():
        regime = 'wide' if width >= 4 else 'narrow'
        active = (scenario['side'] and scenario['regime'] in (None, regime)
                  and (not scenario['expires'] or day[:7] < scenario['expires']))
        if active:
            truth.add(day)
            shock += (1 if scenario['side']=='long' else -1)*scenario['drift']
        shapes[day] = (width, shock)
    return shapes, truth


def bars(day, shape):
    """Completed synthetic NQ minutes. Both anchor strategies risk 18 ticks before friction."""
    width, move = shape
    start = datetime.combine(date.fromisoformat(day), datetime.min.time(), CT) + timedelta(hours=8, minutes=31)
    price = Decimal(4000)
    result = []
    for i in range(BARS):
        close = price + Decimal(16 if i==6 else move if i==8 else 0)/4
        spread = Decimal(width if i<6 else 1)/4
        high = close + Decimal(17)/4 if i==6 else max(price, close)+spread
        stamp = start + timedelta(minutes=i)
        result.append(Bar(i+1, stamp.astimezone(timezone.utc), day, stamp.strftime('%H:%M'),
                          price, high, min(price, close)-spread, close, Decimal(100), Decimal(50), Decimal(50), ()))
        price = close
    return result


class PatternBank:
    """Session-local native outcomes, shared only within a single generated study.

    Each shape fixes all prices, volumes and Chicago minutes. All allowed dates
    clear the last synthetic minute. The session-flat strategy has no other
    calendar or prior-session inputs. A cold lookup runs the ordinary engine.
    """
    def __init__(self, spec, check):
        self.spec, self.check = spec, check
        self.native = {}
        self.outcomes = {}

    def path(self, shape, day, rule, hold, slip):
        if shape not in self.native:
            self.native[shape] = day, Experiment({day: bars(day, shape)}, self.spec, 'observed', 0, self.check)
        date_key, replay = self.native[shape]
        value = replay.path(rule, hold, slip, [date_key])[0]
        timing = replay.timing(rule, hold, [date_key])[0] if slip==self.spec['costs']['stress'] else None
        return value, timing


class GeneratedReplay:
    def __init__(self, bank, shapes):
        self.bank, self.shapes = bank, shapes
        self.openings = {}

    def day_bars(self, day):
        # The regime classifier reads only the six completed opening minutes.
        width = self.shapes[day][0]
        if width not in self.openings:
            self.openings[width] = bars(day, (width, 0))[:6]
        return self.openings[width]

    def path(self, rule, hold, slip, days):
        self.bank.check()
        cache = self.bank.outcomes.setdefault((rule['rule'], hold, slip), {})
        result = []
        for day in days:
            shape = self.shapes[day]
            if shape not in cache:
                cache[shape] = self.bank.path(shape, day, rule, hold, slip)
            result.append(cache[shape][0])
        return result

    def timing(self, rule, hold, days):
        cache = self.bank.outcomes[rule['rule'], hold, self.bank.spec['costs']['stress']]
        return [cache[self.shapes[day]][1] for day in days]


def score(result, replay, truth, scenario, seed, name):
    decisions, first_cash = [], None
    opportunities = captures = captured_net = inactive = mistimed = post_trades = post_net = 0
    expiry = scenario['expires']
    expired_decisions = 0
    for fit in result['fits']:
        out = fit.get('outer')
        choice = fit['selected']
        decision = dict(freeze=fit['freeze'], selected=choice and choice['id'], verdicts=fit['verdicts'])
        decisions.append(decision)
        month = out['month'] if out else 'final'
        decision['month'] = month
        if scenario['side']:
            family = 'impulse' if scenario['side']=='long' else 'reversion'
            center = next(r for r in fit['candidates'] if r['id']==f'explore-{family}-5')
            evidence = center['evidence']
            decision['anchor'] = dict(training=center['training']['net'], validation=center['validation']['net'],
                                      severe=evidence['severe_net'], tail=evidence['adjusted_tail'],
                                      lower=evidence['lower_per_session'], verdict=center['verdict'])
        expired = expiry and (not out or month>=expiry)
        if expired:
            if choice is None and first_cash is None and captures:
                first_cash = expired_decisions
            expired_decisions += 1
        if not out:
            break
        days = out['days']
        opportunities += sum(day in truth for day in days)
        fills = decision['fills'] = []
        orders = replay.timing(choice, choice['hold'], days) if choice else [None]*len(days)
        for index, (day, order, base, stress) in enumerate(zip(
                days, orders, out['daily_base'], out['daily_stress'], strict=True)):
            if (order is None)!=(stress is None) or (base is None)!=(stress is None):
                raise ValueError('Inconsistent synthetic trade schedule.')
            if not order:
                continue
            fills.append([index, *order, base, stress])
            if day not in truth:
                inactive += 1
            elif order[:2]==(scenario['side'], 518):
                captures += 1
                captured_net += stress
            else:
                mistimed += 1
            if expired:
                post_trades += 1
                post_net += stress
    if captures+inactive+mistimed!=result['stress']['trades']:
        raise ValueError('Unreconciled synthetic trades.')
    return dict(case=name, seed=seed, decisions=decisions, executions=result['executions'],
                stress=result['stress'], base=result['base'], cash_months=result['cash_months'],
                opportunities=opportunities, captures=captures, captured_net=captured_net,
                detected=captures>0 and captured_net>0, acted=result['stress']['trades']>0,
                inactive=inactive, mistimed=mistimed, post_trades=post_trades, post_net=post_net,
                months_to_cash=first_cash, selected=result['selected'])


def summarize(rows, generator):
    scenarios = {}
    seeds = generator['seeds']
    if len(rows)!=len(seeds)*len(generator['case_order']):
        raise ValueError('Incomplete power study.')
    if [(r['seed'],r['case']) for r in rows] != [(s,c) for s in seeds for c in generator['case_order']]:
        raise ValueError('Missing, repeated or disordered seed or scenario.')
    for case in generator['case_order']:
        group = [r for r in rows if r['case']==case]
        n = len(group)
        totals = {k:sum(r[k] for r in group) for k in
                  ('opportunities','captures','captured_net','inactive','mistimed','post_trades','post_net')}
        anchors = [d['anchor'] for r in group for d in r['decisions'][:-1] if 'anchor' in d]
        scenarios[case] = dict(**totals, anchor_fits=len(anchors),
            severe_positive=sum(x['severe']>0 for x in anchors),
            adjusted_positive=sum(x['tail']<=.05 and x['lower']>0 for x in anchors),
            traded=interval(sum(r['acted'] for r in group), n),
            detection=interval(sum(r['detected'] for r in group), n),
            positive=interval(sum(r['stress']['net']>0 for r in group), n),
            net=sum(r['stress']['net'] for r in group),
            missed=sum(not r['detected'] for r in group if r['opportunities']),
            delays=dict(Counter('censored' if r['months_to_cash'] is None else str(r['months_to_cash'])
                                for r in group if r['captures'] and generator['scenarios'][case]['expires'])))
    targets = generator['targets']
    noise = scenarios['noise']['traded']['high']
    checks = dict(noise=noise<=targets['maximum_noise'])
    for side in ('long', 'short'):
        checks[side+'_strong'] = scenarios[side+'_14']['detection']['low']>=targets['minimum_strong']
        checks[side+'_weak'] = scenarios[side+'_6']['detection']['low']>noise
    verdict = (qualification_policy.INCONCLUSIVE if len(seeds)<targets['minimum_repeats'] else
               qualification_policy.QUALIFIED if all(checks.values()) else qualification_policy.FURTHER)
    return dict(scenarios=scenarios, baseline=dict(trades=0, net=0, detections=0, false_positives=0),
                checks=checks, verdict=verdict, release=False)


def evaluate(spec, scope, check, notify):
    generator = spec['generator']
    bank = PatternBank(spec, check)
    rows = []
    for seed in generator['seeds']:
        shocks = draws(scope['sessions'], generator['bank'], seed)
        for name in generator['case_order']:
            check()
            case = generator['scenarios'][name]
            shapes, truth = patterns(shocks, case)
            replay = GeneratedReplay(bank, shapes)
            result = qualification_search.run(replay, scope, spec, detailed=True)
            row = score(result, replay, truth, case, seed, name)
            rows.append(row)
            notify(len(rows), row)
    return dict(result='complete', calibration=rows, review=summarize(rows, generator),
                executions=sum(r['executions'] for r in rows))
