"""AI Composer & Songwriting Studio — original progression, melody, bassline, MIDI, MusicXML & WAV preview."""

from __future__ import annotations

import random
import re
from pathlib import Path
from typing import Any

import music21
import numpy as np
import pretty_midi

from engines.common import audio_io

ENGINE_ID = "comp.symbolic_composer"
ENGINE_VERSION = "0.1.0"

TONIC_PC = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5,
            "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11}

SCALES: dict[str, list[int]] = {
    "major": [0, 2, 4, 5, 7, 9, 11],
    "minor": [0, 2, 3, 5, 7, 8, 10],
    "dorian": [0, 2, 3, 5, 7, 9, 10],
    "mixolydian": [0, 2, 4, 5, 7, 9, 10],
    "pentatonic_major": [0, 2, 4, 7, 9],
    "pentatonic_minor": [0, 3, 5, 7, 10],
}

PROGRESSIONS: dict[str, list[int]] = {
    "ballad": [0, 4, 5, 3],      # I - V - vi - IV
    "melancholic": [5, 3, 0, 4], # vi - IV - I - V
    "upbeat": [0, 3, 4, 0],      # I - IV - V - I
    "cinematic": [0, 5, 3, 4],   # I - vi - IV - V
}


def analyze_lyrics_singability(text: str) -> dict[str, Any]:
    """Count syllables per line, estimate end-rhymes, and flag long breath lines."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip() and not ln.strip().startswith("[")]
    analyzed = []
    warnings = []
    for idx, ln in enumerate(lines, start=1):
        words = re.findall(r"[A-Za-zÀ-ỹà-ỹđĐ]+", ln)
        last = words[-1].lower() if words else ""
        rhyme_tail = last[-2:] if len(last) >= 2 else last
        analyzed.append({"line": idx, "text": ln, "syllables": len(words), "rhyme_tail": rhyme_tail})
        if len(words) > 14:
            warnings.append(f"Line {idx} has {len(words)} syllables (>14): may require an extra breath.")
    return {"line_count": len(analyzed), "lines": analyzed, "warnings": warnings}


def _synth_preview_wav(pm: pretty_midi.PrettyMIDI, dest_wav: Path, sr: int = 22050) -> None:
    """Legal, dependency-free additive synthesizer preview (no copyrighted SoundFonts)."""
    dur = pm.get_end_time() + 0.4
    buf = np.zeros(int(dur * sr), dtype=np.float32)
    for inst in pm.instruments:
        amp = 0.08 if inst.name == "Chords" else (0.16 if inst.name == "Melody" else 0.14)
        for n in inst.notes:
            i0 = max(0, int(n.start * sr))
            i1 = min(len(buf), int(n.end * sr))
            if i1 <= i0 + 8:
                continue
            t = np.arange(i1 - i0, dtype=np.float32) / sr
            freq = 440.0 * (2.0 ** ((n.pitch - 69) / 12.0))
            sig = np.sin(2 * np.pi * freq * t) + 0.3 * np.sin(4 * np.pi * freq * t)
            a = min(int(0.015 * sr), len(t))
            r = min(int(0.04 * sr), len(t))
            env = np.ones_like(t)
            env[:a] = np.linspace(0, 1, a)
            env[-r:] *= np.linspace(1, 0, r)
            buf[i0:i1] += (amp * sig * env).astype(np.float32)
    pk = float(np.max(np.abs(buf))) if buf.size else 1.0
    if pk > 0.85:
        buf = buf * (0.85 / pk)
    audio_io.save(dest_wav, buf, sr, subtype="PCM_16")


def compose_song_idea(
    out_dir: Path,
    tonic: str = "C",
    scale: str = "major",
    mood: str = "ballad",
    bpm: float = 96.0,
    bars: int = 8,
    seed: int = 42,
    export_musicxml: bool = True,
    export_wav_preview: bool = True,
) -> dict[str, Any]:
    """Generate an original chord progression, melody & bassline into MIDI, MusicXML, and WAV."""
    rng = random.Random(int(seed))
    root_pc = TONIC_PC.get(tonic, 0)
    sc = SCALES.get(scale, SCALES["major"])
    prog_degs = PROGRESSIONS.get(mood, PROGRESSIONS["ballad"])
    bpm = max(50.0, min(200.0, float(bpm)))
    spb = 60.0 / bpm
    bar_dur = 4.0 * spb

    pm = pretty_midi.PrettyMIDI(initial_tempo=bpm)
    ch_inst = pretty_midi.Instrument(program=0, name="Chords")
    mel_inst = pretty_midi.Instrument(program=73, name="Melody")
    bass_inst = pretty_midi.Instrument(program=33, name="Bass")

    m21_stream = music21.stream.Score()
    m21_part = music21.stream.Part()
    m21_part.append(music21.tempo.MetronomeMark(number=bpm))

    chord_summary: list[dict[str, Any]] = []
    prev_mel_deg = 2

    for b in range(max(4, min(32, int(bars)))):
        deg = prog_degs[b % len(prog_degs)] % len(sc)
        triad_pcs = [(root_pc + sc[(deg + step) % len(sc)]) % 12 for step in (0, 2, 4)]
        t0 = b * bar_dur
        t1 = t0 + bar_dur

        # Chords
        for pc in triad_pcs:
            ch_inst.notes.append(pretty_midi.Note(velocity=72, pitch=60 + pc, start=t0, end=t1 - 0.04))
        # Bass (root on beat 1 & 3)
        bass_p = 36 + triad_pcs[0]
        bass_inst.notes.append(pretty_midi.Note(velocity=88, pitch=bass_p, start=t0, end=t0 + 2 * spb - 0.04))
        bass_inst.notes.append(pretty_midi.Note(velocity=82, pitch=bass_p, start=t0 + 2 * spb, end=t1 - 0.04))

        # Melody (stepwise motif + occasional chord-tone leap)
        beat_cursor = 0.0
        while beat_cursor < 4.0 - 1e-6:
            dur_beats = rng.choice([0.5, 1.0, 1.0, 1.5])
            dur_beats = min(dur_beats, 4.0 - beat_cursor)
            if beat_cursor == 0.0:
                cur_deg = (deg + rng.choice([0, 2, 4])) % len(sc)
            else:
                cur_deg = (prev_mel_deg + rng.choice([-1, 0, 1, 1, -1, 2])) % len(sc)
            prev_mel_deg = cur_deg
            pitch = 72 + ((root_pc + sc[cur_deg]) % 12)
            ns, ne = t0 + beat_cursor * spb, t0 + (beat_cursor + dur_beats) * spb - 0.03
            mel_inst.notes.append(pretty_midi.Note(velocity=94, pitch=pitch, start=ns, end=max(ns + 0.05, ne)))
            n_m21 = music21.note.Note(pitch)
            n_m21.quarterLength = dur_beats
            m21_part.append(n_m21)
            beat_cursor += dur_beats

        chord_summary.append({"bar": b + 1, "start": round(t0, 3), "end": round(t1, 3), "pitch_classes": triad_pcs})

    pm.instruments.extend([ch_inst, mel_inst, bass_inst])
    out_dir.mkdir(parents=True, exist_ok=True)
    mid_path = out_dir / f"composed_{tonic}_{scale}_{seed}.mid"
    pm.write(str(mid_path))

    xml_path = None
    if export_musicxml:
        m21_stream.append(m21_part)
        xml_path = out_dir / f"composed_{tonic}_{scale}_{seed}.musicxml"
        m21_stream.write("musicxml", fp=str(xml_path))

    wav_path = None
    if export_wav_preview:
        wav_path = out_dir / f"composed_{tonic}_{scale}_{seed}_preview.wav"
        _synth_preview_wav(pm, wav_path)

    return {
        "engine_id": ENGINE_ID,
        "engine_version": ENGINE_VERSION,
        "tonic": tonic,
        "scale": scale,
        "mood": mood,
        "bpm": bpm,
        "bars": len(chord_summary),
        "midi_path": str(mid_path),
        "midi_filename": mid_path.name,
        "musicxml_path": str(xml_path) if xml_path else None,
        "musicxml_filename": xml_path.name if xml_path else None,
        "preview_wav_path": str(wav_path) if wav_path else None,
        "melody_notes": len(mel_inst.notes),
        "chord_bars": chord_summary,
    }
