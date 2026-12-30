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
from . import multicharts_quotemanager as qm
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
    def __init__(self, store, root=None, *, enable_export=False, progress=None):
        self.store = store
        self.root = root or directory()
        self.files = {}
        self.calendars = {}
        self.manifest = None
        self.enable_export = enable_export
        self.progress = progress
        self.export = self.export_error = None
        self.publication = {}
        self.qm_configured = False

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
                self.qm_configured = (self.root / "quotemanager.json").exists()
                name = "quotemanager.json" if self.qm_configured else "sources.json"
                if self.qm_configured and (self.root / "sources.json").exists():
                    raise ValueError("Conflicting replay manifests. Combine approved sources in sources.json.")
                config = json.loads(self.read(name))
                if (not isinstance(config, dict) or not isinstance(config.get("series"), list)
                        or not isinstance(config.get("references", []), list)
                        or not all(isinstance(x, dict) for x in config["series"] + config.get("references", []))):
                    raise ValueError("Invalid sources.json. Supply a series list and optional references list.")
                if self.qm_configured or "quotemanager" in config or any(
                        "quotemanager" in spec for spec in config["series"]):
                    self.qm_configured = True
                    qm.validate(config)
                self.manifest = config
            except FileNotFoundError:
                raise ValueError("No approved market archive. Configure sources.json and a scheduled minute export.") from None
        return self.manifest

    def calendar(self, symbol):
        name = self.sources().get("calendar")
        if symbol not in self.calendars:
            self.calendars[symbol] = audit_calendar(symbol, local_file(self.root, name, ".csv") if name else None)
        return self.calendars[symbol]

    def first_bar(self, chart, ranges, stop, specs=None):
        from .multicharts_parameters import history_start
        basis = {s.get("days_back", "calendar") for s in specs or self.resolve(chart)}
        if basis not in ({"calendar"}, {"sessions"}, {"chart_sessions"}):
            raise ValueError("Need the same verified Days Back convention on every series")
        calendar = None if basis == {"calendar"} else self.calendar(chart.symbol)
        return history_start(ranges, len(chart.series), stop, calendar, inclusive=basis == {"chart_sessions"})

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
                    sum(bool(spec.get(k)) for k in ("file", "dataset", "quotemanager")) != 1 or not spec["identity"]):
                raise ValueError("Declare one dated close-labelled minute source with a stable identity")
            for previous in resolved:
                if (spec.get("file") and previous.get("file") and
                        local_file(self.root, spec["file"], ".csv").samefile(
                            local_file(self.root, previous["file"], ".csv"))
                        or spec.get("dataset") and spec["dataset"] == previous.get("dataset")):
                    raise ValueError("Data1 and Data2 require distinct source files or datasets")
            resolved.append(spec)
        if len({bool(s.get("quotemanager")) for s in resolved}) != 1:
            raise ValueError("Data1 and Data2 must come from the same QuoteManager publication")
        return resolved

    def publish(self):
        if not self.enable_export:
            raise ValueError("QuoteManager export is only available during a local audit import")
        if self.export_error:
            raise ValueError(self.export_error)
        if self.export is None:
            if self.progress:
                self.progress("Exporting saved QuoteManager minutes for this audit...")
            try:
                self.publication, self.export = qm.capture(self.sources())
                # Validate the entire publication before exposing even its first contract.
                for spec in self.sources()["series"]:
                    if spec.get("quotemanager"):
                        self.publication[spec["symbol"]] = qm.normalize(self.publication[spec["symbol"]], spec)
            except (OSError, ValueError, KeyError, TypeError, csv.Error) as exc:
                self.export_error = f"QuoteManager publication unavailable. {str(exc)[:220]}"
                raise ValueError(self.export_error) from exc

    def raw(self, spec):
        key = digest(spec)
        if key not in self.files:
            if spec.get("quotemanager"):
                self.publish()
                raw = self.publication[spec["symbol"]]
            elif spec.get("file"):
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

    def acquire(self, chart, start, cutoff, *, audit_start=None, allow_partial=False):
        specs = self.resolve(chart)
        calendar = self.calendar(chart.symbol)
        series = []
        for spec in specs:
            try:
                raw = self.raw(spec)
                if spec.get("quotemanager") and spec.get("warmup"):
                    first_row = raw.split(b"\n", 2)[1]
                    oldest = datetime.strptime(first_row[:16].decode(), "%m/%d/%Y,%H:%M").replace(tzinfo=UTC)
                    if start < oldest - MINUTE:
                        raise ValueError(f"Required start precedes the first available {spec['symbol']} minute")
                series.append(select(raw, spec, start, cutoff))
            except FileNotFoundError:
                raise ValueError(f"Scheduled {spec['symbol']} export missing. Check archive publication.") from None
        tail = None
        omitted = {}
        if allow_partial and audit_start is not None and all(series):
            # Keep reference acquisitions strict. For an audit only, a missing suffix
            # can shorten the replay, never the saved order or configuration window.
            common = min(next(reversed(data)) for data in series)
            if common > audit_start:
                tail = missing_tail(calendar, specs, series, common, cutoff)
            if all(s.get("quotemanager") for s in specs):
                omitted = regular_close_gaps(calendar, specs, series, start, common, audit_start, chart.minutes, tail)
            if tail:
                cutoff = common
                series = [{t: row for t, row in data.items() if t <= common}
                          if next(reversed(data)) > common else data for data in series]
        # Keep original observations in the evidence. Omit the paired calculation
        # when either leg is missing, without carrying a stale secondary price.
        source_series = series
        if omitted:
            series = [{t: row for t, row in data.items() if t not in omitted} if not data.keys().isdisjoint(omitted)
                      else data for data in series]
        primary = series[0]
        warmup = None
        aligned = {}
        if all(s.get("quotemanager") and s.get("warmup") for s in specs):
            warmup, aligned = observed_history(calendar, series, specs, start, cutoff, audit_start, chart.minutes, omitted)
            if warmup and warmup["leading_unpaired"]:
                first = next(iter(series[1]))
                primary = {t: row for t, row in primary.items() if t >= first}
        else:
            if any(s.keys() != primary.keys() for s in series[1:]):
                raise ValueError("Data1 and Data2 close times differ. Supply synchronized minutes.")
            require_minutes(primary, (t for t in labels(calendar, start, cutoff) if t not in omitted), start)
        metadata = calendar.metadata()
        if self.sources().get("calendar"):
            metadata["file"] = self.sources()["calendar"]
        elif calendar.end == date(2026, 12, 31):
            metadata["extension"] = "Audit-only CME equity index exceptions through December 2026"
        evidence = dict(start=stamp(start), cutoff=stamp(cutoff), first=stamp(next(iter(primary))),
                        last=stamp(next(reversed(primary))), minutes=len(primary), calendar=metadata,
                        exceptions={d.isoformat(): dict(row) for d, row in calendar.entries.items()},
                        sources=specs, snapshots=[snapshot(s) for s in source_series])
        if omitted:
            evidence["omitted_closes"] = {stamp(t): symbols for t, symbols in omitted.items()}
        if warmup:
            evidence["observed_warmup"] = warmup
        if tail:
            evidence["missing_tail"] = tail
        if specs[0].get("quotemanager"):
            binding = self.sources()["quotemanager"]
            evidence["publisher"] = {k: binding[k] for k in ("exporter_sha256", "settings_sha256")}
        evidence["sha256"] = digest(evidence)

        def bars():
            for index, (at, (row, values)) in enumerate(primary.items(), 1):
                secondary = series[1][aligned.get(at, at)][1][3] if len(series) == 2 else None
                fields = row + ((str(secondary),) if secondary is not None else ())
                yield Bar(index, at, *row[:2], *values, fields, es_close=secondary)
        return evidence, bars(), calendar


def regular_close_gaps(calendar, specs, series, start, common, audit_start, minutes, tail):
    """Isolated 16:00 CT omissions in provisional QuoteManager audits only."""
    omitted = {}
    # A missing final close still shortens coverage under the normal tail rules.
    tail_close = common + MINUTE if tail and tail["missing_minutes"] == 1 else None
    day = session_date(start)
    final_day = session_date(common)
    while day <= final_day:
        plan = calendar.plan(day)
        day += DAY
        if plan.kind != "regular" or plan.close.time() != time(16):
            continue
        close = plan.close.astimezone(UTC)
        if not (start < close < common or close == tail_close):
            continue
        if not all(close - MINUTE in data for data in series):
            continue
        missing = [spec for spec, data in zip(specs, series, strict=True) if close not in data]
        # Earlier sparse history already has a separate, exact prefix contract.
        if missing and any(not s.get("warmup") or close > datetime.fromisoformat(s["warmup"]["through"])
                           or close >= audit_start - minutes * MINUTE for s in missing):
            omitted[close] = [s["symbol"] for s in missing]
    return omitted


def missing_tail(calendar, specs, series, common, requested):
    """Check each longer stream before trimming. A gap followed by data is internal."""
    scheduled = list(labels(calendar, common + MINUTE, requested)) if common + MINUTE <= requested else []
    if not scheduled:
        return None
    sources = {}
    for spec, data in zip(specs, series, strict=True):
        last = next(reversed(data))
        extra = [at for at in data if at > common] if last > common else []
        if extra != scheduled[:len(extra)]:
            raise ValueError(f"Interior gap or out-of-session minute for {spec['symbol']} after {stamp(common)}")
        sources[spec["symbol"]] = dict(last=stamp(last), missing_minutes=len(scheduled) - len(extra))
    return dict(requested_cutoff=stamp(requested), first_missing=stamp(scheduled[0]),
                last_required=stamp(scheduled[-1]), missing_minutes=len(scheduled), sources=sources)


def require_minutes(primary, expected, start):
    expected = iter(expected)
    for at in primary:
        required = next(expected, None)
        if required != at:
            if required and required < at:
                raise ValueError(f"Missing minute {stamp(required)}. Verify no-trade periods and source gaps.")
            raise ValueError(f"Out-of-session minute {stamp(at)}. Check session and clock.")
    missing = next(expected, None)
    if missing or not primary:
        raise ValueError(f"Stale or empty minute archive. First required close {stamp(missing or start)}.")


def observed_history(calendar, series, specs, start, cutoff, audit_start, minutes, omitted=()):
    """Validate every scheduled label except explicitly recorded regular closes."""
    schedule = set(labels(calendar, start, cutoff))
    schedule.difference_update(omitted)
    gaps = {}
    for spec, data in zip(specs, series, strict=True):
        symbol = spec["symbol"]
        through = datetime.fromisoformat(spec["warmup"]["through"])
        if not data or not schedule:
            raise ValueError(f"Empty QuoteManager history for {symbol}")
        extra = data.keys() - schedule
        if extra:
            raise ValueError(f"Out-of-session {symbol} minute {stamp(min(extra))}")
        absent = schedule - data.keys()
        if not absent:
            continue
        last = max(absent)
        if last > through or audit_start is None or last >= audit_start - minutes * MINUTE:
            raise ValueError(f"Missing {symbol} minute {stamp(last)} outside approved historical warmup")
        gaps[symbol] = dict(absent=len(absent), first=stamp(min(absent)), last=stamp(last))
    if not gaps:
        return None, {}
    aligned = {}
    skipped = 0
    if len(series) == 2:
        # Relative Strength uses C2 at the preceding Data1 calculation, not Data2[1].
        primary, secondary = series
        iterator = iter(secondary)
        following, previous = next(iterator), None
        for at in primary:
            while following is not None and following <= at:
                previous, following = following, next(iterator, None)
            if previous is None:
                skipped += 1
            elif previous != at:
                aligned[at] = previous
        if skipped:
            first = next(iter(secondary))
            if first >= audit_start or first > next(reversed(primary)):
                raise ValueError("No causal Data2 warmup before the audit")
    return dict(gaps=gaps, data2_asof=len(aligned), leading_unpaired=skipped,
                longest_data2_age_minutes=max(((t - s) // MINUTE for t, s in aligned.items()), default=0)), aligned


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
