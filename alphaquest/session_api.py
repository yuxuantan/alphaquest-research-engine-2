"""Local, opt-in fixed research sessions."""
from hashlib import sha256
import json
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request, Response

from . import session_evidence as evidence, program_registry, program_final, qualification_advisor, research_handoff
from .session_errors import checked
from . import economic_api, night_plan, night_schedule, market_plan
from .session_plan import Adaptive, Discovery, Mandate, Revision, Start, eligible, validate
from . import discovery_sources, discovery_planner, event_plan, event_evidence, recipe_plan, validation_plan
from .planner_provider import discovery_grant
from .planner_contract import replay
from .planner_codex import grant as codex_grant
from .optimization_cache import digest

router = APIRouter(prefix='/api/research-sessions')


@router.get('/campaign-review/{wid}/{kind}')
def campaign_review(request: Request,wid: UUID,kind: Literal['development','assessment']):
    from . import validation_campaign
    reader = validation_campaign.development if kind=='development' else validation_campaign.assessment
    return checked(reader,request,wid.hex)


router.include_router(economic_api.router)
router.include_router(night_schedule.router)


@router.get('/night-options')
def night_options(request: Request):
    if not request.app.state.sessions.enabled:
        raise HTTPException(409,'Overnight research disabled.')
    grant=night_plan.grant()
    return dict(candidates=checked(economic_api.campaign_options,request),
                grant=grant,approval=digest(grant) if grant else None)


@router.get('/settings')
def settings(request: Request):
    state = request.app.state
    enabled = state.sessions.enabled
    grant = codex_grant() if enabled else None
    from .program_plan import grant as program_grant, SYNTHETIC
    program=program_grant() if grant else None
    rival_grant = discovery_grant() if grant else None
    return dict(enabled=enabled, codex_approval=digest(grant) if grant else None,
                program_approval=digest(program) if program else None,
                market=[dict(id=d['id'],name=d['name'],symbol=d['symbol'],bars=d['row_count'],
                             synthetic_program=d['sha256']==SYNTHETIC and d['symbol']=='MNQ' and d['source_timezone']=='America/Chicago',
                             first=market_plan.coverage(d)['first_session'][:7],
                             last=market_plan.coverage(d)['last_session'][:7])
                        for d in state.store.list() if market_plan.eligible(d)] if enabled else [],
                banks=[dict(id=d['id'],name=d['name']) for d in state.store.list()
                       if validation_plan.eligible(d)] if enabled else [],
                studies=[dict(id=d['id'],name=d['name'],bars=d['row_count'],dates=event_plan.dates(d))
                         for d in state.store.list() if event_plan.eligible(d)] if enabled else [],
                discovery=dict(external=False, references=discovery_sources.library(),
                    approval=digest(rival_grant) if rival_grant else None,
                    datasets=[dict(id=d['id'], name=d['name'], bars=d['row_count'])
                              for d in state.store.list() if eligible(d, discovery=True)] if enabled else []),
                datasets=[dict(id=d['id'], name=d['name'], bars=d['row_count'])
                for d in state.store.list() if eligible(d)] if enabled else [])


@router.post('/preview')
def preview(request: Request, body: Mandate | Adaptive | Discovery | event_plan.Study | recipe_plan.Recipe | validation_plan.Validation | night_plan.Night | market_plan.Market | market_plan.Program | market_plan.Calibration | market_plan.PowerStudy | market_plan.DiagnosisStudy | market_plan.SuspensionStudy | market_plan.ResilienceStudy | market_plan.BoundaryStudy | market_plan.HorizonStudy):
    if not request.app.state.sessions.enabled:
        raise HTTPException(409, 'Fixed research is disabled for this root.')
    return checked(validate, request.app.state, body)[0]


@router.post('', status_code=202)
def start(request: Request, body: Start):
    return checked(request.app.state.sessions.start, body)


@router.get('')
def history(request: Request, offset: int = Query(0, ge=0), limit: int = Query(10, ge=1, le=50)):
    with request.app.state.runs.connect() as db:
        count, = db.execute('SELECT COUNT(*) FROM research_sessions').fetchone()
        rows = db.execute('SELECT payload FROM research_sessions ORDER BY created DESC LIMIT ? OFFSET ?', (limit, offset))
        return dict(total=count, items=[json.loads(raw) for raw, in rows])


@router.get('/inventory')
def inventory(request: Request):
    return checked(program_registry.transfer,request.app.state.sessions)


@router.post('/inventory')
def merge_inventory(request: Request,body: program_registry.Inventory):
    return checked(program_registry.transfer,request.app.state.sessions,body)


@router.post('/inventory/handoff')
def check_handoff(request: Request, body: research_handoff.Handoff):
    return checked(research_handoff.review, request.app.state, body)


@router.get('/advisor-study')
def advisor_study_report(download: Literal['receipt', 'protocol'] | None = None,
                         study: Literal['original', 'blind', 'planning', 'planning-result'] = 'original'):
    from . import advisor_study, advisor_blind, planning_study, planning_result
    source, prefix = {'original': (advisor_study, 'advisor'), 'blind': (advisor_blind, 'advisor-blind'),
                      'planning': (planning_study, 'research-planning'),
                      'planning-result': (planning_result, 'planning-comparison')}[study]
    receipt = checked(source.installed)
    if download:
        data = receipt if download == 'receipt' else checked(source.frozen)
        return Response(json.dumps(data, sort_keys=True, indent=2)+'\n', media_type='application/json',
                        headers={'Content-Disposition': f'attachment; filename="{prefix}-{download}.json"'})
    return dict(receipt=receipt, examples=checked(source.examples))


@router.get('/advisor-study/experiment')
def planning_experiment(case: str = Query(min_length=2, max_length=2),
                        actions: str = Query('', max_length=48)):
    from . import planning_study
    return checked(planning_study.explore, case, actions.split(',') if actions else [])


@router.get('/{sid}/final')
def final_result(request: Request,sid: UUID):
    return checked(program_final.saved,request.app.state.sessions,sid.hex)


@router.post('/{sid}/final')
def final_assessment(request: Request,sid: UUID,body: program_final.Approval):
    return checked(program_final.assess,request.app.state.sessions,sid.hex,body)


@router.get('/{sid}')
def detail(request: Request, sid: UUID):
    owner = request.app.state.sessions
    with owner.lock:
        item = checked(owner.get, sid.hex)
        job = owner.jobs.get(item['job_id'])
        completed = sum(len(child['dispatches']) for child in item.get('children',[]))
        if 'recipe' in item or 'validation' in item:
            completed = item.get('usage',{}).get('verified',0)
        return dict(item, events=owner.events(sid.hex), completed_trials=completed+(job['completed_trials'] if job else 0))


@router.post('/{sid}/stop')
def stop(request: Request, sid: UUID, body: Revision):
    return checked(request.app.state.sessions.stop, sid.hex, body.revision)


@router.get('/{sid}/readiness')
def readiness(request: Request, sid: UUID):
    from .program_readiness import inspect
    return checked(inspect,request.app.state.sessions,sid.hex)


@router.get('/{sid}/advisor')
def advisor_preview(request: Request, sid: UUID, response: Response):
    response.headers['Cache-Control'] = 'no-store'
    return checked(qualification_advisor.evidence, request.app.state.sessions, sid.hex)


@router.post('/{sid}/advisor')
def advisor_explanation(request: Request, sid: UUID, body: qualification_advisor.Approval):
    return checked(qualification_advisor.explain, request.app.state.sessions, sid.hex, body)


@router.get('/{sid}/report')
def report(request: Request, sid: UUID):
    owner = request.app.state.sessions
    return checked(evidence.read, owner, checked(owner.get, sid.hex))


@router.post('/{sid}/replay')
def recheck(request: Request, sid: UUID):
    data = report(request, sid)
    if 'exchanges' not in data['session']:
        raise HTTPException(409, 'This session has no planner decisions.')
    return checked(discovery_planner.replay if 'discovery' in data['session'] else replay, data)


@router.get('/{sid}/studies')
def linked_studies(request: Request, sid: UUID):
    owner = request.app.state.sessions
    item = checked(owner.get,sid.hex)
    if 'discovery' not in item:
        raise HTTPException(404,'Expected a discovery session.')
    dataset = owner.state.store.get(item['mandate']['grid']['dataset_id'])
    checked(event_plan.scope,owner.state,dataset)
    return {d['revision']:checked(event_evidence.lookup,owner,dataset,None,d['revision'])
            for d in item.get('decisions',[]) if d['action']=='investigate'}


@router.get('/{sid}/downloads/{kind}')
def download(request: Request, sid: UUID, kind: Literal['json','csv','zip','hypotheses','matches','exclusions','sessions','trace','trades','equity','outcomes','executions']):
    owner = request.app.state.sessions
    item = checked(owner.get, sid.hex)
    data = checked(evidence.read, owner, item)
    if kind == 'hypotheses' and 'discovery' not in item:
        raise HTTPException(404, 'No hypotheses export for this session.')
    filename = {'json':'report.json','zip':'analysis.zip','csv':'outcomes.csv' if 'validation' in item else 'trades.csv' if 'recipe' in item else 'events.csv' if 'study' in item else 'trials.csv'}.get(kind,kind+'.csv')
    if filename.endswith('.csv') and filename not in data['files']:
        raise HTTPException(404,'No such evidence for this session.')
    content = (owner.root / sid.hex / filename).read_bytes()
    expected = data['files'][filename]['sha256'] if filename.endswith('.csv') else item['checks'][filename]
    if sha256(content).hexdigest() != expected:
        raise HTTPException(409, 'Export checksum changed.')
    suffix = filename if kind not in ('json','csv','zip') else kind
    return Response(content, media_type={'json':'application/json','zip':'application/zip'}.get(kind,'text/csv'),
                    headers={'Content-Disposition': f'attachment; filename="research-{sid.hex}.{suffix}"'})
