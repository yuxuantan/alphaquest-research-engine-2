"""Closed synthetic mandates with either a fixed grid or a server-defined menu."""
from hashlib import sha256
from uuid import UUID
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictStr

from .backtest_requests import OptimizationRequest, ParameterRange
from .planner_contract import Planner, PRESETS, GREEN
from .planner_provider import policy, usd
from .datasets import supported_bar_columns
from .optimization import combinations, grid
from .optimization_cache import digest, engine_identity
from .research import ResearchConflict
from .research_access import source_identity
from .session_limits import capacity
from .strategies.registry import get_strategy
from . import discovery_memory, discovery_thesis
from .discovery_sources import Approval
from .planner_contract import VWAP
from . import event_plan, recipe_plan, validation_plan
from . import night_plan, market_plan

FIXTURES = {
    'b8094911f76252e4914c93aad7b573a55af544729022f709cc95f01dc26fd07e': 180,
    '0206aa1148aca314d9de4fdf66af7f9872a3b8aa4825e9195136007cf08756dc': 1080,
}
STRATEGY = 'consecutive_green_hold'


class Mandate(BaseModel):
    model_config = ConfigDict(extra='forbid')
    version: Literal['fixed-is-v1']
    purpose: StrictStr = Field(min_length=1, max_length=240, pattern=r'\S')
    grid: OptimizationRequest
    executions: StrictInt = Field(ge=1, le=6)
    duration_seconds: StrictInt = Field(ge=1, le=43200)
    reserve_seconds: StrictInt = Field(ge=5, le=3600)
    worker_memory_mib: StrictInt = Field(ge=1, le=4096)
    storage_mib: StrictInt = Field(ge=1, le=512)


class Adaptive(Mandate):
    version: Literal['adaptive-is-v1']
    planner: Planner


class Discovery(Adaptive):
    version: Literal['discovery-is-v1']
    option: Literal['V1','V2']
    references: list[Approval] = Field(min_length=1, max_length=3)
    alternatives: list[discovery_thesis.Reversal] = Field(default_factory=list, max_length=2)
    external: Literal[False] = False


def restore(session):
    if 'market_batch' in session:
        return market_plan.Batch(**session['mandate'])
    model = Discovery if 'discovery' in session else Adaptive if 'children' in session else Mandate
    return model(**session['mandate'])


class Start(BaseModel):
    model_config = ConfigDict(extra='forbid')
    request_id: UUID
    mandate: Mandate | Adaptive | Discovery | event_plan.Study | recipe_plan.Recipe | validation_plan.Validation | night_plan.Night | market_plan.Market | market_plan.Program | market_plan.Calibration | market_plan.PowerStudy | market_plan.DiagnosisStudy | market_plan.SuspensionStudy | market_plan.ResilienceStudy | market_plan.BoundaryStudy | market_plan.HorizonStudy
    preview_sha256: StrictStr = Field(pattern='^[a-f0-9]{64}$')
    confirmed_executions: StrictInt


class InternalGridStart(Start):
    mandate: market_plan.Batch


class InternalRoundStart(Start):
    mandate: market_plan.Round


class Revision(BaseModel):
    model_config = ConfigDict(extra='forbid')
    revision: StrictInt


def eligible(data, *, discovery=False):
    fixtures = {discovery_thesis.FIXTURE:300} if discovery else FIXTURES
    return (data and data.get('sha256') in fixtures and data['row_count'] == fixtures[data['sha256']]
            and data['name'].upper().startswith('SYNTHETIC') and data['symbol'] == 'MNQ'
            and data['source_timezone'] == 'America/Chicago' and supported_bar_columns(data['columns'])
            and data['instrument_settings'] == dict(tick_size='0.25', point_value='2'))


def preset(request, option):
    strategy = PRESETS[option][0]
    definition = get_strategy(strategy)
    fields = definition.description()['parameters']
    values = {f['name']: f['default'] for f in fields}
    if strategy == GREEN:
        values.update(green_bar_count=int(option[1]), contracts=1)
        axis, start = 'hold_minutes', 2
    else:
        values.update(retest_mode=int(option[1]), use_eod_flat=True, eod_flat_time=925,
                      use_vol_sizing=False, position_size=1, entry_end_time=920,
                      use_adx_decay=False, use_adx_elev=False)
        axis, start = 'target_swing_len', 4
    ranges = {name:ParameterRange(start=value,end=value,step='0' if type(value) is str else 0)
              for name,value in values.items()}
    ranges[axis] = ParameterRange(start=start,end=start+1,step=1)
    return request.model_copy(update=dict(strategy_id=strategy,parameter_ranges=ranges))


def validate(state, mandate):
    if isinstance(mandate,market_plan.Calibration):
        from .qualification_plan import calibration_preview
        return calibration_preview(state,mandate)
    if isinstance(mandate,market_plan.Program):
        from .program_plan import preview
        return preview(state,mandate)
    if isinstance(mandate,(market_plan.Market,market_plan.Batch)):
        return market_plan.validate(state,mandate)
    if isinstance(mandate, night_plan.Night):
        return night_plan.validate(state,mandate)
    if isinstance(mandate, validation_plan.Validation):
        return validation_plan.validate(state,mandate)
    if isinstance(mandate, recipe_plan.Recipe):
        return recipe_plan.validate(state,mandate)
    if isinstance(mandate, event_plan.Study):
        return event_plan.validate(state,mandate)
    request = mandate.grid
    adaptive = isinstance(mandate, Adaptive)
    discovery = isinstance(mandate, Discovery)
    menu = {}
    if adaptive:
        config = mandate.planner
        if request.strategy_id != 'planner' or request.parameter_ranges:
            raise ValueError('The planner accepts only approved menu choices.')
        if len(set(config.strategies)) != len(config.strategies) or mandate.executions not in (2,4,6):
            raise ValueError('Select distinct strategies and a cap of 2, 4 or 6 trials.')
        if discovery and (config.strategies != [VWAP] or config.max_calls != 1 or config.repairs
                          or mandate.executions != 2 or request.workers != 1):
            raise ValueError('Discovery uses one VWAP grid, one worker and one proposal without repairs.')
        planner_policy = policy(config, discovery=discovery) if discovery else policy(config)
        menu = {k:label for k,(strategy,label) in PRESETS.items() if strategy in config.strategies}
        if discovery:
            menu = {mandate.option:menu[mandate.option]}
    if ((not adaptive and request.strategy_id != STRATEGY) or request.automatic_prop or request.prepare_data or request.reuse_results
            or request.sample_split.mode != 'dates' or request.from_date is not None or request.to_date is not None
            or request.market_benchmark.contracts != 1):
        raise ValueError('Use a fixed green-bar grid with explicit dates, no preparation, reuse or prop.')
    dataset = state.store.get(request.dataset_id)
    if not eligible(dataset, discovery=discovery):
        raise ValueError('Import a reviewed SYNTHETIC MNQ minute fixture with the original instrument settings.')
    settings = request.execution_settings
    if (settings.tick_size is not None or settings.point_value is not None or settings.slippage_ticks > 10
            or any(len(v) > 16 or not v.replace('.', '', 1).isdigit()
                   for v in (settings.initial_capital, settings.commission_per_contract_per_side))):
        raise ValueError('Use plain decimal costs and the fixture instrument settings.')
    config = settings.execution_config(dataset)
    choices = {}
    for option in menu or ['fixed']:
        candidate = preset(request, option) if adaptive else request
        definition = get_strategy(candidate.strategy_id)
        axes, total = grid(definition, candidate.parameter_ranges)
        if adaptive:
            if total != 2:
                raise ValueError('Unexpected planner grid size.')
            choices[option] = dict(strategy=definition.description(),axes=axes)
        elif total > mandate.executions or axes['contracts'] != [1] or any(max(axis) > 60 for axis in axes.values()):
            raise ValueError('Grid exceeds the execution or parameter limit (one contract, axes up to 60).')
        for values in combinations(axes):
            definition.validate_source(definition.parameters(values), dataset)
    raw = sha256()
    for chunk in state.store.iter_csv(dataset['id']):
        raw.update(chunk)
    if raw.hexdigest() != dataset['sha256']:
        raise ResearchConflict('Source bytes changed.')
    plan = state.research.resolve(state.store, dataset, request.strategy_id, request.sample_split)
    # The fixtures contain only daytime bars. A civil date ending
    # at midnight would unnecessarily include the following CME session.
    window = dict(first_session=plan['is_start'], last_session=plan['is_end'])
    state.research_access.check_development(dataset, window)
    if adaptive:
        total = min(mandate.executions, len(menu)*2, mandate.planner.max_calls*2)
    budget = capacity(state.runs.root, mandate, dataset, total, snapshots=total//2 if adaptive else 1)
    identity = dict(plan=plan, strategy=definition.description(), axes=axes, engine=engine_identity(),
                    role='synthetic_development', benchmark=request.market_benchmark.model_dump(),
                    costs=settings.model_dump(), instrument=dataset['instrument_settings'],
                    source=source_identity(dataset), policy=mandate.version)
    preview = dict(experiment_sha256=digest(identity), engine=identity['engine'], plan=plan, axes=axes,
                   budget=budget, mandate=mandate.model_dump(mode='json'))
    if adaptive:
        budget['external_usd'] = usd(planner_policy['cap_nusd'])
        grant = planner_policy['grant']
        if grant and mandate.duration_seconds - mandate.reserve_seconds <= grant['timeout_seconds']:
            raise ValueError('Allow more than one Codex timeout before the report reserve.')
        preview.update(menu=menu, planner_policy=planner_policy, axes={k:v['axes'] for k,v in choices.items()},
                       experiment_sha256=digest(dict(identity, strategy=choices, axes=None, planner=planner_policy)))
    if discovery:
        preview['discovery'] = discovery_memory.preview(state, mandate, dataset, identity)
    preview['preview_sha256'] = digest(preview)
    return preview, dataset, definition, config
