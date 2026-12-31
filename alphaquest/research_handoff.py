"""Reconcile an operator-supplied development qualification across isolated libraries."""
from collections import defaultdict
from hashlib import sha256
import json

from pydantic import Field

from . import market_plan, program_registry as registry, qualification_rules
from .optimization_cache import digest
from .planner_contract import Closed
from .research import ResearchConflict


class Handoff(Closed):
    dataset_id: str = Field(min_length=1, max_length=128)
    development_only: bool
    report: str = Field(min_length=1, max_length=96 * 1024**2)
    readiness: dict
    inventory: registry.Inventory
    merge_review_sha256: registry.Hash | None = None


def require(condition, message):
    if not condition:
        raise ResearchConflict(message)


def _reference(body):
    """Treat the original report as data. Never execute its proposals or use it for selection."""
    from .qualification_plan import verify
    ready = body.readiness
    seal = sha256(body.report.encode('utf8')).hexdigest()
    require(ready['seal'] == seal and ready['integrity'] == 'verified'
            and ready['reconciled'] is True and ready['operational'] is True
            and ready['release'] is False and ready['status'] == 'complete',
            'Use the original report and its verified readiness file.')
    report = json.loads(body.report)
    s = report['session']
    n, plan, usage = s['night'], s['plan'], s['usage']
    mandate = market_plan.Program.model_validate(s['mandate'])
    require(ready['session'] == s['id'] == report['id'] and s['status'] == 'complete'
            and mandate.discovery == 'qualified' and mandate.development_only
            and mandate.reservation_id is None and n['final'] is None
            and n['qualification']['version'] == 'offline-qualification-v1'
            and plan['role'] == 'development_only' and plan['oos_start'] is plan['oos_end'] is None
            and plan['source_sha256'] == n['scope']['sha256']
            and usage['verified'] == ready['verified'] and not usage['uncertain']
            and usage['verified'] + usage['released'] == s['budget']['executions']
            and not usage['calls'] and not usage['turns_requested'],
            'Require a complete, reconciled offline development qualification without a final reservation.')
    verify(s)
    return dict(s, checks={'report.json': seal}), mandate


def _reconcile(s, inventory):
    """Bind the old inventory and all later observed grids, including failed outcomes."""
    rows = inventory.model_dump()['rows']
    require(digest(rows) == inventory.sha256, 'Inventory checksum changed.')
    previous = [r for r in rows if r['session'] != s['id']]
    prior = s['night']['registry']
    require(digest(previous) == prior['sha256'] and len(previous) == prior['attempts']
            and 3 * len(previous) == prior['variations'],
            'Supply the inventory immediately after this qualification, including all earlier grids.')
    current = [r for r in rows if r['session'] == s['id']]
    fits = s['records']['assessment']['observed']['fits']
    require(len(fits) == s['budget']['fits'] and len(current) == 10 * len(fits),
            'Qualification grids are missing or duplicated.')
    expected = {}
    for index, fit in enumerate(fits):
        groups = defaultdict(list)
        for candidate in fit['candidates']:
            groups[candidate['rule']].append(candidate)
        require(len(groups) == 10, 'Incomplete qualification fit.')
        for key, candidates in groups.items():
            family, design = candidates[0]['family'], candidates[0]['design']
            rule = qualification_rules.rule(family, design)
            require(key == rule['rule'] and [c['hold'] for c in candidates] == rule['values']
                    and all((c['family'], c['design']) == (family, design) for c in candidates),
                    'Qualification rule or holds changed.')
            row = registry.entry(s, family, key, [family, rule['long']], rule['values'],
                                 fit['outcomes'][key], index, [c['training_path'] for c in candidates])
            expected[registry.key(row)] = row
    require({registry.key(r): r for r in current} == expected,
            'Inventory outcomes, training paths or source seals differ from the qualification.')
    supplied = {registry.key(r): r for r in rows}
    require(len(supplied) == len(rows), 'Duplicate inventory attempts.')
    return supplied, len(previous)


def _check_source(state, dataset_id, s, original):
    scope = s['night']['scope']
    d = state.store.get(dataset_id)
    require(market_plan.eligible(d) and d['sha256'] == scope['sha256']
            and d['symbol'] == scope['symbol'] and d['source_timezone'] == scope['timezone']
            and d['instrument_settings'] == scope['instrument'],
            'Use the exact original development file, timezone and instrument.')
    local = original.model_copy(update={'dataset_id': dataset_id})
    _, measured, inv = market_plan.source_inventory(state, local)
    # Only the library-local identifier changes. Preserve the raw hash, session
    # membership, per-session content hashes, counts, UTC bounds and convention.
    old = dict(inv, source=dict(inv['source'], dataset_id=original.dataset_id))
    require(dict(measured, inventory_sha256=digest(old)) == scope,
            'Session inventory or development coverage differs from the original.')
    days = inv['sessions']
    return dict(sha256=d['sha256'], symbol=d['symbol'], bars=d['row_count'],
                timezone=d['source_timezone'], label=scope['label'], instrument=scope['instrument'],
                first=days[0], last=days[-1], sessions=len(days),
                first_utc=inv['bounds'][days[0]]['first_utc'], last_utc=inv['bounds'][days[-1]]['last_utc'],
                original_inventory_sha256=scope['inventory_sha256'],
                local_inventory_sha256=measured['inventory_sha256'])


def _proposal(source, scope):
    # Never extend beyond the reviewed end, even if the source has a partial trailing month.
    months = market_plan.months(source['first'][:7], scope['months'][-1])
    if len(months) < 24:
        return None
    return dict(first_month=months[-24], training_end_month=months[-13], last_month=months[-1],
                walk_forward='rolling', controls='all', null_runs=999, drawdown_limit_usd=15000,
                duration_seconds=7200, purpose='Test intraday mechanisms against cash and all six controls on previously used development history')


def verified_reference(body):
    """Validate the sealed evidence and portable inventory before importing prices."""
    try:
        s, original = _reference(body)
        incoming, earlier = _reconcile(s, body.inventory)
        return s, original, incoming, earlier
    except (KeyError, IndexError, TypeError, ValueError, AttributeError, RecursionError) as error:
        raise ResearchConflict('Malformed development report, readiness or inventory.') from error


def review(state, body):
    owner = state.sessions
    require(owner.enabled and body.development_only,
            'Confirm the entire development-only file in an enabled isolated library.')
    s, original, incoming, earlier = verified_reference(body)
    source = _check_source(state, body.dataset_id, s, original)
    with owner.lock:
        local = registry.transfer(owner)
        existing = {registry.key(r): r for r in local['rows']}
        require(all(existing[k] == incoming[k] for k in incoming.keys() & existing.keys()),
                'A local attempt differs from the imported outcome.')
        total = len(existing.keys() | incoming.keys())
        require(total <= 50000, 'Portable inventory limit exceeded.')
        receipt = dict(version='development-handoff-v1', dataset_id=body.dataset_id, source=source,
                       session=s['id'], report_sha256=s['checks']['report.json'],
                       readiness_sha256=digest(body.readiness), preview_sha256=s['preview_sha256'],
                       inventory_sha256=body.inventory.sha256, local_sha256=local['sha256'],
                       earlier=earlier, reference_grids=len(incoming)-earlier,
                       added=total-len(existing), total=total, variations=3*total,
                       proposal=_proposal(source, s['night']['scope']), execution_authorized=False,
                       model_calls=0, release=False)
        result = dict(review=receipt, review_sha256=digest(receipt), merged=None)
        if body.merge_review_sha256 is not None:
            require(body.merge_review_sha256 == result['review_sha256'],
                    'Library or handoff changed. Review again before merging.')
            result['merged'] = registry.transfer(owner, body.inventory)
        return result
