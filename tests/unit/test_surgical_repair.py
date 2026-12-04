"""Unit test verifying surgical vocal pitch repair & stem remixing on real audio fixtures."""

from __future__ import annotations

from pathlib import Path

from engines.common import audio_io
from engines.dsp.repair import attenuate_clash_regions, remix_stems_and_master, repair_vocal_pitch_segments
from engines.vocal import analyze_vocal

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "generated"


def test_surgical_vocal_repair_fixes_detune_and_remix_masters_cleanly(tmp_path: Path) -> None:
    # 1. Before: vocal_contour.wav has E4 @ 2.0-2.8s detuned +40 cents
    y_before, sr = audio_io.load(FIXTURES / "vocal_contour.wav", mono=True)
    v_before = analyze_vocal(y_before, sr)
    e4_before = next(p for p in v_before["pitch_issues"] if p["note_name"] == "E4")
    assert e4_before["cents_offset"] >= 30.0

    # 2. Apply surgical -40c repair ONLY on that segment
    repaired_p = tmp_path / "vocal_repaired.wav"
    rep = repair_vocal_pitch_segments(
        FIXTURES / "vocal_contour.wav",
        repaired_p,
        fixes=[{"start": e4_before["start"], "end": e4_before["end"], "cents_shift": -e4_before["cents_offset"]}],
    )
    assert rep["count"] == 1

    # 3. Re-audit repaired vocal: E4 detune issue must disappear!
    y_after, sr2 = audio_io.load(repaired_p, mono=True)
    v_after = analyze_vocal(y_after, sr2)
    e4_after = [p for p in v_after["pitch_issues"] if p["note_name"] == "E4"]
    assert len(e4_after) == 0, f"Expected E4 detune to be fixed, still found: {e4_after}"

    # 4. Attenuate region + Remix ground-truth stems & master cleanly
    att_p = tmp_path / "other_att.wav"
    att = attenuate_clash_regions(FIXTURES / "sepmix_stem_other.wav", att_p, [{"start": 1.0, "end": 2.0}], -6.0)
    assert att["count"] == 1

    rmx_p = tmp_path / "final_remix.wav"
    rmx = remix_stems_and_master(
        {"vocals": FIXTURES / "sepmix_stem_vocals.wav", "drums": FIXTURES / "sepmix_stem_drums.wav", "other": att_p},
        rmx_p,
        stem_gains_db={"vocals": 0.5, "drums": 0.0, "other": -0.5},
        master_preset="streaming_balanced_-14",
    )
    assert rmx["after_master"]["true_peak_dbtp"] <= -0.95
    assert rmx["after_master"]["clipped_samples"] == 0
