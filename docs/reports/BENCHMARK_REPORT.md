# BENCHMARK REPORT — Phase 0 (AI Music Studio V2)

- **Hardware:** Intel Core i5-13400 (10C/16T), 32 GB RAM, Intel UHD 730 (**CPU-only**, no CUDA), Windows 11 x64
- **Command:** `.\.venv\Scripts\python.exe benchmarks\run_phase0_benchmarks.py`
- **Raw Output:** `benchmarks/phase0_results.json`
- **Fixtures:** 16 deterministic synthetic audio/MIDI fixtures with algorithmic ground truth (`tests/fixtures/generate_fixtures.py`)

## 1. Music Intelligence (`mi.librosa_baseline` v0.1.0, `librosa 1.0.1`)

### Tempo & Beat Tracking (16s Click Tracks)
| Fixture | Expected BPM | Estimated BPM | Abs Error | Beats Detected / Expected | Runtime (s) |
|---|---:|---:|---:|---:|---:|
| `click_60bpm.wav` | 60 | 60.09 | 0.09 | 15 / 16 | 4.44 (incl. cold cache) |
| `click_90bpm.wav` | 90 | 89.10 | 0.90 | 22 / 24 | 1.03 |
| `click_120bpm.wav` | 120 | 117.45 | 2.55 | 29 / 32 | 1.10 |

### Key, Chords & Bassline (`prog_C_major_100bpm.wav`, 19.7s, I-V-vi-IV × 2)
- **Key:** Expected `C major` -> Measured `C major` (confidence `0.893`) — **EXACT MATCH**
- **Chord Frame Accuracy (0.1s grid):** **`100.0%` (`1.0`)** — detected `['Am', 'C', 'F', 'G']`
- **Bass Notes Detected:** `8` (matches 8 chord bars)
- **Runtime:** `7.22s` | **Peak Python Alloc:** `85.1 MB` | **Process RSS:** `303.2 MB`

### Vocal Contour (`vocal_contour.wav`, 5.5s, 25c vibrato, +40c detune on note 3)
- **Notes Matched:** `5 / 5` (8 segments detected due to vibrato boundary splits)
- **Detune Measurement:** Expected `+40.0 cents` -> Measured **`+40.0 cents`** (EXACT)
- **Runtime:** `0.83s`

### Known Baseline Limitations Measured
- **Modulation (`modulation_C_to_D.wav`):** Detected `C major` (0–7.0s), then `G major` (7.0–19.7s) instead of `D major` (shared pitch classes in sliding Krumhansl window). Needs cadence/chord-root weighting in Phase 2/4.
- **Structure (`structure_AB.wav`, 17s):** Detected 1 section (`A`) because `segment_structure()` uses `wait=16` (8s) and `L=8` (4s), which is too wide for short clips. Needs adaptive kernel/wait in Phase 2.

## 2. Loudness & Technical Metering (`pyloudnorm 0.2.0` + `numpy`)

| Fixture | Metric | Expected | Measured | Abs Error | Runtime (s) |
|---|---|---:|---:|---:|---:|
| `noise_23lufs.wav` | Integrated LUFS | -23.00 | -23.00 | `0.000` | 0.024 |
| `noise_14lufs.wav` | Integrated LUFS | -14.00 | -14.00 | `0.000` | 0.023 |
| `clipped.wav` | Clipped Samples | >0 (`True`) | `75,480` (`True`) | 0 | <0.01 |
| `stereo_phase_inverted.wav` | Stereo Correlation | -1.000 | -1.000 | `0.000` | <0.01 |

## 3. Music Theory & MIDI (`music21 10.5.2`, `pretty-midi 0.2.11`, `mido 1.3.3`)

- **MIDI Read/Write (`melody_known.mid`):** Exact match = `True`, `2` tracks
- **Roman Numeral Analysis (`C, G, Am, F` in `C major`):** `['I', 'V', 'vi', 'IV']` -> Exact match = `True`
- **Runtime:** `0.023s`

## 4. Isolated Worker Environments Smoke Tests

| Env | Packages Verified | Runtime (s) | Status | Notes |
|---|---|---:|---|---|
| `envs/asr` | `faster-whisper 1.2.1`, `ctranslate2 4.9.1`, `onnxruntime 1.32.0` | `0.431` | **OK** | CPU compute types: `int8`, `int8_float32`, `int16`, `float32`; ORT `CPUExecutionProvider` |
| `envs/separation` | `torch 2.15.0+cpu`, `torchaudio 2.11.1+cpu`, `demucs 4.1.0` | `1.570` | **OK** | `cuda=False`, `threads=10`, 44.1k stereo FFT `1.64ms` |

*(Full end-to-end Demucs/Whisper model-weight inference benchmarks will run in Phase 3 once the model downloader & worker runner are implemented.)*
