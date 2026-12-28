"""Sealed session publication and development-only lookup for event measurements."""
import csv
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, BadZipFile

from .optimization_cache import digest
from .prop.store import seal_report, sealed_checks
from .research import ResearchConflict
from . import recipe_report

VERSION = 'event-study-evidence-v1'
EVALUATION = 'fixed-validation-evidence-v1'
TABLES = dict(executions=['fold','role','configuration'],outcomes=['fold','status'])
COLUMNS = dict(events=['event','day','horizon'], matches=['event','day','at'],
               exclusions=['day','reason'], sessions=['day','role','block'])


def migrate(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS event_studies(
            session_id TEXT PRIMARY KEY REFERENCES research_sessions(id),
            role TEXT NOT NULL, source TEXT NOT NULL, experiment TEXT NOT NULL,
            parent TEXT, seal TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS study_lookup ON event_studies(role,source,experiment);
        CREATE INDEX IF NOT EXISTS study_parent ON event_studies(role,source,parent);
        CREATE TABLE IF NOT EXISTS event_publication(
            session_id TEXT PRIMARY KEY REFERENCES research_sessions(id), payload TEXT NOT NULL);
        INSERT OR IGNORE INTO session_schema VALUES (4);
    """)


def projection(summary, study):
    """Offline only. Never added to the M3 wire format."""
    result = summary['result']
    p = summary['primary']
    return dict(version='development-event-facts-v1', role='development', source='S1', remaining=0,
                action={'rejected':'skip_repeat','advance':'review_only','inconclusive':'hold'}[result],
                result=result, reason=summary['reason'], events=p['events'], pairs=p['pairs'],
                minimum_pairs=study['policy']['blocks']*study['policy']['minimum_pairs_per_block'],
                cost_points=study['costs']['points'],
                facts=[dict(claim=f'E{i}', metric=key, mean_points=p[key].get('mean'), count=p[key]['count'])
                       for i,key in enumerate(('net','control_net','difference','stressed'),1)])


def write_report(owner, session, checkpoint):
    if digest(checkpoint)!=session['checkpoint_sha256']:
        raise ResearchConflict('Study publication checkpoint changed.')
    sid = session['id']
    summary = checkpoint.get('summary')
    report = dict(version=VERSION, session=session, ledger=owner.events(sid), summary=summary,
                  local_projection=projection(summary,session['study']) if summary and 'recipe' not in session and 'validation' not in session else None,
                  conclusion='Synthetic development only. Reference moves do not establish fills, trading edge or qualification.')
    if 'validation' in session:
        report.update(version=EVALUATION,conclusion=session['validation']['scope'])
    if 'recipe' in session:
        report.update(version=recipe_report.VERSION,
                      conclusion='Exploratory synthetic native replay only. No campaign, sizing or parity approval.')
    if session.get('reuse'):
        report['original'] = session['reuse']
    owner.root.mkdir(exist_ok=True)
    destination = owner.root/sid
    with TemporaryDirectory(dir=owner.root) as temp:
        stage = Path(temp)/'export'
        stage.mkdir()
        if 'recipe' in session:
            recipe_report.stage(stage,checkpoint,session)
        for name, rows in checkpoint.get('tables',{}).items():
            first = (TABLES if 'validation' in session else COLUMNS)[name]
            columns = first+sorted({k for r in rows for k in r}-set(first))
            with (stage/(name+'.csv')).open('w',newline='',encoding='utf-8') as target:
                writer = csv.DictWriter(target, fieldnames=columns)
                writer.writeheader()
                writer.writerows(rows)
        seal_report(stage,report,sid,session['finished_at_utc'],size_limit_bytes=session['budget']['report_bytes']//3)
        if destination.exists():
            # Power loss after rename but before catalogue attachment.
            if (destination/'report.json').read_bytes() != (stage/'report.json').read_bytes():
                raise ResearchConflict('Different terminal report already exists.')
            verify_files(destination,report)
        else:
            stage.rename(destination)
        return sealed_checks(destination)


def verify_files(path,report):
    columns = TABLES if report['version']==EVALUATION else COLUMNS
    with ZipFile(path/'analysis.zip') as archive:
        if sorted(archive.namelist()) != sorted(['report.json',*report['files']]):
            raise ResearchConflict('Study archive membership changed.')
        for name in archive.namelist():
            if name!='report.json' and name not in (recipe_report.FILES if 'recipe' in report['session'] else {k+'.csv' for k in columns}):
                raise ResearchConflict('Unknown study artifact.')
            content = (path/name).read_bytes()
            if archive.read(name)!=content or (name!='report.json' and
                    sha256(content).hexdigest()!=report['files'][name]['sha256']):
                raise ResearchConflict('Study artifact changed.')


def read(owner,session):
    path = owner.root/session['id']
    try:
        if not session.get('checks') or sealed_checks(path)!=session['checks']:
            raise ResearchConflict('Missing or changed study seal.')
        report = json.loads((path/'report.json').read_bytes())
        expected = EVALUATION if 'validation' in session else recipe_report.VERSION if 'recipe' in session else VERSION
        if (report['version']!=expected or report['ledger']!=owner.events(session['id'])
                or report['session']!={k:v for k,v in session.items() if k!='checks'}):
            raise ResearchConflict('Study differs from its catalogue.')
        verify_files(path, report)
        return report
    except (KeyError, OSError, TypeError, ValueError, BadZipFile) as error:
        raise ResearchConflict('Study evidence unavailable or damaged.') from error


def predecessor(owner,dataset,trigger):
    """A change in horizon, timing or costs is linked, even across builds. No old verdict."""
    from .event_plan import ROLE, scope
    scope(owner.state,dataset)
    with owner.runs.connect() as db:
        prior = db.execute("""SELECT e.session_id,e.seal FROM event_studies e
            JOIN research_sessions s ON s.id=e.session_id WHERE e.role=? AND e.source=?
            AND json_extract(s.payload,'$.study.trigger')=?
            AND json_extract(s.payload,'$.reuse') IS NULL ORDER BY e.rowid DESC LIMIT 1""",
            (ROLE,dataset['sha256'],trigger)).fetchone()
    if prior:
        sid,seal = prior
        saved = owner.get(sid)
        if (saved['study']['source']!=dataset['sha256'] or saved['study']['role']!=ROLE or
                saved['checks']['report.json']!=seal):
            raise ResearchConflict('Prior study identity changed.')
        return dict(id=sid,seal=seal,rule_id=saved['study']['rule_id'])


def lookup(owner, dataset, experiment=None, parent=None):
    from .event_plan import ROLE, scope
    scope(owner.state,dataset)
    where, value = ('experiment',experiment) if experiment else ('parent',parent)
    with owner.runs.connect() as db:
        rows = db.execute(f'''SELECT session_id,seal FROM event_studies
            WHERE role=? AND source=? AND {where}=? ORDER BY rowid LIMIT 20''',
            (ROLE,dataset['sha256'],value)).fetchall()
    items = []
    for sid, seal in rows:
        saved = owner.get(sid)
        study = saved['study']
        if (study['role']!=ROLE or study['source']!=dataset['sha256'] or saved['checks']['report.json']!=seal
                or (experiment and saved['experiment_sha256']!=experiment)
                or (parent and (saved['parent'] or {}).get('revision')!=parent)):
            raise ResearchConflict('Development evidence binding changed.')
        report = read(owner,saved)
        if saved['status']=='complete':
            if saved.get('reuse'):
                if parent:
                    original = lookup(owner,dataset,experiment=saved['experiment_sha256'])
                    if original and original[0]==saved['reuse'] and original[0] not in items:
                        items.append(original[0])
                continue
            items.append(dict(id=sid,seal=seal,projection=report['local_projection']))
            if experiment:
                break
    return items
