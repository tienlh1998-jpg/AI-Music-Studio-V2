"""Non-destructive Surgical Stem Repair & Re-Mix Mastering Engine (permissive SciPy/NumPy/librosa).

Applies targeted, crossfaded repairs to isolated stems (vocal pitch correction on specific
timestamps, bass clash attenuation), remixes all stems with balanced gain/vocal polish,
masters to target LUFS/True Peak, and verifies Before vs After objectively.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import librosa
import numpy as np

from engines.common import audio_io
from engines.dsp.chain import PRESETS, apply_step, measure_master

ENGINE_ID = "dsp.surgical_repair"
ENGINE_VERSION = "0.1.0"


def _to_stereo(y: np.ndarray) -> np.ndarray:
    if y.ndim == 1:
        return np.stack([y, y], axis=1)
    if y.shape[1] == 1:
        return np.repeat(y, 2, axis=1)
    return y[:, :2]


def repair_vocal_pitch_segments(
    src_path: Path,
    dst_path: Path,
    fixes: list[dict[str, Any]],
    xfade_ms: float = 35.0,
) -> dict[str, Any]:
    """Apply smooth crossfaded pitch-shift corrections only on specified vocal time segments.

    Each fix dict: ``{"start": float, "end": float, "cents_shift": float}`` (clamped to [-100, +100] cents).
    """
    y, sr = audio_io.load(src_path, mono=False)
    y = _to_stereo(y).astype(np.float32)
    out = y.copy()
    pad = int(round(sr * (xfade_ms / 1000.0)))
    applied: list[dict[str, Any]] = []

    for fx in fixes:
        start_s = max(0.0, float(fx["start"]))
        end_s = min(len(y) / sr, float(fx["end"]))
        cents = max(-100.0, min(100.0, float(fx["cents_shift"])))
        if end_s - start_s < 0.08 or abs(cents) < 5.0:
            continue
        i0 = max(0, int(round(start_s * sr)) - pad)
        i1 = min(len(y), int(round(end_s * sr)) + pad)
        seg = y[i0:i1]
        if len(seg) < 512:
            continue
        n_steps = cents / 100.0
        shifted_ch = [
            librosa.effects.pitch_shift(seg[:, c], sr=sr, n_steps=n_steps, bins_per_octave=12)
            for c in range(2)
        ]
        min_n = min(len(seg), len(shifted_ch[0]), len(shifted_ch[1]))
        shifted = np.stack([shifted_ch[0][:min_n], shifted_ch[1][:min_n]], axis=1).astype(np.float32)

        # Raised-cosine fade envelope for click-free crossfade
        env = np.ones(min_n, dtype=np.float32)
        fl = min(pad, min_n // 3)
        if fl > 1:
            ramp = 0.5 * (1.0 - np.cos(np.pi * np.linspace(0.0, 1.0, fl, dtype=np.float32)))
            env[:fl] = ramp
            env[-fl:] = ramp[::-1]
        out[i0:i0 + min_n] = out[i0:i0 + min_n] * (1.0 - env[:, None]) + shifted * env[:, None]
        applied.append({"start": round(start_s, 3), "end": round(end_s, 3), "cents_shift": round(cents, 1)})

    audio_io.save(dst_path, np.clip(out, -1.0, 1.0), sr)
    return {"source": str(src_path), "output": str(dst_path), "fixes_applied": applied, "count": len(applied)}


def attenuate_clash_regions(
    src_path: Path,
    dst_path: Path,
    regions: list[dict[str, Any]],
    attenuation_db: float = -6.0,
    ramp_ms: float = 50.0,
) -> dict[str, Any]:
    """Smoothly attenuate clashing regions (e.g., bass-chord conflicts) without hard cuts."""
    y, sr = audio_io.load(src_path, mono=False)
    y = _to_stereo(y).astype(np.float32)
    gain_curve = np.ones(len(y), dtype=np.float32)
    target_lin = float(10.0 ** (max(-24.0, min(0.0, float(attenuation_db))) / 20.0))
    ramp = max(1, int(round(sr * (ramp_ms / 1000.0))))
    applied = []

    for r in regions:
        s = max(0, int(round(float(r["start"]) * sr)))
        e = min(len(y), int(round(float(r["end"]) * sr)))
        if e <= s + 16:
            continue
        seg_g = np.full(e - s, target_lin, dtype=np.float32)
        rl = min(ramp, (e - s) // 3)
        if rl > 1:
            seg_g[:rl] = np.linspace(1.0, target_lin, rl, dtype=np.float32)
            seg_g[-rl:] = np.linspace(target_lin, 1.0, rl, dtype=np.float32)
        gain_curve[s:e] = np.minimum(gain_curve[s:e], seg_g)
        applied.append({"start": round(s / sr, 3), "end": round(e / sr, 3), "attenuation_db": attenuation_db})

    out = y * gain_curve[:, None]
    audio_io.save(dst_path, np.clip(out, -1.0, 1.0), sr)
    return {"source": str(src_path), "output": str(dst_path), "regions_attenuated": applied, "count": len(applied)}


def remix_stems_and_master(
    stem_paths: dict[str, Path],
    dst_path: Path,
    stem_gains_db: dict[str, float] | None = None,
    polish_vocals: bool = True,
    master_preset: str = "streaming_balanced_-14",
) -> dict[str, Any]:
    """Sum repaired stems with balanced gains + optional vocal polish + permissive mastering chain."""
    if not stem_paths:
        raise ValueError("stem_paths must not be empty")
    gains = stem_gains_db or {}
    loaded: dict[str, np.ndarray] = {}
    sr_ref: int | None = None
    min_len: int | None = None

    for name, p in stem_paths.items():
        y, sr = audio_io.load(p, sr=sr_ref, mono=False)
        if sr_ref is None:
            sr_ref = sr
        ys = _to_stereo(y).astype(np.float64)
        if polish_vocals and name == "vocals":
            for st in PRESETS["vocal_clean_mix"][:-1]:  # HPF + EQ + gentle comp (save limiter for master bus)
                ys = apply_step(ys, sr_ref, st)
        db = max(-24.0, min(12.0, float(gains.get(name, 0.0))))
        ys = ys * float(10.0 ** (db / 20.0))
        loaded[name] = ys
        min_len = len(ys) if min_len is None else min(min_len, len(ys))

    assert sr_ref is not None and min_len is not None
    mix = np.zeros((min_len, 2), dtype=np.float64)
    for ys in loaded.values():
        mix += ys[:min_len]

    before_master = measure_master(mix, sr_ref)
    steps = PRESETS.get(master_preset, PRESETS["streaming_balanced_-14"])
    mastered = mix.copy()
    for st in steps:
        mastered = apply_step(mastered, sr_ref, st)

    if not np.all(np.isfinite(mastered)):
        raise RuntimeError("Remix/master produced non-finite samples")
    after_master = measure_master(mastered, sr_ref)
    audio_io.save(dst_path, mastered.astype(np.float32), sr_ref)
    return {
        "engine_id": ENGINE_ID,
        "engine_version": ENGINE_VERSION,
        "output": str(dst_path),
        "sample_rate": sr_ref,
        "stems_used": sorted(loaded.keys()),
        "stem_gains_db": gains,
        "polish_vocals": polish_vocals,
        "master_preset": master_preset,
        "before_master": before_master,
        "after_master": after_master,
    }
