"""Export Music Intelligence analysis (chords, melody, bassline) to a multi-track MIDI file."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pretty_midi


def export_analysis_to_midi(analysis_data: dict[str, Any], dest_path: Path) -> dict[str, Any]:
    """Build a valid multi-track MIDI file from UMDL Music Intelligence data."""
    bpm = float((analysis_data.get("tempo") or {}).get("global_bpm") or 120.0)
    bpm = max(30.0, min(280.0, bpm))
    pm = pretty_midi.PrettyMIDI(initial_tempo=bpm)

    # Track 1: Chords (Acoustic Grand Piano, program 0)
    chords = analysis_data.get("chords") or []
    chord_inst = pretty_midi.Instrument(program=0, name="Chords")
    chord_count = 0
    for c in chords:
        pcs = c.get("pitch_classes") or []
        start, end = float(c.get("start", 0.0)), float(c.get("end", 0.0))
        if not pcs or end <= start + 0.02:
            continue
        for pc in pcs:
            pitch = int(60 + (int(pc) % 12))
            chord_inst.notes.append(pretty_midi.Note(velocity=70, pitch=pitch, start=start, end=end))
        chord_count += 1
    if chord_inst.notes:
        pm.instruments.append(chord_inst)

    # Track 2: Melody (Lead / Flute, program 73)
    mel_notes = analysis_data.get("melody_notes") or []
    mel_inst = pretty_midi.Instrument(program=73, name="Melody")
    for n in mel_notes:
        start, end = float(n.get("start", 0.0)), float(n.get("end", 0.0))
        pitch = int(round(float(n.get("pitch", 60))))
        if 0 <= pitch <= 127 and end > start + 0.02:
            mel_inst.notes.append(pretty_midi.Note(velocity=95, pitch=pitch, start=start, end=end))
    if mel_inst.notes:
        pm.instruments.append(mel_inst)

    # Track 3: Bassline (Electric Bass, program 33)
    bass_notes = analysis_data.get("bass_notes") or []
    bass_inst = pretty_midi.Instrument(program=33, name="Bass")
    for n in bass_notes:
        start, end = float(n.get("start", 0.0)), float(n.get("end", 0.0))
        pitch = int(round(float(n.get("pitch", 40))))
        if 0 <= pitch <= 127 and end > start + 0.02:
            bass_inst.notes.append(pretty_midi.Note(velocity=90, pitch=pitch, start=start, end=end))
    if bass_inst.notes:
        pm.instruments.append(bass_inst)

    dest_path.parent.mkdir(parents=True, exist_ok=True)
    pm.write(str(dest_path))
    return {
        "path": str(dest_path),
        "filename": dest_path.name,
        "tempo_bpm": round(bpm, 2),
        "tracks": len(pm.instruments),
        "chord_events": chord_count,
        "melody_notes": len(mel_inst.notes),
        "bass_notes": len(bass_inst.notes),
        "size_bytes": dest_path.stat().st_size,
    }
