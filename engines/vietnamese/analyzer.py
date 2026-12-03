"""Vietnamese Vocal Intelligence analyzer — ASR alignment + lexical tone vs melody contour audit."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from backend.core.config import REPO_ROOT
from engines.vietnamese.phonetics import align_lyrics_to_asr, segment_vietnamese_syllables

ENGINE_ID = "vi.vocal_baseline"
ENGINE_VERSION = "0.1.0"


def run_asr_subprocess(audio_path: Path, model: str = "tiny", language: str = "vi", threads: int = 8) -> dict[str, Any]:
    py = REPO_ROOT / "envs" / "asr" / "Scripts" / "python.exe"
    if not py.exists():
        raise RuntimeError(f"Isolated ASR environment not found: {py}")
    worker = Path(__file__).with_name("asr_worker.py")
    res = subprocess.run(
        [str(py), str(worker), "--input", str(audio_path), "--model", model, "--language", language, "--threads", str(threads)],
        capture_output=True, text=True, timeout=600, check=False,
    )
    if res.returncode != 0:
        raise RuntimeError(f"ASR worker failed (exit {res.returncode}): {res.stderr.strip()[-400:]}")
    return json.loads(res.stdout.strip().splitlines()[-1])


def check_tone_melody_risks(
    syllables: list[dict[str, Any]],
    melody_notes: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Check for potential Vietnamese lexical tone distortion against melody note contour.

    Maps aligned syllables (with start/end) or sequential syllables onto melody notes.
    All findings are tagged ``needs_human_review`` because musical phrasing may intentionally bend tones.
    """
    risks: list[dict[str, Any]] = []
    if len(syllables) < 2 or len(melody_notes) < 2:
        return risks

    # Match each syllable to its overlapping (or sequential) melody note
    paired: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for idx, syl in enumerate(syllables):
        st = syl.get("start")
        if st is not None:
            note = min(melody_notes, key=lambda n: abs(float(n["start"]) - float(st)))
        elif idx < len(melody_notes):
            note = melody_notes[idx]
        else:
            continue
        paired.append((syl, note))

    for (prev_s, prev_n), (cur_s, cur_n) in zip(paired[:-1], paired[1:]):
        delta = float(cur_n["pitch"]) - float(prev_n["pitch"])
        tone = cur_s["tone"]
        risk_reason = None
        if tone == "sac" and delta <= -4.0:
            risk_reason = f"Âm tiết dấu sắc ('{cur_s['syllable']}') rơi xuống mạnh ({delta:+.0f} bán cung) — dễ bị nghe nhầm sang dấu huyền/nặng."
        elif tone in ("huyen", "nang") and delta >= 5.0:
            risk_reason = f"Âm tiết dấu {tone} ('{cur_s['syllable']}') nhảy lên cao mạnh ({delta:+.0f} bán cung) — có nguy cơ biến dạng dấu thành sắc/ngang."
        elif tone == "hoi" and abs(delta) >= 7.0:
            risk_reason = f"Âm tiết dấu hỏi ('{cur_s['syllable']}') có bước nhảy lớn ({delta:+.0f} bán cung) — dễ khó phát âm rõ dấu."

        if risk_reason:
            risks.append({
                "syllable": cur_s["syllable"],
                "tone": tone,
                "start": cur_n.get("start"),
                "end": cur_n.get("end"),
                "pitch_delta_semitones": round(delta, 1),
                "category": "needs_human_review",
                "explanation": risk_reason,
                "alternative_interpretation": "Biến điệu thanh điệu có chủ ý theo phong cách hát/vùng miền.",
            })
    return risks


def analyze_vietnamese_vocal(
    reference_lyrics: str,
    asr_words: list[dict[str, Any]] | None = None,
    melody_notes: list[dict[str, Any]] | None = None,
    audio_path: Path | None = None,
    run_asr: bool = False,
    asr_model: str = "tiny",
    threads: int = 8,
) -> dict[str, Any]:
    """Run Vietnamese Vocal Intelligence baseline (syllable/tone + ASR diff + tone-melody risk)."""
    asr_result = None
    words = list(asr_words or [])
    if run_asr and audio_path is not None and not words:
        asr_result = run_asr_subprocess(audio_path, model=asr_model, language="vi", threads=threads)
        words = asr_result.get("words") or []

    syls = segment_vietnamese_syllables(reference_lyrics)
    tone_dist: dict[str, int] = {}
    for s in syls:
        tone_dist[s["tone"]] = tone_dist.get(s["tone"], 0) + 1

    alignment = align_lyrics_to_asr(reference_lyrics, words) if words else None
    tone_risks = check_tone_melody_risks(
        alignment["matched"] if alignment and alignment["matched"] else syls,
        melody_notes or [],
    )

    return {
        "engine_id": ENGINE_ID,
        "engine_version": ENGINE_VERSION,
        "syllable_count": len(syls),
        "tone_distribution": tone_dist,
        "asr_transcript": (asr_result or {}).get("text"),
        "alignment": alignment,
        "tone_melody_risks": tone_risks,
        "limitations": [
            "Baseline phonetic & tone-contour heuristic; does not replace native human listening.",
            "Sung Vietnamese ASR accuracy varies heavily on dense mixes; run on isolated vocal stem when possible.",
        ],
    }
