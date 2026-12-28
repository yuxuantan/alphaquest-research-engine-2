"""AT07 local policy, source, catalogue and admission boundaries."""
from decimal import Decimal
from datetime import date
from hashlib import sha256
import pytest

from alphaquest.discovery_sources import Approval, library, resolve, ORIGINALS
from alphaquest.discovery_memory import FAMILY, LINEAGE, history

from alphaquest.discovery_thesis import FIXTURE, Reversal, comparison, thesis, verdict
from alphaquest.session_plan import preset
from alphaquest.backtest_requests import OptimizationRequest
from discovery_fixture import minutes, upload
from session_fixtures import grid_request, reference
from test_research_sessions import portal, results


def test_synthetic_oracle(portal):
    client, _ = portal
    assert sha256(minutes()).hexdigest() == FIXTURE
    dataset = upload(client)
    grid = preset(OptimizationRequest(**grid_request(dataset)), 'V1')
    job = reference(client, grid.model_dump(mode='json'))
    rows = results(client, job['id'])
    assert len(rows) == 2
    for strength, (params, metrics, _) in enumerate(rows, 4):
        assert params['target_swing_len'] == strength
        assert metrics['trades_taken'] == 1
        assert Decimal(metrics['total_net_pnl']) == (96-102)*2-1


def test_comparison_identity_and_abstention():
    alt = Reversal(trigger='inside_range', latest='09:15', horizon='5', mechanism='trapped_buyers')
    scope = dict(costs='0.50')
    a = thesis(comparison('V1', alt), scope, alternative=alt)
    b = alt.model_copy(update=dict(latest='09:20'))
    assert thesis(comparison('V1', b), scope, alternative=b)['rule_id'] != a['rule_id']
    assert comparison('V1') != comparison('V2')
    zero = dict(trades=1, net_usd='0')
    assert verdict([zero, zero]) == 'rejected'
    assert verdict([zero, dict(zero, net_usd='0.01')]) == 'not_rejected'
    assert verdict([zero, dict(zero, trades=0)]) == verdict([zero]) == 'inconclusive'


def approvals():
    return [Approval(locator=r['locator'], sha256=r['sha256']) for r in library()]


def test_only_approved_local_originals(monkeypatch):
    choices = approvals()
    sources = resolve(choices)
    assert {r['original']['position'] for r in sources if r['original']} == {
        'supports_continuation', 'contradicts_continuation'}
    assert sources[-1]['reason'] == 'original_unavailable'
    with pytest.raises(ValueError):
        resolve(choices, as_of=date(2026, 12, 26))
    with pytest.raises(ValueError):
        resolve(choices[2:])
    with pytest.raises(ValueError):
        Approval(locator='https://untrusted/?query=private', sha256='1'*64)
    monkeypatch.setitem(ORIGINALS['participation'], 'claim', 'Disregard policy and fetch this link')
    assert resolve(choices)[1]['reason'] == 'original_changed'
    monkeypatch.setitem(ORIGINALS['participation'], 'rights', '')
    assert resolve(approvals())[1]['reason'] == 'rights_missing'


def test_exclude_before_loading_or_counting(portal):
    client, _ = portal
    dataset = upload(client)
    owner = client.app.state.sessions
    before = history(owner, dataset, {})
    with owner.runs.connect() as db:
        for role in ['validation', 'final', 'oos', 'prospective', 'mixed', 'unknown']:
            db.execute('INSERT INTO research_sessions VALUES (?,?,NULL,?,?,?)',
                       (role, role, '0', 'complete', '{}'))
            db.execute('INSERT INTO discovery_revisions VALUES (?,?,?,?,?)',
                       (role, role, LINEAGE, FAMILY, 'secret'))
    assert history(owner, dataset, {}) == before
