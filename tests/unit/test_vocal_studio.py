"""Real audio tests for Studio Vocal Polish, Mix-Over-Beat, Dynamic Arranger & Karaoke API."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from backend.api.app import create_app
from engines.composition.arranger import detect_best_style, generate_arrangement_midi
from engines.dsp.vocal_studio import mix_vocal_with_beat, polish_vocal_track

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "generated"


def test_dynamic_auto_style_arranger(tmp_path: Path) -> None:
    analysis = {
        "tempo": {"global_bpm": 144.0},
        "key": {"tonic": "A", "mode": "minor"},
        "chords": [
            {"start": 0.0, "end": 4.0, "label": "A:min", "pitch_classes": [9, 0, 4]},
            {"start": 4.0, "end": 8.0, "label": "F:maj", "pitch_classes": [5, 9, 0]},
        ],
        "energy": {
            "times": [0.0, 2.0, 4.0, 6.0, 8.0],
            "rms": [0.02, 0.02, 0.25, 0.30, 0.28],
        },
    }
    st, reason = detect_best_style(analysis, suno_style_hint="emotional v-pop ballad piano")
    assert st == "ballad_piano_arpeggio"
    assert "Ballad" in reason

    mid = tmp_path / "dyn.mid"
    res = generate_arrangement_midi(analysis, mid, style="auto", suno_style_hint="v-pop ballad", follow_energy=True)
    assert res["style"] == "ballad_piano_arpeggio"
    assert mid.exists() and res["tracks"]["Keys_Piano"] > 0


def test_vocal_studio_polish_mix_and_karaoke_api(tmp_path: Path) -> None:
    vocal_src = FIXTURES / "vocal_contour.wav"
    beat_src = FIXTURES / "prog_C_major_100bpm.wav"
    assert vocal_src.exists() and beat_src.exists()

    # 1. Direct polish vocal test (noise gate + pitch tune + EQ + de-ess + comp + reverb)
    pol_dst = tmp_path / "polished.wav"
    pol = polish_vocal_track(
        vocal_src, pol_dst,
        pitch_strength=0.65, eq_preset="bright_studio", reverb_preset="ballad_hall",
    )
    assert pol_dst.exists()
    assert pol["after"]["clipped_samples"] == 0
    assert pol["after"]["true_peak_dbtp"] <= -0.8

    # 2. Mix vocal over beat with latency compensation + mastering
    mix_dst = tmp_path / "mixed.wav"
    mix = mix_vocal_with_beat(
        vocal_src, beat_src, mix_dst,
        vocal_gain_db=0.5, beat_gain_db=-1.5, sync_shift_ms=-60.0,
        polish_vocal=True, master_preset="streaming_balanced_-14",
    )
    assert mix_dst.exists()
    assert mix["after_master"]["clipped_samples"] == 0
    assert -15.5 <= (mix["after_master"]["integrated_lufs"] or -14.0) <= -12.5

    # 3. Karaoke lyrics save/load API roundtrip
    app = create_app(data_dir=tmp_path / "api_data", api_token="tok")
    c = TestClient(app)
    h = {"Authorization": "Bearer tok"}
    pid = c.post("/projects", json={"name": "VocalStudioTest"}, headers=h).json()["id"]

    sample_lines = [{"start": 1.0, "end": 4.2, "text": "Chiều nay mưa rơi trên phố vắng", "words": []}]
    r_put = c.put(f"/projects/{pid}/karaoke-lyrics", json={"lines": sample_lines}, headers=h)
    assert r_put.status_code == 200
    r_get = c.get(f"/projects/{pid}/karaoke-lyrics", headers=h)
    assert r_get.status_code == 200 and r_get.json()["lines"][0]["text"] == "Chiều nay mưa rơi trên phố vắng"
