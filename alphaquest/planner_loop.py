"""One bounded proposal per callback. The existing optimizer owns every trial."""
from datetime import datetime, timedelta
import json
import time
from uuid import uuid4

from . import planner_provider as provider
from . import session_evidence as evidence
from .optimization_cache import digest
from .planner_contract import decide, envelope
from .research import metadata
from .research_sessions import now, reservation, save
from .session_plan import Adaptive, preset, validate


def initial(preview):
    return dict(children=[], exchanges=[], scope=uuid4().hex, wallet=provider.wallet(preview['planner_policy']),
                repairs_used=0, step='planning', job_id=None, dispatches={})


def issued(session):
    return len(session['dispatches']) + sum(len(c['dispatches']) for c in session.get('children',()))


def create_grid(owner, db, session, decision, dataset, config):
    from .strategies.registry import get_strategy
    option = decision['option']
    request = preset(Adaptive(**session['mandate']).grid,option)
    plan = dict(session['plan'],strategy_id=request.strategy_id)
    research = metadata(plan,session_id=session['id'],session_limits=session['budget'],
                        cutoff_utc=session['cutoff_utc'],option=option)
    reservation(db,session['id'],option,2,session['budget']['executions'])
    job = owner.jobs.create(request,dataset,get_strategy(request.strategy_id),config,session['axes'][option],
                            2,research,connection=db)
    if job['engine_identity'] != session['engine']:
        raise ValueError('Stale execution identity.')
    db.execute('INSERT INTO session_grids VALUES (?,?,?)',(session['id'],option,job['id']))
    session.update(option=option,job_id=job['id'],binding=evidence.binding(job),step='grid',
                   status='queued',repairs_used=0,correction='none')
    save(db,session,'grid_bound',option=option,job_id=job['id'],executions=2)


def observed(owner, session, job):
    """Attach completed evidence once before granting access to the next observation."""
    rows = evidence.claims(owner.runs,session,job)
    if len(rows)!=2:
        raise ValueError('Incomplete planner grid.')
    child = {k:session[k] for k in ('option','job_id','binding','dispatches')}
    child['claims_sha256'] = digest(rows)
    session['children'].append(child)
    session.update(dispatches={},job_id=None,step='planning',status='queued')
    with owner.runs.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        db.execute('UPDATE research_sessions SET job_id=NULL WHERE id=?',(session['id'],))
        save(db,session,'observed',job_id=job['id'],evidence=child['claims_sha256'])
    owner.enqueue(session)


def request_outcome(session, result):
    """Persist approved fields only. Invalid model text and provider diagnostics stay private."""
    call = session.pop('pending')
    decision = None
    outcome = result['outcome']
    if outcome == 'proposal':
        decision,outcome = decide(call['context'],result.get('candidate'))
    cost = result['cost']
    provider.settle(session['wallet'],call['reserved_nusd'],cost)
    call.update(outcome=outcome,proposal=decision,decision_sha256=digest(decision),cost_nusd=cost,
                tokens=result.get('tokens'),retry_after=result.get('retry_after'))
    session['exchanges'].append(call)
    return call


def interrupted(owner, session):
    """A persisted remote reservation without a response is never sent again."""
    pending = session.get('pending')
    if pending:
        call = request_outcome(session,dict(outcome='interrupted_call',cost=None if pending['reserved_nusd'] else 0))
        with owner.runs.connect() as db:
            save(db,session,'interrupted_call',attempt=call['attempt'],wallet=session['wallet'])
        return owner.settle(session['id'],'interrupted_call')
    return owner.enqueue(session)


def end(owner, session, reason, *, failed=False):
    session['planner_end'] = reason
    with owner.runs.connect() as db:
        save(db,session,'planner_end',reason=reason)
    return owner.settle(session['id'],reason if failed else None)


def plan(owner, sid, generation):
    with owner.lock:
        session = owner.get(sid)
        if (session['owner']!=owner.owner or session['generation']!=generation
                or session['status']!='queued' or session['step']!='planning' or owner.closing):
            return
        if owner.fenced(sid):
            return
        policy = session['planner_policy']
        mandate = Adaptive(**session['mandate'])
        config = mandate.planner
        if issued(session) >= session['budget']['executions']:
            return end(owner,session,'menu_exhausted' if len(session['children'])==len(session['menu']) else 'execution_limit')
        preview,dataset,_,execution = validate(owner.state,mandate)
        if preview['preview_sha256']!=session['preview_sha256']:
            return end(owner,session,'stale_preview',failed=True)
        facts = evidence.all_claims(owner,session)
        context = envelope(session,facts)
        grant = policy['grant']
        timeout = grant['timeout_seconds'] if grant else 0
        if owner.remaining(session) < timeout + 1:
            return end(owner,session,'insufficient_time',failed=True)
        try:
            provider.reserve(session['wallet'],policy)
        except ValueError as exc:
            return end(owner,session,str(exc))
        with owner.runs.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            if grant:
                # One shared throttle across runs and restarts on this pilot root.
                row = db.execute('SELECT until_utc FROM planner_throttle WHERE adapter=?',('openai',)).fetchone()
                if row and row[0] > now().isoformat():
                    owner.delays[sid] = row[0]
                    return
                until = now()+timedelta(seconds=grant['min_interval_seconds'])
                db.execute('INSERT OR REPLACE INTO planner_throttle VALUES (?,?)',('openai',until.isoformat()))
            pending = dict(attempt=session['wallet']['calls'],context=context,context_sha256=digest(context),
                           request_sha256=digest(provider.wire(context) if grant else context),
                           reserved_nusd=policy['reserve_nusd'],requested_at_utc=now().isoformat())
            session.update(status='running',pending=pending)
            save(db,session,'proposal_reserved',attempt=pending['attempt'],wallet=session['wallet'])
    # No session or catalogue lock across the connector boundary.
    try:
        result = provider.exchange(context,config,policy,timeout)
    except Exception:
        result = dict(outcome='connector_unavailable',cost=None if grant else 0)
    with owner.lock:
        session = owner.get(sid)
        if session['generation']!=generation or session.get('pending')!=pending:
            return
        call = request_outcome(session,result)
        outcome,decision = call['outcome'],call['proposal']
        with owner.runs.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            if outcome=='rate_limited':
                delay = max(call['retry_after'] or 60, grant['min_interval_seconds'])
                until = now()+timedelta(seconds=min(delay,86400))
                db.execute('INSERT OR REPLACE INTO planner_throttle VALUES (?,?)',('openai',until.isoformat()))
            save(db,session,'proposal_checked',outcome=outcome,attempt=call['attempt'],wallet=session['wallet'])
        if session.get('stop_reason') or owner.expired(session) or owner.closing:
            return end(owner,session,session.get('stop_reason') or 'cutoff',failed=True)
        if decision is None:
            repairable = outcome in ('invalid_schema','invalid_claims','invalid_reason','invalid_stop')
            if (repairable and call['cost_nusd'] is not None and session['repairs_used']<config.repairs
                    and session['wallet']['calls']<config.max_calls):
                session.update(repairs_used=session['repairs_used']+1,correction=outcome,status='queued')
                with owner.runs.connect() as db:
                    save(db,session,'repair',reason=outcome)
                return owner.enqueue(session)
            return end(owner,session,outcome,failed=True)
        if decision['action']!='grid':
            return end(owner,session,decision['action'])
        # Recheck source, approval, deadline, and evidence after the untrusted boundary.
        fresh,dataset,_,execution = validate(owner.state,mandate)
        if (fresh['preview_sha256']!=session['preview_sha256'] or evidence.all_claims(owner,session)!=facts
                or owner.expired(session)):
            return end(owner,session,'stale_context',failed=True)
        with owner.runs.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            create_grid(owner,db,session,decision,dataset,execution)
            db.execute('UPDATE research_sessions SET job_id=? WHERE id=?',(session['job_id'],sid))
        owner.enqueue(session)
