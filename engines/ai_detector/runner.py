"""Host-side runner for AI vs Human Music Detector (SONICS SpecTTTra + Spectral Fakeprint)."""

from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path
from typing import Any

from backend.core.config import REPO_ROOT
from engines.ai_detector.fakeprint import analyze_spectral_fakeprint

ENGINE_ID = "detect.ai_music_sonics"
ENGINE_VERSION = "0.1.0"
DEFAULT_MODEL = "awsaf49/sonics-spectttra-alpha-120s"


def detect_ai_music(
    audio_path: Path,
    model: str = DEFAULT_MODEL,
    threads: int = 8,
) -> dict[str, Any]:
    """Run SONICS SpecTTTra neural detector (envs/separation) + Spectral Fakeprint forensics."""
    t0 = time.perf_counter()
    py = REPO_ROOT / "envs" / "separation" / "Scripts" / "python.exe"
    if not py.exists():
        raise RuntimeError(f"Isolated PyTorch environment not found: {py}")
    worker = Path(__file__).with_name("worker.py")

    res = subprocess.run(
        [str(py), str(worker), "--input", str(audio_path), "--model", model, "--threads", str(threads)],
        capture_output=True, text=True, timeout=300, check=False,
    )
    if res.returncode != 0:
        raise RuntimeError(f"SONICS detector failed (exit {res.returncode}): {res.stderr.strip()[-400:]}")
    lines = [ln for ln in res.stdout.strip().splitlines() if ln.strip()]
    neural = json.loads(lines[-1])

    fakeprint = analyze_spectral_fakeprint(audio_path)
    ai_pct = float(neural["ai_probability_pct"])
    human_pct = round(100.0 - ai_pct, 1)

    if ai_pct >= 70.0:
        verdict = "likely_ai"
        verdict_vi = "Dấu hiệu nhạc AI rất cao"
    elif ai_pct >= 35.0:
        verdict = "mixed_or_uncertain"
        verdict_vi = "Pha trộn (Hybrid AI/Human) hoặc không chắc chắn"
    else:
        verdict = "likely_human"
        verdict_vi = "Thiên về nhạc thu/phối tự nhiên (Human)"

    return {
        "engine_id": ENGINE_ID,
        "engine_version": ENGINE_VERSION,
        "model": model,
        "duration_s": round(time.perf_counter() - t0, 2),
        "ai_probability_pct": ai_pct,
        "human_probability_pct": human_pct,
        "peak_ai_pct": neural.get("peak_ai_pct"),
        "verdict": verdict,
        "verdict_vi": verdict_vi,
        "timeline": neural.get("timeline") or [],
        "spectral_fakeprint": fakeprint,
        "disclaimer": (
            "Đây là ước lượng xác suất dấu hiệu kỹ thuật (SONICS SpecTTTra + Spectral Fakeprint), "
            "dùng để tham khảo & so sánh Trước/Sau xử lý; không phải bằng chứng pháp lý hay cam kết vượt kiểm duyệt nền tảng."
        ),
    }
