"""Tests for the 3-part Studio Re-Production Bundle: Basic Pitch ONNX, Smart MIDI Arranger, REAPER Audio+MIDI .rpp."""

from __future__ import annotations

from pathlib import Path

import pretty_midi

from engines.common import audio_io
from engines.composition.arranger import generate_arrangement_midi
from engines.music_intelligence import librosa_engine
from engines.transcription import transcribe_audio_to_midi
from integrations.reaper import export_reaper_project

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "generated"


def test_polyphonic_basic_pitch_arranger_and_reaper_midi_bundle(tmp_path: Path) -> None:
    wav = FIXTURES / "prog_C_major_100bpm.wav"

    # 1. Polyphonic Basic Pitch ONNX transcription on real audio
    bp_mid = tmp_path / "polyphonic.mid"
    bp_res = transcribe_audio_to_midi(wav, bp_mid)
    assert bp_mid.exists() and bp_res["notes_count"] >= 20
    pm_bp = pretty_midi.PrettyMIDI(str(bp_mid))
    assert sum(len(i.notes) for i in pm_bp.instruments) >= 20

    # 2. Smart 4-track MIDI Arranger from real Music Intelligence chords
    y, sr = audio_io.load(wav, mono=True)
    mi = librosa_engine.analyze(y, sr, config={"melody": False, "bassline": False, "structure": False})
    arr_mid = tmp_path / "arrangement.mid"
    arr_wav = tmp_path / "arrangement_preview.wav"
    arr_res = generate_arrangement_midi(mi, arr_mid, style="ballad_piano_arpeggio", preview_wav=arr_wav)
    assert arr_mid.exists() and arr_wav.exists()
    assert arr_res["tracks"]["Keys_Piano"] >= 16
    assert arr_res["tracks"]["Studio_Drums"] >= 16

    # 3. REAPER .rpp bundling Audio + MIDI tracks + Theory Markers
    rpp_p = tmp_path / "studio.rpp"
    rpp = export_reaper_project(
        rpp_p,
        tracks=[{"name": "Clean Vocals", "file_path": str(wav), "duration_s": 19.7}],
        midi_tracks=[
            {"name": "Polyphonic_Keys", "file_path": str(bp_mid), "duration_s": 19.7},
            {"name": "Ballad_Arrangement", "file_path": str(arr_mid), "duration_s": 19.7},
        ],
        markers=[{"time": 2.4, "label": "Check Harmony", "category": "likely_issue"}],
        tempo_bpm=100.0,
    )
    assert rpp["tracks"] == 1 and rpp["midi_tracks"] == 2 and rpp["markers"] == 1
    txt = rpp_p.read_text(encoding="utf-8")
    assert "<SOURCE MIDI" in txt and "Polyphonic_Keys" in txt and "MARKER 1" in txt
