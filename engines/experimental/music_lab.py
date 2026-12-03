"""Experimental Music Lab — DNA-to-MIDI, Text-to-MIDI, and Bjorklund Euclidean Rhythm."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pretty_midi

PENTATONIC = [0, 2, 4, 7, 9, 12, 14, 16]


def euclidean_rhythm(pulses: int, steps: int) -> list[int]:
    """Bjorklund algorithm returning a binary pattern of ``pulses`` distributed over ``steps``."""
    steps = max(1, min(64, int(steps)))
    pulses = max(0, min(steps, int(pulses)))
    if pulses == 0:
        return [0] * steps
    if pulses == steps:
        return [1] * steps
    groups = [[1] for _ in range(pulses)] + [[0] for _ in range(steps - pulses)]
    while True:
        last = groups[-1]
        split_idx = next((i for i, g in enumerate(groups) if g == last), len(groups))
        if split_idx == 0 or len(groups) - split_idx <= 1:
            break
        rem = groups[split_idx:]
        head = groups[:split_idx]
        n = min(len(head), len(rem))
        groups = [head[i] + rem[i] for i in range(n)] + head[n:] + rem[n:]
    return [bit for g in groups for bit in g]


def dna_to_midi(sequence: str, dest_mid: Path, bpm: float = 110.0, root_midi: int = 60) -> dict[str, Any]:
    """Map DNA/RNA bases (A, C, G, T/U) into a scale-quantized MIDI melody."""
    clean = [ch for ch in sequence.upper() if ch in ("A", "C", "G", "T", "U")]
    if not clean:
        raise ValueError("DNA sequence must contain at least one of A, C, G, T, U")
    base_map = {"A": 0, "C": 2, "G": 4, "T": 7, "U": 7}
    spb = 60.0 / max(40.0, min(220.0, float(bpm)))
    step_s = spb / 2.0  # eighth notes

    pm = pretty_midi.PrettyMIDI(initial_tempo=bpm)
    inst = pretty_midi.Instrument(program=11, name="DNA_Melody")
    for idx, ch in enumerate(clean):
        octave_shift = 12 if (idx % 3 == 2 and ch in ("G", "T", "U")) else 0
        pitch = root_midi + base_map[ch] + octave_shift
        inst.notes.append(pretty_midi.Note(velocity=85, pitch=pitch, start=idx * step_s, end=(idx + 0.9) * step_s))
    pm.instruments.append(inst)
    dest_mid.parent.mkdir(parents=True, exist_ok=True)
    pm.write(str(dest_mid))
    return {"mode": "dna_to_midi", "bases": len(clean), "notes": len(inst.notes),
            "midi_path": str(dest_mid), "filename": dest_mid.name}


def text_to_midi(text: str, dest_mid: Path, bpm: float = 110.0, root_midi: int = 60) -> dict[str, Any]:
    """Map UTF-8 text characters into a pentatonic MIDI sequence."""
    chars = [ch for ch in text if not ch.isspace()]
    if not chars:
        raise ValueError("Text must contain non-whitespace characters")
    spb = 60.0 / max(40.0, min(220.0, float(bpm)))
    step_s = spb / 2.0
    pm = pretty_midi.PrettyMIDI(initial_tempo=bpm)
    inst = pretty_midi.Instrument(program=4, name="Text_Melody")
    for idx, ch in enumerate(chars[:128]):
        pitch = root_midi + PENTATONIC[ord(ch) % len(PENTATONIC)]
        inst.notes.append(pretty_midi.Note(velocity=80, pitch=pitch, start=idx * step_s, end=(idx + 0.85) * step_s))
    pm.instruments.append(inst)
    dest_mid.parent.mkdir(parents=True, exist_ok=True)
    pm.write(str(dest_mid))
    return {"mode": "text_to_midi", "chars": len(chars[:128]), "notes": len(inst.notes),
            "midi_path": str(dest_mid), "filename": dest_mid.name}
