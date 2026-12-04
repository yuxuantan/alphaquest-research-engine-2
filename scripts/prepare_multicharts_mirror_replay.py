"""Prepare an offline reducer replay from verified Paper Trader order streams."""

import argparse
import base64
import hashlib
import json
import re
import subprocess
from datetime import datetime
from pathlib import Path
from read_multicharts_capture import records as attribution_records

from verify_multicharts_mirror_scenario import (WORKING_ORDER_STATES, physical, physical_fingerprint, physical_rows, read, require,
                                               router_state, verify, verify_manual_limit, verify_native_bracket,
                                               verify_signal_orders, verify_two_follower_recovery, verify_target_before_stop,
                                               wire_token)


REPLAY_OBSERVATION_STATES = (WORKING_ORDER_STATES, {"eTM_OS_Filled"}, {"eTM_OS_Cancelled"})


def prepare_combined_reversal(directory):
    manifest = read(directory / "manifest.json")
    proof = read(directory / "verified-combined-reversal-divergence.json")
    entered = read(directory / "entered.json")
    failed_path = directory / (proof["capture"] + ".json")
    failed = read(failed_path)
    baseline, baseline_hash = router_state(entered)
    retained, retained_hash = router_state(failed)
    require(retained_hash == proof["journal_sha256"] and hashlib.sha256(failed_path.read_bytes()).hexdigest() == proof["capture_sha256"],
            "The combined reversal capture differs from its verified paper snapshot")
    require(manifest["profile"] == "AQ Mirror Qualification" and manifest["plugin"] == "Paper Trader" and manifest["contract"] == "MNQZ6",
            "Expected the dedicated reversal paper workspace")
    source, = manifest["sources"].values()
    pin = source["instance"]
    close, opening = None, None
    routes = [route for route in baseline["Routes"] if route["Instance"] == pin and not route["Disabled"]]
    require(len(routes) == 2 and not baseline["Commands"] and not retained["Commands"] and
            {route["Destination"] for route in routes} == {manifest["profile"] + "|" + account for account in source["followers"]},
            "Expected only the two verified paper reversal routes")
    for candidate in proof["unmapped_legs"]:
        route, = [r for r in retained["Routes"] if r["Instance"] == pin and r["Destination"] == candidate["follower"]]
        tickets = {x["Key"]: x["Value"] for x in route["Tickets"]}
        leg = candidate["closing"], candidate["opening"]
        require(all(item["Instance"] == pin and item["Withdrawn"] and item["Revision"] > 1 and
                    tickets["/".join((pin, item["Trade"], item["Name"]))]["Desired"] == item and
                    not tickets["/".join((pin, item["Trade"], item["Name"]))]["LeaderKey"] for item in leg),
                "The recorded authored reversal legs are missing or already mapped")
        require(close is None or leg == (close, opening), "The followers retained different reversal terms")
        close, opening = leg
    require(close is not None and len(proof["unmapped_legs"]) == len(routes) and
            {leg["follower"] for leg in proof["unmapped_legs"]} == {route["Destination"] for route in routes} and
            (close["Trade"], opening["Trade"], close["Exit"], opening["Exit"]) == ("1", "2", True, False) and
            close["Side"] == opening["Side"] and close["Kind"] == opening["Kind"] == 0,
            "Expected the same reciprocal closing and opening intent on both followers")
    for account in ("SdkSource", "SdkA", "SdkB"):
        expected = -close["Side"] * close["Quantity"]
        before_net, before_rows = physical(entered, account)
        after_net, after_rows = physical(failed, account)
        require(before_net == expected and after_net == proof["paper_nets"][account] and not failed["physical"][account]["nonterminal"],
                "Paper position or working orders differ from the verified entry and divergence")
        additions = set(after_rows) - set(before_rows)
        require(additions == ({proof["main_order"]["BrokerKey"]} if account == "SdkSource" else set()),
                "The leader's combined order must be the only added physical order")
    key = proof["main_order"]["BrokerKey"]
    row = physical(failed, "SdkSource")[1][key]
    opening_key = "/".join((pin, opening["Trade"], opening["Name"]))
    close_key = "/".join((pin, close["Trade"], close["Name"]))
    action = "eTM_OA_Buy" if opening["Side"] == 1 else "eTM_OA_Sell"
    require(row == proof["main_order"] and row["RawName"] == "AQ" + wire_token(pin)[:6] + "_" + wire_token(opening_key) and
            (row["BrokerSymbol"], row["Manual"], row["Category"], row["Role"], row["State"], row["Action"]) ==
            (manifest["contract"], False, "eTM_OC_Market", "eTM_OT_Entry", "eTM_OS_Filled", action) and
            row["Filled"] == row["Quantity"] == close["Quantity"] + opening["Quantity"],
            "The captured physical order does not prove the authored combination")
    for route in routes:
        trade, = [item["Value"] for item in route["Trades"] if item["Key"] == pin + "/1"]
        entry, = [item["Value"] for item in route["Tickets"] if not item["Value"]["Desired"]["Exit"]]
        account = "SdkA" if route["Destination"].endswith(" FOLLOWER A") else "SdkB"
        leader_row = physical(entered, "SdkSource")[1][entry["LeaderKey"]]
        follower_row = physical(entered, account)[1][entry["FollowerKey"]]
        require(trade["LeaderNet"] == trade["FollowerNet"] == -close["Side"] * close["Quantity"] and
                entry["LeaderFingerprints"] == [{"Key": entry["LeaderKey"], "Value": physical_fingerprint(leader_row)}] and
                entry["FollowerFingerprints"] == [{"Key": entry["FollowerKey"], "Value": physical_fingerprint(follower_row)}] and
                leader_row["Filled"] == follower_row["Filled"] == close["Quantity"],
                "The pre-reversal execution baseline is not reconciled")
    close = {**close, "Revision": close["Revision"] - 1, "Withdrawn": False, "ReversalPeer": opening_key}
    opening = {**opening, "Revision": opening["Revision"] - 1, "Withdrawn": False, "ReversalPeer": close_key}
    physical_terms = {**opening, "Quantity": row["Quantity"], "Tif": row["Tif"].removeprefix("eTM_TIF_"), "SourceTifPending": False}
    tick = routes[0]["SourceContext"]["Contract"]["Tick"]
    milliseconds = int(re.fullmatch(r"/Date\((\d+)(?:[+-]\d{4})?\)/", row["Utc"]).group(1))
    synthetic_time = lambda offset: f"/Date({milliseconds + offset})/"
    return {"Format": 6, "Scope": "Recorded Paper Trader leader fill with reconstructed authored frame and synthetic follower receipts",
            "BaselineJournalSha256": baseline_hash, "DivergenceJournalSha256": retained_hash,
            "Baseline": {**baseline, "Routes": routes}, "Timeline": [
                {"Type": "Frame", "AtUtc": synthetic_time(-2), "Orders": [close, opening]},
                {"Type": "Frame", "AtUtc": synthetic_time(-1), "Orders": []},
                {"Type": "ObserveCombined", "AtUtc": row["Utc"], "Observation": {"BrokerKey": key,
                    "PhysicalFingerprint": physical_fingerprint(row), "Terms": physical_terms,
                    "Filled": row["Filled"], "State": 1, "AverageTicks": row["Average"] / tick, "AtUtc": row["Utc"]}}]}


def prepare(directory):
    verify(directory)
    scenario = read(directory / "scenario.json")
    baseline = read(directory / "baseline.json")
    state, _ = router_state(baseline)
    labels = {
        "AQ QUAL LEADER": "SdkSource",
        "AQ QUAL FOLLOWER A": "SdkA",
        "AQ QUAL FOLLOWER B": "SdkB",
    }
    initial = {label: physical(baseline, label)[1] for label in labels.values()}
    seen = set()
    steps = []
    for expected in scenario["expected"]:
        capture = read(directory / (expected["stage"] + ".json"))
        current, _ = router_state(capture)
        sources = [route["Instance"] for route in current["Routes"] if not route["Disabled"]]
        require(len(sources) == len(set(sources)), "This replay supports one selected follower per source")
        snapshots = {label: physical(capture, label) for label in labels.values()}
        orders = {label: snapshot[1] for label, snapshot in snapshots.items()}
        for route in current["Routes"]:
            if route["Disabled"]:
                continue
            context = route["SourceContext"]
            source_label = labels[context["Account"]]
            follower_label = labels[route["Destination"].split("|")[1]]
            trades = {item["Key"]: item["Value"] for item in route["Trades"]}
            tick = context["Contract"]["Tick"]
            for item in route["Tickets"]:
                ticket = item["Value"]
                key = ticket["LeaderKey"]
                if key is None or key in initial[source_label] or key in seen:
                    continue
                follower_key = ticket["FollowerKey"]
                require(follower_key and follower_key not in initial[follower_label], "Expected a new physical follower order")
                leader_terms = next(x["Value"] for x in ticket["LeaderPhysicalTerms"] if x["Key"] == key)
                follower_terms = next(x["Value"] for x in ticket["FollowerPhysicalTerms"] if x["Key"] == follower_key)
                require(leader_terms["Kind"] == follower_terms["Kind"] == 0, "Replay supports settled market transitions")

                def observation(row, terms, fingerprints):
                    require(row["State"] == "eTM_OS_Filled" and row["Filled"] == row["Quantity"] == terms["Quantity"],
                            "Physical fill differs from the replayed quantity")
                    fingerprint = physical_fingerprint(row)
                    require([x["Value"] for x in fingerprints if x["Key"] == row["BrokerKey"]] == [fingerprint],
                            "SDK order fingerprint differs from the router mapping")
                    return {"BrokerKey": row["BrokerKey"], "PhysicalFingerprint": fingerprint,
                            "Terms": terms, "Filled": row["Filled"], "State": 1, "AverageTicks": row["Average"] / tick, "AtUtc": row["Utc"]}

                trade = trades[leader_terms["Instance"] + "/" + leader_terms["Trade"]]
                steps.append({"Route": route["Key"], "Leader": observation(orders[source_label][key], leader_terms, ticket["LeaderFingerprints"]),
                              "Follower": observation(orders[follower_label][follower_key], follower_terms, ticket["FollowerFingerprints"]), "ExpectedNet": trade["LeaderNet"], "ExpectedAccountNet": snapshots[follower_label][0]})
                seen.add(key)
    require(steps, "No new accepted market orders")
    return {"Format": 1, "Baseline": state, "Steps": steps}


def prepare_choice(directory, choice):
    # The independent SDK and operator evidence establishes which route was
    # selected and what actually happened on both followers.
    joined = choice == "Join"
    require(choice in ("Skip", "Join"), "Unknown recovery decision")
    verify_two_follower_recovery(directory)
    if joined:
        verify_two_follower_recovery(directory, join=True)
    before = read(directory / ("second-resumed.json" if joined else "first-resumed.json"))
    after = read(directory / ("after-join-window.json" if joined else "first-skipped.json"))
    prior, original_digest = router_state(before)
    later, final_digest = router_state(after)
    receipt, = [s for s in (read(p) for p in directory.glob(choice.lower() + "-ui-*.json"))
                if not s["ui"]["Error"] and s["ui"]["CompletedSteps"] == 1]
    key = receipt["trade"].split("/")[0] + "@" + receipt["ui"]["Form"]["route"]
    route, = [r for r in prior["Routes"] if r["Key"] == key]
    final, = [r for r in later["Routes"] if r["Key"] == key]
    trade, = [item["Value"] for item in final["Trades"] if item["Key"] == receipt["trade"]]
    def utc(value):
        instant = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return f"/Date({int(instant.timestamp() * 1000)})/"
    at = trade["JoinAtUtc"] if joined else utc(receipt["ui"]["CapturedUtc"])
    observed = read(Path(after["sdk"]["SdkA"]) / "manifest.json")["CapturedUtc"]
    return {"Format": 4, "Baseline": dict(prior, Routes=[route]), "Route": key, "Trade": trade["Key"],
            "Timeline": [{"Type": choice, "AtUtc": at}, {"Type": "Observe", "AtUtc": utc(observed)}],
            "InitialJournalSHA256": original_digest, "FinalJournalSHA256": final_digest}


def prepare_bracket(directory, reducer, dotnet, phase="exited", shared_stage=None):
    proof = verify_native_bracket(directory, phase, shared_stage)
    case = read(directory / "expected-native-lifecycle.json")
    ready, captured = (read(directory / (name + ".json")) for name in ("ready", phase))
    return prepare_order_transitions(case, ready, captured, proof, reducer, dotnet)


def prepare_signal(directory, reducer, dotnet, shared_stage):
    observation = verify_signal_orders(shared_stage.parent, directory.name, "baseline", shared_stage.stem)
    case = read(directory / "expected-native-lifecycle.json")
    require(len(case["followers"]) == 1 and len(observation["trades"]) == 1,
            "Choose a capture of one complete trade and its selected follower for this replay")
    trade, = observation["trades"]
    require(observation["trades"][trade] == [0, 0] and
            any(row["Filled"] for row in observation["leader_orders"].values()) and
            all(row["State"] in ("eTM_OS_Cancelled", "eTM_OS_Filled") for row in observation["leader_orders"].values()),
            "Choose a fully settled trade with physical executions")
    pairs = [pair for leader, follower in observation["pairs"].values() for pair in zip(leader, follower)]
    proof = {"pairs": pairs, "net": 0, "trade": trade, "native_owner": observation["chart_owner"]}
    return prepare_order_transitions(case, read(directory / "ready.json"), read(shared_stage), proof, reducer, dotnet)


def prepare_fast_target(directory, signal, first, last, reducer, dotnet):
    outcome = verify_target_before_stop(directory, signal, first, last)
    case = read(directory / signal / "expected-native-lifecycle.json")
    proof = {"trade": outcome["episode"], "net": 0, "pairs": list(outcome["legs"].values()), "native_owner": outcome["owner"]}
    return prepare_order_transitions(case, read(directory / (first + ".json")), read(directory / (last + ".json")), proof, reducer, dotnet)


def prepare_cancelled_exit_pair(directory, signal, first, last, reducer, dotnet):
    """Replay up to the broker cancellation that removed the follower's outstanding exit."""
    from verify_multicharts_mirror_scenario import native_ownership, verify_registration
    case = read(directory / signal / "expected-native-lifecycle.json")
    decl = read(directory / "manifest.json")
    selected = decl["signals"][signal]
    require(hashlib.sha256((directory / "AQMirrorQualification.wsp").read_bytes()).hexdigest() == decl["workspace_sha256"] and
            all(case[k] == selected[k] for k in ("instance", "primary", "followers", "study")) and
            case["primary"] == "AQ QUAL LEADER" and case["followers"] == ["AQ QUAL FOLLOWER A"] and
            case["profile"] == decl["profile"] == "AQ Mirror Qualification" and decl["plugin"] == "Paper Trader" and
            case["contract"] == decl["contract"] == "MNQZ6", "Unexpected paper source or account")
    start, end = [read(directory / (stage + ".json")) for stage in (first, last)]
    for stage in (first, last):
        verify_registration(directory / (stage + ".json"), case["instance"], case["primary"], case["followers"], case["contract"])
    state, _ = router_state(end)
    route, = [r for r in state["Routes"] if r["Instance"] == case["instance"] and not r["Disabled"]]
    trade, = [t["Value"] for t in route["Trades"]]
    require(not state["Commands"] and trade["Terminal"] and not trade["Policy"]["Exits"] and
            not trade["External"] and trade["LeaderNet"] == 0 and abs(trade["FollowerNet"]) == 1,
            "The capture must retain the unmatched one-contract exit with market correction off")
    orders = {}
    for label, expected_net in (("SdkSource", 0), ("SdkA", trade["FollowerNet"]), ("SdkB", 0)):
        initial, final = physical_rows(start, label), physical_rows(end, label)
        net, prior = physical(start, label)
        changed = final[len(initial):]
        require(final[:len(initial)] == initial and net == 0 and final[-1]["Net"] == expected_net and
                all(r.get("BrokerKey") not in prior and r["Event"] not in
                    ("start", "baseline-complete", "baseline_snapshot", "snapshot") for r in changed),
                "Unexpected position, observer restart or activity on a prior order")
        orders[label] = {r["BrokerKey"]: r for r in changed if r.get("BrokerKey")}
    source, follower = orders["SdkSource"], orders["SdkA"]
    require(len(source) == len(follower) == 3 and not orders["SdkB"], "Expected just one entry and two exit orders per participating account")
    owner = native_ownership(directory / signal, last, case, source)
    pairs = [(r["Value"]["LeaderKey"], r["Value"]["FollowerKey"]) for r in route["Tickets"]]
    require(set(source) == {a for a, b in pairs} and set(follower) == {b for a, b in pairs}, "Physical pair identities differ")
    peers = []
    for a, b in pairs:
        x, y = source[a], follower[b]
        require(x["Quantity"] == 1 and all(x[k] == y[k] for k in
                ("Quantity", "Action", "Category", "BrokerSymbol", "Stop", "Limit", "Tif", "Expiry")), "Order terms differ")
        if x["Category"] == "eTM_OC_Market":
            require(x["Filled"] == y["Filled"] == 1, "Missing matched physical entries")
        else:
            require(y["Filled"] == 0 and y["State"] == "eTM_OS_Cancelled", "The follower exit filled or stayed working")
            peers.append((x, y))
    require({x["Category"] for x, y in peers} == {"eTM_OC_Stop", "eTM_OC_Limit"} and
            {(x["State"], x["Filled"]) for x, y in peers} == {("eTM_OS_Filled", 1), ("eTM_OS_Cancelled", 0)} and
            all(len({pair[side]["Oco"] for pair in peers}) == 1 and peers[0][side]["Oco"] for side in (0, 1)),
            "Both accounts must have a local OCO with one executed primary exit")
    proof = {"trade": trade["Key"], "net": trade["FollowerNet"], "pairs": pairs, "native_owner": owner}
    replay = prepare_order_transitions(case, start, end, proof, reducer, dotnet)
    losing, = [y["BrokerKey"] for x, y in peers if x["Filled"] == 0]
    cancellations = [step for step in replay["Timeline"] if step["Type"] in ("Command", "Sent") and step["Expected"]["Action"] == 2]
    require([step["Type"] for step in cancellations] == ["Command", "Sent"] and
            all(step["Expected"]["BrokerKey"] == losing for step in cancellations), "The captured router did not cancel just the losing follower leg")
    cut = replay["Timeline"].index(cancellations[0])
    replay["Format"] = 5
    replay["Timeline"] = replay["Timeline"][:cut] + [dict(cancellations[0], Type="KeepPair")]
    replay["ObservedNativeOwner"] = owner
    return replay


def verify_retained_exit_pair(timeline, entry, filled_exit, sibling, *, physical=None):
    """Verify that a working local OCO survived the leader's fill until the follower filled."""
    observations = {side: {} for side in ("Leader", "Follower")}
    legs = {filled_exit, sibling}
    orders = legs | {entry}

    def observed_ms(step):
        stamp = re.fullmatch(r"/Date\((\d+)\)/", step["AtUtc"])
        require(stamp is not None, "Missing absolute SDK observation timestamp")
        return int(stamp[1])

    leader_fill = follower_fill = None
    for step in timeline:
        side, key = step["Type"], step.get("Key")
        if side == "Sent" and key in legs and step["Expected"]["Action"] == 2:
            cancelled = step["Expected"].get("BrokerKey") or step.get("Physical")
            if physical is None or not cancelled or cancelled == physical["Follower"][key]:
                require(follower_fill is not None and step["Envelope"] > follower_fill["Envelope"],
                        "The router cancelled a follower OCO leg before the follower exit settled")
        if side not in observations or key not in orders:
            continue
        event = step["Observation"]
        if physical is not None and event["BrokerKey"] != physical[side][key]:
            continue
        if key == filled_exit and event["State"] == 1:
            if side == "Leader" and leader_fill is None:
                for account in observations.values():
                    require(orders <= account.keys(), "Missing working OCO before the leader fill")
                    entered = account[entry]
                    working = [account[leg] for leg in legs]
                    require(entered["Observation"]["State"] == 1 and all(
                        row["Observation"]["State"] == 0 and row["Observation"]["Filled"] == 0 and
                        entered["Envelope"] < row["Envelope"] < step["Envelope"] and
                        observed_ms(entered) <= observed_ms(row) < observed_ms(step) for row in working),
                        "Missing working OCO before the leader fill")
                    first_group, second_group = [row["Observation"]["GroupKey"] for row in working]
                    require(first_group and first_group == second_group, "Working exits are not in one account-local OCO")
                leader_fill = step
            elif side == "Follower" and follower_fill is None:
                require(leader_fill is not None and leader_fill["Envelope"] < step["Envelope"] and
                        observed_ms(leader_fill) < observed_ms(step), "The leader exit must be observed before the follower exit")
                require(observations[side][filled_exit]["Observation"]["State"] == 0,
                        "The mapped follower exit stopped working before it filled")
                follower_fill = step
        observations[side][key] = step
    require(leader_fill is not None and follower_fill is not None, "Missing both matched exit fills")
    return {"leader_fill_envelope": leader_fill["Envelope"], "follower_fill_envelope": follower_fill["Envelope"],
            "gap_ms": observed_ms(follower_fill) - observed_ms(leader_fill)}


def select_retained_bracket(observed, follower):
    """Select the final physical OCO pair and preserve the earlier mapped orders for replay."""
    leader_orders = observed["leader_orders"]
    follower_orders = observed["follower_orders"][follower]
    market, stop, target = "eTM_OC_Market", "eTM_OC_Stop", "eTM_OC_Limit"
    mappings = []
    for key, (leader_ids, follower_ids) in observed["pairs"].items():
        require(len(leader_ids) == len(follower_ids), "Unmatched physical bracket replacements")
        mappings.extend((key, primary, copy) for primary, copy in zip(leader_ids, follower_ids))
    require(len(mappings) >= 3 and len({primary for _, primary, _ in mappings}) == len(mappings) and
            len({copy for _, _, copy in mappings}) == len(mappings), "Ambiguous physical bracket ownership")
    require(all(row["Quantity"] == 1 and row["Category"] in (market, stop, target) and
                (row["State"], row["Filled"]) in (("eTM_OS_Filled", 1), ("eTM_OS_Cancelled", 0))
                for row in leader_orders.values()), "Unexpected terminal bracket order type, size or fill")
    filled = [item for item in mappings if leader_orders[item[1]]["Filled"] == 1]
    entries = [item for item in filled if leader_orders[item[1]]["Category"] == market]
    require(len(filled) == 2 and len(entries) == 1, "Expected one filled market entry and one filled stop or target")
    entry, = entries
    exit_leg, = [item for item in filled if item != entry]
    leader_exit, follower_exit = leader_orders[exit_leg[1]], follower_orders[exit_leg[2]]
    sibling_category = target if leader_exit["Category"] == stop else stop
    siblings = [item for item in mappings if leader_orders[item[1]]["Category"] == sibling_category and
                leader_orders[item[1]]["State"] == "eTM_OS_Cancelled" and leader_exit["Oco"] and follower_exit["Oco"] and
                leader_orders[item[1]]["Oco"] == leader_exit["Oco"] and follower_orders[item[2]]["Oco"] == follower_exit["Oco"]]
    require(len(siblings) == 1, "Expected one cancelled physical sibling in both filled exit OCO groups")
    bracket = [entry, exit_leg, siblings[0]]
    require(len({key for key, _, _ in bracket}) == 3, "Bracket legs need distinct authored keys")
    return [(primary, copy) for _, primary, copy in mappings], bracket


def prepare_retained_exit_pair(directory, signal, first, last, reducer, dotnet):
    observed = verify_signal_orders(directory, signal, first, last)
    case = read(directory / signal / "expected-native-lifecycle.json")
    require(len(observed["trades"]) == 1, "Select the capture of one matched strategy episode")
    trade, = observed["trades"]
    require(len(case["followers"]) == 1 and observed["trades"][trade] == [0, 0],
            "Expected one flat matched strategy episode with one follower")
    pairs, bracket = select_retained_bracket(observed, case["followers"][0])
    keys = [key for key, _, _ in bracket]
    physical = {"Leader": {key: primary for key, primary, _ in bracket},
                "Follower": {key: copy for key, _, copy in bracket}}
    start, end = [read(directory / (stage + ".json")) for stage in (first, last)]
    proof = {"trade": trade, "net": 0, "pairs": pairs, "native_owner": observed["chart_owner"]}
    replay = prepare_order_transitions(case, start, end, proof, reducer, dotnet)
    replay["RetainedExitProof"] = verify_retained_exit_pair(replay["Timeline"], *keys, physical=physical)
    return replay


def prepare_order_transitions(case, ready, captured, proof, reducer, dotnet):
    baseline, initial_hash = router_state(ready)
    final, final_hash = router_state(captured)
    route_key = case["instance"] + "@" + case["profile"] + "|" + case["followers"][0]
    labels = {"AQ QUAL LEADER": "SdkSource", "AQ QUAL FOLLOWER A": "SdkA", "AQ QUAL FOLLOWER B": "SdkB"}
    accounts = (case["primary"], case["followers"][0])
    observed = {}
    for account in accounts:
        for row in physical_rows(captured, labels[account]):
            if row.get("BrokerKey"):
                observed.setdefault(row["BrokerKey"], []).append(row)
    pairs = dict(proof["pairs"])
    route, = [r for r in final["Routes"] if r["Key"] == route_key]
    tick = route["SourceContext"]["Contract"]["Tick"]
    trade_instance, trade_episode = proof["trade"].split("/", 1)

    def trade_instructions(instructions):
        return {row["Key"]: row["Value"] for row in instructions
                if (row["Value"]["Instance"], row["Value"]["Trade"]) == (trade_instance, trade_episode)}

    initial_route = next((r for r in baseline["Routes"] if r["Key"] == route_key), {})
    scoped_native = trade_instructions(initial_route.get("NativeInstructions") or [])
    retired = False
    decode = subprocess.run([str(dotnet), str(reducer), "--captured-transitions",
                             str(Path(captured["router"]) / "capture.snapshot.journal"),
                             str(ready["tail"]), str(captured["tail"])], capture_output=True, text=True, check=True)
    require(not decode.stderr.strip(), "Cannot replay an interval with missing durable ordinals: " + decode.stderr)
    steps, tickets, cursors = [], {}, {}

    def observation(key, value, side, prior):
        physical_id = value[side + "Key"]
        ordinal = value[side + "Sequence"]
        terms = value["LeaderAccepted" if side == "Leader" else "Accepted"]
        filled = value[side + "Filled"]
        state = value[side + "State"]
        require(state in (0, 1, 2), "Unexpected physical state in settled bracket case")
        if (side == "Follower" and physical_id is None and prior and state in (1, 2) and
                value.get("Replacements", 0) > prior.get("Replacements", 0)):
            # The reducer can retire the old order in its final observation.
            # Use the same physical key and its retained terms for that event.
            physical_id = prior["FollowerKey"]
            terms = next((item["Value"] for item in value["FollowerPhysicalTerms"] if item["Key"] == physical_id), None)
            retained = next((item["Value"] for item in value["FollowerFills"] if item["Key"] == physical_id), None)
            require(terms is not None and retained is not None, "Missing accepted terms or fills for retired follower order")
            filled = retained
        require(physical_id in (pairs.keys() if side == "Leader" else pairs.values()), "Physical order outside the verified episode")
        fingerprint, = [p["Value"] for p in value[side + "Fingerprints"] if p["Key"] == physical_id]
        candidates = observed[physical_id]
        for index in range(cursors.get(physical_id, 0), len(candidates)):
            row = candidates[index]
            if row["State"] not in REPLAY_OBSERVATION_STATES[state]:
                continue
            if row["Filled"] != filled or row["Quantity"] != terms["Quantity"]:
                continue
            if (row["Stop"] or 0) != terms["StopTicks"] * tick or (row["Limit"] or 0) != terms["LimitTicks"] * tick:
                continue
            group = next((p["Value"] for p in value[side + "OcoIds"] if p["Key"] == physical_id), "")
            if (row["Oco"] or "") != group or row["Tif"] != "eTM_TIF_" + terms["Tif"]:
                continue
            require(physical_fingerprint(row) == fingerprint, "SDK physical identity differs from the reducer")
            cursors[physical_id] = index
            return {"Type": side, "Key": key, "AtUtc": row["Utc"], "Observation": {
                "Terms": terms, "BrokerKey": physical_id, "GroupKey": group, "PhysicalFingerprint": fingerprint,
                "State": state, "Sequence": ordinal, "AtUtc": row["Utc"], "Filled": row["Filled"],
                "AverageTicks": None if row["Average"] is None else row["Average"] / tick}}
        raise ValueError(f"No independent SDK observation for {key}, {side}, ordinal {ordinal}")

    for line in decode.stdout.splitlines():
        first_step = len(steps)
        envelope, raw = line.split("\t", 1)
        record = json.loads(raw)
        require(record["Version"] in (1, 2), "This parser requires expanded per-route records")
        delta, command = record.get("Route"), record.get("Command")
        if delta and delta["Key"] == route_key:
            frame_at, changes = None, []
            if any(trade["Key"] == proof["trade"] for trade in (delta.get("Trades") or [])):
                retired = False
            for item in delta["Tickets"]:
                key, value = item["Key"], item["Value"]
                if value["Desired"]["Instance"] + "/" + value["Desired"]["Trade"] != proof["trade"]:
                    continue
                retired = False
                require(not value["Correction"], "A corrected trade needs an explicit correction replay")
                prior = tickets.get(key)
                order = value["Desired"]
                if prior and prior["Desired"]["SourceTifPending"] and not order["SourceTifPending"]:
                    steps.append({"Type": "Tif", "Key": key, "Order": order, "AtUtc": value["ChangedUtc"]})
                elif not prior or order != prior["Desired"]:
                    if order["NativeKind"] is None or order["Withdrawn"]:
                        frame_at = value["ChangedUtc"]
                    else:
                        require(proof.get("native_owner"), "Native replay requires independent installed order attribution")
                        final_ticket, = [item["Value"] for item in route["Tickets"] if item["Key"] == key]
                        primary_id, = [item["Key"] for item in final_ticket["LeaderFingerprints"] if item["Key"] in pairs]
                        name, = {row["RawName"] for row in observed[primary_id]}
                        changes.append({"Type": "Native", "Key": key, "Order": order, "AtUtc": value["ChangedUtc"], "NativeName": name})
                for side in ("Leader", "Follower"):
                    if value[side + "Sequence"] > (prior[side + "Sequence"] if prior else 0):
                        changes.append(observation(key, value, side, prior))
                tickets[key] = value
            if proof["trade"] in (record.get("RemovedTrades") or []):
                removed_tickets = set(record.get("RemovedTickets") or [])
                retired = (proof["net"] == 0 and bool(tickets) and tickets.keys() <= removed_tickets and
                           all(not ticket.get("Pending") and all(
                               not ticket.get(side + "Key") or ticket[side + "State"] in (1, 2)
                               for side in ("Leader", "Follower")) for ticket in tickets.values()))
            native = delta.get("NativeInstructions")
            if native is not None:
                updated_native = trade_instructions(native)
                # A complete snapshot can remove an instruction. An untimed removal
                # is only irrelevant to the replay after the recorded trade was archived flat.
                require(frame_at is not None or updated_native == scoped_native or (retired and not updated_native),
                        "Native-only instruction change lacks a recorded decision time in this journal")
                scoped_native = updated_native
            if frame_at is not None:
                steps.append({"Type": "Frame", "Orders": [v["Desired"] for v in tickets.values()
                              if v["Desired"]["NativeKind"] is None and not v["Desired"]["Withdrawn"] and not v["Closed"]],
                              "NativeInstructions": None if native is None else [item["Value"] for item in native], "AtUtc": frame_at})
            steps.extend(changes)
        if command and command["Route"] == route_key:
            require(command["OrderKey"] in tickets and not command["Failure"], "Unknown or failed dispatch in proof")
            key = command["OrderKey"]
            expected_group = None
            if command["Taken"] and command["Order"]["Group"] and command["Action"] == 0:
                source_id = tickets[key]["LeaderKey"]
                require(source_id in cursors, "No verified SDK acknowledgement for the OCO placement")
                expected_group = observed[source_id][cursors[source_id]]["Oco"] or None
            steps.append({"Type": "Sent" if command["Taken"] else "Command", "Key": key,
                          "Expected": command, "Physical": tickets[key]["FollowerKey"], "AtUtc": command["AtUtc"],
                          "SourcePlacementGroup": expected_group})
        for step in steps[first_step:]:
            step["Envelope"] = int(envelope)
    require(steps and steps[-1]["Envelope"] <= captured["tail"], "No scoped lifecycle transitions")
    return {"Format": 2, "Baseline": baseline, "Route": route_key, "Trade": proof["trade"],
            "ExpectedNet": proof["net"], "Timeline": steps, "InitialJournalSHA256": initial_hash, "FinalJournalSHA256": final_hash}


def prepare_manual_limit(directory):
    proof = verify_manual_limit(directory, "cancel-observation")
    working = read(directory / "limit-working.json")
    cancelled = read(directory / "cancel-observation.json")
    state, initial_hash = router_state(working)
    instance = proof["registration"]["instance"]
    route, = [r for r in state["Routes"] if r["Instance"] == instance and not r["Disabled"]]
    ticket, = [row["Value"] for row in route["Tickets"] if row["Value"]["LeaderKey"] ==
               proof["account_evidence"]["SdkSource"]["order"]]
    ready = read(directory / "primary-settled.json")
    empty, ready_hash = router_state(ready)
    ready_route, = [r for r in empty["Routes"] if r["Key"] == route["Key"]]
    require(not ready_route["Tickets"] and not ready_route["Trades"], "Manual replay needs the empty pre-entry route")

    def accepted(label):
        key = proof["account_evidence"][label]["order"]
        row = physical(working, label)[1][key]
        return {"Terms": ticket["Desired"], "BrokerKey": key, "PhysicalFingerprint": physical_fingerprint(row),
                "GroupKey": row["Oco"], "State": 0, "Filled": row["Filled"], "AtUtc": row["Utc"]}

    initial = {"Route": route["Key"], "Leader": accepted("SdkSource"), "Follower": accepted("SdkA")}
    before = physical_rows(working, "SdkSource")
    after = physical_rows(cancelled, "SdkSource")
    steps = []
    tick = route["SourceContext"]["Contract"]["Tick"]
    for index, row in enumerate(after[len(before):], len(before) + 1):
        if row["State"] not in ("eTM_OS_Submitted", "eTM_OS_Cancelled"):
            continue
        require(row["RawName"] == before[-1]["RawName"] and row["Quantity"] == 1 and row["Filled"] == 0 and
                row["Category"] == "eTM_OC_Limit" and row["BrokerSymbol"] == route["SourceContext"]["Contract"]["Symbol"]
                and row["Tif"] == "eTM_TIF_GTC" and row["Stop"] is None and not row["Oco"] and
                row["Action"] == "eTM_OA_Buy" and not row["Manual"], "Unexpected primary observation in manual limit replay")
        ticks = row["Limit"] / tick
        require(ticks == int(ticks), "Off-grid observed price")
        terms = dict(ticket["Desired"], LimitTicks=int(ticks))
        steps.append({"Type": "Leader", "Key": terms["Instance"] + "/" + terms["Trade"] + "/" + terms["Name"],
                      "Envelope": index, "AtUtc": row["Utc"],
                      "Observation": {"Terms": terms, "BrokerKey": row["BrokerKey"], "PhysicalFingerprint": physical_fingerprint(row),
                                      "State": 0 if row["State"] == "eTM_OS_Submitted" else 2, "GroupKey": row["Oco"],
                                      "AtUtc": row["Utc"], "Filled": row["Filled"]}})
    require(len(steps) >= 2, "Missing confirmed edit or cancellation")
    return {"Format": 3, "Baseline": empty, "Steps": [initial], "Timeline": steps, "Route": route["Key"], "Trade": proof["external_trade"],
            "ExpectedNet": 0, "InitialJournalSHA256": ready_hash, "WorkingJournalSHA256": initial_hash, "FinalJournalSHA256": proof["router_sha256"]}


def prepare_stopped_native(directory, reducer, dotnet):
    """Replay the real first working children across a deliberately introduced source-stop boundary."""
    replay = prepare_bracket(directory, reducer, dotnet, "working")
    case = read(directory / "expected-native-lifecycle.json")
    stage = read(directory / "working.json")
    first_child = next(step["Envelope"] for step in replay["Timeline"] if step["Type"] == "Native")
    parent, = [step for step in replay["Timeline"] if step["Type"] == "Leader" and
               step["Envelope"] < first_child and step["Observation"]["Filled"] > 0]
    children = [step["Observation"] for step in replay["Timeline"] if step["Type"] == "Leader" and
                step["Observation"]["Terms"]["NativeKind"] is not None and step["Observation"]["State"] == 0]
    require(len(children) == 2 and {c["Terms"]["NativeKind"] for c in children} == {0, 1},
            "Capture needs the first working stop and target after its tagged entry")
    wanted = {x["BrokerKey"]: x for x in [parent["Observation"], *children]}
    journal = (Path(stage["router"]) / "capture.snapshot.journal").read_bytes().splitlines(keepends=True)
    prefix = [line for line in journal if int(line.split(b"\t", 1)[0]) <= parent["Envelope"]]
    require(prefix and int(prefix[-1].split(b"\t", 1)[0]) == parent["Envelope"], "Parent fill is inside an indivisible journal batch")
    prefix = b"".join(prefix)
    label = {"AQ QUAL LEADER": "SdkSource", "AQ QUAL FOLLOWER B": "SdkB"}[case["primary"]]
    _, physical_orders = physical(stage, label)
    attr = directory / "working.attribution.journal"
    attr_hash = hashlib.sha256(attr.read_bytes()).hexdigest()
    require(attr_hash == read(directory / "working.attribution.manifest.json")["sha256"], "Chart attribution capture changed")
    rows = []
    for event in attribution_records(attr):
        key = f'{event["Profile"]}|{event["Account"]}|{event["LocalOrderId"]}'
        expected = wanted.get(key)
        if expected is None or event["Event"] not in ("added", "changed"):
            continue
        physical_order = physical_orders[key]
        if event["State"] != physical_order["State"]:
            continue
        require(event["OrderId"] == physical_order["McId"] and event["BrokerId"] == physical_order["BrokerId"] and
                event["Generated"] == physical_order["Generated"] and event["Quantity"] == physical_order["Quantity"] and
                all(event[k] == physical_order[k] for k in ("Filled", "Limit", "Stop", "Action", "Category", "Tif", "Oco", "Manual")) and
                event["Fill"] == physical_order["Average"] and physical_fingerprint(physical_order) == expected["PhysicalFingerprint"],
                "Chart activation data and independent account order disagree")
        rows.append({"Physical": physical_order, "Chart": event["NativeChartId"], "Strategy": event["NativeStrategyId"],
                     "Workspace": event["Workspace"], "GeneratedClock": physical_order["Detail"].rsplit("|", 1)[1],
                     "ObservedUtc": event["ObservedUtc"], "Fingerprint": expected["PhysicalFingerprint"]})
        del wanted[key]
    require(not wanted and len({(r["Chart"], r["Strategy"], r["Workspace"]) for r in rows}) == 1,
            "Missing actual parent/child records from the same chart activation")
    return {"Scope": "Recorded paper orders with a simulated source stop after the parent fill",
            "Route": replay["Route"], "Trade": replay["Trade"], "ParentKey": parent["Observation"]["BrokerKey"],
            "Prefix": base64.b64encode(prefix).decode(), "PrefixSha256": hashlib.sha256(prefix).hexdigest(),
            "PrefixTail": parent["Envelope"], "SourceJournalSha256": replay["FinalJournalSHA256"],
            "AttributionSha256": attr_hash, "Rows": rows, "ExpectedNative": children}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--manual-limit", action="store_true", help="Replay a primary manual edit, cancellation and any host reissue")
    mode.add_argument("--combined-reversal", action="store_true", help="Replay the captured physical leader order from the failed paper reversal")
    mode.add_argument("--recovery-choice", choices=("Skip", "Join"), help="Replay a recorded operator choice on its affected route")
    mode.add_argument("--bracket-reducer", type=Path, help="Decode the installed strategy bracket journal with this C# fixture DLL")
    mode.add_argument("--signal-reducer", type=Path, help="Replay a verified shared-account strategy episode with this C# fixture DLL")
    mode.add_argument("--cancelled-exit-pair", nargs=4, metavar=("SIGNAL", "BEFORE", "AFTER", "REDUCER"),
                      help="Replay the recorded OCO dispatches through the cancellation that left follower exposure")
    mode.add_argument("--retained-exit-pair", nargs=4, metavar=("SIGNAL", "BEFORE", "AFTER", "REDUCER"),
                      help="Verify a leader-first OCO fill, retained follower exits and complete settlement")
    mode.add_argument("--stopped-native", type=Path, metavar="REDUCER", help="Prepare the installed SDK fixture's stopped-source replay")
    parser.add_argument("--working", action="store_true", help="Replay through confirmed working OCO legs on both accounts")
    parser.add_argument("--shared-stage", type=Path,
                        help="Reconcile other strategies sharing the follower before replaying the selected bracket")
    parser.add_argument("--dotnet", default="dotnet")
    args = parser.parse_args()
    if args.working and not args.bracket_reducer:
        parser.error("--working requires --bracket-reducer")
    if args.shared_stage and not (args.bracket_reducer or args.signal_reducer):
        parser.error("--shared-stage requires --bracket-reducer or --signal-reducer")
    if args.signal_reducer and not args.shared_stage:
        parser.error("--signal-reducer requires --shared-stage")
    if args.combined_reversal:
        replay = prepare_combined_reversal(args.directory)
    elif args.manual_limit:
        replay = prepare_manual_limit(args.directory)
    elif args.recovery_choice:
        replay = prepare_choice(args.directory, args.recovery_choice)
    elif args.stopped_native:
        replay = prepare_stopped_native(args.directory, args.stopped_native, args.dotnet)
    elif args.cancelled_exit_pair:
        signal, first, last, reducer = args.cancelled_exit_pair
        replay = prepare_cancelled_exit_pair(args.directory, signal, first, last, Path(reducer), args.dotnet)
    elif args.retained_exit_pair:
        signal, first, last, reducer = args.retained_exit_pair
        replay = prepare_retained_exit_pair(args.directory, signal, first, last, Path(reducer), args.dotnet)
    elif args.signal_reducer:
        replay = prepare_signal(args.directory, args.signal_reducer, args.dotnet, args.shared_stage)
    elif args.bracket_reducer:
        phase = "working" if args.working else "exited"
        replay = prepare_bracket(args.directory, args.bracket_reducer, args.dotnet, phase, args.shared_stage)
    else:
        replay = prepare(args.directory)
    with args.output.open("x") as output:
        json.dump(replay, output, indent=2)
        output.write("\n")
    print(args.output)


if __name__ == "__main__":
    main()
