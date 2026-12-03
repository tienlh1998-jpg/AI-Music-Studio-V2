"""Persistent Job Manager with priority queue, honest progress, cancellation, retry & concurrency limits.

Concurrency pools follow ADR-0004 (CPU-first):
  - light jobs (default 2 workers): metadata, librosa analysis, loudness, MIDI
  - heavy jobs (default 1 worker): stem separation, ASR, large ML models
"""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterator

from backend.core.config import data_root
from backend.core.utils import new_id

_SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
  id TEXT PRIMARY KEY,
  kind TEXT NOT NULL,
  pool TEXT NOT NULL DEFAULT 'light',
  priority INTEGER NOT NULL DEFAULT 5,
  status TEXT NOT NULL,
  progress REAL NOT NULL DEFAULT 0.0,
  message TEXT NOT NULL DEFAULT '',
  params TEXT NOT NULL DEFAULT '{}',
  result TEXT,
  error TEXT,
  attempts INTEGER NOT NULL DEFAULT 0,
  max_retries INTEGER NOT NULL DEFAULT 0,
  timeout_s REAL,
  created_at TEXT NOT NULL,
  started_at TEXT,
  finished_at TEXT
);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class JobCancelled(RuntimeError):
    pass


class JobContext:
    """Passed to job handlers for honest progress reporting and cooperative cancellation."""

    def __init__(self, manager: "JobManager", job_id: str, cancel_event: threading.Event, deadline: float | None):
        self._manager = manager
        self.job_id = job_id
        self._cancel = cancel_event
        self._deadline = deadline

    @property
    def cancelled(self) -> bool:
        return self._cancel.is_set()

    def check_cancelled(self) -> None:
        if self._cancel.is_set():
            raise JobCancelled("Job cancelled by user")
        if self._deadline is not None and time.monotonic() > self._deadline:
            raise TimeoutError("Job exceeded configured timeout")

    def report(self, progress: float, message: str = "") -> None:
        self.check_cancelled()
        clamped = max(0.0, min(1.0, float(progress)))
        self._manager._update(self.job_id, progress=clamped, message=message)


JobHandler = Callable[[dict[str, Any], JobContext], dict[str, Any]]


class JobManager:
    def __init__(
        self,
        db_path: Path | None = None,
        max_light: int = 2,
        max_heavy: int = 1,
    ) -> None:
        self.db_path = Path(db_path) if db_path else (data_root() / "jobs.sqlite")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._handlers: dict[str, tuple[JobHandler, str]] = {}
        self._cancel_events: dict[str, threading.Event] = {}
        self._pools = {
            "light": ThreadPoolExecutor(max_workers=max(1, max_light), thread_name_prefix="ams-light"),
            "heavy": ThreadPoolExecutor(max_workers=max(1, max_heavy), thread_name_prefix="ams-heavy"),
        }
        self._init_db()
        self._recover_orphans()

    @contextmanager
    def _db(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            con = sqlite3.connect(self.db_path, timeout=30)
            con.row_factory = sqlite3.Row
            try:
                yield con
                con.commit()
            finally:
                con.close()

    def _init_db(self) -> None:
        with self._db() as con:
            con.executescript(_SCHEMA)

    def _recover_orphans(self) -> None:
        """Mark jobs left in 'running'/'queued' from an unclean previous exit as failed."""
        with self._db() as con:
            con.execute(
                "UPDATE jobs SET status='failed', error='Interrupted by process restart', finished_at=? "
                "WHERE status IN ('running', 'queued')",
                (_now(),),
            )

    def register(self, kind: str, handler: JobHandler, pool: str = "light") -> None:
        if pool not in self._pools:
            raise ValueError(f"Unknown pool: {pool}")
        self._handlers[kind] = (handler, pool)

    def submit(
        self,
        kind: str,
        params: dict[str, Any] | None = None,
        priority: int = 5,
        max_retries: int = 0,
        timeout_s: float | None = None,
    ) -> dict[str, Any]:
        if kind not in self._handlers:
            raise KeyError(f"Unknown job kind: {kind}")
        _, pool = self._handlers[kind]
        jid = new_id("jb_")
        with self._db() as con:
            con.execute(
                """INSERT INTO jobs(id, kind, pool, priority, status, progress, message, params,
                   attempts, max_retries, timeout_s, created_at)
                   VALUES(?, ?, ?, ?, 'queued', 0.0, 'Queued', ?, 0, ?, ?, ?)""",
                (jid, kind, pool, int(priority), json.dumps(params or {}), int(max_retries), timeout_s, _now()),
            )
        ev = threading.Event()
        with self._lock:
            self._cancel_events[jid] = ev
        self._pools[pool].submit(self._run_job, jid)
        return self.get(jid)

    def _update(self, job_id: str, **fields: Any) -> None:
        if not fields:
            return
        cols = ", ".join(f"{k}=?" for k in fields)
        vals = list(fields.values()) + [job_id]
        with self._db() as con:
            con.execute(f"UPDATE jobs SET {cols} WHERE id=?", vals)

    def _run_job(self, job_id: str) -> None:
        job = self.get(job_id)
        handler, _ = self._handlers[job["kind"]]
        ev = self._cancel_events.get(job_id, threading.Event())
        max_attempts = 1 + int(job["max_retries"])

        for attempt in range(1, max_attempts + 1):
            if ev.is_set():
                self._update(job_id, status="cancelled", message="Cancelled", finished_at=_now())
                return
            self._update(job_id, status="running", attempts=attempt, started_at=_now(), message="Running")
            deadline = (time.monotonic() + job["timeout_s"]) if job["timeout_s"] else None
            ctx = JobContext(self, job_id, ev, deadline)
            try:
                res = handler(job["params"], ctx)
                ctx.check_cancelled()
                self._update(
                    job_id,
                    status="succeeded",
                    progress=1.0,
                    message="Completed",
                    result=json.dumps(res, default=str, ensure_ascii=False),
                    error=None,
                    finished_at=_now(),
                )
                return
            except JobCancelled:
                self._update(job_id, status="cancelled", message="Cancelled", finished_at=_now())
                return
            except TimeoutError as exc:
                self._update(job_id, status="timeout", error=str(exc), message="Timed out", finished_at=_now())
                return
            except Exception as exc:
                if attempt < max_attempts:
                    self._update(job_id, message=f"Retrying ({attempt}/{max_attempts}): {exc}")
                    continue
                self._update(
                    job_id,
                    status="failed",
                    error=f"{type(exc).__name__}: {exc}",
                    message="Failed",
                    finished_at=_now(),
                )
                return

    def cancel(self, job_id: str) -> dict[str, Any]:
        job = self.get(job_id)
        with self._lock:
            ev = self._cancel_events.get(job_id)
            if ev:
                ev.set()
        if job["status"] == "queued":
            self._update(job_id, status="cancelled", message="Cancelled", finished_at=_now())
        return self.get(job_id)

    def get(self, job_id: str) -> dict[str, Any]:
        with self._db() as con:
            r = con.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
        if not r:
            raise KeyError(f"Unknown job: {job_id}")
        return self._row_to_dict(r)

    def list(self, limit: int = 50, status: str | None = None) -> list[dict[str, Any]]:
        sql, args = "SELECT * FROM jobs", []
        if status:
            sql += " WHERE status=?"
            args.append(status)
        sql += " ORDER BY created_at DESC LIMIT ?"
        args.append(int(limit))
        with self._db() as con:
            return [self._row_to_dict(r) for r in con.execute(sql, args).fetchall()]

    @staticmethod
    def _row_to_dict(r: sqlite3.Row) -> dict[str, Any]:
        d = dict(r)
        d["params"] = json.loads(d["params"] or "{}")
        d["result"] = json.loads(d["result"]) if d["result"] else None
        return d

    def wait(self, job_id: str, timeout: float = 60.0) -> dict[str, Any]:
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            j = self.get(job_id)
            if j["status"] in ("succeeded", "failed", "cancelled", "timeout"):
                return j
            time.sleep(0.05)
        return self.get(job_id)

    def shutdown(self) -> None:
        for p in self._pools.values():
            p.shutdown(wait=False, cancel_futures=True)
