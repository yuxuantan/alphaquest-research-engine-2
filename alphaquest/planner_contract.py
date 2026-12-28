"""Closed development-only proposal language. No generated prose, IDs or executable tools."""
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, ValidationError

from .optimization_cache import digest

GREEN = 'consecutive_green_hold'
VWAP = 'vwap_pullback_adx'
PRESETS = {
    'G2': (GREEN, 'Two consecutive green bars, hold 2 or 3 minutes'),
    'G3': (GREEN, 'Three consecutive green bars, hold 2 or 3 minutes'),
    'V1': (VWAP, 'VWAP pullback, retest mode 1, target swing length 4 or 5'),
    'V2': (VWAP, 'VWAP pullback, retest mode 2, target swing length 4 or 5'),
}
TEMPLATE = (
    'Choose one permitted action to compare exploratory development results after costs. '
    'Each grid has two trials. Select only an available option. For a grid cite every claim from '
    'the latest grid, including contrary results. For the first action cite none and use baseline. '
    'For follow-ups use contrast for a different strategy or sensitivity for the same strategy. '
    'To stop, use finish or reject with option none, reason stop and the same citation rule. '
    'Copy the revision, scope, role, hypothesis and source exactly. No other output.'
)


class Closed(BaseModel):
    model_config = ConfigDict(strict=True, extra='forbid')


class Planner(Closed):
    adapter: Literal['scripted', 'codex']
    strategies: list[Literal['consecutive_green_hold', 'vwap_pullback_adx']] = Field(min_length=1, max_length=2)
    max_calls: StrictInt = Field(ge=1, le=4)
    repairs: StrictInt = Field(ge=0, le=1)
    approval: str | None = Field(default=None, pattern='^[a-f0-9]{64}$')


class Fact(Closed):
    claim: str = Field(pattern=r'^D[1-6]$')
    option: Literal['G2','G3','V1','V2']
    trial: StrictInt = Field(ge=1, le=2)
    net_usd: str = Field(pattern=r'^-?[0-9]+(\.[0-9]+)?$')
    trades: StrictInt = Field(ge=0)


class Proposal(Closed):
    version: Literal['proposal-v1']
    revision: StrictInt
    scope: str
    source: Literal['sample']
    role: Literal['development']
    hypothesis: Literal['net_after_costs']
    action: Literal['grid','finish','reject']
    option: Literal['G2','G3','V1','V2','none']
    reason: Literal['baseline','contrast','sensitivity','stop']
    claims: list[str]


def envelope(session, rows):
    facts = [Fact(claim=f'D{i}', **{k:row[k] for k in ('option','trial','net_usd','trades')}).model_dump()
             for i,row in enumerate(rows,1)]
    used = {item['option'] for item in facts}
    return dict(version='proposal-v1', revision=session['revision'], scope=session['scope'],
                source='sample', role='development', hypothesis='net_after_costs',
                options={k:PRESETS[k][1] for k in session['menu'] if k not in used},
                development_bars=session['plan']['is_bars'], facts=facts,
                latest=[f['claim'] for f in facts[-2:]],
                remaining=session['budget']['executions']-len(facts),
                correction=session.get('correction','none'))


def reason_for(context, option):
    if option == 'none':
        return 'stop'
    if not context['facts']:
        return 'baseline'
    previous = context['facts'][-1]['option']
    return 'sensitivity' if PRESETS[previous][0] == PRESETS[option][0] else 'contrast'


def decide(context, answer):
    """Return only validated closed vocabulary. Never echo unknown fields or explanations."""
    try:
        p = Proposal.model_validate(answer)
    except ValidationError:
        return None, 'invalid_schema'
    if p.scope != context['scope'] or p.revision != context['revision']:
        return None, 'stale_scope'
    if p.claims != context['latest']:
        return None, 'invalid_claims'
    if p.action == 'grid':
        if p.option not in context['options'] or context['remaining'] < 2:
            return None, 'unavailable_grid'
    elif p.option != 'none':
        return None, 'invalid_stop'
    if p.reason != reason_for(context, p.option):
        return None, 'invalid_reason'
    return p.model_dump(), 'accepted'


class Scripted:
    """Deterministic local policy for the exact same input and response boundary."""
    def propose(self, context):
        options = list(context['options'])
        last = context['facts'][-2:]
        if last:
            # Prefer a comparison after a positive observation and a sensitivity check otherwise.
            preferred = 'contrast' if any(Decimal(f['net_usd']) > 0 for f in last) else 'sensitivity'
            options.sort(key=lambda k: reason_for(context,k) != preferred)
        option = options[0] if options else 'none'
        header = {k:context[k] for k in ('version','revision','scope','source','role','hypothesis')}
        return dict(header, action='grid' if options else 'finish', option=option,
                    reason=reason_for(context,option), claims=context['latest'])


class Recorded:
    def __init__(self, exchange):
        self.exchange = exchange

    def propose(self, context):
        if digest(context) != self.exchange['context_sha256']:
            raise ValueError('Recorded context changed.')
        return self.exchange['proposal']


def replay(report):
    """Reconstruct each decision from the verified prefix without consulting any adapter service."""
    session = report['session']
    if (session['planner_policy']['template_sha256'] != digest(TEMPLATE)
            or session['planner_policy']['schema_sha256'] != digest(Proposal.model_json_schema())):
        raise ValueError('Replay requires the original proposal contract.')
    results = []
    for exchange in session['exchanges']:
        context = exchange['context']
        count = len(context['facts'])
        expected = envelope(dict(session, revision=context['revision'], correction=context['correction']),
                            report['trials'][:count])
        if expected != context or digest(context) != exchange['context_sha256']:
            raise ValueError('Cannot reproduce recorded development evidence.')
        if session['planner_policy']['grant']:
            from .planner_provider import request_hash
            if request_hash(context, session['planner_policy']) != exchange['request_sha256']:
                raise ValueError('Recorded provider request has changed.')
        if exchange['proposal'] is None:
            results.append(dict(attempt=exchange['attempt'], outcome=exchange['outcome'], replayed=False))
            continue
        action, outcome = decide(context, Recorded(exchange).propose(context))
        if outcome != exchange['outcome'] or digest(action) != exchange['decision_sha256']:
            raise ValueError('Recorded decision no longer validates.')
        results.append(dict(attempt=exchange['attempt'],outcome=outcome,replayed=True,decision=action))
    return dict(decisions=results, provider_calls=0, external_usd='0.00')
