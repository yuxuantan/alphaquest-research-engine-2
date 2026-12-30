"""Spawn-safe, database-free backtest computation for optimization workers."""

from dataclasses import dataclass, replace
from datetime import datetime, timezone
import os
from pathlib import Path
from queue import Full
import time
from uuid import uuid4
from hashlib import sha256

from .backtest_api import BacktestStopped, prepare_backtest_report
from .backtest_data import DateRange, DatasetReadError
from .strategies.registry import get_strategy
from .strategy import ExecutionConfig
from .prop.automatic import descriptor, compute_default
from .performance import Performance


@dataclass(frozen=True)
class TrialContext:
    snapshot: Path
    output_root: Path
    dataset: dict
    strategy_id: str
    config: ExecutionConfig
    date_range: DateRange
    prepared: object = None
    feature_paths: dict | None = None
    default_prop: bool = True
    calculation_cache: dict | None = None
    research: dict | None = None
    market_benchmark: dict | None = None
    runs_root: Path | None = None


class FrozenSource:
    def __init__(self, dataset, path):
        self.dataset, self.path = dataset, path

    def get(self, dataset_id):
        return self.dataset if dataset_id == self.dataset["id"] else None

    def iter_csv(self, dataset_id):
        if self.get(dataset_id) is None:
            raise DatasetReadError("Unknown optimization source.")
        with self.path.open("rb") as stream:
            while chunk := stream.read(1024 * 1024):
                yield chunk

    def open_snapshot(self, dataset_id):
        if self.get(dataset_id) is None:
            raise DatasetReadError("Unknown optimization source.")
        return self.path.open("rb")


def compute_trial(context, trial, values, run_id, progress):
    """Retain compact reports; only small metadata crosses process boundaries."""
    started = time.monotonic()
    started_at = datetime.now(timezone.utc).isoformat()
    scope = context.research or {}
    development = (scope.get('exploratory_only') is True and scope.get('session_id')
                   and scope.get('market_stage') and not context.default_prop)
    definition = get_strategy(context.strategy_id, development_grid=bool(development))
    automatic = descriptor() if context.default_prop else None
    timings = Performance()
    research = context.research
    if research and research.get('workflow_phase') == 'oos':
        selected = research['frozen_candidates'][trial - 1]
        if selected['parameters'] != values or selected['oos_run_id'] != run_id:
            raise ValueError('OOS execution differs from its frozen candidate list.')
        research = dict(research, parent_run_id=selected['run_id'], attempt_id=selected['attempt_id'],
                        broad_trial=selected['broad_trial'], narrow_trial=selected['trial'])
    cost_stress = None
    if research and ((research.get('workflow_phase') in ('is_broad', 'is_narrow') and research.get('screening_policy'))
                     or (research.get('workflow_phase') == 'oos' and research.get('oos_policy'))):
        stress_id = uuid4().hex
        screening_policy = research.get('screening_policy') or research['oos_policy']
        stress_config = replace(context.config, slippage_ticks=context.config.slippage_ticks + screening_policy['extra_slippage_ticks_per_fill'])
        stress_research = dict(research, workflow_phase=research['workflow_phase'] + '_cost_stress', source_candidate_run_id=run_id)
        stress_manifest, _, _ = prepare_backtest_report(
            FrozenSource(context.dataset, context.snapshot), context.output_root / stress_id,
            context.dataset, definition, definition.parameters(values), stress_config,
            context.date_range, lambda stage, done, total: progress('cost_stress: ' + stage, done, total),
            report_detail='compact', prepared=context.prepared, feature_paths=context.feature_paths,
            research=stress_research, market_benchmark=context.market_benchmark, capture_decisions=True)
        from .optimization_cache import artifacts
        cost_stress = dict(run_id=stress_id, manifest=stress_manifest)
        research = dict(research, cost_stress=dict(run_id=stress_id, summary=stress_manifest['summary'],
            execution_settings=stress_manifest['execution_settings'],
            artifacts=artifacts(context.output_root, dict(stress_manifest, id=stress_id)),
            report_sha256=sha256((context.output_root / stress_id / stress_manifest['artifacts']['report']).read_bytes()).hexdigest()))
    manifest, processed, total = prepare_backtest_report(
        FrozenSource(context.dataset, context.snapshot), context.output_root / run_id,
        context.dataset, definition, definition.parameters(values), context.config,
        context.date_range, progress, report_detail="compact", prepared=context.prepared,
        feature_paths=context.feature_paths, automatic_prop=automatic, timings=timings,research=research,runs_root=context.runs_root,market_benchmark=context.market_benchmark,capture_decisions=True)
    with timings.span('prop_analysis'):
        prop_result = compute_default(context.output_root, run_id, manifest, context.output_root / ("prop-" + automatic["id"]), automatic,
                                      lambda message: progress("prop_simulation: " + message, processed, total),calculation_cache=context.calculation_cache) if automatic else None
    if prop_result:timings.details['prop_backend']=prop_result.get('native_kernel',{}).get('name','source incompatible')
    if prop_result:timings.details['prop_execution']=prop_result.get('prop_execution',{})
    if prop_result:timings.details['prop_calculation_reused_from']=prop_result.get('calculation_reused_from')
    return {"manifest": manifest, "processed": processed, "total": total, "prop_analysis": prop_result, 'performance': timings.snapshot(), 'cost_stress': cost_stress,
            "execution": {"worker_pid": os.getpid(), "started_at_utc": started_at,
                          "finished_at_utc": datetime.now(timezone.utc).isoformat(),
                          "elapsed_seconds": time.monotonic() - started,
                          "prepared_data": context.prepared is not None,
                          "cached_features": len(context.feature_paths or {}), "reused": False}}


_context = None
_progress_queue = None
_stop_event = None


def initialize_worker(context, progress_queue, stop_event=None):
    global _context, _progress_queue, _stop_event
    _context, _progress_queue, _stop_event = context, progress_queue, stop_event
    if limits := (context.research or {}).get('session_limits'):
        import tempfile
        tempfile.tempdir = str(context.output_root.resolve())
        from .session_limits import isolate_worker
        isolate_worker(limits['worker_memory_bytes'])


def run_trial(trial, values, run_id):
    last_update = 0
    previous_stage = None

    def progress(stage, processed, total):
        nonlocal last_update, previous_stage
        if _stop_event is not None and _stop_event.is_set():
            raise BacktestStopped('Stopped by user at a backtest checkpoint.')
        now = time.monotonic()
        if stage != previous_stage or now - last_update >= .25:
            try:
                _progress_queue.put_nowait({"trial": trial, "worker_pid": os.getpid(),
                                           "stage": stage, "bars_processed": processed, "total_bars": total})
            except Full:
                pass
            previous_stage, last_update = stage, now

    research = _context.research or {}
    if limits := research.get('session_limits'):
        from .session_limits import bounded_output, check_worker_memory
        if datetime.now(timezone.utc).isoformat() >= research['cutoff_utc']:
            raise BacktestStopped('Session deadline reached.')
        progress('starting', 0, 0)
        cpu_start = time.process_time()
        with bounded_output(_context.output_root, limits['trial_write_bytes']) as usage:
            result = compute_trial(_context, trial, values, run_id, progress)
        check_worker_memory()
        result['execution'].update(usage)
        result['execution']['cpu_seconds'] = time.process_time() - cpu_start
        return result
    return compute_trial(_context, trial, values, run_id, progress)
