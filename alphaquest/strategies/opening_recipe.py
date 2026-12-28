"""Research-only StrategyDefinition. No manual registry entry or generated code."""
from dataclasses import dataclass, field
from datetime import timedelta
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
import sys

from .. import event_detection
from ..event_plan import POLICY
from ..execution import protection_bracket
from ..optimization_cache import digest
from ..session_calendar import CT, load_calendar
from ..strategy import CloseIntent, EntryIntent, EntryProtection
from ..strategy_sizing import SizingSupport
from .registry import StrategyDefinition

STRATEGY_ID = 'research_opening_recipe_v1'
DESCRIPTION = 'Development only · one MNQ after an upside opening break'
EXECUTION_ASSUMPTION = 'next_open_attached_protection_modeled_ohlc'
PRIMITIVES = dict(
    version='opening-operations-v1', symbol='MNQ', clock='America/Chicago',
    reset='Each Chicago session, 08:31. Require all 30 completed minutes through 09:00.',
    range=POLICY['range'], break_above='First subsequent completed close strictly above high',
    continuation='Only the immediately following close strictly above high, long',
    inside_range='First later close strictly inside the range, short',
    below_vwap='First later close strictly below VWAP, short. '+POLICY['vwap'],
    entry='One submission per session. Next minute open only. Cancel at or beyond adverse stop.',
    stop='Signal low minus ticks for long or high plus ticks for short. Active on fill.',
    target='Zero disables. Otherwise ticks from fill. Native modeled OHLC order.',
    end='Close at horizon from signal or earlier of 09:25 and calendar close minus five minutes.',
    missing='Reject incomplete coverage. No interpolation, overnight holds or EOF liquidation.')


def unsupported(parameters):
    return 'Exploratory one-contract backtests only. Account sizing and campaign admission unavailable.'


SIZING_SUPPORT = SizingSupport(unsupported, unsupported)
CATEGORY = dict(refinement_kind='categorical')


@dataclass(frozen=True)
class Parameters:
    trigger: str = field(default='continuation', metadata=CATEGORY)
    latest: str = field(default='09:15', metadata=CATEGORY)
    hold_minutes: int = field(default=5, metadata=CATEGORY)
    stop_ticks: int = field(default=1, metadata=dict(minimum=1, maximum=4))
    target_ticks: int = field(default=0, metadata=CATEGORY)
    contracts: int = field(default=1, metadata=dict(minimum=1, maximum=1))

    def __post_init__(self):
        if (type(self.trigger) is not str or self.trigger not in ('continuation','inside_range','below_vwap')
                or type(self.latest) is not str or self.latest not in ('09:10','09:15','09:20')
                or any(type(x) is not int for x in (self.stop_ticks,self.hold_minutes,self.contracts,self.target_ticks))
                or self.hold_minutes not in (3,5,10) or not 1 <= self.stop_ticks <= 4
                or self.target_ticks not in (0,4,8,12) or self.contracts != 1):
            raise ValueError('Unknown opening primitive, clock, size or tick distance.')


def validate_instrument(parameters, symbol):
    if symbol != 'MNQ':
        raise ValueError('Research opening rules require MNQ.')


def validate_dataset(data):
    if data.get('tick_data') or data['source_timezone'] != 'America/Chicago':
        raise ValueError('Only Chicago minute bars are supported.')


class OpeningRecipe:
    def __init__(self, parameters, execution_config, instrument_symbol):
        validate_instrument(parameters,instrument_symbol)
        if execution_config.tick_size != Decimal('.25') or execution_config.point_value != 2:
            raise ValueError('Invalid MNQ units.')
        self.p = parameters
        self.tick = execution_config.tick_size
        self.calendar = load_calendar(symbol='MNQ')
        self.trace = []
        self.previous = None
        self.spec = dict(trigger=parameters.trigger, rule=dict(latest='09:20'),
                         policy=POLICY, costs=dict(tick='0.25'), horizons=[parameters.hold_minutes])

    def allow_entry_fill(self, bar):
        # Native admission at the open. No high, low, close or volume here.
        if bar.timestamp_utc != self.previous + timedelta(minutes=1):
            raise ValueError('Missing next minute.')
        allowed = bar.open > self.stop if self.long else bar.open < self.stop
        if not allowed:
            self.trace.append(dict(at=bar.timestamp_utc.isoformat(), action='gap_cancel', open=str(bar.open)))
        return allowed

    def on_bar(self, bar, position):
        at = bar.timestamp_utc.astimezone(CT)
        clock = at.strftime('%H:%M')
        if bar.tick_window is not None or bar.flow is not None or at.second or at.microsecond or bar.volume <= 0:
            raise ValueError('Expected one completed public minute with positive volume.')
        if self.previous is None or self.previous.astimezone(CT).date() != at.date():
            if (clock != '08:31' or position is not None or
                    (self.previous is not None and self.previous < self.end)):
                raise ValueError('Incomplete session or carried position.')
            self.end = self.calendar.plan(at.date(),925).cutoff
            if not self.end or self.end <= at.replace(hour=9,minute=0):
                raise ValueError('No opening coverage.')
            self.prefix = {}
            self.consumed = False
        elif bar.timestamp_utc != self.previous + timedelta(minutes=1):
            raise ValueError('Missing minute.')
        self.previous = bar.timestamp_utc
        if at > self.end:
            raise ValueError('Unexpected bar after calendar cutoff.')
        if position is not None:
            if at >= self.exit_at:
                self.trace.append(dict(at=self.previous.isoformat(), action='time_exit'))
                return CloseIntent('recipe_time_exit')
            return protection_bracket(self.protection,position,self.tick)
        if self.consumed or clock > '09:20':
            return
        self.prefix[clock] = bar
        if clock <= '09:00':
            return
        # Bounded prefix (<=50 bars). Use exactly the reviewed M4 detector, no labels or role flags.
        session = dict(day=str(at.date()),end=clock,kind='opening',block=1,candidate=True)
        signals, _, issues, _ = event_detection.detect(self.spec, session, self.prefix)
        if issues:
            raise ValueError('Invalid opening feature coverage.')
        if not signals:
            self.trace.append(dict(at=self.previous.isoformat(), action='no_signal', close=str(bar.close)))
            return
        self.consumed = True
        row = dict(at=self.previous.isoformat(), action='late_signal', **{k:signals[0][k] for k in
                   ('close','break_utc','range_high','range_low','vwap','range_known_utc')})
        self.trace.append(row)
        if clock > self.p.latest or at >= self.end:
            return
        self.long = self.p.trigger == 'continuation'
        distance = self.tick*self.p.stop_ticks
        self.stop = bar.low-distance if self.long else bar.high+distance
        if self.stop <= 0 or self.stop % self.tick or not (self.stop < bar.close if self.long else self.stop > bar.close):
            raise ValueError('Invalid adverse signal stop.')
        self.exit_at = min(self.end, at+timedelta(minutes=self.p.hold_minutes))
        self.protection = EntryProtection(stop_price=self.stop,
            target_distance=self.tick*self.p.target_ticks if self.p.target_ticks else None)
        row.update(action='submit',stop=str(self.stop),deadline=self.exit_at.isoformat())
        return EntryIntent(1,'opening_'+self.p.trigger,side='long' if self.long else 'short',
                           timing='next_open',initial_stop=self.stop,protection=self.protection,
                           exit_deadline_utc=self.exit_at.astimezone(bar.timestamp_utc.tzinfo))

    def on_finish(self, last_bar, position):
        if position is not None or self.previous != self.end:
            raise ValueError('Truncated session. No invented liquidation.')


DEFINITION = StrategyDefinition(sys.modules[__name__],OpeningRecipe,
                                accepts_execution_config=True,accepts_instrument=True)


def compile_recipe(values):
    """Regenerate every identity from reviewed local sources on admission and in the worker."""
    parameters = DEFINITION.parameters(values)
    rule = dict(version='opening-recipe-v1', primitives=PRIMITIVES,
                strategy=DEFINITION.provenance(parameters), sizing=DEFINITION.sizing.describe(parameters),
                primitive_sha256=digest([PRIMITIVES,sha256(Path(event_detection.__file__).read_bytes()).hexdigest()]),
                compiler_sha256=sha256(Path(__file__).read_bytes()).hexdigest())
    return dict(rule, definition_sha256=digest(rule))


def restore(record):
    values = record['strategy']['parameters']
    if compile_recipe(values) != record:
        raise ValueError('Missing or incompatible generated definition.')
    return DEFINITION.parameters(values)
