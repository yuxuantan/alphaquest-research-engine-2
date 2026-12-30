"""Bounded D23 hypothesis generation from verified early development evidence."""
from decimal import Decimal
from itertools import product

from . import session_evidence
from .optimization_cache import digest
from .research import ResearchConflict

VERSION = 'market-discovery-v1'
FAMILIES = ('vwap', 'orb')
ROUNDS = 4


def designs():
    """Each rule has one structural contrast and one participation filter."""
    rules = {family: [] for family in FAMILIES}
    for alternate, selective in product((False, True), repeat=2):
        side = 'short' if alternate else 'long'
        direction = 'selling' if alternate else 'buying'
        rules['vwap'].append(dict(
            label=f'VWAP touch · {side}' + (' · ADX ≥ 20' if selective else ' · no ADX filter'),
            thesis=f'A touch of session VWAP may attract renewed {direction} after the opening range.',
            contrary='A sustained crossing can turn a pullback into a reversal.',
            strategy='vwap_pullback_adx', axis='target_swing_len', values=[3, 5, 7],
            contrast=alternate, selective=selective,
            overrides=dict(retest_mode=1, trade_longs=not alternate, trade_shorts=alternate,
                           use_adx_elev=selective, adx_elev_thr='20', use_adx_decay=False,
                           entry_end_time=1500, plot_trade_levels=False)))
        high, low = ('0.8', '0.2') if selective else ('0.67', '0.33')
        minutes = 30 if alternate else 15
        rules['orb'].append(dict(
            label=f'Opening breakout · {minutes} min · ' + ('80/20' if selective else '67/33'),
            thesis=f'An open near the overnight high or low may predict a breakout in that direction '
                   f'after the first {minutes} minutes.',
            contrary='An exhausted overnight move can reverse after the range breaks.',
            strategy='overnight_bias_orb', axis='take_profit_rr', values=['2', '3', '4'],
            contrast=alternate, selective=selective,
            overrides=dict(or_end=1000 if alternate else 945, bias_long_min=high, bias_short_max=low)))
    return rules


def identity(branch):
    # Use the effective, normalized grid. Titles, budget, operator and account terms
    # cannot turn the same development experiment into a new hypothesis.
    return digest(dict(strategy=branch['strategy'], axes=branch['axes']))


def early_result(ranking, family):
    if ranking.get('result') != 'frozen':
        return dict(outcome='incomplete', reasons=['No verified early order'])
    if digest(ranking['order']) != ranking['order_sha256']:
        raise ResearchConflict('Prior development order changed.')
    center, = [r for r in ranking['order'] if r['member'] == family + '_2']
    early = center['early']
    count = min(v['trades'] for v in early.values())
    net = early['stress']['net']
    outcome = 'sparse' if count < 20 else 'nonpositive' if Decimal(net) <= 0 else 'positive'
    return dict(outcome=outcome, trades=count, stressed_net=net, reasons=center['blockers'])


def history(owner, scope, engine):
    """Filter by role and source before opening seals. Never query phase stores."""
    with owner.runs.connect() as db:
        found = db.execute("""SELECT id FROM research_sessions
            WHERE json_extract(payload,'$.action')='market_research'
            AND json_extract(payload,'$.plan.role')='development_only'
            AND json_extract(payload,'$.night.scope.sha256')=? ORDER BY rowid""",
            (scope['sha256'],)).fetchall()
    prior = []
    for sid, in found:
        s = owner.get(sid)
        night = s['night']
        if any(night['scope'][k] != scope[k] for k in ('symbol','instrument','timezone','months','sessions')):
            continue
        if s['plan']['oos_start'] is not None or s['plan']['oos_end'] is not None:
            raise ResearchConflict('Unexpected assessment period in market history.')
        session_evidence.read(owner, s)
        for family, rule in night['families'].items():
            attempted = False
            for stage in (family, family + '_stress'):
                record = s['records'].get(stage, {})
                if 'child' not in record:
                    if record.get('uncertain') or record.get('executions'):
                        raise ResearchConflict('Cannot identify a prior market execution.')
                    continue
                child = owner.get(record['child'])
                if (child.get('parent_night') != sid or child.get('market_batch') != stage
                        or child['scope'] != night['scope'] or child['engine'] != s['engine']):
                    raise ResearchConflict('Prior market child binding changed.')
                session_evidence.read(owner, child)
                if record.get('seal') and child['checks']['report.json'] != record['seal']:
                    raise ResearchConflict('Prior market seal changed.')
                attempted |= bool(child['dispatches'])
            if not attempted:
                continue
            base, = [b for b in night['branches'] if b['stage'] == family]
            # Keep prior exclusions but never use a different split's results to
            # steer generation, even when both runs have the same engine.
            compatible = night['scope'].get('training_months',4)==scope.get('training_months',4)
            early = (early_result(s['records'].get('ranking', {}), family) if compatible else
                     dict(outcome='incomplete',reasons=['Different discovery cutoff']))
            prior.append(dict(session=sid, seal=s['checks']['report.json'], family=family,
                rule=identity(base), label=rule.get('label', 'M9 ' + family), version=night['version'],
                same_engine=s['engine']==engine, early=early))
            if s['mandate'].get('discovery')=='compose':
                prior[-1]['sequence'] = rule['design']
    return prior


def select(options, prior):
    used = {item['rule'] for item in prior}
    available = [r for r in options if r['rule'] not in used]
    if not available:
        return None, 'All four designs have been attempted.'
    by_id = {r['rule']: r for r in options}
    previous = next((p for p in reversed(prior) if p['same_engine'] and p['rule'] in by_id
                     and p['early']['outcome'] != 'incomplete'), None)
    if not previous:
        return available[0], 'First untried design in the declared order.'
    old = by_id[previous['rule']]
    outcome = previous['early']['outcome']
    if outcome == 'sparse':
        key = lambda r: (r['selective'], r['contrast'] == old['contrast'])
        reason = 'Few early trades. Prefer broader participation and a different contrast.'
    elif outcome == 'nonpositive':
        key = lambda r: (r['contrast'] == old['contrast'], r['selective'] != old['selective'])
        reason = 'Nonpositive early stress. Prefer a different direction or range duration.'
    else:
        key = lambda r: (r['contrast'] != old['contrast'], r['selective'] == old['selective'])
        reason = 'Positive early stress. Test sensitivity to the participation filter.'
    return min(available, key=key), reason


def propose(owner, scope, engine, compile_rule):
    prior = history(owner, scope, engine)
    from . import program_registry
    registry=program_registry.summary(owner,scope)
    attempts=prior+[dict(rule=key,same_engine=False) for key in registry['excluded']]
    comparisons=max(ROUNDS,(registry['attempts']+1)//2+1)
    selected, decisions = {}, []
    used = {p['rule'] for p in attempts}
    for family, options in designs().items():
        for i, option in enumerate(options):
            option.update(design=i, rule=identity(compile_rule(family, i)))
        if len({r['rule'] for r in options}) != ROUNDS:
            raise ResearchConflict('Duplicate generated grid.')
        choice, reason = select(options, attempts)
        if choice:
            selected[family] = choice
        decisions.append(dict(family=family, reason=reason,
            candidates=[dict(label=r['label'], rule=r['rule'],
                             disposition='attempted' if r['rule'] in used else
                             'proposed' if r == choice else 'deferred') for r in options]))
    exhausted = len(selected) != len(FAMILIES)
    return ({} if exhausted else selected), dict(
        prior=prior, registry=registry, decisions=decisions, exhausted=exhausted, rounds=comparisons,
        evidence='Only early development results from this engine guide the next contrast. '
                 'Attempted grids stay excluded across engine versions. No late or account feedback.',
        adjustment=f'Six early Holm values multiplied by {comparisons} comparisons, capped at one. '
                   'Exploratory only. Previous research and adaptive choices limit interpretation.')
