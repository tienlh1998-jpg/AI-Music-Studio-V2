"""Service layer bridging ProjectManager, JobManager, and real Audio Engines."""

from __future__ import annotations

import time
from pathlib import Path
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

    def handle_vocal_analyze(params: dict[str, Any], ctx: JobContext) -> dict[str, Any]:
        from engines.vocal import ENGINE_ID as V_ID, ENGINE_VERSION as V_VER, analyze_vocal

        project_id = params["project_id"]
        version_id = params["audio_version_id"]
        force = bool(params.get("force", False))

        proj = pm.get(project_id)
        ver = proj.get_version(version_id)
        ck = cache_key(ver["sha256"], V_ID, V_VER, {})
        if not force:
            cached = proj.cached_analysis(ck)
            if cached is not None:
                ctx.report(1.0, "Loaded vocal analysis from cache")
                return {"cached": True, "analysis": cached}

        t0 = time.perf_counter()
        y, sr = audio_io.load(proj.path(ver["relative_path"]), mono=True)
        vdata = analyze_vocal(y, sr, progress=lambda p, m: ctx.report(p, m))
        warnings = list(vdata.pop("warnings", []))
        res = AnalysisResult(
            id=new_id("an_"),
            audio_version_id=version_id,
            analysis_type="vocal",
            engine_id=V_ID,
            engine_version=V_VER,
            config={},
            input_hash=ver["sha256"],
            cache_key=ck,
            duration_s=round(time.perf_counter() - t0, 3),
            status="ok",
            confidence=vdata.get("voiced_ratio"),
            warnings=warnings,
            data=vdata,
        ).model_dump(mode="json")
        proj.store_analysis(res)
        ctx.report(1.0, "Vocal analysis saved")
        return {"cached": False, "analysis": res}

    jm.register("vocal.analyze", handle_vocal_analyze, pool="light")

    def handle_separation(params: dict[str, Any], ctx: JobContext) -> dict[str, Any]:
        from engines.separation import ENGINE_ID as S_ID, ENGINE_VERSION as S_VER, run_demucs_separation

        project_id = params["project_id"]
        version_id = params["audio_version_id"]
        model = str(params.get("model") or "htdemucs")
        threads = int(params.get("threads") or 8)

        proj = pm.get(project_id)
        ver = proj.get_version(version_id)
        src_path = proj.path(ver["relative_path"])
        out_dir = proj.derived_path(f"stems_{ver['id']}_{model}")

        sep_res = run_demucs_separation(
            src_path,
            out_dir,
            model=model,
            threads=threads,
            progress=lambda p, m: ctx.report(p, m),
            is_cancelled=lambda: ctx.cancelled,
        )
        registered_stems: dict[str, Any] = {}
        for stem_name, stem_path_str in sep_res["stems"].items():
            sv = proj.add_derived_version(
                parent_version_id=version_id,
                file_path=Path(stem_path_str),
                processing=[{"op": "stem_separation", "engine": S_ID, "model": model, "stem": stem_name}],
                label=f"stem:{stem_name}",
                asset_kind="stem",
                asset_name=f"{ver['asset_name']} [{stem_name}]",
            )
            registered_stems[stem_name] = sv

        ck = cache_key(ver["sha256"], S_ID, S_VER, {"model": model})
        res = AnalysisResult(
            id=new_id("an_"),
            audio_version_id=version_id,
            analysis_type="stem_separation",
            engine_id=S_ID,
            engine_version=S_VER,
            model_version=model,
            config={"model": model},
            input_hash=ver["sha256"],
            cache_key=ck,
            duration_s=sep_res["duration_s"],
            status="ok",
            confidence=None,
            warnings=sep_res["quality"]["warnings"] + [sep_res["license_warning"]],
            data={"stems": registered_stems, "quality": sep_res["quality"], "device": sep_res["device"]},
        ).model_dump(mode="json")
        proj.store_analysis(res)
        return {"analysis": res}

    jm.register("separation.demucs", handle_separation, pool="heavy")

    def handle_roformer_separation(params: dict[str, Any], ctx: JobContext) -> dict[str, Any]:
        from engines.separation.runner import run_roformer_vocal_separation

        project_id = params["project_id"]
        version_id = params["audio_version_id"]
        model = str(params.get("model") or "model_mel_band_roformer_ep_3005_sdr_11.4360.ckpt")
        threads = int(params.get("threads") or 8)

        proj = pm.get(project_id)
        ver = proj.get_version(version_id)
        out_dir = proj.derived_path(f"roformer_{ver['id']}")
        sep_res = run_roformer_vocal_separation(
            proj.path(ver["relative_path"]), out_dir, model=model, threads=threads,
            progress=lambda p, m: ctx.report(p, m), is_cancelled=lambda: ctx.cancelled,
        )
        registered: dict[str, Any] = {}
        for stem_name, stem_path_str in sep_res["stems"].items():
            sv = proj.add_derived_version(
                parent_version_id=version_id,
                file_path=Path(stem_path_str),
                processing=[{"op": "roformer_separation", "model": model, "stem": stem_name}],
                label=f"stem:{stem_name}_roformer",
                asset_kind="stem",
                asset_name=f"{ver['asset_name']} [{stem_name} RoFormer]",
            )
            registered[stem_name] = sv
        ck = cache_key(ver["sha256"], "sep.roformer_vocal", "0.49.1", {"model": model})
        res = AnalysisResult(
            id=new_id("an_"),
            audio_version_id=version_id,
            analysis_type="stem_separation",
            engine_id="sep.roformer_vocal",
            engine_version="0.49.1",
            model_version=model,
            config={"model": model},
            input_hash=ver["sha256"],
            cache_key=ck,
            duration_s=sep_res["duration_s"],
            status="ok",
            confidence=None,
            warnings=sep_res["quality"]["warnings"],
            data={"stems": registered, "quality": sep_res["quality"], "device": sep_res["device"]},
        ).model_dump(mode="json")
        proj.store_analysis(res)
        return {"analysis": res}

    jm.register("separation.roformer", handle_roformer_separation, pool="heavy")

    def handle_polyphonic_midi(params: dict[str, Any], ctx: JobContext) -> dict[str, Any]:
        from engines.transcription import transcribe_audio_to_midi

        project_id = params["project_id"]
        version_id = params["audio_version_id"]
        proj = pm.get(project_id)
        ver = proj.get_version(version_id)
        fname = f"{ver['id']}_polyphonic.mid"
        out_mid = proj.path(f"exports/{fname}")
        res = transcribe_audio_to_midi(
            proj.path(ver["relative_path"]), out_mid, progress=lambda p, m: ctx.report(p, m),
        )
        res["download_url"] = f"/projects/{project_id}/exports/{fname}"
        return res

    jm.register("transcription.basic_pitch", handle_polyphonic_midi, pool="heavy")
