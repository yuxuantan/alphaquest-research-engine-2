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


MONTH = r'^\d{4}-(0[1-9]|1[0-2])$'
MAX_MONTHS = 120
MAX_ROWS = 4_000_000
MAX_BYTES = 384*MIB


class Market(Closed):
    version: Literal['market-development-v1','market-discovery-v1']
    dataset_id: str = Field(min_length=1,max_length=128)
    purpose: str = Field(min_length=1,max_length=240,pattern=r'\S')
    first_month: str = Field(pattern=MONTH)
    last_month: str | None = Field(default=None,pattern=MONTH)
    training_end_month: str | None = Field(default=None,pattern=MONTH)
    development_only: bool
    minimum_receipts_usd: int = Field(ge=1,le=1000000)
    duration_seconds: int = Field(default=3600,ge=300,le=28800)
    reserve_seconds: int = Field(default=30,ge=15,le=120)

    @model_validator(mode='after')
    def validate_window(self):
        if (self.last_month is None) != (self.training_end_month is None):
            raise ValueError('Specify both the training cutoff and final development month.')
        if self.last_month:
            count=month_number(self.last_month)-month_number(self.first_month)+1
            early=month_number(self.training_end_month)-month_number(self.first_month)+1
            if not 6<=count<=MAX_MONTHS or not 4<=early<=count-2:
                raise ValueError('Choose 6–120 months including at least four training and two review months.')
        return self


class Calibration(Closed):
    version: Literal['research-calibration-v1']
    purpose: str = Field(min_length=1,max_length=240,pattern=r'\S')
    repeats: Literal[1, 5, 19, 99]
    duration_seconds: int = Field(default=3600,ge=300,le=28800)
    reserve_seconds: Literal[30] = 30
    observe_seconds: Literal[0] = 0
    planner: Literal['offline'] = 'offline'


class PowerStudy(Calibration):
    version: Literal['research-power-v1']
    repeats: Literal[1, 99]

    @model_validator(mode='before')
    @classmethod
    def strict_count(cls, values):
        if isinstance(values,dict) and type(values.get('repeats')) is not int:
            raise ValueError('Power study repeats must be an integer.')
        return values


class DiagnosisStudy(PowerStudy):
    version: Literal['research-diagnosis-v1']


class SuspensionStudy(PowerStudy):
    version: Literal['research-suspension-v1']


class ResilienceStudy(PowerStudy):
    version: Literal['research-resilience-v1']
    experiment: Literal['discovery','recovery']


class BoundaryStudy(ResilienceStudy):
    version: Literal['research-boundaries-v1']
    stage: Literal['study','confirmation']


class HorizonStudy(BoundaryStudy):
    version: Literal['research-horizon-v1']


class Program(Market):
    version: Literal['research-program-v1']
    discovery: Literal['catalogue','compose','nested','qualified'] = 'catalogue'
    null_runs: Literal[19,99,999] | None = None
    controls: Literal['all','reflection','blocks','timing','direction','exit','matched'] | None = None
    reservation_id: str | None = Field(default=None,pattern=r'^[0-9a-f]{32}$')
    rounds: int = Field(ge=1,le=10,strict=True)
    drawdown_limit_usd: int = Field(ge=1,le=1000000)
    planner: Literal['offline','codex'] = 'offline'
    approval: str | None = None
    observe_seconds: Literal[0,30,28800] = 0
    walk_forward: Literal['expanding','rolling'] = 'expanding'


    @model_validator(mode='after')
    def full_catalogue(self):
        if self.discovery=='qualified':
            if (not self.controls or not self.null_runs or self.planner!='offline' or self.approval is not None
                    or self.observe_seconds or self.rounds!=2):
                raise ValueError('Qualified searches require two offline rounds and a fixed control budget.')
            if self.reservation_id and (self.null_runs!=999 or self.controls!='all'):
                raise ValueError('Only full qualification can bind a final reservation.')
            return self
        if self.null_runs==999 or self.controls is not None:
            raise ValueError('Control selection and 999 paths require qualified discovery.')
        if self.discovery=='nested':
            if not self.null_runs or self.planner!='offline' or self.approval or self.observe_seconds or self.rounds>4:
                raise ValueError('Nested discovery requires a fixed offline null budget and 1–4 rounds.')
        elif self.null_runs is not None or self.reservation_id is not None:
            raise ValueError('Only nested discovery accepts a null budget or final reservation.')
        if self.discovery=='compose' and (self.planner!='offline' or self.rounds>4):
            raise ValueError('Sequence discovery supports one to four offline rounds.')
        if 4 < self.rounds < 10:
            raise ValueError("Choose one through four rounds or the complete catalogue.")
        if self.rounds == 10 and (self.planner != 'offline' or self.duration_seconds != 28800
                                  or self.observe_seconds != 28800):
            raise ValueError('The complete catalogue needs an offline eight-hour run and observation.')
        return self


class Round(Market):
    """Only the controller can bind this mandate."""
    version: Literal['program-round-v1']
    discovery: Literal['catalogue','compose'] = 'catalogue'
    choices: dict[str,int]
    comparisons: int = Field(ge=1)
    walk_forward: Literal['expanding','rolling'] = 'expanding'


class DevelopmentGrid(OptimizationRequest):
    # Internal request only. There is no outside sample in a development extract.
    sample_split: None = None


class Batch(Closed):
    version: Literal['market-grid-v1']
    purpose: str
    parent: Market | Round
    stage: str = Field(pattern='^(vwap|momentum|orb|pivot|reclaim|breakout|rejection)(_stress)?$')
    design: int | None = Field(default=None,ge=0,lt=1_000_000)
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
        and supported_bar_columns(d['columns']) and 60<=d['row_count']<=MAX_ROWS
        and 0<d['bytes']<=MAX_BYTES and d.get('csv_sha256',d['sha256'])==d['sha256']
        and d['instrument_settings']==dict(tick_size='0.25',point_value='20' if d['symbol']=='NQ' else '2'))


def month_number(month):
    day=date.fromisoformat(month+'-01')
    return 12*day.year+day.month-1


def months(first,last=None):
    start=month_number(first)
    end=month_number(last) if last else start+5
    return [f'{i//12:04d}-{i%12+1:02d}' for i in range(start,end+1)]


def training_count(m):
    return month_number(m.training_end_month)-month_number(m.first_month)+1 if m.training_end_month else 4


def source(state,m):
    d, scope, _ = source_inventory(state, m)
    return d, scope


def source_inventory(state,m):
    d=state.store.get(m.dataset_id)
    if not m.development_only or not eligible(d):
        raise ValueError('Confirm the entire isolated NQ or MNQ bar extract for development only.')
    window=coverage(d)
    expected=months(m.first_month,m.last_month)
    first,last=window['first_session'][:7],window['last_session'][:7]
    if not m.last_month and (first,last)!=(expected[0],expected[-1]):
        raise ValueError('Supply only the declared six Chicago session months or specify both window boundaries.')
    if not first<=expected[0]<=expected[-1]<=last:
        raise ValueError('Choose months within the saved development file.')
    # Even an explicit subwindow requires a development-only source. Never admit
    # a mixed IS/OOS library on the strength of a client-supplied date range.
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
    all_days=inv['sessions']
    days=[day for day in all_days if expected[0]<=day[:7]<=expected[-1]]
    if (all_days[0]!=window['first_session'] or all_days[-1]!=window['last_session']
            or len(days)<60 or sorted({day[:7] for day in days})!=expected
            or any(sum(day[:7]==month and (int(day[-2:])>15)==late for day in days)<3
                   for month in expected for late in (False,True))):
        raise ValueError('Require observations in every half month and at least 60 sessions.')
    train=training_count(m)
    return d,dict(sha256=d['sha256'],symbol=d['symbol'],timezone=d['source_timezone'],
        training_months=train,training_end_month=expected[train-1],
        walk_forward=getattr(m,'walk_forward','expanding'),
        selected_bars=sum(inv['counts'][day] for day in days),subset=len(days)!=len(all_days),
        start_utc=inv['bounds'][days[0]]['first_utc'],end_utc=inv['bounds'][days[-1]]['last_utc'],
        instrument=d['instrument_settings'],inventory_sha256=digest(inv),sessions=days,months=expected,
        label='synthetic' if d['name'].upper().startswith('SYNTHETIC') else 'operator development extract'),inv


def shared_replay(d):
    # Beyond the original pilot size a private bar stream per trial can
    # exhaust the 128 MiB output quota before the first trade. Use the
    # existing verified optimization replay and bounded feature preparation.
    return d['row_count']>300_000 or d['bytes']>64*MIB


def batch(m,stage,d,design=None):
    family=stage.removesuffix('_stress')
    if isinstance(m,Round):
        from .program_plan import design_for
        if design is None or design!=m.choices.get(family):
            raise ResearchConflict('Unapproved program grid.')
        f=design_for(m,family,design)
    elif m.version==market_discovery.VERSION:
        if design is None or not 0<=design<market_discovery.ROUNDS or family not in market_discovery.FAMILIES:
            raise ResearchConflict('Missing generated design.')
        f=market_discovery.designs()[family][design]
    else:
        if design is not None or family not in FAMILIES:
            raise ResearchConflict('Unexpected design on fixed market grid.')
        f=FAMILIES[family]
    definition=get_strategy(f['strategy'],development_grid=True)
    values={field['name']:field['default'] for field in definition.description()['parameters']}
    values.update(f['overrides'])
    ranges={k:ParameterRange(start=v,end=v,step='0' if isinstance(v,str) else 0) for k,v in values.items()}
    a,mid,b=f['values']
    step=str(Decimal(mid)-Decimal(a)) if isinstance(a,str) else mid-a
    ranges[f['axis']]=ParameterRange(start=a,end=b,step=step)
    request=DevelopmentGrid(dataset_id=d['id'],strategy_id=f['strategy'],method='exhaustive',
        parameter_ranges=ranges,workers=min(2,CAPACITY),reuse_results=False,prepare_data=shared_replay(d),automatic_prop=False,
        execution_settings=dict(initial_capital='50000',slippage_ticks=2 if stage.endswith('_stress') else 1,
            commission_per_contract_per_side='2.50' if d['symbol']=='NQ' else '0.50'))
    return Batch(version='market-grid-v1',parent=m,purpose=m.purpose+' · '+stage,stage=stage,design=design,
                 grid=request,duration_seconds=m.duration_seconds,reserve_seconds=m.reserve_seconds)


def axes_for(b,d):
    definition=get_strategy(b.grid.strategy_id,development_grid=True)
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
    plan=dict(strategy_id='market_research',is_start=days[0],is_end=days[-1],is_bars=scope['selected_bars'],
              oos_start=None,oos_end=None,source_sha256=d['sha256'],role='development_only')
    count=3 if child else 12
    # Account for per-session evidence and sign blocks in the sealed parent.
    report_bytes=(2 if child else max(2,len(scope['months'])//6+1))*MIB
    required=count*128*MIB + d['bytes']*(1 if child else 4) + (0 if child else 512*MIB) + report_bytes
    # One grid is live at a time. Include space for its replay and a cache
    # copy, with the existing feature budget and a chunk margin per copy.
    scratch=2*(d['bytes']+320*scope['selected_bars']+520*MIB) if shared_replay(d) else 0
    budget=dict(workers=min(2,CAPACITY),executions=count,reserved_bytes=required+scratch,
        preparation_bytes=scratch,trial_write_bytes=128*MIB,
        worker_memory_bytes=1536*MIB,report_bytes=report_bytes,external_usd='0.00',calls=0,prop_executions=0)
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
        train=scope['training_months']
        policy=dict(POLICY,early_blocks=2*train,late_blocks=2*(len(scope['months'])-train))
        families=FAMILIES
        memory=None
        if isinstance(m,Round):
            from .program_plan import round_rules
            families,memory=round_rules(m,compile_rule)
            policy=dict(policy,rounds=m.comparisons,early_blocks=4*train,
                        comparison='Two of the first center versus one of each. Independent legs only.',
                        admission=POLICY['admission']+' '+memory['adjustment'])
        elif m.version==market_discovery.VERSION:
            families,memory=market_discovery.propose(state.sessions,scope,engine,compile_rule)
            policy=dict(policy,rounds=market_discovery.ROUNDS,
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
