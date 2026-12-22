"""Prefer local simulated positions. Only an explicitly configured WSP can launch Excel export."""
import base64
import hashlib
import io
import json
import os
import subprocess
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from uuid import uuid4

from .multicharts_workbook import LIMIT, PerformanceSource, Workbook, Chart
from .multicharts_workspace import audit_workspace, discover, Historical
from .multicharts_positions import (SettingsMismatch, differences, parse_positions, read_snapshot,
                                     saved_settings, snapshot_path)
from .multicharts_performance import freshness
from . import multicharts_refresh as refresh

ROOT = Path(__file__).resolve().parents[1]
desktop_lock = Lock()


def workspace_path():
    value = os.environ.get("ALPHAQUEST_MC_AUDIT_WORKSPACE", str(Path.home()/"Desktop"/"Live.wsp") if os.name == "nt" else "")
    if value:
        return Path(value)
    return None


def desktop_enabled():
    # Legacy Excel automation requires an operator-selected server path.
    return bool(os.environ.get("ALPHAQUEST_MC_AUDIT_WORKSPACE"))


def snapshot(path):
    if path.suffix.lower() != ".wsp" or not path.is_file() or path.stat().st_size > 16 * 1024 * 1024:
        raise ValueError("Missing or excessive saved .wsp workspace")
    before = path.stat()
    raw = path.read_bytes()
    if path.stat().st_mtime_ns != before.st_mtime_ns:
        raise ValueError("Workspace changed during discovery")
    charts, issues = discover(raw, path.stem)
    identities = [item.chart.instance for item in charts]
    if len(set(identities)) != len(identities):
        raise ValueError("Duplicate instance IDs in the saved workspace. Check chart identity.")
    return hashlib.sha256(raw).hexdigest(), datetime.fromtimestamp(before.st_mtime, timezone.utc), charts, issues


def setup_bundle(items):
    """Generated only from the local mapping, never a path or template supplied by a client."""
    if not items:
        raise ValueError("No mapped charts")
    result = io.BytesIO()
    with zipfile.ZipFile(result, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.write(ROOT / "multicharts/AQExpectedTrades.cs", "AQExpectedTrades.cs")
        archive.write(ROOT / "docs/multicharts_positions.md", "Setup.md")
        archive.writestr("AlphaQuest_Audit.wsp", audit_workspace(items))
    return result.getvalue()


def position_status(chart, now=None, history=()):
    now = now or datetime.now(timezone.utc)
    try:
        data = read_snapshot(chart, now)
        if data is None:
            # An older file explains why a chart disappeared after a live edit.
            # Never consume that file as the current chart's execution history.
            for version in history:
                if version["instance"] != chart.instance or version["fingerprint"] == chart.fingerprint:
                    continue
                old = Chart.model_validate(version["chart"])
                path = snapshot_path(old)
                if path and path.is_file():
                    changes = differences(saved_settings(chart), saved_settings(old))
                    return dict(state="mismatch", previous=old.fingerprint, differences=changes,
                                issue="Only an earlier audit key has history. Compare the saved mappings and replace the audit workspace.")
            return dict(state="missing", issue="Waiting for the audit chart")
        parsed = parse_positions(chart, data)
        last = datetime.fromisoformat(parsed["end"])
        return dict(start=parsed["start"], end=parsed["end"], executions=len(parsed["events"]),
                    **freshness(chart, last, now))
    except SettingsMismatch as exc:
        return dict(state="mismatch", issue=str(exc), differences=exc.differences)
    except (ValueError, OSError, KeyError, OverflowError, StopIteration) as exc:
        return dict(state="invalid", issue=str(exc)[:220] or "Incomplete SDK snapshot")


def export(item, cutoff, cached=False):
    if os.name != "nt":
        raise ValueError("Excel export requires the MultiCharts Windows desktop")
    template = item.render(cutoff, cached)
    with tempfile.TemporaryDirectory(prefix="aq-chart-", ignore_cleanup_errors=True) as tmp:
        path = Path(tmp) / f"AQHistoric_{uuid4().hex}.wsp"
        path.write_bytes(template)
        command = [str(Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"),
                   "-NoProfile", "-NonInteractive", "-File", str(ROOT/"scripts/export_multicharts_backtest.ps1"),
                   "-Workspace", str(path), "-Digest", hashlib.sha256(template).hexdigest(),
                   "-Symbol", item.chart.symbol, "-Minutes", str(item.chart.minutes)]
        result = subprocess.run(command, capture_output=True, timeout=280, creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode:
            error = result.stderr.decode("utf-8", "replace").strip().splitlines()
            raise ValueError(error[0][:250] if error else "MultiCharts failed to generate the report")
        report = path.with_suffix(".xlsx")
        if not report.is_file() or report.stat().st_size > LIMIT:
            raise ValueError("Missing or excessive Excel export")
        return base64.b64encode(report.read_bytes()).decode("ascii")


def compatible_history(item, history):
    """Read the pre-SDK fingerprint only when the actual saved inputs and template agree."""
    current = item.chart
    legacy = current.model_copy(update={"fingerprint": ""})
    old_hash = hashlib.sha256(json.dumps(legacy.model_dump(), sort_keys=True).encode()).hexdigest()
    template = item.template.encode("latin1")
    for fingerprint, start, config, raw, observed in history:
        if (fingerprint == old_hash and raw == template and
                Chart.model_validate_json(config).model_copy(update={"fingerprint": ""}) == legacy):
            yield current.fingerprint, start, current.model_dump_json(), raw, observed
        else:
            yield fingerprint, start, config, raw, observed


def versions(store, items, capture, effective, issues):
    """Keep trusted templates in the local catalogue only. Uploads never enter this table."""
    now = datetime.now(timezone.utc)
    for item in items:
        c = item.chart
        with store.connect() as db:
            saved = db.execute("""SELECT fingerprint,effective,configuration,historical_template,observed
                FROM multicharts_chart_versions WHERE workspace=? AND instance=? ORDER BY rowid DESC""",
                (c.workspace, c.instance)).fetchall()
            history = list(compatible_history(item, saved))
            unchanged = bool(history) and history[0][0] == c.fingerprint
            # A hash upgrade can have created an extra first-observation row. Never
            # move an explicit date or extend a version across another configuration.
            initial = history[0] if unchanged else None
            if initial:
                for row in history[1:]:
                    if initial[1] != initial[4] or row[0] != c.fingerprint:
                        break
                    initial = row
            first = effective or (datetime.fromisoformat(initial[1]) if initial else now)
            if not unchanged or (effective and first != datetime.fromisoformat(history[0][1])):
                db.execute("""INSERT INTO multicharts_chart_versions
                    (workspace,instance,fingerprint,effective,observed,configuration,historical_template)
                    VALUES(?,?,?,?,?,?,?)""", (c.workspace, c.instance, c.fingerprint, first.isoformat(),
                    now.isoformat(), c.model_dump_json(), item.template.encode("latin1")))
        # Unknown transition times are not an instruction to silently extend the old mapping.
        if history and not unchanged and not effective:
            issues.append(f"{c.instance} settings changed. Confirm the effective date before attribution.")
            yield item
            continue
        until = None
        candidates = [(c.fingerprint, first.isoformat(), c.model_dump_json(), item.template.encode("latin1"),
                       (initial[4] if initial and not effective else now.isoformat())), *history]
        selected = False
        previous = None
        for fingerprint, start, configuration, template, observed in candidates:
            if previous == fingerprint:
                continue
            previous = fingerprint
            start = datetime.fromisoformat(start)
            if until and start >= until:
                continue
            if start < capture.end and (not until or capture.start < until):
                chart = Chart.model_validate_json(configuration)
                chart.effective, chart.until = start, until
                chart.provisional_before_effective = (
                    capture.start < start and start == datetime.fromisoformat(observed)
                    and all(row[0] == fingerprint for row in history))
                if chart.source_sha256 != c.source_sha256 or chart.version != c.version:
                    issues.append(f"{chart.instance} historical study version unavailable")
                else:
                    yield Historical(chart, template.decode("latin1"))
                selected = True
            until = start
            if start <= capture.start:
                break
        if not selected:
            yield item  # provisional only, with unknown effective date


def collect(store, capture, path, *, confirmed_hash=None, effective=None, progress=None, keep_open=False):
    source = PerformanceSource(origin="Saved MultiCharts workspace")
    try:
        digest, _, items, gaps = snapshot(path)
    except (ValueError, OSError) as exc:
        source.issues.append(str(exc))
        return source
    source.workspace_sha256 = digest
    source.issues.extend(gaps)
    if confirmed_hash and confirmed_hash != digest:
        source.issues.append("Saved workspace changed since configuration review. Refresh the mapping.")
        return source
    if not desktop_lock.acquire(blocking=False):
        raise ValueError("Another historical export is in progress")
    try:
        size = 0
        on_demand = progress is not None and refresh.enabled(path)
        allow_export = desktop_enabled() and not on_demand
        abort = None
        selected = list(versions(store, items, capture, effective if confirmed_hash else None, source.issues))
        if on_demand and not gaps and items and len(selected) <= 64:
            try:
                refresh.ensure_history(items, selected, capture, path, digest, progress, keep_open=keep_open)
            except (OSError, ValueError, KeyError, subprocess.TimeoutExpired) as exc:
                reason = ("MultiCharts did not respond to the workspace check in 20 seconds."
                          if isinstance(exc, subprocess.TimeoutExpired) else str(exc)[:500])
                source.issues.append(f"Audit workspace unavailable. {reason}")
            progress("Comparing simulated executions with retained orders…")
        for item in selected:
            c = item.chart
            if len(source.books) >= 64:
                source.issues.append("More than 64 chart versions in this window")
                break
            book = Workbook(chart=c)
            source.books.append(book)
            try:
                positions = read_snapshot(c)
                if positions is not None:
                    size += len(positions.encode())
                    if size > 48 * 1024 * 1024:
                        raise ValueError("Combined evidence limit exceeded")
                    book.positions = positions
                    continue
            except (OSError, ValueError, KeyError, OverflowError) as exc:
                book.error = f"SDK position history unavailable. {str(exc)[:200]}"
                continue
            if not allow_export:
                book.error = (f"SDK snapshot missing. Open AlphaQuest_Audit.wsp for {c.strategy} "
                              "with AQExpectedTrades installed and Auto Trading off. Wait for calculation, "
                              "then recalculate this window. Desktop export is off.")
                continue
            if abort:
                book.error = abort
                continue
            try:
                try:
                    data = export(item, min(c.until or capture.end, capture.end))
                except ValueError as exc:
                    if "Report disabled or history unavailable" not in str(exc):
                        raise
                    data = export(item, min(c.until or capture.end, capture.end), cached=True)
                    source.issues.append(f"{c.instance} used a cached history request. Verify bar continuity.")
                size += len(data)
                if size > 48 * 1024 * 1024:
                    raise ValueError("Combined workbook limit exceeded")
                book.xlsx = data
            except (OSError, KeyError, ValueError, subprocess.TimeoutExpired) as exc:
                book.error = str(exc)[:300]
                if isinstance(exc, subprocess.TimeoutExpired) or any(t in book.error for t in
                        ("manual inspection", "desktop unavailable", "focus unavailable", "timed out")):
                    abort = "Desktop unavailable or export did not close safely. Inspect the historical window."
        try:
            unchanged = hashlib.sha256(path.read_bytes()).hexdigest() == digest
        except OSError:
            unchanged = False
        if not unchanged:
            source.issues.append("Workspace changed during export. Review effective settings.")
            for book in source.books:
                book.chart.effective = None
    finally:
        desktop_lock.release()
    return source
