"""Expected executions from AlphaQuest only. No order capture, SDK or routing input."""
import json
from contextlib import nullcontext
from dataclasses import asdict, replace
from datetime import datetime, timedelta
from decimal import Decimal as D
from itertools import groupby

from .datasets import COLUMNS, PAIRED_COLUMNS
from .execution import Trade, execute, protection_bracket
from .multicharts_audit import stamp
from .multicharts_audit_contract import AUDITS
from .multicharts_market import MINUTE
from .session_calendar import session_date
from .strategies.registry import get_strategy
from .strategy import Bar, BracketIntent, CloseIntent, ExecutionConfig, Position, StopEntriesIntent

SOURCE = "AlphaQuest independent replay v1"


def cached_simulation(archive, binding, market, chart, mapping, bars, calendar, begin=None):
    """Process-local acceleration only. Never reuse an assessment or order result."""
    from .multicharts_market import digest
    cache = vars(archive.store).setdefault("_audit_replays", {})
    key = digest([binding["sha256"], market["sha256"], chart.model_dump(mode="json"), stamp(begin)])
    if key in cache:
        expected, encoded = cache[key]
        if digest(encoded) == expected:
            return json.loads(encoded)
    omitted = {datetime.fromisoformat(t) for t in market.get("omitted_closes", {})}
    result = simulate(chart, mapping, bars, calendar, warm_before=begin, omitted_closes=omitted)
    encoded = json.dumps(result).encode()
    if len(encoded) <= 4 * 1024 * 1024:
        if len(cache) >= 16:
            del cache[next(iter(cache))]
        cache[key] = (digest(encoded), encoded)
    return result


class _Cutoff(Exception):
    """Stop after consuming the entire stream, before research EOF liquidation."""


def completed_candles(minutes, omitted_closes=()):
    """Unmagnified quarter hours. A partial final candle never contributes an execution."""
    def close(bar):
        at = bar.timestamp_utc
        return at + MINUTE * ((-at.minute) % 15)

    pending = None
    n = 0
    for end, group in groupby(minutes, close):
        if pending is not None:
            yield pending
            pending = None
        # The next session must not finalize a candle at an omitted close.
        if end in omitted_closes:
            continue
        n += 1
        rows = list(group)
        # The last observed minute can precede a closed, sparse historical boundary.
        # Only the independently pinned warmup can have such missing price records.
        values = (rows[0].open, max(r.high for r in rows), min(r.low for r in rows), rows[-1].close,
                  sum(r.volume for r in rows), sum(r.up_vol for r in rows), sum(r.down_vol for r in rows))
        day, clock = end.strftime("%m/%d/%Y"), end.strftime("%H:%M")
        pending = Bar(n, end, day, clock, *values, (day, clock, *map(str, values)))
        if rows[-1].timestamp_utc == end:
            yield pending
            pending = None


class _Trace:
    def __init__(self, strategy, chart_orb=False):
        self.strategy = strategy
        self.chart_orb = chart_orb
        if chart_orb:
            # ORB normally converts magnified minutes to decisions in prepare_replay.
            # This stream already consists exclusively of completed decision candles.
            self.prepare_replay = nullcontext
        self.pending = self.position = None
        self.levels = None

    def __getattr__(self, key):
        return getattr(self.strategy, key)

    def on_bar(self, bar, position):
        if self.chart_orb:
            self.strategy._decision_stamp = bar.timestamp_utc
        intent = self.strategy.on_bar(bar, position)
        self.pending = intent if not isinstance(intent, CloseIntent) or intent.timing == "next_open" else None
        if isinstance(intent, BracketIntent):
            self.levels = intent
        return intent

    def on_finish(self, last_bar, position):
        self.position = position
        raise _Cutoff


def breakout_stop(plan, position, tick):
    """The entry bar can have both a named swing exit and a native cap."""
    if not plan.max_stop_distance:
        return "swing"
    cap = replace(plan, stop_price=None, max_stop_distance=None, stop_distance=plan.max_stop_distance)
    native = protection_bracket(cap, position, tick).stop_price
    if native == plan.stop_price:
        return "ambiguous"
    return "native" if protection_bracket(plan, position, tick).stop_price == native else "swing"


def exit_signal(style, trade, minutes, first_stop):
    reason = trade.exit_reason
    if reason == "session_close":
        return "End of Day Exit"
    long = trade.side == "long"
    if reason == "eod_flat":
        return "EOD.L" if long else "EOD.S"
    if reason not in ("stop_loss", "take_profit"):
        return reason
    stop = reason == "stop_loss"
    if style == "event_stack":
        return ("LX-" if long else "SX-") + ("S" if stop else "P")
    first = trade.entry_bar_number == trade.exit_bar_number
    if style == "twin" and (not first or stop and trade.entry_reason.startswith("BO-")):
        if first:
            if first_stop == "ambiguous":
                raise ValueError("Twin swing and native stops coincide. Cannot attribute the entry-bar exit.")
            if first_stop == "native":
                return "Stop Loss"
        return trade.entry_reason + ("S" if stop else "T")
    if style == "orb":
        same_candle = trade.exit_time_utc - trade.entry_time_utc < timedelta(minutes=minutes)
        return ("L-" if long else "S-") + ("SL" if stop else "TP") + ("-FB" if same_candle else "")
    if style == "vwap":
        return ("Long " if long else "Short ") + ("SL" if stop else "TP")
    return "Stop Loss" if stop else "Profit Target"


def simulate(chart, mapping, bars, calendar, *, warm_before=None, omitted_closes=()):
    spec = AUDITS[chart.strategy]
    definition = get_strategy(spec.strategy_id)
    params = definition.parameters(mapping["values"])
    definition.validate_source(params, dict(symbol=chart.symbol, interval_seconds=60,
                                           columns=PAIRED_COLUMNS if spec.series == 2 else COLUMNS))
    # Calculation instrument controls strategy risk distances. Broker multipliers
    # remain on Chart for actual slippage diagnostics.
    tick, point = D(".25"), D(2 if chart.symbol.startswith("MNQ") else 20)
    if spec.strategy_id == "event_stack" and chart.symbol == chart.contract:
        if not chart.tick or not chart.point_value:
            raise ValueError("Event Stack replay needs the chart tick and point value.")
        tick, point = D(str(chart.tick)), D(str(chart.point_value))
    config = ExecutionConfig(D(mapping["model"]["InitCapital"]), tick, point, 0, D(0))
    strategy = definition.create(params, config, instrument_symbol=chart.symbol)
    for attr in ("calendar", "_calendar"):
        if getattr(strategy, attr, None) is not None:
            setattr(strategy, attr, calendar)
    chart_bars = mapping.get("chart_bars", False)
    width = chart.minutes if chart_bars else 1
    trace = _Trace(strategy, chart_bars and spec.replay.protection == "orb")
    first_stop = None
    events, sessions = [], set()
    first = last = None
    warm = 0
    completed = 0

    def observed():
        nonlocal first, last, warm
        for bar in bars:
            at = bar.timestamp_utc
            first, last = first or at, at
            if warm_before and at <= warm_before:
                warm += 1
                if at == calendar.plan(session_date(at)).close:
                    sessions.add(session_date(at))
            yield bar

    def execution_bars():
        nonlocal completed, last
        if not chart_bars:
            yield from observed()
            return
        close = None
        for candle in completed_candles(observed(), omitted_closes):
            close = candle.timestamp_utc
            if warm_before and close <= warm_before:
                completed += 1
            yield candle
        if close is None:
            raise ValueError("No completed 15-minute chart candle at the audit cutoff")
        last = close

    def event(number, role, at, side, name, qty, price, level=None, reason=None):
        entry = role == "Entry"
        diagnostic = (reason == "gap_overdue_flatten" and mapping["values"].get("replay_data_gaps")
                      and warm_before and at < warm_before)
        if not diagnostic and name not in (spec.entries if entry else spec.exits):
            raise ValueError(f"No reviewed execution name for {name}")
        kind = ("Limit" if name == "Profit Target" or reason == "take_profit" else
                "Stop" if name in spec.resting or name == "Stop Loss" else "Market")
        result = dict(trade=number, number=len(events)+1, at=stamp(at), role=role,
                      side="Buy" if (side == "long") == entry else "Sell",
                      quantity=qty, price=float(price), signal=name, kind=kind, reason=reason,
                      strategy=spec.strategy_id, instance=chart.instance, configuration=chart.observation_id,
                      account=chart.account, profile=chart.profile, symbol=chart.symbol, contract=chart.contract,
                      source=SOURCE, qualification="provisional")
        if chart_bars:
            result["bar_minutes"] = width
        if diagnostic:
            result["warmup_only"] = True
        if name in spec.next_bar:
            result["open_at"] = stamp(at - width * MINUTE)
        if level is not None:
            result["level"] = str(level)
        events.append(result)

    position_number = 0

    def entered(intent, bar, reference):
        nonlocal first_stop, position_number
        position_number += 1
        level = None
        if isinstance(trace.pending, StopEntriesIntent):
            level = next(p for order, p in trace.pending.orders if order.side == intent.side)
        pos = Position(intent.contracts, bar.timestamp_utc, reference, bar.bar_number, intent.side)
        trace.levels = protection_bracket(intent.protection, pos, config.tick_size) if intent.protection else None
        if spec.replay.protection == "twin" and intent.reason.startswith("BO-") and intent.protection:
            first_stop = breakout_stop(intent.protection, pos, config.tick_size)
        name = intent.reason if intent.reason != "vwap_pullback" else intent.side.title()
        event(position_number, "Entry", bar.timestamp_utc, intent.side, name, intent.contracts,
              reference, level, intent.reason)

    try:
        for trade in execute(execution_bars(), trace, config, observe_entry=entered):
            if isinstance(trade, Trade):
                level = None
                if trace.levels and trade.exit_reason in ("take_profit", "stop_loss"):
                    level = trace.levels.target_price if trade.exit_reason == "take_profit" else trace.levels.stop_price
                event(position_number, "Exit", trade.exit_time_utc, trade.side,
                      exit_signal(spec.replay.protection, trade, chart.minutes, first_stop), trade.contracts,
                      trade.exit_fill_price, level, trade.exit_reason)
    except _Cutoff:
        pass
    else:
        raise ValueError("Replay did not reach the audit cutoff")
    leading = max(1, getattr(params, "max_bars_back", 1))
    if warm_before and (len(sessions) < mapping["warmup_sessions"] or
                        warm < leading * chart.minutes or (chart_bars and completed < leading)):
        raise ValueError(f"Insufficient warmup before audit. Observed {len(sessions)} session closes, "
                         f"need {mapping['warmup_sessions']} and the full leading bars.")
    result = dict(source=SOURCE, start=stamp(first), end=stamp(last), events=events,
                settings=dict(point_value=str(config.point_value), tick_size=str(config.tick_size),
                              slippage_ticks=0, commission="0", warmup_minutes=warm, bar_minutes=width),
                open_trades=[events[-1]["trade"]] if trace.position else [],
                pending=dict(kind=type(trace.pending).__name__,
                             intent=json.loads(json.dumps(asdict(trace.pending), default=str))) if trace.pending else None)
    if mapping["values"].get("replay_data_gaps"):
        result["settings"]["warmup_gaps"] = {k: v for k, v in strategy.gap_replay_report.items()
                                             if k not in ("largest_gaps", "trades")}
    return result
