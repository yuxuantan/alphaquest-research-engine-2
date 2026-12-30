"""Fixed and adaptive research sessions using the ordinary optimization queue."""
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import json
import logging
import os
import sqlite3
from pathlib import Path
import threading
import time
from uuid import uuid4

from . import session_evidence as evidence
from . import discovery_memory
from .optimization_cache import digest
from .research import ResearchConflict, dates_for, metadata
from .session_plan import Adaptive, restore, validate
from .planner_provider import usd
from .session_limits import check_space

log = logging.getLogger(__name__)
ACTIVE = ('queued', 'running', 'draining')


def enabled(root):
    selected = os.getenv('ALPHAQUEST_RESEARCH_SESSION_ROOT')
    return bool(selected and Path(selected).is_absolute()
                and Path(selected).resolve() == root.resolve() != Path('data').resolve())


@contextmanager
def root_lease(root):
    """Fence a second portal before OptimizationStore performs restart recovery."""
    marker = root / '.research-session-owner'
    if not enabled(root) and not marker.exists():
        yield
        return
    root.mkdir(exist_ok=True, parents=True)
    with marker.open('a+b') as handle:
        try:
            if os.name == 'nt':
                import msvcrt
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise RuntimeError('Research root already owned or locking unavailable.') from exc
        yield


def now():
    return datetime.now(timezone.utc)


def reservation(db, sid, action, count, limit):
    used, = db.execute('SELECT COALESCE(SUM(executions),0) FROM session_actions WHERE session_id=?', (sid,)).fetchone()
    if used + count > limit:
        raise ResearchConflict('Execution reservation exceeds the mandate.')
    db.execute('INSERT INTO session_actions VALUES (?,?,?)', (sid, action, count))


def save(db, session, event, **details):
    session['revision'] += 1
    db.execute('UPDATE research_sessions SET status=?,payload=? WHERE id=?',
               (session['status'], json.dumps(session), session['id']))
    db.execute('INSERT INTO session_events VALUES (?,?,?)', (session['id'], session['revision'], json.dumps(
        dict(sequence=session['revision'], at_utc=now().isoformat(), event=event, status=session['status'],
             generation=session['generation'], **details))))


class Sessions:
    def __init__(self, state):
        from . import planner_loop, event_sessions
        self.studies = event_sessions
        self.planner = planner_loop
        self.delays = {}
        self.state, self.jobs, self.runs = state, state.optimizations, state.runs
        self.root = self.runs.root.parent / 'research_sessions'
        self.enabled = enabled(state.store.path.parent)
        self.lock = threading.RLock()
        self.owner = uuid4().hex
        self.deadlines = {}
        self.nights = set()
        self.night_assessments = {}
        self.advancing = set()
        self.deferred = set()
        self.closing = False
        self.jobs.session_owner = self
        with self.runs.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS research_sessions(
                  id TEXT PRIMARY KEY, request_id TEXT UNIQUE, job_id TEXT UNIQUE,
                  created TEXT, status TEXT, payload TEXT);
                CREATE TABLE IF NOT EXISTS session_actions(
                  session_id TEXT, action TEXT, executions INTEGER, PRIMARY KEY(session_id,action));
                CREATE TABLE IF NOT EXISTS session_economic_links(
                  id TEXT PRIMARY KEY, session_id TEXT, created TEXT, declaration TEXT, preview_sha256 TEXT);
                CREATE TABLE IF NOT EXISTS session_events(
                  session_id TEXT, sequence INTEGER, payload TEXT, PRIMARY KEY(session_id,sequence));
                CREATE TABLE IF NOT EXISTS session_schema(version INTEGER PRIMARY KEY);
                INSERT OR IGNORE INTO session_schema VALUES (1);
                CREATE TABLE IF NOT EXISTS session_grids(
                  session_id TEXT, option TEXT, job_id TEXT UNIQUE, PRIMARY KEY(session_id,option));
                CREATE TABLE IF NOT EXISTS planner_throttle(adapter TEXT PRIMARY KEY, until_utc TEXT);
                INSERT OR IGNORE INTO session_schema VALUES (2);
            """)
            discovery_memory.migrate(db)
            event_sessions.evidence.migrate(db)
            from . import night_schedule
            night_schedule.migrate(db)
            from . import program_readiness
            program_readiness.migrate(db)
            from . import program_registry
            program_registry.migrate(db)
        self.observation_check=0
        self.schedule = night_schedule
        self.schedule_check = 0

    def get(self, sid):
        with self.runs.connect() as db:
            row = db.execute('SELECT payload FROM research_sessions WHERE id=?', (sid,)).fetchone()
        if not row:
            raise KeyError('Unknown session.')
        return json.loads(row[0])

    def events(self, sid):
        with self.runs.connect() as db:
            return [json.loads(r) for r, in db.execute(
                'SELECT payload FROM session_events WHERE session_id=? ORDER BY sequence', (sid,))]

    def delete_dataset(self, dataset_id):
        with self.lock, self.runs.connect() as db:
            link = db.execute("""SELECT id FROM research_sessions WHERE COALESCE(
                              json_extract(payload,'$.mandate.grid.dataset_id'),
                              json_extract(payload,'$.mandate.dataset_id'))=?
                              OR json_extract(payload,'$.mandate.validation_id')=?""",
                              (dataset_id,dataset_id)).fetchone()
            if link:
                raise ResearchConflict(f'Dataset retained by research session {link[0]}.')
            return self.state.store.delete(dataset_id)

    def start(self, body, *, parent=None, occurrence=None):
        with self.lock:
            key = body.request_id.hex
            request_hash = digest(body.model_dump(mode='json'))
            with self.runs.connect() as db:
                row = db.execute('SELECT payload FROM research_sessions WHERE request_id=?', (key,)).fetchone()
            if row:
                session = json.loads(row[0])
                if session['request_sha256'] != request_hash:
                    raise ResearchConflict('Request ID already binds a different mandate.')
                return session
            if not self.enabled or self.closing:
                raise ResearchConflict('Research sessions are disabled for this data root.')
            preview, dataset, definition, config = validate(self.state, body.mandate)
            budget = preview['budget']
            total = budget['executions']
            if preview.get('night',{}).get('memory',{}).get('exhausted'):
                raise ResearchConflict('No untried pair remains for this development history.')
            if body.preview_sha256 != preview['preview_sha256'] or body.confirmed_executions != total:
                raise ResearchConflict('Preview or count changed. Review again.')
            sid, started = uuid4().hex, now()
            end = started + timedelta(seconds=body.mandate.duration_seconds)
            cutoff = end - timedelta(seconds=body.mandate.reserve_seconds)
            if parent:
                if parent['pending']['key']!=key or parent.get('stop_reason') or self.expired(parent):
                    raise ResearchConflict('Overnight admission closed.')
                end=datetime.fromisoformat(parent['deadline_utc'])
                cutoff=datetime.fromisoformat(parent['cutoff_utc'])
            from .market_plan import Round
            if isinstance(body.mandate,Round) and (not parent or parent['action']!='research_program'
                    or parent['pending']['preview']!=preview['preview_sha256']
                    or parent['engine']!=preview['engine'] or parent['night']['scope']!=preview['night']['scope']):
                raise ResearchConflict('A round requires the approved program.')
            ancestor=parent.get('parent_night','') if parent else ''
            if ancestor:
                top=self.get(ancestor)
                if (top['action']!='research_program' or top['status'] not in ACTIVE or top.get('stop_reason')
                        or self.expired(top) or (top.get('pending') or {}).get('key')!=parent['request_id']):
                    raise ResearchConflict('Program admission closed.')
            with self.runs.connect() as db:
                db.execute('BEGIN IMMEDIATE')
                if db.execute("SELECT 1 FROM research_sessions WHERE status IN ('queued','running','draining') AND id NOT IN (?,?)",
                              (parent['id'] if parent else '',ancestor)).fetchone():
                    raise ResearchConflict('One session is already active. Retry after settlement.')
                session = dict(preview, id=sid, request_id=key, request_sha256=request_hash,
                               status='queued', revision=0, owner=self.owner, generation=1,
                               actor='local_operator', action='grid',
                               dataset_name=dataset['name'], created_at_utc=started.isoformat(),
                               cutoff_utc=cutoff.isoformat(), deadline_utc=end.isoformat(), dispatches={})
                if parent:
                    session['parent_night']=parent['id']
                if 'night' in preview:
                    from .night_run import initial
                    session.update(initial(preview))
                    if occurrence:
                        self.schedule.bind(db,occurrence,sid)
                        session.update(actor='approved_recurrence',occurrence=occurrence)
                    if 'audit' in preview['night']:
                        from . import program_audit, program_final
                        if 'qualification' in preview['night']:
                            from . import qualification_plan
                            reservation(db,sid,'qualification',total,qualification_plan.MAX_WORK)
                        else:
                            reservation(db,sid,'nested',total,program_audit.MAX_WORK)
                        if preview['night']['final']:
                            self.state.research_access.bind(body.mandate.reservation_id,program_final.binding(session))
                    else:
                        reservation(db,sid,'night',total,130)
                elif 'validation' in preview:
                    session.update(action='validation',job_id=None)
                    reservation(db,sid,'validation',total,128)
                elif 'recipe' in preview:
                    session.update(action='recipe',job_id=None)
                    reservation(db,sid,'recipe',total,1)
                elif 'study' in preview:
                    session.update(action='event_study',job_id=None)
                    reservation(db,sid,'study',0,0)
                elif isinstance(body.mandate,Adaptive):
                    session.update(self.planner.initial(preview),action='adaptive')
                else:
                    if 'market_batch' in preview and (not parent or parent['action']!='market_research'
                            or preview['scope']!=parent['night']['scope'] or preview['engine']!=parent['engine']):
                        raise ResearchConflict('Development grid requires the frozen market session.')
                    if 'market_batch' in preview:
                        stage=preview['market_batch']
                        approved=next((b for b in parent['night']['branches'] if b['stage']==stage),None)
                        if (not approved or approved['axes']!=preview['axes'] or
                                approved['strategy']!=preview['plan']['strategy_id'] or
                                approved['costs']!=body.mandate.grid.execution_settings.model_dump() or
                                parent['pending']['stage']!=stage or
                                body.mandate.parent.model_dump(mode='json')!=parent['mandate']):
                            raise ResearchConflict('Development grid differs from its approved proposal.')
                    reservation(db, sid, 'grid', total, body.mandate.executions)
                    research = metadata(preview['plan'], session_id=sid, session_limits=budget, cutoff_utc=cutoff.isoformat())
                    if 'market_batch' in preview:
                        research.update(exploratory_only=True,market_stage=preview['market_batch'],
                                        parent_session_id=parent['id'],prior_access='accessed_or_unknown')
                    job = self.jobs.create(body.mandate.grid, dataset, definition, config, preview['axes'], total,
                                           research, connection=db)
                    if job['engine_identity'] != preview['engine']:
                        raise ResearchConflict('Engine changed during launch.')
                    session.update(job_id=job['id'],binding=evidence.binding(job))
                db.execute('INSERT INTO research_sessions VALUES (?,?,?,?,?,?)',
                           (sid, key, session['job_id'], started.isoformat(), 'queued', '{}'))
                save(db, session, 'reserved', job_id=session['job_id'], reserved=budget)
                if session['action']=='research_program' or (
                        session['action']=='overnight' and not occurrence and body.mandate.duration_seconds==28800):
                    from .program_readiness import begin
                    begin(db,session)
                if 'validation' in session:
                    save(db,session,'procedure_frozen',procedure=session['procedure_sha256'],
                         experiment=session['experiment_sha256'])
                elif 'recipe' in session:
                    for proposal in session['recipe']['proposals']:
                        save(db,session,'recipe_proposal',proposal=proposal)
                elif 'study' in session:
                    spec = session['study']
                    for h in spec['horizons']:
                        save(db,session,'horizon_declared',minutes=h,primary=h==spec['primary'])
                    for field,value in spec['policy'].items():
                        save(db,session,'policy_declared',field=field,value=value)
            self.enqueue(session)
            return session

    def enqueue(self, session):
        seconds = (datetime.fromisoformat(session['cutoff_utc']) - now()).total_seconds()
        sid = session['id']
        deadline = time.monotonic() + seconds
        for key,(owner,until) in list(self.deadlines.items()):
            if owner == sid:
                deadline = min(deadline,until)
                self.deadlines.pop(key)
        self.deadlines[session['job_id'] or sid] = (sid,deadline)
        if 'night' in session:
            self.nights.add(sid)
            return
        if session.get('quota_pause') and session['quota_pause']['retry_at_utc'] > now().isoformat():
            self.delays[sid] = session['quota_pause']['retry_at_utc']
            return
        try:
            self.jobs.executor.submit(self.execute, session['id'], session['generation'])
        except RuntimeError as error:
            self.settle(session['id'], str(error))

    def remaining(self, session):
        seconds = (datetime.fromisoformat(session['cutoff_utc']) - now()).total_seconds()
        entry = self.deadlines.get(session['job_id'] or session['id'])
        return min(seconds,entry[1]-time.monotonic()) if entry else seconds

    def expired(self, session):
        return self.remaining(session) <= 0

    def fenced(self, job_id):
        if job_id not in self.deadlines:
            return False
        with self.lock:
            if job_id not in self.deadlines:
                return True
            session = self.get(self.deadlines[job_id][0])
            if self.expired(session) and not session.get('stop_reason'):
                self.stop(session['id'], None, 'deadline')
                return True
            return bool(session.get('stop_reason')) or session['owner'] != self.owner

    def tick(self):
        with self.lock:
            from . import night_run
            if not self.closing:
                if self.enabled and time.monotonic()>=self.observation_check:
                    from .program_readiness import tick as observe
                    try:
                        observe(self,now())
                    except Exception:
                        log.exception('Observation interrupted. Research controls remain active.')
                for sid in self.nights-self.advancing:
                    self.advancing.add(sid)
                    self.jobs.executor.submit(night_run.advance,self,sid)
                if self.enabled and time.monotonic()>=self.schedule_check:
                    self.schedule_check=time.monotonic()+5
                    self.schedule.tick(self,now())
            for job_id in list(self.deadlines):
                try:
                    if self.fenced(job_id):
                        continue
                    if job_id in self.delays and now().isoformat() >= self.delays[job_id] and not self.closing:
                        self.delays.pop(job_id)
                        self.enqueue(self.get(job_id))
                        continue
                    if job_id in self.deferred and not self.closing:
                        session = self.get(self.deadlines[job_id][0])
                        if self.slots_available(session):
                            self.deferred.remove(job_id)
                            self.enqueue(session)
                except sqlite3.OperationalError:
                    log.exception('Retrying session reconciliation on the next tick')

    def slots_available(self, session):
        from .prop.parallel import CAPACITY
        runtime = self.jobs.prop_analyses.runtime
        with runtime.condition:
            return runtime.occupied + session['budget']['workers'] <= CAPACITY

    def stop(self, sid, revision, reason='operator'):
        with self.lock:
            session = self.get(sid)
            if session['status'] not in ACTIVE or session.get('stop_reason'):
                return session
            if revision is not None and session['revision'] != revision:
                raise ResearchConflict('Session changed. Refresh before stopping.')
            if 'night' in session:
                from .night_run import close
                return close(self,session,reason)
            if 'study' in session or 'validation' in session:
                return self.studies.stop(self,session,reason)
            if session.get('step')=='planning':
                session.update(status='draining',stop_reason=reason,stop_requested_at_utc=now().isoformat())
                with self.runs.connect() as db:
                    save(db,session,'stop',reason=reason)
                return session if session.get('pending') else self.settle(sid)
            job = self.jobs.get(session['job_id'])
            if job['status'] in ('queued', 'running'):
                with self.runs.connect() as db:
                    db.execute('BEGIN IMMEDIATE')
                    try:
                        job = self.jobs.request_stop(job['id'], connection=db)
                    except ValueError:
                        # A concurrent child publication won the race with Stop.
                        return session
                    session.update(status='draining', stop_reason=reason, stop_requested_at_utc=now().isoformat())
                    save(db, session, 'stop', reason=reason)
            if job['status'] == 'cancelled':
                return self.settle(sid)
            return session

    def dispatch(self, job_id, trial, run_id):
        with self.lock:
            if self.fenced(job_id):
                return False
            session = self.get(self.deadlines[job_id][0])
            if session['status'] != 'running' or str(trial) in session['dispatches']:
                raise ResearchConflict('Session dispatch fence closed.')
            budget = session['budget']
            remaining = budget['executions'] - self.planner.issued(session)
            if remaining <= 0:
                raise ResearchConflict('Execution reservation exhausted.')
            check_space(self.runs.root, remaining*budget['trial_write_bytes'] + budget['report_bytes'])
            session['dispatches'][str(trial)] = run_id
            with self.runs.connect() as db:
                save(db, session, 'dispatched', trial=trial, run_id=run_id)
            return True

    def execute(self, sid, generation):
        if self.get(sid).get('action') in ('validation','event_study','recipe'):
            return self.studies.run(self,sid,generation)
        try:
            if self.get(sid).get('step') == 'planning':
                return self.planner.plan(self,sid,generation)
            with self.lock:
                session = self.get(sid)
                if session['generation'] != generation or session['owner'] != self.owner or session['status'] != 'queued':
                    return
                if self.closing or self.fenced(session['job_id']):
                    return
                if not self.slots_available(session):
                    self.deferred.add(session['job_id'])
                    if not session.get('waiting_for_workers'):
                        session['waiting_for_workers'] = True
                        with self.runs.connect() as db:
                            save(db, session, 'waiting_for_workers')
                    return
                adaptive = 'children' in session
                mandate = restore(session)
                preview, _, definition, config = validate(self.state, mandate)
                job = self.jobs.get(session['job_id'])
                if adaptive:
                    from .strategies.registry import get_strategy
                    evidence.all_claims(self,session)
                    definition = get_strategy(job['strategy']['id'])
                if preview['preview_sha256'] != session['preview_sha256'] or evidence.binding(job) != session['binding']:
                    raise ResearchConflict('Stale plan or child identity.')
                session.setdefault('started_at_utc',now().isoformat())
                session.update(status='running', waiting_for_workers=False)
                with self.runs.connect() as db:
                    save(db, session, 'running')
            # An overnight session starts on the previous civil day.
            if 'market_batch' in session:
                from .research_folds import SessionDateRange
                plan=preview['plan']
                dates=SessionDateRange.parse(plan['is_start'],plan['is_end']) if preview['scope']['subset'] else None
            else:
                dates=dates_for(preview['plan'])
            self.jobs.run(job, self.state.store, definition, config, dates)
        except Exception as error:
            if self.get(sid).get('step')=='planning':
                with self.lock:
                    session = self.get(sid)
                    if session.get('pending'):
                        return self.planner.interrupted(self,session)
                    return self.settle(sid,'planner_validation_failed')
            log.exception('Session execution blocked')
            self.settle(sid, str(error))
            return
        self.settle(sid)

    def settle(self, sid, error=None):
        with self.lock:
            session = self.get(sid)
            if 'study' in session or 'validation' in session:
                return self.studies.finish(self,session,error)
            if session['status'] not in ACTIVE or session['owner'] != self.owner:
                return session
            job = self.jobs.get(session['job_id'])
            adaptive = 'children' in session
            if (adaptive and not error and job and job['status']=='complete'
                    and not session.get('stop_reason') and not self.expired(session) and self.enabled):
                try:
                    return self.planner.observed(self,session,job)
                except Exception:
                    session = self.get(sid)
                    error = 'observation_failed'
            if error and job and job['status'] in ('queued', 'running', 'interrupted'):
                job = self.jobs.update(job['id'], status='failed', stage='failed', error=error,
                                       finished_at_utc=now().isoformat())
            session['verification_error'] = None
            try:
                rows = evidence.all_claims(self,session)
            except Exception as exc:
                rows = []
                session['verification_error'] = str(exc)
            total = session['budget']['executions']
            completed = len(rows)
            issued = self.planner.issued(session)
            stopped = session.get('stop_reason')
            reason = session['verification_error'] or stopped or error or session.get('planner_end') or (job or {}).get('error') or (job or {}).get('status','blocked')
            if adaptive and session.get('planner_end') and not (stopped or error or session['verification_error']):
                status = 'complete'
            elif completed == total and job and job['status'] == 'complete' and not error:
                status = 'complete'
            elif completed:
                status = 'partial'
            else:
                status = 'cancelled' if stopped and not session['verification_error'] else 'failed'
            finished = now()
            usage = dict(verified=completed, uncertain=issued-completed, released=total-issued,
                         overrun_seconds=max(0, (finished-datetime.fromisoformat(session['deadline_utc'])).total_seconds()),
                         released_slots=session['budget']['workers'], external_usd='0.00',
                         verified_worker_write_bytes=sum(row['worker_written_bytes'] for row in rows),
                         verified_cpu_seconds=sum(row['cpu_seconds'] for row in rows),
                         retained_trial_bytes=sum(p.stat().st_size for row in rows
                             for p in (self.runs.root / row['run_id']).iterdir() if p.is_file()))
            if stopped:
                usage['drain_seconds'] = (finished-datetime.fromisoformat(session['stop_requested_at_utc'])).total_seconds()
            if adaptive:
                account = session['wallet']
                usage.update(external_usd=usd(account['spent']), uncertain_usd=usd(account['uncertain']),
                             calls=account['calls'])
                if session['planner_policy']['adapter']=='codex':
                    usage['codex_turns_requested'] = sum(x.get('turn_requested') is True for x in session['exchanges'])
                    usage['codex_turns_unknown'] = sum(x.get('turn_requested') is None or
                        (x['turn_requested'] and x['tokens'] is None) for x in session['exchanges'])
            session.update(status=status, reason=reason, finished_at_utc=finished.isoformat(), usage=usage)
            discovery_memory.finalize(session, rows)
            with self.runs.connect() as db:
                save(db, session, 'settled', usage=usage, reason=reason)
            self.deadlines.pop(session['job_id'] or sid, None)
            self.delays.pop(sid,None)
            self.deferred.discard(session['job_id'])
            return self.export(session, rows)

    def export(self, session, rows):
        try:
            session['checks'] = evidence.publish(self.root, session, rows, self.events(session['id']))
        except Exception as error:
            log.exception('Session export failed')
            session.update(status='failed', report_error=str(error))
        with self.runs.connect() as db:
            db.execute('UPDATE research_sessions SET status=?,payload=? WHERE id=?',
                       (session['status'], json.dumps(session), session['id']))
            discovery_memory.index(db, session)
        return session

    def recover(self):
        with self.runs.connect() as db:
            pending = db.execute("""SELECT payload FROM research_sessions
                WHERE status IN ('queued','running','draining') OR
                (json_extract(payload,'$.checks') IS NULL AND json_extract(payload,'$.report_error') IS NULL)""").fetchall()
        for raw, in pending:
            # A recovering parent can already have settled a queued child.
            session = self.get(json.loads(raw)['id'])
            if session.get('checks'):
                continue
            if 'night' in session:
                from . import night_run
                night_run.recover(self,session)
                continue
            if 'study' in session or 'validation' in session:
                self.studies.recover(self,session)
                continue
            sid = session['id']
            job = self.jobs.get(session['job_id'])
            if session['status'] not in ACTIVE:
                try:
                    rows = [] if session['verification_error'] else evidence.all_claims(self,session)
                except Exception as error:
                    session.update(status='failed', verification_error=str(error), reason='Lost child evidence')
                    rows = []
                self.export(session, rows)
                continue
            last_seen = self.events(sid)[-1]['at_utc']
            session.update(owner=self.owner, generation=session['generation']+1)
            with self.runs.connect() as db:
                save(db, session, 'recovered')
            if session.get('step')=='planning':
                if session.get('pending'):
                    self.planner.interrupted(self,session)
                elif session['status']!='queued' or session.get('stop_reason') or self.expired(session) or not self.enabled or now().isoformat()<last_seen:
                    self.settle(sid,session.get('planner_end') or 'interrupted_decision')
                else:
                    self.enqueue(session)
                continue
            if not job or job['status'] != 'interrupted':
                self.settle(sid)
                continue
            if now().isoformat() < last_seen:
                self.settle(sid, 'Clock moved backwards. Admission closed.')
                continue
            if session.get('stop_reason') or self.expired(session) or not self.enabled:
                self.settle(sid, session.get('stop_reason') or ('deadline' if self.enabled else 'disabled'))
                continue
            try:
                rows = evidence.claims(self.runs, session, job)
                if len(rows) != len(session['dispatches']):
                    raise ResearchConflict('Uncertain in-flight trial. No automatic replay.')
                if len(rows) == job['total_trials']:
                    self.jobs.update(job['id'], status='complete', stage='done', error=None, finished_at_utc=now().isoformat())
                    self.settle(sid)
                    continue
                self.jobs.resume(job['id'])
                session['status'] = 'queued'
                with self.runs.connect() as db:
                    save(db, session, 'continued', retained=len(rows))
                self.enqueue(session)
            except Exception as error:
                self.settle(sid, str(error))
