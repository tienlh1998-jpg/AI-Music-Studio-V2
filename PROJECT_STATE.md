# PROJECT_STATE.md — AI Music Studio V2

- **Last Updated:** 2026-12-03 16:53 (+07:00)
- **Updated By:** Gemini 4 Neon (Recovery Takeover from Claude Opus 5.5)
- **Current Phase:** Phase 0 — Research, Environment & Architecture (Recovery Checkpoint)
- **Overall Status:** IN_PROGRESS (Recovered existing Opus code; running verification & completing Phase 0)
- **Last Verified Git Commit:** NONE YET (initial recovery checkpoint pending after continuity docs)

## Environment Status (Verified)

- **OS:** Microsoft Windows 11 Home Single Language, 64-bit, Version 10.0.26300
- **CPU:** 13th Gen Intel(R) Core(TM) i5-13400 (10 cores / 16 logical processors)
- **RAM:** 32 GB (~31.7 GiB total)
- **GPU:** Intel(R) UHD Graphics 730 (Integrated, ~2 GB) — **NO NVIDIA CUDA (CPU-only)**
- **Disk Free:** C: 741 GB, D: 1823.8 GB, E: 213.9 GB
- **Python:** 3.12.10 (`C:\Users\tienl\AppData\Local\Microsoft\WindowsApps\python.exe`)
- **Node.js / npm:** v24.21.0 / 12.2.0
- **Rust / Cargo / VS Build Tools (`vswhere`):** NOT INSTALLED
- **Git:** 2.55.0.windows.5
- **FFmpeg / FFprobe:** 9.0.2-full_build-www.gyan.dev (on PATH)
- **REAPER:** Portable 7.86/x64 detected at `C:\Users\tienl\AppData\Local\REAPER\reaper.exe`
- **Ollama:** Not installed

## Python Virtual Environments

- `.venv` (core, permissive only): `fastapi 0.165.0`, `uvicorn 0.55.0`, `pydantic 2.14.4`, `numpy 2.5.5`, `scipy 1.18.1`, `soundfile 0.14.0`, `librosa 1.0.1`, `pyloudnorm 0.2.0`, `music21 10.5.2`, `pretty-midi 0.2.11.post0`, `mido 1.3.3`, `pytest 9.2.0`, `httpx 0.29.0`, `psutil 7.2.2` (`pedalboard` and `matchering` removed due to GPL-3.0)
- `envs/separation`: `torch 2.15.0+cpu`, `torchaudio 2.11.1+cpu`, `demucs 4.1.0`, `soundfile 0.14.0`, `numpy 2.5.5`
- `envs/asr`: `faster-whisper 1.2.1`, `ctranslate2 4.9.1`, `onnxruntime 1.32.0`, `soundfile 0.14.0`, `numpy 2.5.5`

## Completed Work (Unverified vs Verified)

- [x] Workspace initialized (`git init -b main`), V1 cloned read-only to `_reference/v1/` (git-ignored)
- [x] Core + isolated virtualenvs created and populated
- [x] OSS research completed (`docs/research/OSS_RESEARCH_REPORT.md`)
- [x] Install probes executed for `essentia` (FAIL), `madmom` (FAIL), `basic-pitch` (FAIL on Py3.12 default deps)
- [x] Deterministic synthetic fixture generator created & run (`tests/fixtures/generate_fixtures.py` -> 16 fixtures)
- [x] Initial core modules written by Opus (PENDING verification in `T-002`):
  - `schemas/music.py`, `schemas/__init__.py`
  - `backend/core/config.py`, `backend/core/utils.py`
  - `backend/project_manager/manager.py`
  - `engines/common/audio_io.py`
  - `engines/music_intelligence/librosa_engine.py`
- [x] Continuity docs created (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `PROJECT_STATE.md`, `TASK_QUEUE.md`, `HANDOFF.md`, `MASTER_PLAN.md`, `.gitignore`)

## In-Progress Work

- `T-002`: Verify all existing Opus code with real unit/smoke tests (not mocks)
- `T-003`: Run real engine benchmarks (`librosa_engine`, `pyloudnorm`, `music21`, `pretty_midi`, `demucs`, `faster-whisper`)

## Working / Broken / Known Issues

- **Working (Verified):** Fixture generation (`16` audio/MIDI files + `ground_truth.json`), virtualenv installs.
- **Unverified (Testing Next):** All 7 Python modules written by Opus; package `__init__.py` files missing under `backend/` and `engines/` (need check).
- **Known Blockers / Constraints:**
  - `essentia`: No Windows wheel, AGPL-3.0 + CC-BY-NC-SA models -> Rejected.
  - `madmom`: Source-only 2018 package, requires Cython/MSVC, CC-BY-NC-SA models -> Replaced by `beat_this` (MIT) + librosa.
  - `basic-pitch`: Fails normal install on Py3.12 (TF <2.15.1 has no cp312 wheel) -> Requires `--no-deps` + ONNX workaround if adopted.
  - No Rust/VS Build Tools installed -> Tauri 2 cannot build locally without installing MSVC + Rust; Electron + React/TS/Vite + FastAPI sidecar is immediately buildable (`ADR-0001`).

## Next Actionable Task

- Execute `T-001` (Git checkpoint of recovered state + continuity docs), then `T-002` (Verify Opus modules with real `pytest` suite) and write `docs/reports/OPUS_RECOVERY_REPORT.md`.
