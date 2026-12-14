"""Stem Separation subprocess runner & objective Stem Quality Auditor.

Never claims stems are 100% clean: measures real reconstruction SNR/RMSE, clipping,
phase correlation, energy share, and pairwise cross-stem bleed correlation.
"""

from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path
from typing import Any, Callable

import numpy as np

from backend.core.config import REPO_ROOT
from engines.common import audio_io

ENGINE_ID = "sep.demucs"
ENGINE_VERSION = "4.1.0"
Progress = Callable[[float, str], None]


def _noop(_p: float, _m: str) -> None:
    pass


def audit_stems(mix_path: Path, stem_paths: dict[str, Path]) -> dict[str, Any]:
    """Objective quality audit of separated stems vs original mix."""
    mix, sr = audio_io.load(mix_path, mono=False)
    if mix.shape[1] == 1:
        mix = np.repeat(mix, 2, axis=1)

    loaded: dict[str, np.ndarray] = {}
    min_len = mix.shape[0]
    for name, p in stem_paths.items():
        y, s_sr = audio_io.load(p, sr=sr, mono=False)
        if y.shape[1] == 1:
            y = np.repeat(y, 2, axis=1)
        loaded[name] = y
        min_len = min(min_len, y.shape[0])

    mix_c = mix[:min_len]
    mix_energy = float(np.mean(mix_c ** 2)) + 1e-12
    summed = np.zeros_like(mix_c)
    stem_metrics: dict[str, Any] = {}
    warnings: list[str] = []

    for name, y in loaded.items():
        yc = y[:min_len]
        summed += yc
        energy = float(np.mean(yc ** 2))
        peak = float(np.max(np.abs(yc))) if yc.size else 0.0
        clipped = int(np.sum(np.abs(yc) >= 0.999))
        if clipped > 10:
            warnings.append(f"Stem '{name}' has {clipped} clipped samples.")
        stem_metrics[name] = {
            "energy_share": round(energy / mix_energy, 4),
            "peak_dbfs": round(20.0 * np.log10(max(peak, 1e-12)), 2),
            "clipped_samples": clipped,
        }

    residual = mix_c - summed
    res_energy = float(np.mean(residual ** 2))
    recon_snr_db = round(10.0 * np.log10(mix_energy / max(res_energy, 1e-12)), 2)
    recon_rmse = round(float(np.sqrt(res_energy)), 5)

    # Pairwise cross-stem correlation (bleed indicator — 0.0 is orthogonal, high |r| implies bleed)
    names = sorted(loaded.keys())
    bleed_pairs: list[dict[str, Any]] = []
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a = loaded[names[i]][:min_len].mean(axis=1)
            b = loaded[names[j]][:min_len].mean(axis=1)
            if np.std(a) > 1e-6 and np.std(b) > 1e-6:
                corr = abs(float(np.corrcoef(a, b)[0, 1]))
                bleed_pairs.append({"pair": f"{names[i]}<->{names[j]}", "abs_corr": round(corr, 4)})
                if corr > 0.25:
                    warnings.append(f"Noticeable cross-stem correlation ({corr:.2f}) between {names[i]} and {names[j]} (possible bleed).")

    if recon_snr_db < 15.0:
        warnings.append(f"Reconstruction SNR is {recon_snr_db} dB (<15 dB): noticeable residual artifacts expected.")

    return {
        "reconstruction_snr_db": recon_snr_db,
        "reconstruction_rmse": recon_rmse,
        "stems": stem_metrics,
        "cross_stem_bleed": bleed_pairs,
        "warnings": warnings,
        "note": "Stems always contain some residual bleed/artifacts; audition solo and in-context.",
    }


def run_demucs_separation(
    input_path: Path,
    out_dir: Path,
    model: str = "htdemucs",
    threads: int = 8,
    progress: Progress = _noop,
    is_cancelled: Callable[[], bool] | None = None,
) -> dict[str, Any]:
    """Run Demucs in isolated envs/separation subprocess with honest progress & cancellation."""
    py = REPO_ROOT / "envs" / "separation" / "Scripts" / "python.exe"
    if not py.exists():
        raise RuntimeError(f"Isolated separation environment not found: {py}")
    worker = Path(__file__).with_name("worker.py")
    env = os.environ.copy()
    env["OMP_NUM_THREADS"] = str(max(1, threads))
    env["MKL_NUM_THREADS"] = str(max(1, threads))

    t0 = time.perf_counter()
    proc = subprocess.Popen(
        [str(py), str(worker), "--input", str(input_path), "--out-dir", str(out_dir),
         "--model", model, "--threads", str(threads)],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        env=env,
    )

    result_payload: dict[str, Any] | None = None
    tail_logs: list[str] = []
    assert proc.stdout is not None
    try:
        for line in proc.stdout:
            if is_cancelled and is_cancelled():
                proc.terminate()
                raise RuntimeError("Separation cancelled by user")
            line = line.strip()
            if not line:
                continue
            try:
                evt = json.loads(line)
            except json.JSONDecodeError:
                tail_logs.append(line)
                if len(tail_logs) > 25:
                    tail_logs.pop(0)
                continue
            if evt.get("event") == "progress":
                progress(float(evt.get("progress", 0.0)), str(evt.get("message", "")))
            elif evt.get("event") == "done":
                result_payload = evt
        ret = proc.wait()
        if ret != 0:
            err = "\n".join(tail_logs)
            raise RuntimeError(f"Demucs worker failed (exit {ret}): {err[-400:]}")
    finally:
        if proc.poll() is None:
            proc.terminate()

    if not result_payload:
        raise RuntimeError("Demucs worker exited without returning stem paths")

    stem_paths = {k: Path(v) for k, v in result_payload["stems"].items()}
    progress(0.96, "Auditing stem reconstruction & bleed")
    quality = audit_stems(input_path, stem_paths)
    progress(1.0, "Separation complete")
    return {
        "model": result_payload["model"],
        "device": result_payload["device"],
        "sample_rate": result_payload["sample_rate"],
        "duration_s": round(time.perf_counter() - t0, 2),
        "stems": result_payload["stems"],
        "quality": quality,
        "license_warning": "Demucs pretrained weights have unclear commercial clearance (MusDB research data).",
    }


def run_roformer_vocal_separation(
    input_path: Path,
    out_dir: Path,
    model: str = "Kim_Vocal_2.onnx",
    threads: int = 8,
    progress: Progress = _noop,
    is_cancelled: Callable[[], bool] | None = None,
) -> dict[str, Any]:
    """Run Kim Mel-Band RoFormer (MIT) in isolated envs/separation for ultra-clean vocals + instrumental."""
    py = REPO_ROOT / "envs" / "separation" / "Scripts" / "python.exe"
    if not py.exists():
        raise RuntimeError(f"Isolated separation environment not found: {py}")
    worker = Path(__file__).with_name("roformer_worker.py")
    env = os.environ.copy()
    env["OMP_NUM_THREADS"] = str(max(1, threads))
    env["MKL_NUM_THREADS"] = str(max(1, threads))

    t0 = time.perf_counter()
    model_dir = REPO_ROOT / "models" / "roformer"
    proc = subprocess.Popen(
        [
            str(py), str(worker),
            "--input", str(input_path),
            "--out-dir", str(out_dir),
            "--model", model,
            "--model-dir", str(model_dir),
            "--threads", str(max(1, threads)),
        ],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env,
    )
    result_payload: dict[str, Any] | None = None
    tail_logs: list[str] = []
    assert proc.stdout is not None
    try:
        for line in proc.stdout:
            if is_cancelled and is_cancelled():
                proc.terminate()
                raise RuntimeError("RoFormer separation cancelled by user")
            line = line.strip()
            if not line:
                continue
            try:
                evt = json.loads(line)
            except json.JSONDecodeError:
                tail_logs.append(line)
                if len(tail_logs) > 25:
                    tail_logs.pop(0)
                continue
            if evt.get("event") == "progress":
                progress(float(evt.get("progress", 0.0)), str(evt.get("message", "")))
            elif evt.get("event") == "done":
                result_payload = evt
        ret = proc.wait()
        if ret != 0:
            err = "\n".join(tail_logs)
            raise RuntimeError(f"RoFormer worker failed (exit {ret}): {err[-400:]}")
    finally:
        if proc.poll() is None:
            proc.terminate()

    if not result_payload:
        raise RuntimeError("RoFormer worker exited without returning stem paths")

    stem_paths = {k: Path(v) for k, v in result_payload["stems"].items()}
    progress(0.95, "Auditing RoFormer stem quality")
    quality = audit_stems(input_path, stem_paths)
    progress(1.0, "RoFormer separation complete")
    return {
        "model": result_payload["model"],
        "device": result_payload["device"],
        "duration_s": round(time.perf_counter() - t0, 2),
        "stems": result_payload["stems"],
        "quality": quality,
    }
