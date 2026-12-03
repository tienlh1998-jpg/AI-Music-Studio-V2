"""Phase 2 integration & regression tests: structure segmentation, waveform peaks, MIDI export."""

from __future__ import annotations

import time
from pathlib import Path

import pretty_midi
from fastapi.testclient import TestClient

from backend.api import create_app
from engines.common import audio_io
from engines.music_intelligence import librosa_engine

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "generated"


def test_structure_ab_detects_boundary() -> None:
    y, sr = audio_io.load(FIXTURES / "structure_AB.wav", mono=True)
    res = librosa_engine.analyze(y, sr, config={"melody": False, "bassline": False, "structure": True})
    secs = res["sections"]
    assert len(secs) >= 2, f"Expected >=2 sections for structure_AB.wav, got {secs}"
    # Boundary should be near 8.5s (within ±2.5s)
    boundaries = [s["start"] for s in secs[1:]]
    assert any(abs(b - 8.5) <= 2.5 for b in boundaries), f"No boundary near 8.5s in {secs}"


def test_waveform_peaks_and_midi_export_via_api(tmp_path: Path) -> None:
    token = "p2-token"
    app = create_app(data_dir=tmp_path / "data", api_token=token)
    headers = {"Authorization": f"Bearer {token}"}

    with TestClient(app) as client:
        pj = client.post("/projects", headers=headers, json={"name": "Phase2 Test"}).json()
        pid = pj["id"]
        ver = client.post(
            f"/projects/{pid}/assets/import-path",
            headers=headers,
            json={"file_path": str(FIXTURES / "prog_C_major_100bpm.wav")},
        ).json()
        vid = ver["id"]

        # 1. Waveform peaks (and cached second call)
        wf = client.get(f"/projects/{pid}/versions/{vid}/waveform?bins=400", headers=headers).json()
        assert wf["bins"] == 400
        assert len(wf["mins"]) == 400 and len(wf["maxs"]) == 400
        assert max(wf["maxs"]) > 0.1 and min(wf["mins"]) < -0.1
        wf2 = client.get(f"/projects/{pid}/versions/{vid}/waveform?bins=400", headers=headers).json()
        assert wf2 == wf

        # 2. Export MIDI before analysis -> 400
        assert client.post(f"/projects/{pid}/versions/{vid}/export-midi", headers=headers).status_code == 400

        # 3. Run real analysis, then export MIDI & verify with pretty_midi
        job = client.post(
            f"/projects/{pid}/analyze",
            headers=headers,
            json={"audio_version_id": vid, "config": {"melody": False, "bassline": True, "structure": False}},
        ).json()
        for _ in range(120):
            cur = client.get(f"/jobs/{job['id']}", headers=headers).json()
            if cur["status"] in ("succeeded", "failed"):
                break
            time.sleep(0.1)
        assert cur["status"] == "succeeded", cur

        exp = client.post(f"/projects/{pid}/versions/{vid}/export-midi", headers=headers).json()
        assert exp["chord_events"] >= 4
        assert exp["bass_notes"] >= 4
        assert exp["size_bytes"] > 100

        # Download & parse real MIDI bytes
        dl = client.get(f"{exp['download_url']}?token={token}")
        assert dl.status_code == 200
        mid_path = tmp_path / "downloaded.mid"
        mid_path.write_bytes(dl.content)
        pm = pretty_midi.PrettyMIDI(str(mid_path))
        assert len(pm.instruments) >= 2
        assert sum(len(i.notes) for i in pm.instruments) >= 16

        # 4. Run Music Theory Doctor audit via API on prog_bass_conflict.wav
        ver_bad = client.post(
            f"/projects/{pid}/assets/import-path",
            headers=headers,
            json={"file_path": str(FIXTURES / "prog_bass_conflict.wav")},
        ).json()
        th_job = client.post(
            f"/projects/{pid}/theory-audit",
            headers=headers,
            json={"audio_version_id": ver_bad["id"], "genre": "pop"},
        ).json()
        for _ in range(180):
            cur_th = client.get(f"/jobs/{th_job['id']}", headers=headers).json()
            if cur_th["status"] in ("succeeded", "failed"):
                break
            time.sleep(0.1)
        assert cur_th["status"] == "succeeded", cur_th
        th_an = cur_th["result"]["analysis"]
        assert th_an["analysis_type"] == "music_theory"
        assert th_an["data"]["summary"]["technical_issue_count"] >= 1

    app.state.job_manager.shutdown()
