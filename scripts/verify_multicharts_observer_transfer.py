"""Verify stopped-source policy and physical order evidence for a paper observer transfer."""

import argparse
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import re
import subprocess
from uuid import UUID

from verify_multicharts_mirror_scenario import (
    physical_fingerprint, physical_rows, read, require, router_state, saved_chart_sections, saved_primary, verify_shared_order_coverage,
)
from verify_multicharts_order_receipts import verify_no_commands


ACCOUNTS = ("SdkSource", "SdkA", "SdkB")
TERMINAL = {"eTM_OS_Cancelled", "eTM_OS_Filled", "eTM_OS_Rejected"}
WORKING = "eTM_OS_Submitted"
CANCELLATION = {"eTM_OS_PreCancelled", "eTM_OS_Cancelled"}
TERMS = ("Category", "Action", "Contract", "BrokerSymbol", "Quantity", "Filled", "Stop", "Limit", "Tif", "Expiry", "Oco", "Average", "RawName")


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def timestamp(value):
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    require(result.tzinfo is not None, "Observer timestamps must include a time zone")
    return result


def verify_entry_quote(receipt, now):
    reader, = receipt["rows"]
    require(reader["mode"] == "symbol" and reader["exit"] == 0 and not reader["timeout"] and not reader["error"],
            "The dedicated quote reader did not complete")
    reproduced = []
    for line in reader["output"].splitlines():
        if not line.startswith("QUOTE|"):
            continue
        _, observed, event, bid, ask, age = line.split("|")
        observed, event = timestamp(observed), timestamp(event)
        reported_age = Decimal(age)
        measured_age = Decimal(str((observed - event).total_seconds())) * 1000
        bid, ask = int(bid), int(ask)
        require(reported_age.is_finite() and Decimal(0) <= reported_age and abs(reported_age - measured_age) <= Decimal("0.1"),
                "The quote age differs from its event timestamp")
        if 0 <= measured_age <= 1000 and observed <= now and 40000 < bid <= ask < 200000:
            reproduced.append((observed, bid, ask))
    require(reproduced, "No valid dedicated MNQ quote")
    observed, bid, ask = max(reproduced)
    expiry = observed + timedelta(seconds=30)
    require(now < expiry, "The quote is stale")
    return {"observed_bid": str(Decimal(bid) / 4), "observed_ask": str(Decimal(ask) / 4),
            "observed_utc": observed.isoformat(), "valid_until_utc": expiry.isoformat()}


def verify_resting_entry_quote(receipt, now):
    quote = verify_entry_quote(receipt, now)
    price = Decimal(quote["observed_bid"]) - 150
    require(price > 10000, "The proposed resting limit is outside the test bounds")
    return dict(quote, limit=str(price))


def working_orders(working, stopped, expected):
    histories, inventories = {}, {}
    identities = {}
    for label in ACCOUNTS:
        original, initial = (physical_rows(stage, label) for stage in (working, stopped))
        require(original[-1]["Net"] == initial[-1]["Net"] == 0, f"Physical account {label} was not flat at the handoff boundaries")
        rows = [{row["BrokerKey"]: row for row in history if row.get("BrokerKey")} for history in (original, initial)]
        for before in rows:
            require({key for key, row in before.items() if row["State"] not in TERMINAL} == expected[label],
                    f"Stopping the source did not retain the declared working order inventory on {label}")
        require(initial[:len(original)] == original, f"The {label} observer restarted or its working capture changed during handoff")
        for row in initial[len(original):]:
            prior = rows[0].get(row.get("BrokerKey"))
            require(prior is not None and row["State"] == prior["State"] and same_order_observation(row, prior),
                    f"An order or account changed on {label} while the source stopped")
        histories[label], inventories[label] = initial, rows[1]
        for key in expected[label]:
            live, retained = rows[0][key], rows[1][key]
            require(physical_fingerprint(live) == physical_fingerprint(retained) and
                    live["State"] == retained["State"] == WORKING and live["Filled"] == retained["Filled"] == 0 and
                    all(live[field] == retained[field] for field in TERMS), "The working order changed when the source stopped")
            identities[key] = physical_fingerprint(retained)
    return histories, inventories, identities


def same_order_observation(row, prior):
    return (row["Event"] == "changed" and row["Net"] == 0 and
            physical_fingerprint(row) == physical_fingerprint(prior) and all(row[field] == prior[field] for field in TERMS))


def verify_scoped_cancellation(histories, inventories, cancelled, account, order):
    """Reconcile the sole permissible cancellation in a continuous paper history."""
    require(account in ACCOUNTS and order in inventories[account], "The cancellation target is outside the reviewed paper inventory")
    transitions = []
    for label in ACCOUNTS:
        initial, final = histories[label], physical_rows(cancelled, label)
        require(final[:len(initial)] == initial, f"The {label} observer restarted or its stopped capture changed")
        require(final[-1]["Net"] == 0, f"Physical account {label} was not flat after cancellation")
        for row in final[len(initial):]:
            key = row.get("BrokerKey")
            prior = inventories[label].get(key)
            require(prior is not None and same_order_observation(row, prior),
                    f"Unexpected order, execution or account event on {label}")
            if label == account and key == order:
                require(row["State"] in CANCELLATION, "Unexpected state during the scoped cancellation")
                observed = re.fullmatch(r"/Date\((\d+)\)/", row["Utc"])
                require(observed is not None, "Missing UTC timestamp on the cancellation observation")
                transitions.append({"state": row["State"], "utc_ms": int(observed[1])})
            else:
                require(row["State"] == prior["State"], f"An unrelated paper order changed on {label}")
    require(transitions and transitions[-1]["state"] == "eTM_OS_Cancelled", "The stopped observer never recorded the scoped cancellation")
    return transitions


def verify_follower_cancellation(histories, inventories, cancelled, follower):
    return verify_scoped_cancellation(histories, inventories, cancelled, "SdkA", follower)


def verify_callback_absence(before, after, label, instance, module, require_inventory=False):
    manifests = [read(path / "manifest.json") for path in (before, after)]
    logs = [(path / "callbacks.tsv").read_bytes() for path in (before, after)]
    require(all(len(log) == witness["Bytes"] and hashlib.sha256(log).hexdigest() == witness["SHA256"]
                for log, witness in zip(logs, manifests)), "Source callback capture checksum differs")
    source = PureWindowsPath(manifests[0]["Source"])
    require(manifests[0]["Source"] == manifests[1]["Source"] and source.name.startswith(label + "-") and
            source.parent == PureWindowsPath(r"C:\ProgramData\AlphaQuest\MirrorQualification\routing-source") and
            source.suffix == ".tsv" and logs[0] == logs[1] and logs[0].endswith(b"\n"),
            "The recorded source callback prefix changed or belongs to another study")
    inventories = [witness.get("SourceInventory") for witness in manifests]
    if require_inventory or any(inventory is not None for inventory in inventories):
        first, second = inventories
        name_pattern = re.compile(re.escape(label) + r"-\d{8}-\d{6}-[0-9a-f]{32}\.tsv")
        require(isinstance(first, dict) and first == second and source.name in first and
                all(name_pattern.fullmatch(name) and isinstance(item, dict) and isinstance(item.get("Bytes"), int) and item["Bytes"] > 0 and
                    timestamp(item["LastWriteUtc"]) <= timestamp(manifests[0]["Utc"]) for name, item in first.items()) and
                first[source.name]["Bytes"] == len(logs[0]),
                "The stopped source log inventory changed or was not recorded")
    start, end = [timestamp(witness["Utc"]) for witness in manifests]
    last = logs[0].decode("utf-8-sig").splitlines()[-1].split("\t")
    require(len(last) >= 11 and last[2] == label and instance in last[6].split("|") and
            "routerAssembly=" + UUID(module).hex in last and
            timestamp(last[0]) <= start and end - start >= timedelta(minutes=1),
            "The stopped source callback capture must cover a complete one-minute decision interval")
    return start, end, manifests[0]["SHA256"]


def verify_separate_account_observers(case, sections, field):
    window = case["account_observer_chart"]
    require(window not in (case["monitor_chart"], case["chart"]), "The account observers must use an independent chart")
    prefix = rf"Wsp\Window_{window}\ChartManager" + "\\"
    observers = [key.rsplit("\\", 1)[0] for key in sections if key.endswith(r"\ShortTechInfo") and
                 field(key, "IdName") == "\x01i_AQMirrorQualificationSdkDriver"]
    expected = {"SdkSource": "AQ QUAL LEADER", "SdkA": "AQ QUAL FOLLOWER A", "SdkB": "AQ QUAL FOLLOWER B"}
    require(len(observers) == len(expected), "Expected exactly three independent paper account observers")
    observed = {}
    for observer in observers:
        require(observer.startswith(prefix) and field(observer, "Status") == "1",
                "An account observer is disabled or shares the strategy or monitor chart")
        inputs = observer + r"\IndicatorHelper\InputHelper\Input_"
        require(field(inputs + "Armed", "Value") == "False", "The independent account observer is armed")
        observed[field(inputs + "Label", "Value")] = field(inputs + "FollowerAccount", "Value")
    require(observed == expected, "Independent observers do not cover the exact paper accounts")
    return observed


def verify_stopped_workspace(case, path):
    sections, field, flags = saved_chart_sections(path.read_bytes())
    source = rf"Wsp\Window_{case['chart']}\ChartManager\Strategy\SignalObject_0"
    monitor = rf"Wsp\Window_{case['monitor_chart']}\ChartManager\Strategy\SignalObject_0"
    label, = case["sources"]
    inputs = source + r"\SignalHelper\InputHelper\Input_"
    enabled = [key for key in sections if re.search(r"\\Strategy\\SignalObject_\d+$", key) and field(key, "Status") == "1"]
    require(len(flags) == case["saved_auto_trading_off"] and enabled == [monitor] and
            field(monitor, "IdName") == "\x07s_AQMirrorQualificationMonitor" and
            field(source, "IdName") == "\x07s_AQMirrorQualificationRoutingSource" and field(source, "Status") == "0" and
            field(inputs + "Label", "Value") == label and
            field(inputs + "MultiAccountInstanceId", "Value") == case["sources"][label]["instance"],
            "The saved handoff does not show the original source stopped and only the paper monitor enabled")
    if "account_observer_chart" in case:
        verify_separate_account_observers(case, sections, field)
        strategy = source.rsplit("\\", 1)[0]
        at = strategy + r"\StrategyATPersistHelper"
        require(field(at, "Profile") == case["profile"] and field(at, "SymbolName").split(" - ", 1)[0] == case["contract"] and
                saved_primary(sections, field, strategy, case["profile"]) == case["sources"][label]["primary"],
                "The stopped source no longer shows the reviewed Paper Trader account and contract")
    return checksum(path)


def verify_route(state, instance, destination, order_key, leader, follower, fingerprints, follower_state):
    route, = [route for route in state["Routes"] if not route["Disabled"] and route["Instance"] == instance
              and route["Destination"] == destination]
    ticket, = [row["Value"] for row in route["Tickets"] if row["Key"] == order_key]
    trade, = [row["Value"] for row in route["Trades"] if row["Key"] == instance + "/" + ticket["Desired"]["Trade"]]
    require(route["Paused"] and not route["Disconnected"] and ticket["LeaderState"] == 0 and ticket["FollowerState"] == follower_state and
            ticket["LeaderKey"] == leader and ticket["FollowerKey"] == follower and not ticket["Pending"] and
            trade["LeaderNet"] == trade["FollowerNet"] == 0 and
            all({item["Key"]: item["Value"] for item in ticket[side + "Fingerprints"]}.get(key) == fingerprints[key]
                for side, key in (("Leader", leader), ("Follower", follower))),
            "Retained mappings, physical states or paused flat ledgers differ")


def verify_command_window(build, inspector, dotnet, start, end, start_sha, end_sha, *, require_complete=False):
    first, last = [Path(stage["router"]) / "capture.snapshot.journal" for stage in (start, end)]
    runtime_config = build / "MirroringCheck" / "Check.runtimeconfig.json"
    activity = json.loads(subprocess.check_output([dotnet, "exec", "--runtimeconfig", runtime_config, inspector,
                                                   last, "--commands-since", first],
                                                  env=dict(os.environ, TZ="America/Chicago"), timeout=60))
    require((activity["StartSha256"], activity["EndSha256"], activity["StartSequence"], activity["EndSequence"]) ==
            (start_sha, end_sha, start["tail"], end["tail"]) and not activity["CommandSequences"],
            "A command was recorded or the inspected journal boundaries changed")
    if require_complete:
        complete = verify_no_commands(start, end, build / "MirroringCheck" / "Check.dll", dotnet)
        require((complete["start_sha256"], complete["end_sha256"]) == (start_sha, end_sha),
                "The complete audit and command inspector used different journal captures")
        activity["VerifiedRecords"] = complete["verified_records"]
    return activity


def verify(directory, dotnet, before_cancel=False, *, compiled_binding=None, require_complete=False):
    case = read(directory / "manifest.json")
    require((case["profile"], case["plugin"], case["contract"]) == ("AQ Mirror Qualification", "Paper Trader", "MNQZ6") and
            checksum(directory / "AQMirrorQualification.wsp") == case["workspace_sha256"], "Different observer test workspace")
    label, = case["sources"]
    source = case["sources"][label]
    follower_account, = source["followers"]
    require((source["primary"], follower_account) == ("AQ QUAL LEADER", "AQ QUAL FOLLOWER A"), "Different observer account scope")
    build = directory.parent / case["candidate_build"]
    candidate = build / "results.json"
    inspector = build / "InspectRouter.exe"
    bindings = read(compiled_binding or build / "verified-compiled-bindings.json")["Compiled"]
    require(checksum(candidate) == case["candidate_manifest_sha256"] and checksum(inspector) == read(candidate)["artifact_sha256"]["InspectRouter.exe"] and
            bindings["RuntimeSha256"] == case["runtime_sha256"], "The installed compiled binding or command inspector differs from the reviewed build")
    report = verify_shared_order_coverage(directory, "armed-flat", "working")
    order_key, = report["strategies"][label]["physical_order_ids"]
    (leader,), (follower,) = report["strategies"][label]["physical_order_ids"][order_key]
    require(report["physical_orders"] == 2, "Expected exactly one shared working paper order")
    working, stopped = [read(directory / (name + ".json")) for name in ("working", "source-stopped")]
    stopped_workspace_hash = verify_stopped_workspace(case, directory / "source-stopped.wsp")
    instance = source["instance"]
    destination = case["profile"] + "|" + follower_account
    original, left = router_state(stopped)
    require(working["tail"] < stopped["tail"] and not original["Commands"],
            "The source-stop journal did not advance to a state with zero unsettled commands")
    expected = {"SdkSource": {leader}, "SdkA": {follower}, "SdkB": set()}
    histories, inventories, fingerprints = working_orders(working, stopped, expected)
    for account_label, key in (("SdkSource", leader), ("SdkA", follower)):
        row = inventories[account_label][key]
        require((row["BrokerSymbol"], row["Category"], row["Action"], row["Quantity"]) ==
                (case["contract"], "eTM_OC_Limit", "eTM_OA_Buy", 1), "The retained order differs from the declared buy limit")
    verify_route(original, instance, destination, order_key, leader, follower, fingerprints, 0)
    handoff_commands = verify_command_window(build, inspector, dotnet, working, stopped, report["journal_sha256"], left,
                                             require_complete=require_complete)
    if before_cancel:
        return {"source": instance, "primary_order": leader, "follower_order": follower, "fingerprints": fingerprints,
                "stopped_workspace_sha256": stopped_workspace_hash, "stopped_journal_sha256": left,
                "handoff_command_window": handoff_commands}

    cancelled = read(directory / "follower-cancelled.json")
    transitions = verify_follower_cancellation(histories, inventories, cancelled, follower)
    start, end, callback_hash = verify_callback_absence(directory / "source-callbacks-before", directory / "source-callbacks-after",
                                                        label, instance, bindings["RuntimeModule"],
                                                        require_inventory="account_observer_chart" in case)
    first, last = [timestamp(read(Path(stage["sdk"]["SdkA"]) / "manifest.json")["CapturedUtc"]) for stage in (stopped, cancelled)]
    callbacks = [datetime.fromtimestamp(row["utc_ms"] / 1000, timezone.utc) for row in transitions]
    require(first <= start <= min(callbacks) <= max(callbacks) <= last <= end,
            "The independently stopped source interval does not cover the follower cancellation")
    final, right = router_state(cancelled)
    require(stopped["tail"] < cancelled["tail"] and not final["Commands"],
            "The monitor did not durably reconcile the cancellation or retained a broker command")
    verify_route(final, instance, destination, order_key, leader, follower, fingerprints, 2)
    activity = verify_command_window(build, inspector, dotnet, stopped, cancelled, left, right,
                                     require_complete=require_complete)
    return {"source": source["instance"], "primary_order": leader, "follower_order": follower, "fingerprints": fingerprints,
            "follower_transitions": transitions, "stopped_workspace_sha256": stopped_workspace_hash,
            "callback_prefix_sha256": callback_hash, "handoff_command_window": handoff_commands, "command_window": activity}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--dotnet", default="dotnet")
    parser.add_argument("--installed-bindings", type=Path, help="Use the compiled module receipt recorded for this workspace")
    parser.add_argument("--before-cancel", action="store_true", help="Verify the stopped source still has both original working orders")
    parser.add_argument("--complete-command-history", action="store_true",
                        help="Also require every durable ordinal in each observed command window")
    args = parser.parse_args()
    print(json.dumps(verify(args.directory, args.dotnet, before_cancel=args.before_cancel, compiled_binding=args.installed_bindings,
                            require_complete=args.complete_command_history), indent=2))
