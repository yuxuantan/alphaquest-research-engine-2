"""Saved-grid compatibility proves exact source lineage and immutable evidence."""
from copy import deepcopy
from hashlib import sha256
import json

import pytest

from alphaquest import campaign_engine_compatibility as compatibility
from alphaquest.optimization_cache import digest, engine_identity, engine_provenance
from alphaquest.workflow_criteria import policy
from test_campaign_broad import passed_mechanics, broad_grid, start_grid, selection
from test_research_workflow import client


def test_pinned_approval_reconstructs_original_engine_without_changing_identity():
    approval, approval_hash = compatibility.load_approval()
    provenance = engine_provenance()
    current = engine_identity()
    assert digest(provenance) == current
    assert current != approval['original_engine_identity']
    assert compatibility.verify_engine(approval, current, provenance)
    assert approval_hash == sha256(compatibility.APPROVAL.read_bytes()).hexdigest()
    assert not compatibility.verify_engine(approval, 'unrelated-engine', provenance)
    assert not compatibility.verify_engine(dict(approval, version='unknown'), current, provenance)


@pytest.mark.parametrize('change', [
    'execution.py', 'strategies/twin_continuation.py', 'workflow_criteria.py',
    'campaign_engine_compatibility.py', 'calendars/cme_nq_closures.csv',
    'new_source', 'missing_source', 'dependencies', 'python', 'native_backend', 'lucid_backend',
])
def test_unapproved_calculation_environment_or_source_changes_still_reject(change):
    approval, _ = compatibility.load_approval()
    provenance = engine_provenance()
    if change == 'dependencies':
        provenance[1].append(('SYNTHETIC changed dependency', '2'))
    elif change == 'python':
        provenance[0] += ' SYNTHETIC changed interpreter'
    elif change in ('native_backend', 'lucid_backend'):
        provenance[3 if change == 'native_backend' else 4]['binary_sha256'] = 'changed'
    elif change == 'new_source':
        provenance[2].insert(0, ('new_calculation.py', 'changed'))
    elif change == 'missing_source':
        provenance[2] = [pair for pair in provenance[2] if pair[0] != 'execution.py']
    else:
        assert any(name == change for name, value in provenance[2])
        provenance[2] = [(name, 'changed' if name == change else value) for name, value in provenance[2]]
    # Even a new, internally consistent current hash must not certify this change.
    assert not compatibility.verify_engine(approval, digest(provenance), provenance)


def synthetic_approval(client, workflow, job, monkeypatch):
    """Explicit test-only source lineage; never installed in production approval."""
    current = engine_provenance()
    old = deepcopy(current)
    originals = dict(old[2])
    originals['workflow_criteria.py'] = sha256(b'SYNTHETIC prior validation source').hexdigest()
    old[2] = [(name, originals[name]) for name, value in old[2] if name not in compatibility.ADDITIONS]
    prior = digest(old)
    with client.app.state.runs.connect() as db:
        saved = json.loads(db.execute('SELECT payload FROM optimizations WHERE id=?', (job['id'],)).fetchone()[0])
        saved['engine_identity'] = prior
        db.execute('UPDATE optimizations SET payload=? WHERE id=?', (json.dumps(saved), job['id']))
        rows = [json.loads(r[0]) for r in db.execute(
            'SELECT payload FROM optimization_trials WHERE optimization_id=? ORDER BY trial', (job['id'],))]
    approval = dict(version=compatibility.VERSION, id='SYNTHETIC validation compatibility',
        reason='SYNTHETIC test-only previous validator; no calculated report changed.',
        workflow_id=workflow['id'], job_id=job['id'], strategy_id=job['strategy']['id'],
        original_engine_identity=prior, screening_policy=policy(), total_trials=len(rows),
        trial_evidence_sha256=compatibility.evidence_membership(rows),
        replacements={name: dict(original_sha256=originals[name], approved_sha256=dict(current[2])[name])
                      for name in compatibility.REPLACEMENTS},
        additions={name: dict(current[2])[name] for name in compatibility.ADDITIONS})
    monkeypatch.setattr(compatibility, 'load_approval', lambda: (approval, digest(approval)))
    return approval, rows


def test_compatibility_selects_and_freezes_saved_grid_without_reruns_or_report_edits(client, monkeypatch):
    _, _, workflow = passed_mechanics(client)
    prefix = '/api/campaign-workflows/' + workflow['id']
    job, _ = start_grid(client, prefix, broad_grid(3, 20, 3))
    approval, rows = synthetic_approval(client, workflow, job, monkeypatch)
    def no_calculations(*args, **kwargs):
        pytest.fail('Compatibility must not submit another backtest')
    monkeypatch.setattr(client.app.state.optimizations.executor, 'submit', no_calculations)
    with client.app.state.runs.connect() as db:
        original_job = db.execute('SELECT payload FROM optimizations WHERE id=?', (job['id'],)).fetchone()[0]
        original_rows = list(db.execute('SELECT payload FROM optimization_trials WHERE optimization_id=? ORDER BY trial', (job['id'],)))
        original_runs = list(db.execute('SELECT id,manifest FROM runs ORDER BY id'))
    files = {path: sha256(path.read_bytes()).hexdigest()
             for path in client.app.state.runs.root.glob('*/*') if path.is_file()}
    # All family evidence is checked, including an unselected member.
    path = client.app.state.runs.root / rows[2]['run_id'] / 'trades.csv'
    original = path.read_bytes()
    path.write_bytes(original + b'\n')
    rejected = selection(client, prefix, [1])
    assert rejected.status_code == 409 and 'artifacts changed' in rejected.text
    path.write_bytes(original)
    assert client.get(prefix+'/broad').json()['state']['selected_trials'] == []
    # Wrong scope, original engine, policy or family cannot obtain the exception.
    for key, value in [('workflow_id', 'another'), ('job_id', 'another'),
                       ('original_engine_identity', 'another'), ('strategy_id', 'another'),
                       ('total_trials', 2), ('trial_evidence_sha256', 'another'),
                       ('screening_policy', dict(policy(), minimum_closed_trades=1))]:
        wrong = dict(approval, **{key: value})
        monkeypatch.setattr(compatibility, 'load_approval', lambda: (wrong, digest(wrong)))
        assert selection(client, prefix, [1]).status_code == 409, key
    monkeypatch.setattr(compatibility, 'load_approval', lambda: (approval, digest(approval)))
    response = selection(client, prefix, [1])
    assert response.status_code == 200, response.text
    state = response.json()
    recorded = state['engine_compatibility']
    assert recorded['verified_trials'] == 3
    assert recorded['original_engine_identity'] == approval['original_engine_identity']
    assert recorded['accepted_engine_identity'] == engine_identity()
    assert recorded['approval_sha256'] == digest(approval)
    # Numerical drift after saving still blocks confirmation, without mutation.
    changed = engine_provenance()
    changed[2] = [(name, 'changed' if name == 'execution.py' else value) for name, value in changed[2]]
    from alphaquest import campaign_broad
    with monkeypatch.context() as drift:
        drift.setattr(campaign_broad, 'engine_identity', lambda: digest(changed))
        drift.setattr(compatibility, 'engine_provenance', lambda: changed)
        blocked = client.post(prefix+'/broad/confirm', json=dict(job_id=job['id'], revision=state['revision']))
        assert blocked.status_code == 409 and 'Calculation code changed' in blocked.text
    frozen = client.post(prefix+'/broad/confirm', json=dict(job_id=job['id'], revision=state['revision']))
    assert frozen.status_code == 200, frozen.text
    assert frozen.json()['engine_identity'] == approval['original_engine_identity']
    assert client.get(prefix+'/phases/is_narrow').status_code == 200
    downloaded = client.get(prefix+'/broad/download').json()
    assert downloaded['state']['engine_compatibility']['verified_trials'] == 3
    with client.app.state.runs.connect() as db:
        assert db.execute('SELECT payload FROM optimizations WHERE id=?', (job['id'],)).fetchone()[0] == original_job
        assert list(db.execute('SELECT payload FROM optimization_trials WHERE optimization_id=? ORDER BY trial', (job['id'],))) == original_rows
        assert list(db.execute('SELECT id,manifest FROM runs ORDER BY id')) == original_runs
    assert files == {path: sha256(path.read_bytes()).hexdigest() for path in files}
    assert client.get('/api/backtests/batches').json()['total'] == 1
