"""Bind one historical version to one replay. No retained executions enter this boundary."""
import csv
from datetime import datetime

from .multicharts_audit import stamp
from .multicharts_market import digest
from .multicharts_parameters import settings, translate
from .multicharts_qualification import identity, qualify
from .multicharts_replay import SOURCE, cached_simulation

ERRORS = (ValueError, OSError, KeyError, ArithmeticError, TypeError, IndexError, csv.Error, RuntimeError)


def generate(archive, item, start, end, progress=None):
    chart = item.chart
    stop = min(end, chart.until or end)
    begin = max(start, chart.effective or start)
    record = dict(source=SOURCE, interval=[stamp(begin), stamp(stop)], configuration=chart.model_dump(mode="json"))
    stage = "unsupported configuration"
    try:
        model, ranges = settings(item.template)
        record["ranges"] = ranges
        mapping = record["mapping"] = translate(chart, model)
        if not chart.effective or begin >= stop:
            stage = "deployment time unknown"
            raise ValueError("Confirm deployment time before historical replay")
        stage = "insufficient market data"
        specs = archive.resolve(chart)
        if specs[0].get("quotemanager"):
            record["quotemanager"] = dict(status="requested")
            mapping = record["mapping"] = translate(chart, model, chart_bars=True)
        first = archive.first_bar(chart, ranges, stop, specs)
        record["required_from"] = stamp(first)
        if first >= begin:
            raise ValueError("Saved chart range leaves insufficient warmup. Check the historical range.")
        if progress:
            progress(f"Updating minute data for {chart.symbol} through {stamp(stop)}...")
        market, bars, calendar = archive.acquire(chart, first, stop, audit_start=begin, allow_partial=True)
        record["market"] = market
        tail = market.get("missing_tail")
        if tail:
            mapping["warnings"].append(
                f"Partial replay. First missing close {tail['first_missing']}. "
                "Orders and exits after the last completed chart bar are unverified.")
        if market.get("observed_warmup"):
            mapping["warnings"].append("Pinned QuoteManager warmup has missing minute labels. "
                                       "These estimates cannot establish execution parity.")
            if mapping["strategy"] == "twin_continuation":
                mapping["values"]["replay_data_gaps"] = True
                mapping["warnings"].append("Twin warmup uses observed prices for overdue exits.")
        stage = "source identity unavailable"
        binding = record["identity"] = identity(chart, mapping, ranges, market)
        stage = "replay failed"
        if progress:
            progress(f"Replaying {mapping['strategy']} on {market['minutes']:,} minutes...")
        result = cached_simulation(archive, binding, market, chart, mapping, bars, calendar, begin)
        if tail and datetime.fromisoformat(result["end"]) <= begin:
            stage = "insufficient market data"
            raise ValueError("No completed chart bar in the requested interval before the missing data.")
        try:
            proof = qualify(archive, chart, mapping, ranges, binding, market, result)
        except ERRORS as exc:
            proof = dict(state="provisional", issues=[f"Reference unavailable or invalid. {str(exc)[:240]}"])
        if chart.legacy_history or not chart.confirmed:
            proof["issues"].append("Deployment or historical source unconfirmed")
            if proof["state"] == "qualified":
                proof["state"] = "provisional"
        record["qualification"] = proof
        for event in result["events"]:
            event["qualification"] = proof["state"]
        result["sha256"] = digest([binding["sha256"], market["sha256"], result])
        record["result"] = result
    except ERRORS as exc:
        record["qualification"] = dict(state=stage, issues=[str(exc)[:320]])
    if record.get("quotemanager"):
        record["quotemanager"] = dict(status="failed" if archive.export_error else
                                      "exported" if archive.export else "not run", **(archive.export or {}))
    return record


def summary(record):
    market = record.get("market", {})
    proof = record["qualification"]
    return dict(source=SOURCE, interval=record["interval"], required_from=record.get("required_from"),
                quotemanager=record.get("quotemanager"),
                mapping=record.get("mapping"), ranges=record.get("ranges"), identity=record.get("identity"),
                state=proof["state"], issues=proof["issues"], limitation=proof.get("limitation"),
                comparison={k: v for k, v in proof.get("comparison", {}).items() if k != "rows"},
                market={k: v for k, v in market.items() if k not in ("snapshots", "exceptions")})
