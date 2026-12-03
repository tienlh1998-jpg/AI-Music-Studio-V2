"""Real verification tests for all recovered Phase 0 modules (no mocks for engines)."""

from __future__ import annotations

import json
import os
import stat
import zipfile
from pathlib import Path

import numpy as np
import pytest
from pydantic import ValidationError

from backend.core.config import DEFAULT_SETTINGS, Settings
from backend.core.utils import (
    PathSecurityError,
    cache_key,
    new_id,
    redact,
    safe_join,
    setup_logging,
    sha256_file,
    slugify,
)
from backend.project_manager.manager import Project, ProjectError, ProjectManager
from engines.common import audio_io
from engines.music_intelligence import librosa_engine
from schemas.music import (
    ALL_MODELS,
    AnalysisResult,
    AudioAsset,
    AudioVersion,
    ChordEvent,
    Evidence,
    Finding,
    FindingCategory,
    KeyEstimate,
    NoteEvent,
    PitchContour,
    RepairProposal,
    TempoMap,
)

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "generated"


@pytest.fixture(scope="session")
def fixtures_dir() -> Path:
    if not (FIXTURES_DIR / "ground_truth.json").exists():
        from tests.fixtures.generate_fixtures import main as gen_main

        gen_main(FIXTURES_DIR)
    return FIXTURES_DIR


# --------------------------------------------------------------------------- config & utils
def test_settings_persistence_and_validation(tmp_path: Path) -> None:
    sp = tmp_path / "settings.json"
    s = Settings(sp)
    assert s.get("language") == DEFAULT_SETTINGS["language"]
    s.update({"language": "en", "theme": "light"})
    s2 = Settings(sp)
    assert s2.get("language") == "en"
    assert s2.get("theme") == "light"
    with pytest.raises(ValueError, match="Unknown settings"):
        s.update({"nonexistent_key": 1})
    with pytest.raises(ValueError):
        s.update({"openai_api_key": "sk-test1234567890123"})


def test_utils_security_and_helpers(tmp_path: Path) -> None:
    # safe_join blocks traversal & absolute paths
    assert safe_join(tmp_path, "sub/file.txt") == (tmp_path / "sub" / "file.txt").resolve()
    with pytest.raises(PathSecurityError):
        safe_join(tmp_path, "../escape.txt")
    with pytest.raises(PathSecurityError):
        safe_join(tmp_path, str(tmp_path / "abs.txt"))
    with pytest.raises(PathSecurityError):
        safe_join(tmp_path, "C:/Windows/win.ini")

    # redact hides secrets
    msg = "Authorization: Bearer sk-abc123456789012345 and api_key=mysecretvalue AIzaSyA1234567890123456789"
    red = redact(msg)
    assert "sk-abc123456789012345" not in red
    assert "mysecretvalue" not in red
    assert "AIzaSyA1234567890123456789" not in red

    # slugify handles Vietnamese characters
    assert slugify("Bài hát Đêm Đông!") == "bai-hat-dem-dong"
    assert slugify("   ") == "project"

    # hashing & cache_key determinism
    f = tmp_path / "a.bin"
    f.write_bytes(b"hello world")
    assert len(sha256_file(f)) == 64
    k1 = cache_key("abc", "eng", "1.0", {"a": 1, "b": 2})
    k2 = cache_key("abc", "eng", "1.0", {"b": 2, "a": 1})
    assert k1 == k2

    # logging setup
    lg = setup_logging(tmp_path)
    assert lg.name == "ams"


# --------------------------------------------------------------------------- UMDL schemas
def test_umdl_schemas_validation_and_roundtrip() -> None:
    assert len(ALL_MODELS) >= 20
    asset = AudioAsset(id=new_id("as_"), project_id="pj_1", name="Demo")
    assert asset.kind == "original"

    # extra="forbid" enforced
    with pytest.raises(ValidationError):
        AudioAsset(id="as_1", project_id="pj_1", name="x", unknown_field=123)  # type: ignore

    finding = Finding(
        id="fd_1",
        rule_id="harmony.bass_conflict",
        start=1.0,
        end=3.4,
        bar=1,
        beat=1.0,
        category=FindingCategory.LIKELY,
        severity="medium",
        confidence=0.82,
        title="Bass note conflicts with chord",
        explanation="F# bass under C major triad",
        evidence=[Evidence(kind="chord", description="C major", data={"root": "C"})],
        alternative_interpretations=["Intentional pedal tone / slash chord"],
        repairs=[RepairProposal(description="Move bass to C or E", scope="section")],
    )
    res = AnalysisResult(
        id="an_1",
        audio_version_id="av_1",
        analysis_type="theory",
        engine_id="theory.rules",
        engine_version="0.1.0",
        input_hash="deadbeef",
        cache_key="cafebabe",
        duration_s=0.42,
        confidence=0.82,
        data={"findings": [finding.model_dump()]},
    )
    raw = res.model_dump_json()
    parsed = AnalysisResult.model_validate_json(raw)
    assert parsed.engine_id == "theory.rules"
    assert parsed.schema_version == "1.0.0"

    # spot check other key models
    assert KeyEstimate(start=0.0, end=10.0, tonic="C", mode="major").tonic == "C"
    assert ChordEvent(start=0.0, end=2.0, label="Am").label == "Am"
    assert NoteEvent(start=0.0, end=0.5, pitch=69.0).pitch == 69.0
    assert PitchContour(hop_s=0.02, times=[0.0], f0_hz=[440.0]).f0_hz == [440.0]
    assert TempoMap(global_bpm=120.0).global_bpm == 120.0


# --------------------------------------------------------------------------- audio_io
def test_audio_io_probe_load_resample_save(fixtures_dir: Path, tmp_path: Path) -> None:
    wav = fixtures_dir / "sine_440.wav"
    info = audio_io.probe(wav)
    assert info.sample_rate == 44100
    assert info.channels == 1
    assert abs(info.duration_s - 3.0) < 0.02

    # load stereo fixture + mono downmix + resample
    st = fixtures_dir / "stereo_phase_inverted.wav"
    y2, sr2 = audio_io.load(st, mono=False)
    assert y2.shape[1] == 2 and sr2 == 44100
    ym, srm = audio_io.load(wav, sr=22050, mono=True)
    assert ym.ndim == 1 and srm == 22050
    assert abs(len(ym) / srm - 3.0) < 0.02

    # save WAV, FLAC, MP3 (FFmpeg)
    for ext in ("wav", "flac", "mp3"):
        out = tmp_path / f"out.{ext}"
        audio_io.save(out, y2, sr2)
        assert out.exists() and out.stat().st_size > 1000
        inf = audio_io.probe(out)
        assert inf.sample_rate == sr2

    # error handling
    with pytest.raises(audio_io.AudioDecodeError):
        audio_io.probe(tmp_path / "missing.wav")
    with pytest.raises(audio_io.AudioDecodeError):
        audio_io.save(tmp_path / "bad.xyz", y2, sr2)


# --------------------------------------------------------------------------- ProjectManager
def test_project_manager_lifecycle_and_integrity(fixtures_dir: Path, tmp_path: Path) -> None:
    pm = ProjectManager(root=tmp_path / "projects")
    p = pm.create("Bài Hát Thử Nghiệm", description="Phase 0 verification")
    assert p.name == "Bài Hát Thử Nghiệm"
    assert len(pm.list()) == 1

    # import audio + read-only original + duplicate detection
    v1 = p.import_audio(fixtures_dir / "click_120bpm.wav", kind="suno_version", tags=["v1", "test"])
    assert v1["read_only"] is True
    orig_file = p.path(v1["relative_path"])
    assert orig_file.exists()
    assert not (os.stat(orig_file).st_mode & stat.S_IWRITE)

    v1_dup = p.import_audio(fixtures_dir / "click_120bpm.wav")
    assert v1_dup.get("duplicate") is True and v1_dup["id"] == v1["id"]

    # non-destructive derived version
    derived_p = p.derived_path("edit_1.wav")
    y, sr = audio_io.load(orig_file)
    audio_io.save(derived_p, y * 0.5, sr)
    v2 = p.add_derived_version(v1["id"], derived_p, processing=[{"op": "gain", "db": -6.0}], label="gain_-6db")
    assert v2["parent_version_id"] == v1["id"]
    assert p.verify_integrity() == []

    # lyrics, prompts, version links
    ly = p.add_lyrics("Xin chào Việt Nam", language="vi")
    pr = p.add_prompt("suno_style", "indie pop, warm acoustic guitar, 120 bpm")
    lk = p.link_version(v1["id"], lyrics_id=ly["id"], prompt_id=pr["id"], user_rating=4, user_notes="Good hook")
    assert lk["user_rating"] == 4
    assert p.get_link(v1["id"])["lyrics_id"] == ly["id"]

    # analysis cache store/retrieve
    ck = cache_key(v1["sha256"], "mi.librosa_baseline", "0.1.0", {})
    p.store_analysis({
        "id": new_id("an_"),
        "audio_version_id": v1["id"],
        "analysis_type": "music_intelligence",
        "engine_id": "mi.librosa_baseline",
        "engine_version": "0.1.0",
        "cache_key": ck,
        "data": {"bpm": 120.0},
    })
    assert p.cached_analysis(ck)["data"]["bpm"] == 120.0
    assert p.latest_analysis(v1["id"], "music_intelligence")["data"]["bpm"] == 120.0

    # rename, duplicate, archive, backup, portable package
    p.rename("Renamed Song")
    assert Project(p.root).name == "Renamed Song"
    p_dup = pm.duplicate(p.id, "Cloned Song")
    assert p_dup.id != p.id
    bk = p.backup()
    assert zipfile.is_zipfile(bk)
    pkg = p.package(tmp_path / "portable.zip")
    assert zipfile.is_zipfile(pkg)

    pm.set_archived(p_dup.id, True)
    assert len(pm.list(include_archived=False)) == 1
    assert len(pm.list(include_archived=True)) == 2

    # validation errors
    with pytest.raises(ProjectError):
        pm.create("   ")
    with pytest.raises(ProjectError):
        p.link_version(v1["id"], user_rating=9)


# --------------------------------------------------------------------------- librosa_engine
def test_librosa_engine_real_fixtures(fixtures_dir: Path) -> None:
    # 1. Click track 120 BPM
    y, sr = audio_io.load(fixtures_dir / "click_120bpm.wav", mono=True)
    res_click = librosa_engine.analyze(y, sr, config={"melody": False, "bassline": False, "structure": False})
    bpm = res_click["tempo"]["global_bpm"]
    assert abs(bpm - 120.0) < 3.0 or abs(bpm - 60.0) < 3.0, f"Unexpected BPM {bpm}"
    assert len(res_click["beats"]) >= 12

    # 2. C major progression (I-V-vi-IV) at 100 BPM
    y, sr = audio_io.load(fixtures_dir / "prog_C_major_100bpm.wav", mono=True)
    res_prog = librosa_engine.analyze(y, sr, config={"melody": False, "bassline": True, "structure": True})
    assert res_prog["key"]["tonic"] in ("C", "A")  # C major or relative A minor
    labels = {c["label"] for c in res_prog["chords"]}
    assert {"C", "G", "Am", "F"}.issubset(labels), f"Missing expected chords in {labels}"
    assert len(res_prog["bass_notes"]) > 0

    # 3. Vocal contour pitch tracking
    y, sr = audio_io.load(fixtures_dir / "vocal_contour.wav", mono=True)
    res_voc = librosa_engine.analyze(y, sr, config={"melody": True, "bassline": False, "structure": False})
    pitches = [n["pitch"] for n in res_voc["melody_notes"]]
    assert 60 in pitches and 67 in pitches, f"Expected pitches 60 & 67 in {pitches}"
