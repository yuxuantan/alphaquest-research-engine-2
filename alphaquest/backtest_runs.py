"""Durable completed runs and indexed pages, streamed from report CSVs."""

import csv
from contextlib import contextmanager
from dataclasses import fields
import json
from pathlib import Path
import shutil
from threading import Lock
from uuid import UUID

from .execution import Trade
from .drawdown import saved_drawdown
from .reporting import json_value
from .database import connection


INTEGER_TRADE_FIELDS = {field.name for field in fields(Trade) if field.type is int}


class RunStore:
    def __init__(self, directory: Path):
        directory = Path(directory).expanduser().resolve()
        self.root = Path(directory) / "backtest_runs"
        self.root.mkdir(parents=True, exist_ok=True)
        self.path = Path(directory) / "backtests.sqlite3"
        from .replay_cache import ReplayCache
        self.replay_cache=ReplayCache(Path(directory)/".replay_cache")
        self.detail_lock = Lock()
        self.detail_active = set()
        with self.connect() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS runs (
                    id TEXT PRIMARY KEY, created_at TEXT NOT NULL, manifest TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS backtest_reuse (
                    key TEXT PRIMARY KEY,run_id TEXT NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS run_trades (
                    run_id TEXT NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
                    ordinal INTEGER NOT NULL, payload TEXT NOT NULL,
                    PRIMARY KEY (run_id, ordinal)
                );
                CREATE TABLE IF NOT EXISTS run_equity (
                    run_id TEXT NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
                    ordinal INTEGER NOT NULL, payload TEXT NOT NULL,
                    PRIMARY KEY (run_id, ordinal)
                );
                CREATE UNIQUE INDEX IF NOT EXISTS imported_export_identity ON runs
                    (json_extract(manifest,'$.run_metadata.source.export_id'))
                    WHERE json_extract(manifest,'$.run_metadata.source.kind')='external_trade_export';
            """)

    def connect(self):
        return connection(self.path)

    def claim_detail(self, source_id, kind="detail"):
        field = "risk_from_run_id" if kind == "risk" else "detailed_from_run_id"
        with self.detail_lock, self.connect() as conn:
            if not conn.execute('SELECT 1 FROM runs WHERE id=?',(source_id,)).fetchone():
                raise ValueError('The source backtest has been deleted.')
            if source_id in self.detail_active:
                raise ValueError("Full detail is already being generated for this report.")
            row = conn.execute(f"SELECT manifest FROM runs WHERE json_extract(manifest, '$.run_metadata.{field}')=? ORDER BY created_at DESC LIMIT 1",
                               (source_id,)).fetchone()
            if row:
                return json.loads(row[0])
            self.detail_active.add(source_id)
        return None

    def release_detail(self, source_id):
        with self.detail_lock:
            self.detail_active.discard(source_id)

    def delete(self, run_id):
        """Remove one run; restore its files if the catalogue transaction fails.

        Optimization metrics and independent prop reports stay intact. A private
        staged folder allows a failed post-commit cleanup to be retried by ID.
        """
        with self.deletion() as (_, stage):
            return stage(run_id)

    @contextmanager
    def deletion(self, cleanup_error=None):
        """Stage multiple removals in one SQL transaction, restoring on rollback.

        Callers may change activity rows in the same transaction. File cleanup
        happens after commit; callers must retain IDs for retry if it fails.
        """
        moved=[]
        staged_ids=[]
        with self.detail_lock:
            try:
                with self.connect() as conn:
                    conn.execute('BEGIN IMMEDIATE')
                    def stage(run_id):
                        run_id=UUID(run_id).hex
                        if conn.execute("SELECT 1 FROM sqlite_master WHERE name='research_sessions'").fetchone():
                            link = conn.execute("SELECT json_extract(manifest,'$.run_metadata.research.session_id') FROM runs WHERE id=?", (run_id,)).fetchone()
                            if link and link[0]:
                                raise ValueError(f'Backtest retained by research session {link[0]}.')
                        if run_id in self.detail_active:
                            raise ValueError('Full detail is being generated for this backtest. Wait for it to finish before deleting.')
                        if conn.execute("SELECT 1 FROM sqlite_master WHERE name='campaign_workflows'").fetchone():
                            if conn.execute("SELECT 1 FROM campaign_workflows WHERE json_extract(payload,'$.run_id')=?", (run_id,)).fetchone():
                                raise ValueError('This backtest is retained by a campaign mechanic validation review and cannot be deleted.')
                        if conn.execute("SELECT 1 FROM sqlite_master WHERE name='campaign_broad_jobs'").fetchone():
                            if conn.execute("SELECT 1 FROM optimization_trials t JOIN campaign_broad_jobs b ON b.job_id=t.optimization_id WHERE json_extract(t.payload,'$.run_id')=?",(run_id,)).fetchone():
                                raise ValueError('This backtest belongs to a retained campaign IS Broad grid and cannot be deleted.')
                            if conn.execute("SELECT 1 FROM runs r JOIN campaign_workflows w ON w.id=json_extract(r.manifest,'$.run_metadata.research.workflow_id') WHERE r.id=? AND json_extract(r.manifest,'$.run_metadata.research.workflow_phase')='is_broad_cost_stress'",(run_id,)).fetchone():
                                raise ValueError('This native cost-stress backtest is retained as IS Broad screening evidence and cannot be deleted.')
                        if conn.execute("SELECT 1 FROM sqlite_master WHERE name='campaign_narrow_jobs'").fetchone():
                            if conn.execute("SELECT 1 FROM optimization_trials t JOIN campaign_narrow_jobs n ON n.job_id=t.optimization_id WHERE json_extract(t.payload,'$.run_id')=?",(run_id,)).fetchone():
                                raise ValueError('This backtest belongs to a retained campaign IS Narrow grid and cannot be deleted.')
                            if conn.execute("SELECT 1 FROM runs WHERE id=? AND json_extract(manifest,'$.run_metadata.research.workflow_phase')='is_narrow_cost_stress'",(run_id,)).fetchone():
                                raise ValueError('This native cost-stress backtest is retained as IS Narrow screening evidence and cannot be deleted.')
                        if conn.execute("SELECT 1 FROM sqlite_master WHERE name='campaign_oos_jobs'").fetchone():
                            if conn.execute("SELECT 1 FROM runs WHERE id=? AND json_extract(manifest,'$.run_metadata.research.workflow_phase') IN ('oos','oos_cost_stress')",(run_id,)).fetchone():
                                raise ValueError('This backtest is retained as campaign OOS assessment evidence and cannot be deleted.')
                        destination=self.root/run_id
                        staged=self.root/('.deleted-'+run_id)
                        exists=conn.execute('SELECT 1 FROM runs WHERE id=?',(run_id,)).fetchone()
                        if destination.is_symlink() or staged.is_symlink():
                            raise OSError('Refusing to delete a backtest directory that is a symbolic link.')
                        if not exists and not staged.exists():return False
                        if exists:
                            # Recover a rename interrupted before its SQL commit.
                            if staged.exists():
                                if destination.exists():raise OSError('Conflicting staged deletion; no report files were removed.')
                                staged.rename(destination)
                            if destination.exists():
                                destination.rename(staged);moved.append((staged,destination))
                        if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='optimization_trial_cache'").fetchone():
                            conn.execute("DELETE FROM optimization_trial_cache WHERE json_extract(payload,'$.row.run_id')=?",(run_id,))
                        conn.execute('DELETE FROM runs WHERE id=?',(run_id,))
                        staged_ids.append(run_id)
                        return True
                    yield conn,stage
            except BaseException:
                for staged,destination in reversed(moved):staged.rename(destination)
                raise
            for run_id in staged_ids:
                staged=self.root/('.deleted-'+run_id)
                if staged.exists():
                    try:shutil.rmtree(staged)
                    except OSError as exc:
                        raise OSError(cleanup_error or f'Backtest removed from the library, but file cleanup failed. Retry Delete for {run_id}.') from exc

    def _rows(self, source: Path, kind: str, *, external=False):
        with source.open(encoding="utf-8", newline="") as stream:
            for ordinal, row in enumerate(csv.DictReader(stream)):
                if kind == "trades":
                    for key in INTEGER_TRADE_FIELDS:
                        row[key] = (None if external and key in ('entry_bar_number', 'exit_bar_number')
                                    and row[key] == '' else int(row[key]))
                    row["exit_deadline_utc"] = row["exit_deadline_utc"] or None
                else:
                    row["trade_number"] = int(row["trade_number"])
                    row["exit_time_utc"] = row["exit_time_utc"] or None
                yield ordinal, json.dumps(row, allow_nan=False)

    def complete(self, run_id: str, report_directory: Path, manifest: dict) -> dict:
        """Commit the catalogue only after all rows and artifacts are saved.

        A crash between the directory rename and SQLite commit may leave an
        unlisted directory, but never a retrievable successful run. Exceptions
        roll back all indexed rows and remove any published directory.
        """
        destination = self.root / run_id
        if destination.exists():
            raise FileExistsError(f"Run artifacts already exist: {run_id}")
        from .market_equity import publish_holding
        if manifest.get("market_benchmark"):
            publish_holding(report_directory, self.root.parent, manifest["market_benchmark"])
        record = json.loads(json.dumps({"id": run_id, **manifest}, default=json_value, allow_nan=False))
        published = False
        try:
            with self.connect() as conn:
                conn.execute("INSERT INTO runs VALUES (?, ?, ?)", (run_id, record["created_at_utc"], json.dumps(record)))
                for kind, table in (("trades", "run_trades"), ("equity", "run_equity")):
                    options = dict(external=True) if record.get('run_metadata', {}).get('source', {}).get('kind') == 'external_trade_export' else {}
                    conn.executemany(f"INSERT INTO {table} VALUES (?, ?, ?)", (
                        (run_id, ordinal, payload) for ordinal, payload in self._rows(report_directory / f"{kind}.csv", kind, **options)
                    ))
                report_directory.rename(destination)
                published = True
        except BaseException:
            if published:
                shutil.rmtree(destination)
            raise
        return record

    def get(self, run_id: str) -> dict | None:
        with self.connect() as conn:
            row = conn.execute("SELECT manifest FROM runs WHERE id=?", (run_id,)).fetchone()
        return self._with_drawdown(json.loads(row[0])) if row else None

    def _with_drawdown(self, record):
        """One-time catalogue enrichment; stream outside the DB connection."""
        if not {"max_drawdown_amount", "max_drawdown_pct", "max_drawdown_duration_seconds"} <= record["summary"].keys():
            record.update(saved_drawdown(self.root / record["id"], record))
            record = json.loads(json.dumps(record, default=json_value, allow_nan=False))
            with self.connect() as conn:
                conn.execute("UPDATE runs SET manifest=? WHERE id=?", (json.dumps(record), record["id"]))
        return record

    def list(self, offset: int, limit: int) -> dict:
        with self.connect() as conn:
            total = conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0]
            rows = conn.execute("SELECT manifest FROM runs ORDER BY created_at DESC, id LIMIT ? OFFSET ?", (limit, offset)).fetchall()
        return {"items": [self._with_drawdown(json.loads(row[0])) for row in rows], "offset": offset, "limit": limit, "total": total}

    def page(self, run_id: str, kind: str, offset: int, limit: int) -> dict | None:
        record = self.get(run_id)
        if record is None:
            return None
        table = {"trades": "run_trades", "equity": "run_equity"}[kind]
        with self.connect() as conn:
            rows = conn.execute(f"SELECT payload FROM {table} WHERE run_id=? AND ordinal>=? ORDER BY ordinal LIMIT ?",
                                (run_id, offset, limit)).fetchall()
        total = record["summary"]["trades_taken"] + (1 if kind == "equity" else 0)
        return {"items": [json.loads(row[0]) for row in rows], "offset": offset, "limit": limit, "total": total}
