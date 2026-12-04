"""Verify and export a read-only attribution journal; never accepts router state journals."""

import argparse
import base64
import hashlib
import hmac
import json
import os
from pathlib import Path
import tempfile


def records(path):
    if path.stat().st_size > 64 * 1024 * 1024:
        raise ValueError("Diagnostic capture exceeds its 64 MiB bound")
    previous = 0
    total = 0
    with path.open("rb") as source:
        while line := source.readline(1024 * 1024 + 1):
            total += len(line)
            if total > 64 * 1024 * 1024:
                raise ValueError("Diagnostic capture exceeds its 64 MiB bound")
            if len(line) > 1024 * 1024 or not line.endswith(b"\n"):
                raise ValueError("Oversized or unfinished capture record")
            fields = line.rstrip(b"\r\n").split(b"\t")
            if len(fields) != 3:
                raise ValueError("Invalid diagnostic journal envelope")
            sequence = int(fields[0])
            if sequence != previous + 1:
                raise ValueError("Diagnostic capture sequence is incomplete")
            checksum = base64.b64decode(fields[2], validate=True)
            if not hmac.compare_digest(checksum, hashlib.sha256(b"\t".join(fields[:2])).digest()):
                raise ValueError("Diagnostic capture checksum does not match")
            row = json.loads(base64.b64decode(fields[1], validate=True).decode("utf-8"))
            if not isinstance(row, dict) or row.get("Schema") != 1 or not {
                "Profile", "Account", "Event", "OrderId", "ObservedUtc"
            }.issubset(row):
                raise ValueError("Expected attribution capture JSON, not a router state journal")
            previous = sequence
            yield row
    if previous == 0:
        raise ValueError("Capture has no records")


def export(source, output):
    output.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    profiles, accounts, events = set(), set(), set()
    baseline = None
    complete_baselines = []
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=output.parent,
                                         prefix=".attribution-", delete=False) as destination:
            temporary = Path(destination.name)
            for row in records(source):
                destination.write(json.dumps(row, separators=(",", ":")) + "\n")
                count += 1
                profiles.add(row["Profile"])
                accounts.add(row["Account"])
                events.add(row["Event"])
                if row["Event"] == "baseline_begin":
                    if baseline is not None or not row.get("Baseline") or not row.get("CoverageIncomplete"):
                        raise ValueError("Invalid or nested attribution baseline")
                    baseline = (row["Baseline"], row["Profile"], row["Account"])
                elif row["Event"] == "baseline_end":
                    if baseline != (row.get("Baseline"), row["Profile"], row["Account"]) or row.get("CoverageIncomplete"):
                        raise ValueError("Attribution baseline end has no matching complete start")
                    complete_baselines.append(baseline[0])
                    baseline = None
                elif row["Event"] == "baseline_snapshot" and baseline != (row.get("Baseline"), row["Profile"], row["Account"]):
                    raise ValueError("Attribution baseline snapshot has no matching start")
            if baseline is not None:
                raise ValueError("Attribution baseline is unfinished; capture a later complete prefix")
        # Preserve prior exports and publish only after every record validates.
        os.link(temporary, output)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return {"records": count, "profiles": sorted(profiles), "accounts": sorted(accounts),
            "events": sorted(events), "host_attribution_qualified": False,
            "complete_collection_baselines": complete_baselines,
            "note": "SDK observations require controlled actor and lifecycle checks before qualification."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(export(args.source, args.output), indent=2))


if __name__ == "__main__":
    main()
