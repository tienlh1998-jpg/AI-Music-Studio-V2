"""Real audio test for AI vs Human Music Detector (SONICS SpecTTTra + Spectral Fakeprint)."""

from __future__ import annotations

from pathlib import Path

from engines.ai_detector.fakeprint import analyze_spectral_fakeprint
from engines.ai_detector.runner import detect_ai_music

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "generated"


def test_ai_detector_sonics_and_fakeprint_real_audio() -> None:
    wav = FIXTURES / "prog_C_major_100bpm.wav"
    assert wav.exists()

    fp = analyze_spectral_fakeprint(wav)
    assert fp["fakeprint_score_pct"] is not None
    assert 0.0 <= fp["fakeprint_score_pct"] <= 100.0

    res = detect_ai_music(wav, threads=4)
    assert 0.0 <= res["ai_probability_pct"] <= 100.0
    assert abs((res["ai_probability_pct"] + res["human_probability_pct"]) - 100.0) < 0.2
    assert len(res["timeline"]) >= 1
    assert res["verdict"] in ("likely_ai", "mixed_or_uncertain", "likely_human")
