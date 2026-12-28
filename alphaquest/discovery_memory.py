"""Role-first lookups over published session references. No numerical result cache."""
from decimal import Decimal

from . import session_evidence
from .discovery_sources import resolve
from .discovery_thesis import (BASELINE, DEVELOPMENT, FAMILY, FIXTURE, HOLDOUT, POLICY,
                               VERSION, comparison, thesis, verdict)
from .optimization_cache import digest
from .research import ResearchConflict

ROLE = 'synthetic_development'
WINDOW = dict(first_session=DEVELOPMENT[0], last_session=DEVELOPMENT[1])
LINEAGE = digest(dict(source=FIXTURE, window=WINDOW, timezone='America/Chicago', role=ROLE))


def migrate(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS discovery_revisions(
            session_id TEXT PRIMARY KEY REFERENCES research_sessions(id),
            role TEXT NOT NULL, lineage TEXT NOT NULL, family TEXT NOT NULL,
            seal TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS discovery_scope ON discovery_revisions(role,lineage,family);
        INSERT OR IGNORE INTO session_schema VALUES (3);
    """)


def index(db, session):
    # Only published revisions become searchable. The same transaction attaches the seal.
    if 'discovery' in session and session.get('checks'):
        d = session['discovery']
        db.execute('INSERT INTO discovery_revisions VALUES (?,?,?,?,?)',
                   (session['id'], d['role'], d['lineage'], d['family'], session['checks']['report.json']))


def permitted(owner, dataset):
    if dataset['sha256'] != FIXTURE:
        raise ResearchConflict('Discovery requires the approved opening-range fixture.')
    owner.state.research_access.check_development(dataset, WINDOW)
    with owner.runs.connect() as db:
        return db.execute('''SELECT session_id, seal FROM discovery_revisions
            WHERE role=? AND lineage=? AND family=? ORDER BY rowid''',
                          (ROLE, LINEAGE, FAMILY)).fetchall()


def history(owner, dataset, scope):
    """Filter before even reading a report. Keep at most one result per effective rule."""
    records = permitted(owner, dataset)
    prior, citations = {}, {}
    previous = None
    investigations = 0
    for sid, seal in records:
        session = owner.get(sid)
        d = session['discovery']
        if ((d['role'], d['lineage'], d['family']) != (ROLE, LINEAGE, FAMILY)
                or session['checks']['report.json'] != seal):
            raise ResearchConflict('Prior discovery binding changed.')
        report = session_evidence.read(owner, session)
        previous = sid
        for item in d['sources']:
            # Unverified leads never supersede a previously checked original.
            key = (item['locator'],item['status'])
            citations[key] = item
        if session['status'] != 'complete':
            continue
        for item in session['decisions']:
            if item['action'] not in ('execute', 'investigate'):
                continue
            investigations += 1
            if scope != d['scope']:
                continue
            entry = dict(session=sid, seal=seal, revision=item['revision'], rule=item['rule'],
                         assessment_id=item['assessment_id'], result=item['result'])
            if item['action'] == 'execute':
                entry['claims'] = [{k:r[k] for k in ('claim','net_usd','trades','run_id','evidence_sha256')}
                                   for r in report['trials']]
            prior[item['assessment_id']] = entry
    return dict(revisions=len(records), previous=previous, investigations=investigations,
                prior=list(prior.values()), sources=list(citations.values()))


def preview(state, mandate, dataset, identity):
    plan = identity['plan']
    if ((plan['is_start'], plan['is_end']) != DEVELOPMENT
            or (plan['oos_start'], plan['oos_end']) != (HOLDOUT, HOLDOUT)):
        raise ValueError('Discovery uses Jan 5–6, 2026 only. Jan 7 stays held out.')
    sources = resolve(mandate.references)
    costs = dict(identity['costs'])
    for key in ('commission_per_contract_per_side', 'initial_capital'):
        costs[key] = format(Decimal(costs[key]).normalize(), 'f')
    # The engine covers the registered strategy and preset source. Effective parameters
    # are frozen separately from the title, planner, source commentary and launch ID.
    scope = dict(version=VERSION, lineage=LINEAGE, sessions=list(DEVELOPMENT), role=ROLE,
                 phase='is', seed=None, costs=costs, engine=identity['engine'], policy=POLICY,
                 benchmark=identity['benchmark'], instrument=identity['instrument'], baseline=BASELINE)
    prior = history(state.sessions, dataset, scope)
    rule = dict(comparison(mandate.option), parameters_sha256=digest(identity['axes']))
    anchor = thesis(rule, scope)
    match = next((x for x in prior['prior'] if x['assessment_id']==anchor['assessment_id']), None)
    return dict(scope=scope, role=ROLE, lineage=LINEAGE, family=FAMILY,
                family_revision=prior['revisions']+1, anchor=anchor, match=match,
                history=prior, sources=sources, external='disabled', quota=1, proposal_limit=4)


def finalize(session, rows):
    if 'discovery' not in session:
        return
    for item in session.get('decisions', []):
        if session['status'] != 'complete':
            item['result'] = 'interrupted'
        elif item['action'] == 'execute':
            item['result'] = verdict(rows)
            item['claims'] = [row['claim'] for row in rows]
            if item['result'] == 'rejected':
                item['retirement'] = 'Neither setting beat flat cash after costs on this fixture.'
