"""Operator evidence checks and optional observation on the portal's existing tick."""
from datetime import datetime
from hashlib import sha256
import json
import time

from . import session_evidence
from .optimization_cache import digest
from .research import ResearchConflict


def migrate(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS research_observations(
            session_id TEXT PRIMARY KEY REFERENCES research_sessions(id),
            status TEXT, payload TEXT, seal TEXT);
        CREATE TABLE IF NOT EXISTS research_heartbeats(
            session_id TEXT REFERENCES research_observations(session_id),
            sequence INTEGER, payload TEXT, PRIMARY KEY(session_id,sequence));
    """)


def save(db,sid,value):
    db.execute("""INSERT INTO research_observations VALUES (?,?,?,?)
                  ON CONFLICT(session_id) DO UPDATE SET status=excluded.status,
                  payload=excluded.payload,seal=excluded.seal""",
               (sid,value['status'],json.dumps(value),digest(value)))


def append(db, sid, value, owner, now, clock):
    # Keep the original summary format readable. Each observation commits the
    # sample and its chain head together, independently of the morning seal.
    sequence = value.get('sequence',0) + 1
    point = dict(session=sid,sequence=sequence,owner=owner,utc=now.isoformat(),
                 monotonic=clock,status=value['status'],previous=value.get('head'))
    value.update(sequence=sequence,head=digest(point))
    save(db,sid,value)
    db.execute('INSERT INTO research_heartbeats VALUES (?,?,?)',(sid,sequence,json.dumps(point)))


def begin(db,s):
    seconds=s['mandate'].get('observe_seconds',0) if s['action']=='research_program' else s['mandate']['duration_seconds']
    if seconds:
        clock=time.monotonic()
        value=dict(owner=s['owner'],start=s['created_at_utc'],last=s['created_at_utc'],
            monotonic=clock,duration=seconds,samples=1,elapsed=0,max_gap=0,status='observing')
        append(db,s['id'],value,s['owner'],datetime.fromisoformat(value['start']),clock)


def sample(v,owner,now,clock):
    elapsed=clock-v['monotonic']
    wall=(now-datetime.fromisoformat(v['start'])).total_seconds()
    gap=elapsed-v['elapsed']
    if owner!=v['owner'] or gap<0 or gap>90 or abs(wall-elapsed)>5:
        return dict(v,status='interrupted',reason='Restart, clock change or missing heartbeat.')
    return dict(v,elapsed=elapsed,last=now.isoformat(),samples=v['samples']+1,max_gap=max(v['max_gap'],gap),
                status='observed' if min(wall,elapsed)>=v['duration'] else 'observing')


def tick(owner,now):
    clock=time.monotonic()
    if clock<owner.observation_check:
        return
    owner.observation_check=clock+5
    with owner.runs.connect() as db:
        rows=db.execute("SELECT session_id,payload,seal FROM research_observations WHERE status='observing'").fetchall()
        for sid,raw,seal in rows:
            value=json.loads(raw)
            if digest(value)!=seal:
                raise ResearchConflict('Observation ledger changed.')
            current=sample(value,owner.owner,now,clock)
            if 'head' in value:
                append(db,sid,current,owner.owner,now,clock)
            else:
                save(db,sid,current)  # historical observations have no raw samples


def history(db,sid,observation):
    previous=None
    points=[]
    for i,(raw,) in enumerate(db.execute(
            'SELECT payload FROM research_heartbeats WHERE session_id=? ORDER BY sequence',(sid,)),1):
        point=json.loads(raw)
        if point['previous']!=previous or point['session']!=sid or point['sequence']!=i:
            raise ResearchConflict('Heartbeat sequence changed.')
        previous=digest(point)
        points.append(point)
    if previous!=observation.get('head') or len(points)!=observation.get('sequence',0):
        raise ResearchConflict('Heartbeat history changed.')
    return points


def inspect(owner,sid):
    return inspect_session(owner, sid, owner.get(sid))


def inspect_session(owner, sid, s):
    """Verify the same catalogue snapshot used by the caller."""
    if s['id'] != sid:
        raise ResearchConflict('Wrong program identity.')
    if s['action']!='research_program':
        raise ValueError('Expected a research program.')
    with owner.runs.connect() as db:
        db.execute('BEGIN')
        row=db.execute('SELECT payload,seal,status FROM research_observations WHERE session_id=?',(sid,)).fetchone()
        observation=json.loads(row[0]) if row else None
        if bool(row)!=bool(s['mandate']['observe_seconds']) or row and (
                digest(observation)!=row[1] or observation['status']!=row[2]):
            raise ResearchConflict('Missing or changed observation ledger.')
        if observation and 'head' in observation:
            history(db,sid,observation)
    out=dict(session=sid,status=s['status'],observation=observation,release=False,
             blockers=['Requires separate operator release and review of three actual eight-hour cases, '
                       'next-night operation and human timing.'])
    if not s.get('checks'):
        return dict(out,integrity='pending',operational=False)
    session_evidence.read(owner,s)
    if 'audit' in s['night']:
        a=s['records'].get('assessment',{})
        u=s['usage']
        paths=a.get('calibration',a.get('nulls',[]))
        if 'qualification' in s['night']:
            from .qualification_plan import verify
            verify(s)
        count=sum(r['executions'] for r in paths)+a.get('observed',{}).get('executions',0)
        reconciled=(count==u['verified'] and count+u['uncertain']+u['released']==s['budget']['executions'])
        complete=s['status']=='complete' and len(paths)==s['budget'].get('paths',s['mandate'].get('null_runs'))
        out.update(integrity='verified',verified=count,reconciled=reconciled,
                   operational=complete and reconciled and not u['overrun_seconds'],grids=0,phases=0,
                   seal=s['checks']['report.json'],elapsed_window=False,
                   blockers=['Research diagnostics only. No release approval.'])
        return out
    verified=units=phases=grids=0
    try:
        for key,r in s['records'].items():
            if not key.startswith('round_') or 'child' not in r:
                continue
            child=owner.get(r['child'])
            session_evidence.read(owner,child)
            if child.get('parent_night')!=sid or child['checks']['report.json']!=r.get('seal'):
                raise ResearchConflict('Round evidence changed.')
            units+=child['usage']['economic_units_reserved']
            for item in child['records'].values():
                if 'child' in item:
                    grid=owner.get(item['child'])
                    session_evidence.read(owner,grid)
                    if grid.get('parent_night')!=child['id'] or grid['checks']['report.json']!=item.get('seal'):
                        raise ResearchConflict('Grid evidence changed.')
                    grids+=1
                    verified+=grid['usage']['verified']
                for p in item.get('proofs',[]):
                    folder=owner.state.prop_analyses.root/p['id']
                    for file,field in [('analysis.zip','archive_sha256'),('report.json','sha256')]:
                        with (folder/file).open('rb') as stream:
                            h=sha256()
                            for block in iter(lambda:stream.read(1048576),b''):
                                h.update(block)
                            if h.hexdigest()!=p[field]:
                                raise ResearchConflict('Phase export changed.')
                    phases+=1
    except (OSError,KeyError,TypeError,ValueError) as error:
        raise ResearchConflict('Unable to verify linked program evidence.') from error
    u,b=s['usage'],s['budget']
    reconciled=(verified==u['verified'] and verified+u['uncertain']+u['released']==b['executions']
                and units==u['economic_units_reserved']<=b['prop_executions'] and u['calls']<=b['calls'])
    operational=(reconciled and s['status']=='complete' and verified==b['executions'] and
                 not u['overrun_seconds'] and not u['unknown_turns'] and
                 (not observation or observation['status']=='observed'))
    return dict(out,integrity='verified',operational=operational,reconciled=reconciled,
                seal=s['checks']['report.json'],grids=grids,verified=verified,phases=phases,
                elapsed_window=bool(operational and observation and observation['duration']==28800))
