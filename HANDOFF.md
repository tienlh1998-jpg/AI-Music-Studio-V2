# HANDOFF.md — AI Music Studio V2

- **Timestamp:** 2026-12-07 11:32 (+07:00)
- **Active Agent:** Antigravity Agent
- **Current Objective:** Completed the 3-part Suno-to-Studio Re-Production Bundle (Basic Pitch ONNX polyphonic MIDI, Kim Mel-Band RoFormer ultra-clean vocal separation, Smart 4-Track MIDI Arranger + REAPER Audio+MIDI `.rpp` exporter) and streamlined the Desktop UI from 16 tabs to 8 focused Pro workflow steps.
- **Current Task ID:** `DONE (v0.2.0)`
- **Last Completed Task:** Studio Re-Production Bundle + 8-Step Pro UI + AI Producer Autopilot (River AI)
- **Last Known Working State:** Backend running on `http://127.0.0.1:18765`, Vite UI on `http://127.0.0.1:5173`, `npm run build` 0 errors, `audit_release.py` PASSED, `test_reproduction_bundle.py` PASSED.

## Relevant Files

- Continuity: `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `PROJECT_STATE.md`, `TASK_QUEUE.md`, `HANDOFF.md`, `MASTER_PLAN.md`, `.gitignore`
- Opus Code (to verify in `T-002`):
  - `schemas/music.py`, `schemas/__init__.py`
  - `backend/core/config.py`, `backend/core/utils.py`
  - `backend/project_manager/manager.py`
  - `engines/common/audio_io.py`
  - `engines/music_intelligence/librosa_engine.py`
  - `tests/fixtures/generate_fixtures.py`
- Research: `docs/research/OSS_RESEARCH_REPORT.md`, `docs/research/install_probes/{summary.txt,essentia.log,madmom.log,basic-pitch.log}`

## Uncommitted Changes

- Entire repository is currently untracked (0 commits on `main`). `T-001` will make the first clean checkpoint commit right after `.gitignore` is verified.

## Exact Commands Needed

```powershell
# Verify git ignores .venv, envs, _reference, generated fixtures
git status --short

# Run core pytest (once tests are created in T-002)
.\.venv\Scripts\python.exe -m pytest -v

# Regenerate deterministic fixtures if missing
.\.venv\Scripts\python.exe tests\fixtures\generate_fixtures.py
```

## Expected Outputs

- `git status --short` shows ONLY source code, docs, schemas, and tests (zero `.venv/`, `envs/`, `_reference/`, `.wav`, `.sqlite`).
- `pytest` passes all unit & real-audio smoke tests.

## Current Errors / Blockers

- None blocking core work.
- Confirmed incompatible on Win11 + Py3.12: `essentia` (no Win wheels, AGPL), `madmom` (2018 source-only, needs Cython/MSVC, CC-BY-NC-SA), `basic-pitch` (default pip pulls TF<2.15.1 with no cp312 wheel).
- Rust & VS Build Tools are not installed -> Electron selected over Tauri 2 for Desktop shell (`ADR-0001`).

## Technical Decisions Made So Far

- Core `.venv` is strictly permissive-licensed (GPL `pedalboard` and `matchering` removed).
- Heavy ML engines isolated into `envs/separation` and `envs/asr`.
- CPU-only execution (Intel i5-13400, 32 GB RAM, no CUDA).

## Decisions Pending

- Confirm `basic-pitch --no-deps` + ONNX workaround viability (optional, low priority; do not block Phase 0).
- Confirm `beat_this` installability in `envs/separation` (torch env) for Phase 2 upgrade.

## Next Three Actionable Tasks

1. `T-001`: Stage & create initial recovery Git checkpoint commit.
2. `T-002`: Add missing `__init__.py` files if needed, write and run real `pytest` suite covering all 7 Opus modules, fix any bugs found.
3. `T-003` & `T-004`: Run real engine benchmarks (`librosa_engine`, `pyloudnorm`, `music21`, `pretty_midi`, `demucs`, `faster-whisper`) and write `docs/reports/OPUS_RECOVERY_REPORT.md` + `docs/reports/BENCHMARK_REPORT.md`.

## Things Not To Repeat / Not To Modify

- Do NOT re-run `pip install essentia`, `pip install madmom`, or default `pip install basic-pitch` (already proved failing in `docs/research/install_probes/`).
- Do NOT reinstall GPL packages (`pedalboard`, `matchering`, `praat-parselmouth`) into `.venv`.
- Do NOT modify `_reference/v1/` or push to any remote without explicit user instruction.
