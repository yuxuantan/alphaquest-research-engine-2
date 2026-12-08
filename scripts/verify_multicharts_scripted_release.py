"""Reproduce the revised scripted-paper cases from authenticated account captures.

This reader sends no orders and does not connect to MultiCharts. Physical paper
observations retain their measured runtime identity; these checks do not relabel
them as executions by a later build.
"""

import argparse
from datetime import datetime
import json
from pathlib import Path

from verify_multicharts_mirror_scenario import (
    physical, physical_fingerprint, physical_rows, read, require, router_state, verify_observed_bracket,
    verify_targets_after_both_brackets, verified_partial_fills,
)

LABELS = ("SdkSource", "SdkA", "SdkB")
TERMINAL = {"eTM_OS_Filled", "eTM_OS_Cancelled", "eTM_OS_Rejected"}
DESTINATION = "AQ Mirror Qualification|AQ QUAL FOLLOWER A"


def stage(directory, name, nets):
    capture = read(directory / (name + ".json"))
    state, checksum = router_state(capture)
    require(not state["Commands"], "The captured boundary has unresolved commands")
    inventories = {label: physical(capture, label) for label in LABELS}
    require(tuple(inventories[label][0] for label in LABELS) == tuple(nets),
            "Physical account quantities differ from the declared scenario")
    return capture, state, checksum, inventories


def route(state, pin, expected, *, healthy=True):
    rows = [r for r in state["Routes"] if r["Instance"] == pin and not r["Disabled"] and r["Destination"] == DESTINATION]
    require(len(rows) == 1, "The strategy must have one declared follower route")
    row, = rows
    if healthy:
        require(not row["Paused"] and not row["Disconnected"], "The tested route is isolated")
    active = [x["Value"] for x in row["Trades"] if not x["Value"]["Terminal"]]
    require((sum(t["LeaderNet"] for t in active), sum(t["FollowerNet"] for t in active)) == tuple(expected),
            "Strategy quantities do not reconcile with their own ledger")
    require(all(not t["External"] and not t["Detached"] for t in active), "Unattributed exposure cannot satisfy the scenario")
    return row


def source_pins(directory):
    sources = read(directory / "manifest.json")["sources"]
    return tuple(sources["RevisedSourceDec04" + side]["instance"] for side in ("A", "B"))


def working(inventory):
    return {key: value for key, value in inventory.items() if value["State"] not in TERMINAL}


def bracket(directory):
    baseline = read(directory / "scripted-enabled.json")
    first = read(directory / "named-brackets-working.json")
    last = read(directory / "named-target-filled.json")
    pin, _ = source_pins(directory)
    result = {}
    for label in LABELS:
        prior = physical(baseline, label)[1]
        net, final = physical(last, label)
        orders = {key: row for key, row in final.items() if key not in prior}
        entries = [key for key, row in orders.items() if row["Category"] == "eTM_OC_Market"]
        require(len(entries) == 1 and len(orders) == 3 and net == 0, "Expected one four-contract entry and two priced exits")
        entry, = entries
        require(orders[entry]["Quantity"] == orders[entry]["Filled"] == 4, "Entry quantity differs")
        targets = [key for key, row in orders.items() if row["Category"] == "eTM_OC_Limit"]
        stops = [key for key, row in orders.items() if row["Category"] == "eTM_OC_Stop"]
        require(len(targets) == len(stops) == 1, "Expected one limit target and stop")
        target, stop = targets[0], stops[0]
        require(orders[target]["State"] == "eTM_OS_Filled" and orders[target]["Quantity"] == orders[target]["Filled"] == 4,
                "Target did not fill the entire position")
        require(orders[stop]["State"] == "eTM_OS_Cancelled" and orders[stop]["Filled"] == 0 and 0 <= orders[stop]["Quantity"] <= 4,
                "Unused stop did not settle without a fill")
        initial_net, initial = physical(first, label)
        initial = {key: row for key, row in initial.items() if key not in prior}
        require(initial_net == 4 and set(initial) == set(orders), "Working bracket belongs to another entry")
        require(initial[stop]["Stop"] == 26000 and initial[target]["Limit"] == 28000 and
                all(initial[key]["State"] == "eTM_OS_Submitted" and initial[key]["Quantity"] == 4 and initial[key]["Filled"] == 0
                    for key in (stop, target)), "Both declared exits were not working")
        result[label] = verify_observed_bracket(baseline, last, label, orders, entry, target, quantity=4)
        result[label]["partial_fills"] = verified_partial_fills(physical_rows(baseline, label), physical_rows(last, label), orders)
    for capture, amount in ((first, 4), (last, 0)):
        state, _ = router_state(capture)
        require(not state["Commands"], "Bracket has unresolved commands")
        rows = [r for r in state["Routes"] if r["Instance"] == pin and not r["Disabled"]]
        require(len(rows) == 2 and all(not r["Paused"] and not r["Disconnected"] for r in rows), "Both follower routes must remain healthy")
        require(all(t["Value"]["LeaderNet"] == t["Value"]["FollowerNet"] == amount
                    for r in rows for t in r["Trades"] if not t["Value"]["Terminal"]), "Bracket ledger did not settle")
    result["cross_account_working_overlap_ms"] = verify_targets_after_both_brackets(result)
    return result


def overlap(directory):
    pins = source_pins(directory)
    observations = []
    for name, nets, ledgers in (
        ("a-long-four", (4, 4, 0), ((4, 4), (0, 0))),
        ("a-four-b-short-two", (4, 2, -2), ((4, 4), (-2, -2))),
        ("a-flat-b-short-two", (0, -2, -2), ((0, 0), (-2, -2))),
        ("both-strategies-flat", (0, 0, 0), ((0, 0), (0, 0))),
    ):
        _, state, checksum, _ = stage(directory, name, nets)
        for pin, ledger in zip(pins, ledgers):
            route(state, pin, ledger)
        observations.append(dict(stage=name, account_nets=nets, strategy_nets=ledgers, journal_sha256=checksum))
    return {"scope": "Independent unequal opposing paper strategies on one follower", "observations": observations}


def reversal(directory):
    pin, _ = source_pins(directory)
    entered, state, _, before = stage(directory, "native-long-one", (1, 1, 0))
    route(state, pin, (1, 1))
    _, state, _, after = stage(directory, "native-reversed-short-two", (-2, -2, 0))
    row = route(state, pin, (-2, -2))
    prices, flows = {}, {}
    for label in ("SdkSource", "SdkA"):
        new = {key: value for key, value in after[label][1].items() if key not in before[label][1]}
        markets = [v for v in new.values() if v["Category"] == "eTM_OC_Market"]
        require(len(markets) == (1 if label == "SdkSource" else 2) and sum(v["Filled"] for v in markets) == 3 and
                all(v["State"] == "eTM_OS_Filled" and v["Action"] in ("eTM_OA_Sell", "eTM_OA_SellShort") for v in markets),
                "The reversal must close one contract and open two short")
        exits = working(after[label][1])
        require(len(exits) == 2 and all(v["Quantity"] == 2 and v["Filled"] == 0 and v["State"] == "eTM_OS_Submitted" and
                v["Action"] in ("eTM_OA_Buy", "eTM_OA_BuyToCover") for v in exits.values()), "Native exits do not protect the new episode")
        stops = [v for v in exits.values() if v["Category"] == "eTM_OC_Stop"]
        targets = [v for v in exits.values() if v["Category"] == "eTM_OC_Limit"]
        require(len(stops) == len(targets) == 1, "Expected native stop and target")
        stop, target = stops[0], targets[0]
        require(stop["Stop"] - target["Limit"] == 2000 and stop["Oco"] == target["Oco"] and stop["Oco"], "Native prices or OCO differ")
        prices[label] = (stop["Stop"], target["Limit"])
        flows[label] = dict(market_order_count=len(markets), filled_contracts=3, working_exits=list(exits))
    require(prices["SdkSource"] == prices["SdkA"], "Follower native prices differ from the leader")
    active, = [x["Value"] for x in row["Trades"] if not x["Value"]["Terminal"]]
    native = [x["Value"] for x in row["Tickets"] if x["Value"]["Desired"]["NativeKind"] is not None and not x["Value"]["Closed"]]
    require(len(native) == 2 and all(x["Desired"]["Trade"] == active["Key"].split("/")[-1] for x in native), "Native exits belong to another episode")
    _, state, _, inventories = stage(directory, "native-reversal-flat", (0, 0, 0))
    route(state, pin, (0, 0))
    require(all(not working(v[1]) for v in inventories.values()), "Reversal cleanup left working orders")
    return dict(prices=prices, flows=flows, final_account_nets=[0, 0, 0])


def transfer(directory):
    old_pin, new_pin = source_pins(directory)
    first = read(directory / "source-A-disabled-before-new-owner.json")
    last = read(directory / "source-A-disabled-after-cancellation.json")
    require((first["inventory"], first["last_sha256"]) == (last["inventory"], last["last_sha256"]), "Stopped source callbacks continued")
    start, end = [datetime.fromisoformat(v["utc"].replace("Z", "+00:00")) for v in (first, last)]
    require((end-start).total_seconds() >= 60 and first["last_file"].startswith("RevisedSourceDec04A-") and
            old_pin in first["last_line"] and "Source inactive" in first["last_line"], "Source inactivity witness is insufficient")
    leader = "AQ Mirror Qualification|AQ QUAL LEADER|383"
    follower = "AQ Mirror Qualification|AQ QUAL FOLLOWER A|384"
    original = stage(directory, "archive-fixed-working-limit-pair", (0, 0, 0))[3]
    for label, key in (("SdkSource", leader), ("SdkA", follower)):
        order = original[label][1][key]
        require(order["Category"] == "eTM_OC_Limit" and order["Quantity"] == 1 and order["Filled"] == 0 and
                order["Limit"] == 26000 and order["State"] == "eTM_OS_Submitted", "Retained order differs")
    terms = ("Category", "Quantity", "Filled", "Limit", "Stop", "Oco", "Tif", "Expiry", "RawName")
    for name, nets in (("new-owner-long-one", (0, 1, 1)), ("new-owner-roundtrip-flat", (0, 0, 0))):
        _, state, _, inventories = stage(directory, name, nets)
        route(state, new_pin, (nets[2], nets[1]))
        for label, key in (("SdkSource", leader), ("SdkA", follower)):
            require(working(inventories[label][1]).keys() == {key} and
                    physical_fingerprint(inventories[label][1][key]) == physical_fingerprint(original[label][1][key]) and
                    all(inventories[label][1][key].get(k) == original[label][1][key].get(k) for k in terms), "Handoff changed a retained order")
    _, state, _, inventories = stage(directory, "new-owner-follower-cancelled", (0, 0, 0))
    old, = [r for r in state["Routes"] if r["Instance"] == old_pin and r["Destination"] == DESTINATION and not r["Disabled"]]
    ticket, = [x["Value"] for x in old["Tickets"] if x["Value"]["FollowerKey"] == follower]
    require(ticket["FollowerState"] == 2 and inventories["SdkA"][1][follower]["State"] == "eTM_OS_Cancelled" and
            set(working(inventories["SdkSource"][1])) == {leader}, "New observer did not reconcile the exact follower cancellation")
    _, _, _, inventories = stage(directory, "new-owner-all-flat-no-orders", (0, 0, 0))
    require(all(not working(v[1]) for v in inventories.values()), "Observer transfer cleanup left working orders")
    return dict(source_callbacks_sha256=first["last_sha256"], before_utc=first["utc"], after_utc=last["utc"],
                retained_leader=leader, retained_follower=follower, final_account_nets=[0, 0, 0])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("case", choices=("bracket", "overlap", "reversal", "transfer"))
    args = parser.parse_args()
    print(json.dumps(globals()[args.case](args.directory), indent=2))
