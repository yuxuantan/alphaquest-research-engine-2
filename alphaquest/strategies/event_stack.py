"""Event Stack, one-minute Chicago closes. See docs/strategies/event_stack.md."""
from collections import deque
from dataclasses import dataclass, field, fields
from datetime import date, timedelta
from decimal import Decimal as D
from hashlib import sha256
from math import ceil
from pathlib import Path
import re

from ..session_calendar import CT, MNQ_SYMBOL_PATTERN, NQ_SYMBOL_PATTERN
from ..strategy import BracketIntent, CloseIntent, EntryIntent, StopEntriesIntent
from ..strategy_sizing import SizingSupport

STRATEGY_ID = "event_stack"
DESCRIPTION = ("Event Stack · One-minute Chicago closes. FOMC, Monday, expiration, "
               "post-expiration and rebound. Load a year of warmup. Protection starts "
               "after the entry bar. Each partial exit counts as a trade.")
EXECUTION_ASSUMPTION = "event_stack_next_bar_ohlc_partial_target_v3"
PARTIAL_EXITS = True
SUPPORTS_DECISION_CAPTURE = False
SESSION_CALENDAR = dict(id="event_stack", timezone=CT.key,
                        symbol_pattern=f"(?:{MNQ_SYMBOL_PATTERN}|{NQ_SYMBOL_PATTERN})")
SIZING_SUPPORT = SizingSupport(
    fixed_path_check=lambda p: "Partial exits share an entry and cannot be scaled as independent trades.",
    native_check=lambda p: "No entry-bar protection or controlled scale-out sizing.")
# Verbatim decision dates from the supplied study, 2027 tentative.
FOMC = frozenset({
    20160127, 20160316, 20160427, 20160615, 20160727, 20160921, 20161102, 20161214,
    20170201, 20170315, 20170503, 20170614, 20170726, 20170920, 20171101, 20171213,
    20180131, 20180321, 20180502, 20180613, 20180801, 20180926, 20181108, 20181219,
    20190130, 20190320, 20190501, 20190619, 20190731, 20190918, 20191030, 20191211,
    20200129, 20200429, 20200610, 20200729, 20200916, 20201105, 20201216,
    20210127, 20210317, 20210428, 20210616, 20210728, 20210922, 20211103, 20211215,
    20220126, 20220316, 20220504, 20220615, 20220727, 20220921, 20221102, 20221214,
    20230201, 20230322, 20230503, 20230614, 20230726, 20230920, 20231101, 20231213,
    20240131, 20240320, 20240501, 20240612, 20240731, 20240918, 20241107, 20241218,
    20250129, 20250319, 20250507, 20250618, 20250730, 20250917, 20251029, 20251210,
    20260128, 20260318, 20260429, 20260617, 20260729, 20260916, 20261028, 20261209,
    20270127, 20270317, 20270428, 20270609, 20270728, 20270915, 20271117,
})


def source_fingerprint():
    root = Path(__file__).resolve().parents[1]
    digest = sha256()
    for name in ("strategies/event_stack.py", "strategy.py", "execution.py", "intratrade.py",
                 "ohlc_path.py", "session_calendar.py", "multicharts_market.py"):
        digest.update(name.encode() + b"\0" + (root / name).read_bytes())
    from ..session_calendar import calendar_path
    path = calendar_path()
    if path.is_file():
        digest.update(path.read_bytes())
    return digest.hexdigest()


def validate_instrument(parameters, symbol):
    if not isinstance(symbol, str) or not symbol.strip():
        raise ValueError("Event Stack requires an explicit instrument symbol.")


def validate_dataset(dataset):
    if dataset.get("interval_seconds") not in (None, 60) or dataset.get("tick_data"):
        raise ValueError("Event Stack requires one-minute OHLC bars, magnifier off.")


@dataclass(frozen=True, slots=True)
class Parameters:
    use_fomc: bool = True
    use_monday: bool = True
    use_opex: bool = True
    use_rebound: bool = True
    use_post_opex: bool = True
    stop_points: D = D(60)
    tp1_points: D = D(60)
    be_trigger: D = D(100)
    be_offset: D = D(25)
    trail_start: D = D(200)
    trail_dist: D = D(150)
    ibs_max: D = D("0.4")
    dip_atr: D = D("0.4")
    atr_len: int = 14
    first_entry_time: int = 1705
    reb_last_time: int = 1300
    morn_entry_time: int = 830
    fomc_exit_time: int = 1255
    flat_time: int = 1510
    mon_trend_len: int = 200
    qty: int = field(default=6, metadata={"minimum": 1, "description": "Whole units of the selected instrument. TP1 exits floor(qty/2)."})
    max_bars_back: int = field(default=5, metadata={"minimum": 0, "description": "Leading bars skipped as in MultiCharts."})

    def __post_init__(self):
        for item in fields(self):
            value = getattr(self, item.name)
            if type(value) is not item.type:
                raise ValueError(f"Invalid type for {item.name}.")
            if item.type is D:
                if not value.is_finite() or value < 0:
                    raise ValueError(f"{item.name} requires a nonnegative finite decimal.")
            if item.name.endswith("_time") and not (0 <= value <= 2359 and value % 100 < 60):
                raise ValueError(f"{item.name} must be Chicago HHMM.")
        if self.qty < 1 or self.atr_len < 1 or self.stop_points <= 0 or self.max_bars_back < 0:
            raise ValueError("Require positive qty, ATR length and stop, and nonnegative Max Bars Back.")
        if not 0 <= self.mon_trend_len <= 500 or self.ibs_max > 1:
            raise ValueError("Trend length must be 0–500 and IBS must be 0–1.")
        if not (1701 <= self.first_entry_time and self.morn_entry_time < self.flat_time <= 1600
                and self.reb_last_time <= self.flat_time and self.fomc_exit_time <= 1600):
            raise ValueError("Require evening entry, daytime exits and entry windows ending by flat time.")


def session_minute(hhmm):
    return (hhmm // 100 * 60 + hhmm % 100 - 1 - 1020) % 1440


def good_friday(year):
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    g = (b - (b + 8) // 25 + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month, day = divmod(h + l - 7 * m + 114, 31)
    return date(year, month, day + 1) - timedelta(days=2)


def excluded(day):
    m, d, w = day.month, day.day, day.isoweekday()
    return (m == 1 and d <= 2 or w == 1 and m <= 2 and 15 <= d <= 21
            or w == 1 and m == 5 and d >= 25 or m == 6 and 19 <= d <= 20
            or m == 7 and 3 <= d <= 5 or w == 1 and m == 9 and d <= 7
            or m == 11 and w == 5 and 23 <= d <= 29 or m == 12 and 24 <= d <= 26
            or m == 11 and w == 4 and 22 <= d <= 28
            or m == 6 and d == 18 and w == 5 and day.year >= 2022
            or day == good_friday(day.year))


def third_friday(day):
    return day is not None and day.weekday() == 4 and 15 <= day.day <= 21


class EventStack:
    # Historical GenerateExitOnClose also settles on a sparse session's final print.
    historical_exit_on_session_close = True

    def __init__(self, parameters, *, execution_config, instrument_symbol="MNQ"):
        from ..multicharts_market import audit_calendar
        validate_instrument(parameters, instrument_symbol)
        self.tick = execution_config.tick_size
        for key in ("stop_points", "tp1_points", "be_trigger", "be_offset", "trail_start", "trail_dist"):
            if getattr(parameters, key) % self.tick:
                raise ValueError(f"{key} must be a whole number of ticks of {self.tick}.")
        symbol = instrument_symbol.strip().upper()
        self.calendar = audit_calendar(symbol) if re.fullmatch(SESSION_CALENDAR["symbol_pattern"], symbol) else None
        self.session_flattening = dict(enabled=True, mode="event_stack_v3", instrument_symbol=instrument_symbol,
                                       calendar=self.calendar.metadata() if self.calendar else None, timezone=CT.key,
                                       historical_exit="last observed close of a completed session",
                                       flat_time=parameters.flat_time, fomc_exit=parameters.fomc_exit_time)
        self.p = parameters
        self.first = session_minute(parameters.first_entry_time)
        self.last = session_minute(parameters.reb_last_time)
        self.morning = session_minute(parameters.morn_entry_time)
        self.prev_sm = self.signal_session = -1
        self.sessions = self.n_atr = 0
        self.last_day = self.rth_high = self.previous_close = None
        self.closes = deque(maxlen=parameters.mon_trend_len)
        self.mon_ok = True
        self.weak = self.touched = self.rebounded = False
        self.pending = self.active = None

    def _cash_close(self, new_session):
        p = self.p
        high, low, close = self.rth_high, self.rth_low, self.rth_close
        prev = self.previous_close
        tr = high - low if prev is None else max(high, prev) - min(low, prev)
        # Match PowerLanguage double arithmetic before the tick ceiling.
        self.atr = tr if not self.n_atr else self.atr + (tr - self.atr) / p.atr_len
        self.n_atr += 1
        self.weak = False
        if self.n_atr > p.atr_len and high > low:
            self.signal_session = self.sessions + (0 if new_session else 1)
            self.weak = (close - low) / (high - low) < float(p.ibs_max)
            if self.weak:
                ticks = (close - float(p.dip_atr) * self.atr) / float(self.tick)
                self.level = self.tick * (round(ticks) if abs(ticks - round(ticks)) < 1e-9 else ceil(ticks))
            self.touched = self.rebounded = False
        self.previous_close, self.rth_high = close, None
        self.closes.append(close)
        self.mon_ok = (not p.mon_trend_len or len(self.closes) < p.mon_trend_len
                       or close >= sum(self.closes) / p.mon_trend_len)

    def _manage(self, bar, pos, hhmm, new):
        p = self.p
        long = pos.side == "long"
        prefix, sign = ("LX-", 1) if long else ("SX-", -1)
        if new:
            return CloseIntent(prefix + "N")
        if self.active == "FOMC+" and p.fomc_exit_time <= hhmm <= 1600:
            return CloseIntent("LX-F")
        if p.flat_time <= hhmm <= 1600:
            return CloseIntent(prefix + "T")
        if bar.timestamp_utc == self.session_close:
            return CloseIntent("session_close")
        # Signed coordinates make both trailing rules monotone increasing.
        entry = pos.entry_fill_price * sign
        if pos.entry_bar_number == bar.bar_number:
            self.best, self.stop = entry, entry - p.stop_points
        else:
            self.best = max(self.best, bar.high if long else -bar.low)
            if p.be_trigger and self.best >= entry + p.be_trigger:
                self.stop = max(self.stop, entry + p.be_offset)
            if p.trail_start and self.best >= entry + p.trail_start:
                self.stop = max(self.stop, self.best - p.trail_dist)
        if p.tp1_points and p.qty // 2 and pos.contracts == p.qty:
            return BracketIntent(sign * self.stop, sign * (entry + p.tp1_points), p.qty // 2)
        return BracketIntent(sign * self.stop)

    def on_bar(self, bar, position):
        p = self.p
        if bar.bar_number <= p.max_bars_back:
            return None
        local = bar.timestamp_utc.astimezone(CT)
        t = local.hour * 100 + local.minute
        sm = session_minute(t)
        day = local.date() + timedelta(days=int(t > 1600))
        new = self.prev_sm < 0 or sm < self.prev_sm
        self.prev_sm = sm
        if new:
            self.sessions += 1
            self.evening_done = self.morning_done = False
            self.bad = excluded(day)
            self.fomc = day.year * 10000 + day.month * 100 + day.day in FOMC
            self.monday = day.weekday() == 0 and not self.fomc
            self.opex, self.post = third_friday(day), third_friday(self.last_day)
            self.session_close = self.calendar.plan(day).close if self.calendar else None
        self.last_day = day
        if position and position.entry_bar_number == bar.bar_number:
            self.active = self.pending
            if self.active in ("REB+", "REB+M"):
                self.rebounded = True

        if new and self.rth_high is not None:
            self._cash_close(True)
        elif 830 < t <= 1500:
            high, low = float(bar.high), float(bar.low)
            if self.rth_high is None:
                self.rth_high, self.rth_low = high, low
            else:
                self.rth_high, self.rth_low = max(self.rth_high, high), min(self.rth_low, low)
            self.rth_close = float(bar.close)
            if t == 1500:
                self._cash_close(new)

        rebound = self.weak and not self.rebounded and self.sessions == self.signal_session
        if rebound and self.first <= sm <= self.last and bar.low <= self.level:
            self.touched = True
        eligible = position is None and not self.bad
        name = None
        if t > 1600 and sm >= self.first and not self.evening_done:
            self.evening_done = True
            if eligible and p.use_fomc and self.fomc:
                name = "FOMC+"
            elif eligible and p.use_monday and self.monday and self.mon_ok:
                name = "MON+"
        if t <= 1600 and sm >= self.morning and not self.morning_done:
            self.morning_done = True
            if eligible and p.use_opex and self.opex:
                name = "OPEX-"
            elif eligible and p.use_post_opex and self.post:
                name = "POST+"
        if position:
            return self._manage(bar, position, t, new)
        if not name and eligible and p.use_rebound and rebound and self.touched and sm + 1 <= self.last:
            name = "REB+M" if bar.close >= self.level else "REB+"
        if name:
            self.pending = name
            entry = EntryIntent(p.qty, name, side="short" if name == "OPEX-" else "long", timing="next_open")
            return StopEntriesIntent(((entry, self.level),)) if name == "REB+" else entry
        return None

    def on_finish(self, last_bar, position):
        if position:
            raise ValueError("Event Stack history ends with open exposure. Include the observed exit.")
