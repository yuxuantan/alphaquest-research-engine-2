"""Admit only original, sealed development runs to the saved IS catalogue."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID, uuid5

from . import event_plan, recipe_plan, session_evidence
from .optimization_cache import digest
from .research import ResearchConflict
from .strategies import saved_opening, opening_recipe


def closed(state, sid):
    if not state.sessions.enabled:
        raise ResearchConflict('Research is disabled in this root.')
    session = state.sessions.get(sid)
    if session['status'] != 'complete':
        raise ResearchConflict('Close development before independent assessment.')
    return session, session_evidence.read(state.sessions, session)


def generated(state, sid, *, publish=False):
    session, report = closed(state, sid)
    if session.get('action') != 'recipe' or session.get('reuse') or session['usage']['verified'] != 1:
        raise ValueError('Select an original verified generated backtest with declared scaling.')
    current, dataset, _, _ = recipe_plan.validate(state, recipe_plan.Recipe(**session['mandate']))
    if any(current[k] != session[k] for k in ('engine','experiment_sha256','recipe','study','plan')):
        raise ResearchConflict('Generated source or implementation changed. Run a new study.')
    rule = session['recipe']['definition']
    parameters = opening_recipe.restore(rule)
    support = saved_opening.SIZING_SUPPORT.require(parameters, 'fixed_contracts')
    days = event_plan.scope(state, dataset)
    path = state.sessions.root / sid

    def original(name):
        raw = (path / name).read_bytes()
        if sha256(raw).hexdigest() != report['files'][name]['sha256']:
            raise ResearchConflict('Generated evidence changed.')
        return raw

    manifest = json.loads(original('native.json'))
    metadata = manifest['run_metadata']
    if (metadata['strategy'] != rule['strategy'] or metadata['definition_sha256'] != rule['definition_sha256']
            or metadata['research']['days'] != days or manifest['reconciliation']['observed_bar_count'] != session['plan']['is_bars']
            or not manifest['execution_decisions'] or not manifest['intratrade_risk']):
        raise ResearchConflict('Incomplete native evidence or mismatched development dates.')
    plan = dict(is_start=days[0], is_end=days[-1], oos_start=None, oos_end=None,
                strategy_id=saved_opening.STRATEGY_ID,source_sha256=dataset['sha256'])
    proof = dict(session_id=sid, report_sha256=session['checks']['report.json'], engine=session['engine'],
                 original_strategy=metadata['strategy'], study=session['recipe']['parent'], sizing=support)
    metadata.update(strategy=saved_opening.DEFINITION.provenance(parameters), generated=proof,
                    selection=dict(from_date=days[0],to_date=days[-1],row_count=session['plan']['is_bars'],
                                   first_source_bar_number=1,last_source_bar_number=session['plan']['is_bars']),
                    dataset={k:dataset[k] for k in ('id','sha256','symbol','name','source_timezone','instrument_settings','row_count')})
    metadata['research'].update(phase='is', plan=plan, prior_oos_attempts=0)
    manifest['capabilities']=dict(native_replay=False,controlled_oos=False)
    manifest['artifacts']['report'] = 'report.json'
    rid = uuid5(UUID(sid),digest(manifest)).hex
    files = {name:original(name) for name in manifest['artifacts'].values() if name != 'report.json'}
    files['report.json'] = json.dumps(manifest,indent=2).encode()
    runs = state.runs
    with state.prop_analyses.lock:
        if publish and not runs.get(rid):
            with TemporaryDirectory(dir=runs.root) as tmp:
                staged = Path(tmp)/'source'
                staged.mkdir()
                for name, raw in files.items():
                    (staged/name).write_bytes(raw)
                runs.complete(rid, staged, manifest)
        from .prop.adapter import source_record
        if source_record(runs,rid) != dict(manifest,id=rid) or any(
                not (runs.root/rid/name).is_file() or (runs.root/rid/name).read_bytes()!=raw
                for name,raw in files.items()):
            raise ResearchConflict('Saved development source changed.')
    return dict(source_backtest_id=rid,plan=plan,proof=proof,parameters=rule['strategy']['parameters'],
                strategy_id=rule['strategy']['id'],dataset=metadata['dataset'],sizing_support=support,
                qualification='Exploratory IS only. No campaign, OOS or forward authorization.',
                statistical_evidence=dict(development=proof['study']['projection'],native=manifest['summary'],
                                          limitation='Reuses the development sample. No independent validation.'))
