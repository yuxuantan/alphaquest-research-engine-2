"""AT07 local policy, source, catalogue and admission boundaries."""
from decimal import Decimal
from hashlib import sha256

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
