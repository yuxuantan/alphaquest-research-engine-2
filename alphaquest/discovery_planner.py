"""One bounded rival to the approved continuation. No model-selected execution."""
from itertools import product
from typing import Literal

from pydantic import StrictInt, ValidationError

from .discovery_thesis import Reversal, comparison, thesis
from .optimization_cache import digest

VERSION = 'opening-rival-v1'
TEMPLATE = (
    'Propose one testable competing explanation for the supplied synthetic long continuation. '
    'Design a short reversal on a later completed close after an upside opening-range break. '
    'Choose the trigger, latest Chicago close, holding minutes (horizon) and mechanism. '
    'Prefer an untried combination. No assertion of profitability. Copy version, scope, '
    'revision and role exactly. Set claims to the ordered list of all fact claim IDs, '
    'including adverse observations, or [] if empty. Only the JSON proposal is allowed.'
)


class Proposal(Reversal):
    version: Literal['opening-rival-v1']
    scope: str
    revision: StrictInt
    role: Literal['development']
    claims: list[str]


def envelope(session):
    d = session['discovery']
    match = d['match'] or {}
    facts = [{k:r[k] for k in ('claim','trades','net_usd')} for r in match.get('claims', [])]
    return dict(version=VERSION, scope=session['scope'], revision=session['revision'], role='development',
                anchor=d['anchor']['rule']['condition'], facts=facts,
                references=sorted({s['original']['position'] for s in d['sources'] + d['history']['sources']
                                   if s['original']}),
                investigated=[r['rule'] for r in d['history']['prior'] if r['rule']['direction']=='short'],
                remaining=d['quota'])


def scripted(context):
    for trigger, latest, horizon in product(('inside_range','below_vwap'), ('09:10','09:15','09:20'), ('5','3','10')):
        rival = Reversal(trigger=trigger, latest=latest, horizon=horizon,
                         mechanism='trapped_buyers' if trigger=='inside_range' else 'liquidity_reversion')
        if comparison(None, rival) not in context['investigated']:
            break
    header = {k:context[k] for k in ('version','scope','revision','role')}
    return dict(header, **rival.model_dump(), claims=[r['claim'] for r in context['facts']])


def decide(context, answer):
    try:
        p = Proposal.model_validate(answer)
    except ValidationError:
        return None, 'invalid_schema'
    if p.scope != context['scope'] or p.revision != context['revision']:
        return None, 'stale_scope'
    if p.claims != [r['claim'] for r in context['facts']]:
        return None, 'invalid_claims'
    return p.model_dump(), 'accepted'


def rank(session, proposal):
    d = session['discovery']
    prior = d['history']
    mandate = session['mandate']
    alternatives = [Proposal(**proposal)] + [Reversal(**r) for r in mandate['alternatives']]
    items = [dict(d['anchor'], origin='mandate')]
    for i, alt in enumerate(alternatives):
        item = thesis(comparison(None, alt), d['scope'], alternative=alt)
        items.append(dict(item, origin=mandate['planner']['adapter'] if not i else 'operator'))
    notes = {s['sha256']:s for s in prior['sources'] + d['sources']}
    positions = {s['original']['position'] for s in notes.values() if s['original']}
    previous = {x['assessment_id']:x for x in prior['prior']}
    covered = {x['rule']['condition'] for x in prior['prior']}
    anchor_id = session['id'] + '/1'
    for n, item in enumerate(items, 1):
        match = previous.get(item['assessment_id'])
        rule = item['rule']
        registered = rule['direction']=='long'
        supports = 'supports_continuation' if registered else 'contradicts_continuation'
        # Ordinal research priorities only. A proposed study has no executable cost estimate.
        item.update(revision=f"{session['id']}/{n}",
                    parent=match['revision'] if match else (
                        anchor_id if n>1 else (prior['previous']+'/1' if prior['previous'] else None)),
                    sources=sorted(notes), uncertainty='Synthetic only. No market inference.',
                    feasibility='registered' if registered else 'design_only',
                    coverage='repeat' if match else 'changed_inputs' if rule['condition'] in covered else 'new_condition',
                    quality='direct_note' if supports in positions else 'inference',
                    executions=2 if registered and not match else 0,
                    cost='verified reference' if match else 'two trials' if registered else 'study required',
                    priority=[int(match is not None), int(not registered), int(rule['condition'] in covered),
                              0 if match else 2 if registered else 3, int(supports not in positions)])
    items.sort(key=lambda r:(r['priority'],r['assessment_id'],r['revision']))
    slots = d['quota']
    seen = {}
    for i, item in enumerate(items, 1):
        item['rank'] = i
        key = item['assessment_id']
        if key in seen:
            item.update(action='duplicate', result='same_session', parent=seen[key])
        elif key in previous:
            match = previous[key]
            item.update(action='reuse', result=match['result'], evidence_session=match['session'])
        elif not slots:
            item.update(action='defer', result='family_limit')
        elif item['feasibility']=='registered':
            item.update(action='execute', result='pending')
            slots -= 1
        else:
            item.update(action='investigate', result='awaiting_event_study')
            slots -= 1
        seen.setdefault(key, item['revision'])
    return items


def replay(report):
    from .planner_provider import request_hash
    from .discovery_memory import finalize
    session = report['session']
    policy = session['planner_policy']
    if policy['template_sha256'] != digest(TEMPLATE) or policy['schema_sha256'] != digest(Proposal.model_json_schema()):
        raise ValueError('Original discovery contract required.')
    results = []
    for call in session['exchanges']:
        context = envelope(dict(session, revision=call['context']['revision']))
        if (context != call['context'] or digest(context) != call['context_sha256']
                or request_hash(context, policy) != call['request_sha256']):
            raise ValueError('Discovery context changed.')
        if call['proposal'] is None or 'decisions' not in session:
            results.append(dict(attempt=call['attempt'], replayed=False, outcome=call['outcome']))
            continue
        decision, outcome = decide(context, call['proposal'])
        if decision is None or outcome != call['outcome'] or digest(decision) != call['decision_sha256']:
            raise ValueError('Discovery proposal changed.')
        copy = dict(session, decisions=rank(session, decision))
        finalize(copy, report['trials'])
        if copy['decisions'] != session['decisions']:
            raise ValueError('Discovery ranking or evidence changed.')
        results.append(dict(attempt=call['attempt'], replayed=True, outcome=outcome, decision=decision))
    return dict(decisions=results, provider_calls=0, external_usd='0.00')
