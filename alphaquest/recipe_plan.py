"""Translate one checked, development-only study into a bounded local proposal."""
from typing import Literal
from pydantic import Field, field_validator

from . import event_evidence, event_plan
from .optimization_cache import digest
from .planner_contract import Closed
from .research import ResearchConflict
from .session_limits import MIB, check_space
from .strategies import opening_recipe as adapter


class Recipe(Closed):
    version: Literal['recipe-is-v1']
    dataset_id: str = Field(min_length=1,max_length=128)
    study_id: str = Field(pattern=r'^[a-f0-9]{32}$')
    purpose: str = Field(min_length=1,max_length=240,pattern=r'\S')
    submission: Literal['inherited','by_0910']
    stop_ticks: int = Field(ge=1,le=4)
    target_ticks: Literal[0,4,8,12]
    sizing: Literal['one_mnq','percentage_risk']
    repair: bool
    duration_seconds: int = Field(ge=1,le=43200)
    reserve_seconds: int = Field(ge=5,le=3600)
    worker_memory_mib: int = Field(ge=512,le=4096)
    storage_mib: int = Field(ge=16,le=512)

    @field_validator('target_ticks',mode='before')
    @classmethod
    def whole_ticks(cls,value):
        if type(value) is not int:
            raise ValueError('Expected integer ticks.')
        return value


def propose(m, study, projection):
    if projection['action'] != 'review_only' or study['endpoint'] != '09:25':
        reason = 'Requires an advancing study measured through 09:25.'
        return None, [dict(revision=1, outcome='abstain', reason=reason)]
    values = dict(trigger=study['trigger'], latest=study['rule']['latest'] if m.submission=='inherited' else '09:10',
                  hold_minutes=study['primary'], stop_ticks=m.stop_ticks, target_ticks=m.target_ticks, contracts=1)
    definition = adapter.compile_recipe(values)
    proposals = []
    if m.sizing != 'one_mnq':
        proposals.append(dict(revision=1, outcome='rejected', sizing=m.sizing, parameters=values,
                              reason=definition['sizing'][m.sizing]['reason']))
        if not m.repair:
            return None, proposals
    proposals.append(dict(revision=len(proposals)+1, replaces=1 if proposals else None, outcome='accepted',
                          sizing='one_mnq',parameters=values,definition_sha256=definition['definition_sha256']))
    return definition, proposals


def lookup(owner, source, key, definition):
    with owner.runs.connect() as db:
        row = db.execute("""SELECT id FROM research_sessions WHERE status='complete'
            AND json_extract(payload,'$.action')='recipe'
            AND json_extract(payload,'$.study.role')=? AND json_extract(payload,'$.study.source')=?
            AND json_extract(payload,'$.experiment_sha256')=? AND json_extract(payload,'$.reuse') IS NULL
            ORDER BY created LIMIT 1""",(event_plan.ROLE,source,key)).fetchone()
    if not row:
        return None
    saved = owner.get(row[0])
    report = event_evidence.read(owner,saved)
    if (saved['recipe']['definition'] != definition or saved['usage']['verified'] != 1 or
            not report['summary'] or saved['id'] != row[0]):
        raise ResearchConflict('Generated evidence cannot be reused.')
    adapter.restore(saved['recipe']['definition'])
    return dict(id=saved['id'],seal=saved['checks']['report.json'])


def validate(state,m):
    owner = state.sessions
    dataset = state.store.get(m.dataset_id)
    event_plan.scope(state,dataset)
    if m.duration_seconds-m.reserve_seconds < 10:
        raise ValueError('Reserve ten worker seconds plus publication time.')
    check_space(state.runs.root,16*MIB)
    with owner.runs.connect() as db:
        row = db.execute('SELECT seal FROM event_studies WHERE role=? AND source=? AND session_id=?',
                         (event_plan.ROLE,dataset['sha256'],m.study_id)).fetchone()
    if not row:
        raise ResearchConflict('No eligible development study.')
    original = owner.get(m.study_id)
    if (original['id']!=m.study_id or original['status']!='complete' or original['reuse']
            or original['mandate']['dataset_id']!=m.dataset_id or original['checks']['report.json']!=row[0]
            or original['study']['role']!=event_plan.ROLE or original['study']['source']!=dataset['sha256']):
        raise ResearchConflict('Select the original sealed development study.')
    report = event_evidence.read(owner,original)
    current, _, _, _ = event_plan.validate(state,event_plan.Study(**original['mandate']))
    study = current['study']
    if study != original['study'] or current['parent'] != original['parent']:
        raise ResearchConflict('Source or study policy changed. A new measurement is required.')
    projection = event_evidence.projection(report['summary'],study)
    definition, proposals = propose(m,study,projection)
    parent = dict(id=m.study_id,seal=row[0],rule_id=study['rule_id'],projection=projection)
    recipe = dict(planner='offline-opening-v1', definition=definition, proposals=proposals,
                  proposal_count=len(proposals),parent=parent, initial_capital='50000')
    key = digest(dict(version=m.version,study=study,definition=definition,engine=current['engine'],
                      initial_capital=recipe['initial_capital']))
    reuse = None
    if definition:
        adapter.DEFINITION.validate_source(adapter.restore(definition),dataset)
        reuse = lookup(owner,study['source'],key,definition)
    total = int(bool(definition) and not reuse)
    budget = dict(executions=total, prop_executions=0, external_usd='0.00',workers=total,
                  reserved_bytes=16*MIB,report_bytes=8*MIB,worker_memory_bytes=m.worker_memory_mib*MIB,
                  max_bars=current['plan']['is_bars'],max_entries=len(study['schedule']),proposals=len(proposals))
    preview = dict(mandate=m.model_dump(),engine=current['engine'],experiment_sha256=key,recipe=recipe,
                   study=study,budget=budget,reuse=reuse,plan=dict(current['plan'],strategy_id=adapter.STRATEGY_ID))
    preview['preview_sha256'] = digest(preview)
    return preview,dataset,None,None
