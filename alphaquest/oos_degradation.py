"""Closed-trade drawdown states for chronological campaign assessment."""
import csv
import hashlib
import io
from datetime import datetime
from decimal import Decimal
from functools import lru_cache

from .decimal_math import add, subtract, multiply
from .oos_criteria import POLICY


def drawdown_status(trades, warning_depth, critical_depth):
    """Walk chronological (close time, net P&L) pairs from a flat equity origin."""
    warning, critical = Decimal(str(warning_depth)), Decimal(str(critical_depth))
    if not (0 <= warning <= critical):
        raise ValueError('Drawdown lines must be ordered nonnegative depths.')
    equity = high = deepest = depth = Decimal(0)
    state = 'Good'
    last_high = 0
    counts = dict(Good=0, Warning=0, Critical=0)
    changes = []
    for index, (date, net) in enumerate(trades, 1):
        equity = add(equity, Decimal(str(net)))
        high = max(high, equity)
        previous_depth, depth = depth, subtract(high, equity)
        deepest = max(deepest, depth)
        previous_state = state
        if depth == 0:
            last_high, deepest = index, Decimal(0)
            state, reason = 'Good', 'Equity reached its high'
        elif previous_depth <= critical < depth:
            state, reason = 'Critical', 'Crossed the critical line'
        elif state == 'Critical' and multiply(depth, Decimal(2)) <= deepest:
            state, reason = 'Warning', 'Recovered half the drawdown since the high'
        elif state == 'Good' and depth > warning:
            state, reason = 'Warning', 'Crossed the warning line'
        elif state == 'Warning' and multiply(depth, Decimal(2)) < warning:
            state, reason = 'Good', 'Drawdown fell below half the warning line'
        counts[state] += 1
        if state != previous_state:
            changes.append(dict(trade=index, date=date, status=state, reason=reason, drawdown=str(-depth)))
    return dict(status=state if sum(counts.values()) else None, warning_depth=str(warning),
                critical_depth=str(critical), current_depth=str(depth), deepest_since_high=str(deepest),
                last_high_trade=last_high, counts=counts, changes=changes)


def closed_trades(path, expected_count, expected_net, expected_sha256=None):
    """Read native close order and reconcile the source to the saved report."""
    trades = []
    previous = None
    content = path.read_bytes()
    if expected_sha256 is not None and hashlib.sha256(content).hexdigest() != expected_sha256:
        raise ValueError('Frozen IS trade ledger checksum changed.')
    total = Decimal(0)
    with io.StringIO(content.decode('utf-8'), newline='') as stream:
        for number, row in enumerate(csv.DictReader(stream), 1):
            close = datetime.fromisoformat(row['exit_time_utc'].replace('Z', '+00:00'))
            net = Decimal(row['net_pnl'])
            if (close.utcoffset() is None or previous is not None and close < previous
                    or int(row['trade_number']) != number or not net.is_finite()):
                raise ValueError('Invalid chronological closed-trade ledger.')
            trades.append((row['exit_time_utc'], net))
            total = add(total, net)
            previous = close
    if len(trades) != expected_count or total != Decimal(str(expected_net)):
        raise ValueError('Trade count or net P&L differs from the saved report.')
    return trades


def recent_trade_comparison(is_trades, oos_trades):
    """Match the most recent held-out stretch to equal-length IS trade draws."""
    import numpy as np
    from .prop.desk_diagnostics import CONE_PATHS, SEED, cone

    window = oos_trades[-100:]
    if not window or not is_trades:
        return None
    net = sum((value for _, value in window), Decimal(0))
    paths = cone([float(value) for _, value in is_trades], len(window),
                 np.random.Generator(np.random.PCG64(SEED)), CONE_PATHS, float(net))
    return dict(trades=len(window), start=window[0][0], end=window[-1][0],
                observed_net=str(net), endpoint_percentile=paths['observed_endpoint_percentile'],
                percentiles=list(paths['percentiles']), bands=paths['points'][-1]['bands'],
                paths=CONE_PATHS, seed=SEED, reference='IS')


def reference_paths(reference_trades):
    """IS-sampled equity and drawdown, in integer ledger units, for the frozen policy."""
    import numpy as np

    if not reference_trades:
        raise ValueError('Drawdown calibration requires closed reference trades.')
    # Work in exact ledger units so floating-point accumulation cannot turn
    # touching a line into a crossing. NumPy uses Python integers for large ledgers.
    values = [Decimal(str(net)) for _, net in reference_trades]
    exponent = min(value.as_tuple().exponent for value in values)
    unit = Decimal((0, (1,), exponent))
    integers = [int(multiply(value, Decimal((0, (1,), -exponent)))) for value in values]
    paths, horizon = POLICY['drawdown_paths'], POLICY['critical_trades']
    dtype = np.int64 if max(map(abs, integers)) * horizon < 2**63 else object
    rng = np.random.Generator(np.random.PCG64(POLICY['drawdown_seed']))
    samples = np.asarray(integers, dtype=dtype)[rng.integers(len(values), size=(paths, horizon))]
    equity = np.cumsum(samples, axis=1)
    depths = np.maximum(0, np.maximum.accumulate(equity, axis=1)) - equity
    return equity, depths, unit


def linear_percentile(ordered, percentile, unit):
    rank, remainder = divmod(percentile * (len(ordered) - 1), 100)
    lower, upper = int(ordered[rank]), int(ordered[min(rank + 1, len(ordered) - 1)])
    interpolated = add(Decimal(lower), multiply(Decimal(upper - lower), Decimal(remainder).scaleb(-2)))
    return multiply(interpolated, unit)


def drawdown_lines(reference_trades):
    """Return the p95 maximum closed-trade drawdown over 10 and 100 trades."""
    import numpy as np
    _, depths, unit = reference_paths(reference_trades)
    return tuple(linear_percentile(np.sort(depths[:, :length].max(axis=1)), 95, unit)
                 for length in (POLICY['warning_trades'], POLICY['critical_trades']))


def calibration_for(trades, checksum):
    warning, critical = drawdown_lines(trades)
    return dict(trades_sha256=checksum, warning_depth=str(warning), critical_depth=str(critical))


def frozen_calibration(path, capture, checksum):
    trades = closed_trades(path, capture['closed_trades'], capture['total_net_pnl'], checksum)
    return calibration_for(trades, checksum)


def measure(is_trades, oos_path, capture, calibration, checksum=None):
    trades = closed_trades(oos_path, capture['closed_trades'], capture['total_net_pnl'], checksum)
    result = drawdown_status(trades, calibration['warning_depth'], calibration['critical_depth'])
    return dict(result, recent_trades=recent_trade_comparison(is_trades, trades))


def measure_frozen(runs_root, oos_path, research, capture):
    parent_id = research['parent_run_id']
    candidate = next((c for c in research['frozen_candidates'] if c['run_id'] == parent_id), None)
    if candidate is None or runs_root is None:
        raise ValueError('The frozen IS reference is unavailable.')
    calibration, reference = candidate['calibration'], candidate['is_reference']
    is_trades = closed_trades(runs_root / parent_id / 'trades.csv', reference['closed_trades'],
                              reference['total_net_pnl'], calibration['trades_sha256'])
    return measure(is_trades, oos_path, capture, calibration)


@lru_cache(maxsize=64)
def saved_measurements(is_path, is_hash, is_count, is_net, oos_path, oos_hash, oos_count, oos_net):
    """Reuse deterministic degradation calculations only after the caller verifies both source identities."""
    trades = closed_trades(is_path, is_count, is_net, is_hash)
    calibration = calibration_for(trades, is_hash)
    measured = measure(trades, oos_path, dict(closed_trades=oos_count, total_net_pnl=oos_net), calibration, oos_hash)
    return calibration, measured
