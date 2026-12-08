"""Smart MIDI Arranger — turns detected song Chords + BPM + Energy into dynamic studio MIDI.

Supports both:
- Auto-detected style matching the original Suno track (BPM, key mode, Suno prompt hints)
- Dynamic section/energy-aware arrangement (soft Intro/Verse -> full Chorus -> gentle Outro)
- Manual style override (Ballad Piano, Acoustic Guitar, Pop Groove, R&B Rhodes)
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pretty_midi

from engines.composition.composer import _synth_preview_wav
from engines.composition.soundfont_renderer import render_midi_with_soundfont

ENGINE_ID = "comp.smart_arranger"
ENGINE_VERSION = "0.3.0"

ARRANGEMENT_STYLES = {
    "auto": "Tự động theo bài gốc Suno (Auto-Detect BPM/Key/Energy)",
    "ballad_piano_arpeggio": "Ballad Piano Arpeggio + Soft Guitar + Warm Bass + Light Drums",
    "acoustic_guitar_strum": "Acoustic Guitar Strumming + Pad Piano + Root Bass + Light Groove",
    "pop_groove": "Pop Keys + Tight Bass + 4/4 Pop Drum Kit",
    "rnb_rhodes": "R&B Rhodes Voicings + Deep Sub Bass + Rimshot Groove",
}


def detect_best_style(
    analysis_data: dict[str, Any],
    suno_style_hint: str = "",
) -> tuple[str, str]:
    """Infer the most fitting arrangement style from Suno prompt hints + measured BPM/mode."""
    hint = (suno_style_hint or "").lower()
    bpm = float((analysis_data.get("tempo") or {}).get("global_bpm") or 100.0)
    mode = str((analysis_data.get("key") or {}).get("mode") or "minor").lower()

    if any(k in hint for k in ("r&b", "rnb", "soul", "lofi", "lo-fi", "neo-soul", "rhodes", "chill")):
        return "rnb_rhodes", f"Phát hiện từ khóa R&B/Chill trong style gốc ({bpm:.0f} BPM)"
    if any(k in hint for k in ("acoustic", "guitar", "folk", "indie", "unplugged", "mộc")):
        return "acoustic_guitar_strum", f"Phát hiện từ khóa Acoustic/Guitar trong style gốc ({bpm:.0f} BPM)"
    if any(k in hint for k in ("ballad", "piano", "sad", "emotional", "nhạc buồn", "trữ tình", "v-pop ballad")):
        return "ballad_piano_arpeggio", f"Phát hiện từ khóa Ballad/Piano trong style gốc ({bpm:.0f} BPM)"
    if any(k in hint for k in ("pop", "dance", "edm", "rock", "upbeat", "funk", "disco", "synth")):
        return "pop_groove", f"Phát hiện từ khóa Pop/Upbeat trong style gốc ({bpm:.0f} BPM)"

    # Fallback purely from acoustic measurements (honest evidence)
    eff_bpm = bpm / 2.0 if (bpm > 132.0 and mode == "minor") else bpm
    if eff_bpm <= 86.0:
        if mode == "major":
            return "acoustic_guitar_strum", f"Nhịp chậm {eff_bpm:.0f} BPM giọng Trưởng -> gợi ý Acoustic Guitar"
        return "ballad_piano_arpeggio", f"Nhịp chậm {eff_bpm:.0f} BPM giọng Thứ -> gợi ý Ballad Piano"
    if eff_bpm <= 105.0:
        return "rnb_rhodes" if mode == "minor" else "acoustic_guitar_strum", f"Nhịp vừa {eff_bpm:.0f} BPM ({mode})"
    return "pop_groove", f"Nhịp nhanh {eff_bpm:.0f} BPM -> gợi ý Pop Groove"


def _energy_level_at(t: float, times: np.ndarray, norm_rms: np.ndarray) -> float:
    """Return normalized [0.0..1.0] energy of the original Suno track around timestamp t."""
    if times.size == 0 or norm_rms.size == 0:
        return 0.65
    idx = int(np.searchsorted(times, t))
    idx = max(0, min(len(norm_rms) - 1, idx))
    return float(norm_rms[idx])


def generate_arrangement_midi(
    analysis_data: dict[str, Any],
    dest_mid: Path,
    style: str = "auto",
    preview_wav: Path | None = None,
    suno_style_hint: str = "",
    follow_energy: bool = True,
    keys_program: int | None = None,
    guitar_program: int | None = None,
    bass_program: int | None = None,
    drums_enabled: bool = True,
    soundfont: str | None = None,
) -> dict[str, Any]:
    """Build a 4-track studio MIDI backing arrangement locked to the song's real chords, BPM & dynamics."""
    requested_style = style if style in ARRANGEMENT_STYLES else "auto"
    if requested_style == "auto":
        resolved_style, style_reason = detect_best_style(analysis_data, suno_style_hint=suno_style_hint)
    else:
        resolved_style = requested_style
        style_reason = f"Người dùng chọn thủ công: {resolved_style}"

    bpm = float((analysis_data.get("tempo") or {}).get("global_bpm") or 100.0)
    effective_bpm = bpm / 2.0 if ("ballad" in resolved_style and bpm > 130.0) else bpm
    effective_bpm = max(55.0, min(180.0, effective_bpm))
    spb = 60.0 / effective_bpm

    chords = [c for c in (analysis_data.get("chords") or []) if c.get("label") != "N" and c.get("pitch_classes")]
    if not chords:
        raise ValueError("No chord events found in Music Intelligence analysis to arrange.")

    # Extract normalized energy curve for dynamic Verse/Chorus arrangement
    energy_info = analysis_data.get("energy") or {}
    rms_times = np.asarray(energy_info.get("times") or energy_info.get("rms_times") or [], dtype=np.float64)
    rms_vals = np.asarray(energy_info.get("rms") or energy_info.get("rms_values") or [], dtype=np.float64)
    if rms_vals.size > 4:
        p10, p90 = float(np.percentile(rms_vals, 10)), float(np.percentile(rms_vals, 90))
        norm_rms = np.clip((rms_vals - p10) / max(p90 - p10, 1e-6), 0.0, 1.0)
    else:
        norm_rms = np.array([], dtype=np.float64)

    pm = pretty_midi.PrettyMIDI(initial_tempo=effective_bpm)
    k_prog = int(keys_program) if keys_program is not None else (4 if resolved_style == "rnb_rhodes" else 0)
    g_prog = int(guitar_program) if guitar_program is not None else 25
    b_prog = int(bass_program) if bass_program is not None else 33
    piano = pretty_midi.Instrument(program=max(0, min(127, k_prog)), name="Keys_Piano")
    guitar = pretty_midi.Instrument(program=max(0, min(127, g_prog)), name="Acoustic_Guitar")
    bass = pretty_midi.Instrument(program=max(0, min(127, b_prog)), name="Electric_Bass")
    drums = pretty_midi.Instrument(program=0, is_drum=True, name="Studio_Drums")

    total_end = max(float(c["end"]) for c in chords)

    for c in chords:
        st, en = float(c["start"]), float(c["end"])
        dur = en - st
        if dur < 0.15:
            continue
        mid_t = 0.5 * (st + en)
        e_lvl = _energy_level_at(mid_t, rms_times, norm_rms) if follow_energy else 0.72
        # Map energy to musical intensity tiers:
        # < 0.35 = Soft (Intro/Verse/Outro): piano + light bass only
        # 0.35..0.68 = Medium (Verse 2/Pre-Chorus): piano + guitar + bass
        # > 0.68 = High (Chorus/Climax): full band + louder velocity
        vel_scale = 0.80 + 0.32 * e_lvl  # 0.80 .. 1.12

        pcs = [int(p) % 12 for p in c["pitch_classes"]]
        root = pcs[0]
        voicing = [48 + root] + [60 + p for p in pcs]
        if len(voicing) < 4:
            voicing.append(72 + root)

        # 1. Keys / Piano pattern (always present, adapts density to energy)
        if resolved_style == "ballad_piano_arpeggio":
            step = spb if (follow_energy and e_lvl < 0.30) else spb / 2.0
            t = st
            idx = 0
            while t < en - 0.05:
                note_p = voicing[idx % len(voicing)]
                v = int(np.clip((72 if idx % 2 == 0 else 58) * vel_scale, 36, 112))
                piano.notes.append(pretty_midi.Note(velocity=v, pitch=note_p, start=t, end=min(en, t + step * 1.4)))
                t += step
                idx += 1
        else:
            t = st
            while t < en - 0.05:
                nd = min(en - t, spb * 2.0)
                v = int(np.clip(66 * vel_scale, 38, 108))
                for p in voicing[1:]:
                    piano.notes.append(pretty_midi.Note(velocity=v, pitch=p, start=t, end=t + nd - 0.03))
                t += spb * 2.0

        # 2. Acoustic Guitar strum (enters when energy >= 0.32 or acoustic style)
        if not follow_energy or e_lvl >= 0.32 or resolved_style == "acoustic_guitar_strum":
            t = st
            strum_step = spb if (resolved_style == "acoustic_guitar_strum" or e_lvl > 0.70) else spb * 2.0
            while t < en - 0.05:
                g_voicing = [52 + ((p - 4) % 12) for p in pcs] + [64 + root]
                for s_idx, gp in enumerate(sorted(set(g_voicing))):
                    gs = t + s_idx * 0.012
                    ge = min(en, t + strum_step - 0.03)
                    if ge > gs + 0.04:
                        v = int(np.clip((64 - s_idx * 3) * vel_scale, 34, 105))
                        guitar.notes.append(pretty_midi.Note(velocity=v, pitch=gp, start=gs, end=ge))
                t += strum_step

        # 3. Clean Electric Bass (enters when energy >= 0.22)
        if not follow_energy or e_lvl >= 0.22:
            bass_root = 36 + root
            bass_fifth = 36 + ((root + 7) % 12)
            t = st
            beat_idx = 0
            while t < en - 0.08:
                bp = bass_root if beat_idx % 2 == 0 else bass_fifth
                bd = min(en - t, spb * 2.0) - 0.04
                if bd > 0.05:
                    v = int(np.clip((82 if beat_idx % 2 == 0 else 72) * vel_scale, 42, 114))
                    bass.notes.append(pretty_midi.Note(velocity=v, pitch=bp, start=t, end=t + bd))
                t += spb * 2.0
                beat_idx += 1

    # 4. Studio Drums synced to effective_bpm & original Suno energy curve
    snare_note = 37 if resolved_style == "rnb_rhodes" else 38
    t = 0.0
    step_idx = 0
    step_s = spb / 2.0
    while drums_enabled and t < total_end - 0.05:
        e_lvl = _energy_level_at(t, rms_times, norm_rms) if follow_energy else 0.72
        pos8 = step_idx % 8
        # Soft intro/outro: drums rest completely when energy < 0.34
        if not follow_energy or e_lvl >= 0.34:
            vel_scale = 0.78 + 0.34 * e_lvl
            # Hi-hat on every 8th note (quarter notes in mid energy)
            if e_lvl >= 0.52 or pos8 % 2 == 0:
                drums.notes.append(pretty_midi.Note(
                    velocity=int(np.clip((56 if pos8 % 2 == 0 else 42) * vel_scale, 28, 100)),
                    pitch=42, start=t, end=t + 0.08,
                ))
            # Kick on 1 (and 3-and for pop/rnb/high-energy chorus)
            if pos8 == 0 or (pos8 == 5 and (resolved_style in ("pop_groove", "rnb_rhodes") or e_lvl >= 0.72)):
                drums.notes.append(pretty_midi.Note(
                    velocity=int(np.clip(90 * vel_scale, 55, 118)),
                    pitch=36, start=t, end=t + 0.12,
                ))
            # Snare / rimshot on beats 2 & 4
            if pos8 in (2, 6):
                base_sn = 80 if resolved_style != "ballad_piano_arpeggio" else 66
                drums.notes.append(pretty_midi.Note(
                    velocity=int(np.clip(base_sn * vel_scale, 45, 112)),
                    pitch=snare_note, start=t, end=t + 0.12,
                ))
        t += step_s
        step_idx += 1

    pm.instruments.extend([piano, guitar, bass, drums])
    dest_mid.parent.mkdir(parents=True, exist_ok=True)
    pm.write(str(dest_mid))

    render_info: dict[str, Any] = {"used_soundfont": False}
    if preview_wav is not None:
        render_info = render_midi_with_soundfont(dest_mid, preview_wav, soundfont_name=soundfont)
        if not render_info.get("used_soundfont"):
            pm_harm = pretty_midi.PrettyMIDI(initial_tempo=effective_bpm)
            pm_harm.instruments.extend([piano, guitar, bass])
            _synth_preview_wav(pm_harm, preview_wav)

    return {
        "engine_id": ENGINE_ID,
        "engine_version": ENGINE_VERSION,
        "requested_style": requested_style,
        "style": resolved_style,
        "style_reason": style_reason,
        "follow_energy": follow_energy,
        "bpm": round(effective_bpm, 2),
        "midi_path": str(dest_mid),
        "filename": dest_mid.name,
        "preview_wav_path": str(preview_wav) if preview_wav else None,
        "soundfont_render": render_info,
        "instruments": {
            "keys_program": k_prog,
            "guitar_program": g_prog,
            "bass_program": b_prog,
            "drums_enabled": drums_enabled,
        },
        "tracks": {
            "Keys_Piano": len(piano.notes),
            "Acoustic_Guitar": len(guitar.notes),
            "Electric_Bass": len(bass.notes),
            "Studio_Drums": len(drums.notes),
        },
        "size_bytes": dest_mid.stat().st_size,
    }
