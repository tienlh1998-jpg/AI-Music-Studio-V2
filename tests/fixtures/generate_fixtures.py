"""Deterministic synthetic audio/MIDI fixtures with algorithmic ground truth.

All fixtures are generated from code (no copyrighted material). Output goes to
``tests/fixtures/generated/`` (git-ignored) together with ``ground_truth.json``.

Usage:
    python tests/fixtures/generate_fixtures.py [--out DIR]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import soundfile as sf

SR = 44100
RNG = np.random.default_rng(1234)

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def midi_to_hz(m: float) -> float:
    return 440.0 * 2 ** ((m - 69) / 12)


def tone(freq: float, dur: float, sr: int = SR, harmonics: int = 6, decay: float = 0.0,
         amp: float = 0.2) -> np.ndarray:
    t = np.arange(int(dur * sr)) / sr
    y = np.zeros_like(t)
    for h in range(1, harmonics + 1):
        if freq * h > sr / 2 - 1000:
            break
        y += np.sin(2 * np.pi * freq * h * t) / h
    env = np.ones_like(t)
    a = min(int(0.01 * sr), len(t))
    r = min(int(0.03 * sr), len(t))
    env[:a] = np.linspace(0, 1, a)
    env[-r:] *= np.linspace(1, 0, r)
    if decay > 0:
        env *= np.exp(-decay * t)
    return amp * y * env / max(1e-9, np.max(np.abs(y)))


def place(buf: np.ndarray, sig: np.ndarray, start: float, sr: int = SR) -> None:
    i = int(start * sr)
    j = min(len(buf), i + len(sig))
    buf[i:j] += sig[: j - i]


def click_track(bpm: float, dur: float, beats_per_bar: int = 4) -> tuple[np.ndarray, list, list]:
    y = np.zeros(int(dur * SR))
    period = 60.0 / bpm
    beats, downbeats = [], []
    t, k = 0.0, 0
    while t < dur - 0.1:
        f = 1500.0 if k % beats_per_bar == 0 else 1000.0
        n = int(0.03 * SR)
        tt = np.arange(n) / SR
        c = 0.6 * np.sin(2 * np.pi * f * tt) * np.exp(-tt * 120)
        place(y, c, t)
        beats.append(round(t, 4))
        if k % beats_per_bar == 0:
            downbeats.append(round(t, 4))
        k += 1
        t = k * period
    return y, beats, downbeats


# Chord vocabulary as pitch classes relative to C
CHORDS = {
    "C": [0, 4, 7], "Dm": [2, 5, 9], "Em": [4, 7, 11], "F": [5, 9, 0], "G": [7, 11, 2],
    "Am": [9, 0, 4], "D": [2, 6, 9], "A": [9, 1, 4], "Bm": [11, 2, 6], "E7": [4, 8, 11, 2],
    "G7": [7, 11, 2, 5], "Cmaj7": [0, 4, 7, 11], "Fm": [5, 8, 0],
}
ROOT_PC = {"C": 0, "Dm": 2, "Em": 4, "F": 5, "G": 7, "Am": 9, "D": 2, "A": 9, "Bm": 11,
           "E7": 4, "G7": 7, "Cmaj7": 0, "Fm": 5}


def render_progression(progression: list[str], bpm: float, beats_per_chord: int = 4,
                       bass_override: dict[int, int] | None = None,
                       melody: list[tuple[float, float, int]] | None = None):
    """Render pad chords + bass (+ optional melody). Returns audio and chord events."""
    spb = 60.0 / bpm
    cdur = beats_per_chord * spb
    total = cdur * len(progression) + 0.5
    y = np.zeros(int(total * SR))
    events = []
    for i, ch in enumerate(progression):
        start = i * cdur
        for pc in CHORDS[ch]:
            m = 60 + ((pc - 0) % 12)
            place(y, tone(midi_to_hz(m), cdur, harmonics=4, amp=0.08), start)
        bass_pc = ROOT_PC[ch]
        if bass_override and i in bass_override:
            bass_pc = bass_override[i]
        place(y, tone(midi_to_hz(36 + bass_pc), cdur, harmonics=5, amp=0.18), start)
        events.append({"start": round(start, 4), "end": round(start + cdur, 4), "label": ch,
                       "bass_pc": bass_pc})
    if melody:
        for (st, du, m) in melody:
            place(y, tone(midi_to_hz(m), du, harmonics=3, amp=0.12), st)
    y /= max(1.0, np.max(np.abs(y)) / 0.8)
    return y, events


def vocal_contour(notes: list[tuple[float, float, int]], vibrato_cents: float = 0.0,
                  vibrato_hz: float = 5.5, detune: dict[int, float] | None = None):
    """Glottal-ish sawtooth with formant-free harmonics following a pitch contour."""
    total = max(s + d for s, d, _ in notes) + 0.3
    n = int(total * SR)
    f0 = np.zeros(n)
    for idx, (s, d, m) in enumerate(notes):
        cents = (detune or {}).get(idx, 0.0)
        i, j = int(s * SR), int((s + d) * SR)
        t = np.arange(j - i) / SR
        vib = vibrato_cents * np.sin(2 * np.pi * vibrato_hz * t)
        f0[i:j] = midi_to_hz(m) * 2 ** ((cents + vib) / 1200)
    phase = 2 * np.pi * np.cumsum(f0) / SR
    y = np.zeros(n)
    for h in range(1, 12):
        y += np.sin(h * phase) / h ** 1.2
    y *= (f0 > 0)
    # smooth gate
    k = int(0.01 * SR)
    gate = np.convolve((f0 > 0).astype(float), np.ones(k) / k, mode="same")
    y = 0.3 * y * gate / max(1e-9, np.max(np.abs(y)))
    return y, f0


def write(out: Path, name: str, y: np.ndarray, sr: int = SR, subtype: str = "PCM_16") -> str:
    p = out / name
    sf.write(p, y.astype(np.float32), sr, subtype=subtype)
    return name


def main(out: Path) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    gt: dict = {"sample_rate": SR, "fixtures": {}}

    # 1. Sine references
    t = np.arange(int(3 * SR)) / SR
    write(out, "sine_440.wav", 0.5 * np.sin(2 * np.pi * 440 * t))
    gt["fixtures"]["sine_440.wav"] = {"f0_hz": 440.0, "midi": 69, "peak_dbfs": round(20 * np.log10(0.5), 3)}

    # 2. Click tracks
    for bpm in (60, 90, 120):
        y, beats, downs = click_track(bpm, 16.0)
        name = write(out, f"click_{bpm}bpm.wav", y)
        gt["fixtures"][name] = {"bpm": bpm, "beats": beats, "downbeats": downs, "time_signature": "4/4"}

    # 3. Known chord progression in C major (I-V-vi-IV) at 100 BPM
    prog = ["C", "G", "Am", "F", "C", "G", "Am", "F"]
    y, ev = render_progression(prog, 100)
    name = write(out, "prog_C_major_100bpm.wav", y)
    gt["fixtures"][name] = {"key": "C major", "bpm": 100, "chords": ev}

    # 4. Same progression with intentionally conflicting bass (F# under C, C# under G)
    y, ev = render_progression(prog, 100, bass_override={0: 6, 5: 1})
    name = write(out, "prog_bass_conflict.wav", y)
    gt["fixtures"][name] = {"key": "C major", "bpm": 100, "chords": ev,
                            "expected_issues": [{"type": "bass_chord_conflict", "chord_index": 0},
                                                {"type": "bass_chord_conflict", "chord_index": 5}]}

    # 5. Key modulation C major -> D major
    prog_mod = ["C", "F", "G", "C", "D", "G", "A", "D"]
    y, ev = render_progression(prog_mod, 100)
    name = write(out, "modulation_C_to_D.wav", y)
    gt["fixtures"][name] = {"keys": [{"start": 0.0, "key": "C major"},
                                     {"start": ev[4]["start"], "key": "D major"}], "chords": ev}

    # 6. Melody over progression with a sustained clash and a legit passing tone
    spb = 0.6  # 100 BPM
    melody = [
        (0.0, spb, 64), (spb, spb, 65), (2 * spb, 2 * spb, 67),  # E F(passing, short) G over C
        (4 * spb, 4 * spb, 71),  # B over G (chord tone)
        (8 * spb, 4 * spb, 70),  # Bb sustained over Am  -> clash (b9 of A)
        (12 * spb, 4 * spb, 69),  # A over F (chord tone)
    ]
    y, ev = render_progression(["C", "G", "Am", "F"], 100, melody=melody)
    name = write(out, "melody_clash.wav", y)
    gt["fixtures"][name] = {"key": "C major", "chords": ev,
                            "melody": [{"start": s, "dur": d, "midi": m} for s, d, m in melody],
                            "expected_issues": [{"type": "sustained_melody_clash", "note_index": 4}],
                            "expected_non_issues": [{"type": "passing_tone", "note_index": 1}]}

    # 7. Vocal-like contour with vibrato and a controlled +40 cent deviation on note 2
    notes = [(0.2, 0.8, 60), (1.1, 0.8, 62), (2.0, 0.8, 64), (2.9, 1.2, 67), (4.2, 1.0, 64)]
    y, f0 = vocal_contour(notes, vibrato_cents=25, detune={2: 40.0})
    name = write(out, "vocal_contour.wav", y)
    gt["fixtures"][name] = {"notes": [{"start": s, "dur": d, "midi": m} for s, d, m in notes],
                            "vibrato_cents": 25, "vibrato_hz": 5.5, "detuned_note_index": 2,
                            "detune_cents": 40.0}

    # 8. Clipping
    y = np.clip(1.6 * np.sin(2 * np.pi * 220 * t), -1.0, 1.0)
    name = write(out, "clipped.wav", y)
    gt["fixtures"][name] = {"clipped": True}

    # 9. Stereo phase inverted
    s = 0.3 * np.sin(2 * np.pi * 330 * t) + 0.05 * RNG.standard_normal(len(t))
    name = write(out, "stereo_phase_inverted.wav", np.stack([s, -s], axis=1))
    gt["fixtures"][name] = {"correlation": -1.0, "mono_compatible": False}

    # 10. Controlled loudness: pink-ish noise normalised to -23 LUFS and -14 LUFS
    import pyloudnorm as pyln
    w = RNG.standard_normal(int(10 * SR))
    pink = np.convolve(w, np.ones(8) / 8, mode="same")
    meter = pyln.Meter(SR)
    for target in (-23.0, -14.0):
        stereo_pink = np.stack([pink, pink], axis=1)
        cur = meter.integrated_loudness(stereo_pink)
        yy = pyln.normalize.loudness(stereo_pink, cur, target)
        if np.max(np.abs(yy)) >= 1.0:
            yy = yy / np.max(np.abs(yy)) * 0.99
        name = write(out, f"noise_{int(abs(target))}lufs.wav", yy, subtype="FLOAT")
        gt["fixtures"][name] = {"integrated_lufs": round(meter.integrated_loudness(yy), 2)}

    # 11. Two-section song (structure): A (soft pad) then B (pad + clicks + bass, louder)
    a, _ = render_progression(["C", "Am", "F", "G"], 120)
    b, _ = render_progression(["F", "G", "C", "Am"], 120)
    clicks, _, _ = click_track(120, len(b) / SR)
    b = b * 1.0 + 0.5 * clicks[: len(b)]
    song = np.concatenate([0.4 * a, b / max(1.0, np.max(np.abs(b)) / 0.9)])
    name = write(out, "structure_AB.wav", song)
    gt["fixtures"][name] = {"sections": [{"start": 0.0, "label": "A"}, {"start": round(len(a) / SR, 3), "label": "B"}]}

    # 12. Separation mix with known stems
    dur = 8.0
    v, _ = vocal_contour([(0.5 + i, 0.8, m) for i, m in enumerate([67, 69, 71, 72, 71, 69, 67])])
    v = np.pad(v, (0, max(0, int(dur * SR) - len(v))))[: int(dur * SR)]
    bass, _ = render_progression(["C", "G", "Am", "F"], 120)
    bass = np.pad(bass, (0, max(0, int(dur * SR) - len(bass))))[: int(dur * SR)]
    drums, _, _ = click_track(120, dur)
    drums = drums[: int(dur * SR)]
    stems = {"vocals": v, "other": bass * 0.7, "drums": drums * 0.6}
    mix = sum(stems.values())
    peak = np.max(np.abs(mix))
    for k in stems:
        stems[k] = stems[k] / peak * 0.9
        write(out, f"sepmix_stem_{k}.wav", np.stack([stems[k]] * 2, axis=1))
    name = write(out, "sepmix.wav", np.stack([mix / peak * 0.9] * 2, axis=1))
    gt["fixtures"][name] = {"stems": [f"sepmix_stem_{k}.wav" for k in stems]}

    # 13. MIDI melody with known notes
    import pretty_midi
    pm = pretty_midi.PrettyMIDI(initial_tempo=120)
    inst = pretty_midi.Instrument(program=0)
    mel = [(0.0, 0.5, 60), (0.5, 1.0, 62), (1.0, 1.5, 64), (1.5, 2.0, 65), (2.0, 3.0, 67)]
    for s_, e_, p_ in mel:
        inst.notes.append(pretty_midi.Note(velocity=90, pitch=p_, start=s_, end=e_))
    pm.instruments.append(inst)
    pm.write(str(out / "melody_known.mid"))
    gt["fixtures"]["melody_known.mid"] = {"notes": [{"start": s_, "end": e_, "pitch": p_} for s_, e_, p_ in mel]}

    (out / "ground_truth.json").write_text(json.dumps(gt, indent=2), encoding="utf-8")
    return gt


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(Path(__file__).parent / "generated"))
    args = ap.parse_args()
    g = main(Path(args.out))
    print(f"Generated {len(g['fixtures'])} fixtures in {args.out}")
