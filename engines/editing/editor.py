"""Non-destructive Audio Editor (trim, fade, gain, normalize, time-stretch, pitch-shift).

Never modifies source files; always writes a new derived audio file.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from engines.common import audio_io


def _to_2d(y: np.ndarray) -> np.ndarray:
    return y[:, None] if y.ndim == 1 else y


def render_edit_chain(src_path: Path, dst_path: Path, ops: list[dict[str, Any]]) -> dict[str, Any]:
    """Apply an ordered list of non-destructive audio edit operations to a new output file."""
    y, sr = audio_io.load(src_path, mono=False)
    y = _to_2d(y).astype(np.float32)
    orig_dur = len(y) / sr

    for op in ops:
        kind = op.get("op")
        if kind == "trim":
            s = max(0, int(round(float(op.get("start_s", 0.0)) * sr)))
            e = int(round(float(op.get("end_s", len(y) / sr)) * sr))
            e = min(len(y), max(s + 1, e))
            y = y[s:e]
        elif kind == "fade":
            fi = min(len(y), max(0, int(round(float(op.get("fade_in_s", 0.0)) * sr))))
            fo = min(len(y), max(0, int(round(float(op.get("fade_out_s", 0.0)) * sr))))
            if fi > 0:
                y[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)[:, None]
            if fo > 0:
                y[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)[:, None]
        elif kind == "gain":
            db = float(op.get("db", 0.0))
            db = max(-60.0, min(24.0, db))
            y = y * float(10.0 ** (db / 20.0))
        elif kind == "normalize":
            target_dbfs = max(-24.0, min(-0.1, float(op.get("target_dbfs", -1.0))))
            pk = float(np.max(np.abs(y))) if y.size else 0.0
            if pk > 1e-9:
                y = y * (float(10.0 ** (target_dbfs / 20.0)) / pk)
        elif kind == "time_stretch":
            import librosa

            rate = max(0.5, min(2.0, float(op.get("rate", 1.0))))
            chans = [librosa.effects.time_stretch(y[:, c], rate=rate) for c in range(y.shape[1])]
            min_n = min(len(c) for c in chans)
            y = np.stack([c[:min_n] for c in chans], axis=1).astype(np.float32)
        elif kind == "pitch_shift":
            import librosa

            n_steps = max(-12.0, min(12.0, float(op.get("semitones", 0.0))))
            chans = [librosa.effects.pitch_shift(y[:, c], sr=sr, n_steps=n_steps) for c in range(y.shape[1])]
            y = np.stack(chans, axis=1).astype(np.float32)
        else:
            raise ValueError(f"Unsupported edit op: {kind}")

    y = np.clip(y, -1.0, 1.0).astype(np.float32)
    audio_io.save(dst_path, y, sr)
    peak = float(np.max(np.abs(y))) if y.size else 0.0
    return {
        "source": str(src_path),
        "output": str(dst_path),
        "sample_rate": sr,
        "channels": int(y.shape[1]),
        "original_duration_s": round(orig_dur, 3),
        "new_duration_s": round(len(y) / sr, 3),
        "peak_dbfs": round(20.0 * np.log10(max(peak, 1e-12)), 2),
        "ops_applied": len(ops),
    }
