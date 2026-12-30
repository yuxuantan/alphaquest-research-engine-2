"""Read-through verification of optimization evidence and sealed M1 exports."""
import csv
from decimal import Decimal
import json
import zipfile
from pathlib import Path
from hashlib import sha256
from tempfile import TemporaryDirectory

from .optimization import trial_parameters
from .optimization_cache import artifacts, digest
from .prop.store import seal_report, sealed_checks
from .research import ResearchConflict
from .session_limits import REPORT


def binding(job):
    return digest({key: job.get(key) for key in (
        'id', 'request', 'strategy', 'dataset', 'axes', 'engine_identity', 'research',
        'total_trials', 'execution_settings', 'worker_count', 'default_prop_profile', 'candidate_parameters')})


def claims(runs, session, job):
    if not job or binding(job) != session['binding']:
        raise ResearchConflict('Child identity mismatch.')
    with runs.connect() as db:
        rows = db.execute('SELECT trial,payload FROM optimization_trials WHERE optimization_id=? ORDER BY trial',
                          (job['id'],)).fetchall()
    if len(rows) != job['completed_trials']:
        raise ResearchConflict('Incomplete trial catalogue.')
    expected = list(trial_parameters(job))
    output = []
    for trial, payload in rows:
        item = json.loads(payload)
        run_id = session['dispatches'].get(str(trial))
        if not run_id or run_id != item['run_id'] or item['trial'] != trial:
            raise ResearchConflict('Unbound trial.')
        record = runs.get(run_id)
        if record is None or digest([record, artifacts(runs.root, record)]) != item['session_evidence']:
            raise ResearchConflict(f'Trial {trial} evidence changed.')
        meta = record['run_metadata']
        if (meta['research'] != job['research'] or meta['strategy']['parameters'] != expected[trial-1]
                or item['parameters'] != expected[trial-1] or 'prop_analysis' in item
                or any(item['metrics'][key] != record['summary'][key] for key in ('trades_taken', 'total_net_pnl'))):
            raise ResearchConflict(f'Trial {trial} differs from the frozen grid.')
        # Old reports predate selected-window evidence. New market jobs must
        # prove all approved bars, including the first overnight observation.
        scope = session.get('scope', {})
        if 'market_batch' in session and 'selected_bars' in scope:
            selection = meta.get('selection', {})
            if (selection.get('row_count') != scope['selected_bars']
                    or selection.get('start_utc') != scope['start_utc']
                    or selection.get('end_utc') != scope['end_utc']
                    or scope['subset'] and selection.get('date_convention') != 'cme_chicago_1700_v1'):
                raise ResearchConflict('Trial dates or bar count differ from the approved session window.')
        output.append(dict(trial=trial, run_id=run_id, parameters=item['parameters'],
                           trades=item['metrics']['trades_taken'], net_usd=item['metrics']['total_net_pnl'],
                           worker_written_bytes=item['execution']['worker_written_bytes'],
                           cpu_seconds=item['execution']['cpu_seconds'],
                           evidence_sha256=item['session_evidence'], trial_sha256=digest(item)))
    return output


def all_claims(owner, session):
    if 'children' not in session:
        return claims(owner.runs,session,owner.jobs.get(session['job_id']))
    output = []
    for child in session['children'] + ([session] if session['job_id'] else []):
        job = owner.jobs.get(child['job_id'])
        rows = claims(owner.runs,child,job)
        if (job['research'].get('session_id') != session['id']
                or job['research'].get('option') != child['option']
                or ('claims_sha256' in child and digest(rows) != child['claims_sha256'])):
            raise ResearchConflict('Development claim binding changed.')
        for row in rows:
            output.append(dict(row,claim=f'D{len(output)+1}',option=child['option'],job_id=child['job_id'],
                               strategy=job['strategy']['id']))
    return output


def review(rows):
    contrary = [r['claim'] for r in rows if not r['trades'] or Decimal(r['net_usd']) <= 0]
    return dict(contrary=contrary, next_step=(
        'Inspect zero-trade coverage and nonpositive development outcomes before further research.'
        if contrary else 'Review the limited development coverage before proposing more tests.'
        if rows else 'Review the decision trace. No verified development observations are available.'))


def publish(root, session, rows, events):
    if 'night' in session:
        from .night_report import publish as morning
        return morning(root,session,events)
    root.mkdir(exist_ok=True)
    destination = root / session['id']
    report = dict(version='session-evidence-v1', session=session, ledger=events, trials=rows,
                  fields=dict(net_usd='runs.manifest.summary.total_net_pnl (USD)',
                              trades='runs.manifest.summary.trades_taken (count)'),
                  conclusion='Synthetic development only. No selection, OOS, prop or live qualification.')
    extra = []
    if 'market_batch' in session:
        report.update(version='market-grid-evidence-v1',conclusion='Selected development sessions only. No OOS or live qualification.')
    if 'children' in session:
        extra = ['claim','option','job_id','strategy']
        report.update(version='planner-evidence-v1',review=review(rows))
    if 'discovery' in session:
        items = session.get('decisions', [])
        report.update(version='discovery-evidence-v1', funnel=dict(proposed=len(items),
            **{action:sum(item['action']==action for item in items)
               for action in ('execute','reuse','investigate','duplicate','defer')}))
        report['review']['next_step'] = ('Inspect the original development evidence and untested alternatives.'
                                         if items else 'No investigation was admitted.')
    with TemporaryDirectory(dir=root) as temp:
        stage = Path(temp) / 'export'
        stage.mkdir()
        if 'discovery' in session:
            with (stage/'hypotheses.csv').open('w', newline='', encoding='utf-8') as stream:
                writer = csv.DictWriter(stream, extrasaction='ignore', fieldnames=[
                    'rank','revision','parent','rule_id','assessment_id','question','mechanism',
                    'counterargument','coverage','feasibility','cost','quality','action','result',
                    'evidence_session','retirement'])
                writer.writeheader()
                writer.writerows(items)
        with (stage/'trials.csv').open('w', newline='', encoding='utf-8') as stream:
            writer = csv.DictWriter(stream, fieldnames=extra+['trial', 'run_id', 'parameters', 'trades', 'net_usd',
                                                        'worker_written_bytes', 'cpu_seconds', 'evidence_sha256', 'trial_sha256'])
            writer.writeheader()
            for row in rows:
                writer.writerow(dict(row, parameters=json.dumps(row['parameters'], sort_keys=True)))
        seal_report(stage, report, session['id'], session['finished_at_utc'], size_limit_bytes=REPORT//3)
        checks = sealed_checks(stage)
        if destination.exists():
            # Rename succeeded before a crash. Accept only the same terminal snapshot.
            if (sealed_checks(destination)['report.json'] != checks['report.json']
                    or (destination/'trials.csv').read_bytes() != (stage/'trials.csv').read_bytes()):
                raise ResearchConflict('Existing export differs from the terminal snapshot.')
            with zipfile.ZipFile(destination/'analysis.zip') as archive:
                if sorted(archive.namelist()) != sorted(['report.json', *report['files']]) or any(
                        archive.read(name) != (stage/name).read_bytes() for name in archive.namelist()):
                    raise ResearchConflict('Archive differs from the terminal snapshot.')
            return sealed_checks(destination)
        stage.rename(destination)
        return checks


def read(owner, session):
    if 'night' in session:
        from .night_report import read as morning
        return morning(owner,session)
    if 'study' in session or 'validation' in session:
        from .event_evidence import read as read_study
        return read_study(owner,session)
    path = owner.root / session['id']
    if not session.get('checks'):
        raise ResearchConflict('No sealed report is available.')
    try:
        if sealed_checks(path) != session['checks']:
            raise ResearchConflict('Sealed report changed.')
        report = json.loads((path/'report.json').read_text(encoding='utf-8'))
        if sha256((path/'trials.csv').read_bytes()).hexdigest() != report['files']['trials.csv']['sha256']:
            raise ResearchConflict('Trial export differs from its seal.')
        if 'discovery' in session:
            expected = report['files']['hypotheses.csv']['sha256']
            if sha256((path/'hypotheses.csv').read_bytes()).hexdigest() != expected:
                raise ResearchConflict('Hypotheses export differs from its seal.')
        if owner.events(session['id']) != report['ledger']:
            raise ResearchConflict('Session ledger differs from its seal.')
        rows = [] if session['verification_error'] else all_claims(owner,session)
        if rows != report['trials'] or report['session'] != {k:v for k,v in session.items() if k != 'checks'}:
            raise ResearchConflict('Evidence differs from the session report.')
        return report
    except (OSError, KeyError, ValueError, TypeError) as error:
        raise ResearchConflict(f'Cannot verify research evidence. {error}') from error
