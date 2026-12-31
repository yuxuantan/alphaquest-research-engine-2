"""Local read-only capture, import and immutable report retrieval."""
import base64
import csv
import hashlib
import json
import os
import subprocess
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from threading import Lock
from contextlib import contextmanager
from typing import Literal
from time import monotonic
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response
from pydantic import AwareDatetime, Field, ValidationError

from .multicharts_audit import Capture, Record, reconcile, stamp
from .multicharts_audit_trace import attach_broker_events
from .multicharts_context import desktop_history
from .multicharts_audit_review import investigation
from .multicharts_signals import read_decisions
from .multicharts_workbook import LIMIT, PerformanceSource, Workbook
from .multicharts_positions import cross_check
from . import multicharts_export as desktop
from .multicharts_market import Archive
from .multicharts_replay_history import ERRORS
from .multicharts_parameters import settings, translate

router = APIRouter(prefix="/api/multicharts-audits")
capture_lock = Lock()
_active = {}
_active_lock = Lock()
_finished = {}
VERSION = "issued-signal-audit-v1"


class Options(Record):
    expected_csv: str = Field(default="", max_length=4_000_000)
    performance: PerformanceSource | None = None


class Import(Options):
    capture: Capture


class ExcelCheck(Record):
    xlsx: str = Field(min_length=1, max_length=LIMIT * 4 // 3 + 4)


class Local(Options):
    generate: bool = False
    workspace_request: UUID | None = None
    period: Literal["24h", "today", "yesterday", "7d", "30d", "custom"] = "24h"
    from_date: date | None = None
    through_date: date | None = None
    confirmed_hash: str | None = Field(default=None, pattern="^[a-f0-9]{64}$")
    effective: AwareDatetime | None = None
    recalculate: str | None = Field(default=None, pattern="^[a-f0-9]{64}$")


class ReviewNote(Record):
    request_id: UUID
    order_index: int = Field(strict=True, ge=0)
    state: Literal["Open", "Investigated"]
    note: str = Field(min_length=1, max_length=4000)
    reference: str = Field(default="", max_length=2048)


def notes(db, key):
    return [dict(zip(("order_index", "created", "state", "note", "reference"), row)) for row in db.execute(
        """SELECT order_index,created,state,note,reference FROM multicharts_audit_notes
           WHERE audit_id=? ORDER BY rowid""", (key,))]


def encode(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def capture_bounds(options: Local, now: datetime):
    """Resolve inclusive Eastern dates to a half-open UTC interval once per request."""
    if options.period != "custom" and (options.from_date or options.through_date):
        raise ValueError("Dates are only valid for a custom range.")
    if options.period == "24h":
        return ()  # The reader owns the default cutoff, including subsecond precision.
    if options.recalculate:
        raise ValueError("Recalculation uses the saved interval. Start a new import to change dates.")
    if options.period in {"7d", "30d"}:
        return now - timedelta(days=7 if options.period == "7d" else 30), now
    eastern = ZoneInfo("America/New_York")
    today = now.astimezone(eastern).date()
    if options.period == "custom":
        first, last = options.from_date, options.through_date
        if not first or not last:
            raise ValueError("Choose both the first and last Eastern date.")
        if not date(2000, 1, 1) <= first <= last <= today:
            raise ValueError("Choose an ordered date range from 2000 through today (Eastern).")
    else:
        first = last = today if options.period == "today" else today - timedelta(days=1)
    start = datetime.combine(first, time.min, eastern).astimezone(timezone.utc)
    end = datetime.combine(last + timedelta(days=1), time.min, eastern).astimezone(timezone.utc)
    if start >= now:
        raise ValueError("No elapsed time yet in the requested range.")
    return start, min(end, now)


def read_local(start=None, end=None):
    default = Path(__file__).resolve().parents[1] / "build/multicharts-audit/ReadMultiChartsAudit.exe"
    reader = Path(os.environ.get("ALPHAQUEST_MC_AUDIT_READER", default))
    if os.name != "nt" or not reader.is_file():
        raise HTTPException(503, "Build the VPS reader with scripts/build_multicharts_audit.ps1 or import a saved capture.")
    if not capture_lock.acquire(blocking=False):
        raise HTTPException(409, "A MultiCharts capture is already running.")
    try:
        args = [str(reader.resolve())]
        if start is not None:
            args.extend([stamp(start), stamp(end)])
        result = subprocess.run(args, capture_output=True, timeout=120,
                                creationflags=subprocess.CREATE_NO_WINDOW, check=False)
        if result.returncode:
            reason = result.stderr.decode("utf-8", "replace").strip()[:1024]
            if start is not None and "Optional argument:" in reason:
                reason = "Rebuild the VPS reader with scripts/build_multicharts_audit.ps1 for date range support."
            raise HTTPException(503, reason or "MultiCharts reader failed.")
        capture = Capture.model_validate_json(result.stdout)
        if start is not None and (capture.start, capture.end) != (start, end):
            raise HTTPException(503, "The VPS reader returned a different interval. Rebuild it before retrying.")
        capture.signal_log = read_decisions(capture)
        attach_broker_events(capture)
        return capture
    except ValidationError as exc:
        error = exc.errors(include_input=False, include_url=False)[0]
        field = ".".join(map(str, error["loc"])) or "JSON output"
        raise HTTPException(503, f"Invalid VPS capture at {field}: {error['msg']}") from exc
    except subprocess.TimeoutExpired as exc:
        raise HTTPException(503, "The MultiCharts reader timed out after 120 seconds. Check that the VPS desktop "
                            "is connected and MultiCharts is responding. You can reopen a saved audit and "
                            "recalculate its window using the original order evidence.") from exc
    except OSError as exc:
        raise HTTPException(503, f"Could not launch the MultiCharts reader: {exc.strerror}") from exc
    finally:
        capture_lock.release()


def replay_summary(report):
    result = report.get("performance") or {}
    versions = []
    for info in result.get("coverage", []):
        replay = info.get("replay", {})
        versions.append(dict(instance=info["chart"]["instance"], configuration=info["chart"].get("observation_id"),
                             interval=replay.get("interval"), qualification=replay.get("state", "historical"),
                             scope=(replay.get("identity") or {}).get("sha256"),
                             market=replay.get("market", {}).get("sha256"),
                             result=info.get("sha256"), executions=info.get("events")))
    return dict(expected=result.get("expected"), findings=result.get("totals"), versions=versions)


def save(store, capture, expected_csv, performance=None, *, local_history=False, progress=None, prior=None):
    if performance and not local_history:
        for book in performance.books:
            if book.replay is not None and not (book.positions or book.xlsx):
                raise HTTPException(422, "Independent replay is server-generated. Import the original order capture only.")
            book.replay = None  # Never trust an upload to supply local replay findings.
    if performance and sum(len(b.xlsx) + len(b.positions.encode()) for b in performance.books) > 48 * 1024 * 1024:
        raise HTTPException(422, "Combined chart evidence exceeds 48 MiB of encoded data.")
    try:
        report = reconcile(capture, expected_csv, performance, progress=progress)
    except (csv.Error, ValueError) as exc:
        raise HTTPException(422, str(exc)) from exc
    if progress:
        progress("Saving audit report and source evidence...")
    evidence = {"capture": capture.model_dump(mode="json"), "expected_csv": expected_csv}
    version = "live-signal-audit-v2" if capture.signal_log is not None else VERSION
    if any(row["basis"] == "Manual position close" for row in report["rows"]):
        version += "-manual-close-v1"
    if performance is not None:
        evidence["performance"] = performance.model_dump(mode="json")
        version = ("multicharts-positions-v4" if any(b.positions for b in performance.books)
                   else "multicharts-performance-v4")
        if any(b.replay for b in performance.books) or (prior and local_history):
            version = "alphaquest-independent-replay-v1"
            if prior:
                evidence["recalculated_from"] = prior["id"]
                report["comparison"] = dict(previous=prior["id"], before=replay_summary(prior),
                                            after=replay_summary(report))
    # The same retained capture can have a different count under fill-time membership.
    version += "-fill-time-v1"
    if performance and any(b.replay for b in performance.books):
        version += "-native-terms-v1"
    key = hashlib.sha256(encode([version, evidence]).encode("utf-8")).hexdigest()
    report.update(id=key, version=version, has_plan=bool(expected_csv))
    with store.connect() as db:
        db.execute("""INSERT OR IGNORE INTO multicharts_audits (id,window_end,report,evidence)
                      VALUES(?,?,?,?)""", (key, report["end"], encode(report), encode(evidence)))
        if local_history and performance:
            for index, (book, info) in enumerate(zip(performance.books, report["performance"]["coverage"], strict=True)):
                if (book.positions and info.get("sha256") and book.chart.observation_id
                        and not book.chart.legacy_history and not book.archived_from):
                    db.execute("""INSERT OR IGNORE INTO multicharts_history_sources
                        (version_id,sha256,audit_id,book_index,first_bar,last_bar) VALUES(?,?,?,?,?,?)""",
                        (book.chart.observation_id, info["sha256"], key, index, info["start"], info["end"]))
    return report


@router.get("/configuration")
def configuration(request: Request):
    path = desktop.workspace_path()
    try:
        if not path:
            raise ValueError("No local workspace configured")
        digest, modified, items, gaps = desktop.snapshot(path, request.app.state.store)
    except (ValueError, OSError) as exc:
        if not path:
            return dict(issues=[str(exc)], charts=[])
        digest, modified, items, gaps = None, None, [], [str(exc)]
    with request.app.state.store.connect() as db:
        groups = desktop.mapping.timeline(db, path.stem, {i.chart.instance: i for i in items})
        versions = sorted((v for group in groups.values() for v in group),
                          key=lambda v: v["observed"], reverse=True)
    now = datetime.now(timezone.utc)
    archive = Archive(request.app.state.store)
    readiness = []
    for item in items:
        try:
            specs = archive.resolve(item.chart)
            mapping = translate(item.chart, settings(item.template)[0], chart_bars=bool(specs[0].get("quotemanager")))
            readiness.append(dict(mapped=True, quotemanager=bool(specs[0].get("quotemanager")),
                                  issues=mapping["warnings"]))
        except ERRORS as exc:
            readiness.append(dict(mapped=False, issues=[str(exc)[:200]]))
    return dict(hash=digest, modified=modified, workspace=path.name, issues=gaps, versions=versions, checked=stamp(now),
                readiness=readiness,
                on_demand=desktop.refresh.enabled(path),
                desktop_enabled=desktop.desktop_enabled(),
                positions=[desktop.position_status(item.chart, now, versions) for item in items],
                charts=[item.chart.model_dump(mode="json") for item in items])


class Confirmation(Record):
    version: str = Field(pattern="^[0-9a-f]{64}$")
    revision: int = Field(ge=0)
    eastern: str = Field(max_length=32)


@router.post("/confirm")
def confirm(request: Request, payload: Confirmation):
    from .multicharts_workbook import chart_clock
    path = desktop.workspace_path()
    if not path:
        raise HTTPException(404, "No local workspace configured")
    try:
        at = chart_clock(datetime.fromisoformat(payload.eastern), ZoneInfo("America/New_York"))
        with request.app.state.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            for history in desktop.mapping.timeline(db, path.stem).values():
                for n, version in enumerate(history):
                    if version["id"] == payload.version:
                        desktop.mapping.correct(db, history, n, at, payload.revision)
                        return dict(effective=at)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    raise HTTPException(409, "Unknown configuration version. Refresh the mapping.")


@router.get("/audit-charts.zip")
def audit_charts(request: Request, digest: str):
    path = desktop.workspace_path()
    if not path:
        raise HTTPException(404, "No local workspace configured")
    try:
        actual, _, items, issues = desktop.snapshot(path, request.app.state.store)
        if actual != digest:
            raise ValueError("Workspace changed. Refresh the chart mapping.")
        if issues:
            raise ValueError("Check unsupported charts before setup. " + "; ".join(issues))
        data = desktop.setup_bundle(items)
    except (ValueError, KeyError, OSError) as exc:
        raise HTTPException(409, str(exc)) from exc
    return Response(data, media_type="application/zip", headers={
        "Content-Disposition": 'attachment; filename="AlphaQuest-audit-charts.zip"', "Cache-Control": "no-store"})


@router.get("/workspace-progress")
def current_progress():
    with _active_lock:
        return dict(token=next(iter(_active), None))


@router.get("/workspace-progress/{token}")
def workspace_progress(token: UUID):
    with _active_lock:
        if token in _active:
            state = _active[token]
            return dict(message=state["message"], elapsed=int(monotonic() - state["start"]))
        return dict(message=None, **_finished.get(token, {}))


@contextmanager
def workspace_progress_scope(token):
    with _active_lock:
        if _active:
            raise HTTPException(409, "Capture in progress", headers={"X-Audit-Token": str(next(iter(_active)))})
        _finished.pop(token, None)
        _active[token] = dict(message="Reading retained MultiCharts orders...", start=monotonic())

    def update(message, report=None):
        with _active_lock:
            _active[token].update(message=message, report=report)

    error = None
    try:
        yield update
    except Exception as exc:
        error = exc.detail if isinstance(exc, HTTPException) else "Audit failed. Check saved audits and retry."
        raise
    finally:
        with _active_lock:
            state = _active.pop(token)
            _finished[token] = dict(report=state.get("report"), error=error)
            if len(_finished) > 32:
                _finished.pop(next(iter(_finished)))


@router.post("/capture")
def capture_local(request: Request, options: Local):
    if options.workspace_request and (not options.generate or options.performance is not None):
        raise HTTPException(422, "Workspace loading requires a local automatic audit.")
    with workspace_progress_scope(options.workspace_request or uuid4()) as progress:
        report = _capture(request, options, progress)
        progress("Audit saved", report=report["id"])
        return report


def _capture(request, options, progress):
    store = request.app.state.store
    try:
        bounds = capture_bounds(options, datetime.now(timezone.utc))
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    if options.effective and (not options.confirmed_hash or options.effective > datetime.now(timezone.utc)):
        raise HTTPException(422, "Confirm the saved configuration and its effective time in the past.")
    if options.recalculate:
        with store.connect() as db:
            row = db.execute("SELECT evidence,report FROM multicharts_audits WHERE id=?", (options.recalculate,)).fetchone()
        if not row:
            raise HTTPException(404, "Unknown prior audit")
        saved = json.loads(row[0])
        capture = Capture.model_validate(saved["capture"])
        if not options.expected_csv:
            options.expected_csv = saved["expected_csv"]
    else:
        capture = read_local(*bounds)
    if progress:
        progress("Reading saved MultiCharts configuration…")
    performance = options.performance
    if options.generate and performance is None:
        path = desktop.workspace_path()
        if not path:
            performance = PerformanceSource(issues=["No saved Live.wsp. Check the local configuration path."])
        else:
            try:
                performance = desktop.collect(store, capture, path,
                    confirmed_hash=options.confirmed_hash, effective=options.effective, progress=progress,
                    keep_open=options.period == "24h" and not options.recalculate)
                performance.desktop = desktop_history(capture, performance.books)
            except ValueError as exc:
                raise HTTPException(409, str(exc)) from exc
    progress("Comparing expected and actual executions...")
    return save(store, capture, options.expected_csv, performance,
                local_history=options.generate and options.performance is None, progress=progress,
                prior=json.loads(row[1]) if options.recalculate else None)


@router.post("/import")
def import_capture(request: Request, payload: Import):
    return save(request.app.state.store, payload.capture, payload.expected_csv, payload.performance)


@router.get("")
def recent(request: Request):
    with request.app.state.store.connect() as db:
        return [dict(id=key, start=start, end=end) for key, start, end in db.execute(
            """SELECT id,json_extract(report,'$.start'),window_end FROM multicharts_audits
               ORDER BY window_end DESC,rowid DESC""")]


@router.get("/{key}")
def get_report(request: Request, key: str, download: bool = False):
    with request.app.state.store.connect() as db:
        row = db.execute("SELECT report,evidence FROM multicharts_audits WHERE id=?", (key,)).fetchone()
        history = notes(db, key) if download else []
    if row is None:
        raise HTTPException(404, "Unknown MultiCharts audit")
    if download:
        return Response('{"report":' + row[0] + ',"evidence":' + row[1] + ',"review_notes":' + encode(history) + '}',
                        media_type="application/json",
                        headers={"Content-Disposition": f'attachment; filename="multicharts-audit-{key[:12]}.json"'})
    return Response(row[0], media_type="application/json")


@router.get("/{key}/investigation")
def review(request: Request, key: str):
    with request.app.state.store.connect() as db:
        row = db.execute("SELECT report,evidence FROM multicharts_audits WHERE id=?", (key,)).fetchone()
        history = notes(db, key)
    if row is None:
        raise HTTPException(404, "Unknown MultiCharts audit")
    return {**investigation(json.loads(row[0]), json.loads(row[1])), "notes": history}


@router.get("/{key}/workbooks/{index}")
def workbook(request: Request, key: str, index: int):
    with request.app.state.store.connect() as db:
        row = db.execute("SELECT evidence,report FROM multicharts_audits WHERE id=?", (key,)).fetchone()
    if row and index >= 0:
        books = json.loads(row[0]).get("performance", {}).get("books", [])
        if index < len(books) and books[index].get("xlsx") and json.loads(row[1])["performance"]["coverage"][index].get("sha256"):
            return Response(base64.b64decode(books[index]["xlsx"]),
                media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                headers={"Content-Disposition": f'attachment; filename="backtest-{key[:10]}-{index+1}.xlsx"'})
    raise HTTPException(404, "No validated workbook for this chart")


@router.post("/{key}/positions/{index}/check")
def check_positions(request: Request, key: str, index: int, payload: ExcelCheck):
    with request.app.state.store.connect() as db:
        row = db.execute("SELECT evidence FROM multicharts_audits WHERE id=?", (key,)).fetchone()
    books = (json.loads(row[0]).get("performance") or {}).get("books", []) if row else []
    if not 0 <= index < len(books):
        raise HTTPException(404, "Unknown saved chart")
    try:
        return cross_check(Workbook.model_validate(books[index]), payload.xlsx)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/{key}/notes")
def record_note(request: Request, key: str, payload: ReviewNote):
    text = payload.note.strip()
    if not text:
        raise HTTPException(422, "Enter an investigation note.")
    with request.app.state.store.connect() as db:
        row = db.execute("SELECT report FROM multicharts_audits WHERE id=?", (key,)).fetchone()
        if not row or payload.order_index >= len(json.loads(row[0])["rows"]):
            raise HTTPException(404, "Unknown saved audit order")
        token = str(payload.request_id)
        values = (payload.order_index, payload.state, text, payload.reference.strip())
        db.execute("""INSERT OR IGNORE INTO multicharts_audit_notes
                      (audit_id, request_id, created, order_index, state, note, reference)
                      VALUES(?,?,?,?,?,?,?)""", (key, token, datetime.now(timezone.utc).isoformat(), *values))
        existing = db.execute("""SELECT order_index,state,note,reference FROM multicharts_audit_notes
                                 WHERE audit_id=? AND request_id=?""", (key, token)).fetchone()
        if tuple(existing) != values:
            raise HTTPException(409, "This note request already refers to a different edit.")
        return notes(db, key)
