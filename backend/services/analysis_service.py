"""Service layer bridging ProjectManager, JobManager, and real Audio Engines."""

from __future__ import annotations

import time
from typing import Any

import numpy as np
import pyloudnorm as pyln

from backend.core.utils import cache_key, new_id
from backend.project_manager.manager import ProjectManager
from backend.task_manager.manager import JobContext, JobManager
from engines.common import audio_io
from engines.music_intelligence import librosa_engine
from schemas.music import AnalysisResult


def register_default_jobs(jm: JobManager, pm: ProjectManager) -> None:
    """Register real local analysis job handlers."""

    def handle_music_intelligence(params: dict[str, Any], ctx: JobContext) -> dict[str, Any]:
        project_id = params["project_id"]
        version_id = params["audio_version_id"]
        config = params.get("config") or {"melody": True, "bassline": True, "structure": True}
        force = bool(params.get("force", False))

        proj = pm.get(project_id)
        ver = proj.get_version(version_id)
        ck = cache_key(ver["sha256"], librosa_engine.ENGINE_ID, librosa_engine.ENGINE_VERSION, config)

        if not force:
            cached = proj.cached_analysis(ck)
            if cached is not None:
                ctx.report(1.0, "Loaded from analysis cache")
                return {"cached": True, "analysis": cached}

        audio_path = proj.path(ver["relative_path"])
        t0 = time.perf_counter()
        ctx.report(0.05, "Loading audio")
        y_full, sr = audio_io.load(audio_path, mono=False)

        # Real loudness, clipping & stereo correlation
        ctx.report(0.10, "Measuring loudness & stereo")
        meter = pyln.Meter(sr)
        lufs = float(meter.integrated_loudness(y_full)) if y_full.shape[0] > sr * 0.4 else None
        peak = float(np.max(np.abs(y_full))) if y_full.size else 0.0
        peak_dbfs = round(20.0 * np.log10(max(peak, 1e-12)), 2)
        clipped = int(np.sum(np.abs(y_full) >= 0.999))
        stereo_corr = (
            round(float(np.corrcoef(y_full[:, 0], y_full[:, 1])[0, 1]), 4)
            if y_full.shape[1] >= 2 and np.std(y_full[:, 0]) > 0 and np.std(y_full[:, 1]) > 0
            else None
        )

        def on_progress(p: float, msg: str) -> None:
            ctx.report(0.15 + 0.80 * p, msg)

        mi_data = librosa_engine.analyze(y_full, sr, config=config, progress=on_progress)
        mi_data["loudness"] = {
            "integrated_lufs": round(lufs, 2) if lufs is not None and np.isfinite(lufs) else None,
            "sample_peak_dbfs": peak_dbfs,
            "clipped_samples": clipped,
            "stereo_correlation": stereo_corr,
        }

        warnings = list(mi_data.pop("warnings", []))
        if clipped > 10:
            warnings.append(f"Detected {clipped} samples at/near 0 dBFS (possible clipping)")
        if stereo_corr is not None and stereo_corr < 0.0:
            warnings.append(f"Negative stereo correlation ({stereo_corr}): mono phase cancellation risk")

        elapsed = round(time.perf_counter() - t0, 3)
        res = AnalysisResult(
            id=new_id("an_"),
            audio_version_id=version_id,
            analysis_type="music_intelligence",
            engine_id=librosa_engine.ENGINE_ID,
            engine_version=librosa_engine.ENGINE_VERSION,
            config=config,
            input_hash=ver["sha256"],
            cache_key=ck,
            duration_s=elapsed,
            status="ok",
            confidence=mi_data.get("key", {}).get("confidence"),
            warnings=warnings,
            data=mi_data,
        ).model_dump(mode="json")

        proj.store_analysis(res)
        ctx.report(1.0, "Analysis saved")
        return {"cached": False, "analysis": res}

    jm.register("music_intelligence.analyze", handle_music_intelligence, pool="light")

    def handle_music_theory(params: dict[str, Any], ctx: JobContext) -> dict[str, Any]:
        from engines.music_theory import ENGINE_ID as TH_ID, ENGINE_VERSION as TH_VER, audit_music_theory

        project_id = params["project_id"]
        version_id = params["audio_version_id"]
        genre = str(params.get("genre") or "pop")
        force = bool(params.get("force", False))

        proj = pm.get(project_id)
        ver = proj.get_version(version_id)
        ck = cache_key(ver["sha256"], TH_ID, TH_VER, {"genre": genre})
        if not force:
            cached = proj.cached_analysis(ck)
            if cached is not None:
                ctx.report(1.0, "Loaded theory audit from cache")
                return {"cached": True, "analysis": cached}

        mi = proj.latest_analysis(version_id, "music_intelligence")
        if mi is None:
            ctx.report(0.1, "Running Music Intelligence prerequisite")
            mi_res = handle_music_intelligence(
                {"project_id": project_id, "audio_version_id": version_id,
                 "config": {"melody": True, "bassline": True, "structure": True}},
                ctx,
            )
            mi = mi_res["analysis"]

        t0 = time.perf_counter()
        ctx.report(0.85, "Running Music Theory Doctor rules")
        report = audit_music_theory(mi["data"], genre=genre)
        elapsed = round(time.perf_counter() - t0, 3)

        res = AnalysisResult(
            id=new_id("an_"),
            audio_version_id=version_id,
            analysis_type="music_theory",
            engine_id=TH_ID,
            engine_version=TH_VER,
            config={"genre": genre},
            input_hash=ver["sha256"],
            cache_key=ck,
            duration_s=elapsed,
            status="ok",
            confidence=report["key"].get("confidence"),
            warnings=[],
            data=report,
        ).model_dump(mode="json")

        proj.store_analysis(res)
        ctx.report(1.0, "Theory audit saved")
        return {"cached": False, "analysis": res}

    jm.register("music_theory.audit", handle_music_theory, pool="light")
