"""Phase 3 tests: Vocal Doctor (pYIN vibrato/detune/range) & Stem Quality Auditor."""

from __future__ import annotations

import time
from pathlib import Path

from fastapi.testclient import TestClient

from backend.api import create_app
from engines.common import audio_io
from engines.separation import audit_stems
from engines.vocal import analyze_vocal

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "generated"


def test_vocal_doctor_measures_range_vibrato_and_detune() -> None:
    y, sr = audio_io.load(FIXTURES / "vocal_contour.wav", mono=True)
    res = analyze_vocal(y, sr)
    assert res["voiced_ratio"] > 0.5
    # Ground truth notes: C4 (60) to G4 (67)
    assert res["vocal_range"]["min_midi"] == 60
    assert res["vocal_range"]["max_midi"] == 67
    # Ground truth vibrato: 5.5 Hz, ±25 cents
    assert res["vibrato"]["detected_notes"] >= 3
    assert 4.0 <= res["vibrato"]["mean_rate_hz"] <= 7.0
    # Ground truth +40 cent detune on note 3 (E4 @ 2.0s) must be caught as pitch issue
    assert len(res["pitch_issues"]) >= 1
    det = next((p for p in res["pitch_issues"] if p["note_name"] == "E4"), None)
    assert det is not None and 30.0 <= det["cents_offset"] <= 50.0


def test_stem_quality_auditor_on_ground_truth_stems(tmp_path: Path) -> None:
    mix = FIXTURES / "sepmix.wav"
    stems = {
        "vocals": FIXTURES / "sepmix_stem_vocals.wav",
        "other": FIXTURES / "sepmix_stem_other.wav",
        "drums": FIXTURES / "sepmix_stem_drums.wav",
    }
    q = audit_stems(mix, stems)
    # Exact ground-truth sum -> very high reconstruction SNR (>40 dB)
    assert q["reconstruction_snr_db"] > 40.0, q
    assert set(q["stems"].keys()) == {"vocals", "other", "drums"}
    assert len(q["cross_stem_bleed"]) == 3

    # Corrupt one stem (scale down by 50%) -> SNR drops noticeably and warning triggers
    y_bad, sr = audio_io.load(stems["vocals"], mono=False)
    bad_p = tmp_path / "bad_vocals.wav"
    audio_io.save(bad_p, y_bad * 0.2, sr)
    q_bad = audit_stems(mix, {**stems, "vocals": bad_p})
    assert q_bad["reconstruction_snr_db"] < q["reconstruction_snr_db"] - 10.0


def test_vocal_audit_api_endpoint(tmp_path: Path) -> None:
    token = "p3-tok"
    app = create_app(data_dir=tmp_path / "data", api_token=token)
    h = {"Authorization": f"Bearer {token}"}
    with TestClient(app) as client:
        pj = client.post("/projects", headers=h, json={"name": "Vocal Test"}).json()
        ver = client.post(
            f"/projects/{pj['id']}/assets/import-path",
            headers=h,
            json={"file_path": str(FIXTURES / "vocal_contour.wav")},
        ).json()
        job = client.post(
            f"/projects/{pj['id']}/vocal-audit",
            headers=h,
            json={"audio_version_id": ver["id"]},
        ).json()
        for _ in range(120):
            cur = client.get(f"/jobs/{job['id']}", headers=h).json()
            if cur["status"] in ("succeeded", "failed"):
                break
            time.sleep(0.1)
        assert cur["status"] == "succeeded", cur
        assert cur["result"]["analysis"]["analysis_type"] == "vocal"
        assert cur["result"]["analysis"]["data"]["vocal_range"]["min_note"] == "C4"
    app.state.job_manager.shutdown()
