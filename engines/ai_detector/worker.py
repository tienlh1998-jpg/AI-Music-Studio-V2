"""Isolated SONICS SpecTTTra AI-generated music detector worker (runs in envs/separation)."""

from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf
import torch


def _load_mono_16k(path: Path) -> tuple[np.ndarray, float]:
    """Load audio as 16kHz mono float32 via soundfile (with ffmpeg fallback for mp3/m4a)."""
    try:
        y, sr = sf.read(str(path), dtype="float32", always_2d=True)
        mono = np.mean(y, axis=1)
    except Exception:
        with tempfile.TemporaryDirectory() as td:
            wav = Path(td) / "dec.wav"
            res = subprocess.run(
                ["ffmpeg", "-y", "-i", str(path), "-ar", "16000", "-ac", "1", "-c:a", "pcm_f32le", str(wav)],
                capture_output=True, text=True, timeout=120, check=False,
            )
            if res.returncode != 0 or not wav.exists():
                raise RuntimeError(f"Failed to decode audio: {res.stderr[-250:]}")
            y, sr = sf.read(str(wav), dtype="float32", always_2d=True)
            mono = np.mean(y, axis=1)

    dur_s = len(mono) / float(sr)
    if sr != 16000:
        n_out = max(1, int(round(len(mono) * 16000.0 / sr)))
        mono = np.interp(
            np.linspace(0.0, 1.0, n_out, endpoint=False),
            np.linspace(0.0, 1.0, len(mono), endpoint=False),
            mono,
        ).astype(np.float32)
    return mono, dur_s


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--model", default="awsaf49/sonics-spectttra-alpha-120s")
    ap.add_argument("--threads", type=int, default=8)
    args = ap.parse_args()

    torch.set_num_threads(max(1, int(args.threads)))
    from sonics import HFAudioClassifier

    model = HFAudioClassifier.from_pretrained(args.model)
    model.eval()

    mono, dur_s = _load_mono_16k(Path(args.input))
    sr = 16000
    win_s = 120
    win_len = win_s * sr

    # Build non-empty windows covering the full song
    windows: list[tuple[float, float, np.ndarray]] = []
    if len(mono) <= win_len:
        windows.append((0.0, round(dur_s, 2), mono))
    else:
        pos = 0
        while pos < len(mono):
            end = min(len(mono), pos + win_len)
            if end - pos < sr * 15 and windows:
                # Pull last window back so it has full context up to end of song
                start = max(0, len(mono) - win_len)
                windows.append((round(start / sr, 2), round(len(mono) / sr, 2), mono[start:]))
                break
            windows.append((round(pos / sr, 2), round(end / sr, 2), mono[pos:end]))
            if end >= len(mono):
                break
            pos += win_len

    timeline = []
    probs = []
    with torch.no_grad():
        for st, en, seg in windows:
            pk = float(np.max(np.abs(seg))) if seg.size else 1.0
            seg_n = (seg / max(pk, 1e-6)).astype(np.float32)
            t_in = torch.from_numpy(seg_n).unsqueeze(0)
            logit = model(t_in)
            p_ai = float(torch.sigmoid(logit).reshape(-1)[0].item())
            probs.append(p_ai)
            ai_pct = round(p_ai * 100.0, 1)
            timeline.append({
                "start_s": st,
                "end_s": en,
                "ai_pct": ai_pct,
                "human_pct": round(100.0 - ai_pct, 1),
            })

    mean_ai = round(float(np.mean(probs)) * 100.0, 1) if probs else 0.0
    peak_ai = round(float(np.max(probs)) * 100.0, 1) if probs else 0.0

    print(json.dumps({
        "model": args.model,
        "duration_s": round(dur_s, 2),
        "windows_analyzed": len(timeline),
        "ai_probability_pct": mean_ai,
        "human_probability_pct": round(100.0 - mean_ai, 1),
        "peak_ai_pct": peak_ai,
        "timeline": timeline,
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
