"""Compare a picker-exported route against an independently captured journal snapshot."""

import argparse
import hashlib
import json
from pathlib import Path
import re


def canonical(value):
    # Windows PowerShell normalizes the optional display offset of .NET JSON
    # dates when the inspector result passes through ConvertFrom-Json.
    if isinstance(value, str):
        return re.sub(r"^/Date\((-?\d+)[+-]\d{4}\)/$", r"/Date(\1)/", value)
    if isinstance(value, dict):
        return {key: canonical(item) for key, item in value.items()}
    if isinstance(value, list):
        items = [canonical(item) for item in value]
        if items and all(isinstance(item, dict) and set(item) == {"Key", "Value"} for item in items):
            if len({item["Key"] for item in items}) != len(items):
                raise ValueError("Duplicate mapping key")
            items.sort(key=lambda item: item["Key"])
        return items
    return value


def verify(export, capture, route_key):
    reference = json.loads((capture / "audit.json").read_text())["Audit"]
    if hashlib.sha256((capture / "capture.snapshot.journal").read_bytes()).hexdigest() != reference["SourceSha256"]:
        raise ValueError("Journal capture checksum mismatch")
    state = reference["State"]
    expected, = [r for r in state["Routes"] if r["Key"] == route_key]
    active = {}
    restored = None
    with export.open(encoding="utf-8-sig") as source:
        header = json.loads(next(source))
        end = state["TailSequence"]
        if header["Format"] != "AlphaQuest.RouteAudit.v1" or header["Route"] != route_key or header["DurableThrough"] != end:
            raise ValueError("Audit and capture must describe the same route and durable boundary")
        previous = header["FirstRetainedSequence"] - 1
        count = 0
        for line in source:
            event = json.loads(line)
            sequence = event["Sequence"]
            if not previous < sequence <= end:
                raise ValueError("Route audit sequence is out of order")
            previous = sequence
            count += 1
            route = event["Route"]
            if route:
                if route["Key"] != route_key:
                    raise ValueError("Foreign strategy or follower in route export")
                if event["Delta"] and restored:
                    for field, removed in (("Tickets", "RemovedTickets"), ("Trades", "RemovedTrades")):
                        rows = {item["Key"]: item for item in restored[field]}
                        rows.update((item["Key"], item) for item in route[field])
                        for key in event[removed] or []:
                            rows.pop(key, None)
                        route[field] = list(rows.values())
                    if route["NativeInstructions"] is None:
                        route["NativeInstructions"] = restored["NativeInstructions"]
                if route["NativeInstructions"] is None:
                    route["NativeInstructions"] = []
                restored = route
            command = event["Command"]
            if command:
                if command["Route"] != route_key:
                    raise ValueError("Foreign command in route export")
                active[command["Id"]] = command
            if event["CompletedCommand"]:
                active.pop(event["CompletedCommand"], None)
    expected_commands = {item["Id"]: item for item in state["Commands"] if item["Route"] == route_key}
    if canonical(restored) != canonical(expected) or canonical(active) != canonical(expected_commands):
        raise ValueError("Replayed route differs from the independent snapshot")
    return {"route": route_key, "tail": end, "records": count, "tickets": len(expected["Tickets"]),
            "trades": len(expected["Trades"]), "pending_commands": len(active),
            "export_sha256": hashlib.sha256(export.read_bytes()).hexdigest(), "journal_sha256": reference["SourceSha256"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path)
    parser.add_argument("capture", type=Path)
    parser.add_argument("route")
    args = parser.parse_args()
    print(json.dumps(verify(args.export, args.capture, args.route), indent=2))
