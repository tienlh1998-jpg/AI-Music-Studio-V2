"""Regression tests for Music Theory Doctor (Phase 4 — P0).

Tests BOTH:
  1. True positives on intentionally broken fixtures (bass conflict, sustained melody clash).
  2. Zero false-positive technical issues on valid music (diatonic I-V-vi-IV, passing tones,
     jazz 7th/9th extensions, borrowed iv chord).
"""

from __future__ import annotations

from pathlib import Path

from engines.common import audio_io
from engines.music_intelligence import librosa_engine
from engines.music_theory.doctor import audit_music_theory
from schemas.music import FindingCategory

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "generated"


def test_valid_diatonic_progression_has_zero_technical_issues() -> None:
    y, sr = audio_io.load(FIXTURES / "prog_C_major_100bpm.wav", mono=True)
    mi = librosa_engine.analyze(y, sr, config={"melody": False, "bassline": True, "structure": False})
    report = audit_music_theory(mi, genre="pop")
    assert report["summary"]["technical_issue_count"] == 0, report["findings"]
    romans = [r["roman"] for r in report["roman_progression"][:4]]
    assert romans == ["I", "V", "vi", "IV"]


def test_bass_conflict_fixture_detected() -> None:
    # Real audio fixture prog_bass_conflict.wav has F# bass under C and C# bass under G
    y, sr = audio_io.load(FIXTURES / "prog_bass_conflict.wav", mono=True)
    mi = librosa_engine.analyze(y, sr, config={"melody": False, "bassline": True, "structure": False})
    report = audit_music_theory(mi, genre="pop")
    bass_issues = [
        f for f in report["findings"]
        if f["rule_id"] == "harmony.bass_chord_conflict"
        and f["category"] in (FindingCategory.CONFIRMED.value, FindingCategory.LIKELY.value)
    ]
    assert len(bass_issues) >= 1, f"Expected bass conflict detection, got {report['findings']}"
    assert bass_issues[0]["repairs"], "Repair suggestion must be present"
    assert bass_issues[0]["alternative_interpretations"], "Alternative interpretations must be present"


def test_sustained_melody_clash_detected_but_passing_tone_not_flagged() -> None:
    # Ground-truth structured UMDL matching melody_clash.wav:
    # Bar 1 (C): E (1b), F passing (1b -> G), G (2b) -> passing tone MUST NOT be flagged!
    # Bar 3 (Am): Bb sustained 4 beats -> MUST be flagged as confirmed/likely issue!
    spb = 0.6  # 100 BPM
    mi = {
        "key": {"tonic": "C", "mode": "major", "confidence": 0.9},
        "tempo": {"global_bpm": 100.0},
        "beats": [{"time": i * spb, "bar": i // 4 + 1, "beat_in_bar": i % 4 + 1} for i in range(16)],
        "chords": [
            {"start": 0.0, "end": 4 * spb, "label": "C", "root": "C", "quality": "major", "pitch_classes": [0, 4, 7], "confidence": 0.9},
            {"start": 4 * spb, "end": 8 * spb, "label": "G", "root": "G", "quality": "major", "pitch_classes": [7, 11, 2], "confidence": 0.9},
            {"start": 8 * spb, "end": 12 * spb, "label": "Am", "root": "A", "quality": "minor", "pitch_classes": [9, 0, 4], "confidence": 0.9},
            {"start": 12 * spb, "end": 16 * spb, "label": "F", "root": "F", "quality": "major", "pitch_classes": [5, 9, 0], "confidence": 0.9},
        ],
        "melody_notes": [
            {"start": 0.0, "end": spb, "pitch": 64},          # E over C (chord tone)
            {"start": spb, "end": 2 * spb, "pitch": 65},      # F over C (1-beat passing tone -> G)
            {"start": 2 * spb, "end": 4 * spb, "pitch": 67},  # G over C (chord tone)
            {"start": 4 * spb, "end": 8 * spb, "pitch": 71},  # B over G (chord tone)
            {"start": 8 * spb, "end": 12 * spb, "pitch": 70}, # Bb sustained 4 beats over Am -> CLASH!
            {"start": 12 * spb, "end": 16 * spb, "pitch": 69},# A over F (chord tone)
        ],
        "bass_notes": [],
    }
    report = audit_music_theory(mi, genre="pop")
    clashes = [f for f in report["findings"] if f["rule_id"] == "melody.sustained_dissonance"]
    assert len(clashes) == 1, report["findings"]
    assert clashes[0]["category"] == FindingCategory.CONFIRMED.value
    assert abs(clashes[0]["start"] - 8 * spb) < 0.01
    # Passing tone at spb..2*spb must NOT be flagged
    assert not any(abs(f["start"] - spb) < 0.05 for f in report["findings"])


def test_jazz_extensions_and_borrowed_chords_are_intentional_not_errors() -> None:
    mi = {
        "key": {"tonic": "C", "mode": "major", "confidence": 0.9},
        "tempo": {"global_bpm": 120.0},
        "beats": [],
        "chords": [
            {"start": 0.0, "end": 2.0, "label": "C", "root": "C", "quality": "major", "pitch_classes": [0, 4, 7], "confidence": 0.9},
            {"start": 2.0, "end": 4.0, "label": "Fm", "root": "F", "quality": "minor", "pitch_classes": [5, 8, 0], "confidence": 0.9},
        ],
        "melody_notes": [
            {"start": 0.0, "end": 2.0, "pitch": 71},  # B (Maj7) sustained over C -> jazz/pop color!
            {"start": 2.0, "end": 4.0, "pitch": 68},  # Ab (chord tone of borrowed Fm)
        ],
        "bass_notes": [],
    }
    report = audit_music_theory(mi, genre="jazz")
    assert report["summary"]["technical_issue_count"] == 0, report["findings"]
    intentional = [f for f in report["findings"] if f["category"] == FindingCategory.INTENTIONAL.value]
    assert len(intentional) >= 2  # borrowed Fm + Maj7 extension
