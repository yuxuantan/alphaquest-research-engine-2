"""Compare primary callbacks over a declared common bar-time interval in two paper captures."""

import argparse
import hashlib
import json
from datetime import datetime
from math import ceil, isfinite
from pathlib import Path
from zoneinfo import ZoneInfo


def read_capture(path, first, last):
    raw = path.read_bytes()
    lines = raw.decode("utf-8-sig").splitlines()
    kind, study, instance, frequency, observed, count, module, *extra = lines[0].split("\t")
    frequency, observed, count = map(int, (frequency, observed, count))
    v2 = kind == "AQCallbackV2"
    if (v2 and len(extra) != 2) or (not v2 and (kind != "AQCallbackV1" or extra)):
        raise ValueError("Unknown paper callback format")
    decisions_observed, decisions = map(int, extra) if v2 else (0, 0)
    if (frequency <= 0 or observed < 0 or decisions_observed < 0 or count != min(observed, 8192)
            or decisions != min(decisions_observed, 2048) or len(lines) != count + decisions + 2
            or lines[1] != "bar_ticks\tbar\tstatus\tcallback\tduration_ticks"):
        raise ValueError("Invalid paper callback capture")
    rows = {"default": [], "timer": [], "decision": []}
    stamps = []
    timer_decisions = 0
    for index, line in enumerate(lines[2:]):
        stamp, bar, status, reason, duration = line.split("\t")
        stamp, bar, status, duration = map(int, (stamp, bar, status, duration))
        decision = index >= count
        if duration < 0 or reason not in (("decision-default", "decision-timer") if decision else ("default", "timer")):
            raise ValueError("Invalid callback reason or duration")
        if decision or not v2:
            stamps.append(stamp)
        if first <= stamp <= last:
            rows["decision" if decision else reason].append(((stamp, bar, status), duration * 1000 / frequency))
            timer_decisions += int(reason == "decision-timer")
    if not stamps or min(stamps) >= first or max(stamps) <= last:
        raise ValueError("Declared interval needs recorded callbacks on both sides")
    return rows, {"format": kind, "study": study, "instance": instance, "module": module, "frequency": frequency,
                  "total_observed": observed + decisions_observed, "retained": count + decisions, "timer_decisions": timer_decisions,
                  "auxiliary_clipped": observed != count, "sha256": hashlib.sha256(raw).hexdigest()}


def p99(rows):
    values = sorted(ms for _, ms in rows)
    return values[ceil(len(values) * .99) - 1] if values else None


def assess_release_latency(result):
    baseline = result["baseline_p99_ms"]
    candidate = result["candidate_p99_ms"]
    if not all(isinstance(value, (int, float)) and isfinite(value) and value >= 0
               for value in (baseline, candidate)):
        raise ValueError("Release latency requires finite nonnegative measurements")
    increase = candidate - baseline
    return {"policy": "primary-callback-increase-1000ms-v1",
            "maximum_increase_ms": 1000, "increase_ms": increase,
            "within_target": increase <= 1000}


def compare(baseline, candidate, first, last, *, decision_step=None):
    if first > last:
        raise ValueError("Invalid declared bar-time interval")
    before, baseline_info = read_capture(baseline, first, last)
    after, candidate_info = read_capture(candidate, first, last)
    if (baseline_info["sha256"] == candidate_info["sha256"] or baseline_info["study"] != candidate_info["study"]
            or baseline_info["format"] != candidate_info["format"]):
        raise ValueError("Two separate captures from the same strategy are required")
    metric = "decision" if baseline_info["format"] == "AQCallbackV2" else "default"
    keys = [key for key, _ in before[metric]]
    if not keys or keys != [key for key, _ in after[metric]] or metric == "decision" and len(keys) != len(set(keys)):
        raise ValueError("Primary callback membership differs in the declared interval")
    if decision_step is not None and (metric != "decision" or decision_step <= 0 or
            len(keys) != (last - first) // decision_step + 1 or
            any(stamp != first + i * decision_step for i, (stamp, _, _) in enumerate(keys))):
        raise ValueError("The declared complete timing interval needs exactly one decision for every bar")
    base, current = p99(before[metric]), p99(after[metric])
    if base == 0:
        raise ValueError("Baseline p99 is below clock resolution")
    change = 100 * (current / base - 1)
    return {"scope": "Corresponding strategy decisions on completed bars" if metric == "decision" else "Historical Default callbacks only",
            "first_bar_ticks": first, "last_bar_ticks": last, "baseline": baseline_info, "candidate": candidate_info,
            "matched_primary_callbacks": len(keys), "baseline_p99_ms": base, "candidate_p99_ms": current,
            "change_pct": change, "within_5pct": current <= 1.05 * base,
            "timer_diagnostics": {name: {"count": len(data["timer"]), "p99_ms": None if info["auxiliary_clipped"] else p99(data["timer"])}
                                  for name, data, info in (("baseline", before, baseline_info), ("candidate", after, candidate_info))}}


def compare_paper_pair(baseline, candidate, directory, bindings_path=None):
    manifest = directory / "manifest.json"
    case = json.loads(manifest.read_bytes())
    workspace = directory / "AQMirrorQualification.wsp"
    if hashlib.sha256(workspace.read_bytes()).hexdigest() != case["workspace_sha256"]:
        raise ValueError("The matched paper workspace differs from its declaration")

    def bar_ticks(value):
        # Bars.Time[0].Ticks uses exchange-local chart time in the declared workspace.
        interval = datetime.fromisoformat(value) - datetime.min
        return (interval.days * 86400 + interval.seconds) * 10000000 + interval.microseconds * 10

    first = bar_ticks(case["first_bar_central"])
    last = bar_ticks(case["last_bar_central"])
    minute = 60 * 10_000_000
    complete_minute_window = (case.get("interval", "").endswith(" 1 minute Chicago") and
                              (last - first) % minute == 0 and case["minimum_pairs"] == (last - first) // minute + 1)
    result = compare(baseline, candidate, first, last, decision_step=minute if complete_minute_window else None)
    if (case["baseline"]["instance"] == case["candidate"]["instance"] or
            result["baseline"]["module"] != result["candidate"]["module"] or
            result["matched_primary_callbacks"] < case["minimum_pairs"]):
        raise ValueError("The comparison requires distinct charts, a common runtime and the declared decision count")
    for name in ("baseline", "candidate"):
        info = result[name]
        if info["format"] != "AQCallbackV2" or info["study"] != case["study"] or info["instance"] != case[name]["instance"]:
            raise ValueError(f"The {name} trace came from a different paper study")
    runtime_sha256 = case.get("runtime_sha256")
    if runtime_sha256 and bindings_path is None:
        raise ValueError("The pinned paper runtime requires installed binding evidence")
    if bindings_path is not None:
        raw = bindings_path.read_bytes()
        compiled = json.loads(raw)["Compiled"]
        if (compiled["RuntimeModule"].lower() != result["candidate"]["module"].lower() or
                not any(row["Signal"] == "PowerLanguage.Strategy." + case["study"] for row in compiled["Bindings"])):
            raise ValueError("The timing observations do not identify the reviewed installed paper runtime and study")
        if runtime_sha256 and compiled["RuntimeSha256"].lower() != runtime_sha256.lower():
            raise ValueError("The installed paper runtime differs from the pinned binary")
        result["installed_binding_sha256"] = hashlib.sha256(raw).hexdigest()
        result["installed_runtime_sha256"] = compiled["RuntimeSha256"]
    result["paper_declaration_sha256"] = hashlib.sha256(manifest.read_bytes()).hexdigest()
    return result


def decision_phases(phase_file, callback_file, first, last):
    raw = phase_file.read_bytes()
    header, columns, *body = raw.decode("utf-8-sig").splitlines()
    kind, study, instance, module, frequency, observed, interrupted, count = header.split("\t")
    frequency, observed, interrupted, count = map(int, (frequency, observed, interrupted, count))
    rows, info = read_capture(callback_file, first, last)
    if (kind not in ("AQPhaseV1", "AQPhaseV2", "AQPhaseV3") or info["format"] != "AQCallbackV2" or
            (study, instance, module, frequency) != tuple(info[k] for k in ("study", "instance", "module", "frequency")) or
            interrupted != 0 or count != observed or count != len(body) or not 0 < count <= 2048):
        raise ValueError("Incomplete or unrelated paper phase capture")
    phases = ["Scope", "Selection", "Registration", "Schedule", "Service", "BeginDecision", "Strategy", "Commit", "RestoreNative"]
    has_cycles = kind in ("AQPhaseV2", "AQPhaseV3")
    has_scope_cycles = kind == "AQPhaseV3"
    supplemental = ["thread_cycles"] if has_cycles else []
    if has_scope_cycles:
        supplemental.append("scope_thread_cycles")
    if columns.split("\t") != ["bar_ticks", "bar", "status", "callback", "duration_ticks", *phases, *supplemental]:
        raise ValueError("Unknown paper phase boundaries")
    measured = []
    # Match the completed-bar row including its delivery reason and exact timer
    # reading. Two charts can calculate the same exchange bar a different way.
    expected = [line.split("\t")[:5] for line in callback_file.read_text(encoding="utf-8-sig").splitlines()[2:]
                if line.split("\t")[3].startswith("decision-")]
    if [line.split("\t")[:5] for line in body] != expected:
        raise ValueError("Phase observations differ from their original decisions")
    for line in body:
        stamp, bar, status, reason, duration, *marks = line.split("\t")
        start = 0
        parts = {}
        duration = int(duration)
        if len(marks) != len(phases) + len(supplemental):
            raise ValueError("Missing paper phase boundaries")
        if has_scope_cycles:
            scope_cycles = int(marks.pop())
        if has_cycles:
            cycles = int(marks.pop())
            if not 0 < cycles < 1 << 64:
                raise ValueError("Invalid thread-cycle sample for a paper decision")
        for name, end in zip(phases + ["Finish"], [*map(int, marks), duration]):
            if end == 0 and name != "Finish":
                continue
            if not start <= end <= duration:
                raise ValueError("Phase timestamps are out of order")
            parts[name] = (end - start) * 1000 / frequency
            start = end
        if has_scope_cycles and ("Scope" not in parts or not 0 < scope_cycles <= cycles):
            raise ValueError("Invalid thread-cycle sample through the paper scope check")
        if first <= int(stamp) <= last:
            decision = dict(bar_ticks=int(stamp), bar=int(bar), status=int(status), reason=reason,
                            total_ms=duration * 1000 / frequency, elapsed_to_boundary_ms=parts)
            if has_cycles:
                decision["thread_cycles"] = cycles
            if has_scope_cycles:
                decision["scope_thread_cycles"] = scope_cycles
            measured.append(decision)
    if len(measured) != len(rows["decision"]):
        raise ValueError("Incomplete phase membership in declared window")
    return {"sha256": hashlib.sha256(raw).hexdigest(), "callbacks_sha256": info["sha256"], "decisions": measured}


def host_load(path, directory):
    declaration = (directory / "manifest.json").read_bytes()
    case = json.loads(declaration)
    schedule_path = directory / "scheduled-priority-measurement.json"
    schedule = json.loads(schedule_path.read_bytes()) if schedule_path.is_file() else None
    central = ZoneInfo("America/Chicago")
    start, end = [datetime.fromisoformat(case[key]).replace(tzinfo=central) for key in ("first_bar_central", "last_bar_central")]
    raw = path.read_bytes()
    rows = [json.loads(line) for line in raw.splitlines()]
    times = [datetime.fromisoformat(row["utc"].replace("Z", "+00:00")) for row in rows]
    if len(times) < 2 or times[0] > start or times[-1] < end or any(b <= a for a, b in zip(times, times[1:])):
        raise ValueError("Host counters must cover the declared interval in chronological order")
    left = max(i for i, t in enumerate(times) if t <= start)
    right = next(i for i, t in enumerate(times) if t >= end)
    members = rows[left:right + 1]
    identity = {(r["paper_pid"], r["paper_start"], r["logical_processors"], r["frequency"]) for r in members}
    if len(identity) != 1 or members[0]["frequency"] <= 0 or members[0]["logical_processors"] < 1:
        raise ValueError("Sampling process identity, clock or processor count changed")
    windows = []
    for a, b in zip(members, members[1:]):
        idle, total, cpu, ticks = [b[key] - a[key] for key in ("guest_idle_100ns", "guest_total_100ns", "paper_cpu_100ns", "elapsed_ticks")]
        if ticks <= 0 or total <= 0 or idle < 0 or idle > total or cpu < 0:
            raise ValueError("Inconsistent host CPU counters")
        windows.append((total - idle, total, cpu, ticks / a["frequency"]))
    busy, total, cpu, seconds = map(sum, zip(*windows))
    result = {"sha256": hashlib.sha256(raw).hexdigest(), "first_utc": members[0]["utc"], "last_utc": members[-1]["utc"],
              "intervals": len(windows), "longest_sample_seconds": max(w[3] for w in windows),
              "guest_busy_pct_all_cores": 100 * busy / total, "paper_process_cpu_pct_one_core": 100 * cpu / (seconds * 10_000_000),
              "logical_processors": members[0]["logical_processors"], "paper_pid": members[0]["paper_pid"],
              "paper_start": members[0]["paper_start"], "peak_paper_process_private_bytes": max(r["paper_private_bytes"] for r in members)}
    priority_fields = ("paper_priority", "reference_priority", "reference_pid", "reference_start")
    if (schedule is not None or case.get("normal_priority")) and not all(field in row for row in rows for field in priority_fields):
        raise ValueError("The paired declaration requires complete host priority counters")
    if any(field in row for field in priority_fields for row in rows):
        priorities = {tuple(row.get(field) for field in priority_fields) for row in rows}
        if len(priorities) != 1:
            raise ValueError("A measured process priority or reference identity changed")
        paper, reference, pid, started = priorities.pop()
        if paper != "Normal" or reference != paper or type(pid) is not int or pid == result["paper_pid"] or not started:
            raise ValueError("The dedicated process did not match the verified trading priority")
        if schedule is not None and (schedule["timing_manifest_sha256"] != hashlib.sha256(declaration).hexdigest() or
                (result["paper_pid"], result["paper_start"], pid, started) !=
                tuple(schedule[key] for key in ("paper_pid", "paper_start", "trading_pid", "trading_start"))):
            raise ValueError("Host sampling scope differs from the pinned paper and trading process declaration")
        receipt_path = path.with_suffix(".priority.json")
        if not receipt_path.is_file():
            raise ValueError("Missing the dedicated scheduling priority restoration receipt")
        receipt_bytes = receipt_path.read_bytes()
        receipt = json.loads(receipt_bytes)
        if ((receipt["paper_pid"], receipt["paper_start"], receipt["reference_pid"], receipt["reference_start"]) !=
                (result["paper_pid"], result["paper_start"], pid, started) or
                receipt["original_priority"] != "BelowNormal" or receipt["measured_priority"] != paper or
                receipt["restored"] is not True or datetime.fromisoformat(receipt["utc"].replace("Z", "+00:00")) < times[-1]):
            raise ValueError("The timing process priority restoration is unverified")
        result["scheduling_priority"] = {"paper": paper, "reference": reference, "reference_pid": pid, "reference_start": started,
                                         "restoration_sha256": hashlib.sha256(receipt_bytes).hexdigest()}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--first-bar-ticks", type=int)
    parser.add_argument("--last-bar-ticks", type=int)
    parser.add_argument("--paper-pair", type=Path, help="Use the two chart identities and interval from the declared paper workspace")
    parser.add_argument("--host-counters", type=Path, help="Add guest and paper-process CPU observations for the paired interval")
    parser.add_argument("--installed-bindings", type=Path, help="Verify the runtime recorded by the two charts against the installed Study Editor bindings")
    parser.add_argument("--phase-files", nargs=2, type=Path, metavar=("BASELINE", "CANDIDATE"),
                        help="Attach per-decision stage times from an instrumented diagnostic build")
    parser.add_argument("--release-assessment", action="store_true",
                        help="Also assess the user-approved 1,000 ms p99 increase limit")
    args = parser.parse_args()
    if args.paper_pair and args.first_bar_ticks is None and args.last_bar_ticks is None:
        if not args.host_counters and json.loads((args.paper_pair / "manifest.json").read_bytes()).get("normal_priority"):
            parser.error("This paper pair requires --host-counters to verify the measured and restored priority")
        result = compare_paper_pair(args.baseline, args.candidate, args.paper_pair, args.installed_bindings)
        if args.host_counters:
            result["host_load"] = host_load(args.host_counters, args.paper_pair)
    elif args.paper_pair is None and not args.host_counters and not args.installed_bindings and args.first_bar_ticks is not None and args.last_bar_ticks is not None:
        result = compare(args.baseline, args.candidate, args.first_bar_ticks, args.last_bar_ticks)
    else:
        parser.error("Supply either --paper-pair or both bar-tick bounds")
    if args.phase_files:
        result["diagnostic_phases"] = {
            name: decision_phases(path, callbacks, result["first_bar_ticks"], result["last_bar_ticks"])
            for name, path, callbacks in zip(("baseline", "candidate"), args.phase_files, (args.baseline, args.candidate))
        }
    if args.release_assessment:
        result["release_assessment"] = assess_release_latency(result)
    print(json.dumps(result, indent=2))
