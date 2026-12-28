"""Local originals approved by digest. No retrieval client or document-driven actions."""
from datetime import date, datetime, timezone

from pydantic import Field

from .optimization_cache import digest
from .planner_contract import Closed

# These texts ARE the original synthetic notes, not paraphrases of published papers.
# Keep the complete snapshots on the session even when the local library changes.
_NOTES = {
    'participation': dict(
        claim='After a close above the opening range, buyers may return on a VWAP retest.',
        method='Mechanism argument about persistent demand. Compare a long entry with flat cash.',
        position='supports_continuation'),
    'failed_break': dict(
        claim='An opening break may exhaust demand. A return inside the range may trap buyers.',
        method='Competing mechanism about a temporary imbalance. Compare a reversal with flat cash.',
        position='contradicts_continuation'),
}
ORIGINALS = {key: dict(note, locator='local/'+key+'/1', author='AlphaQuest synthetic research examples',
                       published='2026-12-27', effective='2026-12-27', rights='local reproduction permitted',
                       sample='Conceptual example, no empirical sample',
                       limits='Synthetic hypothesis only. No performance evidence.')
             for key, note in _NOTES.items()}


class Approval(Closed):
    locator: str = Field(pattern=r'^local/[a-z_]{1,40}/[1-9][0-9]?$')
    sha256: str = Field(pattern=r'^[0-9a-f]{64}$')


def library():
    entries = [dict(locator=n['locator'], sha256=digest(n), original=n) for n in ORIGINALS.values()]
    # A bibliographic lead can be recorded without obtaining or trusting its contents.
    entries.append(dict(locator='local/unavailable/1', sha256='0'*64, original=None))
    return entries


def resolve(approvals, *, as_of=None):
    today = as_of or datetime.now(timezone.utc).date()
    originals = {n['locator']: n for n in ORIGINALS.values()}
    if len({item.locator for item in approvals}) != len(approvals):
        raise ValueError('Select each reference only once.')
    sources = []
    for item in sorted(approvals, key=lambda a: a.locator):
        note = originals.get(item.locator)
        if not note and (item.locator != 'local/unavailable/1' or item.sha256 != '0'*64):
            raise ValueError('Only registered synthetic references are available. External discovery is disabled.')
        reason = None
        if not note:
            reason = 'original_unavailable'
        elif digest(note) != item.sha256:
            reason = 'original_changed'
        elif note.get('rights') != 'local reproduction permitted':
            reason = 'rights_missing'
        elif not date.fromisoformat(note['published']) <= date.fromisoformat(note['effective']) <= today:
            reason = 'outside_effective_dates'
        sources.append(dict(item.model_dump(), status='unverified' if reason else 'verified_local_original',
                            reason=reason, original=None if reason else note))
    if not any(s['original'] for s in sources):
        raise ValueError('At least one verified local original is required. Unverified leads cannot support an experiment.')
    return sources
