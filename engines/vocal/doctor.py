"""Vocal Doctor — fundamental frequency, pitch stability, vibrato, timing & sibilance analysis.

Uses permissive librosa.pyin (ISC) + scipy/numpy. Pitch deviation is evaluated in context
of vibrato, portamento, and note duration — never flagging natural vibrato as off-pitch.
"""

from __future__ import annotations

from typing import Any, Callable

import numpy as np

ENGINE_ID = "vocal.pyin_doctor"
ENGINE_VERSION = "0.1.0"

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
Progress = Callable[[float, str], None]


def _noop(_p: float, _m: str) -> None:
    pass


def _midi_to_name(m: int) -> str:
    return f"{NOTE_NAMES[m % 12]}{(m // 12) - 1}"


def _estimate_vibrato(cents_series: np.ndarray, hop_s: float) -> tuple[float | None, float | None]:
    """Estimate vibrato rate (Hz, 4–8.5 Hz) and extent (±cents) from detrended note pitch."""
    if len(cents_series) < 16:
        return None, None
    x = cents_series - np.median(cents_series)
    if np.std(x) < 6.0:
        return None, None
    n = len(x)
    win = np.hanning(n)
    n_fft = max(256, n * 4)
    spec = np.abs(np.fft.rfft(x * win, n=n_fft))
    freqs = np.fft.rfftfreq(n_fft, d=hop_s)
    band = (freqs >= 3.8) & (freqs <= 8.5)
    if not np.any(band):
        return None, None
    sub_spec = spec[band]
    sub_freqs = freqs[band]
    pk = int(np.argmax(sub_spec))
    if sub_spec[pk] < 0.05 * np.sum(spec):
        return None, None
    extent = float(np.percentile(np.abs(x), 90))
    return round(float(sub_freqs[pk]), 2), round(extent, 1)


def analyze_vocal(y: np.ndarray, sr: int, progress: Progress = _noop) -> dict[str, Any]:
    """Analyze vocal audio (ideally isolated vocal stem). Returns UMDL-compatible metrics."""
    import librosa
    from scipy.signal import butter, sosfiltfilt

    warnings: list[str] = []
    if y.ndim > 1:
        y = y.mean(axis=1)
    y = y.astype(np.float32)
    dur = len(y) / sr
    clipped = int(np.sum(np.abs(y) >= 0.999))

    # Sibilance energy ratio (5–10 kHz vs 0.3–3 kHz) at native sr
    progress(0.1, "Measuring sibilance & clipping")
    sibilance_ratio = None
    if sr >= 22050 and len(y) > 2048:
        hi_top = min(10000.0, sr * 0.45)
        sos_sib = butter(4, [5000.0, hi_top], btype="bandpass", fs=sr, output="sos")
        sos_core = butter(4, [300.0, 3000.0], btype="bandpass", fs=sr, output="sos")
        e_sib = float(np.mean(sosfiltfilt(sos_sib, y) ** 2))
        e_core = float(np.mean(sosfiltfilt(sos_core, y) ** 2))
        sibilance_ratio = round(e_sib / max(e_core, 1e-12), 4)
        if sibilance_ratio > 0.35:
            warnings.append(f"Elevated sibilance energy ratio ({sibilance_ratio}): consider gentle de-essing (5–9 kHz).")

    if sr != 22050:
        y = librosa.resample(y, orig_sr=sr, target_sr=22050)
        sr = 22050

    hop = 256
    hop_s = hop / sr
    progress(0.25, "Tracking vocal F0 (pYIN)")
    f0, vflag, vprob = librosa.pyin(
        y, fmin=librosa.note_to_hz("E2"), fmax=librosa.note_to_hz("C6"), sr=sr, hop_length=hop
    )
    times = librosa.times_like(f0, sr=sr, hop_length=hop)
    valid = vflag & np.isfinite(f0) & (f0 > 0)
    voiced_ratio = float(np.mean(valid)) if len(valid) else 0.0
    pause_ratio = round(1.0 - voiced_ratio, 3)

    if not np.any(valid):
        warnings.append("No voiced vocal pitch detected in audio.")
        return {
            "duration_s": round(dur, 3),
            "voiced_ratio": 0.0,
            "pause_ratio": 1.0,
            "clipped_samples": clipped,
            "sibilance_ratio": sibilance_ratio,
            "vocal_range": None,
            "notes": [],
            "pitch_issues": [],
            "pitch_jumps": [],
            "vibrato": {"detected_notes": 0, "mean_rate_hz": None, "mean_extent_cents": None},
            "pitch_stability_cents_std": None,
            "warnings": warnings,
        }

    midi_all = np.where(valid, librosa.hz_to_midi(np.nan_to_num(f0, nan=1.0)), np.nan)
    voiced_midi = midi_all[valid]
    min_m = int(round(float(np.percentile(voiced_midi, 2))))
    max_m = int(round(float(np.percentile(voiced_midi, 98))))

    progress(0.65, "Segmenting vocal notes & vibrato")
    # Segment continuous voiced regions; split on pitch step > 0.85 semitone (tolerates ±50c vibrato)
    notes: list[dict[str, Any]] = []
    cur_idx: list[int] = []
    for i in range(len(midi_all)):
        m = midi_all[i]
        if np.isnan(m):
            if cur_idx:
                notes.append({"_idx": cur_idx})
                cur_idx = []
            continue
        if cur_idx:
            ref = float(np.median(midi_all[cur_idx[-min(8, len(cur_idx)):]]))
            if abs(m - ref) > 0.85:
                notes.append({"_idx": cur_idx})
                cur_idx = [i]
                continue
        cur_idx.append(i)
    if cur_idx:
        notes.append({"_idx": cur_idx})

    parsed_notes: list[dict[str, Any]] = []
    vib_rates: list[float] = []
    vib_extents: list[float] = []
    pitch_issues: list[dict[str, Any]] = []
    residuals: list[float] = []

    for seg in notes:
        idxs = seg["_idx"]
        start, end = float(times[idxs[0]]), float(times[idxs[-1]])
        ndur = end - start
        if ndur < 0.10:
            continue
        seg_m = midi_all[idxs]
        med_m = float(np.median(seg_m))
        nearest = int(round(med_m))
        # Factor out vibrato by using median offset from nearest semitone
        offset_cents = round((med_m - nearest) * 100.0, 1)
        cents_curve = (seg_m - nearest) * 100.0
        v_rate, v_ext = _estimate_vibrato(cents_curve, hop_s)
        if v_rate is not None and v_ext is not None:
            vib_rates.append(v_rate)
            vib_extents.append(v_ext)
        residuals.extend((cents_curve - np.median(cents_curve)).tolist())

        note_rec = {
            "start": round(start, 3),
            "end": round(end, 3),
            "duration_s": round(ndur, 3),
            "pitch_midi": nearest,
            "note_name": _midi_to_name(nearest),
            "median_cents_offset": offset_cents,
            "vibrato_hz": v_rate,
            "vibrato_extent_cents": v_ext,
        }
        parsed_notes.append(note_rec)

        # Only flag sustained off-pitch notes (|offset| >= 25 cents, dur >= 0.25s)
        if abs(offset_cents) >= 25.0 and ndur >= 0.25:
            direction = "sharp" if offset_cents > 0 else "flat"
            pitch_issues.append({
                "start": note_rec["start"],
                "end": note_rec["end"],
                "note_name": note_rec["note_name"],
                "cents_offset": offset_cents,
                "direction": direction,
                "severity": "high" if abs(offset_cents) >= 40.0 else "medium",
                "suggestion": (
                    f"Note {note_rec['note_name']} is {abs(offset_cents):.0f} cents {direction} "
                    f"for {ndur:.2f}s. Apply gentle pitch correction ({-offset_cents:+.0f} cents) "
                    "while preserving natural vibrato."
                ),
            })

    # Pitch jumps (> 7 semitones across adjacent notes with <0.35s gap)
    pitch_jumps = []
    for a, b in zip(parsed_notes[:-1], parsed_notes[1:]):
        leap = abs(b["pitch_midi"] - a["pitch_midi"])
        gap = b["start"] - a["end"]
        if leap >= 8 and gap < 0.35:
            pitch_jumps.append({
                "time": b["start"],
                "from_note": a["note_name"],
                "to_note": b["note_name"],
                "semitones": leap,
            })

    progress(1.0, "Done")
    return {
        "duration_s": round(dur, 3),
        "voiced_ratio": round(voiced_ratio, 3),
        "pause_ratio": pause_ratio,
        "clipped_samples": clipped,
        "sibilance_ratio": sibilance_ratio,
        "vocal_range": {
            "min_midi": min_m,
            "max_midi": max_m,
            "min_note": _midi_to_name(min_m),
            "max_note": _midi_to_name(max_m),
            "span_semitones": max_m - min_m,
        },
        "notes": parsed_notes,
        "pitch_issues": pitch_issues,
        "pitch_jumps": pitch_jumps,
        "vibrato": {
            "detected_notes": len(vib_rates),
            "mean_rate_hz": round(float(np.mean(vib_rates)), 2) if vib_rates else None,
            "mean_extent_cents": round(float(np.mean(vib_extents)), 1) if vib_extents else None,
        },
        "pitch_stability_cents_std": round(float(np.std(residuals)), 1) if residuals else None,
        "warnings": warnings,
    }
