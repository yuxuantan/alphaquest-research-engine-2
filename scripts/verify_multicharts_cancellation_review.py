"""Verify one installed paper cancellation review from independent snapshots."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

from verify_multicharts_mirror_scenario import (
    physical_fingerprint,
    physical_rows,
    read,
    require,
    reviewed_routes,
    router_state,
    saved_chart_sections,
)


def verify(directory, before, after, receipt, dotnet):
    case = read(directory / "manifest.json")
    workspace = (directory / "AQMirrorQualification.wsp").read_bytes()
    require(hashlib.sha256(workspace).hexdigest() == case["workspace_sha256"], "The review workspace changed")
    sections, field, flags = saved_chart_sections(workspace)
    controls = sorted(key for key in sections if key.endswith(("Input_Armed", "Input_QualificationTransmit")))
    require(len(flags) == case["all_saved_auto_trading_off"] and controls and
            controls == sorted(case["checked_disabled_transmission_inputs"]) and
            all(field(key, "Value") == "False" for key in controls), "A saved paper source can transmit")
    confirmation = read(receipt)
    require(confirmation["ForegroundId"] == 3468 and not confirmation["Error"] and
            confirmation["CompletedSteps"] == 1 and [step["Action"] for step in confirmation["Steps"]] == ["Confirm"] and
            confirmation["Form"]["confirmed"], "No scoped installed confirmation")
    trade_key = case["source_pin"] + "/1"
    selected = confirmation["Form"]["destination"]
    target = case["source_pin"] + "@" + selected
    require(target in case["selected_routes"] and confirmation["Form"]["trade"] == trade_key, "Unexpected route or trade")

    initial, final = (read(directory / (name + ".json")) for name in (before, after))
    (start, start_hash), (end, end_hash) = (router_state(capture) for capture in (initial, final))
    require(not start["Commands"] and not end["Commands"] and start["TailSequence"] < end["TailSequence"],
            "Missing durable review or unsettled commands")
    old = {route["Key"]: route for route in start["Routes"]}
    current = {route["Key"]: route for route in reviewed_routes(directory, after, initial, final, end, end_hash)}
    require(all(old[key]["Paused"] and current[key]["Paused"] and not current[key]["Disconnected"]
                for key in case["selected_routes"]), "A review route resumed or lost connection")
    first, last = old[target], current[target]
    initial_trade, = [row["Value"] for row in first["Trades"] if row["Key"] == trade_key]
    settled_trade, = [row["Value"] for row in last["Trades"] if row["Key"] == trade_key]
    require(initial_trade["AwaitingJoin"] and not initial_trade["Terminal"] and settled_trade["Terminal"] and
            settled_trade["Detached"] and not settled_trade["AwaitingJoin"] and
            all(trade["LeaderNet"] == trade["FollowerNet"] == 0 for trade in (initial_trade, settled_trade)),
            "The selected trade was not settled from a flat unfilled episode")

    ids = case["physical_order_ids"]
    follower_label, = [label for label in ("SdkA", "SdkB") if ids[label].rsplit("|", 1)[0] == selected]
    before_row, = [row for row in first["Tickets"] if row["Value"]["LeaderKey"] == ids["SdkSource"] and
                   row["Value"]["FollowerKey"] == ids[follower_label]]
    before_ticket = before_row["Value"]
    after_ticket, = [row["Value"] for row in last["Tickets"] if row["Key"] == before_row["Key"]]
    order = before_ticket["Desired"]
    expected = (f"{trade_key}\n{order['Name']} revision {order['Revision']} | Leader {ids['SdkSource']} | Follower {ids[follower_label]}\n"
                "Verify and record these cancellations? The follower will stay paused and this action sends no orders.")
    require(confirmation["Form"]["text"].replace("\r\n", "\n") == expected, "The installed modal displayed a different review")
    cancelled = 2  # DataContract JSON encodes the MirrorState enum numerically.
    require(not before_ticket.get("CancellationReviewedUtc") and after_ticket.get("CancellationReviewedUtc") and
            after_ticket["LeaderState"] == after_ticket["FollowerState"] == cancelled and after_ticket["Closed"] and
            not before_ticket["Pending"] and not after_ticket["Pending"] and
            all(before_ticket[key] == after_ticket[key] for key in ("LeaderKey", "FollowerKey", "LeaderFingerprints", "FollowerFingerprints")),
            "Cancellation evidence did not preserve both original mappings")

    stamp = re.fullmatch(r"/Date\((\d+)\)/", after_ticket["CancellationReviewedUtc"])
    require(stamp, "Missing UTC time for the recorded cancellation review")
    reviewed = datetime.fromtimestamp(int(stamp[1]) / 1000, timezone.utc)
    clicked = datetime.fromisoformat(confirmation["Steps"][0]["StartedUtc"].replace("Z", "+00:00"))
    require(clicked <= reviewed, "The mapped cancellation review predates the operator confirmation")
    peer, = [key for key in case["selected_routes"] if key != target]
    require([item for item in old[peer]["Trades"] if item["Key"] == trade_key] ==
            [item for item in current[peer]["Trades"] if item["Key"] == trade_key], "The other route's recovery choice changed")

    fingerprints = {}
    for label, key in ids.items():
        start_rows, end_rows = (physical_rows(capture, label) for capture in (initial, final))
        require(end_rows == start_rows and all(row["Net"] == 0 for row in end_rows), "A paper account changed during review")
        capture_time = read(Path(final["sdk"][label]) / "manifest.json")["CapturedUtc"]
        require(reviewed <= datetime.fromisoformat(capture_time.replace("Z", "+00:00")), "The terminal account observation predates the review")
        orders = {row["BrokerKey"]: row for row in end_rows if row.get("BrokerKey")}
        require(all(row["State"] in ("eTM_OS_Cancelled", "eTM_OS_Filled", "eTM_OS_Rejected") for row in orders.values()) and
                orders[key]["State"] == "eTM_OS_Cancelled" and not orders[key]["Filled"], "Cancellation or flat position is unproved")
        fingerprints[label] = physical_fingerprint(orders[key])
    require((after_ticket["ReviewedLeaderCancellation"], after_ticket["ReviewedFollowerCancellation"]) ==
            (fingerprints["SdkSource"], fingerprints[follower_label]), "Durable cancellation proof differs from the SDK records")

    inspector = directory / "inspector" / "CancellationInspector.dll"
    manifest = read(inspector.parent / "verified-controls.json")["sources_and_artifacts"]
    for file in (inspector, inspector.with_suffix(".runtimeconfig.json")):
        frozen, = [value for key, value in manifest.items() if Path(key).name == file.name]
        require(hashlib.sha256(file.read_bytes()).hexdigest() == frozen, f"Command inspector artifact changed: {file.name}")
    start_journal, end_journal = (Path(capture["router"]) / "capture.snapshot.journal" for capture in (initial, final))
    activity = json.loads(subprocess.check_output([dotnet, inspector, end_journal, "--commands-since", start_journal],
                                                 env=dict(os.environ, TZ="America/Chicago"), timeout=60))
    require((activity["StartSha256"], activity["EndSha256"], activity["StartSequence"], activity["EndSequence"]) ==
            (start_hash, end_hash, initial["tail"], final["tail"]) and not activity["CommandSequences"],
            "The review interval contains broker command records or different journal boundaries")
    return {"route": target, "trade": trade_key, "proof": after_ticket["CancellationReviewedUtc"],
            "leader": ids["SdkSource"], "follower": ids[follower_label], "journal": activity,
            "paper_accounts_flat": True, "route_paused": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("before")
    parser.add_argument("after")
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--dotnet", default="dotnet")
    args = parser.parse_args()
    print(json.dumps(verify(args.directory, args.before, args.after, args.receipt, args.dotnet), indent=2))
