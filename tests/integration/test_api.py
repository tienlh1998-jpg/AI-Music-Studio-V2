"""End-to-end integration tests for FastAPI Local Backend (T-103)."""

from __future__ import annotations

import time
from pathlib import Path

from fastapi.testclient import TestClient

from backend.api import create_app

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "generated"


def test_api_auth_projects_import_real_analysis_and_errors(tmp_path: Path) -> None:
    token = "test-session-token-123"
    app = create_app(data_dir=tmp_path / "ams_data", api_token=token)
    headers = {"Authorization": f"Bearer {token}"}

    with TestClient(app) as client:
        # Health is open; protected routes enforce auth
        assert client.get("/health").json()["status"] == "ok"
        assert client.get("/projects").status_code == 401
        assert client.get("/projects", headers=headers).status_code == 200

        # System capabilities & bilingual i18n
        caps = client.get("/system/capabilities", headers=headers).json()
        assert caps["cpu_cores_logical"] >= 1
        assert client.get("/i18n/vi", headers=headers).json()["strings"]["nav.overview"] == "Tổng quan"
        assert client.get("/i18n/en", headers=headers).json()["strings"]["nav.overview"] == "Overview"

        # Settings update & error handling
        assert client.patch("/settings", headers=headers, json={"language": "en"}).json()["language"] == "en"
        assert client.patch("/settings", headers=headers, json={"bad_key": 1}).status_code == 400

        # Engine registry list & diagnose
        engines = client.get("/engines", headers=headers).json()
        assert any(e["engine_id"] == "mi.librosa_baseline" for e in engines)

        # Create, list, reopen, rename, backup project
        pj = client.post("/projects", headers=headers, json={"name": "Suno Demo V1"}).json()
        pid = pj["id"]
        assert client.get(f"/projects/{pid}", headers=headers).json()["name"] == "Suno Demo V1"
        assert client.post(f"/projects/{pid}/rename", headers=headers, json={"name": "Suno Demo Renamed"}).status_code == 200
        assert client.post(f"/projects/{pid}/backup", headers=headers).json()["size_bytes"] > 100

        # Import real audio fixture & stream back
        wav = FIXTURES / "prog_C_major_100bpm.wav"
        ver = client.post(
            f"/projects/{pid}/assets/import-path",
            headers=headers,
            json={"file_path": str(wav), "kind": "suno_version"},
        ).json()
        vid = ver["id"]
        assert ver["sample_rate"] == 44100

        stream = client.get(f"/projects/{pid}/versions/{vid}/audio?token={token}")
        assert stream.status_code == 200 and len(stream.content) > 10_000

        # Submit real Music Intelligence job & wait
        job = client.post(
            f"/projects/{pid}/analyze",
            headers=headers,
            json={"audio_version_id": vid, "config": {"melody": False, "bassline": False, "structure": False}},
        ).json()
        jid = job["id"]
        for _ in range(120):
            cur = client.get(f"/jobs/{jid}", headers=headers).json()
            if cur["status"] in ("succeeded", "failed", "cancelled"):
                break
            time.sleep(0.1)
        assert cur["status"] == "succeeded", cur
        analysis = cur["result"]["analysis"]
        assert analysis["data"]["key"]["tonic"] == "C"
        assert analysis["data"]["loudness"]["integrated_lufs"] is not None

        # Second run hits analysis cache!
        job2 = client.post(
            f"/projects/{pid}/analyze",
            headers=headers,
            json={"audio_version_id": vid, "config": {"melody": False, "bassline": False, "structure": False}},
        ).json()
        for _ in range(50):
            cur2 = client.get(f"/jobs/{job2['id']}", headers=headers).json()
            if cur2["status"] == "succeeded":
                break
            time.sleep(0.05)
        assert cur2["result"]["cached"] is True

        # Clean 404 on unknown project
        assert client.get("/projects/pj_does_not_exist", headers=headers).status_code == 404

    app.state.job_manager.shutdown()
