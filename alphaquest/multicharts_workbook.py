"""Read MultiCharts .NET backtest workbooks. No spreadsheet code is executed."""
import base64
import hashlib
import io
import math
import re
import zipfile
import zlib
from datetime import datetime, timedelta, timezone
from xml.etree import ElementTree as ET
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import AwareDatetime, Field

from .multicharts_audit import Record, Text, stamp
from .multicharts_context import DesktopHistory

from .multicharts_audit_contract import AUDITS

STRATEGIES = frozenset(AUDITS)
LIMIT = 16 * 1024 * 1024


class Chart(Record):
    instance: Text
    profile: str
    account: str
    strategy: Text
    symbol: str
    contract: str
    minutes: int = Field(gt=0, le=1440)
    zone: str = "America/Chicago"
    workspace: str = ""
    inputs: dict[str, str] = Field(default_factory=dict)
    series: list[dict[str, str]] = Field(default_factory=list)
    followers: str = ""
    mirroring: bool = False
    effective: AwareDatetime | None = None
    until: AwareDatetime | None = None
    provisional_before_effective: bool = Field(default=False, exclude_if=lambda value: not value)
    observed: AwareDatetime | None = Field(default=None, exclude_if=lambda v: v is None)
    legacy_history: bool = Field(default=False, exclude_if=lambda v: not v)
    observation_id: str = Field(default="", exclude_if=lambda v: not v)
    confirmed: bool | None = Field(default=None, exclude_if=lambda v: v is None)
    removed_at_end: bool = Field(default=False, exclude_if=lambda v: not v)
    fingerprint: str = ""
    source_sha256: str = ""
    installed_source_sha256: str = Field(default="", exclude_if=lambda v: not v)
    version: str = ""
    tick: float | None = Field(default=None, gt=0)
    point_value: float | None = Field(default=None, gt=0)


class Workbook(Record):
    chart: Chart
    replay: dict | None = Field(default=None, exclude_if=lambda value: value is None)
    archived_from: str = Field(default="", pattern="^(?:[a-f0-9]{64})?$", exclude_if=lambda v: not v)
    error: str = ""
    xlsx: str = Field(default="", max_length=LIMIT * 4 // 3 + 4)
    positions: str = Field(default="", max_length=LIMIT, exclude_if=lambda v: not v)


class ConfigurationChange(Record):
    strategy: Text
    instance: Text
    field: Text
    previous: str
    current: str


class PerformanceSource(Record):
    workspace_status: str = Field(default="", exclude_if=lambda v: not v)
    changes: list[ConfigurationChange] = Field(default_factory=list, exclude_if=lambda v: not v)
    origin: str = "Uploaded backtest"
    workspace_sha256: str = ""
    issues: list[str] = Field(default_factory=list)
    books: list[Workbook] = Field(default_factory=list, max_length=64)
    desktop: DesktopHistory | None = Field(default=None, exclude_if=lambda v: v is None)


def clock(serial, zone):
    value = float(serial) * 86400
    if abs(round(value) - value) > .001:
        raise ValueError("Subsecond or unsupported Excel date")
    local = datetime(1899, 12, 30) + timedelta(seconds=round(value))
    return chart_clock(local, zone)


def chart_clock(local, zone):
    if local.tzinfo is not None:
        raise ValueError("Expected a local chart time")
    first = local.replace(tzinfo=zone)
    if first.utcoffset() != first.replace(fold=1).utcoffset():
        raise ValueError("Ambiguous or nonexistent local report timestamp")
    return first.astimezone(timezone.utc)


def sheets(data):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = archive.namelist()
        if (len(names) > 2048 or len(names) != len(set(names)) or
                sum(v.file_size for v in archive.infolist()) > 96 * 1024 * 1024):
            raise ValueError("Workbook has duplicate entries or exceeds the expansion limit")

        def xml(name):
            raw = archive.read(name)
            if b"<!DOCTYPE" in raw or b"\0" in raw:
                raise ValueError("Unsupported spreadsheet XML")
            return ET.fromstring(raw)

        strings = ["".join(v.itertext()) for v in xml("xl/sharedStrings.xml")] if "xl/sharedStrings.xml" in names else []
        targets = {r.attrib["Id"]: r.attrib["Target"] for r in xml("xl/_rels/workbook.xml.rels")}
        book = xml("xl/workbook.xml")
        if any(p.get("date1904", "0") not in ("0", "false") for p in book.findall("{*}workbookPr")):
            raise ValueError("The report must use the Windows Excel date system")
        result = {}
        for sheet in book.find("{*}sheets"):
            name = sheet.get("name")
            if name not in ("List of Trades", "Settings", "Trade Analysis"):
                continue
            if name in result:
                raise ValueError("Duplicate worksheet")
            target = targets[next(v for k, v in sheet.items() if k.endswith("}id"))]
            table = result[name] = []
            for row in xml(target[1:] if target.startswith("/") else "xl/" + target).findall("{*}sheetData/{*}row"):
                values = {}
                for cell in row.findall("{*}c"):
                    if name != "Trade Analysis" and cell.find("{*}f") is not None:
                        raise ValueError("Expected a values-only MultiCharts export")
                    value = cell.findtext("{*}v", "")
                    if cell.get("t") == "s":
                        value = strings[int(value)]
                    elif cell.get("t") == "inlineStr":
                        value = "".join(cell.itertext())
                    if value.strip():
                        col = cell.attrib["r"].rstrip("0123456789")
                        if col in values:
                            raise ValueError("Repeated cell reference")
                        values[col] = value.strip()
                if values:
                    table.append(values)
        return result


def same_value(a, b):
    if a == b:
        return True
    try:
        return math.isclose(float(a), float(b), rel_tol=1e-13)
    except ValueError:
        return False


def parse_book(book):
    """The report time belongs to the chart. Excel serials contain no UTC offset."""
    try:
        if book.replay and book.replay.get("result"):
            if book.positions or book.xlsx or book.error:
                raise ValueError("Conflicting replay sources")
            return book.replay["result"]
        if book.positions:
            from .multicharts_positions import parse_positions
            if book.error or book.xlsx:
                raise ValueError("Conflicting sources for one chart")
            return parse_positions(book.chart, book.positions)
        return _parse(book)
    except (ET.ParseError, zipfile.BadZipFile, zlib.error, KeyError, TypeError, IndexError, StopIteration,
            OverflowError, RuntimeError, ZoneInfoNotFoundError, OSError) as exc:
        if book.positions:
            raise ValueError("Invalid or incomplete SDK position history") from exc
        raise ValueError("Invalid workbook, timezone or missing List of Trades / Settings information") from exc


def _parse(book):
    c = book.chart
    if book.error or not book.xlsx:
        raise ValueError(book.error or "Report unavailable")
    data = base64.b64decode(book.xlsx, validate=True)
    if len(data) > LIMIT:
        raise ValueError("Report exceeds 16 MiB")
    tables = sheets(data)
    rows = [list(row.values()) for row in tables["Settings"]]
    if c.strategy not in STRATEGIES or rows[1] != [c.strategy]:
        raise ValueError("Strategy differs from the expected maintained signal")
    settings = {}
    for key, *values in rows[2:]:
        if key in settings or len(values) > 1:
            raise ValueError("Ambiguous strategy settings")
        settings[key] = values[0] if values else ""
    if settings.get("Automate Trading (H)") != "Off" or not settings.get("Backtesting Mode"):
        raise ValueError("Use a historical Strategy Performance Report with automation off")
    if settings.get("MultiAccountOrderMirroring", "False") != "False":
        raise ValueError("Mirroring must be off in the backtest")
    if settings["Symbol Name"] != c.symbol or settings["Compression"] not in (f"{c.minutes} Minute", f"{c.minutes} Minutes"):
        raise ValueError("Instrument or resolution differs from the chart")
    for key, value in c.inputs.items():
        if key.startswith("MultiAccount"):
            continue
        if key not in settings or not same_value(settings[key], value):
            raise ValueError(f"Report input differs from workspace for {key}")
    zone = ZoneInfo(c.zone)
    start, end = (clock(settings[f"{k} Date"], zone) for k in ("Start", "End"))
    if start > end:
        raise ValueError("Inverted report interval")
    table = iter(tables["List of Trades"])
    header = next(row for row in table if "Trade #" in row.values())
    fields = {v: k for k, v in header.items()}
    if len(fields) != len(header) or not {"Trade #", "Order #", "Type", "Signal", "Date", "Time", "Price", "Contracts"} <= fields.keys():
        raise ValueError("Incomplete List of Trades columns")
    events, numbers, open_trades = [], set(), {}
    trade = None
    for raw in table:
        row = {name: raw.get(col, "") for name, col in fields.items()}
        kind = row["Type"]
        if kind not in {"EntryLong", "ExitLong", "EntryShort", "ExitShort"}:
            raise ValueError(f"Unsupported trade row {kind[:60]} (check open trades)")
        entry, long = kind.startswith("Entry"), kind.endswith("Long")
        if row["Trade #"]:
            trade = int(row["Trade #"])
        order = int(row["Order #"])
        quantity = int(row["Contracts"])
        price = float(row["Price"])
        if (not trade or trade < 1 or order < 1 or order in numbers or not row["Signal"] or quantity <= 0
                or not math.isfinite(price) or len(numbers) >= 100000):
            raise ValueError("Invalid, duplicated or excessive order rows")
        numbers.add(order)
        date, time = float(row["Date"]), float(row["Time"])
        if not math.isfinite(time) or not math.isfinite(date) or (time >= 1 and int(date) != int(time)):
            raise ValueError("Inconsistent Excel date columns")
        if date % 1 and abs(date % 1 - time % 1) > 1e-8:
            raise ValueError("Inconsistent date and time columns")
        at = clock(int(date) + time % 1, zone)
        if not start <= at <= end:
            raise ValueError("Trade outside reported settings interval")
        if entry:
            if trade in open_trades:
                raise ValueError("Duplicate trade entry")
            open_trades[trade] = (long, at, quantity)
        else:
            direction, entered, remaining = open_trades[trade]
            if direction != long or entered > at or quantity > remaining:
                raise ValueError("Inconsistent exit or quantity")
            open_trades[trade] = (long, entered, remaining - quantity)
        events.append(dict(trade=trade, number=order, at=stamp(at), signal=row["Signal"],
                           role="Entry" if entry else "Exit", side="Buy" if entry == long else "Sell",
                           quantity=quantity, price=price))
    if numbers and (min(numbers) != 1 or max(numbers) != len(numbers)):
        raise ValueError("Incomplete report order sequence")
    totals = {r.get("A"): r.get("B") for r in tables["Trade Analysis"]}
    opened = [k for k, (_, _, q) in open_trades.items() if q]
    if int(totals["Total # of Open Trades"]) != len(opened) or int(totals["Total # of Trades"]) != len(open_trades) - len(opened):
        raise ValueError("Trade Analysis totals differ from the exported legs, possibly omitted open trades")
    return dict(start=stamp(start), end=stamp(end), settings=settings, events=events,
                open_trades=opened,
                sha256=hashlib.sha256(data).hexdigest())
