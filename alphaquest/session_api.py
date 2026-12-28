"""Local, opt-in fixed research sessions."""
from hashlib import sha256
import json
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request, Response

from . import session_evidence as evidence
from .research import ResearchConflict
from .session_plan import Adaptive, Discovery, Mandate, Revision, Start, eligible, validate
from . import discovery_sources, discovery_planner
from .planner_provider import discovery_grant
from .planner_contract import replay
from .planner_codex import grant as codex_grant
from .optimization_cache import digest

router = APIRouter(prefix='/api/research-sessions')


def checked(call, *args):
    try:
        return call(*args)
    except ResearchConflict as error:
        raise HTTPException(409, str(error)) from None
    except (ValueError, TypeError) as error:
        raise HTTPException(422, str(error)) from None
    except KeyError as error:
        raise HTTPException(404, str(error)) from None


@router.get('/settings')
def settings(request: Request):
    state = request.app.state
    enabled = state.sessions.enabled
    grant = codex_grant() if enabled else None
    rival_grant = discovery_grant() if grant else None
    return dict(enabled=enabled, codex_approval=digest(grant) if grant else None,
                discovery=dict(external=False, references=discovery_sources.library(),
                    approval=digest(rival_grant) if rival_grant else None,
                    datasets=[dict(id=d['id'], name=d['name'], bars=d['row_count'])
                              for d in state.store.list() if eligible(d, discovery=True)] if enabled else []),
                datasets=[dict(id=d['id'], name=d['name'], bars=d['row_count'])
                for d in state.store.list() if eligible(d)] if enabled else [])


@router.post('/preview')
def preview(request: Request, body: Mandate | Adaptive | Discovery):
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


@router.get('/{sid}')
def detail(request: Request, sid: UUID):
    owner = request.app.state.sessions
    with owner.lock:
        item = checked(owner.get, sid.hex)
        job = owner.jobs.get(item['job_id'])
        completed = sum(len(child['dispatches']) for child in item.get('children',[]))
        return dict(item, events=owner.events(sid.hex), completed_trials=completed+(job['completed_trials'] if job else 0))


@router.post('/{sid}/stop')
def stop(request: Request, sid: UUID, body: Revision):
    return checked(request.app.state.sessions.stop, sid.hex, body.revision)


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


@router.get('/{sid}/downloads/{kind}')
def download(request: Request, sid: UUID, kind: Literal['json', 'csv', 'zip', 'hypotheses']):
    owner = request.app.state.sessions
    item = checked(owner.get, sid.hex)
    data = checked(evidence.read, owner, item)
    if kind == 'hypotheses' and 'discovery' not in item:
        raise HTTPException(404, 'No hypotheses export for this session.')
    filename = dict(json='report.json', csv='trials.csv', zip='analysis.zip', hypotheses='hypotheses.csv')[kind]
    content = (owner.root / sid.hex / filename).read_bytes()
    expected = data['files'][filename]['sha256'] if filename.endswith('.csv') else item['checks'][filename]
    if sha256(content).hexdigest() != expected:
        raise HTTPException(409, 'Export checksum changed.')
    suffix = 'hypotheses.csv' if kind == 'hypotheses' else kind
    return Response(content, media_type=dict(json='application/json', csv='text/csv', zip='application/zip', hypotheses='text/csv')[kind],
                    headers={'Content-Disposition': f'attachment; filename="research-{sid.hex}.{suffix}"'})
