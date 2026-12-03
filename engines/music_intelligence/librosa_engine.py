"""Baseline Music Intelligence engine built on librosa (ISC) + numpy/scipy.

Capabilities: tempo, beats, (heuristic) downbeats/meter, global & local key, chord timeline
(template + Viterbi), onsets, energy curve, spectral features, HPSS balance, structure
segmentation, chromagram/spectrogram summaries, monophonic melody & bassline (pYIN).

All confidence values are heuristic scores in [0,1] unless stated; they are NOT calibrated
probabilities (see docs/research/BENCHMARK_REPORT.md for measured accuracy).
"""

from __future__ import annotations

from typing import Any, Callable

import numpy as np

ENGINE_ID = "mi.librosa_baseline"
ENGINE_VERSION = "0.1.0"

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
# Krumhansl–Kessler key profiles
KK_MAJOR = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
KK_MINOR = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])

Progress = Callable[[float, str], None]


def _noop(_p: float, _m: str) -> None:
    pass


# ----------------------------------------------------------------------------- key
def key_scores(chroma_mean: np.ndarray) -> list[tuple[str, str, float]]:
    out = []
    c = chroma_mean - chroma_mean.mean()
    for mode, prof in (("major", KK_MAJOR), ("minor", KK_MINOR)):
        for t in range(12):
            p = np.roll(prof, t)
            p = p - p.mean()
            denom = np.linalg.norm(c) * np.linalg.norm(p)
            r = float(np.dot(c, p) / denom) if denom > 0 else 0.0
            out.append((NOTE_NAMES[t], mode, r))
    return sorted(out, key=lambda x: -x[2])


def estimate_key(chroma: np.ndarray) -> dict[str, Any]:
    scores = key_scores(chroma.mean(axis=1))
    best, second = scores[0], scores[1]
    margin = best[2] - second[2]
    conf = float(np.clip(best[2], 0, 1) * np.clip(margin / 0.15, 0, 1)) if best[2] > 0 else 0.0
    return {"tonic": best[0], "mode": best[1], "correlation": round(best[2], 4),
            "confidence": round(conf, 3),
            "alternatives": [{"tonic": t, "mode": m, "correlation": round(r, 4)} for t, m, r in scores[1:4]]}


def local_keys(chroma: np.ndarray, times: np.ndarray, win_s: float = 8.0, hop_s: float = 2.0) -> list[dict]:
    if len(times) < 2:
        return []
    dt = times[1] - times[0]
    w, h = max(1, int(win_s / dt)), max(1, int(hop_s / dt))
    labels, centers = [], []
    for i in range(0, max(1, chroma.shape[1] - w + 1), h):
        k = estimate_key(chroma[:, i:i + w])
        labels.append((k["tonic"], k["mode"], k["confidence"]))
        centers.append(times[min(i + w // 2, len(times) - 1)])
    # median-style smoothing: require label persistence of >=2 windows
    segs: list[dict] = []
    for (t, m, c), ct in zip(labels, centers):
        if segs and segs[-1]["tonic"] == t and segs[-1]["mode"] == m:
            segs[-1]["end"] = float(ct + hop_s / 2)
            segs[-1]["_c"].append(c)
        else:
            segs.append({"start": float(max(0.0, ct - hop_s / 2)), "end": float(ct + hop_s / 2),
                         "tonic": t, "mode": m, "_c": [c]})
    merged: list[dict] = []
    for s in segs:
        if merged and len(s["_c"]) < 2:
            merged[-1]["end"] = s["end"]
            continue
        merged.append(s)
    for s in merged:
        s["confidence"] = round(float(np.mean(s.pop("_c"))), 3)
    if merged:
        merged[0]["start"] = 0.0
        merged[-1]["end"] = float(times[-1])
    return merged


# ----------------------------------------------------------------------------- chords
def chord_templates() -> tuple[list[str], np.ndarray, list[list[int]]]:
    labels, temps, pcs = [], [], []
    for r in range(12):
        for q, iv in (("", (0, 4, 7)), ("m", (0, 3, 7))):
            v = np.zeros(12)
            ps = [(r + i) % 12 for i in iv]
            v[ps] = 1.0
            v[r] += 0.2  # root emphasis
            labels.append(NOTE_NAMES[r] + q)
            temps.append(v / np.linalg.norm(v))
            pcs.append(ps)
    labels.append("N")
    temps.append(np.ones(12) / np.sqrt(12))
    pcs.append([])
    return labels, np.array(temps), pcs


def viterbi_chords(chroma: np.ndarray, self_prob: float = 0.9) -> tuple[np.ndarray, np.ndarray]:
    labels, T, _ = chord_templates()
    norm = np.linalg.norm(chroma, axis=0, keepdims=True)
    cn = chroma / np.maximum(norm, 1e-9)
    sim = T @ cn  # (K, frames)
    energy = norm.ravel()
    low = energy < 0.1 * (np.median(energy) + 1e-9)
    sim[-1, :] = np.where(low, 1.0, 0.6)
    emis = np.exp(8.0 * sim)
    emis /= emis.sum(axis=0, keepdims=True)
    K, n = emis.shape
    trans = np.full((K, K), (1 - self_prob) / (K - 1))
    np.fill_diagonal(trans, self_prob)
    lt, le = np.log(trans), np.log(emis + 1e-12)
    dp = np.zeros((K, n))
    bp = np.zeros((K, n), dtype=int)
    dp[:, 0] = le[:, 0] - np.log(K)
    for t in range(1, n):
        s = dp[:, t - 1][:, None] + lt
        bp[:, t] = s.argmax(axis=0)
        dp[:, t] = s.max(axis=0) + le[:, t]
    path = np.zeros(n, dtype=int)
    path[-1] = dp[:, -1].argmax()
    for t in range(n - 1, 0, -1):
        path[t - 1] = bp[path[t], t]
    conf = emis[path, np.arange(n)]
    return path, conf


def chord_timeline(chroma: np.ndarray, times: np.ndarray, min_dur: float = 0.25) -> list[dict]:
    labels, _, pcs = chord_templates()
    path, conf = viterbi_chords(chroma)
    events: list[dict] = []
    for i, k in enumerate(path):
        t = float(times[i])
        if events and events[-1]["_k"] == k:
            events[-1]["end"] = t
            events[-1]["_c"].append(conf[i])
        else:
            if events:
                events[-1]["end"] = t
            events.append({"start": t, "end": t, "_k": int(k), "_c": [conf[i]]})
    if events:
        events[-1]["end"] = float(times[-1])
    out = []
    for e in events:
        if out and (e["end"] - e["start"]) < min_dur:
            out[-1]["end"] = e["end"]
            continue
        k = e["_k"]
        lab = labels[k]
        root = None if lab == "N" else lab.rstrip("m")
        out.append({"start": round(e["start"], 3), "end": round(e["end"], 3), "label": lab, "root": root,
                    "quality": None if lab == "N" else ("minor" if lab.endswith("m") else "major"),
                    "pitch_classes": pcs[k], "confidence": round(float(np.mean(e["_c"])), 3)})
    return out


# ----------------------------------------------------------------------------- notes
def f0_to_notes(times: np.ndarray, f0: np.ndarray, voiced: np.ndarray, min_dur: float = 0.08,
                voice: str = "melody") -> list[dict]:
    import librosa

    midi = np.where(voiced & np.isfinite(f0), librosa.hz_to_midi(np.nan_to_num(f0, nan=1.0)), np.nan)
    notes: list[dict] = []
    cur: dict | None = None
    for t, m in zip(times, midi):
        r = None if np.isnan(m) else int(round(m))
        if cur is not None and r is not None and abs(r - cur["pitch"]) == 0:
            cur["end"] = float(t)
            cur["_m"].append(m)
            continue
        if cur is not None:
            if cur["end"] - cur["start"] >= min_dur:
                notes.append(cur)
            cur = None
        if r is not None:
            cur = {"start": float(t), "end": float(t), "pitch": r, "_m": [m]}
    if cur is not None and cur["end"] - cur["start"] >= min_dur:
        notes.append(cur)
    out = []
    for n in notes:
        dev = float(np.median(n["_m"]) - n["pitch"]) * 100
        out.append({"start": round(n["start"], 3), "end": round(n["end"], 3), "pitch": n["pitch"],
                    "median_cents_offset": round(dev, 1), "voice": voice})
    return out


# ----------------------------------------------------------------------------- main
def analyze(y: np.ndarray, sr: int, config: dict | None = None, progress: Progress = _noop) -> dict[str, Any]:
    """Analyze mono float audio. Returns dict of UMDL-compatible structures + warnings."""
    import librosa

    cfg = {"hop_length": 512, "melody": True, "bassline": True, "structure": True, **(config or {})}
    hop = int(cfg["hop_length"])
    warnings: list[str] = []
    if y.ndim > 1:
        y = y.mean(axis=1)
    y = y.astype(np.float32)
    dur = len(y) / sr
    if dur < 2.0:
        warnings.append("Audio shorter than 2 s: tempo/key/structure unreliable")
    if sr != 22050:
        y = librosa.resample(y, orig_sr=sr, target_sr=22050)
        sr = 22050
    out: dict[str, Any] = {"duration_s": round(dur, 3), "analysis_sr": sr, "hop_length": hop}

    progress(0.05, "HPSS")
    y_h, y_p = librosa.effects.hpss(y)
    eh, ep = float(np.sum(y_h ** 2)), float(np.sum(y_p ** 2))
    out["hpss"] = {"harmonic_ratio": round(eh / max(eh + ep, 1e-12), 4)}

    progress(0.15, "Onsets & tempo")
    oenv = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop)
    onsets = librosa.onset.onset_detect(onset_envelope=oenv, sr=sr, hop_length=hop, units="time")
    out["onsets"] = [round(float(t), 3) for t in onsets]
    tempo, beat_frames = librosa.beat.beat_track(onset_envelope=oenv, sr=sr, hop_length=hop)
    tempo = float(np.atleast_1d(tempo)[0])
    beat_times = librosa.frames_to_time(beat_frames, sr=sr, hop_length=hop)
    # Tempo candidates (octave ambiguity reported, not hidden)
    tg = librosa.feature.tempogram(onset_envelope=oenv, sr=sr, hop_length=hop)
    ac = tg.mean(axis=1)
    bpms = librosa.tempo_frequencies(tg.shape[0], sr=sr, hop_length=hop)
    valid = (bpms > 40) & (bpms < 240)
    cand_idx = np.argsort(ac[valid])[::-1][:6]
    cands = sorted({round(float(bpms[valid][i]), 1) for i in cand_idx})
    ibi = np.diff(beat_times)
    tempo_stability = float(1 - np.clip(np.std(ibi) / max(np.mean(ibi), 1e-9), 0, 1)) if len(ibi) > 2 else 0.0
    if len(ibi) > 2:
        seg_bpm = 60.0 / ibi
    else:
        seg_bpm = np.array([])
    # Meter + downbeat heuristic: low-frequency accent periodicity on beats
    S = np.abs(librosa.stft(y_p if ep > 0 else y, hop_length=hop))
    low = librosa.onset.onset_strength(S=librosa.amplitude_to_db(S[:40]), sr=sr, hop_length=hop)
    beat_acc = low[np.clip(beat_frames, 0, len(low) - 1)] if len(beat_frames) else np.array([])
    meter, phase, meter_conf = 4, 0, 0.0
    if len(beat_acc) >= 12:
        best = (-1.0, 4, 0)
        scores = {}
        for m in (3, 4):
            for ph in range(m):
                sc = float(beat_acc[ph::m].mean() - beat_acc.mean())
                scores[(m, ph)] = sc
                if sc > best[0]:
                    best = (sc, m, ph)
        _, meter, phase = best
        vals = sorted(scores.values(), reverse=True)
        meter_conf = float(np.clip((vals[0] - vals[1]) / (abs(vals[0]) + 1e-9), 0, 1))
    beats = []
    for i, t in enumerate(beat_times):
        pos = (i - phase) % meter
        bar = (i - phase) // meter + 1 + (1 if phase > 0 else 0)
        beats.append({"time": round(float(t), 3), "index": i, "bar": int(bar), "beat_in_bar": int(pos + 1),
                      "is_downbeat": pos == 0})
    out["tempo"] = {"global_bpm": round(tempo, 2), "candidates_bpm": cands,
                    "stability": round(tempo_stability, 3),
                    "bpm_min": round(float(np.percentile(seg_bpm, 5)), 1) if len(seg_bpm) else None,
                    "bpm_max": round(float(np.percentile(seg_bpm, 95)), 1) if len(seg_bpm) else None,
                    "confidence": round(tempo_stability * (1.0 if len(beats) > 8 else 0.3), 3)}
    out["beats"] = beats
    out["time_signature"] = {"numerator": meter, "denominator": 4, "confidence": round(meter_conf, 3),
                             "method": "low-frequency accent periodicity heuristic"}
    if meter_conf < 0.3:
        warnings.append("Meter/downbeat estimate low confidence (heuristic baseline)")

    progress(0.35, "Chroma, key, chords")
    from scipy.signal import butter, sosfiltfilt

    chroma = librosa.feature.chroma_cqt(y=y_h, sr=sr, hop_length=hop)
    ctimes = librosa.frames_to_time(np.arange(chroma.shape[1]), sr=sr, hop_length=hop)
    out["key"] = estimate_key(chroma)
    out["local_keys"] = local_keys(chroma, ctimes)
    # High-pass (>200 Hz) for chord recognition so bass-register clashes don't overwrite upper harmony
    sos_hi = butter(4, 200, btype="high", fs=sr, output="sos")
    y_upper = sosfiltfilt(sos_hi, y_h).astype(np.float32)
    chroma_upper = librosa.feature.chroma_cqt(y=y_upper, sr=sr, hop_length=hop, fmin=librosa.note_to_hz("C3"), n_octaves=5)
    chroma_s = (
        librosa.decompose.nn_filter(chroma_upper, aggregate=np.median, metric="cosine")
        if chroma_upper.shape[1] > 20
        else chroma_upper
    )
    out["chords"] = chord_timeline(chroma_s, ctimes)
    # downsampled chromagram for visualization (~10 fps)
    step = max(1, int(round(0.1 * sr / hop)))
    out["chromagram"] = {"hop_s": round(step * hop / sr, 4),
                         "data": np.round(chroma[:, ::step], 3).tolist()}

    progress(0.5, "Energy & spectral features")
    rms = librosa.feature.rms(y=y, hop_length=hop)[0]
    rtimes = librosa.frames_to_time(np.arange(len(rms)), sr=sr, hop_length=hop)
    win = max(1, int(0.5 * sr / hop))
    energy = [float(np.mean(rms[i:i + win])) for i in range(0, len(rms), win)]
    out["energy_curve"] = {"hop_s": round(win * hop / sr, 4),
                           "rms_db": [round(20 * np.log10(max(e, 1e-9)), 2) for e in energy]}
    cent = librosa.feature.spectral_centroid(y=y, sr=sr, hop_length=hop)[0]
    roll = librosa.feature.spectral_rolloff(y=y, sr=sr, hop_length=hop)[0]
    flat = librosa.feature.spectral_flatness(y=y, hop_length=hop)[0]
    bw = librosa.feature.spectral_bandwidth(y=y, sr=sr, hop_length=hop)[0]
    out["spectral"] = {"centroid_hz_mean": round(float(cent.mean()), 1),
                       "rolloff_hz_mean": round(float(roll.mean()), 1),
                       "flatness_mean": round(float(flat.mean()), 5),
                       "bandwidth_hz_mean": round(float(bw.mean()), 1)}
    mel = librosa.feature.melspectrogram(y=y, sr=sr, hop_length=hop * 4, n_mels=64)
    out["spectrogram"] = {"type": "mel_db", "n_mels": 64, "hop_s": round(hop * 4 / sr, 4),
                          "data": np.round(librosa.power_to_db(mel, ref=np.max), 1)[:, ::2].tolist()}

    if cfg["structure"] and dur > 8:
        progress(0.6, "Structure segmentation")
        out["sections"] = segment_structure(y, sr, hop)
        out["repetition"] = repetition_score(chroma)
    else:
        out["sections"] = []

    if cfg["melody"]:
        progress(0.7, "Melody (pYIN, monophonic baseline)")
        f0, vflag, vprob = librosa.pyin(y_h, fmin=librosa.note_to_hz("C3"), fmax=librosa.note_to_hz("C6"),
                                        sr=sr, hop_length=hop)
        ft = librosa.times_like(f0, sr=sr, hop_length=hop)
        out["melody_notes"] = f0_to_notes(ft, f0, vflag, voice="melody")
        out["pitch_contour"] = {"hop_s": round(hop / sr, 5),
                                "f0_hz": [None if not np.isfinite(v) else round(float(v), 2) for v in f0[::2]],
                                "voiced_prob": [round(float(v), 3) for v in vprob[::2]], "decimation": 2}
        warnings.append("Melody extraction is a monophonic pYIN baseline; dense mixes reduce accuracy. "
                        "Use vocal stem for better results.")
    if cfg["bassline"]:
        progress(0.85, "Bassline (pYIN on low band)")
        from scipy.signal import butter, sosfiltfilt

        sos = butter(4, 250, btype="low", fs=sr, output="sos")
        yb = sosfiltfilt(sos, y_h).astype(np.float32)
        f0b, vb, _ = librosa.pyin(yb, fmin=librosa.note_to_hz("E1"), fmax=librosa.note_to_hz("C4"), sr=sr,
                                  hop_length=hop, frame_length=4096)
        ftb = librosa.times_like(f0b, sr=sr, hop_length=hop)
        out["bass_notes"] = f0_to_notes(ftb, f0b, vb, min_dur=0.12, voice="bass")
    progress(1.0, "Done")
    out["warnings"] = warnings
    return out


def segment_structure(y: np.ndarray, sr: int, hop: int) -> list[dict]:
    import librosa
    import scipy.ndimage
    import scipy.signal

    chroma = librosa.feature.chroma_cqt(y=y, sr=sr, hop_length=hop)
    mfcc = librosa.feature.mfcc(y=y, sr=sr, hop_length=hop, n_mfcc=13)
    rms = librosa.feature.rms(y=y, hop_length=hop)
    rms_z = (rms - rms.mean()) / (rms.std() + 1e-9)
    feat = np.vstack([librosa.util.normalize(chroma, axis=0), librosa.util.normalize(mfcc, axis=0),
                      np.clip(rms_z, -3.0, 3.0) * 0.5])
    # beat-ish downsample to ~0.5 s
    step = max(1, int(0.5 * sr / hop))
    fs = librosa.util.sync(feat, np.arange(0, feat.shape[1], step), aggregate=np.median)
    dur = len(y) / sr
    n_frames = fs.shape[1]
    if n_frames < 10:
        return [{"start": 0.0, "end": round(dur, 2), "label": "A", "functional_label": None, "confidence": None}]
    # novelty-based boundaries (adaptive checkerboard on self-similarity)
    X = librosa.util.normalize(fs, axis=0)
    ssm = X.T @ X
    L = max(3, min(8, n_frames // 6))
    kern = np.kron(np.array([[1, -1], [-1, 1]]), np.ones((L, L)))
    g = np.outer(scipy.signal.windows.gaussian(2 * L, L / 2), scipy.signal.windows.gaussian(2 * L, L / 2))
    kern = kern * g
    pad = np.pad(ssm, L, mode="edge")
    nov = np.array([np.sum(pad[i:i + 2 * L, i:i + 2 * L] * kern) for i in range(ssm.shape[0])])
    nov = scipy.ndimage.uniform_filter1d(np.maximum(nov, 0), 3)
    w = max(3, min(8, n_frames // 6))
    wait = max(6, min(16, n_frames // 3))
    peaks = librosa.util.peak_pick(nov, pre_max=w, post_max=w, pre_avg=w, post_avg=w,
                                   delta=float(np.std(nov) * 0.4), wait=wait)
    margin = max(3, L // 2)
    bounds = [0] + sorted(int(p) for p in peaks if margin < p < n_frames - margin) + [n_frames]
    hop_s = step * hop / sr
    segs = []
    for a, b in zip(bounds[:-1], bounds[1:]):
        segs.append({"start": round(a * hop_s, 2), "end": round(min(b * hop_s, dur), 2), "vec": fs[:, a:b].mean(axis=1)})
    # cluster labels by cosine similarity (greedy)
    labels: list[np.ndarray] = []
    names = "ABCDEFGHIJKL"
    for s in segs:
        v = s["vec"] / (np.linalg.norm(s["vec"]) + 1e-9)
        lab = None
        for li, ref in enumerate(labels):
            if float(v @ ref) > 0.96:
                lab = li
                break
        if lab is None:
            labels.append(v)
            lab = len(labels) - 1
        s["label"] = names[lab % len(names)]
        del s["vec"]
    return [{"start": s["start"], "end": s["end"], "label": s["label"], "functional_label": None,
             "confidence": None} for s in segs]


def compute_waveform_peaks(y: np.ndarray, sr: int, n_bins: int = 800) -> dict[str, Any]:
    """Compute fast min/max waveform envelope for DAW canvas visualization."""
    if y.ndim > 1:
        mono = y.mean(axis=1)
    else:
        mono = y
    n = len(mono)
    n_bins = max(32, min(4000, int(n_bins)))
    if n == 0:
        return {"duration_s": 0.0, "bins": 0, "mins": [], "maxs": []}
    if n < n_bins:
        vals = [round(float(v), 4) for v in mono]
        return {"duration_s": round(n / sr, 3), "bins": n, "mins": vals, "maxs": vals}
    trim = (n // n_bins) * n_bins
    reshaped = mono[:trim].reshape(n_bins, -1)
    mins = np.round(reshaped.min(axis=1), 4).tolist()
    maxs = np.round(reshaped.max(axis=1), 4).tolist()
    return {"duration_s": round(n / sr, 3), "bins": n_bins, "mins": mins, "maxs": maxs}


def repetition_score(chroma: np.ndarray) -> dict:
    import librosa

    step = max(1, chroma.shape[1] // 600)
    c = chroma[:, ::step]
    R = librosa.segment.recurrence_matrix(c, mode="affinity", sym=True, width=3)
    return {"recurrence_density": round(float((R > 0).mean()), 4)}
