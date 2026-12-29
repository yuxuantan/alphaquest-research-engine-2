"""D22. Freeze a bounded development extract and a complete two-family search."""
from datetime import date
from decimal import Decimal
from hashlib import sha256
from typing import Literal

from pydantic import Field, model_validator

from . import night_plan, market_discovery
from .backtest_requests import OptimizationRequest, ParameterRange
from .datasets import supported_bar_columns
from .optimization import combinations, grid
from .optimization_cache import digest, engine_identity
from .planner_contract import Closed
from .prop.parallel import CAPACITY
from .research import ResearchConflict
from .research_access import coverage
from .research_folds import inventory_sessions
from .session_limits import MIB, check_space
from .strategies.registry import get_strategy


class Market(Closed):
    version: Literal['market-development-v1','market-discovery-v1']
    dataset_id: str = Field(min_length=1,max_length=128)
    purpose: str = Field(min_length=1,max_length=240,pattern=r'\S')
    first_month: str = Field(pattern=r'^\d{4}-(0[1-9]|1[0-2])$')
    development_only: bool
    minimum_receipts_usd: int = Field(ge=1,le=1000000)
    duration_seconds: int = Field(default=3600,ge=300,le=28800)
    reserve_seconds: int = Field(default=30,ge=15,le=120)


class Program(Market):
    version: Literal['research-program-v1']
    rounds: int = Field(ge=1,le=10,strict=True)
    drawdown_limit_usd: int = Field(ge=1,le=1000000)
    planner: Literal['offline','codex'] = 'offline'
    approval: str | None = None
    observe_seconds: Literal[0,30,28800] = 0


    @model_validator(mode='after')
    def full_catalogue(self):
        if 4 < self.rounds < 10:
            raise ValueError("Choose one through four rounds or the complete catalogue.")
        if self.rounds == 10 and (self.planner != 'offline' or self.duration_seconds != 28800
                                  or self.observe_seconds != 28800):
            raise ValueError('The complete catalogue needs an offline eight-hour run and observation.')
        return self


class Round(Market):
    """Only the controller can bind this mandate."""
    version: Literal['program-round-v1']
    choices: dict[str,int]
    comparisons: int = Field(ge=1)


class DevelopmentGrid(OptimizationRequest):
    # Internal request only. There is no outside sample in a development extract.
    sample_split: None = None


class Batch(Closed):
    version: Literal['market-grid-v1']
    purpose: str
    parent: Market | Round
    stage: str = Field(pattern='^(vwap|momentum|orb|pivot|reclaim)(_stress)?$')
    design: int | None = Field(default=None,ge=0,lt=market_discovery.ROUNDS)
    grid: DevelopmentGrid
    executions: Literal[3] = 3
    duration_seconds: int
    reserve_seconds: int


FAMILIES={
    'vwap':dict(strategy='vwap_pullback_adx',axis='target_swing_len',values=[3,5,7],
                overrides=dict(retest_mode=2,use_adx_elev=False,use_adx_decay=False,entry_end_time=1500,
                               plot_trade_levels=False),
                thesis='A VWAP reclaim may resume demand. Persistent declines can invalidate a reclaim.'),
    'momentum':dict(strategy='twin_continuation',axis='mo_trigger',values=['80','100','120'],
                    overrides=dict(use_breakout=False,use_momentum=True),
                    thesis='A momentum crossing may persist. Range reversals can erase the move.')}
BATCHES=('vwap','momentum','vwap_stress','momentum_stress')
MEMBERS=tuple(f'{family}_{n}' for family in FAMILIES for n in (1,2,3))
POLICY=dict(early_blocks=8,late_blocks=4,minimum_early=20,minimum_late=10,retention='0.70',
    adjusted_limit='0.10',tests=len(MEMBERS),rank='Descending early stressed net, lower daily realized drawdown, member ID.',
    admission='Positive base and stress in both periods. Positive stress outside the best early block. '
              'Both neighbors must retain 70% under stress. Six-test Holm adjustment of early block signs. '
              'No late replacement. Require resolved acquisition and receipts above or equal to the stated minimum.',
    scope='Previously accessed or unknown history. No independent validation, campaign pass or live approval.',
    comparison='One contract of each center versus two VWAP contracts. Independent legs, no account sharing.')


def eligible(d):
    return bool(d and d.get('symbol') in ('NQ','MNQ') and not d.get('tick_data')
        and supported_bar_columns(d['columns']) and 60<=d['row_count']<=300000
        and 0<d['bytes']<=64*MIB and d.get('csv_sha256',d['sha256'])==d['sha256']
        and d['instrument_settings']==dict(tick_size='0.25',point_value='20' if d['symbol']=='NQ' else '2'))


def months(first):
    day=date.fromisoformat(first+'-01')
    return [f'{day.year+(day.month-1+i)//12:04d}-{(day.month-1+i)%12+1:02d}' for i in range(6)]


def source(state,m):
    d=state.store.get(m.dataset_id)
    if not m.development_only or not eligible(d):
        raise ValueError('Confirm the entire isolated NQ or MNQ bar extract for development only.')
    window=coverage(d)
    expected=months(m.first_month)
    if [window['first_session'][:7],window['last_session'][:7]]!=[expected[0],expected[-1]]:
        raise ValueError('Supply only the declared six Chicago session months, including overnight boundaries.')
    state.research_access.check_development(d,window)
    with state.runs.connect() as db:
        if db.execute("""SELECT 1 FROM research_plans WHERE source_sha256=?
                AND json_extract(payload,'$.oos_start') IS NOT NULL""",(d['sha256'],)).fetchone():
            raise ResearchConflict('A saved split on this source precludes whole-file development.')
        if db.execute("""SELECT 1 FROM campaign_workflows
                WHERE json_extract(payload,'$.declaration.dataset.sha256')=?""",(d['sha256'],)).fetchone():
            raise ResearchConflict('Do not use a campaign history as a development extract.')
    h=sha256()
    for chunk in state.store.iter_csv(m.dataset_id):
        h.update(chunk)
    if h.hexdigest()!=d['sha256']:
        raise ResearchConflict('Development bytes changed.')
    inv=inventory_sessions(state.store,m.dataset_id,minimum_sessions=60)
    days=inv['sessions']
    if (days[0]!=window['first_session'] or days[-1]!=window['last_session']
            or sorted({day[:7] for day in days})!=expected
            or any(sum(day[:7]==month and (int(day[-2:])>15)==late for day in days)<3
                   for month in expected for late in (False,True))):
        raise ValueError('Require observations in every half month and at least 60 sessions.')
    return d,dict(sha256=d['sha256'],symbol=d['symbol'],timezone=d['source_timezone'],
        instrument=d['instrument_settings'],inventory_sha256=digest(inv),sessions=days,months=expected,
        label='synthetic' if d['name'].upper().startswith('SYNTHETIC') else 'operator development extract')


def batch(m,stage,d,design=None):
    family=stage.removesuffix('_stress')
    if isinstance(m,Round):
        from .program_plan import grammar
        if design is None or design!=m.choices.get(family):
            raise ResearchConflict('Unapproved program grid.')
        f=grammar()[family][design]
    elif m.version==market_discovery.VERSION:
        if design is None or family not in market_discovery.FAMILIES:
            raise ResearchConflict('Missing generated design.')
        f=market_discovery.designs()[family][design]
    else:
        if design is not None or family not in FAMILIES:
            raise ResearchConflict('Unexpected design on fixed market grid.')
        f=FAMILIES[family]
    definition=get_strategy(f['strategy'])
    values={field['name']:field['default'] for field in definition.description()['parameters']}
    values.update(f['overrides'])
    ranges={k:ParameterRange(start=v,end=v,step='0' if isinstance(v,str) else 0) for k,v in values.items()}
    a,mid,b=f['values']
    step=str(Decimal(mid)-Decimal(a)) if isinstance(a,str) else mid-a
    ranges[f['axis']]=ParameterRange(start=a,end=b,step=step)
    request=DevelopmentGrid(dataset_id=d['id'],strategy_id=f['strategy'],method='exhaustive',
        parameter_ranges=ranges,workers=min(2,CAPACITY),reuse_results=False,prepare_data=False,automatic_prop=False,
        execution_settings=dict(initial_capital='50000',slippage_ticks=2 if stage.endswith('_stress') else 1,
            commission_per_contract_per_side='2.50' if d['symbol']=='NQ' else '0.50'))
    return Batch(version='market-grid-v1',parent=m,purpose=m.purpose+' · '+stage,stage=stage,design=design,
                 grid=request,duration_seconds=m.duration_seconds,reserve_seconds=m.reserve_seconds)


def axes_for(b,d):
    definition=get_strategy(b.grid.strategy_id)
    axes,n=grid(definition,b.grid.parameter_ranges)
    if n!=3:
        raise ValueError('Incomplete development family.')
    for values in combinations(axes):
        p=definition.parameters(values)
        definition.validate_source(p,d)
        definition.sizing.require(p,'fixed_contracts')
    return definition,axes


def validate(state,body):
    child=isinstance(body,Batch)
    m=body.parent if child else body
    d,scope=source(state,m)
    engine=engine_identity()
    days=scope['sessions']
    plan=dict(strategy_id='market_research',is_start=days[0],is_end=days[-1],is_bars=d['row_count'],
              oos_start=None,oos_end=None,source_sha256=d['sha256'],role='development_only')
    count=3 if child else 12
    required=count*128*MIB + d['bytes']*(1 if child else 4) + (2 if child else 512)*MIB
    budget=dict(workers=min(2,CAPACITY),executions=count,reserved_bytes=required,trial_write_bytes=128*MIB,
        worker_memory_bytes=1536*MIB,report_bytes=2*MIB,external_usd='0.00',calls=0,prop_executions=0)
    result=dict(mandate=body.model_dump(mode='json'),plan=plan,budget=budget,engine=engine)
    definition=config=None
    if child:
        if batch(m,body.stage,d,body.design)!=body:
            raise ResearchConflict('Changed market grid.')
        definition,axes=axes_for(body,d)
        plan['strategy_id']=body.grid.strategy_id
        config=body.grid.execution_settings.execution_config(d)
        result.update(axes=axes,market_batch=body.stage,scope=scope)
    else:
        def compile_rule(stage,design):
            b=batch(m,stage,d,design)
            definition,axes=axes_for(b,d)
            return dict(stage=stage,definition=definition.description()['source_sha256'],
                strategy=b.grid.strategy_id,axes=axes,costs=b.grid.execution_settings.model_dump())
        families,policy=FAMILIES,POLICY
        memory=None
        if isinstance(m,Round):
            from .program_plan import round_rules
            families,memory=round_rules(m,compile_rule)
            policy=dict(POLICY,rounds=m.comparisons,early_blocks=16,
                        comparison='Two of the first center versus one of each. Independent legs only.',
                        admission=POLICY['admission']+' '+memory['adjustment'])
        elif m.version==market_discovery.VERSION:
            families,memory=market_discovery.propose(state.sessions,scope,engine,compile_rule)
            policy=dict(POLICY,rounds=market_discovery.ROUNDS,
                        admission=POLICY['admission']+' '+memory['adjustment'])
        branches=[compile_rule(family+suffix,f['design'] if memory else None)
                  for suffix in ('','_stress') for family,f in families.items()]
        work={family+'_'+str(i):148 for family in families for i in (1,2,3)}
        budget.update(work=work,prop_executions=sum(work.values()),stress_executions=len(work))
        result['night']=dict(version=m.version,scope=scope,branches=branches,families=families,policy=policy,
            terms=night_plan.terms(m,'generated'),limitations=POLICY['scope'])
        if memory:
            result['night']['memory']=memory
            if memory['exhausted']:
                budget.update(executions=0,reserved_bytes=0,workers=0)
    check_space(state.runs.root,budget['reserved_bytes'])
    result['experiment_sha256']=digest(result)
    result['preview_sha256']=digest(result)
    return result,d,definition,config
