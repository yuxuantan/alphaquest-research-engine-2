"""Measure saved Paper Trader order observations and direct SDK driver timings."""

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import subprocess

from verify_multicharts_mirror_scenario import (
    ACCEPTED_ORDER_STATES, WORKING_ORDER_STATES, physical_fingerprint, physical_rows, read, require, router_state,
    verify_join_outcome, verify_overlapping_brackets,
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


def amendment_observation(rows, broker_key, fingerprint, old, new, *, leader=False):
    categories = {1: "eTM_OC_Stop", 2: "eTM_OC_Limit", 3: "eTM_OC_StopLimit"}

    def terms(order):
        require(order["Kind"] in categories and order["Side"] == 1 and not order["Exit"] and
                order["Tif"] == "GTC" and order["Expiry"] is None, "Expected a GTC buy entry on MNQZ6")
        return (categories[order["Kind"]], order["Quantity"], order["StopTicks"] * .25 or None,
                order["LimitTicks"] * .25 or None)

    original, revised = terms(old), terms(new)
    require(original != revised and original[0] == revised[0] and old["Group"] == new["Group"],
            "Expected changed terms on the same order type and authored group")
    history = [row for row in rows if row.get("BrokerKey") == broker_key]
    require(history and len({row["Oco"] for row in history}) == 1 and
            all(physical_fingerprint(row) == fingerprint and row["BrokerSymbol"] == "MNQZ6" and
                            row["Role"] == "eTM_OT_Entry" and row["Action"] == "eTM_OA_Buy" and
                            row["Filled"] == 0 and row["Expiry"] is None and
                            (row["Tif"] == "eTM_TIF_GTC" or leader and row["State"] == "eTM_OS_PreSubmitted" and
                             row["Tif"] == "eTM_TIF_UNSPECIFIED") and
                            (not leader or not row["Manual"]) for row in history),
            "Missing or changed physical order identity")
    submitted = [row for row in history if row["State"] == "eTM_OS_Submitted"]
    accepted = [(row["Category"], row["Quantity"], row["Stop"], row["Limit"]) for row in submitted]
    require(accepted == [original, revised], "Expected original and revised working acknowledgements on the same order")
    old_at, observed = (milliseconds(row["Utc"]) for row in submitted)
    require(old_at < observed and history[-1]["State"] == "eTM_OS_Cancelled" and
            observed < milliseconds(history[-1]["Utc"]), "An amendment must precede the subsequent confirmed cancellation")
    return old_at, observed


def captured_transitions(journal, after, through, reducer, dotnet):
    require(0 <= after < through, "Expected an advancing durable journal window")
    decoded = subprocess.run([dotnet, str(reducer), "--captured-transitions", str(journal), str(after), str(through)],
                             capture_output=True, text=True, check=True)
    records = [(int(ordinal), json.loads(raw)) for ordinal, raw in (line.split("\t", 1) for line in decoded.stdout.splitlines())]
    require(not decoded.stderr.strip() and [i for i, _ in records] == list(range(after + 1, through + 1)),
            "Journal interval lacks consecutive durable records")
    return records


def verified_command_window(before, after, reducer, dotnet):
    first, start_hash = router_state(before)
    last, end_hash = router_state(after)
    require(not first["Commands"] and not last["Commands"], "Journal boundary contains an unsettled command")
    start, end = (Path(stage["router"]) / "capture.snapshot.journal" for stage in (before, after))
    require(end.read_bytes().startswith(start.read_bytes()), "Before journal must be an exact prefix of the after journal")
    records = captured_transitions(end, before["tail"], after["tail"], reducer, dotnet)
    require((router_state(before)[1], router_state(after)[1]) == (start_hash, end_hash),
            "Journal boundaries changed during review")
    return records, {"start_sha256": start_hash, "end_sha256": end_hash, "start_sequence": before["tail"],
                     "end_sequence": after["tail"], "verified_records": len(records)}


def verify_no_commands(before, after, reducer, dotnet):
    records, window = verified_command_window(before, after, reducer, dotnet)
    require(not any(record.get(field) for _, record in records for field in ("Command", "CompletedCommand", "SentAmendment")),
            "Journal window contains a follower command or receipt")
    return dict(window, follower_command_records=0)


def measure_join_window(directory, first, choice, last, reducer, dotnet):
    outcome = verify_join_outcome(directory, first, choice, last)
    require(outcome["outcome"] == "filled", "Expected a filled explicit paper Join")
    before, after = (read(directory / (name + ".json")) for name in (first, last))
    records, window = verified_command_window(before, after, reducer, dotnet)
    require((window["start_sha256"], window["end_sha256"]) == (outcome["start_sha256"], outcome["end_sha256"]),
            "The durable window differs from the verified operator decision")
    commands = [(sequence, record, record["Command"]) for sequence, record in records if record.get("Command")]
    completed = [(sequence, record) for sequence, record in records if record.get("CompletedCommand")]
    require(len(commands) == 2 and len(completed) == 1 and not any(record.get("SentAmendment") for _, record in records),
            "Expected exactly one prepared, sent and completed Join command")
    (prepared, preparation, intent), (sent, submission, command) = commands
    (acknowledged, completion), = completed
    trade = outcome["trade"]
    instance, episode = trade.rsplit("/", 1)
    route = instance + "@" + outcome["destination"]
    order = command["Order"]
    terms = (order["Instance"], order["Trade"], order["Side"], order["Quantity"], order["Exit"])
    require(not intent["Taken"] and command["Taken"] and not (intent["Failure"] or command["Failure"]) and
            command["Id"] == completion["CompletedCommand"] and prepared == command["DurableSequence"] < sent < acknowledged and
            all(intent[key] == command[key] for key in ("Id", "Route", "OrderKey", "Order", "Action", "Correction")) and
            command["Route"] == route and command["OrderKey"] == trade + "/" + order["Name"] and command["Correction"] and
            command["Action"] == order["Kind"] == 0 and terms == (instance, episode, 1, 1, False),
            "The placed correction differs from the approved order")

    approvals = [(sequence, item["Value"]) for sequence, record in records if sequence < prepared and
                 (record.get("Route") or {}).get("Key") == route for item in record["Route"]["Trades"]
                 if item["Key"] == trade and item["Value"]["JoinApproved"]]
    require(len(approvals) == 1, "The single explicit Join approval must precede command preparation")
    approved, allocation = approvals[0]
    require(not (allocation["AwaitingJoin"] or allocation["Correcting"]) and allocation["FollowerNet"] == 0 and
            allocation["LeaderNet"] == 1 and milliseconds(allocation["JoinAtUtc"]) == outcome["approved_utc_ms"],
            "The durable approval differs from the missed trade and operator decision")

    def ticket(record):
        current = record["Route"]
        require(current["Key"] == route, "Join record belongs to another route")
        matches = [item["Value"] for item in current["Tickets"] if item["Key"] == command["OrderKey"]]
        require(len(matches) == 1, "Join command is missing its scoped ticket")
        return matches[0]

    pending, submitted, filled = map(ticket, (preparation, submission, completion))
    physical, = outcome["follower_orders"]
    check = outcome["check"]
    submitted_check = {key: value for key, value in check.items() if key not in ("AverageFillTicks", "SlippageTicks")}
    require(pending["Pending"] == submitted["Pending"] == command["Id"] and filled["Pending"] is None and
            pending["FollowerKey"] is None and submitted["FollowerKey"] == filled["FollowerKey"] == physical and
            (pending["FollowerFilled"], submitted["FollowerFilled"], filled["FollowerFilled"]) == (0, 0, 1) and
            submitted["CorrectionCheck"] == submitted_check and filled["CorrectionCheck"] == check,
            "The physical fill or submission-time price check changed during the correction")
    events = [row for row in physical_rows(after, "SdkA") if row.get("BrokerKey") == physical]
    accepted, = [row for row in events if row["State"] == "eTM_OS_Filled"]
    fingerprint = {item["Key"]: item["Value"] for item in filled["FollowerFingerprints"]}[physical]
    generated = milliseconds(accepted["Generated"])
    require(all(physical_fingerprint(row) == fingerprint and milliseconds(row["Generated"]) == generated for row in events),
            "The Join observer changed physical order generation")
    prepared_at, claimed_at = map(milliseconds, (intent["AtUtc"], command["AtUtc"]))
    checked_at = (check["CheckedUtcTicks"] - 621355968000000000) // 10000
    fill_at = milliseconds(accepted["Utc"])
    require(outcome["approved_utc_ms"] <= prepared_at <= claimed_at <= checked_at <= generated <= fill_at,
            "The Join physically generated or filled out of order")
    return {**window, "trade": trade, "follower_order": physical, "command_id": command["Id"],
            "approval_sequence": approved, "prepared_sequence": prepared, "sent_sequence": sent,
            "completed_sequence": acknowledged, "quote_age_ms": (check["CheckedUtcTicks"] - check["QuoteUtcTicks"]) / 10000,
            "prepare_to_claim_ms": claimed_at - prepared_at, "claim_to_generation_ms": generated - claimed_at,
            "generation_to_fill_observation_ms": fill_at - generated, "correction_check": check}


def measure_scoped_close(before, after, route, expected_orders, close_quantity, reducer, dotnet):
    """Verify the complete command and physical observation windows of one shared-follower exit."""
    records, window = verified_command_window(before, after, reducer, dotnet)
    expected = dict(expected_orders)
    prepared, sent, completed = {}, {}, {}
    for sequence, record in records:
        require(not record.get("SentAmendment"), "An amendment was submitted during the scoped close")
        command = record.get("Command")
        if command:
            require(command["Route"] == route and not command["Correction"] and not command["Failure"],
                    "A close prepared or sent a command outside its strategy route")
            steps = sent if command["Taken"] else prepared
            require(command["Id"] not in steps, "A close command was prepared or sent twice")
            steps[command["Id"]] = (sequence, command)
        if record.get("CompletedCommand"):
            identifier = record["CompletedCommand"]
            require(identifier not in completed, "A close command was completed twice")
            completed[identifier] = (sequence, record["Route"])
    require(len(prepared) == len(expected) and prepared.keys() == sent.keys() == completed.keys(),
            "Expected complete receipts for each scoped close command")
    initial, history = (physical_rows(stage, "SdkA") for stage in (before, after))
    require(history[:len(initial)] == initial, "Shared follower observer restarted during a scoped close")
    history = history[len(initial):]
    observations = []
    for identifier, (preparation, intent) in prepared.items():
        submission, command = sent[identifier]
        completion, receipt = completed[identifier]
        require(preparation == command["DurableSequence"] < submission < completion and receipt["Key"] == route and
                all(intent[key] == command[key] for key in ("Action", "Route", "OrderKey", "Order", "BrokerKey")),
                "The durable command or acknowledgement changed its order or ownership")
        tickets = [item["Value"] for item in receipt["Tickets"] if item["Key"] == command["OrderKey"]]
        require(len(tickets) == 1 and tickets[0]["Pending"] is None, "Close command lacks a completed scoped ticket")
        ticket = tickets[0]
        physical = ticket["FollowerKey"]
        kind = expected.pop(physical, None)
        require(kind is not None, "A close touched an order outside its mapped physical orders")
        is_close = kind == "close"
        require(command["Action"] == (0 if is_close else 2) and command["BrokerKey"] == (None if is_close else physical) and
                ticket["FollowerFilled"] == (close_quantity if is_close else 0), "A close command did not settle its expected physical action")
        terminal = "eTM_OS_Filled" if is_close else "eTM_OS_Cancelled"
        terminal_rows = [row for row in history if row.get("BrokerKey") == physical and row["State"] == terminal]
        require(len(terminal_rows) == 1, "Expected one terminal observation for each scoped close order")
        terminal_row = terminal_rows[0]
        if is_close:
            require(command["Order"]["Kind"] == 0 and command["Order"]["Exit"] and
                    command["Order"]["Quantity"] == terminal_row["Quantity"] == terminal_row["Filled"] == close_quantity,
                    "The market close quantity differs from its strategy position")
        else:
            require(terminal_row["Filled"] == 0, "A bracket fill requires a separate close reconciliation")
        fingerprint = {item["Key"]: item["Value"] for item in ticket["FollowerFingerprints"]}[physical]
        prepared_at, claimed_at, observed_at = map(milliseconds, (intent["AtUtc"], command["AtUtc"], terminal_row["Utc"]))
        require(physical_fingerprint(terminal_row) == fingerprint and prepared_at <= claimed_at <= observed_at,
                "Close acknowledgement does not match the command or its timeline")
        observations.append(dict(role=kind, order=physical, prepared_sequence=preparation, sent_sequence=submission,
                                 completion_sequence=completion, prepared_utc_ms=prepared_at, observed_utc_ms=observed_at))
    market, = [item for item in observations if item["role"] == "close"]
    preceding = [item for item in observations if item["role"] != "close"]
    require(not expected and all(item["completion_sequence"] < market["prepared_sequence"] and
            item["observed_utc_ms"] <= market["prepared_utc_ms"] for item in preceding),
            "Market close preceded confirmation of its scoped cancellations")
    return window, observations


def verify_unchanged_physical_orders(before, after, protected):
    """Check every observation of the surviving strategy orders during a peer close."""
    counts = {}
    for account, orders in protected.items():
        initial, final = (physical_rows(stage, account) for stage in (before, after))
        require(final[:len(initial)] == initial, "A surviving-order observer restarted during the peer close")
        original = {row.get("BrokerKey"): row for row in initial}
        require(orders.keys() <= original.keys(), "A surviving order is missing before the peer close")
        changes = final[len(initial):]
        require(not any(row.get("Event") in ("start", "baseline-complete", "baseline_snapshot", "snapshot")
                        for row in changes), "A surviving-order observer restarted during the peer close")
        events = [row for row in changes if row.get("BrokerKey") in orders]
        for row in [original[key] for key in orders] + events:
            terms = orders[row["BrokerKey"]]
            require(terms["physical_fingerprint"] == physical_fingerprint(row) and
                    all(row[field] == value for field, value in terms.items() if field != "physical_fingerprint"),
                    "A surviving strategy order changed during the peer close")
        counts[account] = len(events)
    return counts


def measure_overlapping_closes(directory, reducer, dotnet):
    """Match both shared-account closes to complete scoped cancel and place windows."""
    stages = ("first-working", "opposing-working", "first-closed", "both-closed")
    snapshots = {stage: read(directory / (stage + ".json")) for stage in stages}
    physical_stages = [verify_overlapping_brackets(directory, directory / (stage + ".json"), index)
                       for index, stage in enumerate(stages)]
    declaration = read(directory / "overlapping-bracket-declaration.json")
    case = read(directory / "manifest.json")
    require(case["plugin"] == "Paper Trader" and case["profile"] == "AQ Mirror Qualification" and
            [item["stage"] for item in declaration["sequence"]] == list(stages) and
            declaration["accounts_in_order"] == ["SdkSource", "SdkA", "SdkB"] and
            hashlib.sha256((directory / "AQMirrorQualification.wsp").read_bytes()).hexdigest() == case["workspace_sha256"],
            "Unexpected paper overlap workspace or declaration")
    results = []
    for index, primary in ((2, "SdkSource"), (3, "SdkB")):
        stage = stages[index]
        before, after = snapshots[stages[index - 1]], snapshots[stage]
        source = case["sources"][declaration["sequence"][index]["source"]]
        account, = source["followers"]
        route = source["instance"] + "@" + case["profile"] + "|" + account
        expected = {physical_stages[index]["mappings"][primary][kind][1][0]: kind for kind in ("Stop", "Limit", "close")}
        window, observations = measure_scoped_close(before, after, route, expected, 1, reducer, dotnet)
        results.append(dict(window, stage=stage, route=route, follower_net=physical_stages[index]["net"][1],
                            commands=observations))
    return {"physical_stages": physical_stages, "close_windows": results}


def measure_amendment_window(stage, reducer, dotnet):
    state, fingerprint = router_state(stage)
    require(not state["Commands"], "Amendment journal window has unsettled commands")
    journal = Path(stage["router"]) / "capture.snapshot.journal"
    records = captured_transitions(journal, stage["after"], stage["tail"], reducer, dotnet)
    accounts = {"SdkSource": "AQ QUAL LEADER", "SdkA": "AQ QUAL FOLLOWER A", "SdkB": "AQ QUAL FOLLOWER B"}
    require(set(stage["order_ids"]) == set(stage["sdk"]) == set(accounts), "Expected the three dedicated paper order captures")
    scope = "AQ Mirror Qualification|"
    ids = {label: scope + account + "|" + str(stage["order_ids"][label]) for label, account in accounts.items()}
    histories = {label: physical_rows(stage, label) for label in accounts}
    samples = []
    for label in ("SdkA", "SdkB"):
        route_key = stage["instance"] + "@" + scope + accounts[label]
        physical = ids[label]
        changes = [(i, row, row["Command"]) for i, row in records if row.get("Command") and
                   (row["Command"]["Route"], row["Command"]["BrokerKey"], row["Command"]["Action"]) == (route_key, physical, 1)]
        require(len(changes) == 2, "Expected one prepared modification and one submission receipt per follower")
        (prepared, _, intent), (sent, submission, command) = changes
        require(not intent["Taken"] and command["Taken"] and not (intent["Failure"] or command["Failure"]) and
                prepared == command["DurableSequence"] < sent and
                all(intent[key] == command[key] for key in ("Id", "OrderKey", "Order")),
                "Amendment submission differs from the durable intent")
        completed = [(i, row) for i, row in records if row.get("CompletedCommand") == command["Id"]]
        require(len(completed) == 1 and completed[0][0] > sent, "The amendment lacks one subsequent completion")

        def linked_ticket(record):
            route = record["Route"]
            require(route["Key"] == route_key, "Amendment record has a different route")
            tickets = [item["Value"] for item in route["Tickets"] if item["Key"] == command["OrderKey"]]
            require(len(tickets) == 1 and (tickets[0]["LeaderKey"], tickets[0]["FollowerKey"]) == (ids["SdkSource"], physical),
                    "Amendment changed its leader or follower ownership")
            return tickets[0]

        before, confirmed = linked_ticket(submission), linked_ticket(completed[0][1])
        old, new = before["Accepted"], command["Order"]
        require(before["Pending"] == command["Id"] and confirmed["Pending"] is None and
                before["LeaderAccepted"] == new and confirmed["LeaderAccepted"] == new and
                all(confirmed["Accepted"][field] == new[field] for field in ("Kind", "Quantity", "Tif", "Expiry", "StopTicks", "LimitTicks")),
                "Ledger completion does not contain the strategy's amended terms")
        _, leader_ack = amendment_observation(histories["SdkSource"], ids["SdkSource"],
            {row["Key"]: row["Value"] for row in confirmed["LeaderFingerprints"]}[ids["SdkSource"]], old, new, leader=True)
        old_at, follower_ack = amendment_observation(histories[label], physical,
            {row["Key"]: row["Value"] for row in confirmed["FollowerFingerprints"]}[physical], old, new)
        prepared_at, claimed_at = map(milliseconds, (intent["AtUtc"], command["AtUtc"]))
        require(old_at < prepared_at <= claimed_at <= follower_ack and leader_ack <= follower_ack,
                "Amendment acknowledgement timestamps do not follow the verified order transition")
        samples.append(dict(route=route_key, order=command["OrderKey"], follower_order=physical,
                            prepared_envelope=prepared, sent_envelope=sent, acknowledged_envelope=completed[0][0],
                            prepare_to_claim_ms=claimed_at - prepared_at, claim_to_revised_working_ms=follower_ack - claimed_at,
                            leader_observed_to_follower_observed_ms=follower_ack - leader_ack))
    return {"router_sha256": fingerprint, "commands": samples,
            "observer_sha256": {label: read(Path(stage["sdk"][label]) / "manifest.json")["SHA256"] for label in accounts},
            "scope": "Installed Paper Trader wall time from router claim to the independent observer's revised working event. "
                     "The interval includes SDK work, Paper Trader processing and observer delivery."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--replay", type=Path, nargs=3, metavar=("REPLAY", "INITIAL_CAPTURE", "FINAL_CAPTURE"))
    modes.add_argument("--sdk-capture", type=Path, help="Check a direct SDK driver's follower A account journal")
    modes.add_argument("--amendment-window", type=Path, help="Check an archived same-ID Paper Trader amendment window")
    modes.add_argument("--no-command-window", type=Path, nargs=2, metavar=("BEFORE", "AFTER"),
                       help="Prove the complete journal interval contains no follower command or receipt")
    modes.add_argument("--join-window", nargs=4, metavar=("DIRECTORY", "BEFORE", "CHOICE", "AFTER"),
                       help="Check a filled paper Join from explicit approval through its physical order")
    modes.add_argument("--overlapping-close-windows", type=Path,
                       help="Check both installed shared-follower close and OCO cancellation windows")
    parser.add_argument("--dotnet", default="dotnet")
    parser.add_argument("--reducer", type=Path, help="Path to the .NET journal decoder fixture")
    args = parser.parse_args()
    if args.replay:
        report = measure(*(read(path) for path in args.replay))
        report["replay_sha256"] = hashlib.sha256(args.replay[0].read_bytes()).hexdigest()
    elif args.amendment_window:
        if args.reducer is None:
            parser.error("--amendment-window requires --reducer")
        report = measure_amendment_window(read(args.amendment_window), args.reducer, args.dotnet)
    elif args.no_command_window:
        if args.reducer is None:
            parser.error("--no-command-window requires --reducer")
        report = verify_no_commands(*(read(path) for path in args.no_command_window), args.reducer, args.dotnet)
    elif args.join_window:
        if args.reducer is None:
            parser.error("--join-window requires --reducer")
        directory, first, choice, last = args.join_window
        report = measure_join_window(Path(directory), first, choice, last, args.reducer, args.dotnet)
    elif args.overlapping_close_windows:
        if args.reducer is None:
            parser.error("--overlapping-close-windows requires --reducer")
        report = measure_overlapping_closes(args.overlapping_close_windows, args.reducer, args.dotnet)
    else:
        report = measure_sdk_calls(args.sdk_capture)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
