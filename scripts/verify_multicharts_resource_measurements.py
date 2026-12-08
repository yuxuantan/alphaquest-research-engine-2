"""Verify idle, mixed-load and process-scoped GC measurements for one frozen Windows fixture."""

import argparse
import csv
import hashlib
import json
from datetime import datetime
from math import ceil, isfinite
from pathlib import Path


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def verify_private_commit(directory, fixture, worker_pid, embedded_checksum=None):
    counter_path = directory / "private-commit.tsv"
    receipt_path = directory / "windows-gc-and-crash-receipt.json"
    if not counter_path.exists() and not receipt_path.exists() and embedded_checksum is None:
        return None
    if not counter_path.is_file() or (not receipt_path.is_file() and embedded_checksum is None):
        raise ValueError("The active private commit counters require a matching trace summary or Windows receipt")
    counter_checksum = checksum(counter_path)
    if embedded_checksum is not None and embedded_checksum != counter_checksum:
        raise ValueError("The active private commit evidence differs from the trace summary")
    if receipt_path.is_file():
        receipt = read(receipt_path)
        expected_files = ("fixture.etl", "summary.json", "workload.json", "worker-pid.txt", counter_path.name)
        if (receipt["fixture_sha256"] != fixture or receipt["before"] != receipt["after"] or
                receipt["trace_hashes"] != {name: checksum(directory / name) for name in expected_files}):
            raise ValueError("The active private commit evidence differs from the Windows trace receipt")
    with counter_path.open(newline="", encoding="utf-8-sig") as counters:
        rows = list(csv.DictReader(counters, delimiter="\t"))
    fields = {"worker_pid", "start_private_commit_bytes", "start_lifetime_peak_commit_bytes",
              "end_private_commit_bytes", "end_lifetime_peak_commit_bytes"}
    if len(rows) != 1 or set(rows[0]) != fields or any(not value or not value.isdecimal() for value in rows[0].values()):
        raise ValueError("Malformed active private commit counters")
    memory = {key: int(value) for key, value in rows[0].items()}
    initial, initial_peak = memory["start_private_commit_bytes"], memory["start_lifetime_peak_commit_bytes"]
    final, peak = memory["end_private_commit_bytes"], memory["end_lifetime_peak_commit_bytes"]
    if memory["worker_pid"] != worker_pid or not (0 < initial <= initial_peak <= peak and 0 < final <= peak):
        raise ValueError("Active private commit counters differ from the traced worker or have impossible values")
    memory.update(upper_bound_incremental_bytes=peak - initial, counters_sha256=counter_checksum,
                  scope="Private process commit above the baseline immediately before the traced sustained workload")
    if receipt_path.is_file():
        memory["windows_receipt_sha256"] = checksum(receipt_path)
    return memory


def verify(package, idle_path, sustained_path, burst_path, gc_directory):
    fixture = checksum(package / "CoreLoad.exe")
    if fixture != read(package / "results.json")["artifact_sha256"]["CoreLoad.exe"]:
        raise ValueError("The Windows fixture differs from the build manifest")

    def workload(path, expected_mode):
        receipt = read(path)
        if receipt["fixture_sha256"] != fixture or receipt["ExitCode"] != 0 or receipt["Errors"].strip():
            raise ValueError(f"Failed or unrelated fixture run in {path}")
        context = receipt.get("priority_context")
        if context is not None:
            declaration, run = context["declaration"], context["windows_receipt"]
            comparison = context["complete_series"]
            declared_fixture = declaration["fixture_sha256"]
            selected_mode = expected_mode
            paired = isinstance(declared_fixture, dict)
            exact_series = declaration["run_order"] == ["idle", "sustained", "sustained", "burst"]
            if exact_series:
                if paired or declaration["candidate_build_sha256"] != checksum(package / "results.json"):
                    raise ValueError(f"The predeclared exact Windows fixture differs from the build in {path}")
                if expected_mode == "MatchLiveChart":
                    selected_mode = "sustained"
            if paired:
                if (expected_mode != "MatchLiveChart" or set(declared_fixture) != {"Baseline", "Candidate"} or
                        declared_fixture["Baseline"] == declared_fixture["Candidate"] or
                        declaration["run_order"] != ["Baseline", "Candidate", "Candidate", "Baseline"]):
                    raise ValueError(f"Invalid predeclared Normal-priority comparison in {path}")
                selected_mode = "Candidate"
                declared_fixture = declared_fixture[selected_mode]
            selected = None
            for index, mode in enumerate(declaration["run_order"], 1):
                capture = comparison[f"run-{index}.json"]
                observed = capture["run"]
                observed_bytes = (json.dumps(observed, indent=2) + "\n").encode("utf-8")
                if (observed["mode"] != mode or hashlib.sha256(observed_bytes).hexdigest() != capture["sha256"] or
                        (paired or exact_series) and
                        (observed["priority"] != "Normal" or observed["exit"] != 0 or observed["error"].strip())):
                    raise ValueError(f"The Windows comparison series changed in {path}")
                if selected is None and mode == selected_mode and observed["priority"] == "Normal":
                    selected = (index, capture)
            if (len(comparison) != len(declaration["run_order"]) or selected is None or
                    selected[0] != context["selected_index"] or selected[1]["run"] != run or
                    selected[1]["sha256"] != context["source_receipt_sha256"]):
                raise ValueError(f"The resource evidence must use the first declared Normal-priority run in {path}")
            start, begin, end = (datetime.fromisoformat(stamp.replace("Z", "+00:00")) for stamp in
                                 (declaration["utc"], run["begin"], run["end"]))
            if (declared_fixture != fixture or run["mode"] != selected_mode or
                    run["mode"] not in declaration["run_order"] or not start <= begin < end or
                    run["priority"] != "Normal" or (run["exit"], run["error"], run["output"]) !=
                    (receipt["ExitCode"], receipt["Errors"], receipt["Output"])):
                raise ValueError(f"The Normal-priority evidence differs from its Windows run in {path}")
            for role, expected_priority, start_key in (("live", "Normal", "live_host_start"),
                                                        ("paper", "BelowNormal", "paper_host_start")):
                before, after = (run[role + "_" + moment] for moment in ("before", "after"))
                if ((before["id"], before["start"], before["priority"]) != (after["id"], after["start"], after["priority"]) or
                        before["start"] != declaration[start_key] or before["priority"] != expected_priority):
                    raise ValueError(f"The measured host identity or priority changed in {path}")
        value = json.loads(receipt["Output"])
        if value["mapped"] != 1000 or value != receipt.get("measurement", value):
            raise ValueError(f"Mapping count or captured measurement differs in {path}")
        return value, context is not None

    def mixed(value, rate, published):
        if (value["mapped"] != 1000 or value["target_hz"] != rate or value["published"] != published or
                value["pending"] or value["paused_routes"] or value["balanced_routes"] != 100 or
                value["settled_tickets"] != 1000 or value["follower_fills"] != 100 or value["cancellations"] != 100 or
                value["amendments"] != value["expected_amendments"] or value["amendments"] != published * 10 - 200):
            raise ValueError("The fixture did not account for every expected order change")
        values = {key: value[key] for key in ("one_core_cpu_pct", "event_to_dispatch_p99_ms", "reducer_p99_ms",
                                               "peak_journal_queue", "elapsed_ms", "last_publish_ms", "max_publish_lag_ms")}
        if any(not isfinite(item) or item < 0 for item in values.values()):
            raise ValueError("Invalid CPU, queue or timing measurement")
        return values

    idle, normal_idle = workload(idle_path, "idle")
    if idle["dispatches"] or idle["elapsed_ms"] < 60000 or idle["timer_callbacks"] <= 0:
        raise ValueError("The idle coordinator did not complete its scheduled timers")
    sustained_raw, normal_sustained = workload(sustained_path, "MatchLiveChart")
    burst_raw, normal_burst = workload(burst_path, "burst")
    sustained = mixed(sustained_raw, 100, 4000)
    burst = mixed(burst_raw, 1000, 10000)
    gc = read(gc_directory / "summary.json")
    traced = read(gc_directory / "workload.json")
    if (gc["fixture_sha256"] != fixture or gc["workload"] != traced or
            gc["trace_sha256"] != checksum(gc_directory / "fixture.etl") or
            gc["fixture_pid"] != int((gc_directory / "worker-pid.txt").read_text(encoding="utf-8-sig").strip())):
        raise ValueError("The GC trace, worker or workload differs from its Windows receipt")
    mixed(traced, 100, 4000)
    pauses = sorted(gc["pause_ms"])
    if (not pauses or len(pauses) != gc["suspension_count"] or any(not isfinite(v) or v < 0 for v in pauses) or
            pauses[-1] != gc["maximum_pause_ms"] or pauses[ceil(.99 * len(pauses)) - 1] != gc["p99_pause_ms"] or
            gc["allocation_ticks"] <= 0 or gc["sampled_allocated_bytes"] <= 0):
        raise ValueError("Invalid suspension or allocation samples")
    result = {"scope": "Isolated Windows fixture with 1000 synthetic physical mappings", "fixture_sha256": fixture,
              "idle": idle, "sustained": sustained, "burst": burst,
              "gc": {k: gc[k] for k in ("scope", "suspension_count", "p99_pause_ms", "maximum_pause_ms", "allocation_ticks",
                                         "sampled_allocated_bytes", "trace_sha256")},
              "within_targets": {"idle_cpu": idle["one_core_cpu_pct"] < 1,
                                 "idle_incremental_private_bytes": idle["private_delta_after_mapping"] < 64 * 1024 * 1024,
                                 "sustained_cpu": sustained["one_core_cpu_pct"] < 10,
                                 "sustained_reducer": sustained["reducer_p99_ms"] < 2,
                                 "sustained_dispatch": sustained["event_to_dispatch_p99_ms"] < 100}}
    priorities = {name: "Normal" for name, matched in (("idle", normal_idle), ("sustained", normal_sustained), ("burst", normal_burst))
                  if matched}
    if "fixture_priority" in gc:
        if gc["fixture_priority"] not in ("BelowNormal", "Normal"):
            raise ValueError("Invalid scheduling priority in the GC receipt")
        priorities["gc"] = gc["fixture_priority"]
    if priorities:
        result["scheduling_priorities"] = priorities
    memory = verify_private_commit(gc_directory, fixture, gc["fixture_pid"], gc.get("private_commit_sha256"))
    if memory is not None:
        result["active_private_commit"] = memory
        result["within_targets"]["active_incremental_private_bytes"] = memory["upper_bound_incremental_bytes"] < 64 * 1024 * 1024
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("package", "idle", "sustained", "burst", "gc_directory"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.package, args.idle, args.sustained, args.burst, args.gc_directory), indent=2))
