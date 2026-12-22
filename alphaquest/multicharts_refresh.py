"""Prepare inert paper bundles and inventory old audit hosts without controlling any chart."""
import hashlib
import os
from datetime import datetime
from pathlib import Path
import re
import subprocess
import time
from uuid import uuid4

from .multicharts_performance import freshness
from .multicharts_positions import parse_positions, read_snapshot, snapshot_path
from .multicharts_workspace import audit_workspace


def enabled(path):
    # A saved profile or an environment variable cannot prove broker isolation.
    return False


def stage(items):
    data = audit_workspace(sorted(items, key=lambda item: item.chart.instance))
    digest = hashlib.sha256(data).hexdigest()
    root = Path(os.environ["LOCALAPPDATA"]) / "AlphaQuest" / "AuditWorkspaces"
    # MultiCharts can save layout and broker fields on exit. Preserve each
    # changed copy. Only stage disabled files for offline inspection.
    revision = 0
    while revision < 100:
        key = f"{digest}-{revision}" if revision else digest
        folder = root / key
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / "AlphaQuest_Audit.wsp.disabled"
        legacy = folder / "AlphaQuest_Audit.wsp"
        if legacy.exists() and (legacy.stat().st_size != len(data) or legacy.read_bytes() != data):
            revision += 1
            continue
        if not path.exists():
            temp = folder / (uuid4().hex + ".tmp")
            try:
                temp.write_bytes(data)
                temp.rename(path)
            except FileExistsError:
                pass  # another portal staged this configuration
            finally:
                temp.unlink(missing_ok=True)
        if path.stat().st_size == len(data) and path.read_bytes() == data:
            return key
        revision += 1
    raise ValueError("Too many modified copies. Inspect the managed audit folder.")


def prepare(items, path, progress):
    if not os.environ.get("LOCALAPPDATA"):
        return "No local audit folder. Use the isolated bundle."
    progress("Preparing the disabled workspace for isolated use...")
    key = stage(items) if items else "0" * 64
    message = "Disabled paper workspace prepared." if items else "No active strategy charts."
    if "-" in key:
        message += " Modified copy preserved."
    if os.name == "nt" and path == Path.home() / "Desktop" / "Live.wsp":
        progress("Checking for earlier audit copies without controlling MultiCharts...")
        state = open_workspace(key, inspect_only=True)
        if state != "undetected":
            message += f" Audit process inventory: {state}. Trading state and exposure unknown. Operator review required."
    return message


def open_workspace(key, *, inspect_only=False):
    if not inspect_only:
        raise ValueError("Audit launch blocked. Broker isolation cannot be verified.")
    digest, _, revision = key.partition("-")
    powershell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    script = Path(__file__).resolve().parents[1] / "scripts/open_multicharts_audit.ps1"
    args = [str(powershell), "-NoProfile", "-NonInteractive", "-File", str(script), "-Digest", digest]
    if revision:
        args.extend(["-Revision", revision])
    if inspect_only:
        args.append("-InspectOnly")
    result = subprocess.run(args, capture_output=True, timeout=20, creationflags=subprocess.CREATE_NO_WINDOW)
    status = result.stdout.decode("utf-8", "replace").strip()
    if result.returncode or not re.fullmatch(r"existing|modified|obsolete|duplicate|unverified|undetected", status):
        raise ValueError(result.stderr.decode("utf-8", "replace").strip()[:350] or "Cannot verify the audit workspace.")
    return status


def needs_history(chart, cutoff):
    data = read_snapshot(chart)
    if data and data.startswith("Error\t"):
        raise ValueError("Terminal study error. " + data[6:206].strip())
    try:
        if data is None:
            return True
        last = datetime.fromisoformat(parse_positions(chart, data)["end"])
        return freshness(chart, last, cutoff)["state"] == "stale"
    except (OSError, ValueError, KeyError, OverflowError, StopIteration):
        return True


def ensure_history(items, selected, capture, path, digest, progress, *, keep_open=False, timeout=75):
    """Rebuild only current keys. Never launch a historical template or a client-provided file."""
    current = {item.chart.fingerprint for item in items}
    targets = [(item.chart, min(capture.end, item.chart.until or capture.end))
               for item in selected if item.chart.fingerprint in current]
    pending = [(c, end) for c, end in targets if needs_history(c, end)]
    if not targets or (not pending and not keep_open):
        return
    progress("Preparing the isolated MultiCharts audit workspace…")
    workspace = stage(items)
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("Live workspace changed while preparing audit charts. Refresh the mapping.")
    progress("Checking the MultiCharts desktop and opening the audit workspace if needed…")
    state = open_workspace(workspace)
    existing = state == "existing"
    if not pending:
        progress("Audit workspace already open." if existing else "Audit workspace launched.")
        return
    if existing:
        for chart, _ in pending:
            request = snapshot_path(chart).with_suffix(".aqtrades.refresh")
            request.parent.mkdir(parents=True, exist_ok=True)
            temp = request.with_suffix("." + uuid4().hex)
            try:
                temp.write_text(chart.fingerprint, encoding="ascii")
                os.replace(temp, request)
            finally:
                temp.unlink(missing_ok=True)
    deadline = time.monotonic() + timeout
    while True:
        pending = [(c, end) for c, end in pending if needs_history(c, end)]
        if not pending:
            return
        prefix = "Refresh requested" if existing else "Audit workspace launched"
        progress(f"{prefix} · {len(targets)-len(pending)} of {len(targets)} histories ready. "
                 f"Waiting for {', '.join(c.strategy for c, _ in pending[:4])}…")
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            names = ", ".join(c.strategy for c, _ in pending[:4])
            raise ValueError(f"Timed out waiting for {names}. Check the feed and AQExpectedTrades on the "
                             "audit workspace, then use Recalculate this window. Existing charts need the "
                             "refresh-enabled study for on-demand recalculation.")
        time.sleep(min(1, remaining))
