"""Verify retained follower observation from immutable paper-account captures."""

import argparse
import json
from pathlib import Path

from verify_multicharts_mirror_scenario import physical, read, require, router_state


def verify(directory):
    stages = {name: read(directory / (name + ".json"))
              for name in ("baseline", "working", "sources_disabled", "cancelled")}
    snapshots = {}
    for name, stage in stages.items():
        state, _ = router_state(stage)
        require(not state["Commands"], "Unresolved router command")
        snapshots[name] = state
        for label in ("SdkSource", "SdkA", "SdkB"):
            net, _ = physical(stage, label)
            require(net == 0, "Unexpected account exposure")
    additions = {}
    for label in ("SdkSource", "SdkA", "SdkB"):
        before = physical(stages["baseline"], label)[1]
        after = physical(stages["working"], label)[1]
        additions[label] = [row for key, row in after.items() if key not in before]
        require(len(additions[label]) == (0 if label == "SdkB" else 1), "Unexpected new physical order")
    leader = additions["SdkSource"][0]
    follower = additions["SdkA"][0]
    for order in (leader, follower):
        require(order["BrokerSymbol"] == "MNQZ6" and order["Category"] == "eTM_OC_Stop", "Working order is on another contract or has a different type")
        require(order["Quantity"] == 1 and order["Filled"] == 0 and order["Stop"] == 30000, "Unexpected stop size, fill or price")
        require(order["Action"] == "eTM_OA_Buy" and order["State"] == "eTM_OS_Submitted", "Stop is on another side or is not working")
    ticket_key = None
    route_key = None
    for route in snapshots["working"]["Routes"]:
        for item in route["Tickets"]:
            ticket = item["Value"]
            if ticket["LeaderKey"] == leader["BrokerKey"] and ticket["FollowerKey"] == follower["BrokerKey"]:
                require(not route["Paused"] and not route["Disconnected"], "Working route was unavailable")
                require(ticket["FollowerState"] == 0, "Mapped follower stop was not working")
                ticket_key, route_key = item["Key"], route["Key"]
    require(ticket_key, "Physical pair has no logical attribution")
    for name, expected in (("sources_disabled", 0), ("cancelled", 2)):
        route = next(value for value in snapshots[name]["Routes"] if value["Key"] == route_key)
        ticket = next(item["Value"] for item in route["Tickets"] if item["Key"] == ticket_key)
        require(route["Paused"] and not route["Disconnected"], "Isolated route lost observation coverage")
        require(ticket["FollowerState"] == expected, "Router missed the physical follower transition")
        orders = physical(stages[name], "SdkA")[1]
        expected_state = "eTM_OS_Submitted" if expected == 0 else "eTM_OS_Cancelled"
        require(orders[follower["BrokerKey"]]["State"] == expected_state, "SDK order state differs from the retained order")
    require(snapshots["cancelled"]["TailSequence"] > snapshots["sources_disabled"]["TailSequence"], "Missing durable transition after source suspension")
    for label in ("SdkSource", "SdkA", "SdkB"):
        _, orders = physical(stages["cancelled"], label)
        require(all(row["State"] in ("eTM_OS_Filled", "eTM_OS_Cancelled", "eTM_OS_Rejected") for row in orders.values()), "Resting paper order after cancellation")
        require(len(orders) == len(physical(stages["working"], label)[1]), "Unexpected order during source suspension")
    return {"status": "passed", "scope": "Retained follower cancellation observation; source callbacks disabled separately in guarded UI evidence",
            "leader": leader["BrokerKey"], "follower": follower["BrokerKey"], "logical_order": ticket_key,
            "tail_before": snapshots["sources_disabled"]["TailSequence"], "tail_after": snapshots["cancelled"]["TailSequence"],
            "limitations": ["No late-fill, crash or source-pump owner-transfer claim", "No new orders after source suspension; all paper accounts flat"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.directory), indent=2))


if __name__ == "__main__":
    main()
