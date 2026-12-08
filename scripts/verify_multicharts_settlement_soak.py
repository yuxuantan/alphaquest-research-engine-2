"""Verify a Windows settlement soak and summarize memory across its full duration."""

import argparse
import hashlib
import json
from datetime import datetime
from math import isfinite
from pathlib import Path
from statistics import median


def verify(package, directory, minutes=480):
    def read(path):
        return json.loads(path.read_bytes())

    def timestamp(value):
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            raise ValueError("A Windows soak timestamp is missing its time zone")
        return parsed

    run = read(directory / "run.json")
    result = read(directory / "result.json")
    raw = (directory / "samples.jsonl").read_bytes()
    rows = [json.loads(line) for line in raw.splitlines()]
    fixture = hashlib.sha256((package / "CoreLoad.exe").read_bytes()).hexdigest()
    if (fixture != run["fixture_sha256"] or fixture != read(package / "results.json")["artifact_sha256"]["CoreLoad.exe"]
            or hashlib.sha256(raw).hexdigest() != result["samples_sha256"] or result["exit_code"] != 0
            or result["completed"] is not True or (directory / "errors.txt").read_bytes().strip()):
        raise ValueError("The fixture, sample stream or Windows completion record failed verification")
    required_seconds = 60 * minutes
    if any(not isfinite(row["elapsed_seconds"]) or row["elapsed_seconds"] < 0 for row in rows):
        raise ValueError("Invalid soak elapsed time")
    if (run["minutes"] != minutes or not rows or result["sample"] != rows[-1] or rows[-1]["complete"] is not True
            or rows[-1]["elapsed_seconds"] < required_seconds or any(row["complete"] for row in rows[:-1])):
        raise ValueError("The requested duration has no complete terminal sample")
    period = run["interval_ms"] / 1000
    if period <= 0 or len(rows) != minutes + 1 or rows[-1]["settled_ledgers"] != 10 * round(required_seconds / period):
        raise ValueError("Missing scheduled sample or settled trade allocation")
    times = [timestamp(row["utc"]) for row in rows]
    started, ended = timestamp(run["started_utc"]), timestamp(result["ended_utc"])
    if not started <= times[0] <= times[-1] <= ended:
        raise ValueError("Soak samples fall outside the Windows process receipt")
    if (times[-1] - started).total_seconds() < required_seconds:
        raise ValueError("The terminal UTC sample predates the required soak duration")
    for i, row in enumerate(rows):
        if i < minutes and not 60 * i <= row["elapsed_seconds"] < 60 * (i + 1):
            raise ValueError(f"Missing scheduled soak sample at minute {i}")
        if row["hot_tickets"] != 990 or row["settled_ledgers"] % 10 or row["private_bytes"] <= 0 or row["managed_bytes"] <= 0:
            raise ValueError("Invalid working set or settled ledger count")
        if not isfinite(row["one_core_cpu_pct"]) or row["one_core_cpu_pct"] < 0:
            raise ValueError("Invalid soak CPU sample")
        if i and (times[i] <= times[i - 1] or row["elapsed_seconds"] <= rows[i - 1]["elapsed_seconds"]
                  or row["durable_sequence"] < rows[i - 1]["durable_sequence"]
                  or row["settled_ledgers"] < rows[i - 1]["settled_ledgers"]):
            raise ValueError("Soak clock, ledger or journal sequence regressed")
    warm = {r["private_bytes"] - r["private_delta_after_warmup"] for r in rows}
    initial = {r["private_bytes"] - r["private_delta_from_start"] for r in rows}
    if len(warm) != 1 or len(initial) != 1:
        raise ValueError("Inconsistent process memory baselines")
    section = max(1, len(rows) // 4)
    return {
        "fixture_sha256": fixture, "samples_sha256": result["samples_sha256"], "samples": len(rows),
        "started_utc": run["started_utc"], "ended_utc": result["ended_utc"], "elapsed_seconds": rows[-1]["elapsed_seconds"],
        "settled_ledgers": rows[-1]["settled_ledgers"], "hot_tickets": 990,
        "peak_incremental_private_bytes": max(r["private_delta_from_start"] for r in rows),
        "final_private_delta_after_warmup": rows[-1]["private_delta_after_warmup"],
        "peak_private_delta_after_warmup": max(r["private_delta_after_warmup"] for r in rows),
        "private_bytes_median_first_quarter": median(r["private_bytes"] for r in rows[:section]),
        "private_bytes_median_last_quarter": median(r["private_bytes"] for r in rows[-section:]),
        "final_one_core_cpu_pct": rows[-1]["one_core_cpu_pct"],
    }


def verify_captured_interval(package, samples, capture_record, minutes=120):
    """Assess an authenticated prefix without claiming a completed process run."""
    record = json.loads(capture_record.read_bytes())["receipt"]
    run = record["run"]
    raw = samples.read_bytes()
    fixture = hashlib.sha256((package / "CoreLoad.exe").read_bytes()).hexdigest()
    artifacts = json.loads((package / "results.json").read_bytes())["artifact_sha256"]
    if (fixture != artifacts["CoreLoad.exe"] or fixture != run["fixture_sha256"]
            or hashlib.sha256(raw).hexdigest() != record["sha256"] or len(raw) != record["bytes"]):
        raise ValueError("Captured interval fixture or sample identity differs")
    if type(minutes) is not int or minutes < 1 or run["interval_ms"] != 60000:
        raise ValueError("Captured interval requires positive whole minutes and minute sampling")
    rows = [json.loads(line) for line in raw.splitlines()]
    if len(rows) <= minutes:
        raise ValueError("Captured interval is shorter than the required duration")
    rows = rows[:minutes + 1]
    times = [datetime.fromisoformat(row["utc"].replace("Z", "+00:00")) for row in rows]
    started = datetime.fromisoformat(run["started_utc"].replace("Z", "+00:00"))
    captured = datetime.fromisoformat(record["utc"].replace("Z", "+00:00"))
    if any(stamp.tzinfo is None for stamp in [started, captured, *times]):
        raise ValueError("Captured interval requires UTC-qualified clocks")
    if not started <= times[0] <= times[-1] <= captured or (times[-1] - started).total_seconds() < minutes * 60:
        raise ValueError("Captured interval does not cover its declared UTC duration")
    for index, row in enumerate(rows):
        elapsed = row["elapsed_seconds"]
        if not isfinite(elapsed) or not index * 60 <= elapsed < (index + 1) * 60:
            raise ValueError("Captured interval has a missing or invalid minute")
        if (row["hot_tickets"] != 990 or row["settled_ledgers"] != (index + 1) * 10
                or row["private_bytes"] <= 0 or row["managed_bytes"] <= 0
                or not isfinite(row["one_core_cpu_pct"]) or row["one_core_cpu_pct"] < 0):
            raise ValueError("Captured interval has invalid membership or measurements")
        if index and (times[index] <= times[index - 1]
                      or row["durable_sequence"] <= rows[index - 1]["durable_sequence"]):
            raise ValueError("Captured interval clock or durable progress regressed")
    for delta in ("private_delta_after_warmup", "private_delta_from_start"):
        if len({row["private_bytes"] - row[delta] for row in rows}) != 1:
            raise ValueError("Captured interval memory baseline changed")
    section = max(1, len(rows) // 4)
    return {"policy": "settlement-retention-captured-interval-120min-v1",
            "scope": "Authenticated captured interval; original process completion is unclaimed",
            "fixture_sha256": fixture, "samples_sha256": record["sha256"],
            "capture_record_sha256": hashlib.sha256(capture_record.read_bytes()).hexdigest(),
            "minutes": minutes, "samples": len(rows), "elapsed_seconds": rows[-1]["elapsed_seconds"],
            "settled_ledgers": rows[-1]["settled_ledgers"], "hot_tickets": 990,
            "peak_incremental_private_bytes": max(row["private_delta_from_start"] for row in rows),
            "private_median_last_minus_first_quarter_bytes":
                median(row["private_bytes"] for row in rows[-section:]) -
                median(row["private_bytes"] for row in rows[:section]),
            "final_one_core_cpu_pct": rows[-1]["one_core_cpu_pct"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--minutes", type=int, default=480)
    parser.add_argument("--capture-record", type=Path,
                        help="Assess directory/samples.jsonl using a captured-prefix receipt")
    args = parser.parse_args()
    if args.capture_record:
        result = verify_captured_interval(args.package, args.directory / "samples.jsonl",
                                          args.capture_record, args.minutes)
    else:
        result = verify(args.package, args.directory, args.minutes)
    print(json.dumps(result, indent=2))
