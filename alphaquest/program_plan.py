"""Autonomous catalogue and offline sequence planning with cumulative budgets."""
from itertools import product
from typing import Literal

from . import market_discovery as memory, market_plan as market, planner_codex, program_synthesis
from .optimization_cache import digest, engine_identity
from .planner_contract import Closed
from .research import ResearchConflict
from .session_limits import MIB, check_space

SYNTHETIC = '88546d67ce970cdfbace4adc9e838e261d8f368b048565ac9272ee492c829ce5'
PROMPT = ('Compose two different synthetic strategy families from the available components. '
          'Each family has two binary settings named contrast and selective. Use an available '
          'combination once. Use early evidence only. Favor diversity after sparse signals, '
          'a structural contrast after losses and sensitivity after positive stressed cash. '
          'No code or free text. No claims about profitability.')
Family = Literal['reclaim','momentum','pivot','vwap','orb']


class Composition(Closed):
    first: Family
    first_contrast: bool
    first_selective: bool
    second: Family
    second_contrast: bool
    second_selective: bool
    rationale: Literal['diversity','contrast','sensitivity']


def grant():
    base=planner_codex.grant()
    if base:
        return dict(base,transfer='program-synthetic-v1',max_calls=2,prompt=PROMPT,
                    schema=Composition.model_json_schema(),source=SYNTHETIC)


def grammar():
    groups=dict(momentum=[],reclaim=[],pivot=[],**memory.designs())
    for alternate,selective in product((False,True),repeat=2):
        side='short' if alternate else 'long'
        flags=dict(contrast=alternate,selective=selective)
        groups['momentum'].append(dict(**flags,strategy='twin_continuation',axis='mo_trigger',
            values=['80','100','120'],label=f'Momentum · {side} · '+('late' if selective else 'early'),
            thesis='A directional ten-minute impulse may continue through the session.',
            contrary='Choppy markets can reverse the crossing.',
            overrides=dict(use_breakout=False,use_momentum=True,mo_allow_long=not alternate,
                mo_allow_short=alternate,mo_window_start=940 if selective else 840,
                mo_window_end=1030 if selective else 930)))
        groups['reclaim'].append(dict(**flags,strategy='vwap_pullback_adx',axis='target_swing_len',
            values=[3,5,7],label=f'VWAP reclaim · {side} · '+('ADX' if selective else 'unfiltered'),
            thesis='A close back through VWAP may resume the prior move with a pullback stop.',
            contrary='A deep retest can invalidate the direction.',
            overrides=dict(retest_mode=2,stop_mode=2,trade_longs=not alternate,trade_shorts=alternate,
                use_adx_elev=selective,use_adx_decay=False,entry_end_time=1500,plot_trade_levels=False)))
        period=360 if alternate else 180
        groups['pivot'].append(dict(**flags,strategy='twin_continuation',axis='bo_target_mult',
            values=['1','2','3'],label=f'Pivot breakout · {period} min · '+('capped' if selective else 'uncapped'),
            thesis='A confirmed swing break may extend by a multiple of recent range.',
            contrary='An exhausted move can reverse immediately after a pivot breaks.',
            overrides=dict(use_breakout=True,use_momentum=False,bo_pivot_tf=period,
                           bo_vol_cap='2' if selective else '0')))
    return groups


def make_round(m,choices,comparisons):
    fields=m.model_dump(include=set(market.Market.model_fields)-{'version'})
    return market.Round(**fields,version='program-round-v1',choices=choices,comparisons=comparisons,
                        walk_forward=m.walk_forward,discovery=m.discovery)


def design_for(m,family,index):
    if m.discovery=='compose':
        return program_synthesis.compile_rule(family,index)
    rules=grammar()
    if family not in rules or not 0<=index<len(rules[family]):
        raise ResearchConflict('Unavailable catalogue design.')
    return rules[family][index]


def round_rules(m,compile_rule):
    if len(m.choices)!=2:
        raise ResearchConflict('Require two distinct approved recipes.')
    selected={}
    for family,i in m.choices.items():
        rule=memory.identity(compile_rule(family,i))
        proposal=design_for(m,family,i)
        if m.discovery=='compose' and proposal['rule']!=rule:
            raise ResearchConflict('Sequence differs from the normalized execution grid.')
        selected[family]=dict(proposal,design=i,rule=rule)
    return selected,dict(exhausted=False,rounds=m.comparisons,
        adjustment=f'Six Holm tests over {4*market.training_count(m)} early blocks, multiplied by {m.comparisons} pairs including prior work.')


def options(catalogue,prior):
    used={p['rule'] for p in prior}
    return {k:[x for x in v if x['rule'] not in used] for k,v in catalogue.items()}


def capacity(groups):
    sizes=[len(v) for v in groups.values()]
    return min(sum(sizes)//2,sum(sizes)-max(sizes))


def choose(catalogue,prior):
    remaining=options(catalogue,prior)
    # Prefer under-explored families, then choose the next within-family contrast.
    order=sorted(remaining,key=lambda k:-len(remaining[k]))
    choices={}
    reasons=[]
    for family in order[:2]:
        rule,reason=memory.select(catalogue[family],prior)
        if not rule:
            raise ResearchConflict('No untried pair remains.')
        choices[family]=rule['design']
        reasons.append(reason)
    return dict(choices=choices,reasons=reasons)


def context(catalogue,prior):
    # No names, dates, prices, IDs, operator text or assessment fields leave the portal.
    available=options(catalogue,prior)
    known={x['rule']:(k,x) for k,v in catalogue.items() for x in v}
    def components(k,x):
        return dict(family=k,contrast=x['contrast'],selective=x['selective'],description=x['label'])
    return dict(version='program-synthetic-v1',role='synthetic_development',
        available=[components(k,x) for k,v in available.items() for x in v],
        prior=[dict(**components(*known[p['rule']]),outcome=p['early']['outcome'])
               for p in prior if p['rule'] in known and p['same_engine'] and p['early']['outcome']!='incomplete'])


def parse(candidate,ctx):
    proposal=Composition.model_validate(candidate)
    choices={}
    for key in ('first','second'):
        family=getattr(proposal,key)
        a,b=getattr(proposal,key+'_contrast'),getattr(proposal,key+'_selective')
        if family in choices or not any(x['family']==family and (x['contrast'],x['selective'])==(a,b)
                                       for x in ctx['available']):
            raise ResearchConflict('Duplicate or unavailable composition.')
        choices[family]=2*int(a)+int(b)
    return dict(choices=choices,reasons=[proposal.rationale])


def exclusions(registry,prior):
    used={p['rule'] for p in prior}
    return [dict(rule=rule,same_engine=False) for rule in (registry or {}).get('excluded',[]) if rule not in used]


def preview(state,m):
    d,scope=market.source(state,m)
    engine=engine_identity()
    from . import program_registry
    registry=program_registry.summary(state.sessions,scope) if m.planner=='offline' else None
    if m.discovery=='qualified':
        from .qualification_plan import development_preview
        return development_preview(state,m,d,scope,engine,registry)
    if m.discovery=='nested':
        from . import program_audit
        return program_audit.preview(state,m,d,scope,engine,registry)
    transfer=None
    if m.planner=='codex':
        transfer=grant()
        if (not transfer or m.approval!=digest(transfer) or m.rounds>2 or
                (d['sha256'],d['symbol'],d['source_timezone'])!=(SYNTHETIC,'MNQ','America/Chicago')):
            raise ResearchConflict('Codex requires the pinned synthetic fixture, current approval and at most two turns.')
    elif m.approval is not None:
        raise ValueError('Offline sessions require no provider approval.')
    prior=memory.history(state.sessions,scope,engine)
    composing=m.discovery=='compose'
    if composing:
        from datetime import date
        from .session_calendar import load_calendar
        calendar=load_calendar(symbol=d['symbol'])
        for boundary in (scope['sessions'][0],scope['sessions'][-1]):
            calendar.plan(date.fromisoformat(boundary))
    catalogue={} if composing else grammar()
    for family,rules in catalogue.items():
        for index,rule in enumerate(rules):
            trial=make_round(m,{family:index},1)
            grid=market.batch(trial,family,d,index)
            definition,axes=market.axes_for(grid,d)
            rule.update(design=index,definition=definition.description()['source_sha256'],
                        rule=memory.identity(dict(strategy=grid.grid.strategy_id,axes=axes)))
    if len({r['rule'] for rules in catalogue.values() for r in rules})!=sum(map(len,catalogue.values())):
        raise ResearchConflict('Designs must be distinct.')
    excluded=exclusions(registry,prior)
    remaining=options(catalogue,prior+excluded)
    count=m.rounds if composing else min(m.rounds,capacity(remaining))
    comparisons=(max(len(prior),registry["attempts"] if registry else 0)+1)//2+count
    if not count:
        raise ResearchConflict('No pair of untried families remains on this source.')
    first=program_synthesis.choose(prior+excluded) if composing else choose(catalogue,prior+excluded)
    sample=market.validate(state,make_round(m,first['choices'],comparisons))[0]
    b=sample['budget']
    # Every monthly plan stores all eligible cash, single and pair comparisons.
    review_months=len(scope['months'])-scope['training_months']
    max_options=1+2*count+3*count*(2*count-1)
    report=max(12*MIB,3*(MIB+review_months*(max_options*320+12*count*512)))
    budget=dict(b,executions=12*count,stress_executions=6*count,prop_executions=count*b['prop_executions'],
        reserved_bytes=count*(b['reserved_bytes']-b['preparation_bytes'])+b['preparation_bytes']+report,
        report_bytes=report,calls=count if transfer else 0,
        work={f'round_{i+1}':b['prop_executions'] for i in range(count)})
    check_space(state.runs.root,budget['reserved_bytes'])
    night=dict(version=m.version,scope=scope,catalogue=catalogue,prior=prior,comparisons=comparisons,
        rounds=count,transfer=transfer,branches=list(budget['work']),terms=sample['night']['terms'],
        first=None if transfer else first,initial_context=context(catalogue,prior) if transfer else None,
        costs=sample['night']['branches'][0]['costs'],
        limitations='Previously used development history. Continuous strategy state. No clean OOS, '
                    'shared-account qualification or production approval.')
    if registry:
        night['registry']=registry
    if composing:
        night['synthesis']=program_synthesis.POLICY
    result=dict(engine=engine,plan=sample['plan'],budget=budget,mandate=m.model_dump(mode='json'),night=night)
    result['experiment_sha256']=digest(result)
    result['preview_sha256']=digest(result)
    return result,d,None,None
