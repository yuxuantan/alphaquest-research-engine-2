"""Offline diagnostic for an Event Stack AlphaQuest export and MC .NET 17 workbook.

Checks recorded executions. Does not read a chart, qualify a source or attest a build.
"""
import argparse
import base64
import csv
from decimal import Decimal
import gzip
from hashlib import sha256
from io import StringIO
from itertools import groupby
import json
from pathlib import Path
from types import SimpleNamespace

from alphaquest.multicharts_audit_contract import AUDITS
from alphaquest.multicharts_parameters import fold
from alphaquest.multicharts_parity import compare, gross
from alphaquest.multicharts_replay import exit_signal
from alphaquest.multicharts_workbook import Chart, Workbook, parse_book
from alphaquest.strategies import event_stack

SIGNAL = "OFB_EventStack_Signal"


def executions(raw, qty):
    """Convert AQ closed tranches back to one common entry and ordered exits."""
    rows = csv.DictReader(StringIO(raw.decode("utf-8-sig")))
    for trade, (_, parts) in enumerate(groupby(rows, key=lambda r: r["entry_bar_number"]), 1):
        parts = list(parts)
        first = parts[0]
        if (first["side"] not in ("long", "short") or first["entry_reason"] not in AUDITS[SIGNAL].entries
                or sum(int(r["contracts"]) for r in parts) != qty):
            raise ValueError("Invalid entry or incomplete exit quantity.")
        long = first["side"] == "long"
        yield dict(trade=trade, role="Entry", at=first["entry_time_utc"], signal=first["entry_reason"],
                   side="Buy" if long else "Sell", quantity=qty, price=float(first["entry_fill_price"]))
        for row in parts:
            if any(row[k] != first[k] for k in ("entry_time_utc", "entry_reason", "entry_fill_price", "side")):
                raise ValueError("Conflicting partial trade entries.")
            name = exit_signal("event_stack", SimpleNamespace(**row), 1, None)
            if name not in AUDITS[SIGNAL].exits or int(row["contracts"]) <= 0:
                raise ValueError("Unknown exit or invalid exit size.")
            yield dict(trade=trade, role="Exit", at=row["exit_time_utc"], signal=name,
                       side="Sell" if long else "Buy", quantity=int(row["contracts"]), price=float(row["exit_fill_price"]))


def check(report_bytes, trades, workbook):
    report = json.loads(gzip.decompress(report_bytes) if report_bytes.startswith(b"\x1f\x8b") else report_bytes)
    meta, cfg = report["run_metadata"], report["execution_settings"]
    strategy = meta["strategy"]
    if (report["status"] != "complete" or strategy["id"] != "event_stack"
            or report["execution_assumption"] not in (event_stack.EXECUTION_ASSUMPTION, "event_stack_mnq_next_bar_ohlc_partial_target_v2")
            or report["timestamp_convention"] != "bar_close" or cfg["slippage_ticks"]
            or not all(Decimal(cfg[k]).is_finite() and Decimal(cfg[k]) > 0 for k in ("tick_size", "point_value"))):
        raise ValueError("Use a complete Event Stack OHLC report with valid instrument settings and zero fill slippage.")
    if report["execution_assumption"] != event_stack.EXECUTION_ASSUMPTION and (
            Decimal(cfg["tick_size"]) != Decimal(".25") or Decimal(cfg["point_value"]) != 2):
        raise ValueError("Historical MNQ v2 report has invalid instrument settings.")
    symbol = meta["instrument"]["symbol"]
    event_stack.validate_instrument(None, symbol)
    params = {fold(k): str(v) for k, v in strategy["parameters"].items()}
    chart = Chart(instance="offline", profile="", account="", strategy=SIGNAL, symbol=symbol, contract=symbol,
                  minutes=1, inputs={k: params[fold(k)] for k in AUDITS[SIGNAL].replay.inputs.split()})
    reference = parse_book(Workbook(chart=chart, xlsx=base64.b64encode(workbook).decode()))
    events = list(executions(trades, int(params["qty"])))
    summary = report["summary"]
    if (sum(e["role"] == "Exit" for e in events) != summary["trades_taken"]
            or Decimal(gross(events, Decimal(cfg["point_value"]))) != Decimal(summary["total_gross_pnl"])):
        raise ValueError("AlphaQuest CSV does not reconcile to the saved summary.")
    result = compare(reference, dict(start=report["period_start_utc"], end=report["period_end_utc"],
                                    open_trades=[], events=events, settings=cfg))
    if reference["start"] != report["period_start_utc"]:
        result["issues"].append("Different history starts. Check leading bars and session clocks.")
        result["exact"] = False
    result.update(diagnostic_only=True, report_sha256=sha256(report_bytes).hexdigest(),
                  trades_sha256=sha256(trades).hexdigest(), dataset_sha256=meta["dataset"]["sha256"],
                  aq_start=report["period_start_utc"], aq_end=report["period_end_utc"],
                  max_bars_back=params["maxbarsback"], strategy_sha256=strategy["source_sha256"])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("report_json", "trades_csv", "multicharts_xlsx", "new_output_json"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    result = check(args.report_json.read_bytes(), args.trades_csv.read_bytes(), args.multicharts_xlsx.read_bytes())
    with args.new_output_json.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
    print("Diagnostic only. Matching legs", result["matched"], "differences", result["mismatched"], result["issues"])
    return 0 if result["exact"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
