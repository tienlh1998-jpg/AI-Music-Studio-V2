"""Smart MIDI Arranger — turns detected song Chords + BPM into clean multi-track studio MIDI.

Generates zero-AI-artifact backing tracks (Piano Arpeggio, Acoustic Guitar Strum, Electric Bass,
GM Drums) ready for VST3 instruments in REAPER (Spitfire LABS, Ample Guitar, SSD5) or local preview.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pretty_midi

from engines.composition.composer import _synth_preview_wav

ENGINE_ID = "comp.smart_arranger"
ENGINE_VERSION = "0.1.0"

ARRANGEMENT_STYLES = {
    "ballad_piano_arpeggio": "Ballad Piano Arpeggio + Soft Guitar + Warm Bass + Light Drums",
    "acoustic_guitar_strum": "Acoustic Guitar Strumming + Pad Piano + Root Bass + Light Groove",
    "pop_groove": "Pop Keys + Tight Bass + 4/4 Pop Drum Kit",
    "rnb_rhodes": "R&B Rhodes Voicings + Deep Sub Bass + Rimshot Groove",
}


def generate_arrangement_midi(
    analysis_data: dict[str, Any],
    dest_mid: Path,
    style: str = "ballad_piano_arpeggio",
    preview_wav: Path | None = None,
) -> dict[str, Any]:
    """Build a 4-track studio MIDI backing arrangement locked to the song's real chords & BPM."""
    bpm = float((analysis_data.get("tempo") or {}).get("global_bpm") or 100.0)
    # Normalize double-time ballad BPM (e.g. 143.55 -> 71.78) for ballad styles if > 130
    effective_bpm = bpm / 2.0 if ("ballad" in style and bpm > 130.0) else bpm
    effective_bpm = max(55.0, min(180.0, effective_bpm))
    spb = 60.0 / effective_bpm

    chords = [c for c in (analysis_data.get("chords") or []) if c.get("label") != "N" and c.get("pitch_classes")]
    if not chords:
        raise ValueError("No chord events found in Music Intelligence analysis to arrange.")

    pm = pretty_midi.PrettyMIDI(initial_tempo=effective_bpm)
    piano = pretty_midi.Instrument(program=4 if style == "rnb_rhodes" else 0, name="Keys_Piano")
    guitar = pretty_midi.Instrument(program=25, name="Acoustic_Guitar")
    bass = pretty_midi.Instrument(program=33, name="Electric_Bass")
    drums = pretty_midi.Instrument(program=0, is_drum=True, name="Studio_Drums")

    total_end = max(float(c["end"]) for c in chords)

    for c in chords:
        st, en = float(c["start"]), float(c["end"])
        dur = en - st
        if dur < 0.15:
            continue
        pcs = [int(p) % 12 for p in c["pitch_classes"]]
        root = pcs[0]
        # Build clean 4-note voicing (root, 3rd, 5th, octave)
        voicing = [48 + root] + [60 + p for p in pcs]
        if len(voicing) < 4:
            voicing.append(72 + root)

        # 1. Keys / Piano pattern
        if style == "ballad_piano_arpeggio":
            step = spb / 2.0  # 8th-note broken chord arpeggio
            t = st
            idx = 0
            while t < en - 0.05:
                note_p = voicing[idx % len(voicing)]
                piano.notes.append(pretty_midi.Note(velocity=72 if idx % 2 == 0 else 60, pitch=note_p,
                                                    start=t, end=min(en, t + step * 1.4)))
                t += step
                idx += 1
        else:
            # Warm sustained block chord on chord onset (and re-attack every 2 beats)
            t = st
            while t < en - 0.05:
                nd = min(en - t, spb * 2.0)
                for p in voicing[1:]:
                    piano.notes.append(pretty_midi.Note(velocity=68, pitch=p, start=t, end=t + nd - 0.03))
                t += spb * 2.0

        # 2. Acoustic Guitar gentle strum (subtle 12ms per-string roll)
        t = st
        strum_step = spb if style == "acoustic_guitar_strum" else spb * 2.0
        while t < en - 0.05:
            g_voicing = [52 + ((p - 4) % 12) for p in pcs] + [64 + root]
            for s_idx, gp in enumerate(sorted(set(g_voicing))):
                gs = t + s_idx * 0.012
                ge = min(en, t + strum_step - 0.03)
                if ge > gs + 0.04:
                    guitar.notes.append(pretty_midi.Note(velocity=66 - s_idx * 3, pitch=gp, start=gs, end=ge))
            t += strum_step

        # 3. Clean Electric Bass (root on beat 1, root/5th on beat 3)
        bass_root = 36 + root
        bass_fifth = 36 + ((root + 7) % 12)
        t = st
        beat_idx = 0
        while t < en - 0.08:
            bp = bass_root if beat_idx % 2 == 0 else bass_fifth
            bd = min(en - t, spb * 2.0) - 0.04
            if bd > 0.05:
                bass.notes.append(pretty_midi.Note(velocity=84 if beat_idx % 2 == 0 else 74, pitch=bp, start=t, end=t + bd))
            t += spb * 2.0
            beat_idx += 1

    # 4. Studio Drums synced to effective_bpm (GM: Kick=36, Snare=38/37, ClosedHat=42)
    snare_note = 37 if style == "rnb_rhodes" else 38  # side-stick for R&B
    t = 0.0
    step_idx = 0
    step_s = spb / 2.0  # 8th-note grid
    while t < total_end - 0.05:
        pos8 = step_idx % 8
        # Hi-hat on every 8th note
        drums.notes.append(pretty_midi.Note(velocity=58 if pos8 % 2 == 0 else 44, pitch=42, start=t, end=t + 0.08))
        # Kick on 1 and (for pop/rnb) 3-and
        if pos8 == 0 or (pos8 == 5 and style in ("pop_groove", "rnb_rhodes")):
            drums.notes.append(pretty_midi.Note(velocity=92, pitch=36, start=t, end=t + 0.12))
        # Snare / rimshot on beats 2 & 4 (pos 2 & 6)
        if pos8 in (2, 6):
            drums.notes.append(pretty_midi.Note(velocity=82 if style != "ballad_piano_arpeggio" else 68,
                                                pitch=snare_note, start=t, end=t + 0.12))
        t += step_s
        step_idx += 1

    pm.instruments.extend([piano, guitar, bass, drums])
    dest_mid.parent.mkdir(parents=True, exist_ok=True)
    pm.write(str(dest_mid))

    if preview_wav is not None:
        # Synthesize harmonic tracks only (skip GM drum channel for sine synth preview)
        pm_harm = pretty_midi.PrettyMIDI(initial_tempo=effective_bpm)
        pm_harm.instruments.extend([piano, guitar, bass])
        _synth_preview_wav(pm_harm, preview_wav)

    return {
        "engine_id": ENGINE_ID,
        "engine_version": ENGINE_VERSION,
        "style": style,
        "bpm": round(effective_bpm, 2),
        "midi_path": str(dest_mid),
        "filename": dest_mid.name,
        "preview_wav_path": str(preview_wav) if preview_wav else None,
        "tracks": {
            "Keys_Piano": len(piano.notes),
            "Acoustic_Guitar": len(guitar.notes),
            "Electric_Bass": len(bass.notes),
            "Studio_Drums": len(drums.notes),
        },
        "size_bytes": dest_mid.stat().st_size,
    }
