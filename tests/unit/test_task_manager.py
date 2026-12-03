"""Unit tests for the persistent Job Manager (T-102)."""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from backend.task_manager import JobContext, JobManager


def test_job_lifecycle_progress_retry_cancel_and_persistence(tmp_path: Path) -> None:
    db = tmp_path / "jobs.sqlite"
    jm = JobManager(db_path=db, max_light=2, max_heavy=1)
    try:
        # 1. Success with honest progress reporting
        def work(params: dict, ctx: JobContext) -> dict:
            ctx.report(0.4, "Step 1")
            ctx.report(0.8, "Step 2")
            return {"doubled": params["x"] * 2}

        jm.register("demo.work", work, pool="light")
        j = jm.submit("demo.work", {"x": 21})
        done = jm.wait(j["id"], timeout=10)
        assert done["status"] == "succeeded"
        assert done["progress"] == 1.0
        assert done["result"] == {"doubled": 42}

        # 2. Retry succeeds on 2nd attempt
        calls = {"n": 0}

        def flaky(_params: dict, _ctx: JobContext) -> dict:
            calls["n"] += 1
            if calls["n"] == 1:
                raise RuntimeError("transient glitch")
            return {"ok": True}

        jm.register("demo.flaky", flaky)
        j2 = jm.submit("demo.flaky", max_retries=1)
        done2 = jm.wait(j2["id"], timeout=10)
        assert done2["status"] == "succeeded"
        assert done2["attempts"] == 2

        # 3. Cooperative cancellation
        def slow(_params: dict, ctx: JobContext) -> dict:
            for i in range(50):
                ctx.report(i / 50.0, f"tick {i}")
                time.sleep(0.05)
            return {}

        jm.register("demo.slow", slow)
        j3 = jm.submit("demo.slow")
        time.sleep(0.15)
        jm.cancel(j3["id"])
        done3 = jm.wait(j3["id"], timeout=10)
        assert done3["status"] == "cancelled"

        # 4. Timeout
        j4 = jm.submit("demo.slow", timeout_s=0.12)
        done4 = jm.wait(j4["id"], timeout=10)
        assert done4["status"] == "timeout"

        # 5. Error capture
        def boom(_params: dict, _ctx: JobContext) -> dict:
            raise ValueError("bad input")

        jm.register("demo.boom", boom)
        j5 = jm.submit("demo.boom")
        done5 = jm.wait(j5["id"], timeout=10)
        assert done5["status"] == "failed"
        assert "bad input" in (done5["error"] or "")

        with pytest.raises(KeyError):
            jm.submit("unknown.kind")
    finally:
        jm.shutdown()

    # 6. Persistence across restart
    jm2 = JobManager(db_path=db)
    try:
        persisted = jm2.get(j["id"])
        assert persisted["status"] == "succeeded"
        assert persisted["result"] == {"doubled": 42}
    finally:
        jm2.shutdown()
