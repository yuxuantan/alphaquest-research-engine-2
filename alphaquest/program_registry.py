"""Portable development-only inventory. Local truth stays in sealed research sessions."""
from datetime import date
import json
from typing import Literal, Annotated

from pydantic import Field, model_validator

from . import market_discovery, session_evidence
from .optimization_cache import digest
from .planner_contract import Closed
from .research import ResearchConflict

Hash = Annotated[str, Field(pattern=r'^[0-9a-f]{64}$')]


class Attempt(Closed):
    session: str = Field(pattern=r'^[0-9a-f]{32}$')
    source: Hash
    symbol: Literal['MNQ', 'NQ']
    first: str = Field(pattern=r'^\d{4}-\d{2}-\d{2}$')
    last: str = Field(pattern=r'^\d{4}-\d{2}-\d{2}$')
    paths: list[Hash | None] = Field(default_factory=list,max_length=3)
    family: Literal['breakout','rejection','vwap','orb','reclaim','pivot','momentum','impulse','reversion','compression',
                    'sweep','pullback','clock','participation','structure','relative']
    rule: Hash
    group: Hash
    variants: list[Hash] = Field(min_length=3,max_length=3)
    fit: int = Field(ge=0,le=120)
    outcome: Literal['positive','nonpositive','sparse','incomplete']
    seal: Hash

    @model_validator(mode='after')
    def validate_dates(self):
        if date.fromisoformat(self.first)>date.fromisoformat(self.last) or len(set(self.variants))!=3:
            raise ValueError('Invalid inventory interval or variation list.')
        return self


class Inventory(Closed):
    version: Literal['market-inventory-v1']
    rows: list[Attempt] = Field(max_length=50000)
    sha256: Hash


def migrate(db):
    db.execute('CREATE TABLE IF NOT EXISTS research_imported_attempts (id TEXT PRIMARY KEY, payload TEXT NOT NULL)')


def key(row):
    return digest([row[k] for k in ('session','fit','family','rule')])


def entry(s, family, rule, group, values, outcome, fit=0, paths=None):
    scope=s['night']['scope']
    days=scope['sessions']
    return Attempt(session=s['id'],source=scope['sha256'],symbol=scope['symbol'],
        first=days[0],last=days[-1],family=family,rule=rule,group=digest(group),
        variants=[digest([rule,v]) for v in values],outcome=outcome,
        fit=fit,paths=paths or [],seal=s['checks']['report.json']).model_dump()


def local(owner):
    with owner.runs.connect() as db:
        ids=db.execute("""SELECT id FROM research_sessions WHERE
            json_extract(payload,'$.plan.role')='development_only' AND
            (json_extract(payload,'$.action')='market_research' OR
            json_extract(payload,'$.night.audit.version') IN ('nested-sequence-v1','offline-qualification-v1')) ORDER BY rowid""").fetchall()
    for sid, in ids:
        s=owner.get(sid)
        if s['plan']['oos_start'] or s['plan']['oos_end']:
            raise ResearchConflict('Assessment in development inventory.')
        session_evidence.read(owner,s)
        n=s['night']
        if 'audit' in n:
            if 'qualification' in n:
                from .qualification_rules import rule as compile_rule
            else:
                from .program_synthesis import compile_rule
            for event in owner.events(sid):
                if event['event']!='discovery_pair':
                    continue
                details=event
                fit=details['fit']
                record=s['records'].get('assessment',{}).get('observed',{})
                outcomes=record.get('fits',[])
                for family,design in details['choices'].items():
                    rule=compile_rule(family,design)
                    outcome='incomplete'
                    paths=[]
                    if fit<len(outcomes):
                        outcome=outcomes[fit]['outcomes'][rule['rule']]
                        paths=[r['training_path'] for r in outcomes[fit]['candidates'] if r['rule']==rule['rule']]
                    yield entry(s,family,rule['rule'],[family,rule.get('overrides',rule)['long']],
                                rule['values'],outcome,fit,paths)
            continue
        for family,rule in n['families'].items():
            attempted=False
            paths=[]
            for stage in (family,family+'_stress'):
                r=s['records'].get(stage,{})
                if 'child' not in r:
                    if r.get('uncertain') or r.get('executions'):
                        raise ResearchConflict('Unresolved grid in research inventory.')
                    continue
                child=owner.get(r['child'])
                if (child.get('parent_night')!=sid or child.get('market_batch')!=stage
                        or child['scope']!=n['scope'] or child['engine']!=s['engine']
                        or r.get('seal',child['checks']['report.json'])!=child['checks']['report.json']):
                    raise ResearchConflict('Prior market grid changed.')
                report=session_evidence.read(owner,child)
                if stage.endswith('_stress') and child['status']=='complete':
                    from .market_metrics import trades
                    scope=n['scope']
                    cutoff=scope['months'][scope.get('training_months',4)]
                    train=[d for d in scope['sessions'] if d[:7]<cutoff]
                    for trial in sorted(report['trials'],key=lambda r:r['trial']):
                        daily=dict.fromkeys(train,0)
                        for day,_,_,amount in trades(owner.runs.root,trial,scope['sessions']):
                            if day in daily:
                                daily[day]+=int(amount*100)
                        paths.append(digest(daily) if any(daily.values()) else None)
                attempted |= bool(child['dispatches'])
            if attempted:
                base,=[b for b in n['branches'] if b['stage']==family]
                early=market_discovery.early_result(s['records'].get('ranking',{}),family)
                params=rule['overrides']
                group=[family,params.get('long',params.get('trade_longs',params.get('mo_allow_long')))]
                yield entry(s,family,market_discovery.identity(base),group,rule['values'],early['outcome'],paths=paths)


def collect(owner):
    rows={key(r):r for r in local(owner)}
    with owner.runs.connect() as db:
        for ident,raw in db.execute('SELECT id,payload FROM research_imported_attempts ORDER BY id'):
            row=Attempt.model_validate_json(raw).model_dump()
            if ident!=key(row) or rows.setdefault(ident,row)!=row:
                raise ResearchConflict('Conflicting imported inventory.')
    return rows


def transfer(owner, incoming=None):
    with owner.lock:
        if not owner.enabled:
            raise ResearchConflict('Research disabled.')
        with owner.runs.connect() as db:
            if db.execute("SELECT 1 FROM research_sessions WHERE status IN ('queued','running','draining')").fetchone():
                raise ResearchConflict('Wait for the active session to settle.')
        rows=collect(owner)
        if incoming is not None:
            supplied=incoming.model_dump()['rows']
            if digest(supplied)!=incoming.sha256:
                raise ResearchConflict('Inventory checksum changed.')
            count=len(rows)
            with owner.runs.connect() as db:
                db.execute('BEGIN IMMEDIATE')
                for row in supplied:
                    ident=key(row)
                    if rows.setdefault(ident,row)!=row:
                        raise ResearchConflict('An attempt already has a different outcome.')
                    if len(rows)>50000:
                        raise ResearchConflict('Portable inventory limit exceeded.')
                    db.execute('INSERT OR IGNORE INTO research_imported_attempts VALUES (?,?)',(ident,json.dumps(row)))
            return dict(added=len(rows)-count,total=len(rows))
        items=list(rows.values())
        return dict(version='market-inventory-v1',rows=items,sha256=digest(items))


def summary(owner,scope):
    rows=list(collect(owner).values())
    days=scope['sessions']
    overlap=[r for r in rows if r['first']<=days[-1] and r['last']>=days[0]]
    similar={}
    behavior={}
    for row in rows:
        similar.setdefault(row['group'],set()).add(row['rule'])
        for variant,path in zip(row['variants'],row['paths']):
            if path:
                behavior.setdefault(path,set()).add(variant)
    return dict(similar=[sorted(v) for v in similar.values() if len(v)>1],
                identical_daily=[sorted(v) for v in behavior.values() if len(v)>1],
                attempts=len(rows),variations=3*len(rows),unique=len({r['rule'] for r in rows}),
                sources=len({r['source'] for r in rows}),overlapping=len(overlap),
                failures=sum(r['outcome'] in ('nonpositive','sparse') for r in rows),
                incomplete=sum(r['outcome']=='incomplete' for r in rows),
                groups=len({r['group'] for r in rows}),sha256=digest(rows),
                excluded=sorted({r['rule'] for r in overlap}))
