"""Reopen a saved paper journal and compare the complete state with the original Windows inspector."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

from verify_multicharts_route_audit import canonical


def inspect(build, journal, dotnet, *args):
    inspector = build / "InspectRouter.exe"
    inspector_sha = hashlib.sha256(inspector.read_bytes()).hexdigest()
    if inspector_sha != json.loads((build / "results.json").read_bytes())["artifact_sha256"][inspector.name]:
        raise ValueError("Inspector differs from the selected build")
    # The installed host renders its date-only contract expiry in Chicago time.
    # Keep the original calendar day and the exact instant of every UTC event.
    result = json.loads(subprocess.check_output(
        [dotnet, "exec", "--runtimeconfig", build / "MirroringCheck/Check.runtimeconfig.json", inspector, journal, *args],
        env=dict(os.environ, TZ="America/Chicago"), timeout=60,
    ))
    return result, inspector_sha


def connection_changes(build, start, end, dotnet="dotnet"):
    changes, _ = inspect(build, end / "capture.snapshot.journal", dotnet, "--connections-since", start / "capture.snapshot.journal")
    for label, folder in (("StartSha256", start), ("EndSha256", end)):
        if changes[label] != json.loads((folder / "audit.json").read_bytes())["Audit"]["SourceSha256"]:
            raise ValueError("Connection interval differs from the original Windows audits")
    return changes


def verify(build, capture, dotnet="dotnet"):
    journal = capture / "capture.snapshot.journal"
    original = json.loads((capture / "audit.json").read_bytes())["Audit"]
    journal_sha = hashlib.sha256(journal.read_bytes()).hexdigest()
    if journal_sha != original["SourceSha256"]:
        raise ValueError("Original Windows audit identifies a different journal")
    recovered, inspector_sha = inspect(build, journal, dotnet)
    if canonical(original) != canonical(recovered):
        raise ValueError("Recovered router state differs from the original Windows audit")
    state = recovered["State"]
    return {"journal_sha256": journal_sha, "inspector_sha256": inspector_sha, "tail": state["TailSequence"],
            "routes": len(state["Routes"]), "commands": len(state["Commands"])}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("capture", type=Path)
    parser.add_argument("--dotnet", default="dotnet")
    args = parser.parse_args()
    print(json.dumps(verify(args.build, args.capture, args.dotnet), indent=2))
