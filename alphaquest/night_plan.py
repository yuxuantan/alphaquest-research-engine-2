"""D21. One reviewed synthetic opening question and its competing control."""
from types import SimpleNamespace
from typing import Literal
from uuid import UUID

from pydantic import Field

from . import discovery_sources, event_plan, validation_plan
from .optimization_cache import digest, engine_identity
from .planner_contract import Closed
from .session_limits import MIB, check_space


class Night(Closed):
    version: Literal['overnight-v1']
    purpose: str = Field(min_length=1,max_length=240,pattern=r'\S')
    dataset_id: str = Field(min_length=1,max_length=128)
    rival: Literal['inside_range','below_vwap'] = 'inside_range'
    planner: Literal['offline','codex'] = 'offline'
    approval: str | None = None
    validation_id: str | None = None
    # The M7 operator selection is private, never projected into planning.
    candidate: dict | None = None
    baseline: dict | None = None
    minimum_receipts_usd: int = Field(default=2000,ge=1,le=1000000)
    duration_seconds: int = Field(default=28800,ge=90,le=28800)
    reserve_seconds: int = Field(default=15,ge=10,le=600)
    worker_memory_mib: int = Field(default=1024,ge=512,le=4096)
    storage_mib: int = Field(default=512,ge=96,le=2048)


class Design(Closed):
    stop_ticks: Literal[2,3,4]
    rationale: Literal['limit_loss','allow_retest','test_sensitivity']
    claims: list[str]


class Review(Closed):
    decision: Literal['estimate','reject','inconclusive']
    concern: Literal['small_sample','execution_loss','unstable']
    claims: list[str]


PROMPTS = dict(
    design='Design one new synthetic opening continuation recipe after the paired study. '
    'Entry next open, one MNQ, five minute hold, no target. Choose the protective offset in ticks '
    'below the completed signal low. One tick is the existing baseline. Cite every fact ID in order.',
    review='Critique the generated development trades. Cite every fact ID in order. '
    'If trades are missing choose inconclusive. If net USD is nonpositive reject. '
    'Otherwise choose estimate to measure possible account economics. Flag the strongest concern. '
    'This is development only. No profitability or readiness claims.')


def grant():
    from . import planner_codex
    base=planner_codex.grant()
    if base:
        return dict(base,transfer='opening-development-v1',max_calls=2,
                    prompts=PROMPTS,schemas=[Design.model_json_schema(),Review.model_json_schema()])


def request_for(state):
    return SimpleNamespace(app=SimpleNamespace(state=state))


def common(m):
    return dict(purpose=m.purpose,duration_seconds=m.duration_seconds,reserve_seconds=m.reserve_seconds,
                storage_mib=64,worker_memory_mib=m.worker_memory_mib)


def study(m,trigger):
    return event_plan.Study(**common(m),dataset_id=m.dataset_id,version='event-study-is-v1',
        trigger=trigger,clock='America/Chicago',latest='09:15',primary=5,benchmark='paired',
        endpoint='09:25',commission='0.50',slippage_ticks=0)


def validation(m):
    return validation_plan.Validation(**common(m),dataset_id=m.validation_id,version='fixed-validation-v1')


def terms(m,kind):
    if kind=='contribution':
        policy=dict(kind='fixed_contracts',contracts=4,maximum_contracts=40)
        return dict(selections=[m.baseline,m.candidate],contribution=True,placements=['shared'],
            maximum_accounts=1,monthly_cap='100',profile_id='apex-50k-eod',evaluation_price='80',
            activation_fee='20',commission_per_mnq_side='0.50',evaluation_policy=policy,
            funded_policy=policy,is_start='2025-07-01',oos_end='2025-08-29')
    handling=dict(account_limit_action='skip')
    cfg=dict(profile_id='apex-50k-eod',workers=1,simulations=16,seed=42,start_date='2026-01-05',
        block_weekdays=5,funded_horizon_calendar_days=30,commission_per_mnq_side='0.50',
        receipt_delay_calendar_days=2,evaluation_price='49',activation_fee='129',
        evaluation_minimum_micros=3,evaluation_maximum_micros=3,funded_minimum_micros=3,
        funded_maximum_micros=3,evaluation_trade_handling=handling,funded_trade_handling=handling)
    if kind=='qualified':
        cfg.update(selections=[m.candidate],automatic=True)
    return cfg


def campaign(state,m,kind):
    from . import economic_api, prop_portfolio, prop_sim
    request=request_for(state)
    config=dict(terms(m,kind),request_id=UUID(int=1))
    if kind=='qualified':
        body=prop_sim.Configuration.model_validate(config)
    else:
        body=prop_portfolio.PortfolioRequest.model_validate(config)
    for item in body.selections:
        economic_api.pilot(state,item.workflow_id.hex)
    if kind=='qualified':
        info,_=prop_sim.check(request,body)
        phases={k:economic_api.phase_work(v,True) for k,v in info['phases'].items()}
        return dict(sources=[info['source']],units=sum(p['maximum_work'] for p in phases.values()),
                    work={k:v['units'] for k,v in phases.items()},access=phases['funded']['access'])
    info=prop_portfolio.metadata(request,body)
    return dict(sources=info['sources'],units=info['allocation_count']+15,windows=info['windows'])


def validate(state,m):
    requested=m.planner=='codex'
    transfer=grant() if requested else None
    if (requested and (not transfer or digest(transfer)!=m.approval)) or (not requested and m.approval):
        raise ValueError('Explicit approval for the current Codex transfer is required.')
    if m.baseline is not None and m.candidate is None:
        raise ValueError('A baseline needs an independently qualified addition.')
    floor=60+120*requested+60*bool(m.validation_id)+120*bool(m.candidate)+30*bool(m.baseline)
    if m.duration_seconds-m.reserve_seconds<floor:
        raise ValueError(f'Allow at least {floor} seconds plus the report reserve.')
    dataset=state.store.get(m.dataset_id)
    branches=[]
    for trigger in ('continuation',m.rival):
        checked=event_plan.validate(state,study(m,trigger))[0]
        branches.append(dict(trigger=trigger,rule=checked['study']['rule'],experiment=checked['experiment_sha256'],
            scope=checked['study']['source'],prior=checked['reuse'],costs=checked['study']['costs'],
            thesis='Demand persists after the break.' if trigger=='continuation' else 'Failed demand traps buyers.',
            contrary='The break can reverse.' if trigger=='continuation' else 'The original break may resume.'))
    bank=validation_plan.validate(state,validation(m))[0] if m.validation_id else None
    assessments={}
    for kind,selection in [('qualified',m.candidate),('contribution',m.baseline)]:
        if selection is not None:
            assessments[kind]=campaign(state,m,kind)
    # One fixed size. Two IS path sets, Apex renewal and Funded precision draws.
    limits=dict(generated=16+16+16+100,**{k:v['units'] for k,v in assessments.items()})
    required=96+32*bool(bank)+256*bool(m.candidate)+32*bool(m.baseline)
    if required>m.storage_mib:
        raise ValueError(f'Reserve at least {required} MiB for this plan.')
    check_space(state.runs.root,required*MIB)
    budget=dict(workers=1,executions=2+(128 if bank else 0),studies=2,recipes_per_trigger=1,
        reserved_bytes=required*MIB,worker_memory_bytes=m.worker_memory_mib*MIB,report_bytes=2*MIB,
        external_usd='0.00',calls=2 if requested else 0,work=limits,prop_executions=sum(limits.values()))
    sources=discovery_sources.resolve([discovery_sources.Approval(locator=item['locator'],sha256=item['sha256'])
                                      for item in discovery_sources.library() if item['original']])
    night=dict(branches=branches,references=sources,assessment=assessments,validation=bank and bank['experiment_sha256'],
        validation_policy=bank and bank['validation'],study_policy=checked['study']['policy'],
        sessions=checked['study']['schedule'],method='Opening range through 09:00 Chicago, 5 minute primary. '
        'Next open, signal extreme plus adverse offset, no target, one MNQ. Offline one tick. '
        'One signed-in choice of two to four ticks. Keep the one-tick fallback if unavailable.',
        transfer=transfer,terms={k:terms(m,k) for k in limits},version='overnight-v1',
        policy='Study both triggers first. One recipe per advancing trigger. Retain only positive traded development leads. '
               'Reuse exact sealed evidence. Never tune from validation, qualification or economics.',
        limitations='Synthetic OHLC only. Separate fixed validation and operator-selected campaign. '
                    'No real-world edge, untouched OOS, live approval or outbound reporting.')
    preview=dict(mandate=m.model_dump(),night=night,budget=budget,engine=engine_identity(),
                 plan=dict(checked['plan'],strategy_id='overnight'))
    preview['preview_sha256']=digest(preview)
    return preview,dataset,None,None
