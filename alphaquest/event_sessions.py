"""Study actions on the Research owner, ordinary executor and shared Runtime."""
from concurrent.futures import ProcessPoolExecutor, TimeoutError
from contextlib import ExitStack
from datetime import datetime, timezone
import json
import logging
import multiprocessing
import time

from . import event_evidence as evidence
from . import recipe_plan, recipe_report, validation_plan, validation_run
from .event_detection import selected
from .event_measurement import measure
from .event_plan import Study, validate, scope
from .optimization_cache import digest, engine_identity
from .research import ResearchConflict
from .research_sessions import ACTIVE, now, save
from .session_limits import MIB, isolate_worker, check_worker_memory

log = logging.getLogger(__name__)
_stop = None


def initialize(limit, stop):
    global _stop
    isolate_worker(limit)
    _stop = stop


def check_worker(engine, cutoff):
    def check():
        check_worker_memory()
        if _stop.is_set() or datetime.now(timezone.utc).isoformat()>=cutoff:
            raise InterruptedError('Closed study admission.')
    check()
    if engine_identity()!=engine:
        raise ResearchConflict('Worker identity changed.')
    return check


def compute(study, bars, engine, cutoff):
    started = time.process_time()
    check = check_worker(engine,cutoff)
    if 'definition' in study:
        result = recipe_report.compute(study,bars,check)
    else:
        summary, tables = measure(study,bars,check)
        result = dict(summary=summary,tables=tables)
    if len(json.dumps(result).encode())>MIB:
        raise ValueError('Study checkpoint exceeds its reservation.')
    check()
    return result, time.process_time()-started


def publish(owner, session):
    sid = session['id']
    try:
        with owner.runs.connect() as db:
            raw, = db.execute('SELECT payload FROM event_publication WHERE session_id=?',(sid,)).fetchone()
        session['checks'] = evidence.write_report(owner,session,json.loads(raw))
    except Exception:
        log.exception('Event study publication blocked')
        session.update(status='failed',report_error='Study publication failed.')
    with owner.runs.connect() as db:
        db.execute('UPDATE research_sessions SET status=?,payload=? WHERE id=?',
                   (session['status'],json.dumps(session),sid))
        if session.get('checks') and session['status']=='complete' and session['action']=='event_study':
            db.execute('INSERT INTO event_studies VALUES (?,?,?,?,?,?)',
                       (sid,session['study']['role'],session['study']['source'],session['experiment_sha256'],
                        (session['parent'] or {}).get('revision'),session['checks']['report.json']))
        db.execute('DELETE FROM event_publication WHERE session_id=?',(sid,))
    return session


def finish(owner, session, error=None, checkpoint=None, cpu=0):
    """Save terminal inputs atomically. A crash here can only repeat publication."""
    if session['status'] not in ACTIVE:
        return session
    sid = session['id']
    stopped = session.get('stop_reason')
    finished = now()
    consumed = bool(session['dispatches'])
    verified = int(bool(checkpoint) and not stopped and not error)
    if not verified:
        checkpoint = {}
    usage = dict(verified=verified, uncertain=int(consumed)-verified, released=int(not consumed),
                 reused=int(bool(session['reuse']) and not stopped and not error),
                 verified_cpu_seconds=cpu, external_usd='0.00', calls=0,
                 overrun_seconds=max(0,(finished-datetime.fromisoformat(session['deadline_utc'])).total_seconds()))
    if stopped:
        usage['drain_seconds']=(finished-datetime.fromisoformat(session['stop_requested_at_utc'])).total_seconds()
    reason = 'verified_reuse' if session['reuse'] else 'complete'
    if 'validation' in session:
        dispatched=sum(session['dispatches'].values())
        usage.update(verified=dispatched if verified else 0, uncertain=0 if verified else dispatched,
                     released=session['budget']['executions']-dispatched)
    if 'recipe' in session:
        usage.update(released=session['budget']['executions']-int(consumed),
                     proposals=session['recipe']['proposal_count'])
        if not session['recipe']['definition']:
            reason = session['recipe']['proposals'][-1]['outcome']
    session.update(status='cancelled' if stopped else 'failed' if error else 'complete',
                   reason=stopped or error or reason,
                   finished_at_utc=finished.isoformat(),usage=usage,checkpoint_sha256=digest(checkpoint))
    with owner.runs.connect() as db:
        db.execute('INSERT INTO event_publication VALUES (?,?)',(sid,json.dumps(checkpoint)))
        save(db,session,'settled',usage=usage,reason=session['reason'],checkpoint=session['checkpoint_sha256'])
    owner.deadlines.pop(sid,None)
    owner.deferred.discard(sid)
    return publish(owner,session)


def stop(owner, session, reason):
    pending = session['status']=='queued'
    session.update(status='draining',stop_reason=reason,stop_requested_at_utc=now().isoformat())
    with owner.runs.connect() as db:
        save(db,session,'stop',reason=reason)
    return finish(owner,session) if pending else session


def recheck(owner,session):
    if 'validation' in session:
        result = validation_plan.validate(owner.state,validation_plan.Validation(**session['mandate']))
    elif 'recipe' in session:
        result = recipe_plan.validate(owner.state,recipe_plan.Recipe(**session['mandate']))
    else:
        result = validate(owner.state,Study(**session['mandate']))
    preview = result[0]
    if any(session.get(k)!=v for k,v in preview.items()):
        raise ResearchConflict('Study binding changed.')
    return result


def run(owner, sid, generation):
    try:
        with ExitStack() as stack:
            with owner.lock:
                session = owner.get(sid)
                if (session['status']!='queued' or session['generation']!=generation
                        or session['owner']!=owner.owner or owner.closing or owner.fenced(sid)):
                    return
                work = not session['reuse'] and ('recipe' not in session or session['budget']['executions'])
                if work:
                    runtime = owner.jobs.prop_analyses.runtime
                    with runtime.condition:
                        if not owner.slots_available(session):
                            owner.deferred.add(sid)
                            if not session.get('waiting_for_workers'):
                                session['waiting_for_workers']=True
                                with owner.runs.connect() as db:
                                    save(db,session,'waiting_for_workers')
                            return
                        stack.enter_context(runtime.optimization(1))
                session.update(status='running',started_at_utc=now().isoformat(),waiting_for_workers=False)
                with owner.runs.connect() as db:
                    save(db,session,'checking_study')
            preview, dataset, _, _ = recheck(owner,session)
            evaluating='validation' in session
            bars = selected(owner.state,preview) if work and not evaluating else None
            with owner.lock:
                if owner.fenced(sid):
                    return finish(owner,owner.get(sid))
                if owner.closing:
                    return finish(owner,session,'shutdown')
                if not evaluating:
                    scope(owner.state,dataset)
                if not work:
                    return finish(owner,session)
                if not evaluating:
                    action = 'recipe' if 'recipe' in session else 'study'
                    session['dispatches'][action]=session['experiment_sha256']
                    with owner.runs.connect() as db:
                        save(db,session,action+'_dispatched',selected_bars=sum(map(len,bars.values())))
            spawn = multiprocessing.get_context('spawn')
            marker = spawn.Event()
            with ProcessPoolExecutor(max_workers=1,mp_context=spawn,initializer=initialize,
                    initargs=(session['budget']['worker_memory_bytes'],marker)) as worker:
                def wait(future):
                    while not future.done():
                        if owner.fenced(sid) or owner.closing:
                            marker.set()
                        try:
                            future.result(timeout=.05)
                        except TimeoutError:
                            continue
                    return future.result()
                if evaluating:
                    checkpoint,cpu=validation_run.run(owner,session,worker,wait)
                else:
                    # Source-wide identities stay with the owner.
                    spec = {k:v for k,v in session['study'].items() if k not in ('source','calendar')}
                    spec['schedule'] = [{k:v for k,v in s.items() if k!='sha256'} for s in spec['schedule']]
                    if 'recipe' in session:
                        spec = dict(definition=session['recipe']['definition'],costs=spec['costs'],
                                    initial_capital=session['recipe']['initial_capital'],
                                    days=[s['day'] for s in spec['schedule']],count=session['plan']['is_bars'])
                    checkpoint,cpu = wait(worker.submit(compute,spec,bars,session['engine'],session['cutoff_utc']))
        # Reverify the current binding before accepting any measurement.
        recheck(owner,session)
        with owner.lock:
            owner.fenced(sid)
            return finish(owner,owner.get(sid),checkpoint=checkpoint,cpu=cpu)
    except Exception:
        with owner.lock:
            owner.fenced(sid)
            current = owner.get(sid)
            if not current.get('stop_reason'):
                log.exception('Study execution closed')
            return finish(owner,current,'study_interrupted' if owner.closing else 'study_verification_failed')


def recover(owner, session):
    sid = session['id']
    if session['status'] not in ACTIVE:
        return publish(owner,session)
    previous = owner.events(sid)[-1]['at_utc']
    session.update(owner=owner.owner,generation=session['generation']+1)
    with owner.runs.connect() as db:
        save(db,session,'recovered')
    if session.get('stop_reason') or session['dispatches']:
        return finish(owner,session,'uncertain_study')
    if not owner.enabled or owner.expired(session) or now().isoformat()<previous:
        return finish(owner,session,'admission_closed')
    session['status']='queued'
    with owner.runs.connect() as db:
        save(db,session,'continued')
    owner.enqueue(session)
