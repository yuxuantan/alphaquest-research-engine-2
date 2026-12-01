"""Audited saved-Broad acceptance for the Twin gap-output pairing correction.

This does not change engine identity, numerical cache reuse or report provenance.
Only the pinned grid and exact approved source edits may use the exception.
"""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

from .optimization_cache import digest, engine_provenance


VERSION = 'broad-validation-compatibility-v1'
APPROVAL = Path(__file__).with_name('campaign_engine_compatibility.json')
REPLACEMENTS = frozenset({
    'workflow_criteria.py', 'oos_criteria.py', 'campaign_broad.py', 'optimization_cache.py',
})
ADDITIONS = frozenset({'campaign_engine_compatibility.py'})
BLOCKED = 'Calculation code changed since this grid; run a new grid before confirming choices.'


def load_approval():
    raw = APPROVAL.read_bytes()
    return json.loads(raw), sha256(raw).hexdigest()


def verify_engine(approval, current_engine, provenance):
    """Reconstruct the original full hash, checking every current file as well.

    All other source paths, dependency versions, Python, calendar and compiled
    backends remain in the reconstructed hash. Unknown edits/additions reject.
    The full current engine identity is still recorded separately and unchanged.
    """
    if approval['version'] != VERSION or digest(provenance) != current_engine:
        return False
    replacements, additions = approval['replacements'], approval['additions']
    if set(replacements) != REPLACEMENTS or set(additions) != ADDITIONS:
        return False
    original = deepcopy(provenance)
    files = dict(original[2])
    for name, hashes in replacements.items():
        if files.get(name) != hashes['approved_sha256']:
            return False
        files[name] = hashes['original_sha256']
    for name, approved_hash in additions.items():
        if files.pop(name, None) != approved_hash:
            return False
    # Preserve the engine's order: sorted Python paths, then the calendar.
    original[2] = list(files.items())
    return digest(original) == approval['original_engine_identity']


def evidence_membership(rows):
    return digest([[row['trial'], row['run_id'], row['screening_evidence_identity']]
                   for row in rows])


def verify_saved_broad(store, workflow_id, job, db, current_engine):
    """Verify the exact original complete grid inside the selection transaction."""
    from .workflow_criteria import policy
    from .campaign_broad import candidate
    from .artifact_reads import verified_reads

    try:
        approval, approval_hash = load_approval()
        if (approval['workflow_id'] != workflow_id or approval['job_id'] != job['id']
                or approval['original_engine_identity'] != job['engine_identity']
                or approval['screening_policy'] != policy()
                or job['research']['screening_policy'] != approval['screening_policy']
                or job['research']['workflow_id'] != workflow_id
                or job['research']['workflow_phase'] != 'is_broad'
                or job['research']['phase'] != 'is'
                or job['strategy']['id'] != approval['strategy_id']
                or job['status'] != 'complete'
                or job['total_trials'] != approval['total_trials']
                or job['completed_trials'] != approval['total_trials']
                or not verify_engine(approval, current_engine, engine_provenance())):
            raise ValueError(BLOCKED)
        rows = [json.loads(row[0]) for row in db.execute(
            'SELECT payload FROM optimization_trials WHERE optimization_id=? ORDER BY trial', (job['id'],))]
        if (len(rows) != approval['total_trials']
                or [row['trial'] for row in rows] != list(range(1, len(rows) + 1))
                or evidence_membership(rows) != approval['trial_evidence_sha256']):
            raise ValueError('Saved Broad family differs from the compatibility approval.')
        # The original grid was wholly qualified. Keep every candidate/source,
        # screening, paired-stress and immutable artifact check before acceptance.
        # No report or trial is rewritten; all original evidence identities match.
        with verified_reads():
            for row in rows:
                candidate(store, workflow_id, job['id'], row['trial'], db, target_policy=policy())
    except (OSError, KeyError, TypeError, json.JSONDecodeError) as exc:
        raise ValueError('Saved Broad compatibility evidence is unavailable or incompatible.') from exc
    return dict(version=VERSION, approval_id=approval['id'], reason=approval['reason'],
        approval_sha256=approval_hash, original_engine_identity=job['engine_identity'],
        accepted_engine_identity=current_engine, workflow_id=workflow_id, job_id=job['id'],
        verified_trials=len(rows), trial_evidence_sha256=approval['trial_evidence_sha256'])
