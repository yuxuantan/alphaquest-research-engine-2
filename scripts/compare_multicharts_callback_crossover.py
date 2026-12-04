"""Reproduce a stopped-chart follower crossover from both raw Paper Trader runs."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

from compare_multicharts_callback_timing import compare_paper_pair, host_load, read_capture


ROLES = ("baseline", "candidate")


def validate_declarations(ordinary, swapped, ordinary_sha256):
    same_fields = ("study", "interval", "contract", "profile", "plugin", "entry_policy",
                   "runtime_sha256", "candidate_manifest_sha256", "data_request_sha256",
                   "chart_history_days", "scope_proof")
    if (swapped["ordinary_manifest_sha256"] != ordinary_sha256
            or swapped["source_sha256"] != ordinary["workspace_sha256"]
            or any(ordinary[field] != swapped[field] for field in same_fields)
            or any(plan["minimum_pairs"] != 101 or plan["ordinary_callbacks"] is not True
                   or not plan.get("normal_priority") for plan in (ordinary, swapped))):
        raise ValueError("The crossover must use the same pinned ordinary paper setup")

    instances = set()
    for plan in (ordinary, swapped):
        base, selected = (plan[role] for role in ROLES)
        if (base["followers"] != [] or "follower" in base or "followers" in selected
                or base["chart"] == selected["chart"] or base["primary"] == selected["primary"]
                or selected["follower"] in ("", base["primary"], selected["primary"])):
            raise ValueError("Each window must have one empty chart and one distinct paper follower")
        instances.update((base["instance"], selected["instance"]))
    if (len(instances) != 4 or ordinary["candidate"]["follower"] != swapped["candidate"]["follower"]
            or any(ordinary[before][field] != swapped[after][field]
                   for before, after in zip(ROLES, reversed(ROLES)) for field in ("chart", "primary"))):
        raise ValueError("Only follower selection may cross between the two fixed chart and primary roles")


def picker_receipts(timing, plan, paper_pid):
    receipts = {}
    for role in ROLES:
        chart = plan[role]["chart"]
        raw = (timing / f"confirmed-picker-{chart}.json").read_bytes()
        confirmation = json.loads(raw)
        expected = [f"{plan['profile']}|{plan['candidate']['follower']}"] if role == "candidate" else []
        if confirmation["selected"] != expected:
            raise ValueError("The installed picker selection differs from the declared chart role")
        receipts[role] = {"confirmation_sha256": sha256(raw).hexdigest(), "selected": expected}
        if "ordinary_manifest_sha256" in plan:
            native = (timing / f"readonly-picker-{chart}.json").read_bytes()
            observed = json.loads(native)
            if (sha256(native).hexdigest() != confirmation["native_receipt_sha256"]
                    or observed["Role"] != role or observed["Chart"] != chart
                    or observed["PaperProcessId"] != paper_pid or observed["Selected"] != expected
                    or observed["ManifestSha256"] != plan["original_stage_manifest_sha256"]
                    or observed["CapturedUtc"] != confirmation["captured_utc"]):
                raise ValueError("The native crossover picker readback differs from the confirmed selection")
            receipts[role]["native_sha256"] = confirmation["native_receipt_sha256"]
    return receipts


def reproduce(directory, bindings, plan):
    report_bytes = (directory / "matched-callback-result.json").read_bytes()
    report = json.loads(report_bytes)
    names = [report[role + "_file"] for role in ROLES]
    if len(set(names)) != 2 or any(not name or Path(name).name != name for name in names):
        raise ValueError("The callback filenames must identify two different local captures")
    timing = directory / "timing"
    captures = [timing / name for name in names]
    result = compare_paper_pair(*captures, directory, bindings)
    result["host_load"] = host_load(timing / "host-cpu.jsonl", directory)
    if (result["matched_primary_callbacks"] != 101
            or any(result[field] != report[field] for field in result)):
        raise ValueError("The recorded callback and host measurements do not reproduce")

    first, last = result["first_bar_ticks"], result["last_bar_ticks"]
    before, after = (read_capture(path, first, last)[0]["decision"] for path in captures)
    differences = [selected - empty for (_, empty), (_, selected) in zip(before, after)]
    result["paired_median_selected_minus_empty_ms"] = median(differences)
    result["selected_slower_on_bars"] = sum(value > 0 for value in differences)
    result["selected_faster_on_bars"] = sum(value < 0 for value in differences)
    result["report_sha256"] = sha256(report_bytes).hexdigest()
    result["picker_receipts"] = picker_receipts(timing, plan, result["host_load"]["paper_pid"])
    return result


def direction(ordinary, swapped):
    if ordinary > 0 and swapped > 0:
        return "selected chart slower in both windows"
    if ordinary < 0 and swapped < 0:
        return "selected chart faster in both windows"
    if ordinary > 0 > swapped:
        return "ordinary candidate chart slower in both windows"
    if ordinary < 0 < swapped:
        return "ordinary baseline chart slower in both windows"
    return "tie in at least one window"


def compare_crossover(ordinary_dir, swapped_dir, bindings):
    ordinary_bytes = (ordinary_dir / "manifest.json").read_bytes()
    ordinary = json.loads(ordinary_bytes)
    swapped = json.loads((swapped_dir / "manifest.json").read_bytes())
    validate_declarations(ordinary, swapped, sha256(ordinary_bytes).hexdigest())
    before = reproduce(ordinary_dir, bindings, ordinary)
    after = reproduce(swapped_dir, bindings, swapped)
    if before["last_bar_ticks"] >= after["first_bar_ticks"]:
        raise ValueError("Ordinary and swapped measurement windows overlap or are out of order")
    load1, load2 = (result["host_load"] for result in (before, after))
    if (any(load1[key] != load2[key] for key in ("paper_pid", "paper_start", "logical_processors"))
            or any(load1["scheduling_priority"][key] != load2["scheduling_priority"][key]
                   for key in ("reference_pid", "reference_start", "paper", "reference"))):
        raise ValueError("The paper and trading processes must retain the same verified identities and priority")

    return {
        "scope": "Diagnostic crossover in separate windows with possible time-varying chart and host effects",
        "follower": ordinary["candidate"]["follower"],
        "ordinary": {**before, "roles": {role: ordinary[role] for role in ROLES}},
        "swapped": {**after, "roles": {role: swapped[role] for role in ROLES}},
        "p99_direction": direction(before["change_pct"], after["change_pct"]),
        "paired_median_direction": direction(*(window["paired_median_selected_minus_empty_ms"]
                                               for window in (before, after))),
        "ordinary_5pct_gate_passed": before["within_5pct"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ordinary", type=Path)
    parser.add_argument("swapped", type=Path)
    parser.add_argument("installed_bindings", type=Path)
    args = parser.parse_args()
    print(json.dumps(compare_crossover(args.ordinary, args.swapped, args.installed_bindings), indent=2))
