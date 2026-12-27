"""Local exhaustive optimization API; each trial is a normal saved backtest."""

import csv
import io
import sqlite3
from dataclasses import asdict
from decimal import Decimal
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, StrictStr
from starlette.concurrency import run_in_threadpool

from .backtest_requests import ExecutionSettings,ParameterRange,OptimizationRequest
from .backtest_data import DateRange
from .datasets import supported_bar_columns
from .optimization import grid, can_resume, DEFAULT_WORKERS, MAX_WORKERS
from .strategies.registry import get_strategy
from .strategy_ids import canonical_strategy_id
from .research import ResearchConflict,dates_for,metadata as research_metadata



router = APIRouter()


@router.get("/api/backtests/settings")
@router.get("/api/optimizations/settings")
def settings():
    return {"default_workers": DEFAULT_WORKERS, "max_workers": MAX_WORKERS}


@router.post("/api/optimizations", status_code=202)
async def start(body: OptimizationRequest, request: Request):
    body = body.model_copy(update={'strategy_id': canonical_strategy_id(body.strategy_id)})
    try:
        definition = get_strategy(body.strategy_id)
        axes, total = await run_in_threadpool(grid, definition, body.parameter_ranges)
        if body.from_date is not None or body.to_date is not None:
            raise ValueError('Declare IS/OOS with sample_split instead of from_date/to_date.')
    except (ValueError, TypeError) as exc:
        raise HTTPException(422, str(exc)) from None
    dataset = await run_in_threadpool(request.app.state.store.get, body.dataset_id)
    if dataset is None:
        raise HTTPException(404, "Dataset not found.")
    if not supported_bar_columns(dataset.get("columns")):
        raise HTTPException(422, "Unsupported dataset schema.")
    try:
        # Validate the strictest source requirements before claiming dates or queuing.
        values = {name: axis[0] for name, axis in axes.items()}
        for name in ("use_eod_flat", "use_external_calendar"):
            if name in axes:
                values[name] = any(axes[name])
        definition.validate_source(definition.parameters(values), dataset)
        config = body.execution_settings.execution_config(dataset)
        plan = await run_in_threadpool(request.app.state.research.resolve, request.app.state.store, dataset, body.strategy_id, body.sample_split)
        await run_in_threadpool(request.app.state.research.claim, plan)
        dates = dates_for(plan)
    except ResearchConflict as exc:
        raise HTTPException(409, str(exc)) from None
    except (TypeError, ValueError) as exc:
        raise HTTPException(422, str(exc)) from None
    store = request.app.state.optimizations
    job = await run_in_threadpool(store.create, body, dataset, definition, config, axes, total, research_metadata(plan))
    store.executor.submit(store.run, job, request.app.state.store, definition, config, dates)
    return job


@router.get("/api/backtests/batches")
@router.get("/api/optimizations")
def history(request: Request, offset: int = Query(0, ge=0), limit: int = Query(25, ge=1, le=100)):
    return request.app.state.optimizations.list(offset, limit)


def get_job(request, job_id):
    job = request.app.state.optimizations.get(job_id.hex)
    if job is None:
        raise HTTPException(404, "Optimization not found.")
    return job


@router.get("/api/backtests/batches/{job_id}")
@router.get("/api/optimizations/{job_id}")
def detail(job_id: UUID, request: Request):
    return get_job(request, job_id)


@router.delete('/api/backtests/batches/{job_id}')
@router.delete('/api/optimizations/{job_id}')
def delete_activity(job_id: UUID, request: Request):
    try:
        result = request.app.state.optimizations.delete(job_id.hex)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from None
    except OSError as exc:
        raise HTTPException(500, str(exc)) from exc
    except sqlite3.Error as exc:
        raise HTTPException(500, 'Could not finish deleting the backtest activity. Retry Delete activity and reports.') from exc
    if result is None:
        raise HTTPException(404, 'Backtest activity not found.')
    return result


@router.post("/api/backtests/batches/{job_id}/cancel")
@router.post("/api/optimizations/{job_id}/cancel")
def cancel_activity(job_id: UUID, request: Request):
    try:
        job = get_job(request, job_id)
        if sid := (job.get('research') or {}).get('session_id'):
            sessions = request.app.state.sessions
            with sessions.lock:
                if sessions.get(sid)['job_id'] != job_id.hex:
                    raise ValueError('This grid is no longer the current session action.')
                sessions.stop(sid, None)
            return get_job(request, job_id)
        return request.app.state.optimizations.request_stop(job_id.hex)
    except KeyError as exc:
        raise HTTPException(404, str(exc.args[0])) from None
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from None
    except sqlite3.OperationalError as exc:
        raise HTTPException(503, str(exc)) from None


@router.post("/api/backtests/batches/{job_id}/resume", status_code=202)
@router.post("/api/optimizations/{job_id}/resume", status_code=202)
def resume(job_id: UUID, request: Request):
    try:
        job = get_job(request, job_id)
    except sqlite3.OperationalError as exc:
        raise HTTPException(503, str(exc)) from None
    if (job.get('research') or {}).get('session_id'):
        raise HTTPException(409, 'Only the owning research session can continue this grid.')
    if not can_resume(job):
        raise HTTPException(409, "Only failed, interrupted or stopped running optimizations can be resumed.")
    try:
        body = OptimizationRequest.model_validate(job["request"])
        definition = get_strategy(body.strategy_id)
        from .optimization_cache import engine_identity
        if job.get("engine_identity") and engine_identity() != job["engine_identity"]:
            raise ValueError("Engine code has changed since this optimization. Start a new job to keep results consistent.")
        if definition.description()["source_sha256"] != job["strategy"]["source_sha256"]:
            raise ValueError("Strategy source has changed since this optimization. Start a new job to keep results consistent.")
        axes, total = grid(definition, body.parameter_ranges)
        if axes != job["axes"] or total != job["total_trials"]:
            raise ValueError("The saved parameter grid no longer matches this strategy. Start a new optimization.")
        dataset = request.app.state.store.get(body.dataset_id)
        if dataset is None:
            raise ValueError("The original dataset is missing. Restore it before resuming.")
        if any(dataset.get(key) != job["dataset"].get(key) for key in ("sha256", "source_timezone", "row_count", "columns")):
            raise ValueError("The dataset no longer matches the saved source. Start a new optimization.")
        # Resolve defaults against the original instrument metadata, retaining
        # the exact costs/capital/tick settings of already successful trials.
        config = body.execution_settings.execution_config(job["dataset"])
        settings = {key: str(value) if isinstance(value, Decimal) else value for key, value in asdict(config).items()}
        if settings != job["execution_settings"]:
            raise ValueError("Execution settings no longer match this job. Start a new optimization.")
        if not job.get('research') or job['research']['phase']!='is':
            raise ValueError('This historical job has no IS/OOS declaration and cannot be resumed. Declare a split and start a new IS job.')
        plan=request.app.state.research.resolve(request.app.state.store,dataset,body.strategy_id,body.sample_split)
        if plan!=job['research']['plan']:raise ValueError('The saved research declaration no longer matches.')
        dates = dates_for(plan)
    except sqlite3.OperationalError as exc:
        raise HTTPException(503, str(exc)) from None
    except (TypeError, ValueError) as exc:
        raise HTTPException(422, str(exc)) from None
    store = request.app.state.optimizations
    try:
        job = store.resume(job_id.hex)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from None
    except sqlite3.OperationalError as exc:
        raise HTTPException(503, str(exc)) from None
    store.executor.submit(store.run, job, request.app.state.store, definition, config, dates)
    return job


@router.get("/api/backtests/batches/{job_id}/results")
@router.get("/api/optimizations/{job_id}/results")
def results(job_id: UUID, request: Request, sort: str = "trial", direction: str = "asc",
            offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=1000), prop_revision: int | None = Query(None, ge=0)):
    job = get_job(request, job_id)
    try:
        return request.app.state.optimizations.page(job, sort, direction, offset, limit, prop_revision)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None


@router.get('/api/backtests/batches/{job_id}/lucid-refresh')
@router.get('/api/optimizations/{job_id}/lucid-refresh')
def lucid_refresh_status(job_id: UUID, request: Request):
    from .optimization_prop import status
    return status(request.app.state.optimizations, get_job(request, job_id))


@router.post('/api/backtests/batches/{job_id}/lucid-refresh', status_code=202)
@router.post('/api/optimizations/{job_id}/lucid-refresh', status_code=202)
def refresh_lucid(job_id: UUID, request: Request):
    from .optimization_prop import refresh
    try:return refresh(request.app.state.optimizations, job_id.hex)
    except LookupError as exc:raise HTTPException(404,str(exc)) from None
    except ValueError as exc:raise HTTPException(409,str(exc)) from None
    except sqlite3.Error as exc:raise HTTPException(503,'Could not save Lucid refresh links. Retry; existing analysis jobs will be reused.') from exc


@router.get('/api/backtests/batches/{job_id}/prop-refresh')
@router.get('/api/optimizations/{job_id}/prop-refresh')
def prop_refresh_status(job_id: UUID, request: Request):
    from .optimization_prop import all_status
    return all_status(request.app.state.optimizations,get_job(request,job_id))


@router.post('/api/backtests/batches/{job_id}/prop-refresh',status_code=202)
@router.post('/api/optimizations/{job_id}/prop-refresh',status_code=202)
def refresh_prop(job_id: UUID, request: Request):
    from .optimization_prop import refresh_all
    try:return refresh_all(request.app.state.optimizations,job_id.hex)
    except LookupError as exc:raise HTTPException(404,str(exc)) from None
    except ValueError as exc:raise HTTPException(409,str(exc)) from None
    except sqlite3.Error as exc:raise HTTPException(503,'Could not save prop refresh links. Retry; existing analysis jobs will be reused.') from exc


@router.get("/api/backtests/batches/{job_id}/exports/results")
@router.get("/api/optimizations/{job_id}/exports/results")
def export(job_id: UUID, request: Request, sort: str = "trial", direction: str = "asc", prop_revision: int | None = Query(None, ge=0)):
    job = get_job(request, job_id)
    store = request.app.state.optimizations
    from .optimization_prop import revision
    current_revision=revision(store.runs,job['id'])
    prop_revision=current_revision if prop_revision is None else min(prop_revision,current_revision)
    try:
        store.page(job, sort, direction, 0, 1, prop_revision)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None

    def stream():
        buffer = io.StringIO(newline="")
        writer = csv.writer(buffer)
        prop_columns = ["prop_analysis_id", "prop_status", "prop_reason", "prop_model_version", "prop_original_analysis_id"] if job.get("default_prop_profile") else []
        lucid_columns = ['lucid_analysis_id','lucid_status','lucid_reason','lucid_model_version','lucid_original_analysis_id'] if 'lucid_historical_net' in job['metric_columns'] else []
        writer.writerow(["trial", "run_id", *job["axes"], *job["metric_columns"], *prop_columns, *lucid_columns])
        yield buffer.getvalue()
        for offset in range(0, job["completed_trials"], 1000):
            for row in store.page(job, sort, direction, offset, min(1000, job["completed_trials"] - offset), prop_revision)["items"]:
                buffer.seek(0)
                buffer.truncate(0)
                writer.writerow([row["trial"], row["run_id"], *(row["parameters"][name] for name in job["axes"]),
                                 *(row["metrics"].get(name) for name in job["metric_columns"]),
                                 *(row.get("prop_analysis", {}).get(name) for name in (("id", "status", "reason", "model_version", "original_analysis_id") if prop_columns else ())),
                                 *((row.get('prop_companions') or [{}])[0].get(name) for name in (('id','status','reason','model_version','original_analysis_id') if lucid_columns else ()))])
                yield buffer.getvalue()
    return StreamingResponse(stream(), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="optimization-{job["id"]}.csv"'})
