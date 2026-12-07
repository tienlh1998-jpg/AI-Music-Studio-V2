"""Studio Vocal Polish & Mix-Over-Beat Engine (100% local, permissive SciPy/NumPy/Librosa).

Turns raw home-recorded vocals into studio-ready tracks:
1. High-pass filter (removes AC hum / mic rumble)
2. Smooth RMS Noise Gate (quiets room noise between phrases without harsh cuts)
3. Optional Smart Pitch Correction (natural 40% / pop 70% / tight 95%)
4. Vocal EQ (de-mud 280Hz, clarity 3.8kHz, air 10kHz)
5. Dynamic De-Esser (tames Vietnamese s/x/ch sibilance at 5.5-9.5kHz)
6. Smooth Vocal Compressor
7. Stereo Studio Reverb (multi-tap diffused IR via fast FFT convolution)
8. Mix Vocal over Beat with ms latency-sync offset + mastering chain
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import librosa
import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt

from engines.common import audio_io
from engines.dsp.chain import PRESETS, _to_stereo, apply_step, measure_master

ENGINE_ID = "dsp.vocal_studio"
ENGINE_VERSION = "0.1.0"

MAJOR_INTERVALS = {0, 2, 4, 5, 7, 9, 11}
MINOR_INTERVALS = {0, 2, 3, 5, 7, 8, 10}


def _apply_noise_gate(
    y: np.ndarray,
    sr: int,
    threshold_db: float = -42.0,
    floor_db: float = -24.0,
    attack_ms: float = 8.0,
    release_ms: float = 140.0,
) -> np.ndarray:
    """Smooth block-envelope noise gate that preserves natural breath tails."""
    mono = np.max(np.abs(y), axis=1)
    hop = max(1, int(sr * 0.005))
    n_blocks = int(np.ceil(len(mono) / hop))
    gate = np.ones(n_blocks, dtype=np.float64)
    a_coef = np.exp(-hop / max(1.0, sr * attack_ms / 1000.0))
    r_coef = np.exp(-hop / max(1.0, sr * release_ms / 1000.0))
    floor_lin = float(10.0 ** (floor_db / 20.0))
    cur = 1.0
    for i in range(n_blocks):
        seg = mono[i * hop:(i + 1) * hop]
        rms_db = 20.0 * np.log10(max(float(np.sqrt(np.mean(seg ** 2))) if len(seg) else 0.0, 1e-9))
        target = 1.0 if rms_db >= threshold_db else floor_lin
        cur = a_coef * cur + (1.0 - a_coef) * target if target > cur else r_coef * cur + (1.0 - r_coef) * target
        gate[i] = cur
    gain = np.repeat(gate, hop)[:len(y)]
    return y * gain[:, None]


def _apply_de_esser(y: np.ndarray, sr: int, amount: float = 0.45) -> np.ndarray:
    """Split-band dynamic de-esser targeting 5.5-9.5kHz sibilance."""
    amount = max(0.0, min(1.0, float(amount)))
    if amount <= 0.01 or sr < 22050:
        return y
    sos = butter(4, [5500.0, min(9500.0, sr * 0.44)], btype="band", fs=sr, output="sos")
    sib = sosfilt(sos, y, axis=0)
    sib_env = np.max(np.abs(sib), axis=1)
    hop = max(1, int(sr * 0.005))
    n_blocks = int(np.ceil(len(sib_env) / hop))
    duck = np.ones(n_blocks, dtype=np.float64)
    thresh_db = -26.0
    max_cut_db = -7.5 * amount
    for i in range(n_blocks):
        seg = sib_env[i * hop:(i + 1) * hop]
        db = 20.0 * np.log10(max(float(np.sqrt(np.mean(seg ** 2))) if len(seg) else 0.0, 1e-9))
        if db > thresh_db:
            over = min(1.0, (db - thresh_db) / 14.0)
            duck[i] = float(10.0 ** ((max_cut_db * over) / 20.0))
    gain = np.repeat(duck, hop)[:len(y)]
    # Subtract excess sibilance smoothly
    return (y - sib) + sib * gain[:, None]


def _apply_studio_reverb(y: np.ndarray, sr: int, preset: str = "ballad_hall") -> np.ndarray:
    """Stereo diffused studio reverb using deterministic velvet-noise impulse response."""
    presets = {
        "dry": (0.0, 0.0, 0.0),
        "small_room": (0.55, 0.14, 0.018),
        "ballad_hall": (1.45, 0.22, 0.028),
        "wide_stage": (2.20, 0.28, 0.035),
    }
    rt60, wet, predelay_s = presets.get(preset, presets["ballad_hall"])
    if wet <= 0.001:
        return y

    rng = np.random.default_rng(42)
    ir_len = max(1024, int(sr * rt60))
    t = np.arange(ir_len, dtype=np.float64) / sr
    decay = np.exp(-6.907755 * t / max(rt60, 0.1))  # -60 dB at rt60
    ir_l = rng.standard_normal(ir_len) * decay
    ir_r = rng.standard_normal(ir_len) * decay

    # Warm high-frequency damping on reverb tail (LPF 5.5kHz + HPF 180Hz)
    sos_lp = butter(2, min(5500.0, sr * 0.42), btype="low", fs=sr, output="sos")
    sos_hp = butter(2, 180.0, btype="high", fs=sr, output="sos")
    ir_l = sosfilt(sos_hp, sosfilt(sos_lp, ir_l))
    ir_r = sosfilt(sos_hp, sosfilt(sos_lp, ir_r))
    ir_l /= max(float(np.sqrt(np.sum(ir_l ** 2))), 1e-6)
    ir_r /= max(float(np.sqrt(np.sum(ir_r ** 2))), 1e-6)

    wet_l = fftconvolve(y[:, 0], ir_l, mode="full")[:len(y)]
    wet_r = fftconvolve(y[:, 1], ir_r, mode="full")[:len(y)]
    # Pre-delay keeps vocal diction crisp in front of the reverb tail
    pd = int(sr * predelay_s)
    if 0 < pd < len(y):
        wet_l = np.concatenate([np.zeros(pd), wet_l[:-pd]])
        wet_r = np.concatenate([np.zeros(pd), wet_r[:-pd]])

    wet_stereo = np.stack([wet_l, wet_r], axis=1)
    return y * (1.0 - wet * 0.25) + wet_stereo * wet


def _apply_smart_pitch_tune(
    y: np.ndarray,
    sr: int,
    strength: float = 0.65,
    key_root_pc: int | None = None,
    key_mode: str = "minor",
) -> tuple[np.ndarray, int]:
    """Natural segment-level pitch correction toward nearest chromatic or scale pitch."""
    strength = max(0.0, min(1.0, float(strength)))
    if strength < 0.05 or len(y) < sr * 0.3:
        return y, 0

    mono = np.mean(y, axis=1).astype(np.float32)
    f0, voiced, _ = librosa.pyin(mono, fmin=librosa.note_to_hz("C2"), fmax=librosa.note_to_hz("C6"), sr=sr)
    if f0 is None or not np.any(voiced):
        return y, 0

    hop = 512
    midi_f0 = np.where(voiced & np.isfinite(f0) & (f0 > 0), librosa.hz_to_midi(np.maximum(f0, 1e-3)), np.nan)
    scale_pcs = None
    if key_root_pc is not None:
        intervals = MAJOR_INTERVALS if key_mode.lower().startswith("maj") else MINOR_INTERVALS
        scale_pcs = {(int(key_root_pc) + iv) % 12 for iv in intervals}

    # Group contiguous voiced frames into note segments (>= 120ms)
    out = y.copy()
    pad = int(sr * 0.025)
    fixes = 0
    i = 0
    n = len(midi_f0)
    while i < n:
        if not np.isfinite(midi_f0[i]):
            i += 1
            continue
        j = i + 1
        while j < n and np.isfinite(midi_f0[j]) and abs(midi_f0[j] - midi_f0[i]) < 0.85:
            j += 1
        dur_s = ((j - i) * hop) / sr
        if dur_s >= 0.14:
            med_midi = float(np.nanmedian(midi_f0[i:j]))
            target = round(med_midi)
            if scale_pcs is not None and (target % 12) not in scale_pcs:
                # Pick nearest in-scale semitone
                cands = [target - 1, target + 1]
                target = min(cands, key=lambda m: abs(m - med_midi))
            err_cents = (target - med_midi) * 100.0
            shift_cents = err_cents * strength
            if 12.0 <= abs(shift_cents) <= 95.0:
                s0 = max(0, i * hop - pad)
                s1 = min(len(y), j * hop + pad)
                seg = y[s0:s1].astype(np.float32)
                if len(seg) >= 512:
                    sh_l = librosa.effects.pitch_shift(seg[:, 0], sr=sr, n_steps=shift_cents / 100.0)
                    sh_r = librosa.effects.pitch_shift(seg[:, 1], sr=sr, n_steps=shift_cents / 100.0)
                    m_len = min(len(seg), len(sh_l), len(sh_r))
                    sh = np.stack([sh_l[:m_len], sh_r[:m_len]], axis=1).astype(np.float64)
                    env = np.ones(m_len, dtype=np.float64)
                    fl = min(pad, m_len // 3)
                    if fl > 1:
                        ramp = 0.5 * (1.0 - np.cos(np.pi * np.linspace(0.0, 1.0, fl)))
                        env[:fl] = ramp
                        env[-fl:] = ramp[::-1]
                    out[s0:s0 + m_len] = out[s0:s0 + m_len] * (1.0 - env[:, None]) + sh * env[:, None]
                    fixes += 1
        i = j

    return out, fixes


def polish_vocal_track(
    src_path: Path,
    dst_path: Path,
    *,
    noise_gate_db: float = -42.0,
    highpass_hz: float = 85.0,
    pitch_strength: float = 0.55,
    key_root_pc: int | None = None,
    key_mode: str = "minor",
    eq_preset: str = "bright_studio",
    de_ess_amount: float = 0.45,
    comp_preset: str = "balanced",
    reverb_preset: str = "ballad_hall",
) -> dict[str, Any]:
    """Process a raw vocal recording through the complete offline Studio Vocal Chain."""
    y_in, sr = audio_io.load(src_path, mono=False)
    y = _to_stereo(y_in).astype(np.float64)
    before = measure_master(y, sr)

    # 1. Remove mic rumble / DC / AC hum
    y = apply_step(y, sr, {"processor": "highpass", "params": {"freq_hz": highpass_hz}})
    # 2. Smooth room noise gate
    if noise_gate_db > -75.0:
        y = _apply_noise_gate(y, sr, threshold_db=noise_gate_db)
    # 3. Optional Smart Pitch Correction
    y, pitch_fixes = _apply_smart_pitch_tune(y, sr, strength=pitch_strength, key_root_pc=key_root_pc, key_mode=key_mode)
    # 4. Studio Vocal EQ
    eq_curves = {
        "bright_studio": [(280.0, -2.5, 1.3), (3800.0, 2.2, 1.1), (10000.0, 1.8, 0.8)],
        "warm_ballad": [(240.0, -1.8, 1.2), (1600.0, 1.0, 1.0), (5000.0, 1.4, 1.0)],
        "pop_presence": [(300.0, -3.0, 1.4), (4200.0, 2.8, 1.2), (11000.0, 2.2, 0.9)],
    }
    for freq, gain_db, q in eq_curves.get(eq_preset, eq_curves["bright_studio"]):
        y = apply_step(y, sr, {"processor": "eq_peak", "params": {"freq_hz": freq, "gain_db": gain_db, "q": q}})
    # 5. Vietnamese sibilance De-Esser
    y = _apply_de_esser(y, sr, amount=de_ess_amount)
    # 6. Vocal Compressor
    comp_cfg = {
        "gentle": (-22.0, 2.2, 1.5),
        "balanced": (-20.0, 3.2, 2.5),
        "tight": (-18.0, 4.5, 3.5),
    }.get(comp_preset, (-20.0, 3.2, 2.5))
    y = apply_step(y, sr, {
        "processor": "compressor",
        "params": {"threshold_db": comp_cfg[0], "ratio": comp_cfg[1], "makeup_db": comp_cfg[2]},
    })
    # 7. Stereo Studio Reverb
    y = _apply_studio_reverb(y, sr, preset=reverb_preset)
    # 8. Loudness & True-Peak safety
    y = apply_step(y, sr, {"processor": "loudness_normalize", "params": {"target_lufs": -16.0}})
    y = apply_step(y, sr, {"processor": "true_peak_limiter", "params": {"ceiling_dbfs": -1.0}})

    if not np.all(np.isfinite(y)):
        raise RuntimeError("Studio Vocal Chain produced non-finite samples.")
    after = measure_master(y, sr)
    audio_io.save(dst_path, y.astype(np.float32), sr)
    return {
        "engine_id": ENGINE_ID,
        "engine_version": ENGINE_VERSION,
        "output": str(dst_path),
        "sample_rate": sr,
        "pitch_fixes_applied": pitch_fixes,
        "settings": {
            "noise_gate_db": noise_gate_db,
            "pitch_strength": pitch_strength,
            "eq_preset": eq_preset,
            "de_ess_amount": de_ess_amount,
            "comp_preset": comp_preset,
            "reverb_preset": reverb_preset,
        },
        "before": before,
        "after": after,
    }


def mix_vocal_with_beat(
    vocal_path: Path,
    beat_path: Path,
    dst_path: Path,
    *,
    vocal_gain_db: float = 0.5,
    beat_gain_db: float = -1.5,
    sync_shift_ms: float = 0.0,
    master_preset: str = "streaming_balanced_-14",
    polish_vocal: bool = True,
    polish_kwargs: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Blend a (polished) vocal recording with a backing beat, with ms latency alignment and mastering."""
    y_beat, sr = audio_io.load(beat_path, mono=False)
    beat = _to_stereo(y_beat).astype(np.float64)

    polish_summary: dict[str, Any] | None = None
    if polish_vocal:
        tmp_vocal = dst_path.with_suffix(".polished_tmp.wav")
        try:
            polish_summary = polish_vocal_track(vocal_path, tmp_vocal, **(polish_kwargs or {}))
            y_voc, _ = audio_io.load(tmp_vocal, sr=sr, mono=False)
        finally:
            if tmp_vocal.exists():
                tmp_vocal.unlink()
    else:
        y_voc, _ = audio_io.load(vocal_path, sr=sr, mono=False)
    voc = _to_stereo(y_voc).astype(np.float64)

    # Apply latency compensation shift (negative = earlier to compensate browser mic delay)
    shift_samples = int(round((float(sync_shift_ms) / 1000.0) * sr))
    if shift_samples < 0:
        cut = min(len(voc) - 1, -shift_samples)
        voc = voc[cut:]
    elif shift_samples > 0:
        voc = np.vstack([np.zeros((shift_samples, 2), dtype=np.float64), voc])

    # Match length to beat
    total_len = max(len(beat), len(voc))
    mix = np.zeros((total_len, 2), dtype=np.float64)
    mix[:len(beat)] += beat * float(10.0 ** (max(-24.0, min(12.0, beat_gain_db)) / 20.0))
    mix[:len(voc)] += voc * float(10.0 ** (max(-24.0, min(12.0, vocal_gain_db)) / 20.0))

    before_master = measure_master(mix, sr)
    steps = PRESETS.get(master_preset, PRESETS["streaming_balanced_-14"])
    mastered = mix.copy()
    for st in steps:
        mastered = apply_step(mastered, sr, st)

    if not np.all(np.isfinite(mastered)):
        raise RuntimeError("Vocal+Beat mix produced non-finite samples.")
    after_master = measure_master(mastered, sr)
    audio_io.save(dst_path, mastered.astype(np.float32), sr)
    return {
        "engine_id": ENGINE_ID,
        "engine_version": ENGINE_VERSION,
        "output": str(dst_path),
        "sample_rate": sr,
        "vocal_gain_db": vocal_gain_db,
        "beat_gain_db": beat_gain_db,
        "sync_shift_ms": sync_shift_ms,
        "master_preset": master_preset,
        "polish_summary": polish_summary,
        "before_master": before_master,
        "after_master": after_master,
    }
