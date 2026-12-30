"""Server-owned offline discovery rules. Policy snapshots are part of the session seal."""
from math import comb, sqrt
from statistics import NormalDist, fmean, stdev

from .optimization_cache import digest

VERSION = 'offline-qualification-v1'
REJECT = 'REJECT'
INCONCLUSIVE = 'INCONCLUSIVE'
FURTHER = 'RESEARCH FURTHER'
QUALIFIED = 'QUALIFIED FOR REVIEW'
HOLDS = (3, 5, 7)
METHODS = {
    'reflection': 'Independently reflect minute innovations around the preceding close.',
    'blocks': 'Resample five-minute OHLC innovation blocks within each session.',
    'timing': 'Replace the trigger with a random Chicago minute after warm-up.',
    'direction': 'Keep the trigger and draw the submitted side per session.',
    'exit': 'Randomize the holding horizon per session with the protective stop intact.',
    'matched': 'Randomize gross profit signs per session, preserving each rule’s schedule and costs.',
}
FAMILIES = {
    'impulse': 'Directional move over the previous range with a continuation close.',
    'reversion': 'Fade a close displaced from the trailing mean.',
    'compression': 'Break the range after two narrow bars.',
    'sweep': 'Reject a breach of the prior high or low.',
    'pullback': 'Resume an established trend after a countertrend candle.',
    'clock': 'Follow the preceding direction at a fixed Chicago minute.',
    'participation': 'Directional close on above-average volume.',
    'structure': 'Break a confirmed internal swing level.',
    'relative': 'Follow aligned NQ outperformance or underperformance versus ESClose.',
}


def snapshot(*, symbol, paired, fits, previous, limit, controls, repetitions, calibration=False):
    """All money inside the selector is integer USD cents."""
    tick = 500 if symbol == 'NQ' else 50
    return dict(version=VERSION, symbol=symbol, paired=paired,
        families={k:v for k,v in FAMILIES.items() if paired or k!='relative'},
        family_order=[k for k in FAMILIES if paired or k!='relative'], control_order=list(controls),
        proposal='Long impulse, short reversion, four rotating. Refine top two and reverse best and worst training centers.',
        disabled={} if paired else {'relative':'Aligned ESClose is unavailable.'},
        costs=dict(tick=tick, commission=250 if symbol=='NQ' else 50, base=1, stress=2, severe=3),
        allocation=dict(explore=6, refine=2, challenge=2), holds=list(HOLDS),
        range_minutes=[6,12], setup='08:31–11:00 Chicago, contiguous bars, next open, adverse signal extreme plus one tick stop.',
        history=dict(previous=previous, fits=fits, trials=previous+30*fits),
        screen=dict(minimum_training=30, minimum_validation=8, block_sessions=5, minimum_blocks=10,
                    alpha=0.05, positive_periods=2, best_trade_fraction=0.5,
                    neighbor_retention=0.5, drawdown_cents=limit*100, minimum_regime_trades=5,
                    cash=0, embargo=1, maximum_negative_regime_share=0.5),
        similarity=dict(minimum_common=8, overlap=0.8, correlation=0.9, holding_gap=1.0, direction_gap=0.1,
                        regime_gap=0.2, representative='Best training lower bound, then ID.'),
        regimes='First six morning bars, above the training median is active, ties are quiet.',
        adjustment='One-sided normal lower bound and fair-sign tail on complete five-session blocks. Bonferroni over the full trial count.',
        comparison='Total stressed outer cents including cash. Inclusive upper tail with one added to both counts.',
        decision='Maximize conservative stressed cents per session over cash. Validation can veto only.',
        control_methods={k:METHODS[k] for k in controls}, repetitions=repetitions,
        seed_schedule='offline-qualification-v1 / method / 1..N / Chicago session',
        acceptance=dict(minimum_outer_months=6, minimum_invested=3, minimum_controls=999,
                        upper_tail=0.05, required_controls=list(METHODS), require_positive_stress=True,
                        require_positive_matched_advantage=True),
        calibration=calibration, limitations='Development diagnostics. Blocks and repeated hypotheses may be dependent. '
            'No live approval, provider request or automatic promotion.')


def seal(policy, engine, scope, budget, mandate):
    return digest(dict(policy=policy, engine=engine, scope=scope, budget=budget, mandate=mandate))


def evidence(path, regimes, policy):
    """A zero-trade session is a zero payoff. Only complete blocks enter the sign screen."""
    screen = policy['screen']
    values = [x or 0 for x in path]
    width = screen['block_sessions']
    blocks = [sum(values[i:i+width]) for i in range(0, len(values)-width+1, width)]
    n, wins = len(blocks), sum(x>0 for x in blocks)
    trials = policy['history']['trials']
    tail = sum(comb(n,i) for i in range(wins,n+1))/2**n
    lower = None
    if n>=2:
        z = NormalDist().inv_cdf(1-screen['alpha']/trials)
        lower = (fmean(blocks)-z*stdev(blocks)/sqrt(n))/width
    periods = [sum(values[len(values)*i//3:len(values)*(i+1)//3]) for i in range(3)]
    by_regime = {}
    for name in ('quiet','active'):
        trades = [v for v,r in zip(path,regimes,strict=True) if r==name and v is not None]
        by_regime[name] = dict(trades=len(trades), net=sum(trades))
    costs = policy['costs']
    extra = 2*costs['tick']*(costs['severe']-costs['stress'])
    return dict(blocks=n, positive_blocks=wins, adjusted_tail=min(1.,tail*trials),
                lower_per_session=lower, thirds=periods, regimes=by_regime,
                best=max(values, default=0), severe_net=sum(values)-extra*sum(x is not None for x in path))


def classify(row, neighbors, policy):
    """Assess every variation before ranking. No outer or control results are inputs."""
    s = policy['screen']
    t, v, e = row['training'], row['validation'], row['evidence']
    missing, rejected, concerns = [], [], []
    if t['trades']<s['minimum_training'] or e['blocks']<s['minimum_blocks']:
        missing.append('Insufficient training evidence')
    if v['trades']<s['minimum_validation']:
        missing.append('Insufficient validation trades')
    if t['drawdown']>s['drawdown_cents'] or v['drawdown']>s['drawdown_cents']:
        rejected.append('Drawdown cap exceeded')
    if t['trades']>=s['minimum_training'] and t['net']<=0:
        rejected.append('Nonpositive stressed training result')
    if v['trades']>=s['minimum_validation'] and v['net']<=0:
        rejected.append('Nonpositive stressed validation result')
    if e['adjusted_tail']>s['alpha'] or (e['lower_per_session'] or 0)<=s['cash']:
        concerns.append('Weak evidence over cash after multiplicity adjustment')
    if sum(x>0 for x in e['thirds'])<s['positive_periods'] or e['thirds'][-1]<=0:
        concerns.append('Unstable across training periods')
    if e['best']>=s['best_trade_fraction']*t['net']:
        concerns.append('Profit concentrated in one trade')
    if e['severe_net']<=0:
        concerns.append('Additional slippage consumes the edge')
    if not neighbors or min(neighbors)<s['neighbor_retention']*t['net']:
        concerns.append('Fragile neighboring horizons')
    regimes = list(e['regimes'].values())
    if any(r['trades']<s['minimum_regime_trades'] for r in regimes):
        missing.append('Limited regime coverage')
    elif min(r['net'] for r in regimes)<-s['maximum_negative_regime_share']*t['net']:
        concerns.append('Loss concentrated in one opening range regime')
    if row.get('duplicate_of'):
        concerns.append('Economically redundant with '+row['duplicate_of'])
    verdict = REJECT if rejected else INCONCLUSIVE if missing else FURTHER if concerns else QUALIFIED
    row.update(verdict=verdict, reasons=rejected+missing+concerns, eligible=verdict==QUALIFIED)


def select(rows, policy):
    for row in rows:
        neighbors = [r['training']['net'] for r in rows
                     if row['rule']==r['rule'] and abs(r['hold']-row['hold'])==2]
        classify(row,neighbors,policy)
    viable = [r for r in rows if r['eligible']]
    best = min(viable, key=lambda r:(-r['evidence']['lower_per_session'],r['id']), default=None)
    score = policy['screen']['cash']
    return best if best and best['evidence']['lower_per_session']>score else None
