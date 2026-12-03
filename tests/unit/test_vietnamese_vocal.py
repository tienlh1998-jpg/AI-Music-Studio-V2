"""Unit tests for Phase 6 — Vietnamese Vocal Intelligence baseline."""

from __future__ import annotations

from engines.vietnamese import analyze_vietnamese_vocal, extract_tone, segment_vietnamese_syllables


def test_vietnamese_tone_extraction_all_6_tones() -> None:
    assert extract_tone("ba") == "ngang"
    assert extract_tone("bà") == "huyen"
    assert extract_tone("bá") == "sac"
    assert extract_tone("bả") == "hoi"
    assert extract_tone("bã") == "nga"
    assert extract_tone("bạ") == "nang"
    assert extract_tone("đêm") == "ngang"
    assert extract_tone("nhớ") == "sac"
    assert extract_tone("buồn") == "huyen"


def test_lyrics_asr_alignment_and_tone_melody_risk() -> None:
    lyrics = "[Verse 1]\nChiều nay mưa rơi nhớ thương người"
    syls = segment_vietnamese_syllables(lyrics)
    assert [s["syllable"] for s in syls] == ["Chiều", "nay", "mưa", "rơi", "nhớ", "thương", "người"]

    # Simulated ASR: missing "mưa", wrong tone "nhờ" instead of "nhớ", extra "ơi"
    asr_words = [
        {"word": "Chiều", "start": 0.0, "end": 0.4, "confidence": 0.9},
        {"word": "nay", "start": 0.4, "end": 0.8, "confidence": 0.92},
        {"word": "rơi", "start": 0.8, "end": 1.2, "confidence": 0.88},
        {"word": "nhờ", "start": 1.2, "end": 1.6, "confidence": 0.70},
        {"word": "thương", "start": 1.6, "end": 2.0, "confidence": 0.91},
        {"word": "người", "start": 2.0, "end": 2.5, "confidence": 0.93},
        {"word": "ơi", "start": 2.5, "end": 2.8, "confidence": 0.65},
    ]
    # Melody drops sharply (-7 st) onto "nhớ" (dấu sắc) -> should flag tone-distortion risk!
    melody = [
        {"start": 0.0, "end": 0.4, "pitch": 60},
        {"start": 0.4, "end": 0.8, "pitch": 62},
        {"start": 0.8, "end": 1.2, "pitch": 64},
        {"start": 1.2, "end": 1.6, "pitch": 67},
        {"start": 1.6, "end": 2.0, "pitch": 60},  # sharp drop onto dấu sắc if aligned sequentially
        {"start": 2.0, "end": 2.5, "pitch": 69},  # sharp jump +9 onto "người" (dấu huyền!)
    ]
    res = analyze_vietnamese_vocal(lyrics, asr_words=asr_words, melody_notes=melody)
    al = res["alignment"]
    assert any(m["syllable"] == "mưa" for m in al["missing_words"])
    assert any(w["expected"] == "nhớ" and w["heard"] == "nhờ" and w["tone_mismatch_only"] for w in al["wrong_words"])
    assert any(e["syllable"] == "ơi" for e in al["extra_words"])
    # "người" (huyền) jumping +9 semitones must be flagged as needs_human_review
    assert any(r["syllable"] == "người" and r["category"] == "needs_human_review" for r in res["tone_melody_risks"])
