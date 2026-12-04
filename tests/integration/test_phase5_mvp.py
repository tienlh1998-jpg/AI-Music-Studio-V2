"""End-to-end MVP integration tests (Phase 5): Comparison Lab, Suno Studio & AI Producer Agent."""

from __future__ import annotations

import time
from pathlib import Path

from fastapi.testclient import TestClient

from backend.api import create_app

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "generated"


def _wait_job(client: TestClient, headers: dict, job_id: str) -> dict:
    for _ in range(180):
        cur = client.get(f"/jobs/{job_id}", headers=headers).json()
        if cur["status"] in ("succeeded", "failed", "cancelled", "timeout"):
            return cur
        time.sleep(0.1)
    raise AssertionError(f"Job {job_id} timed out")


def test_mvp_multi_version_compare_suno_and_ai_producer(tmp_path: Path) -> None:
    token = "p5-mvp-tok"
    app = create_app(data_dir=tmp_path / "data", api_token=token)
    h = {"Authorization": f"Bearer {token}"}

    with TestClient(app) as client:
        # 1. Create project & import 2 versions (clean vs bass conflict)
        pj = client.post("/projects", headers=h, json={"name": "Suno MVP Comparison"}).json()
        pid = pj["id"]
        v_clean = client.post(
            f"/projects/{pid}/assets/import-path",
            headers=h,
            json={"file_path": str(FIXTURES / "prog_C_major_100bpm.wav"), "kind": "suno_version", "name": "Take A (Clean)"},
        ).json()
        v_clash = client.post(
            f"/projects/{pid}/assets/import-path",
            headers=h,
            json={"file_path": str(FIXTURES / "prog_bass_conflict.wav"), "kind": "suno_version", "name": "Take B (Bass Clash)"},
        ).json()

        # 2. Run Theory Audit on both (sequentially to avoid concurrent Numba cold-start contention)
        j1 = client.post(f"/projects/{pid}/theory-audit", headers=h, json={"audio_version_id": v_clean["id"]}).json()
        assert _wait_job(client, h, j1["id"])["status"] == "succeeded"
        j2 = client.post(f"/projects/{pid}/theory-audit", headers=h, json={"audio_version_id": v_clash["id"]}).json()
        assert _wait_job(client, h, j2["id"])["status"] == "succeeded"

        # 3. Suno lyrics, prompt builder & version linking
        ly = client.post(f"/projects/{pid}/lyrics", headers=h, json={"text": "[Verse 1]\nChiều nay mưa rơi"}).json()
        built = client.post("/suno/build-prompt", headers=h, json={"genre": "vpop_ballad", "bpm": 100, "key": "C major"}).json()
        assert "100 BPM" in built["style_prompt"] and "caveat" in built
        pr = client.post(f"/projects/{pid}/prompts", headers=h, json={"kind": "suno_style", "text": built["style_prompt"]}).json()
        client.post(f"/projects/{pid}/versions/{v_clean['id']}/link", headers=h, json={"lyrics_id": ly["id"], "prompt_id": pr["id"], "user_rating": 5})
        client.post(f"/projects/{pid}/versions/{v_clash['id']}/link", headers=h, json={"lyrics_id": ly["id"], "prompt_id": pr["id"], "user_rating": 2})

        # 4. Comparison Lab ranks clean take higher, provides loudness-match gain, separates scores
        cmp = client.post(f"/projects/{pid}/compare", headers=h, json={}).json()
        assert len(cmp["versions"]) == 2
        assert cmp["versions"][0]["version_id"] == v_clean["id"]
        assert cmp["versions"][0]["loudness_match_gain_db"] is not None
        assert cmp["versions"][0]["music_theory_findings"]["technical_issue_count"] == 0
        assert cmp["versions"][1]["music_theory_findings"]["technical_issue_count"] >= 1
        assert cmp["versions"][0]["user_preference_score"]["rating_0_to_5"] == 5

        # 5. Suno Regeneration Plan grounded in real findings
        plan = client.post(f"/projects/{pid}/versions/{v_clash['id']}/suno-plan?current_prompt=indie+pop", headers=h).json()
        assert plan["issue_count"] >= 1
        assert plan["overall_recommendation"] in ("section_inpaint", "whole_song_regen")
        assert "bass" in plan["improved_style_prompt"].lower()

        # 6. AI Producer Agent — local offline works with zero API keys
        ag = client.post("/ai/agent/run", headers=h, json={
            "project_id": pid, "goal": "Compare takes and suggest repairs", "mode": "advisor", "version_id": v_clash["id"]
        }).json()
        assert ag["provider"] == "local_offline"
        assert ag["comparison"] is not None and ag["regeneration_plan"] is not None
        assert "Theory Doctor" in ag["report"]

        # 7. Security boundary: cloud provider blocked when opt-in is False; secrets masked
        blocked = client.post("/ai/agent/run", headers=h, json={
            "project_id": pid, "goal": "Test", "mode": "advisor", "provider": "openai", "model": "gpt-4o-mini"
        })
        assert blocked.status_code == 403

        masked = client.post("/ai/providers/key", headers=h, json={"provider": "openai", "api_key": "sk-1234567890abcdef"}).json()
        assert "sk-1234567890abcdef" not in str(masked)
        assert masked["configured_keys_masked"]["openai"].startswith("sk-1")

        # 8. Custom AI provider CRUD & connectivity check
        added = client.post("/ai/providers/custom", headers=h, json={
            "id": "together_custom", "name": "Together AI", "endpoint": "https://api.together.xyz/v1",
            "default_model": "meta-llama/Llama-3.3-70B-Instruct-Turbo", "api_key": "tok-test-99999999"
        }).json()
        assert any(p["id"] == "together_custom" for p in added["providers"])
        tested = client.post("/ai/providers/test", headers=h, json={"provider": "together_custom"}).json()
        assert tested["ok"] is True
        deleted = client.delete("/ai/providers/custom/together_custom", headers=h).json()
        assert not any(p["id"] == "together_custom" for p in deleted["providers"])

        # 9. Multi-turn AI Producer Chat persistence & grounded answers
        c1 = client.post(f"/projects/{pid}/chat", headers=h, json={"message": "Giải thích lỗi nhạc lý", "version_id": v_clash["id"]}).json()
        assert len(c1["messages"]) == 2
        assert "nhạc lý" in c1["reply"]["content"].lower() or "bass" in c1["reply"]["content"].lower()
        c2 = client.post(f"/projects/{pid}/chat", headers=h, json={"message": "Gợi ý prompt Suno", "version_id": v_clash["id"]}).json()
        assert len(c2["messages"]) == 4
        assert client.delete(f"/projects/{pid}/chat", headers=h).status_code == 200
        assert client.get(f"/projects/{pid}/chat", headers=h).json() == []

    app.state.job_manager.shutdown()
