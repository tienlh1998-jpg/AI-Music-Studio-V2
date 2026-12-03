"""Tests for Phase 9 — AI Composer (MIDI/MusicXML/WAV synth) & Experimental Music Lab."""

from __future__ import annotations

from pathlib import Path

import pretty_midi
from fastapi.testclient import TestClient

from backend.api import create_app
from engines.composition import analyze_lyrics_singability, compose_song_idea
from engines.experimental import dna_to_midi, euclidean_rhythm, text_to_midi


def test_composer_generates_real_midi_musicxml_and_wav(tmp_path: Path) -> None:
    res = compose_song_idea(tmp_path, tonic="C", scale="major", mood="ballad", bpm=96, bars=4, seed=7)
    mid = Path(res["midi_path"])
    xml = Path(res["musicxml_path"])
    wav = Path(res["preview_wav_path"])
    assert mid.exists() and xml.exists() and wav.exists()
    pm = pretty_midi.PrettyMIDI(str(mid))
    assert len(pm.instruments) == 3
    assert len(pm.instruments[1].notes) >= 8
    assert "<score-partwise" in xml.read_text(encoding="utf-8")

    sing = analyze_lyrics_singability("[Verse]\nChiều nay mưa rơi\nMột câu hát rất dài có hơn mười lăm âm tiết để kiểm tra hơi thở khi hát")
    assert sing["line_count"] == 2
    assert len(sing["warnings"]) == 1


def test_experimental_music_lab_dna_text_euclidean(tmp_path: Path) -> None:
    assert sum(euclidean_rhythm(3, 8)) == 3 and len(euclidean_rhythm(3, 8)) == 8
    assert sum(euclidean_rhythm(5, 8)) == 5

    dna = dna_to_midi("ATCGATCGTTAG", tmp_path / "dna.mid")
    assert dna["notes"] == 12
    assert len(pretty_midi.PrettyMIDI(dna["midi_path"]).instruments[0].notes) == 12

    txt = text_to_midi("Xin chao Viet Nam", tmp_path / "txt.mid")
    assert txt["notes"] == 14


def test_phase9_api_endpoints(tmp_path: Path) -> None:
    token = "p9-tok"
    app = create_app(data_dir=tmp_path / "data", api_token=token)
    h = {"Authorization": f"Bearer {token}"}
    with TestClient(app) as client:
        pj = client.post("/projects", headers=h, json={"name": "Composer Project"}).json()
        comp = client.post(f"/projects/{pj['id']}/compose", headers=h, json={"tonic": "G", "bars": 4}).json()
        assert comp["midi_filename"].endswith(".mid")
        assert client.get(f"{comp['midi_download_url']}?token={token}").status_code == 200

        dna = client.post(f"/projects/{pj['id']}/music-lab/dna", headers=h, json={"sequence": "ACGTACGT"}).json()
        assert dna["notes"] == 8

        euc = client.post("/music-lab/euclidean", headers=h, json={"pulses": 3, "steps": 8}).json()
        assert len(euc["pattern"]) == 8 and sum(euc["pattern"]) == 3
    app.state.job_manager.shutdown()
