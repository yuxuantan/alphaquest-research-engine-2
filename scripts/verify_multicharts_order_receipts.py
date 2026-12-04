"""Measure saved Paper Trader order observations and direct SDK driver timings."""

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re

from verify_multicharts_mirror_scenario import (
    ACCEPTED_ORDER_STATES, WORKING_ORDER_STATES, physical_fingerprint, physical_rows, read, require, router_state,
)


RECEIPT_STATES = (WORKING_ORDER_STATES, {"eTM_OS_Filled"}, {"eTM_OS_Cancelled"})


def milliseconds(value):
    match = re.fullmatch(r"/Date\((\d+)(?:[+-]\d{4})?\)/", value or "")
    require(match is not None, "Missing Windows order timestamp")
    return int(match[1])


def measure(replay, initial, final):
    require(replay["Format"] == 2, "Expected a prepared managed or native order replay")
    (_, initial_hash), (_, final_hash) = router_state(initial), router_state(final)
    require((replay["InitialJournalSHA256"], replay["FinalJournalSHA256"]) == (initial_hash, final_hash),
            "Replay and physical captures have different journal boundaries")
    destination = replay["Route"].split("@", 1)[1]
    label = {"AQ Mirror Qualification|AQ QUAL FOLLOWER A": "SdkA",
             "AQ Mirror Qualification|AQ QUAL FOLLOWER B": "SdkB"}.get(destination)
    require(label is not None, "Replay destination is outside the dedicated Paper Trader accounts")
    before, after = (physical_rows(stage, label) for stage in (initial, final))
    require(after[:len(before)] == before, "Follower order observer restarted during the replay window")
    old_orders = {row.get("BrokerKey") for row in before}
    physical = defaultdict(list)
    for row in after[len(before):]:
        if row.get("BrokerKey"):
            physical[row["BrokerKey"]].append(row)

    prepared, dispatched, observations = {}, {}, defaultdict(list)
    for step in replay["Timeline"]:
        if step["Type"] == "Follower":
            observation = step["Observation"]
            observations[observation["BrokerKey"]].append(observation)
        elif step["Type"] == "Command":
            identifier = step["Expected"]["Id"]
            require(identifier not in prepared, "Repeated command preparation in the replay window")
            prepared[identifier] = step
        elif step["Type"] == "Sent":
            identifier = step["Expected"]["Id"]
            require(identifier in prepared and identifier not in dispatched, "Missing preparation or repeated dispatch")
            dispatched[identifier] = step

    samples = []
    for identifier, sent in dispatched.items():
        pending, command = prepared[identifier], sent["Expected"]
        require(pending["Expected"]["Route"] == command["Route"] == replay["Route"] and
                pending["Key"] == sent["Key"] == command["OrderKey"] and
                pending["Expected"]["Action"] == command["Action"] and
                pending["Expected"]["AtUtc"] == pending["AtUtc"] and command["AtUtc"] == sent["AtUtc"] and
                pending["Envelope"] == command["DurableSequence"] < sent["Envelope"] and
                command["Taken"] and not command["Failure"], "Dispatch differs from the prepared route command")
        prepared_at, claimed_at = map(milliseconds, (pending["AtUtc"], sent["AtUtc"]))
        require(claimed_at >= prepared_at, "Router claim preceded command preparation")
        key = sent["Physical"]
        fingerprints = {event["PhysicalFingerprint"] for event in observations[key]}
        require(key.startswith(destination + "|") and len(fingerprints) == 1 and physical[key],
                "Missing or ambiguous follower physical identity")
        fingerprint, = fingerprints
        rows = physical[key]
        require(all(physical_fingerprint(row) == fingerprint for row in rows), "Follower physical ID changed during observation")
        observed_at = [milliseconds(row["Utc"]) for row in rows]
        require(observed_at == sorted(observed_at), "Follower observation timestamps regressed")
        require(all(any(row["State"] in RECEIPT_STATES[event["State"]] and row["Utc"] == event["AtUtc"] for row in rows)
                    for event in observations[key]), "Physical observation used in replay is missing")

        action = command["Action"]
        require(action in (0, 2), "This timing report covers placements and cancellations")
        target = ACCEPTED_ORDER_STATES if action == 0 else {"eTM_OS_Cancelled"}
        receipts = [row for row in rows if row["State"] in target]
        sample = {"order": sent["Key"], "physical_order": key, "command": "place" if action == 0 else "cancel",
                  "prepared_envelope": pending["Envelope"], "dispatch_envelope": sent["Envelope"],
                  "prepare_to_claim_ms": claimed_at - prepared_at, "first_observed_state": None,
                  "claim_to_first_observation_ms": None}
        if action == 0:
            require(key not in old_orders, "Placement reuses a physical ID from before the replay window")
            generated = milliseconds(rows[0]["Generated"])
            require(generated >= claimed_at and all(milliseconds(row["Generated"]) == generated for row in rows),
                    "Follower order generation changed or preceded the router claim")
            sample["claim_to_generation_ms"] = generated - claimed_at
        if receipts:
            first = receipts[0]
            arrived_at = milliseconds(first["Utc"])
            require(arrived_at >= (generated if action == 0 else claimed_at), "Order observation preceded its command")
            sample.update(first_observed_state=first["State"], claim_to_first_observation_ms=arrived_at - claimed_at)
            if action == 0:
                sample["generation_to_first_observation_ms"] = arrived_at - generated
        samples.append(sample)
    require(samples, "No dispatched follower commands in the selected replay")
    return {"initial_journal_sha256": initial_hash, "final_journal_sha256": final_hash, "destination": destination,
            "observer_sha256": read(Path(final["sdk"][label]) / "manifest.json")["SHA256"], "commands": samples,
            "scope": "Same Windows host clock. Claim-to-observation includes broker handling and SDK event delivery. "
                     "A first observed fill does not prove an earlier working acknowledgement."}


def measure_sdk_calls(directory):
    returning = {"Market": "place-returned", "Limit": "place-returned", "Stop": "place-returned",
                 "StopLimit": "place-returned", "Pair": "oco-returned", "ClosePair": "oco-returned",
                 "Modify": "modify-returned", "TakeOne": "partial-target-modify-returned", "Withdraw": "cancel-returned"}
    rows = physical_rows({"sdk": {"SdkA": str(directory)}}, "SdkA")
    claims = {}
    outcomes = {}
    for row in rows:
        identifier = row.get("Command")
        if row["Event"] == "claimed-before-sdk" and row["Detail"] in returning:
            require(identifier and identifier not in claims, "Missing or repeated SDK command claim")
            claims[identifier] = row
        elif row["Event"] in returning.values() or row["Event"] == "uncertain-no-retry" and identifier in claims:
            require(identifier in claims and identifier not in outcomes, "SDK command outcome has no unique claim")
            outcomes[identifier] = row
    require(claims, "No direct SDK commands in the selected capture")

    samples = []
    for identifier, claim in claims.items():
        operation = claim["Detail"]
        outcome = outcomes.get(identifier)
        sample = {"command_id": identifier, "operation": operation, "outcome": None, "claim_to_sdk_driver_return_ms": None}
        if outcome is not None:
            require(all(claim[key] == outcome[key] for key in ("Account", "Profile", "Contract", "HostProcess", "Thread")),
                    "SDK command returned in a different host, account or contract context")
            sample["outcome"] = outcome["Event"]
            if outcome["Event"] != "uncertain-no-retry":
                require(outcome["Event"] == returning[operation], "SDK command returned a different operation")
                elapsed = milliseconds(outcome["Utc"]) - milliseconds(claim["Utc"])
                require(elapsed >= 0, "SDK command return preceded its claim")
                sample["claim_to_sdk_driver_return_ms"] = elapsed
        samples.append(sample)
    return {"observer_sha256": read(directory / "manifest.json")["SHA256"], "commands": samples,
            "scope": "Direct Paper Trader SDK driver wall time. Includes guards, local preparation, and synchronous SDK work. "
                     "Physical acceptance and exchange timing are measured separately."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--replay", type=Path, nargs=3, metavar=("REPLAY", "INITIAL_CAPTURE", "FINAL_CAPTURE"))
    modes.add_argument("--sdk-capture", type=Path, help="Check a direct SDK driver's follower A account journal")
    args = parser.parse_args()
    if args.replay:
        report = measure(*(read(path) for path in args.replay))
        report["replay_sha256"] = hashlib.sha256(args.replay[0].read_bytes()).hexdigest()
    else:
        report = measure_sdk_calls(args.sdk_capture)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
