"""D45 pinned observation. Rebuild every packet and both banks offline under D43."""
from . import advisor_study, planning_study
from .optimization_cache import digest

APPROVAL_SHA256 = '2388e2c2ba0c63eae0c09fc53d60ccd7ee9bd40d1fe3c78f44f9dbf528b8370e'
RECEIPT_SHA256 = '0a18aacca683de0779b655a623d0fee7dd452fc8faade853c6bdf36fd33d328a'
frozen = planning_study.frozen


def verify_receipt(saved, *, pinned=RECEIPT_SHA256):
    body = {k: v for k, v in saved.items() if k != 'receipt_sha256'}
    if (not pinned or saved['receipt_sha256'] != pinned or digest(body) != pinned
            or digest(saved['approval']) != APPROVAL_SHA256
            or saved['approval']['protocol_sha256'] != digest(frozen())):
        raise ValueError('Changed signed-in planning observation or approval.')
    transcript = []
    for i, a in enumerate(saved['attempts'], 1):
        if (a['index'] != i or a['approval_sha256'] != APPROVAL_SHA256
                or a['turn_requested'] is not True or a['outcome'] != 'answered'):
            raise ValueError('Inconsistent planning attempt.')
        transcript.append(dict(request_sha256=a['request_sha256'], answers=a['answers']))
    result = planning_study.replay(transcript)
    if result['status'] in ('INCOMPLETE', 'INVALID') or digest(result) != digest(saved['comparison']):
        raise ValueError('Planning replay disagrees with the observed comparison.')
    return saved


def installed():
    return advisor_study.read_installed('planning_signed_v1.json', verify_receipt, RECEIPT_SHA256)


def examples():
    # The self-contained comparison includes both trajectories for every case.
    return {}
