"""On-demand audit chart loading. Only local, sanitized mappings reach the launcher."""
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
    setting = os.environ.get("ALPHAQUEST_MC_AUDIT_AUTO_OPEN")
    return (os.name == "nt" and bool(os.environ.get("LOCALAPPDATA")) and
            (setting == "1" or (setting is None and path == Path.home() / "Desktop" / "Live.wsp")))


def stage(items):
    data = audit_workspace(items)
    digest = hashlib.sha256(data).hexdigest()
    folder = Path(os.environ["LOCALAPPDATA"]) / "AlphaQuest" / "AuditWorkspaces" / digest
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "AlphaQuest_Audit.wsp"
    if not path.exists():
        temp = folder / (uuid4().hex + ".tmp")
        try:
            temp.write_bytes(data)
            temp.rename(path)
        except FileExistsError:
            pass  # another portal staged this exact configuration
        finally:
            temp.unlink(missing_ok=True)
    if path.stat().st_size != len(data) or path.read_bytes() != data:
        raise ValueError("The generated audit workspace was modified. Check the managed copy before retrying.")
    return digest


def open_workspace(digest, *, inspect_only=False):
    powershell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    script = Path(__file__).resolve().parents[1] / "scripts/open_multicharts_audit.ps1"
    args = [str(powershell), "-NoProfile", "-NonInteractive", "-File", str(script), "-Digest", digest]
    if inspect_only:
        args.append("-InspectOnly")
    result = subprocess.run(args, capture_output=True, timeout=20, creationflags=subprocess.CREATE_NO_WINDOW)
    status = result.stdout.decode("utf-8", "replace").strip()
    if result.returncode or not re.fullmatch(r"existing|opened \d+|closed", status):
        raise ValueError(result.stderr.decode("utf-8", "replace").strip()[:350] or "Cannot verify the audit workspace.")
    return status


def needs_history(chart, cutoff):
    try:
        data = read_snapshot(chart)
        if data is None:
            return True
        last = datetime.fromisoformat(parse_positions(chart, data)["end"])
        return freshness(chart, last, cutoff)["state"] == "stale"
    except (OSError, ValueError, KeyError, OverflowError, StopIteration):
        return True


def ensure_history(items, selected, capture, path, digest, progress, *, timeout=75):
    """Rebuild only current keys. Never launch a historical template or a client-provided file."""
    current = {item.chart.fingerprint for item in items}
    targets = [(item.chart, min(capture.end, item.chart.until or capture.end))
               for item in selected if item.chart.fingerprint in current]
    pending = [(c, end) for c, end in targets if needs_history(c, end)]
    if not pending:
        return
    progress("Preparing the isolated MultiCharts audit workspace…")
    workspace = stage(items)
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("Live workspace changed while preparing audit charts. Refresh the mapping.")
    progress("Checking the MultiCharts desktop and opening the audit workspace if needed…")
    state = open_workspace(workspace)
    existing = state == "existing"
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
