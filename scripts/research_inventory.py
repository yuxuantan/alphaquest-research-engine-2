"""Offline checks for closed AlphaQuest development workspaces. No store constructors."""
from contextlib import closing
from hashlib import file_digest, sha256
import json
import re
import sqlite3
from types import SimpleNamespace
from zipfile import ZipFile

from alphaquest import program_registry, research_access, research_handoff, session_evidence
from alphaquest.optimization import OptimizationStore
from alphaquest.optimization_cache import artifact_paths, artifacts, digest
from alphaquest.prop.store import sealed_checks
from alphaquest.research_sessions import Sessions


HANDOFF = {'report.json', 'after.json', 'readiness.json', 'review.json', 'handoff.zip', 'SHA256SUMS.txt'}
CATALOGUES = ('datasets.sqlite3', 'backtests.sqlite3', 'prop_analyses/catalog.sqlite3')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def checksum(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def readonly(path):
    # Only after fencing the closed root and ruling out journals and WAL sidecars.
    conn = sqlite3.connect(path.resolve().as_uri()+'?mode=ro&immutable=1', uri=True)
    conn.execute('PRAGMA trusted_schema=OFF')
    return closing(conn)


def admission(root):
    with readonly(root/CATALOGUES[2]) as db:
        require(not db.execute('SELECT 1 FROM research_holdout_reservations LIMIT 1').fetchone(),
                'Holdout reservations are outside this development backup.')
        require(not db.execute('SELECT 1 FROM workflow_prop_simulations LIMIT 1').fetchone(),
                'Portal Prop Sim recovery is outside this development backup.')
        require(not db.execute("SELECT 1 FROM analyses WHERE status NOT IN ('complete','failed','cancelled','stopped')").fetchone(),
                'Unsettled analysis.')
    with readonly(root/CATALOGUES[1]) as db:
        for query in (
            "SELECT 1 FROM research_sessions WHERE status NOT IN ('complete','cancelled','failed','blocked')",
            "SELECT 1 FROM optimizations WHERE coalesce(json_extract(payload,'$.status'),'') NOT IN ('complete','failed','cancelled','stopped')",
            "SELECT 1 FROM night_calendars WHERE enabled",
            "SELECT 1 FROM research_observations WHERE status IN ('running','queued','active','pending','observing')",
            "SELECT 1 FROM mechanic_job_attempts WHERE status IN ('running','queued')",
            "SELECT 1 FROM oos_attempts",
            "SELECT 1 FROM research_plans WHERE json_extract(payload,'$.oos_start') IS NOT NULL",
            "SELECT 1 FROM research_sessions WHERE json_extract(payload,'$.plan.oos_start') IS NOT NULL",
        ):
            require(not db.execute(query+' LIMIT 1').fetchone(),
                    f"Unsettled work, enabled calendar or OOS record in {query.split()[3]}.")
    with readonly(root/CATALOGUES[0]) as db:
        for raw, in db.execute('SELECT metadata FROM datasets'):
            require(not json.loads(raw).get('tick_data'), 'External tick dependencies require separate preservation.')


def identifier(value):
    require(re.fullmatch('[a-zA-Z0-9_-]+', value), 'Unsafe catalogue identifier.')
    return value


class SavedRuns:
    def __init__(self, root):
        self.root = root/'backtest_runs'

    def connect(self):
        return readonly(self.root.parent/'backtests.sqlite3')

    def get(self, run_id):
        with self.connect() as db:
            row = db.execute('SELECT manifest FROM runs WHERE id=?', (run_id,)).fetchone()
        return json.loads(row[0]) if row else None


class SavedSessions:
    get = Sessions.get
    events = Sessions.events

    def __init__(self, root):
        self.root = root/'research_sessions'
        self.runs = SavedRuns(root)
        self.jobs = SimpleNamespace(get=lambda key: OptimizationStore.get(self, key))


def datasets(root):
    sources = {}
    with readonly(root/CATALOGUES[0]) as db:
        for key, expected, raw, inline in db.execute('SELECT id,sha256,metadata,csv FROM datasets ORDER BY id'):
            d = json.loads(raw)
            h = sha256(inline or b'')
            size = len(inline or b'')
            chunks = db.execute('SELECT ordinal,data FROM dataset_chunks WHERE dataset_id=? ORDER BY ordinal', (key,))
            for i, (ordinal, data) in enumerate(chunks):
                require(not inline and i == ordinal, 'Broken dataset chunk sequence.')
                h.update(data)
                size += len(data)
            require(d['id'] == key and h.hexdigest() == expected == d['sha256'] and size == d['bytes'],
                    'Dataset bytes differ from the saved source.')
            sources[key] = dict(sha256=expected, bars=d['row_count'])
        for key, payload, expected in db.execute('SELECT dataset_id,payload,sha256 FROM dataset_session_inventory'):
            require(key in sources and sha256(payload.encode()).hexdigest() == expected, 'Session inventory changed.')
    return sources


def check_handoff(workspace, sources):
    if not (workspace/'handoff.zip').is_file():
        require(not any((workspace/name).exists() for name in HANDOFF), 'Incomplete handoff.')
        return None
    require(all((workspace/name).is_file() for name in HANDOFF), 'Missing handoff file.')
    archive = workspace/'handoff.zip'
    require(checksum(archive) == (workspace/'SHA256SUMS.txt').read_text().split()[0], 'Changed handoff ZIP.')
    with ZipFile(archive) as z:
        for name in ('report.json','readiness.json','after.json'):
            require(z.read(name) == (workspace/name).read_bytes(), 'Handoff record changed.')
        receipt = json.loads((workspace/'review.json').read_bytes())
        r = receipt['review']
        body = research_handoff.Handoff(dataset_id=r['dataset_id'], development_only=True,
            report=z.read('report.json').decode(), readiness=json.loads(z.read('readiness.json')),
            inventory=json.loads(z.read('after.json')))
        session, _, incoming, earlier = research_handoff.verified_reference(body)
        with z.open('development.csv') as stream:
            raw = file_digest(stream, 'sha256').hexdigest()
        require(digest(r) == receipt['review_sha256'] and r['session'] == session['id']
                and r['report_sha256'] == session['checks']['report.json']
                and r['inventory_sha256'] == body.inventory.sha256 and r['earlier'] == earlier
                and r['total'] == len(incoming) and r['variations'] == 3*len(incoming)
                and sources[r['dataset_id']] == dict(sha256=raw, bars=r['source']['bars'])
                and raw == session['plan']['source_sha256'] == r['source']['sha256'], 'Handoff receipt mismatch.')
    return dict(reviewed=len(incoming), receipt=receipt['review_sha256'])


def inventory(workspace):
    root = workspace/'library'
    admission(root)
    tables = {}
    for path in sorted(root.rglob('*.sqlite3')):
        with readonly(path) as db:
            require(db.execute('PRAGMA integrity_check').fetchall() == [('ok',)]
                    and not db.execute('PRAGMA foreign_key_check').fetchone(), 'Damaged database.')
            names = db.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()
            counts = {}
            for name, in names:
                identifier(name)
                counts[name] = db.execute(f'SELECT count(*) FROM "{name}"').fetchone()[0]
            tables[path.relative_to(root).as_posix()] = counts
    sources = datasets(root)
    owner = SavedSessions(root)
    sessions, reports = {}, {}
    with owner.runs.connect() as db:
        for key, raw in db.execute('SELECT id,manifest FROM runs'):
            record = json.loads(raw)
            require(identifier(key) == record['id'], 'Run identity mismatch.')
            paths = artifact_paths(owner.runs.root, record)
            require(all(p.resolve().is_relative_to(root.resolve()) for p in paths.values()), 'External run dependency.')
            reports[key] = digest(artifacts(owner.runs.root, record))
        for key, status in db.execute('SELECT id,status FROM research_sessions ORDER BY rowid'):
            session = owner.get(identifier(key))
            require(session['id'] == key and session['status'] == status, 'Session identity mismatch.')
            require(not session.get('pending'), 'Unresolved session action.')
            dataset = session.get('mandate',{}).get('dataset_id')
            if dataset:
                require(dataset in sources, 'Missing session source.')
            session_evidence.read(owner, session)
            sessions[key] = dict(status=status, checks=session['checks'], usage=session.get('usage',{}))
        imported = db.execute('SELECT count(*) FROM research_imported_attempts').fetchone()[0]
    attempts = program_registry.collect(owner)
    with readonly(root/CATALOGUES[2]) as db:
        scope = db.execute("SELECT payload FROM research_access_meta WHERE key='scope'").fetchone()[0]
        events = []
        for raw, expected in db.execute('SELECT payload,sha256 FROM research_access_events ORDER BY sequence'):
            require(research_access.digest(json.loads(raw)) == expected, 'Access event changed.')
            events.append(expected)
        analyses = {}
        for key, checks in db.execute("""SELECT a.id,c.payload FROM analyses a
            LEFT JOIN analysis_report_checks c ON a.id=c.id WHERE a.status='complete'"""):
            require(checks and sealed_checks(root/'prop_analyses'/identifier(key)) == json.loads(checks),
                    'Analysis seal changed.')
            analyses[key] = json.loads(checks)
    return dict(tables=tables, sources=sources, sessions=sessions, reports=reports, analyses=analyses,
                scope=digest(scope), access_events=len(events), access_sha256=digest(events), events=events,
                attempts={key:digest(row) for key,row in attempts.items()},
                imported=imported, grids=len(attempts), inventory_sha256=digest(list(attempts.values())),
                handoff=check_handoff(workspace, sources))
