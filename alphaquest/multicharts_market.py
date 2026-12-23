"""Read only approved, independently published minute files or library datasets."""
import base64
import csv
import hashlib
import io
import json
import os
import re
import zlib
from dataclasses import replace
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from functools import lru_cache
from itertools import groupby
from pathlib import Path
from zoneinfo import ZoneInfo

from .datasets import COLUMNS, parse_csv_row
from .multicharts_audit import stamp
from .prop.native_market_hours import scheduled_pause_bar_labels
from .session_calendar import CT, load_calendar, session_date
from .strategy import Bar

MINUTE = timedelta(minutes=1)
DAY = timedelta(days=1)
UTC = timezone.utc
COMMON = dict(Exchange="CME", SessionsName="Default", SessionsId="0",
              FieldName="Trade", TimeZoneName="Exchange")


def digest(value):
    return hashlib.sha256(value if isinstance(value, bytes) else
                          json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def audit_calendar(symbol, path=None):
    """Local extension only. Do not change the research calendar or its identity."""
    cal = load_calendar(path, symbol=symbol)
    if path or cal.end != date(2026, 11, 2):
        return cal
    # AMP Futures 2026 Thanksgiving and Christmas Globex schedules (see docs).
    extra = {"2026-11-26": "12:00", "2026-11-27": "12:15", "2026-12-24": "12:15", "2026-12-25": ""}
    entries = {date.fromisoformat(d): dict(closure_type="early_close" if t else "full_close",
                                           close_time_local=t) for d, t in extra.items()}
    return replace(cal, end=date(2026, 12, 31), entries={**cal.entries, **entries},
                   sha256=digest([cal.sha256, extra, "2026-12-31"]))


def labels(calendar, start, cutoff):
    day = session_date(start)
    while day <= session_date(cutoff):
        close = calendar.plan(day).close
        if close:
            at = datetime.combine(day - DAY, time(17, 1), CT).astimezone(UTC)
            pause = scheduled_pause_bar_labels(day)
            last = min(close.astimezone(UTC), cutoff)
            while at <= last:
                if at >= start and at not in pause:
                    yield at
                at += MINUTE
        day += DAY


def directory():
    return Path(os.getenv("ALPHAQUEST_MC_REPLAY_DIR") or
                Path(os.getenv("LOCALAPPDATA") or Path.home()) / "AlphaQuest/TradeAuditReplay")


def local_file(root, name, suffix):
    if not re.fullmatch(r"[a-zA-Z0-9_. -]+", name) or not name.lower().endswith(suffix):
        raise ValueError("Use a plain local filename ending in " + suffix)
    path = (root / name).resolve()
    if path.parent != root.resolve():
        raise ValueError("Replay file outside approved directory")
    return path


class Archive:
    """One consistent source revision per import. No path comes from the browser or workspace."""
    def __init__(self, store, root=None):
        self.store = store
        self.root = root or directory()
        self.files = {}
        self.calendars = {}
        self.manifest = None

    def read(self, name):
        path = local_file(self.root, name, Path(name).suffix or ".json")
        before = path.stat()
        raw = path.read_bytes()
        after = path.stat()
        if (before.st_mtime_ns, before.st_size, before.st_ino) != (
                after.st_mtime_ns, after.st_size, after.st_ino):
            raise ValueError(f"{name} changed during capture. Retry after publication.")
        return raw

    def sources(self):
        if self.manifest is None:
            try:
                config = json.loads(self.read("sources.json"))
                if (not isinstance(config, dict) or not isinstance(config.get("series"), list)
                        or not isinstance(config.get("references", []), list)
                        or not all(isinstance(x, dict) for x in config["series"] + config.get("references", []))):
                    raise ValueError("Invalid sources.json. Supply a series list and optional references list.")
                self.manifest = config
            except FileNotFoundError:
                raise ValueError("No approved market archive. Configure sources.json and a scheduled minute export.") from None
        return self.manifest

    def calendar(self, symbol):
        name = self.sources().get("calendar")
        if symbol not in self.calendars:
            self.calendars[symbol] = audit_calendar(symbol, local_file(self.root, name, ".csv") if name else None)
        return self.calendars[symbol]

    def history_calendar(self, chart):
        basis = {s.get("days_back", "calendar") for s in self.resolve(chart)}
        if basis == {"calendar"}:
            return None
        if basis != {"sessions"}:
            raise ValueError("Need the same verified Days Back convention on every series")
        return self.calendar(chart.symbol)

    def resolve(self, chart):
        resolved = []
        for i, series in enumerate(chart.series, 1):
            symbol = series["Symbol"]
            if (any(series.get(k) != v for k, v in COMMON.items()) or
                    series["ResolutionSizeId"] != str(chart.minutes) or
                    series["RealTimeSymbol"] != symbol):
                raise ValueError(f"Data{i} requires a single CME Default exchange-time trade series")
            if not re.fullmatch(r"M?NQ[HMUZ]\d{1,4}" if i == 1 else r"M?ES[HMUZ]\d{1,4}", symbol):
                raise ValueError(f"Data{i} needs an exact dated contract. Continuous or unknown series unsupported.")
            choices = [s for s in self.sources()["series"] if s["symbol"] == symbol
                       and s["provider"] == series["DataFeed"]]
            if len(choices) != 1:
                raise ValueError(f"Need one approved {series['DataFeed']} minute source for Data{i} {symbol}")
            spec, = choices
            if (spec["convention"] != "CME-Default-trade-1m-close" or
                    bool(spec.get("file")) == bool(spec.get("dataset")) or not spec["identity"]):
                raise ValueError("Declare one dated close-labelled minute source with a stable identity")
            for previous in resolved:
                if (spec.get("file") and previous.get("file") and
                        local_file(self.root, spec["file"], ".csv").samefile(
                            local_file(self.root, previous["file"], ".csv"))
                        or spec.get("dataset") and spec["dataset"] == previous.get("dataset")):
                    raise ValueError("Data1 and Data2 require distinct source files or datasets")
            resolved.append(spec)
        return resolved

    def raw(self, spec):
        key = digest(spec)
        if key not in self.files:
            if spec.get("file"):
                local_file(self.root, spec["file"], ".csv")
                raw = self.read(spec["file"])
            else:
                meta = self.store.get(spec["dataset"])
                if (not meta or meta["symbol"] != spec["symbol"] or meta.get("tick_data")
                        or meta["source_timezone"] != spec["timezone"] or meta["columns"] != COLUMNS):
                    raise ValueError("Library source symbol, format or timezone mismatch")
                raw = self.store.get(spec["dataset"], download=True)
                if digest(raw) != meta["sha256"]:
                    raise ValueError("Library source digest mismatch")
            self.files[key] = raw
        return self.files[key]

    def acquire(self, chart, start, cutoff):
        specs = self.resolve(chart)
        calendar = self.calendar(chart.symbol)
        series = []
        for spec in specs:
            try:
                series.append(select(self.raw(spec), spec, start, cutoff))
            except FileNotFoundError:
                raise ValueError(f"Scheduled {spec['symbol']} export missing. Check archive publication.") from None
        primary = series[0]
        if any(s.keys() != primary.keys() for s in series[1:]):
            raise ValueError("Data1 and Data2 close times differ. Supply synchronized minutes.")
        expected = iter(labels(calendar, start, cutoff))
        for at in primary:
            required = next(expected, None)
            if required != at:
                if required and required < at:
                    raise ValueError(f"Missing minute {stamp(required)}. Verify no-trade periods and source gaps.")
                raise ValueError(f"Out-of-session minute {stamp(at)}. Check session and clock.")
        missing = next(expected, None)
        if missing or not primary:
            raise ValueError(f"Stale or empty minute archive. First required close {stamp(missing or start)}.")
        metadata = calendar.metadata()
        if self.sources().get("calendar"):
            metadata["file"] = self.sources()["calendar"]
        elif calendar.end == date(2026, 12, 31):
            metadata["extension"] = "Audit-only CME equity index exceptions through December 2026"
        evidence = dict(start=stamp(start), cutoff=stamp(cutoff), first=stamp(next(iter(primary))),
                        last=stamp(next(reversed(primary))), minutes=len(primary), calendar=metadata,
                        exceptions={d.isoformat(): dict(row) for d, row in calendar.entries.items()},
                        sources=specs, snapshots=[snapshot(s) for s in series])
        evidence["sha256"] = digest(evidence)

        def bars():
            for index, (at, (row, values)) in enumerate(primary.items(), 1):
                secondary = series[1][at][1][3] if len(series) == 2 else None
                fields = row + ((str(secondary),) if secondary is not None else ())
                yield Bar(index, at, *row[:2], *values, fields, es_close=secondary)
        return evidence, bars(), calendar


def snapshot(series):
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(COLUMNS)
    writer.writerows(row for row, _ in series.values())
    raw = buf.getvalue().encode()
    return dict(sha256=digest(raw), csv_zlib_base64=base64.b64encode(zlib.compress(raw, 3)).decode())


@lru_cache(maxsize=48)
def _day(source, zone, rows):
    """Bounded reuse of validated immutable minutes. Corrections change the key."""
    previous = None
    result = []
    for row in rows:
        at, values = parse_csv_row(row, zone, previous)
        previous = at
        result.append((at, row, values))
    return tuple(result)


def select(raw, spec, start, cutoff):
    zone = ZoneInfo(spec["timezone"])
    rows = csv.reader(io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8-sig", newline=""), strict=True)
    header = [x.strip("<> ") for x in next(rows, [])]
    header = [{"TotVol": "Volume", "DnVol": "DownVol"}.get(x, x) for x in header]
    if header != COLUMNS:
        raise ValueError("Market archive requires " + ",".join(COLUMNS))
    first, last = start.astimezone(zone).date(), cutoff.astimezone(zone).date()
    previous = None
    source = digest(spec)
    result = {}
    for label, group in groupby(rows, lambda r: r[0] if r else ""):
        day = datetime.strptime(label, "%m/%d/%Y").date()
        if previous and day <= previous:
            raise ValueError("Market archive dates must be unique and chronological")
        previous = day
        if not first <= day <= last:
            continue
        batch = []
        for row in group:
            if len(row) == 9 and re.fullmatch(r"\d\d:\d\d:00", row[1]):
                row[1] = row[1][:5]
            batch.append(tuple(row))
        for at, row, values in _day(source, zone, tuple(batch)):
            if start <= at <= cutoff:
                if any(p <= 0 or p % Decimal(".25") for p in values[:4]):
                    raise ValueError(f"Invalid or off-tick price for {spec['symbol']} at {stamp(at)}")
                result[at] = (row, values)
    return result
