"""Read-only MultiCharts desktop evidence. Keep trace identities local to a process."""
import hashlib
import os
import re
from collections import defaultdict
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


class ControllerSession(Record):
    controller: Text
    contract: Text
    minutes: int
    start: Observation
    last: Observation
    stop: Observation | None = None
    book: int | None = None
    order_id: int | None = None
    accepted: Observation | None = None


class DesktopHistory(Record):
    changes: list[ContractChange] = Field(default_factory=list, max_length=10000)
    warnings: list[str] = Field(default_factory=list)
    sessions: list[ControllerSession] = Field(default_factory=list, max_length=10000)


HEADER = re.compile(r"^\w\w-[\dA-Fa-f]+-(\d{2}\.\d{2}\.\d{4}/\d\d:\d\d:\d\d\.\d{3})\s+")
CHANGE = re.compile(r"CProfile::_flush_new_state old=Sym=([^;]+); Acc=([^;]+); "
                    r"new=Sym=([^;]+); Acc=([^;]+); this=(0x[\da-fA-F]+)")
START = re.compile(r'\s\d+;(\d+);\{\{"([^"]+)";"[^"]+"\};"(\d+) Minutes?"\};')
END = re.compile(r"\[id=(\d+)\] (?:CActionManager::Stop\(true\)|UnInitialize ATOrderController)")
ACCEPT = re.compile(r"\[id=(\d+)\] ON ORDER ACCEPTED .*?\bB_ID=(\d+)\b")
PULSE = re.compile(r"\s(\d+);\d+;")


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


def controller_sessions(path, capture, books, orders, zone):
    """Join only inside a single controller lifetime. MC reuses IDs on restart."""
    active, links = {}, defaultdict(dict)

    def finish(controller, stop=None):
        session = active.pop(controller)
        session.stop = stop
        candidates = links.pop(controller, {})
        if len(candidates) == 1 and None not in candidates:
            session.book, (session.order_id, session.accepted) = next(iter(candidates.items()))
        return session

    for n, line in trace_lines(path):
        if line.startswith("AZ-"):
            pulse = PULSE.search(line)
            if pulse and pulse[1] in active:
                session = active[pulse[1]]
                point = Observation(**observation(path, n, line, zone))
                if session.last.at < point.at < capture.end:
                    session.last = point
        elif line.startswith("A0-") and (start := START.search(line)):
            point = Observation(**observation(path, n, line, zone))
            if start[1] in active:
                yield finish(start[1])
            if point.at < capture.end:
                active[start[1]] = ControllerSession(controller=start[1], contract=start[2],
                    minutes=int(start[3]), start=point, last=point)
        elif (end := END.search(line)) and end[1] in active:
            point = Observation(**observation(path, n, line, zone))
            yield finish(end[1], point if point.at < capture.end else None)
        elif (accept := ACCEPT.search(line)) and accept[1] in active and accept[2] in orders:
            session = active[accept[1]]
            point = Observation(**observation(path, n, line, zone))
            if not session.start.at <= point.at < capture.end:
                continue
            if point.at > session.last.at:
                session.last = point
            for order in orders[accept[2]]:
                if order.symbol != session.contract or abs((order.generated - point.at).total_seconds()) > 5:
                    continue
                matches = [i for i, b in enumerate(books)
                           if b.chart.minutes == session.minutes and order.account
                           and (b.chart.profile, b.chart.account, b.chart.workspace, b.chart.strategy)
                           == (order.profile, order.account, order.workspace, order.strategy)
                           and (not b.chart.effective or b.chart.provisional_before_effective
                                or order.generated >= b.chart.effective)
                           and (not b.chart.until or order.generated < b.chart.until)
                           and (not order.bindings or any(x.role == "leader" and
                                x.instance == (b.chart.inputs.get("MultiAccountInstanceId") or x.instance)
                                for x in order.bindings))]
                if not matches:
                    links[accept[1]][None] = None
                for i in matches:
                    links[accept[1]].setdefault(i, (order.id, point))
    for controller in list(active):
        yield finish(controller)


def desktop_history(capture, books, root=None, zone=None):
    history = DesktopHistory()
    scopes = {(b.chart.profile, b.chart.account) for b in books}
    orders = defaultdict(list)
    for order in capture.rows:
        if not order.manual:
            orders[str(order.id)].append(order)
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
        for path in sorted(root.glob("*/Logs/TradingServer/ATOrderController_*_Trace.txt")):
            try:
                for session in controller_sessions(path, capture, books, orders, zone):
                    if (session.stop or session.last).at < capture.start:
                        continue
                    if len(history.sessions) >= 10000:
                        raise ValueError("Too many sessions")
                    history.sessions.append(session)
            except (OSError, ValueError, OverflowError):
                history.warnings.append(f"Automation history incomplete in {path.name}")
    except OSError:
        history.warnings.append("MultiCharts desktop trace directory unavailable.")
    history.changes.sort(key=lambda change: change.at)
    history.sessions.sort(key=lambda session: session.start.at)
    if not any(s.book is not None for s in history.sessions):
        history.warnings.append("No retained automation session could be linked to a chart by order ID.")
    return history


def automation(history, book, start, end):
    """Require the whole possible execution interval for an intrabar trigger."""
    linked = [(j, s) for j, s in enumerate(history.sessions) if s.book == book]
    overlapping = [(j, s) for j, s in linked
                   if s.start.at <= end and (s.stop or s.last).at >= start]
    if len(overlapping) == 1:
        j, session = overlapping[0]
        if session.start.at <= start and session.last.at >= end and (not session.stop or end < session.stop.at):
            return dict(state="Active", session=j, contract=session.contract)
    if not overlapping:
        for (j, before), (k, after) in zip(linked, linked[1:]):
            if (before.stop and before.stop.at <= start <= end < after.start.at
                    and before.controller == after.controller and before.start.file == after.start.file
                    and not any(s.controller == before.controller and s.start.file == before.start.file
                                for s in history.sessions[j+1:k])):
                return dict(state="Inactive", session=j, resumed=k)
    return dict(state="Unknown")
