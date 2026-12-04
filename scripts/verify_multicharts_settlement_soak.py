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
    if (run["minutes"] != minutes or not rows or result["sample"] != rows[-1] or rows[-1]["complete"] is not True
            or rows[-1]["elapsed_seconds"] < 60 * minutes or any(row["complete"] for row in rows[:-1])):
        raise ValueError("The requested duration has no complete terminal sample")
    period = run["interval_ms"] / 1000
    if period <= 0 or len(rows) != minutes + 1 or rows[-1]["settled_ledgers"] != 10 * round(60 * minutes / period):
        raise ValueError("Missing scheduled sample or settled trade allocation")
    times = [timestamp(row["utc"]) for row in rows]
    if not timestamp(run["started_utc"]) <= times[0] <= times[-1] <= timestamp(result["ended_utc"]):
        raise ValueError("Soak samples fall outside the Windows process receipt")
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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--minutes", type=int, default=480)
    args = parser.parse_args()
    print(json.dumps(verify(args.package, args.directory, args.minutes), indent=2))
