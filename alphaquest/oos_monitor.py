"""Chart data for one verified frozen OOS configuration, in native currency units."""
from bisect import bisect_left
from decimal import Decimal
from functools import lru_cache

import numpy as np

from .decimal_math import add, subtract
from .oos_degradation import closed_trades, linear_percentile, reference_paths
from .prop.desk_diagnostics import CONE_PATHS, HORIZONS, SEED, cone


def period(trades, offset, first_trade):
    net = high = maximum_depth = gains = losses = Decimal(0)
    curve = []
    wins = 0
    for index, (date, value) in enumerate(trades, first_trade):
        net = add(net, value)
        high = max(high, net)
        drawdown = subtract(net, high)
        maximum_depth = min(maximum_depth, drawdown)
        if value > 0:
            wins += 1
            gains = add(gains, value)
        elif value < 0:
            losses = subtract(losses, value)
        curve.append([index, date, float(add(offset, net)), float(drawdown)])
    count = len(trades)
    return curve, dict(trades=count, wins=wins, net=str(net), max_drawdown=str(maximum_depth),
                       average=float(net / count) if count else None,
                       win_rate=100 * wins / count if count else None,
                       profit_factor=float(gains / losses) if losses else None)


def chart_points(points):
    """Keep endpoints and equity/drawdown extrema in each older display bucket."""
    step = max(1, (len(points) + 299) // 300)
    if step <= 4:
        return points
    output = []
    for start in range(0, len(points), step):
        chunk = points[start:start + step]
        indices = {0, len(chunk) - 1}
        for column in (2, 3):
            indices.update((min(range(len(chunk)), key=lambda i: chunk[i][column]),
                            max(range(len(chunk)), key=lambda i: chunk[i][column])))
        output.extend(chunk[i] for i in sorted(indices))
    return output


def horizon_matrix(training, observed, current_depth):
    equity, depths, unit = reference_paths(training)
    rows = []
    for length in HORIZONS:
        sums = sorted(equity[:, length - 1].tolist())
        losses = sorted(depths[:, :length].max(axis=1).tolist())
        actual = sum((net for _, net in observed[-length:]), Decimal(0)) if len(observed) >= length else None
        rows.append(dict(trades=length, drawdown=[float(-linear_percentile(losses,p,unit)) for p in (5,50,95)],
                         drawdown_rank=100 * bisect_left(losses,current_depth / unit) / len(losses),
                         sums=[float(linear_percentile(sums,p,unit)) for p in (5,50,95)],
                         observed_sum=float(actual) if actual is not None else None,
                         sum_rank=100 * bisect_left(sums,actual / unit) / len(sums) if actual is not None else None))
    return rows


@lru_cache(maxsize=16)
def charts(is_path, is_hash, is_count, is_net, oos_path, oos_hash, oos_count, oos_net, current_depth, high_trade):
    training = closed_trades(is_path, is_count, is_net, is_hash)
    observed = closed_trades(oos_path, oos_count, oos_net, oos_hash)
    if not training or not observed:
        raise ValueError('The monitor requires closed trades in both periods.')
    earlier, baseline = period(training, Decimal(0), 1)
    later, held = period(observed, Decimal(is_net), len(training) + 1)
    recent = observed[-100:]
    net = sum((value for _, value in recent), Decimal(0))
    bands = cone([float(v) for _, v in training], len(recent), np.random.Generator(np.random.PCG64(SEED)),
                 CONE_PATHS, float(net))
    boundary = len(later) - len(recent)
    # Include both positions around the split and the exact anchor of the cone.
    curve = [[0, training[0][0], 0., 0.], *chart_points(earlier),
             *chart_points(later[:boundary]), *later[boundary:]]
    return dict(curve=curve, cone=bands, matrix=horizon_matrix(training, observed, Decimal(current_depth)),
                recent_net=str(net), recent_start=recent[0][0], is_summary=baseline, oos_summary=held,
                last_high_date=observed[high_trade-1][0] if high_trade else None)
