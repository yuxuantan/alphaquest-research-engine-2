"""Calendar admission only. No wakeup service, catch-up queue or model turns."""
from datetime import date, datetime, time, timedelta, timezone
import json
import logging
from uuid import UUID, uuid5
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Request
from pydantic import Field

from . import night_plan
from .optimization_cache import digest
from .planner_contract import Closed
from .research import ResearchConflict
from .session_errors import checked


router=APIRouter(prefix='/recurrence')
log=logging.getLogger(__name__)
UTC=timezone.utc


class Calendar(Closed):
    mandate: night_plan.Night
    zone: str = Field(max_length=80)
    local_time: str = Field(pattern=r'^(?:[01]\d|2[0-3]):[0-5]\d$')
    first_date: str = Field(pattern=r'^\d{4}-\d{2}-\d{2}$')
    expires: str = Field(pattern=r'^\d{4}-\d{2}-\d{2}$')
    starts: int = Field(ge=1,le=31)
    weekly_executions: int = Field(ge=1,le=910)
    weekly_work: int = Field(ge=1,le=400000)
    weekly_mib: int = Field(ge=1,le=14336)


class Enable(Closed):
    revision: str = Field(pattern='^[a-f0-9]{32}$')
    calendar: Calendar
    preview_sha256: str
    confirmed_executions: int
    confirmed_work: int


def migrate(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS night_calendars(
          id TEXT PRIMARY KEY, enabled INTEGER, approved TEXT, payload TEXT, seal TEXT);
        CREATE TABLE IF NOT EXISTS night_occurrences(
          revision TEXT, day TEXT, intended TEXT, reason TEXT, session_id TEXT,
          PRIMARY KEY(revision,day));
        INSERT OR IGNORE INTO session_schema VALUES (3);
    """)


def instant(day,clock,zone):
    local=datetime.combine(day,time.fromisoformat(clock))
    first=local.replace(tzinfo=zone,fold=0).astimezone(UTC)
    return first if first.astimezone(zone).replace(tzinfo=None)==local else None


def preview(owner,c):
    if not owner.enabled or owner.closing or c.mandate.planner!='offline':
        raise ResearchConflict('Recurring starts require enabled offline research.')
    try:
        zone=ZoneInfo(c.zone)
    except ZoneInfoNotFoundError as exc:
        raise ValueError('Use an installed IANA time zone.') from exc
    first,last=date.fromisoformat(c.first_date),date.fromisoformat(c.expires)
    if not 0<=(last-first).days<31 or last<datetime.now(zone).date():
        raise ValueError('Choose an unexpired range of at most 31 local dates.')
    plan=night_plan.validate(owner.state,c.mandate)[0]
    b=plan['budget']
    charges=dict(weekly_executions=b['executions'],weekly_work=b['prop_executions'],
                 weekly_mib=b['reserved_bytes']//(1024**2))
    if any(getattr(c,k)<v for k,v in charges.items()):
        raise ValueError('Rolling limits cannot fit one occurrence.')
    # Prior studies can only save work. The frozen protocol and upper bounds stay fixed.
    for branch in plan['night']['branches']:
        branch.pop('prior')
    plan.pop('preview_sha256')
    return dict(calendar=c.model_dump(),charges=charges,plan=plan,
        policy='First repeated minute only. Skip nonexistent, missed or busy starts. One local minute to admit. '
               'Expiry inclusive. Each launch reserves its full envelope for seven days, even after Stop.')


def enable(owner,body):
    with owner.lock:
        value=preview(owner,body.calendar)
        b=value['plan']['budget']
        if (digest(value)!=body.preview_sha256 or body.confirmed_executions!=b['executions']
                or body.confirmed_work!=b['prop_executions']):
            raise ResearchConflict('Changed recurrence approval.')
        with owner.runs.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('SELECT 1 FROM night_calendars WHERE enabled=1 OR id=?',(body.revision,)).fetchone():
                raise ResearchConflict('Revoke the current calendar and use a fresh revision.')
            db.execute('INSERT INTO night_calendars VALUES (?,1,?,?,?)',(body.revision,
                datetime.now(UTC).isoformat(),json.dumps(value),digest(value)))
    return dict(revision=body.revision,enabled=True)


def bind(db,event,sid):
    if not db.execute('SELECT 1 FROM night_calendars WHERE id=? AND enabled=1',(event['revision'],)).fetchone():
        raise ResearchConflict('Recurrence revoked.')
    db.execute('INSERT INTO night_occurrences VALUES (?,?,?,?,?)',
               (event['revision'],event['day'],event['intended'],'started',sid))


def busy(owner):
    with owner.runs.connect() as db:
        if db.execute("SELECT 1 FROM research_sessions WHERE status IN ('queued','running','draining')").fetchone():
            return True
        if db.execute("SELECT 1 FROM optimizations WHERE json_extract(payload,'$.status') IN ('queued','running')").fetchone():
            return True
        if db.execute("SELECT 1 FROM mechanic_job_attempts WHERE status IN ('queued','running')").fetchone():
            return True
    with owner.state.prop_analyses.connect() as db:
        if db.execute("SELECT 1 FROM analyses WHERE status IN ('queued','running')").fetchone():
            return True
        if db.execute("""SELECT 1 FROM workflow_prop_simulations
                         WHERE json_extract(payload,'$.preparation.status') IN ('queued','running')""").fetchone():
            return True
    runtime=owner.state.prop_analyses.runtime
    with runtime.condition:
        return bool(runtime.occupied)


def check(owner,at):
    from .session_plan import Start
    with owner.runs.connect() as db:
        row=db.execute('SELECT id,approved,payload,seal FROM night_calendars WHERE enabled=1').fetchone()
        if not row:
            return
        revision,approved,raw,seal=row
        value=json.loads(raw)
        if digest(value)!=seal or at.isoformat()<approved:
            raise ResearchConflict('Calendar seal or clock changed.')
        c=Calendar(**value['calendar'])
        zone=ZoneInfo(c.zone)
        local=at.astimezone(zone).replace(tzinfo=None)
        last=date.fromisoformat(c.expires)
        done={d for d, in db.execute('SELECT day FROM night_occurrences WHERE revision=?',(revision,))}
    day=date.fromisoformat(c.first_date)
    while day<=min(last,local.date()):
        stamp=day.isoformat()
        instant_utc=instant(day,c.local_time,zone)
        if stamp not in done and (instant_utc<=at if instant_utc else
                                datetime.combine(day,time.fromisoformat(c.local_time))<=local):
            reason='nonexistent'
            when=instant_utc and instant_utc.isoformat()
            if instant_utc:
                reason='missed'
                if when>=approved and at-instant_utc<timedelta(minutes=1):
                    reason='busy'
                    if not busy(owner):
                        with owner.runs.connect() as db:
                            count=db.execute('SELECT count(*) FROM night_occurrences WHERE revision=? AND session_id IS NOT NULL',
                                             (revision,)).fetchone()[0]
                            values=db.execute("""SELECT c.payload FROM night_occurrences o JOIN night_calendars c
                                ON c.id=o.revision WHERE o.session_id IS NOT NULL AND o.intended>?""",
                                ((at-timedelta(days=7)).isoformat(),)).fetchall()
                        prior=[json.loads(r)['charges'] for r, in values]
                        reason='cap'
                        if count<c.starts and all(sum(v[k] for v in prior)+n<=getattr(c,k) for k,n in value['charges'].items()):
                            reason='admission_closed'
                            try:
                                if digest(preview(owner,c))==seal:
                                    p=night_plan.validate(owner.state,c.mandate)[0]
                                    owner.start(Start(request_id=uuid5(UUID(revision),stamp),mandate=c.mandate,
                                        preview_sha256=p['preview_sha256'],confirmed_executions=p['budget']['executions']),
                                        occurrence=dict(revision=revision,day=stamp,intended=when))
                                    return
                            except (ValueError,ResearchConflict,KeyError,OSError):
                                log.warning('Recurring research admission closed')
            with owner.runs.connect() as db:
                db.execute('INSERT OR IGNORE INTO night_occurrences VALUES (?,?,?,?,NULL)',(revision,stamp,when,reason))
        day+=timedelta(days=1)
    if local.date()>last:
        with owner.runs.connect() as db:
            db.execute('UPDATE night_calendars SET enabled=0 WHERE id=?',(revision,))


def tick(owner,at):
    if owner.enabled and not owner.closing:
        try:
            check(owner,at)
        except Exception:
            log.exception('Calendar reconciliation blocked')


@router.post('/preview')
def prepare(request:Request,body:Calendar):
    value=checked(preview,request.app.state.sessions,body)
    return dict(value,preview_sha256=digest(value))


@router.post('')
def approve(request:Request,body:Enable):
    return checked(enable,request.app.state.sessions,body)


@router.get('')
def history(request:Request):
    with request.app.state.sessions.runs.connect() as db:
        rows=db.execute('SELECT id,enabled,payload FROM night_calendars ORDER BY approved DESC LIMIT 20').fetchall()
        return [dict(revision=key,enabled=bool(active),calendar=json.loads(raw)['calendar'],
                     occurrences=[dict(day=d,intended=t,reason=r,session_id=s) for d,t,r,s in db.execute(
                         'SELECT day,intended,reason,session_id FROM night_occurrences WHERE revision=? ORDER BY day',(key,))])
                for key,active,raw in rows]


@router.post('/{revision}/revoke')
def revoke(request:Request,revision:UUID):
    owner=request.app.state.sessions
    with owner.lock,owner.runs.connect() as db:
        db.execute('UPDATE night_calendars SET enabled=0 WHERE id=?',(revision.hex,))
    return dict(enabled=False)
