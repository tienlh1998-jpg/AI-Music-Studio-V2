"""Permissive-licensed DSP Mixing & Mastering Engine (ADR-0003: SciPy + NumPy + pyloudnorm).

Strictly distinguishes Sample Peak (dBFS) from True Peak (4x oversampled dBTP).
Never overwrites source audio; measures exact before/after metrics for A/B verification.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pyloudnorm as pyln
from scipy.signal import butter, resample_poly, sosfilt, sosfiltfilt

from engines.common import audio_io

ENGINE_ID = "dsp.scipy_chain"
ENGINE_VERSION = "0.1.0"

PRESETS: dict[str, list[dict[str, Any]]] = {
    "suno_de_artifact_warm_-14": [
        {"processor": "highpass", "params": {"freq_hz": 32.0}},
        {"processor": "lowpass", "params": {"freq_hz": 16200.0}},
        {"processor": "eq_peak", "params": {"freq_hz": 280.0, "gain_db": -1.6, "q": 1.3}},
        {"processor": "eq_peak", "params": {"freq_hz": 3100.0, "gain_db": 0.9, "q": 1.0}},
        {"processor": "de_harsh", "params": {"amount": 0.55}},
        {"processor": "tape_warmth", "params": {"drive": 1.25, "mix": 0.25}},
        {"processor": "compressor", "params": {"threshold_db": -18.0, "ratio": 1.9, "makeup_db": 0.8}},
        {"processor": "loudness_normalize", "params": {"target_lufs": -14.0}},
        {"processor": "true_peak_limiter", "params": {"ceiling_dbfs": -1.0}},
    ],
    "suno_de_artifact_ballad_-16": [
        {"processor": "highpass", "params": {"freq_hz": 30.0}},
        {"processor": "lowpass", "params": {"freq_hz": 16500.0}},
        {"processor": "eq_peak", "params": {"freq_hz": 270.0, "gain_db": -1.4, "q": 1.2}},
        {"processor": "de_harsh", "params": {"amount": 0.5}},
        {"processor": "tape_warmth", "params": {"drive": 1.2, "mix": 0.22}},
        {"processor": "compressor", "params": {"threshold_db": -20.0, "ratio": 1.6, "makeup_db": 0.5}},
        {"processor": "loudness_normalize", "params": {"target_lufs": -16.0}},
        {"processor": "true_peak_limiter", "params": {"ceiling_dbfs": -1.0}},
    ],
    "streaming_balanced_-14": [
        {"processor": "highpass", "params": {"freq_hz": 30.0}},
        {"processor": "eq_peak", "params": {"freq_hz": 250.0, "gain_db": -1.0, "q": 1.2}},
        {"processor": "eq_peak", "params": {"freq_hz": 3200.0, "gain_db": 1.0, "q": 1.0}},
        {"processor": "compressor", "params": {"threshold_db": -18.0, "ratio": 2.0, "makeup_db": 1.0}},
        {"processor": "loudness_normalize", "params": {"target_lufs": -14.0}},
        {"processor": "true_peak_limiter", "params": {"ceiling_dbfs": -1.0}},
    ],
    "ballad_dynamic_-16": [
        {"processor": "highpass", "params": {"freq_hz": 28.0}},
        {"processor": "compressor", "params": {"threshold_db": -20.0, "ratio": 1.6, "makeup_db": 0.5}},
        {"processor": "loudness_normalize", "params": {"target_lufs": -16.0}},
        {"processor": "true_peak_limiter", "params": {"ceiling_dbfs": -1.0}},
    ],
    "vocal_clean_mix": [
        {"processor": "highpass", "params": {"freq_hz": 85.0}},
        {"processor": "eq_peak", "params": {"freq_hz": 300.0, "gain_db": -2.0, "q": 1.4}},
        {"processor": "eq_peak", "params": {"freq_hz": 4500.0, "gain_db": 1.8, "q": 1.2}},
        {"processor": "eq_peak", "params": {"freq_hz": 7200.0, "gain_db": -1.8, "q": 2.5}},
        {"processor": "compressor", "params": {"threshold_db": -20.0, "ratio": 3.0, "makeup_db": 2.0}},
        {"processor": "true_peak_limiter", "params": {"ceiling_dbfs": -1.0}},
    ],
}


def _to_stereo(y: np.ndarray) -> np.ndarray:
    if y.ndim == 1:
        return np.stack([y, y], axis=1)
    if y.shape[1] == 1:
        return np.repeat(y, 2, axis=1)
    return y[:, :2]


def _true_peak_linear(y: np.ndarray) -> float:
    """4x oversampled ITU-R BS.1770 true-peak estimate."""
    if y.size == 0:
        return 0.0
    up = resample_poly(y, 4, 1, axis=0)
    return float(np.max(np.abs(up)))


def measure_master(y: np.ndarray, sr: int) -> dict[str, Any]:
    """Objective mastering & mixing telemetry (LUFS, True Peak dBTP, Sample Peak, Crest, Stereo)."""
    ys = _to_stereo(y).astype(np.float64)
    meter = pyln.Meter(sr)
    lufs = float(meter.integrated_loudness(ys)) if len(ys) > sr * 0.4 else None
    sp = float(np.max(np.abs(ys))) if ys.size else 0.0
    tp = _true_peak_linear(ys)
    rms = float(np.sqrt(np.mean(ys ** 2))) if ys.size else 0.0
    sp_db = round(20.0 * np.log10(max(sp, 1e-12)), 2)
    tp_db = round(20.0 * np.log10(max(tp, 1e-12)), 2)
    rms_db = round(20.0 * np.log10(max(rms, 1e-12)), 2)
    crest_db = round(sp_db - rms_db, 2)
    clipped = int(np.sum(np.abs(ys) >= 0.999))
    corr = (
        round(float(np.corrcoef(ys[:, 0], ys[:, 1])[0, 1]), 4)
        if np.std(ys[:, 0]) > 1e-9 and np.std(ys[:, 1]) > 1e-9
        else 1.0
    )
    return {
        "integrated_lufs": round(lufs, 2) if lufs is not None and np.isfinite(lufs) else None,
        "true_peak_dbtp": tp_db,
        "sample_peak_dbfs": sp_db,
        "rms_dbfs": rms_db,
        "crest_factor_db": crest_db,
        "clipped_samples": clipped,
        "stereo_correlation": corr,
        "mono_compatible": corr >= 0.0,
    }


def _biquad_peak(sr: int, freq: float, gain_db: float, q: float = 1.0) -> np.ndarray:
    """RBJ Audio EQ Cookbook peaking EQ biquad returned as SOS (1, 6)."""
    freq = max(20.0, min(sr * 0.45, float(freq)))
    q = max(0.2, min(12.0, float(q)))
    A = 10.0 ** (float(gain_db) / 40.0)
    w0 = 2.0 * np.pi * freq / sr
    alpha = np.sin(w0) / (2.0 * q)
    b0 = 1.0 + alpha * A
    b1 = -2.0 * np.cos(w0)
    b2 = 1.0 - alpha * A
    a0 = 1.0 + alpha / A
    a1 = -2.0 * np.cos(w0)
    a2 = 1.0 - alpha / A
    return np.array([[b0 / a0, b1 / a0, b2 / a0, 1.0, a1 / a0, a2 / a0]], dtype=np.float64)


def _apply_compressor(y: np.ndarray, sr: int, threshold_db: float = -18.0, ratio: float = 2.5,
                      attack_ms: float = 10.0, release_ms: float = 120.0, makeup_db: float = 0.0) -> np.ndarray:
    """Block-envelope feed-forward dynamics compressor."""
    mono = np.max(np.abs(y), axis=1)
    hop = max(1, int(sr * 0.005))  # 5 ms envelope blocks
    n_blocks = int(np.ceil(len(mono) / hop))
    env = np.zeros(n_blocks, dtype=np.float64)
    a_coef = np.exp(-hop / max(1.0, sr * attack_ms / 1000.0))
    r_coef = np.exp(-hop / max(1.0, sr * release_ms / 1000.0))
    cur = 0.0
    for i in range(n_blocks):
        seg = mono[i * hop:(i + 1) * hop]
        pk = float(np.sqrt(np.mean(seg ** 2))) if len(seg) else 0.0
        cur = a_coef * cur + (1.0 - a_coef) * pk if pk > cur else r_coef * cur + (1.0 - r_coef) * pk
        env[i] = cur
    env_db = 20.0 * np.log10(np.maximum(env, 1e-9))
    over = np.maximum(0.0, env_db - float(threshold_db))
    gr_db = -over * (1.0 - 1.0 / max(1.0, float(ratio))) + float(makeup_db)
    gain_blocks = 10.0 ** (gr_db / 20.0)
    gain = np.repeat(gain_blocks, hop)[:len(y)]
    return y * gain[:, None]


def _apply_true_peak_limiter(y: np.ndarray, ceiling_dbfs: float = -1.0) -> np.ndarray:
    """Soft-clip + iterative 4x oversampled true-peak ceiling limiter."""
    ceil_lin = float(10.0 ** (min(-0.1, float(ceiling_dbfs)) / 20.0))
    out = y.copy()
    # Soft tanh knee above 92% of ceiling to avoid harsh hard-clipping
    knee = ceil_lin * 0.92
    over = np.abs(out) > knee
    if np.any(over):
        excess = (np.abs(out[over]) - knee) / max(ceil_lin - knee, 1e-6)
        out[over] = np.sign(out[over]) * (knee + (ceil_lin - knee) * np.tanh(excess))
    # Verify 4x oversampled true peak and apply safety attenuation if inter-sample peaks exceed ceiling
    tp = _true_peak_linear(out)
    if tp > ceil_lin:
        out *= (ceil_lin * 0.995) / tp
    return out


def _apply_de_harsh(y: np.ndarray, sr: int, amount: float = 0.5) -> np.ndarray:
    """Dynamic high-mid de-harsher targeting 6.0-10.5kHz metallic AI artifacts."""
    amount = max(0.0, min(1.0, float(amount)))
    if amount <= 0.01 or sr < 24000:
        return y
    sos = butter(4, [6000.0, min(10500.0, sr * 0.44)], btype="band", fs=sr, output="sos")
    band = sosfilt(sos, y, axis=0)
    env = np.max(np.abs(band), axis=1)
    hop = max(1, int(sr * 0.005))
    n_blocks = int(np.ceil(len(env) / hop))
    duck = np.ones(n_blocks, dtype=np.float64)
    thresh_db = -28.0
    max_cut_db = -6.0 * amount
    for i in range(n_blocks):
        seg = env[i * hop:(i + 1) * hop]
        db = 20.0 * np.log10(max(float(np.sqrt(np.mean(seg ** 2))) if len(seg) else 0.0, 1e-9))
        if db > thresh_db:
            over = min(1.0, (db - thresh_db) / 14.0)
            duck[i] = float(10.0 ** ((max_cut_db * over) / 20.0))
    gain = np.repeat(duck, hop)[:len(y)]
    return (y - band) + band * gain[:, None]


def _apply_tape_warmth(y: np.ndarray, drive: float = 1.25, mix: float = 0.25) -> np.ndarray:
    """Subtle analog tape soft-saturation to smooth cold digital transients."""
    drive = max(1.0, min(2.5, float(drive)))
    mix = max(0.0, min(0.6, float(mix)))
    sat = np.tanh(y * drive) / np.tanh(drive)
    return y * (1.0 - mix) + sat * mix


def apply_step(y: np.ndarray, sr: int, step: dict[str, Any]) -> np.ndarray:
    if step.get("bypass"):
        return y
    proc = step.get("processor")
    p = step.get("params") or {}
    if proc == "gain":
        return y * float(10.0 ** (max(-48.0, min(24.0, float(p.get("db", 0.0)))) / 20.0))
    if proc == "highpass":
        sos = butter(4, max(15.0, min(sr * 0.4, float(p.get("freq_hz", 30.0)))), btype="high", fs=sr, output="sos")
        return sosfiltfilt(sos, y, axis=0)
    if proc == "lowpass":
        sos = butter(4, max(100.0, min(sr * 0.45, float(p.get("freq_hz", 16000.0)))), btype="low", fs=sr, output="sos")
        return sosfiltfilt(sos, y, axis=0)
    if proc == "eq_peak":
        sos = _biquad_peak(sr, float(p.get("freq_hz", 1000.0)), float(p.get("gain_db", 0.0)), float(p.get("q", 1.0)))
        return sosfilt(sos, y, axis=0)
    if proc == "compressor":
        return _apply_compressor(
            y, sr,
            threshold_db=float(p.get("threshold_db", -18.0)),
            ratio=float(p.get("ratio", 2.0)),
            attack_ms=float(p.get("attack_ms", 10.0)),
            release_ms=float(p.get("release_ms", 120.0)),
            makeup_db=float(p.get("makeup_db", 0.0)),
        )
    if proc == "stereo_width":
        width = max(0.0, min(1.8, float(p.get("width", 1.0))))
        mid = 0.5 * (y[:, 0] + y[:, 1])
        side = 0.5 * (y[:, 0] - y[:, 1]) * width
        return np.stack([mid + side, mid - side], axis=1)
    if proc == "loudness_normalize":
        target = max(-28.0, min(-6.0, float(p.get("target_lufs", -14.0))))
        meter = pyln.Meter(sr)
        if len(y) > sr * 0.4:
            cur = float(meter.integrated_loudness(y))
            if np.isfinite(cur):
                return pyln.normalize.loudness(y, cur, target)
        return y
    if proc == "de_harsh":
        return _apply_de_harsh(y, sr, amount=float(p.get("amount", 0.5)))
    if proc == "tape_warmth":
        return _apply_tape_warmth(y, drive=float(p.get("drive", 1.25)), mix=float(p.get("mix", 0.25)))
    if proc == "true_peak_limiter":
        return _apply_true_peak_limiter(y, ceiling_dbfs=float(p.get("ceiling_dbfs", -1.0)))
    raise ValueError(f"Unknown DSP processor: {proc}")


def propose_mix_chain(before_metrics: dict[str, Any], target_lufs: float = -14.0) -> list[dict[str, Any]]:
    """Propose safe, evidence-grounded DSP chain parameters from real measurements."""
    steps: list[dict[str, Any]] = [{"processor": "highpass", "params": {"freq_hz": 30.0}}]
    corr = before_metrics.get("stereo_correlation")
    if isinstance(corr, (int, float)) and corr < 0.2:
        steps.append({"processor": "stereo_width", "params": {"width": 0.5}})
    crest = before_metrics.get("crest_factor_db")
    if isinstance(crest, (int, float)) and crest > 14.0:
        steps.append({"processor": "compressor", "params": {"threshold_db": -18.0, "ratio": 2.0, "makeup_db": 1.0}})
    steps.append({"processor": "loudness_normalize", "params": {"target_lufs": target_lufs}})
    steps.append({"processor": "true_peak_limiter", "params": {"ceiling_dbfs": -1.0}})
    return steps


def render_dsp_chain(
    src_path: Path,
    dst_path: Path,
    steps: list[dict[str, Any]],
) -> dict[str, Any]:
    """Render DSP chain non-destructively and return exact before/after mastering measurements."""
    y_in, sr = audio_io.load(src_path, mono=False)
    y_s = _to_stereo(y_in).astype(np.float64)
    before = measure_master(y_s, sr)

    y_out = y_s.copy()
    for step in steps:
        y_out = apply_step(y_out, sr, step)

    if not np.all(np.isfinite(y_out)):
        raise RuntimeError("DSP chain produced non-finite samples; render aborted.")

    after = measure_master(y_out, sr)
    audio_io.save(dst_path, y_out.astype(np.float32), sr)
    return {
        "engine_id": ENGINE_ID,
        "engine_version": ENGINE_VERSION,
        "source": str(src_path),
        "output": str(dst_path),
        "sample_rate": sr,
        "steps": steps,
        "before": before,
        "after": after,
    }
