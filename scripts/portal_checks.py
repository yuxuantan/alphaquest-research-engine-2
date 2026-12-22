"""Read-only checks used before starting the local portal on either platform."""
from contextlib import closing
import json
import sqlite3
from urllib.request import ProxyHandler, build_opener


def existing_portal(data, port):
    """Identify a healthy reader for this exact library without starting recovery."""
    try:
        local = build_opener(ProxyHandler({}))
        with local.open(f'http://127.0.0.1:{port}/api/prop-analyses/defaults', timeout=3) as response:
            value = json.load(response)
        return value.get('report_storage', {}).get('catalogue') == str(data/'prop_analyses/catalog.sqlite3')
    except (OSError, ValueError, AttributeError):
        return False


def active_jobs(data):
    active = []
    for path, table, query in (
        (data/'prop_analyses/catalog.sqlite3', 'analyses', "SELECT id FROM analyses WHERE status IN ('queued','running')"),
        (data/'prop_analyses/catalog.sqlite3', 'workflow_prop_simulations', "SELECT id FROM workflow_prop_simulations WHERE json_extract(payload,'$.preparation.status') IN ('queued','running')"),
        (data/'backtests.sqlite3', 'optimizations', "SELECT id FROM optimizations WHERE json_extract(payload,'$.status') IN ('queued','running')"),
        (data/'backtests.sqlite3', 'mechanic_job_attempts', "SELECT id FROM mechanic_job_attempts WHERE status IN ('queued','running')"),
    ):
        if not path.exists():
            continue
        with closing(sqlite3.connect(path.as_uri()+'?mode=ro', uri=True)) as db:
            if db.execute('SELECT 1 FROM sqlite_master WHERE type=? AND name=?', ('table',table)).fetchone():
                active.extend(r[0] for r in db.execute(query))
    return active


def recovery_message(jobs, command):
    return ('Saved jobs are still marked queued/running: ' + ', '.join(jobs) + '. '
            'These may be interrupted records; this check does not prove that their workers are still running. '
            'After confirming the previous server and workers have stopped, run '
            f'"{command} --recover-interrupted". '
            'Recovery records unfinished jobs as interrupted; it does not restore partial paths. '
            'No jobs were changed by this launch.')
