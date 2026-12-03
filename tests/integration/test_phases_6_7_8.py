"""Integration & audio verification tests for Phases 6, 7 & 8 (Vietnamese, Editor, REAPER, DSP Mastering)."""

from __future__ import annotations

import time
from pathlib import Path

from fastapi.testclient import TestClient

from backend.api import create_app
from engines.dsp import PRESETS, render_dsp_chain
from integrations.reaper import detect_reaper

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "generated"


def test_dsp_mastering_chain_hits_lufs_and_protects_true_peak(tmp_path: Path) -> None:
    # 1. Normalize -23 LUFS pink noise up to -14 LUFS with true-peak ceiling -1.0 dBTP
    out1 = tmp_path / "master_14.wav"
    rep = render_dsp_chain(FIXTURES / "noise_23lufs.wav", out1, PRESETS["streaming_balanced_-14"])
    assert rep["before"]["integrated_lufs"] <= -22.5
    assert abs(rep["after"]["integrated_lufs"] - (-14.0)) <= 1.2, rep["after"]
    assert rep["after"]["true_peak_dbtp"] <= -0.95, rep["after"]
    assert rep["after"]["clipped_samples"] == 0

    # 2. Clipped audio -> limiter removes clipping and holds true peak <= -1.0 dBTP
    out2 = tmp_path / "declip_master.wav"
    rep2 = render_dsp_chain(FIXTURES / "clipped.wav", out2, [
        {"processor": "gain", "params": {"db": -3.0}},
        {"processor": "true_peak_limiter", "params": {"ceiling_dbfs": -1.0}},
    ])
    assert rep2["before"]["clipped_samples"] > 100
    assert rep2["after"]["clipped_samples"] == 0
    assert rep2["after"]["true_peak_dbtp"] <= -0.95


def test_phases_6_7_8_api_end_to_end(tmp_path: Path) -> None:
    token = "p678-tok"
    app = create_app(data_dir=tmp_path / "data", api_token=token)
    h = {"Authorization": f"Bearer {token}"}

    with TestClient(app) as client:
        pj = client.post("/projects", headers=h, json={"name": "Post-Prod Test"}).json()
        pid = pj["id"]
        ver = client.post(
            f"/projects/{pid}/assets/import-path",
            headers=h,
            json={"file_path": str(FIXTURES / "prog_bass_conflict.wav")},
        ).json()
        vid = ver["id"]

        # Phase 6: Vietnamese Vocal Intelligence endpoint
        vi = client.post(
            f"/projects/{pid}/vietnamese-audit",
            headers=h,
            json={"reference_lyrics": "Chiều nay mưa rơi nhớ thương người", "audio_version_id": vid},
        ).json()
        assert vi["syllable_count"] == 7
        assert vi["tone_distribution"]["sac"] >= 1

        # Phase 7a: Non-destructive Audio Editor (trim to 5s + fade + normalize)
        ed = client.post(
            f"/projects/{pid}/versions/{vid}/edit",
            headers=h,
            json={"ops": [
                {"op": "trim", "start_s": 0.0, "end_s": 5.0},
                {"op": "fade", "fade_in_s": 0.2, "fade_out_s": 0.3},
                {"op": "normalize", "target_dbfs": -1.0},
            ], "label": "trimmed_5s"},
        ).json()
        assert abs(ed["edit_meta"]["new_duration_s"] - 5.0) < 0.05
        assert abs(ed["edit_meta"]["peak_dbfs"] - (-1.0)) < 0.2
        assert ed["version"]["parent_version_id"] == vid

        # Phase 7b: REAPER detection & .RPP export with Theory Doctor markers
        r_info = client.get("/reaper/detect", headers=h).json()
        assert "installed" in r_info
        # Run theory audit first so markers are populated
        j = client.post(f"/projects/{pid}/theory-audit", headers=h, json={"audio_version_id": vid}).json()
        for _ in range(180):
            cur = client.get(f"/jobs/{j['id']}", headers=h).json()
            if cur["status"] in ("succeeded", "failed"):
                break
            time.sleep(0.1)
        assert cur["status"] == "succeeded"

        rpp = client.post(f"/projects/{pid}/export-reaper", headers=h, json={"include_theory_markers": True}).json()
        assert rpp["tracks"] >= 2
        assert rpp["markers"] >= 1
        rpp_text = Path(rpp["rpp_path"]).read_text(encoding="utf-8")
        assert "<REAPER_PROJECT" in rpp_text and "MARKER 1" in rpp_text

        # Phase 8: Mastering Studio API (non-destructive render + before/after measurements)
        ms = client.post(
            f"/projects/{pid}/versions/{vid}/master",
            headers=h,
            json={"preset": "ballad_dynamic_-16", "label": "master_16"},
        ).json()
        assert ms["dsp_report"]["after"]["true_peak_dbtp"] <= -0.95
        assert ms["version"]["parent_version_id"] == vid

    app.state.job_manager.shutdown()
