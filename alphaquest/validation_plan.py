"""D19. The fixed exercise has neither live discovery nor a final-release path."""
from dataclasses import asdict
from datetime import date
from typing import Literal

from pydantic import Field

from .campaign_narrow import POLICY
from .datasets import COLUMNS
from .optimization_cache import digest, engine_identity
from .planner_contract import Closed
from .research_folds import FoldSettings, generate_folds, inventory_sessions
from .session_calendar import load_calendar
from .session_limits import check_space, MIB
from .strategies.opening_recipe import Parameters, compile_recipe
from .validation_selection import VERSION
from .workflow_criteria import policy

SOURCES = ('b21f1acd52dded0a9252447d8ae8df2fd78bb10e60826b957cd6000eb25b2a59',
           '38c605fefaafb2bad03a5ecacc6fa61afd20543887990217e0290ebaf292fc31')
SETTINGS = FoldSettings(outer_train_sessions=10,outer_test_sessions=4,inner_train_sessions=4,
                        inner_validation_sessions=4,purge_sessions=1,embargo_sessions=1,
                        minimum_inner_folds=1,minimum_outer_folds=8)


class Validation(Closed):
    version: Literal['fixed-validation-v1']
    dataset_id: str = Field(min_length=1,max_length=128)
    purpose: str = Field(min_length=1,max_length=240,pattern=r'\S')
    duration_seconds: int = Field(ge=60,le=43200)
    reserve_seconds: int = Field(ge=10,le=3600)
    worker_memory_mib: int = Field(ge=512,le=4096)
    storage_mib: int = Field(ge=32,le=512)


def eligible(d):
    return bool(d and d['sha256'] in SOURCES and d.get('csv_sha256',d['sha256'])==d['sha256']
                and d['row_count']==7040 and d['name'].upper().startswith('SYNTHETIC') and not d.get('tick_data')
                and d['symbol']=='MNQ' and d['columns']==COLUMNS and d['source_timezone']=='America/Chicago'
                and d['instrument_settings']==dict(tick_size='0.25',point_value='2'))


def validate(state,m):
    dataset=state.store.get(m.dataset_id)
    if not eligible(dataset) or m.duration_seconds-m.reserve_seconds<45:
        raise ValueError('Use a pinned synthetic bank and reserve at least 45 worker seconds.')
    check_space(state.runs.root,32*MIB)
    inventory=inventory_sessions(state.store,m.dataset_id)
    days=inventory['sessions']
    state.research_access.check_development(dataset,dict(sessions=days))
    calendar=load_calendar(symbol='MNQ')
    def complete(d):
        end=calendar.plan(date.fromisoformat(d),925).cutoff
        return inventory['counts'][d]==55 and end and end.strftime('%H:%M')=='09:25'
    if len(days)!=128 or not all(map(complete,days)):
        raise ValueError('Incomplete synthetic session coverage.')
    # The shared generator advances by four days. Retain only disjoint 16-day blocks.
    folds=generate_folds(days,SETTINGS)[::4]
    family=[compile_recipe(asdict(Parameters(stop_ticks=i))) for i in (1,2,3)]
    terms=dict(version=m.version,selector=VERSION,recipe_family=family,mutations='stop_ticks only',
               benchmark='one tick stop, identical costs and dates',maximum_selected=1,
               settings=SETTINGS.model_dump(),stride=4,folds=folds,calendar=calendar.metadata(),
               role='operator_evaluation_only',capital='50000',commission='0.5',slippage_ticks=[0,1],
               controls='Four random sign paths, positive, isolated peak, cost, small sample. Block future inputs.',
               regime='Opening width <=8 ticks through 09:00. Diagnostic only. No calibration or auxiliary inputs.',
               training='Both inner segments require four trades, positive net and stress, tested-grid plateau.',
               abstention='Cash if no eligible member. Missing sample is inconclusive. Keep the fixed reference.',
               scope='Synthetic fixed-family procedure only. No campaign qualification or generative validation.',
               broad_policy=policy(),narrow_policy=POLICY)
    engine=engine_identity()
    procedure=digest(dict(terms=terms,engine=engine))
    bound=digest(dict(procedure=procedure,source=dataset['sha256'],sessions=inventory['session_content_sha256']))
    budget=dict(executions=128,training=96,outer_max=32,prop_executions=0,workers=1,external_usd='0.00',
                reserved_bytes=32*MIB,report_bytes=12*MIB,worker_memory_bytes=m.worker_memory_mib*MIB)
    preview=dict(validation=terms,procedure_sha256=procedure,experiment_sha256=bound,engine=engine,
                 source=dataset['sha256'],budget=budget,mandate=m.model_dump(),reuse=None,
                 plan=dict(strategy_id='fixed_validation',is_start=days[0],is_end=days[-1],is_bars=7040))
    preview['preview_sha256']=digest(preview)
    return preview,dataset,None,None
