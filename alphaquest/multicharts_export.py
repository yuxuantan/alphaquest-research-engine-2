"""Read saved histories and prepare disabled paper copies. No broker-capable launch."""
import base64
import hashlib
import io
import os
import subprocess
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock

from .multicharts_workbook import LIMIT, PerformanceSource, Workbook, Chart
from .multicharts_workspace import audit_workspace, discover, Historical
from .multicharts_positions import (SettingsMismatch, differences, parse_positions, read_snapshot,
                                     saved_settings, snapshot_path)
from .multicharts_performance import freshness
from . import multicharts_refresh as refresh, multicharts_mapping as mapping
from .multicharts_market import Archive
from .multicharts_replay_history import generate

ROOT = Path(__file__).resolve().parents[1]
desktop_lock = Lock()


def workspace_path():
    value = os.environ.get("ALPHAQUEST_MC_AUDIT_WORKSPACE", str(Path.home()/"Desktop"/"Live.wsp") if os.name == "nt" else "")
    if value:
        return Path(value)
    return None


def desktop_enabled():
    return False


def snapshot(path, store=None):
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
    if store:
        with store.connect() as db:
            mapping.resolve(charts, mapping.latest(db, path.stem))
    return hashlib.sha256(raw).hexdigest(), datetime.fromtimestamp(before.st_mtime, timezone.utc), charts, issues


def setup_bundle(items):
    """Generated only from the local mapping, never a path or template supplied by a client."""
    if not items:
        raise ValueError("No mapped charts")
    result = io.BytesIO()
    with zipfile.ZipFile(result, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.write(ROOT / "multicharts/AQExpectedTrades.cs", "AQExpectedTrades.cs")
        archive.write(ROOT / "docs/multicharts_positions.md", "Setup.md")
        archive.writestr("AlphaQuest_Audit.wsp.disabled",
                         audit_workspace(sorted(items, key=lambda item: item.chart.instance)))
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
                                issue="Only an earlier audit key has history. Check the mapping and supply isolated evidence.")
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
    raise ValueError("Excel automation blocked. Broker isolation cannot be verified.")


compatible_history = mapping.compatible_history


def archived_snapshot(store, book, capture):
    """Recover a missing file only from a local observation of the same deployment."""
    c = book.chart
    if not c.confirmed or c.legacy_history or not c.observation_id:
        return None
    start = max(c.effective, capture.start)
    end = min(c.until or capture.end, capture.end)
    with store.connect() as db:
        candidates = db.execute("""SELECT audit_id,book_index,sha256,first_bar,last_bar
            FROM multicharts_history_sources WHERE version_id=? ORDER BY rowid DESC""", (c.observation_id,))
        for key, index, expected, first, last in candidates:
            if (datetime.fromisoformat(first) > start
                    or freshness(c, datetime.fromisoformat(last), end)["state"] == "stale"):
                continue
            row = db.execute("""SELECT json_extract(evidence, ?) FROM multicharts_audits WHERE id=?""",
                             (f"$.performance.books[{index}]", key)).fetchone()
            if not row or not row[0]:
                raise ValueError("Archived SDK evidence is unavailable")
            prior = Workbook.model_validate_json(row[0])
            if (prior.chart.observation_id != c.observation_id or prior.chart.fingerprint != c.fingerprint
                    or prior.chart.instance != c.instance or prior.chart.workspace != c.workspace
                    or prior.archived_from or prior.chart.legacy_history or prior.xlsx or prior.error
                    or hashlib.sha256(prior.positions.encode()).hexdigest() != expected):
                raise ValueError("Archived SDK history identity or digest mismatch")
            # Revalidate with the selected chart. Never copy a prior verdict or timing declaration.
            parsed = parse_positions(c, prior.positions)
            if parsed["start"] != first or parsed["end"] != last:
                raise ValueError("Archived SDK interval mismatch")
            book.archived_from = key
            return prior.positions
    return None


def collect(store, capture, path, *, confirmed_hash=None, effective=None, progress=None, keep_open=False):
    source = PerformanceSource(origin="Saved MultiCharts workspace")
    try:
        digest, modified, items, gaps = snapshot(path, store)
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
        with store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                if progress:
                    progress("Checking configuration changes and effective times...")
                selected = mapping.observe(db, path, items, capture, effective if confirmed_hash else None,
                                           source, modified, bool(gaps))
            except (ValueError, OSError) as exc:
                db.rollback()
                source.changes.clear()
                source.issues.append(f"Configuration not recorded. {exc}")
                return source
        size = 0
        on_demand = progress is not None and refresh.enabled(path)
        allow_export = desktop_enabled() and not on_demand
        abort = None
        archive = Archive(store, enable_export=True, progress=progress)
        if progress:
            progress(f"Checking historical market data for {len(selected)} configurations...")
        if on_demand and not gaps and items and len(selected) <= 64:
            try:
                refresh.ensure_history(items, selected, capture, path, digest, progress, keep_open=keep_open)
            except (OSError, ValueError, KeyError, subprocess.TimeoutExpired) as exc:
                reason = ("MultiCharts did not respond to the workspace check in 20 seconds."
                          if isinstance(exc, subprocess.TimeoutExpired) else str(exc)[:500])
                source.issues.append(f"Audit workspace unavailable. {reason}")
            progress("Comparing simulated executions with retained orders…")
        for index, item in enumerate(selected, 1):
            c = item.chart
            if progress:
                progress(f"Checking history {index} of {len(selected)} for {c.strategy}...")
            if len(source.books) >= 64:
                source.issues.append("More than 64 chart versions in this window")
                break
            book = Workbook(chart=c)
            source.books.append(book)
            if not on_demand and not allow_export:
                book.replay = generate(archive, item, capture.start, capture.end, progress)
                if book.replay.get("result"):
                    continue
                if archive.qm_configured:
                    book.error = book.replay["qualification"]["issues"][0]
                    continue
                # A legacy SDK snapshot can supplement a gap. Never let it
                # attest to the independent model or seed numerical qualification.
            try:
                positions = read_snapshot(c)
                if positions is None:
                    positions = archived_snapshot(store, book, capture)
                if positions is None and item.legacy_key:
                    prior = c.model_copy(update=dict(fingerprint=item.legacy_key, legacy_history=True,
                                                     installed_source_sha256=""))
                    positions = read_snapshot(prior)
                    if positions is not None:
                        book.chart = prior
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
                book.error = ("SDK snapshot missing. Broker isolation unverified. Desktop export is off. "
                              "Supply isolated SDK history or attach a historical workbook.")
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
