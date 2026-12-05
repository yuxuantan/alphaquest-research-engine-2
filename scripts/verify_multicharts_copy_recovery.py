"""Verify the stopped, unpinned paper chart and its installed identity recovery."""

import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import subprocess

from verify_multicharts_mirror_scenario import (
    physical, physical_rows, read, require, router_state, saved_chart_sections, saved_primary,
)


CONFLICT = "Another chart owns this strategy identity. Turn off Auto Trading on the copy to assign it a new identity."
ASSIGNED = "Assigned a new strategy identity to this copy. Save the workspace to retain it."
PAPER_ACCOUNTS = ("SdkSource", "SdkA", "SdkB")
PAPER_WINDOW = "MultiCharts x .NET - AQMirrorQualification"
COPY_ACTIVATION_ERROR = "The paste did not produce one new active dated chart with every prior chart retained"


def verify_workspace(directory, workspace, expected_charts):
    plan = read(directory / "manifest.json")
    data = workspace.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    require((plan["profile"], plan["plugin"], plan["contract"], plan["study"]) ==
            ("AQ Mirror Qualification", "Paper Trader", "MNQZ6", "AQQual_VwapPullbackADX_Signal"), "Different paper case scope")
    if expected_charts == 1:
        require(digest == plan["workspace_sha256"], "Workspace differs from the declared stopped original")
    sections, field, flags = saved_chart_sections(data)
    require(len(flags) == plan["saved_automation_flags"] + expected_charts - 1, "Unexpected number of stopped charts")
    signals = [key for key in sections if re.search(r"\\Strategy\\SignalObject_\d+$", key) and field(key, "Status") == "1"]
    monitors = [key for key in signals if field(key, "IdName") == "\x07s_AQMirrorQualificationMonitor"]
    require(len(monitors) == 1 and len(signals) == expected_charts + 1, "Unexpected enabled studies")
    controls = [key for key in sections if key.endswith(("Input_Armed", "Input_QualificationTransmit"))]
    require(controls and all(field(key, "Value") == "False" for key in controls), "A saved source can transmit")
    charts = []
    inputs = plan["source_inputs"]
    require(inputs["MultiAccountInstanceId"] == "" and inputs["EntryStartTime"] == inputs["EntryEndTime"] and
            inputs["UseEODFlat"] == inputs["QualificationTransmit"] == "False", "Expected an unpinned zero-entry paper signal")
    for signal in signals:
        if signal in monitors:
            continue
        strategy = signal.rsplit("\\", 1)[0]
        at = strategy + r"\StrategyATPersistHelper"
        prefix = signal + r"\SignalHelper\InputHelper\Input_"
        require(field(signal, "IdName") == "\x07s_" + plan["study"] and at in flags and
                field(at, "Profile") == plan["profile"] and field(at, "SymbolName").split(" - ", 1)[0] == plan["contract"] and
                saved_primary(sections, field, strategy, plan["profile"]) == plan["original_primary"] and
                all(field(prefix + key, "Value") == value for key, value in inputs.items()),
                "The original or copied chart differs from the zero-entry paper signal")
        charts.append(strategy)
    return {"sha256": digest, "stopped_automation_flags": len(flags), "strategy_charts": charts}


def verified_ui(directory, file, action, window="Order mirroring settings"):
    receipt = read(directory / file)
    require(receipt["ForegroundId"] == 3468 and receipt["ForegroundTitle"] == window and
            not receipt["Error"] and receipt["CompletedSteps"] == 1 and receipt["Steps"][0]["Action"] == action,
            "Missing exact successful paper settings action")
    return receipt["Form"]


def verified_native_copy(directory):
    path = directory / "native-copy-ui.json"
    receipt = read(path)
    if not receipt["Error"]:
        return verified_ui(directory, path.name, "copy-chart-window", PAPER_WINDOW)
    require(receipt["Error"] == COPY_ACTIVATION_ERROR and receipt["ForegroundId"] == 3468 and
            receipt["ForegroundTitle"] == PAPER_WINDOW and receipt["CompletedSteps"] == 0 and not receipt["Steps"],
            "The recorded paste failed outside the native chart activation check")
    pasted = receipt["Form"]
    activation_file = "native-copy-activated-ui.json"
    activated = verified_ui(directory, activation_file, "activate-existing-native-copy", PAPER_WINDOW)
    activation = read(directory / activation_file)
    before, after = set(pasted["before"]), set(pasted["after"])
    require(pasted["copy_shortcut_sent"] is True and pasted["paste_shortcut_sent"] is True and
            len(before) == len(pasted["before"]) and len(after) == len(pasted["after"]) and
            pasted["original"] in before and before < after and after - before == {activated["copy"]} and
            all(isinstance(handle, int) and handle > 0 for handle in after),
            "The original paste did not record exactly one new native chart")
    require(activated["active"] is True and activated["original_copy_receipt"] == hashlib.sha256(path.read_bytes()).hexdigest() and
            all(activated[field] == pasted[field] for field in ("original", "original_identity", "baseline_journal")) and
            all(len(activated[field]) == len(after) and set(activated[field]) == after for field in ("before", "after")) and
            receipt["Nonce"] != activation["Nonce"] and
            datetime.fromisoformat(receipt["CapturedUtc"]) < datetime.fromisoformat(activation["Steps"][0]["StartedUtc"]),
            "The later activation is not tied to the unchanged native chart inventory and original paste receipt")
    return dict(pasted, copy=activated["copy"])


def command_intervals(directory, dotnet, captures, snapshots, intervals, inspector_directory=None):
    template = inspector_directory or directory.parent / "paper-stopped-cancellation-review-20261204" / "inspector"
    inspector = template / "CancellationInspector.dll"
    expected_hashes = read(template / "verified-controls.json")["sources_and_artifacts"]
    for file in (inspector, inspector.with_suffix(".runtimeconfig.json")):
        digest, = [value for key, value in expected_hashes.items() if Path(key).name == file.name]
        require(hashlib.sha256(file.read_bytes()).hexdigest() == digest, "The journal command inspector changed")
    journals = [Path(stage["router"]) / "capture.snapshot.journal" for stage in captures]
    commands = {}
    for index, interval in enumerate(intervals):
        result = json.loads(subprocess.check_output(
            [dotnet, inspector, journals[index + 1], "--commands-since", journals[index]], timeout=60))
        require((result["StartSha256"], result["EndSha256"]) == (snapshots[index][1], snapshots[index + 1][1]) and
                not result["CommandSequences"], f"The {interval} interval included a broker command or different journals")
        commands[interval] = result
    return commands


def verify_distinct_copy(directory, dotnet):
    plan = read(directory / "manifest.json")
    original = verify_workspace(directory, directory / "AQMirrorQualification.wsp", 1)
    saved = verify_workspace(directory, directory / "recovered-saved.wsp", 2)
    copy_window = verified_native_copy(directory)
    owner = verified_ui(directory, "owner-settings-ui.json", "copy-owner-identity")
    copy = verified_ui(directory, "new-identity-on-native-copy-ui.json", "copy-reassigned-identity")
    destination = plan["profile"] + "|" + plan["followers"][0]
    require(owner["identity"] != copy["identity"] and
            all(re.fullmatch(r"[0-9a-f]{32}", form["identity"]) and int(form["identity"], 16) and
                form["observation_only"] and form["followers"] == [destination] for form in (owner, copy)) and
            owner["identity"] == copy_window["original_identity"] and owner["chart_handle"] == copy_window["original"] and
            copy["chart_handle"] == copy_window["copy"] and not copy["assign_visible"] and not copy["assigned"] and
            not (directory / "copy-assignment-attempt.json").exists(), "Expected distinct native-copy identities with no reassignment")
    captures = [read(directory / (name + ".json")) for name in ("owner-active", "independent-native-copy", "stopped")]
    snapshots = [router_state(capture) for capture in captures]
    require(copy_window["baseline_journal"] == snapshots[0][1], "The native copy is not bound to the original journal")
    require(all(not state["Commands"] and not capture["commands"] and set(capture["sdk"]) == set(PAPER_ACCOUNTS)
                for capture, (state, _) in zip(captures, snapshots)), "Incomplete or unsettled paper account captures")
    routes = [{row["Key"]: row for row in state["Routes"] if not row["Disabled"]} for state, _ in snapshots]
    owner_key, copy_key = [form["identity"] + "@" + destination for form in (owner, copy)]
    require(all(owner_key in stage for stage in routes) and copy_key not in routes[0] and
            all(copy_key in stage and stage[owner_key] == routes[0][owner_key] and
                not any(stage[copy_key][field] for field in ("Trades", "Tickets", "LastEpisode")) for stage in routes[1:]),
            "The original route changed or the distinct copy inherited its ledger")
    for account in PAPER_ACCOUNTS:
        baseline = physical_rows(captures[0], account)
        require(all(physical(stage, account)[0] == 0 and not stage["physical"][account]["nonterminal"] and
                    physical_rows(stage, account) == baseline for stage in captures), "Paper exposure or order history changed during native copy")
    closure = read(directory / "closed-paper-workspace.json")
    require(closure["ForegroundTitle"].startswith("MultiCharts x .NET - Untitled-"),
            "The dedicated paper workspace closure is missing")
    return {"original": owner["identity"], "copy": copy["identity"], "follower": destination,
            "original_workspace": original, "saved_stopped_workspace": saved, "closure": closure,
            "duplicate_recovery_exercised": False, "verified_flat_accounts": list(PAPER_ACCOUNTS),
            "journal_commands": command_intervals(directory, dotnet, captures, snapshots, ("copy", "closure"))}


def verify_recovery(directory, dotnet):
    plan = read(directory / "manifest.json")
    original = verify_workspace(directory, directory / "AQMirrorQualification.wsp", 1)
    saved = verify_workspace(directory, directory / "recovered-saved.wsp", 2)
    old = verified_ui(directory, "owner-settings-ui.json", "copy-owner-identity")
    copied = verified_native_copy(directory)
    conflict = verified_ui(directory, "copy-conflict-ui.json", "copy-inspect-conflict")
    assignment = verified_ui(directory, "copy-assign-ui.json", "copy-assign-identity")
    reopened_owner = verified_ui(directory, "reopened-owner-ui.json", "copy-owner-identity")
    reopened_copy = verified_ui(directory, "reopened-copy-ui.json", "copy-reassigned-identity")
    prior_id, new_id = old["identity"], assignment["identity"]
    require(prior_id != new_id and all(re.fullmatch(r"[0-9a-f]{32}", key) and int(key, 16) for key in (prior_id, new_id)),
            "Missing distinct original and assigned strategy IDs")
    before_handles, after_handles = set(copied["before"]), set(copied["after"])
    require(copied["copy_shortcut_sent"] and copied["paste_shortcut_sent"] and
            copied["original_identity"] == prior_id and copied["original"] == old["chart_handle"] and
            copied["original"] in before_handles and before_handles < after_handles and
            after_handles - before_handles == {copied["copy"]} and copied["copy"] == conflict["chart_handle"],
            "The conflicted chart was not the single new native copy of the original")
    require(conflict["status"] == CONFLICT and conflict["assign_visible"] and assignment["assigned"] and
            not conflict["assigned"] and not conflict["followers"] and assignment["notice"] == ASSIGNED and
            not assignment["assign_visible"] and conflict["chart_handle"] == assignment["chart_handle"],
            "The stopped copy recovery action was not observed on the chart with the identity conflict")
    require(reopened_owner["identity"] == prior_id and reopened_copy["identity"] == new_id and
            reopened_owner["chart_handle"] != reopened_copy["chart_handle"] and
            old["chart_handle"] != assignment["chart_handle"], "The reassigned copy identity did not survive reopen")
    destination = plan["profile"] + "|" + plan["followers"][0]
    require(all(form["followers"] == [destination] for form in (old, assignment, reopened_owner, reopened_copy)) and
            all(form["observation_only"] for form in (old, conflict, assignment, reopened_owner, reopened_copy)),
            "Follower selection or observation-only scope changed")
    before, after, reopened = [read(directory / (name + ".json")) for name in ("owner-active", "after-assign", "reopened")]
    snapshots = [router_state(stage) for stage in (before, after, reopened)]
    require(copied["baseline_journal"] == snapshots[0][1], "The original chart copy is not tied to the verified baseline journal")
    prior_route_key, new_route_key = [key + "@" + destination for key in (prior_id, new_id)]
    routes = [{row["Key"]: row for row in state["Routes"]} for state, _ in snapshots]
    require(all(not state["Commands"] for state, _ in snapshots) and new_route_key not in routes[0] and
            prior_route_key in routes[0] and prior_route_key in routes[1] and prior_route_key in routes[2] and
            new_route_key in routes[1] and new_route_key in routes[2], "Unexpected original or assigned route registration")
    require(routes[0][prior_route_key] == routes[1][prior_route_key] and
            all(routes[0][prior_route_key][field] == routes[2][prior_route_key][field]
                for field in ("SourceContext", "Policy", "Trades", "Tickets", "LastEpisode")) and
            all(not routes[i][new_route_key][field] for i in (1, 2) for field in ("Trades", "Tickets", "LastEpisode")),
            "The original changed or the fresh copy inherited part of its ledger")
    for account in PAPER_ACCOUNTS:
        require(physical_rows(before, account) == physical_rows(after, account), "An order event occurred during identity assignment")
        def inventory(stage):
            net, orders = physical(stage, account)
            require(net == 0 and not stage["physical"][account]["nonterminal"], "A paper account is not flat")
            return {key: {k: v for k, v in row.items() if k not in ("Utc", "Event", "Thread", "HostProcess")}
                    for key, row in orders.items()}
        require(inventory(after) == inventory(reopened), "Physical order history changed across workspace reopen")

    commands = command_intervals(directory, dotnet, (before, after, reopened), snapshots, ("assignment", "reopen"))
    return {"original": prior_id, "copy": new_id, "follower": destination, "original_workspace": original,
            "saved_reopened_workspace": saved, "journal_commands": commands, "verified_flat_accounts": list(PAPER_ACCOUNTS)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--workspace-only", action="store_true")
    mode.add_argument("--distinct-native-copy", action="store_true")
    parser.add_argument("--dotnet", default="dotnet")
    args = parser.parse_args()
    if args.workspace_only:
        result = verify_workspace(args.directory, args.directory / "AQMirrorQualification.wsp", 1)
    elif args.distinct_native_copy:
        result = verify_distinct_copy(args.directory, args.dotnet)
    else:
        result = verify_recovery(args.directory, args.dotnet)
    print(json.dumps(result, indent=2))
