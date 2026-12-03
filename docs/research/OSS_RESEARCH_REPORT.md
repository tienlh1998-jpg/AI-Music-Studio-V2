# OSS RESEARCH REPORT — AMS V2 Phase 0

- Date: 2026-12-03
- Target: Windows 11 x64, **CPU-only** (Intel UHD 730, no CUDA), Python 3.12.10
- Method: GitHub REST API (license, archived, pushed_at), PyPI JSON API (versions, wheels, requires_python),
  Hugging Face API (model license tags), README reading, web search. Items not verifiable are marked UNKNOWN.
- Local verification: installability probes and smoke tests are recorded in
  [BENCHMARK_REPORT.md](../reports/BENCHMARK_REPORT.md) and `docs/research/install_probes/`.
- README/marketing claims were **not** trusted for accuracy; accuracy is measured locally where possible.

## 1. Findings that change the plan

1. **basic-pitch 0.4.0** cannot be installed normally on Windows + Py3.12 (requires `tensorflow<2.15.1`, no cp312 wheel).
   Workaround: `pip install basic-pitch --no-deps` + manual deps + bundled ONNX model. → verified locally? see install probe.
2. **Essentia**: no Windows wheels; code AGPL-3.0; models CC BY-NC-SA 4.0 → **Reject**.
3. **madmom**: PyPI 0.16.1 (2018) source-only, breaks on modern numpy; models CC BY-NC-SA → **Replace** with `beat_this` (MIT).
4. **Demucs** weights: upstream README states license of weights "not clear" (MusDB research-only data) → optional engine,
   flagged *personal/research use* until clarified.
5. **GPL**: Parselmouth, pedalboard, matchering, Rubber Band → kept **out of core** (ADR-0003).
6. **Non-commercial (NC) models**: torchaudio MMS_FA, mms-300m forced aligner, nguyenvulebinh wav2vec2-vi, madmom & Essentia models → not in default install.

## 2. Music Information Retrieval

| Repo | Exists | Latest | Status | Code license | Weights | Py3.12 | Win wheel | Recommendation |
|---|---|---|---|---|---|---|---|---|
| librosa/librosa | Y | 1.0.1 (2026-11-12) | Active | ISC | n/a | Yes (1.0 needs ≥3.12) | pure py | **Adopt** (core analysis) |
| MTG/essentia | Y | 2.1b6.dev1438 (2026-05) | Active | AGPL-3.0 | CC BY-NC-SA | n/a | **No** | **Reject** |
| spotify/basic-pitch | Y | 0.4.0 (2024-08) | Slow | Apache-2.0 | Apache-2.0 | only `--no-deps` | pure py | **Adapt** (ONNX backend, isolated env) |
| CPJKU/madmom | Y | 0.16.1 (2018) | Slow | BSD | CC BY-NC-SA | git+MSVC only | No | **Reference-only / Replace** |
| GoddessAwe/libretta | Y | 0.1.2 (2026-05) | Stale, 1★ | MIT | inherits | ≥3.10 | pure py | **Reference-only** (thin wrapper) |
| CPJKU/beat_this | Y | 1.1.0 (2026-04) | Active | MIT | MIT | Yes | pure py (torch) | **Adopt** (beats/downbeats, torch env) |

## 3. Music theory

| Repo | Exists | Status | License | Recommendation |
|---|---|---|---|---|
| cuthbertLab/music21 | Y, v10.5.2 (2026-10) | Active | BSD-3 | **Adopt** (Roman numerals, MusicXML) |
| sammywachtel/harmonic-analysis | Y, not on PyPI | Single author, 0★ | MIT | **Reference-only** (ideas: cadences, modes) |
| Jarrodth/Chromalyze | Y, 28 commits | Stale | ISC | **Reference-only** (chroma templates + Krumhansl; reimplemented) |
| dean815/music-analysis | Y | Scripts, 0★ | MIT | **Reference-only** |

## 4. Stem separation

| Item | Status | License | Recommendation |
|---|---|---|---|
| facebookresearch/demucs | **Archived**; maintained fork adefossez/demucs, PyPI `demucs` 4.1.0 (2026-07) | MIT code; **weights unclear/possibly NC** | **Adapt with caution** (optional engine, license warning) |
| nomadkaraoke/python-audio-separator | v0.49.1 (2026-12-01), very active | MIT; many UVR/MDX weights UNKNOWN | **Adopt** engine; whitelist models with clear license |
| Kim Mel-Band RoFormer (KimberleyJSN/melbandroformer) | HF tag MIT | MIT | Preferred vocal model (CPU slow — benchmark needed) |
| lucidrains/BS-RoFormer, ZFTurbo/MSST | Active | MIT | Reference / training code |
| Other community RoFormer/MDX checkpoints | — | UNKNOWN | Per-model review before enabling |

## 5. Vocal / ASR / pitch

| Item | Status | License (code / weights) | Recommendation |
|---|---|---|---|
| openai/whisper | 20250625 | MIT / MIT | Reference; use faster-whisper |
| SYSTRAN/faster-whisper | 1.2.1, ctranslate2 4.9.1 Win wheels | MIT / MIT | **Adopt** (isolated `asr` env) |
| Parselmouth | 0.4.7 | **GPL-3.0** | **Reject** for core (librosa.pyin instead) |
| RMVPE | stale | Apache-2.0 code; weights from RVC (HF MIT), data provenance UNKNOWN | **Adapt later** |
| pYIN (librosa.pyin) | in librosa | ISC | **Adopt** baseline |
| torchcrepe | 0.0.24 | MIT / MIT | **Adopt** optional |
| PhoWhisper (VinAI) | 2024 | BSD-3 / BSD-3 | **Adopt** for Vietnamese (needs CT2 conversion) |
| wav2vec2-base-vietnamese-250h | — | CC-BY-NC-4.0 | **Reject** (NC) |
| torchaudio MMS_FA | — | CC-BY-NC-4.0 | **Reject** (NC) |
| ctc-forced-aligner | 1.0.2 | BSD-2; default model NC | Adapt only with permissive CTC model |
| WhisperX | 3.8.6 | BSD-2; pins torch 2.8, pyannote gated models | **Reference-only** |
| erax-ai/EraX-WoW-Turbo-V1.1 | — | HF tag MIT | Candidate, quality UNKNOWN |

## 6. DSP

| Item | License | Recommendation |
|---|---|---|
| spotify/pedalboard 0.9.26 | **GPL-3.0** | Reject from core; optional isolated engine only if user accepts GPL |
| sergree/matchering 2.0.6 | **GPL-3.0** | Reference-only (own reference-matching implementation) |
| pyloudnorm 0.2.0 | MIT | **Adopt** |
| python-soundfile 0.14.0 | BSD-3 (+LGPL libsndfile DLL) | **Adopt** |
| Rubber Band / pyrubberband | GPL-2.0+ / commercial | **Replace** (librosa phase vocoder; evaluate audiotsm/pytsmod later) |
| SciPy / NumPy | BSD | **Adopt** (own EQ/compressor/limiter) |
| FFmpeg 9.0.2 (gyan.dev full build) | GPL build (external exe, invoked as separate process) | Use as external tool; LGPL build recommended for distribution |

## 7. MIDI / generative

| Item | License | Recommendation |
|---|---|---|
| pretty-midi 0.2.11.post0 | MIT | **Adopt** |
| mido 1.3.3 | MIT | **Adopt** |
| jvogan/seq2music | MIT, 7 commits, Codex plugin | **Reject** (implement DNA/protein mapping natively in Music Lab) |
| FluidSynth | LGPL-2.1 (dynamic DLL) | **Adopt** later (optional) |
| FluidR3_GM SoundFont | MIT | **Adopt** later |

## 8. Frontend

| Item | License | Recommendation |
|---|---|---|
| wavesurfer.js | BSD-3 | **Adopt** |
| OpenSheetMusicDisplay | BSD-3 | **Adopt** (Phase 9) |
| ECharts | Apache-2.0 | **Adopt** |

## 9. Chord recognition alternatives
- librosa chroma + templates + Viterbi smoothing: dependency-free baseline (**implemented**).
- BTC-ISMIR19: MIT, small PyTorch model — **Adapt** as ML upgrade.
- crema / autochord / Omnizart: TF-based, not realistic on Win/Py3.12 — Reference / Reject.

## 10. Key sources
- https://pypi.org/pypi/basic-pitch/json, https://pypi.org/pypi/tensorflow/2.15.1/json
- https://essentia.upf.edu/licensing_information.html
- https://raw.githubusercontent.com/CPJKU/madmom/main/README.rst
- https://raw.githubusercontent.com/adefossez/demucs/main/README.md
- https://raw.githubusercontent.com/CPJKU/beat_this/main/README.md
- https://raw.githubusercontent.com/nomadkaraoke/python-audio-separator/main/README.md
- https://huggingface.co/api/models/vinai/PhoWhisper-large
- https://huggingface.co/api/models/nguyenvulebinh/wav2vec2-base-vietnamese-250h
- https://huggingface.co/api/models/MahmoudAshraf/mms-300m-1130-forced-aligner
- https://huggingface.co/api/models/KimberleyJSN/melbandroformer
- https://pytorch.org/audio/stable/generated/torchaudio.pipelines.MMS_FA.html
