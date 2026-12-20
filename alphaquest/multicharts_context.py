"""Read-only MultiCharts desktop evidence. Keep trace identities local to a process."""
import hashlib
import os
import re
from datetime import datetime, timezone
from pathlib import Path

from pydantic import AwareDatetime, Field

from .multicharts_audit import Record, Text


class Observation(Record):
    at: AwareDatetime
    file: Text
    line: int = Field(gt=0)
    sha256: str = Field(pattern="^[0-9a-f]{64}$")


class ContractChange(Observation):
    profile: Text
    account: Text
    previous: Text
    contract: Text
    object_id: Text


class DesktopHistory(Record):
    changes: list[ContractChange] = Field(default_factory=list, max_length=10000)
    warnings: list[str] = Field(default_factory=list)


HEADER = re.compile(r"^\w\w-[\dA-Fa-f]+-(\d{2}\.\d{2}\.\d{4}/\d\d:\d\d:\d\d\.\d{3})\s+")
CHANGE = re.compile(r"CProfile::_flush_new_state old=Sym=([^;]+); Acc=([^;]+); "
                    r"new=Sym=([^;]+); Acc=([^;]+); this=(0x[\da-fA-F]+)")


def observation(path, number, line, zone):
    # These logs use the VPS wall clock, independent of chart/exchange time.
    # With zone=None astimezone uses the host's historical local offset.
    match = HEADER.match(line)
    if not match:
        raise ValueError("Unknown trace clock")
    wall = datetime.strptime(match[1], "%d.%m.%Y/%H:%M:%S.%f")
    local = wall.replace(tzinfo=zone)
    at = local.astimezone(timezone.utc)
    if (local.replace(fold=1).astimezone(timezone.utc) != at
            or at.astimezone(zone).replace(tzinfo=None) != wall):
        raise ValueError("Unresolved local clock")
    return dict(at=at, file=path.name, line=number,
                sha256=hashlib.sha256(line.rstrip("\r\n").encode("utf-8")).hexdigest())


def trace_lines(path):
    with path.open("rb") as stream:
        bom = stream.read(2)
    encoding = "utf-16" if bom in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"
    with path.open(encoding=encoding, errors="replace") as stream:
        yield from enumerate(stream, 1)


def read_changes(path, capture, scopes, history, zone):
    for n, line in trace_lines(path):
        if "_flush_new_state" not in line:
            continue
        change = CHANGE.search(line)
        if not change or change[2] != change[4]:
            continue
        for profile, account in scopes:
            if account != change[2] or not profile:
                continue
            # MC concatenates the symbol, data feed, root and exchange.
            old, new = (change[j].partition(profile) for j in (1, 3))
            if not (old[1] and new[1] and old[2] and new[2] and old[0] != new[0]
                    and all(re.fullmatch(r"[A-Z0-9.@_-]{1,64}", v[0]) for v in (old, new))):
                continue
            point = observation(path, n, line, zone)
            if capture.start <= point["at"] < capture.end:
                if len(history.changes) >= 10000:
                    raise ValueError("Too many contract changes")
                history.changes.append(ContractChange(**point, profile=profile, account=account,
                    previous=old[0], contract=new[0], object_id=change[5]))


def desktop_history(capture, books, root=None, zone=None):
    history = DesktopHistory()
    scopes = {(b.chart.profile, b.chart.account) for b in books}
    if root is None:
        if not os.environ.get("LOCALAPPDATA"):
            return DesktopHistory(warnings=["MultiCharts desktop traces unavailable."])
        root = Path(os.environ["LOCALAPPDATA"]) / "TS Support/MultiCharts .NET64"
    try:
        for path in sorted(root.glob("*/Logs/MultiCharts64/ATCenterProxy_*_Trace.txt")):
            try:
                read_changes(path, capture, scopes, history, zone)
            except (OSError, ValueError, OverflowError):
                history.warnings.append(f"Contract history incomplete in {path.name}")
    except OSError:
        history.warnings.append("MultiCharts desktop trace directory unavailable.")
    history.changes.sort(key=lambda change: change.at)
    return history
