"""Polyphonic Audio-to-MIDI subprocess runner (isolated envs/transcription, Apache-2.0 Basic Pitch ONNX)."""

from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path
from typing import Any, Callable

from backend.core.config import REPO_ROOT

ENGINE_ID = "midi.basic_pitch_onnx"
ENGINE_VERSION = "0.4.0"
Progress = Callable[[float, str], None]


def _noop(_p: float, _m: str) -> None:
    pass


def transcribe_audio_to_midi(
    input_path: Path,
    output_mid: Path,
    progress: Progress = _noop,
) -> dict[str, Any]:
    py = REPO_ROOT / "envs" / "transcription" / "Scripts" / "python.exe"
    if not py.exists():
        raise RuntimeError(f"Isolated transcription env not found: {py}")
    worker = Path(__file__).with_name("worker.py")
    t0 = time.perf_counter()
    progress(0.15, "Running Basic Pitch ONNX polyphonic transcription (CPU)")
    res = subprocess.run(
        [str(py), str(worker), "--input", str(input_path), "--output-mid", str(output_mid)],
        capture_output=True, text=True, timeout=600, check=False,
    )
    if res.returncode != 0:
        raise RuntimeError(f"Basic Pitch worker failed (exit {res.returncode}): {res.stderr.strip()[-400:]}")
    data = json.loads(res.stdout.strip().splitlines()[-1])
    data["duration_s"] = round(time.perf_counter() - t0, 2)
    data["engine_id"] = ENGINE_ID
    data["engine_version"] = ENGINE_VERSION
    progress(1.0, "Polyphonic MIDI exported")
    return data
