from alphaquest.oos_degradation import drawdown_status


def test_warning_critical_and_recovery_boundaries():
    nets = [10, -4, -1, -5, -2, 6, 4, 1, -12, 13]
    status = drawdown_status([(str(i), n) for i, n in enumerate(nets, 1)], 4, 10)
    assert [(row['trade'], row['status']) for row in status['changes']] == [
        (3, 'Warning'), (5, 'Critical'), (6, 'Warning'), (8, 'Good'),
        (9, 'Critical'), (10, 'Good')]
    assert status['counts'] == dict(Good=4, Warning=4, Critical=2)
    assert status['last_high_trade'] == 10
    assert status['current_depth'] == status['deepest_since_high'] == '0'


def test_zero_lines_and_empty_history():
    assert drawdown_status([], 0, 0)['status'] is None
    assert drawdown_status([('a', '-0.01')], 0, 0)['status'] == 'Critical'


def test_verified_trade_order_and_net_costs(tmp_path):
    from decimal import Decimal
    import pytest
    from alphaquest.oos_degradation import closed_trades

    path = tmp_path / 'trades.csv'
    header = 'trade_number,exit_time_utc,net_pnl\n'
    first = '2020-01-01T12:00:00Z'
    path.write_text(header + f'1,{first},-1.99\n2,{first},2.00\n')
    assert closed_trades(path, 2, '.01') == [(first, Decimal('-1.99')), (first, Decimal('2.00'))]
    with pytest.raises(ValueError, match='net P&L'):
        closed_trades(path, 2, '0')
    path.write_text(header + f'1,{first},1\n2,2019-12-31T14:00:00Z,1\n')
    with pytest.raises(ValueError, match='chronological'):
        closed_trades(path, 2, 2)


def test_fixed_trade_distribution_has_exact_drawdown_lines_and_cone():
    from decimal import Decimal
    from alphaquest.oos_degradation import drawdown_lines, recent_trade_comparison

    baseline = [('is', Decimal(-2))] * 100
    assert drawdown_lines(baseline) == (20, 200)
    observed = [('earlier', Decimal(-9999))] + [('recent', Decimal(1))] * 100
    cone = recent_trade_comparison(baseline, observed)
    assert cone['trades'] == 100 and cone['observed_net'] == '100'
    assert cone['bands'] == [-200] * 5 and cone['endpoint_percentile'] == 100


def test_calibration_matches_ordered_peak_to_trough_oracle(tmp_path):
    from decimal import Decimal
    from hashlib import sha256
    import numpy as np
    import pytest
    from alphaquest.oos_degradation import frozen_calibration

    amounts = [-23, 114, -5, -97, 28, 66]
    ledger = tmp_path / 'trades.csv'
    ledger.write_text('trade_number,exit_time_utc,net_pnl\n' + ''.join(
        f'{n},2026-01-01T00:00:00Z,{Decimal(cents) / 100}\n'
        for n, cents in enumerate(amounts, 1)))
    checksum = sha256(ledger.read_bytes()).hexdigest()
    capture = dict(closed_trades=len(amounts), total_net_pnl=Decimal(sum(amounts)) / 100)
    frozen = frozen_calibration(ledger, capture, checksum)
    draws = np.random.Generator(np.random.PCG64(43)).choice(amounts, size=(10000, 100))
    losses = {10: [], 100: []}
    for path in draws.tolist():
        equity = high = worst = 0
        for position, cents in enumerate(path, 1):
            equity += cents
            high = max(high, equity)
            worst = max(worst, high - equity)
            if position in losses:
                losses[position].append(worst)
    for horizon, key in [(10, 'warning_depth'), (100, 'critical_depth')]:
        ordered = sorted(losses[horizon])
        # Linear p95 lies 5% of the way between zero-based ranks 9499 and 9500.
        expected = (95 * ordered[9499] + 5 * ordered[9500]) / Decimal(10000)
        assert Decimal(frozen[key]) == expected
    ledger.write_text(ledger.read_text().replace('-0.23', '-0.24'))
    with pytest.raises(ValueError, match='checksum'):
        frozen_calibration(ledger, capture, checksum)


def test_monitor_matrix_uses_is_draws_and_available_oos_sums():
    from decimal import Decimal
    from alphaquest.oos_monitor import horizon_matrix, period

    baseline = [('is', Decimal('-2.05'))] * 100
    observed = [('loss', Decimal('-20.50'))] + [('flat', Decimal(0))] * 9
    points, summary = period(observed, Decimal('-205'), 101)
    assert points[0] == [101, 'loss', -225.5, -20.5]
    assert summary['max_drawdown'] == '-20.50' and summary['wins'] == 0
    rows = horizon_matrix(baseline, observed, Decimal('20.50'))
    assert [r['trades'] for r in rows] == [10, 20, 30, 50, 100]
    for row in rows:
        expected = float(Decimal('-2.05') * row['trades'])
        assert row['drawdown'] == row['sums'] == [expected] * 3
        assert row['drawdown_rank'] == 0
    assert rows[0]['observed_sum'] == -20.5 and rows[0]['sum_rank'] == 0
    assert all(r['observed_sum'] is None and r['sum_rank'] is None for r in rows[1:])
