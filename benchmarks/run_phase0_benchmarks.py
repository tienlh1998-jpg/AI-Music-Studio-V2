"""Phase 0 real engine smoke tests & benchmarks on deterministic ground-truth fixtures.

Runs against real audio/MIDI fixtures in ``tests/fixtures/generated/`` and writes
machine-readable results to ``benchmarks/phase0_results.json``.
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
import tracemalloc
from pathlib import Path

import numpy as np
import psutil

REPO = Path(__file__).resolve().parents[1]
FIXTURES = REPO / "tests" / "fixtures" / "generated"
sys.path.insert(0, str(REPO))

from engines.common import audio_io
from engines.music_intelligence import librosa_engine


def run_librosa_benchmarks(gt: dict) -> dict:
    results: dict = {"engine": librosa_engine.ENGINE_ID, "version": librosa_engine.ENGINE_VERSION, "tests": {}}
    proc = psutil.Process()

    # 1. Click tracks (60, 90, 120 BPM)
    bpm_rows = []
    for bpm in (60, 90, 120):
        fn = f"click_{bpm}bpm.wav"
        y, sr = audio_io.load(FIXTURES / fn, mono=True)
        t0 = time.perf_counter()
        out = librosa_engine.analyze(y, sr, config={"melody": False, "bassline": False, "structure": False})
        dt = time.perf_counter() - t0
        est = out["tempo"]["global_bpm"]
        err = abs(est - bpm)
        half_double = min(abs(est - bpm), abs(est - bpm * 2), abs(est - bpm / 2))
        bpm_rows.append({"fixture": fn, "expected_bpm": bpm, "estimated_bpm": est, "abs_err": round(err, 2),
                         "octave_invariant_err": round(half_double, 2), "beats_detected": len(out["beats"]),
                         "expected_beats": len(gt["fixtures"][fn]["beats"]), "time_s": round(dt, 3)})
    results["tests"]["tempo_click_tracks"] = bpm_rows

    # 2. C major progression (key, chords, bassline)
    y, sr = audio_io.load(FIXTURES / "prog_C_major_100bpm.wav", mono=True)
    tracemalloc.start()
    t0 = time.perf_counter()
    out = librosa_engine.analyze(y, sr, config={"melody": False, "bassline": True, "structure": True})
    dt = time.perf_counter() - t0
    _, peak_py = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    gt_chords = gt["fixtures"]["prog_C_major_100bpm.wav"]["chords"]
    # frame-level chord accuracy sampled every 0.1s
    correct, total = 0, 0
    for ts in np.arange(0.05, gt_chords[-1]["end"], 0.1):
        gt_lab = next((c["label"] for c in gt_chords if c["start"] <= ts < c["end"]), "N")
        est_lab = next((c["label"] for c in out["chords"] if c["start"] <= ts < c["end"]), "N")
        if gt_lab == est_lab:
            correct += 1
        total += 1
    results["tests"]["prog_C_major"] = {
        "expected_key": "C major",
        "estimated_key": f"{out['key']['tonic']} {out['key']['mode']}",
        "key_confidence": out["key"]["confidence"],
        "chord_frame_accuracy": round(correct / max(total, 1), 4),
        "unique_chords_detected": sorted({c["label"] for c in out["chords"]}),
        "bass_notes_count": len(out["bass_notes"]),
        "time_s": round(dt, 3),
        "peak_python_mb": round(peak_py / 1e6, 2),
        "rss_mb": round(proc.memory_info().rss / 1e6, 1),
    }

    # 3. Modulation C -> D
    y, sr = audio_io.load(FIXTURES / "modulation_C_to_D.wav", mono=True)
    t0 = time.perf_counter()
    out_m = librosa_engine.analyze(y, sr, config={"melody": False, "bassline": False, "structure": False})
    dt = time.perf_counter() - t0
    results["tests"]["modulation_C_to_D"] = {
        "local_keys": out_m["local_keys"],
        "time_s": round(dt, 3),
    }

    # 4. Vocal contour (pYIN)
    y, sr = audio_io.load(FIXTURES / "vocal_contour.wav", mono=True)
    t0 = time.perf_counter()
    out_v = librosa_engine.analyze(y, sr, config={"melody": True, "bassline": False, "structure": False})
    dt = time.perf_counter() - t0
    gt_notes = gt["fixtures"]["vocal_contour.wav"]["notes"]
    matched = 0
    for gn in gt_notes:
        if any(abs(en["start"] - gn["start"]) < 0.2 and en["pitch"] == gn["midi"] for en in out_v["melody_notes"]):
            matched += 1
    detuned_est = next((en["median_cents_offset"] for en in out_v["melody_notes"] if en["pitch"] == 64 and en["start"] > 1.8), None)
    results["tests"]["vocal_contour_pyin"] = {
        "expected_notes": len(gt_notes),
        "detected_notes": len(out_v["melody_notes"]),
        "matched_notes": matched,
        "expected_detune_cents": 40.0,
        "measured_detune_cents": detuned_est,
        "time_s": round(dt, 3),
    }

    # 5. Structure AB
    y, sr = audio_io.load(FIXTURES / "structure_AB.wav", mono=True)
    t0 = time.perf_counter()
    out_s = librosa_engine.analyze(y, sr, config={"melody": False, "bassline": False, "structure": True})
    dt = time.perf_counter() - t0
    results["tests"]["structure_AB"] = {
        "expected_boundary_s": gt["fixtures"]["structure_AB.wav"]["sections"][1]["start"],
        "detected_sections": out_s["sections"],
        "time_s": round(dt, 3),
    }
    return results


def run_loudness_and_dsp_benchmarks(gt: dict) -> dict:
    import pyloudnorm as pyln

    out: dict = {"engine": "pyloudnorm+numpy", "tests": {}}
    for fn in ("noise_23lufs.wav", "noise_14lufs.wav"):
        y, sr = audio_io.load(FIXTURES / fn, mono=False)
        t0 = time.perf_counter()
        meter = pyln.Meter(sr)
        lufs = float(meter.integrated_loudness(y))
        dt = time.perf_counter() - t0
        exp = gt["fixtures"][fn]["integrated_lufs"]
        out["tests"][fn] = {"expected_lufs": exp, "measured_lufs": round(lufs, 3),
                            "abs_err": round(abs(lufs - exp), 4), "time_s": round(dt, 4)}

    # Clipping detection
    y_clip, _ = audio_io.load(FIXTURES / "clipped.wav", mono=True)
    clipped_samples = int(np.sum(np.abs(y_clip) >= 0.999))
    out["tests"]["clipped.wav"] = {"clipped_samples": clipped_samples, "detected": clipped_samples > 10}

    # Stereo correlation
    y_st, _ = audio_io.load(FIXTURES / "stereo_phase_inverted.wav", mono=False)
    corr = float(np.corrcoef(y_st[:, 0], y_st[:, 1])[0, 1])
    out["tests"]["stereo_phase_inverted.wav"] = {"expected_corr": -1.0, "measured_corr": round(corr, 4)}
    return out


def run_theory_midi_benchmarks(gt: dict) -> dict:
    import mido
    import music21
    import pretty_midi

    t0 = time.perf_counter()
    pm = pretty_midi.PrettyMIDI(str(FIXTURES / "melody_known.mid"))
    notes = [(round(n.start, 3), round(n.end, 3), n.pitch) for n in pm.instruments[0].notes]
    gt_n = [(n["start"], n["end"], n["pitch"]) for n in gt["fixtures"]["melody_known.mid"]["notes"]]
    mf = mido.MidiFile(str(FIXTURES / "melody_known.mid"))

    k = music21.key.Key("C")
    rns = [music21.roman.romanNumeralFromChord(music21.chord.Chord(pitches), k).figure
           for pitches in (["C4", "E4", "G4"], ["G3", "B3", "D4"], ["A3", "C4", "E4"], ["F3", "A3", "C4"])]
    dt = time.perf_counter() - t0
    return {
        "engine": "music21+pretty_midi+mido",
        "midi_notes_exact_match": notes == gt_n,
        "mido_tracks": len(mf.tracks),
        "roman_numerals_I_V_vi_IV": rns,
        "roman_match": rns == ["I", "V", "vi", "IV"],
        "time_s": round(dt, 3),
    }


def run_isolated_smoke(env_py: Path, name: str, code: str, timeout: int = 300) -> dict:
    if not env_py.exists():
        return {"env": name, "status": "MISSING_ENV"}
    t0 = time.perf_counter()
    try:
        res = subprocess.run([str(env_py), "-c", code], capture_output=True, text=True, timeout=timeout)
        dt = time.perf_counter() - t0
        return {"env": name, "status": "OK" if res.returncode == 0 else "FAILED",
                "returncode": res.returncode, "time_s": round(dt, 3),
                "stdout": res.stdout.strip()[-1000:], "stderr": res.stderr.strip()[-500:]}
    except subprocess.TimeoutExpired:
        return {"env": name, "status": "TIMEOUT", "time_s": timeout}


def main() -> None:
    gt = json.loads((FIXTURES / "ground_truth.json").read_text(encoding="utf-8"))
    report: dict = {"timestamp": time.strftime("%Y-%m-%d %H:%M:%S")}

    print("[1/5] Running librosa_engine benchmarks...")
    report["librosa_engine"] = run_librosa_benchmarks(gt)

    print("[2/5] Running pyloudnorm & DSP benchmarks...")
    report["loudness_dsp"] = run_loudness_and_dsp_benchmarks(gt)

    print("[3/5] Running music21 / pretty_midi / mido benchmarks...")
    report["theory_midi"] = run_theory_midi_benchmarks(gt)

    print("[4/5] Running envs/asr (faster-whisper) smoke test...")
    asr_code = (
        "import ctranslate2, faster_whisper, onnxruntime, json; "
        "print(json.dumps({'faster_whisper': faster_whisper.__version__, "
        "'ctranslate2': ctranslate2.__version__, 'cpu_compute_types': list(ctranslate2.get_supported_compute_types('cpu')), "
        "'ort_providers': onnxruntime.get_available_providers()}))"
    )
    report["asr_env_smoke"] = run_isolated_smoke(REPO / "envs" / "asr" / "Scripts" / "python.exe", "envs/asr", asr_code)

    print("[5/5] Running envs/separation (torch CPU + demucs) smoke test...")
    sep_code = (
        "import torch, torchaudio, demucs, json, time; "
        "t0=time.perf_counter(); x=torch.randn(1,2,44100); y=torch.fft.rfft(x); "
        "print(json.dumps({'torch': torch.__version__, 'cuda': torch.cuda.is_available(), "
        "'threads': torch.get_num_threads(), 'demucs_import': True, 'fft_ms': round((time.perf_counter()-t0)*1000, 2)}))"
    )
    report["separation_env_smoke"] = run_isolated_smoke(
        REPO / "envs" / "separation" / "Scripts" / "python.exe", "envs/separation", sep_code
    )

    out_path = REPO / "benchmarks" / "phase0_results.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Saved results to {out_path}")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
