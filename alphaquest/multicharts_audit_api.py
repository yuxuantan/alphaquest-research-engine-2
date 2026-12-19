"""Local read-only capture, import and immutable report retrieval."""
import csv
import hashlib
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response
from pydantic import Field, ValidationError

from .multicharts_audit import Capture, Record, reconcile
from .multicharts_audit_trace import attach_broker_events
from .multicharts_audit_review import investigation
from .multicharts_signals import read_decisions
from .multicharts_workbook import PerformanceSource

router = APIRouter(prefix="/api/multicharts-audits")
capture_lock = Lock()
VERSION = "issued-signal-audit-v1"


class Options(Record):
    expected_csv: str = Field(default="", max_length=4_000_000)
    performance: PerformanceSource | None = None


class Import(Options):
    capture: Capture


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


def read_local():
    default = Path(__file__).resolve().parents[1] / "build/multicharts-audit/ReadMultiChartsAudit.exe"
    reader = Path(os.environ.get("ALPHAQUEST_MC_AUDIT_READER", default))
    if os.name != "nt" or not reader.is_file():
        raise HTTPException(503, "Build the VPS reader with scripts/build_multicharts_audit.ps1 or import a saved capture.")
    if not capture_lock.acquire(blocking=False):
        raise HTTPException(409, "A MultiCharts capture is already running.")
    try:
        result = subprocess.run([str(reader.resolve())], capture_output=True, timeout=120,
                                creationflags=subprocess.CREATE_NO_WINDOW, check=False)
        if result.returncode:
            raise HTTPException(503, result.stderr.decode("utf-8", "replace").strip()[:1024] or "MultiCharts reader failed.")
        capture = Capture.model_validate_json(result.stdout)
        capture.signal_log = read_decisions(capture)
        attach_broker_events(capture)
        return capture
    except ValidationError as exc:
        error = exc.errors(include_input=False, include_url=False)[0]
        field = ".".join(map(str, error["loc"])) or "JSON output"
        raise HTTPException(503, f"Invalid VPS capture at {field}: {error['msg']}") from exc
    except subprocess.TimeoutExpired as exc:
        raise HTTPException(503, "The MultiCharts reader timed out after 120 seconds.") from exc
    except OSError as exc:
        raise HTTPException(503, f"Could not launch the MultiCharts reader: {exc.strerror}") from exc
    finally:
        capture_lock.release()


def save(store, capture, expected_csv, performance=None):
    if performance and sum(len(b.xlsx) for b in performance.books) > 48 * 1024 * 1024:
        raise HTTPException(422, "Combined workbook evidence exceeds 48 MiB of encoded data.")
    try:
        report = reconcile(capture, expected_csv, performance)
    except (csv.Error, ValueError) as exc:
        raise HTTPException(422, str(exc)) from exc
    evidence = {"capture": capture.model_dump(mode="json"), "expected_csv": expected_csv}
    version = "live-signal-audit-v2" if capture.signal_log is not None else VERSION
    if performance is not None:
        evidence["performance"] = performance.model_dump(mode="json")
        version = "multicharts-performance-v1"
    key = hashlib.sha256(encode([version, evidence]).encode("utf-8")).hexdigest()
    report.update(id=key, version=version, has_plan=bool(expected_csv))
    with store.connect() as db:
        db.execute("""INSERT OR IGNORE INTO multicharts_audits (id,window_end,report,evidence)
                      VALUES(?,?,?,?)""", (key, report["end"], encode(report), encode(evidence)))
    return report


@router.post("/capture")
def capture_local(request: Request, options: Options):
    return save(request.app.state.store, read_local(), options.expected_csv, options.performance)


@router.post("/import")
def import_capture(request: Request, payload: Import):
    return save(request.app.state.store, payload.capture, payload.expected_csv, payload.performance)


@router.get("")
def recent(request: Request):
    with request.app.state.store.connect() as db:
        return [dict(id=key, end=end) for key, end in db.execute(
            "SELECT id,window_end FROM multicharts_audits ORDER BY window_end DESC,rowid DESC")]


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
