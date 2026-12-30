"""Declarative intraday setups for the isolated autonomous program."""
from collections import deque
from dataclasses import dataclass, field
from datetime import timedelta
from decimal import Decimal
import sys

from ..execution import protection_bracket
from ..session_calendar import CT, load_calendar
from ..strategy import CloseIntent, EntryIntent, EntryProtection
from ..strategy_sizing import SizingSupport
from .registry import StrategyDefinition

STRATEGY_ID = 'research_sequence_v1'
DESCRIPTION = 'Development only · ordered one-minute setup and range break or rejection'
EXECUTION_ASSUMPTION = 'next_open_attached_protection_modeled_ohlc'
SIZING_SUPPORT = SizingSupport(
    fixed_path_check=lambda p: None,
    native_check=lambda p: 'Development only. No native account control or percentage sizing.')
MINUTE = timedelta(minutes=1)
WINDOWS = (6, 12, 24)
HOLDS = (3, 5, 7)
OPERATORS = {
    1: 'green candle', 2: 'red candle', 3: 'volume rises', 4: 'volume falls',
    5: 'range widens', 6: 'range narrows',
}
MAX_DEPTH = 5
CATEGORY = dict(refinement_kind='categorical', fixed_in_grid=True)


def decode(pattern):
    # One nonzero digit per completed minute, oldest first. No expression parser.
    if type(pattern) is not int or not 1 <= pattern < 10**MAX_DEPTH:
        raise ValueError('Invalid setup length.')
    steps = tuple(map(int, str(pattern)))
    if any(step not in OPERATORS for step in steps):
        raise ValueError('Unknown setup operator.')
    return steps


@dataclass(frozen=True)
class Parameters:
    pattern: int = field(default=1, metadata=CATEGORY)
    lookback: int = field(default=6, metadata=CATEGORY)
    long: bool = True
    breakout: bool = True
    hold_minutes: int = field(default=5, metadata=dict(minimum=3, maximum=7))

    def __post_init__(self):
        steps = decode(self.pattern)
        if (type(self.long) is not bool or type(self.breakout) is not bool
                or type(self.lookback) is not int or self.lookback not in WINDOWS
                or len(steps) >= self.lookback
                or type(self.hold_minutes) is not int or self.hold_minutes not in HOLDS):
            raise ValueError('Invalid setup direction, trigger, lookback or holding time.')


def matches(step, previous, bar):
    if step == 1:
        return bar.close > bar.open
    if step == 2:
        return bar.close < bar.open
    if step == 3:
        return bar.volume > previous.volume
    if step == 4:
        return bar.volume < previous.volume
    if step == 5:
        return bar.high - bar.low > previous.high - previous.low
    if step == 6:
        return bar.high - bar.low < previous.high - previous.low
    raise ValueError('Unknown setup operator.')


def trigger(p, bar, low, high):
    if p.breakout:
        return bar.close > high if p.long else bar.close < low
    swept = bar.low < low if p.long else bar.high > high
    return swept and low < bar.close < high


def validate_instrument(parameters, symbol):
    if symbol not in ('NQ', 'MNQ'):
        raise ValueError('Sequence discovery requires NQ or MNQ.')


def validate_dataset(dataset):
    if dataset.get('tick_data') or dataset.get('interval_seconds') not in (None, 60):
        raise ValueError('Sequence discovery requires completed minute bars.')


class SequenceStrategy:
    """Use a contiguous prior range. A submission consumes the session even on cancellation."""
    def __init__(self, parameters, execution_config, instrument_symbol):
        self.p = parameters
        self.tick = execution_config.tick_size
        validate_instrument(parameters, instrument_symbol)
        if self.tick != Decimal('.25') or execution_config.point_value != (20 if instrument_symbol == 'NQ' else 2):
            raise ValueError('Unexpected contract settings.')
        self.calendar = load_calendar(symbol=instrument_symbol)
        self.steps = decode(parameters.pattern)
        self.history = deque(maxlen=parameters.lookback)
        self.previous = self.day = None

    def validate_holding_bar(self, bar, position):
        if position is not None and bar.timestamp_utc != self.previous + MINUTE:
            raise ValueError('Missing minute while a sequence position was open.')

    def allow_entry_fill(self, bar):
        if bar.timestamp_utc != self.previous + MINUTE:
            return False
        return bar.open > self.stop if self.submitted_long else bar.open < self.stop

    def signal(self, bar, local):
        h = self.history
        if not all(matches(step, h[i-1], h[i]) for i, step in enumerate(self.steps, -len(self.steps))):
            return False
        return trigger(self.p, bar, min(x.low for x in h), max(x.high for x in h))

    def order_terms(self):
        return self.p.long, self.p.hold_minutes

    def on_bar(self, bar, position):
        stamp = bar.timestamp_utc
        if stamp.second or stamp.microsecond or bar.flow is not None:
            raise ValueError('Sequence discovery requires minute closes.')
        if self.previous is not None and stamp != self.previous + MINUTE:
            self.history.clear()
        self.previous = stamp
        if position is not None:
            if stamp >= self.deadline:
                return CloseIntent('sequence_time_exit')
            return protection_bracket(self.protection, position, self.tick)

        local = stamp.astimezone(CT)
        if not 831 <= local.hour*100 + local.minute <= 1100:
            return
        if local.date() != self.day:
            self.day = local.date()
            self.cutoff = self.calendar.plan(self.day).cutoff
            self.history.clear()
            self.used = False
        if self.used or self.cutoff is None:
            return
        h = self.history
        if len(h) == self.p.lookback and self.signal(bar, local):
            long, hold = self.order_terms()
            deadline = stamp + hold*MINUTE
            if deadline > self.cutoff:
                return
            self.used = True
            self.submitted_long = long
            self.deadline = deadline
            self.stop = bar.low-self.tick if long else bar.high+self.tick
            if self.stop <= 0 or self.stop % self.tick:
                raise ValueError('Invalid signal stop.')
            self.protection = EntryProtection(stop_price=self.stop)
            return EntryIntent(1, 'range_break' if self.p.breakout else 'range_rejection',
                               exit_deadline_utc=deadline, side='long' if long else 'short',
                               timing='next_open', initial_stop=self.stop, protection=self.protection)
        h.append(bar)

    def on_finish(self, last_bar, position):
        if position is not None:
            raise ValueError('Incomplete sequence position. No synthetic liquidation.')


class SavedDefinition(StrategyDefinition):
    """Allow saved schedule checks without exposing a manual strategy or OOS launch."""
    def validate_source(self, parameters, dataset):
        raise ValueError('Sequence strategies require an approved autonomous program.')


def reject(*args, **kwargs):
    raise ValueError('Sequence strategies require an approved autonomous program.')


DEFINITION = StrategyDefinition(sys.modules[__name__], SequenceStrategy,
                                accepts_execution_config=True, accepts_instrument=True)
SAVED = SavedDefinition(sys.modules[__name__], reject)
