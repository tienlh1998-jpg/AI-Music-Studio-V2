"""Spectral Fakeprint Forensics (pure NumPy/SciPy, 100% offline).

Detects periodic high-frequency spectral comb artifacts ("fakeprints") often left by
neural audio vocoders / transposed convolutions (Suno, Udio) in the 5kHz-16kHz band,
plus high-frequency digital fizz energy ratio (>14kHz).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
from scipy.signal import stft

from engines.common import audio_io


def analyze_spectral_fakeprint(audio_path: Path) -> dict[str, Any]:
    """Compute interpretable spectral fakeprint indicators on an audio file."""
    y, sr = audio_io.load(audio_path, mono=True)
    y = np.asarray(y, dtype=np.float64)
    if y.size < 4096 or sr < 22050:
        return {
            "fakeprint_score_pct": None,
            "periodicity_index": None,
            "hf_fizz_ratio_db": None,
            "notes": ["Audio too short or sample rate below 22.05kHz for high-frequency fakeprint analysis."],
        }

    # Use up to 120s from the middle of the track for fast, representative spectral average
    max_samps = int(sr * 120)
    if len(y) > max_samps:
        mid = len(y) // 2
        y = y[mid - max_samps // 2 : mid + max_samps // 2]

    freqs, _, Zxx = stft(y, fs=sr, nperseg=4096, noverlap=2048)
    mag = np.abs(Zxx) + 1e-10
    avg_spec_db = 20.0 * np.log10(np.mean(mag, axis=1))

    # 1. Focus on 5kHz - 16kHz band where neural vocoder comb-peaks typically appear
    mask_hi = (freqs >= 5000.0) & (freqs <= min(16000.0, sr * 0.48))
    hi_db = avg_spec_db[mask_hi]
    if hi_db.size < 64:
        return {"fakeprint_score_pct": None, "periodicity_index": None, "hf_fizz_ratio_db": None, "notes": []}

    # Detrend with moving average to isolate fine spectral ripples ("fakeprint residual")
    win = 15
    kernel = np.ones(win) / win
    smooth = np.convolve(hi_db, kernel, mode="same")
    resid = hi_db - smooth
    resid = resid - np.mean(resid)

    # Autocorrelation of residual measures regular periodic peaks across frequency
    ac = np.correlate(resid, resid, mode="full")[len(resid) - 1 :]
    if ac[0] > 1e-12:
        ac = ac / ac[0]
    # Look for periodic peaks beyond immediate lag (>8 bins ~86Hz spacing)
    search_ac = ac[8 : min(180, len(ac))]
    periodicity = float(np.max(search_ac)) if search_ac.size else 0.0
    ripple_std = float(np.std(resid))

    # 2. High-frequency energy ratio (14kHz-18kHz vs 2kHz-6kHz)
    mask_mid = (freqs >= 2000.0) & (freqs <= 6000.0)
    mask_fizz = (freqs >= 14000.0) & (freqs <= min(18500.0, sr * 0.48))
    mid_db = float(np.mean(avg_spec_db[mask_mid])) if np.any(mask_mid) else -40.0
    fizz_db = float(np.mean(avg_spec_db[mask_fizz])) if np.any(mask_fizz) else -80.0
    hf_ratio_db = round(fizz_db - mid_db, 2)

    # Combine into an interpretable 0..100 heuristic score (strictly auxiliary to SONICS neural model)
    p_norm = np.clip((periodicity - 0.08) / 0.35, 0.0, 1.0)
    r_norm = np.clip((ripple_std - 0.35) / 1.2, 0.0, 1.0)
    score_pct = round(float(100.0 * (0.65 * p_norm + 0.35 * r_norm)), 1)

    notes: list[str] = []
    if periodicity >= 0.22:
        notes.append(f"Phát hiện độ lặp phổ tần dải 5–16kHz rõ ({periodicity:.2f}) — đặc trưng thường gặp ở neural vocoder AI.")
    else:
        notes.append(f"Độ lặp phổ tần dải cao ở mức thấp/tự nhiên ({periodicity:.2f}).")
    if hf_ratio_db < -28.0:
        notes.append(f"Dải siêu cao >14kHz đã được làm mượt/cắt sạch ({hf_ratio_db} dB so với dải trung).")

    return {
        "fakeprint_score_pct": score_pct,
        "periodicity_index": round(periodicity, 4),
        "spectral_ripple_db": round(ripple_std, 3),
        "hf_fizz_ratio_db": hf_ratio_db,
        "notes": notes,
    }
