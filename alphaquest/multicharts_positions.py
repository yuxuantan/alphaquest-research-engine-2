"""Read atomic, full MultiCharts simulated position snapshots. Never activate MultiCharts."""
import hashlib
import math
import os
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from .multicharts_audit import stamp
from .multicharts_audit_contract import AUDITS
from .multicharts_workbook import LIMIT, STRATEGIES, Workbook, chart_clock, parse_book, same_value
from .multicharts_workspace import ROUTING, material_inputs


class SettingsMismatch(ValueError):
    def __init__(self, differences):
        self.differences = differences
        first = differences[0]
        super().__init__(f"Configuration mismatch for {first['field']} "
                         f"(expected {first['expected']}, observed {first['observed']}). "
                         "Replace the audit workspace and recalculate.")


def differences(expected, observed, numeric=False):
    result = []
    for key in sorted(expected.keys() | observed.keys()):
        a, b = expected.get(key), observed.get(key)
        if a == b or (numeric and a is not None and b is not None and same_value(a, b)):
            continue
        result.append(dict(field=key[:100], expected=str(a)[:100] if a is not None else "(missing)",
                           observed=str(b)[:100] if b is not None else "(missing)"))
        if len(result) == 50:
            break
    return result


def saved_settings(chart):
    """Compare two saved live mappings, including routing that is disabled on audit copies."""
    settings = {k: getattr(chart, k) for k in ("profile", "account", "strategy", "contract", "version", "source_sha256", "installed_source_sha256")}
    settings.update({f"Input {key}": value for key, value in chart.inputs.items()})
    for i, series in enumerate(chart.series, 1):
        settings.update({f"Data{i} {key}": value for key, value in series.items()})
    return settings


def snapshot_path(chart):
    root = os.environ.get("LOCALAPPDATA")
    if not root or not re.fullmatch("[a-f0-9]{64}", chart.fingerprint):
        return None
    return Path(root) / "AlphaQuest" / "ExpectedTrades" / (chart.fingerprint + ".aqtrades")


def read_snapshot(chart, now=None):
    path = snapshot_path(chart)
    if not path:
        return None
    try:
        with path.open("rb") as f:
            data = f.read(LIMIT + 1)
    except FileNotFoundError:
        return None
    if not data or len(data) > LIMIT:
        raise ValueError("Empty or excessive SDK position history")
    text = data.decode("utf-8")
    # Apply the clock guard at local acquisition, including the final read after
    # a failed refresh. Reopening historical report evidence stays deterministic.
    header = text.partition("\n")[0].split("\t")
    if len(header) == 9 and header[0] == "AQPositions1":
        end = chart_clock(datetime.strptime(header[4], "%Y-%m-%dT%H:%M:%S"), ZoneInfo(chart.zone))
        if end > (now or datetime.now(timezone.utc)):
            raise ValueError("Last completed bar is in the future. Check the chart clock.")
    return text


def parse_positions(chart, text):
    """Admit only full simulated trade pairs or explicitly counted open entries."""
    zone = ZoneInfo(chart.zone)

    def clock(raw):
        return chart_clock(datetime.strptime(raw, "%Y-%m-%dT%H:%M:%S"), zone)

    if not text.endswith("\n") or "\0" in text or text.count("\n") > 101000:
        raise ValueError("Truncated or excessive SDK position history")
    lines = iter(text.splitlines())
    header = next(lines).split("\t")
    if header[0] == "Error":
        raise ValueError("MultiCharts audit study failed. " + " ".join(header[1:])[:200])
    if (len(header) != 9 or header[0] != "AQPositions1"
            or not re.fullmatch("[0-9a-f]{64}", chart.fingerprint)
            or chart.strategy not in STRATEGIES
            or chart.zone != "America/Chicago" or not chart.series or chart.series[0]["Symbol"] != chart.symbol
            or len(chart.series) != AUDITS[chart.strategy].series):
        raise ValueError("SDK strategy, chart version or trading mode mismatch. Refresh the audit copies.")
    changes = differences(dict(AuditKey=chart.fingerprint, Strategy=chart.strategy, Mode="ATOff", Application="Charting"),
                          dict(AuditKey=header[1], Strategy=header[2], Mode=header[7], Application=header[8]))
    start, end = clock(header[3]), clock(header[4])
    if end <= start:
        raise ValueError("Insufficient SDK chart history")
    sessions = []
    for i, series in enumerate(chart.series, 1):
        data = next(lines).split("\t")
        if (len(data) != 11 or data[:2] != ["Data", str(i)]
                or series["ResolutionSizeId"] != str(chart.minutes) or series["TimeZoneName"] != "Exchange"
                or clock(data[10]) != end):
            raise ValueError(f"SDK Data{i} is incomplete or out of sync")
        expected = [series["Symbol"], series["DataFeed"], series["Exchange"], "Minute",
                    str(chart.minutes), "Exchange", series["FieldName"], series["SessionsName"]]
        keys = [f"Data{i} {key}" for key in ("symbol", "feed", "exchange", "resolution", "minutes",
                                             "time zone", "field", "session")]
        changes.extend(differences(dict(zip(keys, expected)), dict(zip(keys, data[2:10]))))
        sessions.append(data[9])
    inputs, events, seen, opened = {}, [], set(), {}
    trade = 0
    previous = None
    for line in lines:
        fields = line.split("\t")
        role = fields[0]
        if role == "Input" and len(fields) == 3 and not events and fields[1] not in inputs:
            inputs[fields[1]] = fields[2]
            continue
        if role == "End":
            if fields != ["End", str(trade)] or next(lines, None) is not None:
                raise ValueError("Inconsistent SDK history trailer")
            break
        if role not in ("Entry", "Exit") or len(fields) != 8 or len(events) >= 100000:
            raise ValueError("Invalid SDK position row")
        _, raw, action, signal, size, value, bar, category = fields
        at, qty, price = clock(raw), int(size), float(value)
        identity = (at, action, signal, int(bar))
        if (not signal.strip() or not math.isfinite(price) or qty <= 0 or int(bar) < 0 or not start <= at <= end
                or identity in seen):
            raise ValueError("Invalid, repeated or split SDK execution. Check against Excel.")
        seen.add(identity)
        if role == "Entry":
            if action not in ("Buy", "SellShort"):
                raise ValueError("Unexpected entry direction")
            trade += 1
            opened[trade] = qty
            previous = (at, "Sell" if action == "Buy" else "BuyToCover")
        else:
            if not previous or previous[0] > at or previous[1] != action or opened.pop(trade) != qty:
                raise ValueError("Unpaired or partial SDK exit. Check against Excel.")
            previous = None
        events.append(dict(trade=trade, number=len(events)+1, at=stamp(at), signal=signal, role=role,
                           side="Buy" if action in ("Buy", "BuyToCover") else "Sell", quantity=qty,
                           price=price, category=category, bar=int(bar)))
    else:
        raise ValueError("Incomplete SDK position history")
    changes.extend(differences({**material_inputs(chart.inputs), **ROUTING}, material_inputs(inputs), numeric=True))
    if changes:
        raise SettingsMismatch(changes)
    if int(header[5]) != trade - len(opened) or int(header[6]) != sum(opened.values()):
        raise ValueError("SDK closed trade or open contract totals differ from the execution list")
    return dict(start=stamp(start), end=stamp(end), events=events, open_trades=list(opened),
                source="MultiCharts SDK positions", settings=dict(inputs=inputs, sessions=sessions,
                closed_trades=int(header[5]), open_lots=int(header[6]), auto_trading=False),
                sha256=hashlib.sha256(text.encode()).hexdigest())


def cross_check(book, xlsx):
    """Compare the immutable simulated history against an independent historical export."""
    if not book.positions:
        raise ValueError("This chart has no SDK history")
    sdk = parse_book(book)
    excel = parse_book(Workbook(chart=book.chart, xlsx=xlsx))
    start = max(sdk["start"], excel["start"])
    end = min(sdk["end"], excel["end"])
    if start >= end:
        raise ValueError("No common history in these two sources")
    fields = ("at", "signal", "role", "side", "quantity", "price")

    def executions(report):
        return Counter(tuple(e[field] for field in fields) for e in report["events"] if start <= e["at"] <= end)

    def examples(diff):
        return [dict(zip(fields, leg)) for leg in sorted(diff.elements())[:10]]

    left, right = executions(sdk), executions(excel)
    return dict(start=start, end=end, matched=(left & right).total(),
                sdk_only=(left - right).total(), excel_only=(right - left).total(),
                sdk_examples=examples(left - right), excel_examples=examples(right - left),
                sdk_sha256=sdk["sha256"], excel_sha256=excel["sha256"])
