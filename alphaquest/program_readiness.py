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
    """)


def save(db,sid,value):
    db.execute('INSERT OR REPLACE INTO research_observations VALUES (?,?,?,?)',
               (sid,value['status'],json.dumps(value),digest(value)))


def begin(db,s):
    seconds=s['mandate']['observe_seconds']
    if seconds:
        save(db,s['id'],dict(owner=s['owner'],start=s['created_at_utc'],last=s['created_at_utc'],
            monotonic=time.monotonic(),duration=seconds,samples=1,elapsed=0,max_gap=0,status='observing'))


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
            save(db,sid,sample(value,owner.owner,now,clock))


def inspect(owner,sid):
    s=owner.get(sid)
    if s['action']!='research_program':
        raise ValueError('Expected a research program.')
    with owner.runs.connect() as db:
        row=db.execute('SELECT payload,seal FROM research_observations WHERE session_id=?',(sid,)).fetchone()
    observation=json.loads(row[0]) if row else None
    if bool(row)!=bool(s['mandate']['observe_seconds']) or row and digest(observation)!=row[1]:
        raise ResearchConflict('Missing or changed observation ledger.')
    out=dict(session=sid,status=s['status'],observation=observation,release=False,
             blockers=['Requires separate operator release and review of three actual eight-hour cases, '
                       'next-night operation and human timing.'])
    if not s.get('checks'):
        return dict(out,integrity='pending',operational=False)
    session_evidence.read(owner,s)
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
