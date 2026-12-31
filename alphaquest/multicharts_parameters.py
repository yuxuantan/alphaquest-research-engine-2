"""Explicit translation at the historical strategy boundary."""
from dataclasses import fields
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
import re

from .multicharts_audit_contract import AUDITS
from .multicharts_workspace import ROUTING, VALUE, sections
from .session_calendar import CT, session_date
from .strategies.registry import get_strategy

VERSION = "mc17-minute-v1"
ROUTE = {*ROUTING, "AuditBrokerSymbol"}
MODEL = dict(IOGEnabled="0", BTMode="1", BTExecOrderMode="0", BTOFAMode="0",
             Slippage="0", EnablePositionLimit="0", TradeSizeType="1", LimitType="2")


def settings(template):
    params, ranges = {}, []
    for name, body in sections(template):
        if name.endswith((r"\StrategyHelper\StrategyProperties", r"\SignalObject_0\SignalHelper")):
            params.update(VALUE.findall(body))
        if name.endswith(r"\DataSeries\Request"):
            data = dict(VALUE.findall(body))
            ranges.append({k: data.get(k) for k in ("RangeName", "BackTypeName", "CapacityId",
                           "RequestOffline", "AnchorFinishDate", "StartDateId", "FinishDateId")})
    return params, ranges


def history_start(ranges, count, end, calendar=None, *, inclusive=False):
    if len(ranges) != count or any(r != ranges[0] for r in ranges):
        raise ValueError("Missing or inconsistent chart history ranges")
    r = ranges[0]
    day = end.astimezone(CT).date()
    if r["RangeName"] == "BACK" and r["BackTypeName"] == "Days Back" and r["AnchorFinishDate"] == "0":
        days = int(r["CapacityId"])
        if days <= 0:
            raise ValueError("Need positive chart history")
        if calendar is None:
            first = day - timedelta(days=days)
        else:
            # Count completed prior sessions and include the entire first one.
            first = session_date(end) + timedelta(days=1) if inclusive else day
            while days:
                first -= timedelta(days=1)
                if calendar.plan(first).close:
                    days -= 1
            return datetime.combine(first - timedelta(days=1), time(17), CT).astimezone(timezone.utc)
    elif r["RangeName"] == "PERIOD":
        first = date(1899, 12, 30) + timedelta(days=int(r["StartDateId"]))
        if r["AnchorFinishDate"] == "1" and date(1899, 12, 30) + timedelta(days=int(r["FinishDateId"])) < day:
            raise ValueError("Chart cutoff precedes the audit cutoff")
    else:
        raise ValueError("Unsupported chart history. Need Days Back or explicit period.")
    if first >= day:
        raise ValueError("Insufficient chart warmup")
    return datetime.combine(first, time(), CT).astimezone(timezone.utc)


def typed(key, value, kind):
    if kind is bool and value in ("True", "False"):
        return value == "True"
    if kind is int and re.fullmatch(r"-?\d+", value):
        return int(value)
    if kind is Decimal and re.fullmatch(r"-?\d+(?:\.\d+)?", value):
        return value.rstrip("0").rstrip(".") if "." in value else value
    raise ValueError(f"Invalid {kind.__name__} input {key}")


def fold(key):
    return key.lower().replace("_", "")


def translate(chart, model, *, historical_only=False, chart_bars=False):
    spec = AUDITS[chart.strategy]
    rules = spec.replay
    definition = get_strategy(spec.strategy_id)
    if len(chart.series) != spec.series or chart.minutes != rules.minutes or chart.zone != CT.key:
        raise ValueError(f"Need {spec.series} synchronized {rules.minutes}-minute series in exchange time")
    if not historical_only and (not chart.tick or not chart.point_value or
                                not re.fullmatch(r"M?NQ[HMUZ]\d{1,4}", chart.contract)):
        raise ValueError("Verify dated NQ/MNQ broker contract and tick/point mapping")
    for key, expected in MODEL.items():
        if model.get(key) != expected:
            raise ValueError(f"Unsupported or missing chart {key}. Reviewed value is {expected}.")
    if model.get("LIBEnabled") not in ("0", "1") or (model["LIBEnabled"] == "1" and
            (chart.minutes == 1 or model.get("LIBSize") != "1" or model.get("LIBType") != "1")):
        raise ValueError("Unsupported Bar Magnifier settings")
    warnings = []
    if not chart_bars and chart.minutes == 15 and model["LIBEnabled"] == "0":
        warnings.append("15-minute chart without magnification differs from one-minute protection and fills")
    if model.get("Commission") != "0":
        raise ValueError("Only zero-commission chart models supported for automated gross comparisons")
    entries = {fold(f.name): f for f in fields(definition.module.Parameters)}
    values = dict(rules.constants)
    back = typed("BarReference", model.get("BarReference", ""), int)
    if "maxbarsback" in entries:
        values["max_bars_back"] = back
    elif back != 1:
        raise ValueError("Relative Strength requires one leading bar")
    inputs = chart.inputs
    if not spec.mirroring and (chart.mirroring or inputs.get("MultiAccountFollowers", "").strip()
                               or any(inputs.get(key, "False") != "False" for key in
                                      ("MultiAccountOrderMirroring", "MultiAccountMirrorPreview"))):
        raise ValueError("This signal requires single-account execution without mirroring or preview.")
    required = set(rules.inputs.split())
    extras = {"ExecutionMaxGapTicks"}
    if rules.protection == "vwap":
        extras.update(("UseChartSessionExit", "SessionCalendarDirectory"))
        if inputs.get("UseChartSessionExit") != "False":
            raise ValueError("VWAP chart-session liquidation has no equivalent Python exit mode")
        if inputs.get("UseExternalCalendar") == "True" and not inputs.get("SessionCalendarDirectory"):
            raise ValueError("Missing VWAP calendar source")
    unknown = inputs.keys() - required - ROUTE - set(rules.cosmetic) - extras
    if unknown:
        raise ValueError("Unknown signal inputs: " + ", ".join(sorted(unknown)))
    if required - inputs.keys():
        raise ValueError("Missing signal inputs: " + ", ".join(sorted(required - inputs.keys())))
    rows = []
    for key, value in sorted(inputs.items()):
        row = dict(input=key, original=value)
        rows.append(row)
        if key not in required:
            row["kind"] = "routing" if key in ROUTE else "diagnostic" if key in rules.cosmetic else "execution"
            if key == "ExecutionMaxGapTicks":
                row["live_only_ticks"] = typed(key, value, int)
            continue
        field = entries[fold(key)]
        translated = typed(key, value, field.type)
        if key in rules.eastern:
            h, m = divmod(translated, 100)
            if not (0 <= h < 23 and 0 <= m < 60):
                raise ValueError(f"Unsupported Central time {key}")
            translated += 100
            row["conversion"] = "Chicago HHMM to Eastern HHMM"
        row.update(parameter=field.name, value=translated, type=field.type.__name__,
                   kind="sizing" if key in spec.quantity_inputs else "calculation")
        values[field.name] = translated
    if set(values) != {f.name for f in entries.values()}:
        raise ValueError("Incomplete Python mapping. Review the strategy contract.")
    params = definition.parameters(values)
    definition.validate_instrument(params, chart.symbol)
    mapping = dict(version=VERSION, strategy=spec.strategy_id, rows=rows, values=values, model=model,
                warnings=warnings, warmup_sessions=max([1, *(values[k] for k in rules.minimum_sessions)]),
                execution=definition.execution_assumption)
    if chart_bars and chart.minutes == 15 and model["LIBEnabled"] == "0":
        if spec.strategy_id not in ("noise", "overnight_bias_orb"):
            raise ValueError("Unsupported unmagnified chart execution")
        mapping.update(version="mc17-closed-15m-v1", chart_bars=True,
                       execution="Completed 15-minute trade OHLC using the MultiCharts path, magnifier off")
    return mapping
