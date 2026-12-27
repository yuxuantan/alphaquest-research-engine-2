"""Closed M1 mandate. Only the measured public synthetic fixtures are admissible."""
from hashlib import sha256
from uuid import UUID
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictStr

from .backtest_requests import OptimizationRequest
from .datasets import supported_bar_columns
from .optimization import combinations, grid
from .optimization_cache import digest, engine_identity
from .research import ResearchConflict, dates_for
from .research_access import coverage, source_identity
from .session_limits import capacity
from .strategies.registry import get_strategy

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


class Start(BaseModel):
    model_config = ConfigDict(extra='forbid')
    request_id: UUID
    mandate: Mandate
    preview_sha256: StrictStr = Field(pattern='^[a-f0-9]{64}$')
    confirmed_executions: StrictInt


class Revision(BaseModel):
    model_config = ConfigDict(extra='forbid')
    revision: StrictInt


def eligible(data):
    return (data and data.get('sha256') in FIXTURES and data['row_count'] == FIXTURES[data['sha256']]
            and data['name'].upper().startswith('SYNTHETIC') and data['symbol'] == 'MNQ'
            and data['source_timezone'] == 'America/Chicago' and supported_bar_columns(data['columns'])
            and data['instrument_settings'] == dict(tick_size='0.25', point_value='2'))


def validate(state, mandate, *, check_capacity=True):
    request = mandate.grid
    if (request.strategy_id != STRATEGY or request.automatic_prop or request.prepare_data or request.reuse_results
            or request.sample_split.mode != 'dates' or request.from_date is not None or request.to_date is not None
            or request.market_benchmark.contracts != 1):
        raise ValueError('Use a fixed green-bar grid with explicit dates, no preparation, reuse or prop.')
    dataset = state.store.get(request.dataset_id)
    if not eligible(dataset):
        raise ValueError('Import a reviewed SYNTHETIC MNQ minute fixture with the original instrument settings.')
    settings = request.execution_settings
    if (settings.tick_size is not None or settings.point_value is not None or settings.slippage_ticks > 10
            or any(len(v) > 16 or not v.replace('.', '', 1).isdigit()
                   for v in (settings.initial_capital, settings.commission_per_contract_per_side))):
        raise ValueError('Use plain decimal costs and the fixture instrument settings.')
    config = settings.execution_config(dataset)
    definition = get_strategy(STRATEGY)
    axes, total = grid(definition, request.parameter_ranges)
    if total > mandate.executions or axes['contracts'] != [1] or any(max(axis) > 60 for axis in axes.values()):
        raise ValueError('Grid exceeds the execution or parameter limit (one contract, axes up to 60).')
    for values in combinations(axes):
        definition.validate_source(definition.parameters(values), dataset)
    raw = sha256()
    for chunk in state.store.iter_csv(dataset['id']):
        raw.update(chunk)
    if raw.hexdigest() != dataset['sha256']:
        raise ResearchConflict('Source bytes changed.')
    plan = state.research.resolve(state.store, dataset, STRATEGY, request.sample_split)
    window = coverage(dataset, dates_for(plan))
    # The fixture contains only morning session bars. A civil date ending
    # at midnight would unnecessarily include the following CME session.
    window.update(first_session=plan['is_start'], last_session=plan['is_end'])
    state.research_access.check_development(dataset, window)
    budget = capacity(state.runs.root, mandate, dataset, total, check_space_now=check_capacity)
    identity = dict(plan=plan, strategy=definition.description(), axes=axes, engine=engine_identity(),
                    role='synthetic_development', benchmark=request.market_benchmark.model_dump(),
                    costs=settings.model_dump(), instrument=dataset['instrument_settings'],
                    source=source_identity(dataset), policy=mandate.version)
    preview = dict(experiment_sha256=digest(identity), engine=identity['engine'], plan=plan, axes=axes,
                   budget=budget, mandate=mandate.model_dump(mode='json'))
    preview['preview_sha256'] = digest(preview)
    return preview, dataset, definition, config
