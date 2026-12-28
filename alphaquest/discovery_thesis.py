"""Opening-range pilot. Typed comparisons are data, never strategy definitions."""
from decimal import Decimal
from typing import Literal

from .optimization_cache import digest
from .planner_contract import Closed, VWAP

FIXTURE = '66088453f18359f6dfda60ba5da291e649aa0c5516a795b25d6c97e23776df17'
FAMILY = 'mnq-opening-range-v1'
VERSION = 'discovery-is-v1'
DEVELOPMENT = ('2026-01-05', '2026-01-06')
HOLDOUT = '2026-01-07'
POLICY = 'flat-net-comparison-v1'
BASELINE = 'Flat cash, zero USD net over the same development dates.'
REJECTION = ('Require a closed trade at each setting. Reject if neither setting beats flat '
             'after costs. Missing trades or incomplete measurements are inconclusive.')


class Reversal(Closed):
    trigger: Literal['inside_range', 'below_vwap']
    latest: Literal['09:10', '09:15', '09:20']
    horizon: Literal['3', '5', '10']
    mechanism: Literal['trapped_buyers', 'liquidity_reversion']


def comparison(option, alternative=None):
    common = dict(family=FAMILY, symbol='MNQ', clock='America/Chicago',
                  range_closes='(08:30, 09:00]', resolution='one minute',
                  observation='Completed close above range high', entry='next observed open',
                  contracts=1)
    if alternative is None:
        condition = {'V1': 'VWAP touch and close above', 'V2': 'Close below VWAP then reclaim'}[option]
        return dict(common, strategy=VWAP, condition=condition, direction='long',
                    latest='09:20', horizon='pivot bracket or 09:25 flatten submission',
                    target_strengths=[4, 5])
    return dict(common, strategy='proposal_only', direction='short',
                condition={'inside_range': 'Later close back inside range',
                           'below_vwap': 'Later close below VWAP'}[alternative.trigger],
                latest=alternative.latest, horizon=f'{alternative.horizon} minutes from entry, '
                'exit no later than session cutoff')


def thesis(rule, assessment, *, alternative=None):
    reverse = alternative is not None
    continuation = 'Demand persists after the opening break and pullback.'
    failure = 'Trapped buyers may sell when the break fails.'
    if reverse and alternative.mechanism == 'liquidity_reversion':
        failure = 'Temporary demand may dissipate as liquidity returns.'
    condition = rule['condition'].lower().replace('vwap','VWAP')
    question = (f"Does going {rule['direction']} after a {condition} "
                f"by {rule['latest']} Chicago beat flat cash after costs?")
    return dict(question=question, mechanism=failure if reverse else continuation,
                counterargument=continuation if reverse else failure,
                evidence_type='synthetic development', regime='MNQ morning opening break',
                data_needs='Close-stamped MNQ minute OHLCV, reviewed calendar and warm-up',
                observables='Completed range, close and VWAP. Confirmed pivots for the registered rule.',
                complexity='One instrument, one contract, one entry per reset day',
                rule=rule, rule_id=digest(rule), assessment_id=digest(dict(scope=assessment, rule=rule)),
                baseline=BASELINE, costs=assessment['costs'],
                rejection=('Require a closed trade. Reject if net USD is nonpositive. '
                           'Missing observations are inconclusive.' if reverse else REJECTION))


def verdict(rows):
    if len(rows) != 2 or any(r['trades'] < 1 for r in rows):
        return 'inconclusive'
    return 'rejected' if all(Decimal(r['net_usd']) <= 0 for r in rows) else 'not_rejected'
