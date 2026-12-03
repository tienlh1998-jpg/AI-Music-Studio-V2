# TASK_QUEUE.md — AI Music Studio V2

Statuses: `TODO` | `IN_PROGRESS` | `BLOCKED` | `TESTING` | `DONE` | `VERIFIED`

## Phase 0 — Recovery, Research, Environment & Architecture

| ID | Priority | Description | Dependencies | Acceptance Criteria | Verification Command | Status |
|---|---|---|---|---|---|---|
| T-001 | P0 | Continuity checkpoint + `.gitignore` + initial safe Git commit | — | Continuity files exist; `.venv/`, `envs/`, `_reference/`, generated fixtures excluded from git | `git status --short` | VERIFIED |
| T-002 | P0 | Verify Opus code (`config`, `utils`, `manager`, `music`, `audio_io`, `librosa_engine`, `generate_fixtures`) with real unit/smoke tests + fix bugs | T-001 | All unit + real-audio smoke tests pass; missing `__init__.py` added if needed | `.\.venv\Scripts\python.exe -m pytest tests/unit/ -v` | VERIFIED |
| T-003 | P0 | Run real benchmarks on `librosa_engine`, `pyloudnorm`, `music21`, `pretty_midi`, `demucs` (CPU), `faster-whisper` (CPU) | T-002 | Measured timing, accuracy vs ground truth, RAM usage saved in `docs/reports/BENCHMARK_REPORT.md` | `.\.venv\Scripts\python.exe benchmarks/run_phase0_benchmarks.py` | VERIFIED |
| T-004 | P0 | Write `docs/reports/OPUS_RECOVERY_REPORT.md` | T-002, T-003 | Full honest report of verified/broken/incomplete work & test results | `Test-Path docs/reports/OPUS_RECOVERY_REPORT.md` | VERIFIED |
| T-005 | P0 | Complete Phase 0 deliverables: `ENVIRONMENT_REPORT.md`, `ENGINE_COMPARISON_MATRIX.md`, `DEPENDENCY_MATRIX.md`, `LICENSE_MATRIX.md`, `PRODUCT_REQUIREMENTS.md`, `ARCHITECTURE.md`, `ENGINE_REGISTRY.md`, `THIRD_PARTY_LICENSES.md`, `CHANGELOG.md`, `README.md`, ADRs (0001–0004), `PHASE_0_REPORT.md` | T-003, T-004 | All Phase 0 documents present, grounded in measured evidence, committed | `git log -1 --stat` | VERIFIED |

## Phase 1 — Application Foundation

| ID | Priority | Description | Dependencies | Acceptance Criteria | Verification Command | Status |
|---|---|---|---|---|---|---|
| T-101 | P0 | Engine Registry (`backend/engine_registry/`) with discovery, health checks, capability metadata, license/env info | T-005 | Registry discovers & validates core + isolated engines; unit tests pass | `.\.venv\Scripts\python.exe -m pytest tests/unit/test_engine_registry.py -v` | VERIFIED |
| T-102 | P0 | Job Manager (`backend/task_manager/`) with queue, priorities, progress, cancel, retry, timeout, SQLite persistence, CPU/heavy concurrency limits | T-005 | Real background job executes, reports honest progress, cancels cleanly, persists across restart | `.\.venv\Scripts\python.exe -m pytest tests/unit/test_task_manager.py -v` | VERIFIED |
| T-103 | P0 | FastAPI Local Backend (`backend/api/`) — loopback bind, bearer auth, i18n (`vi`/`en`), projects, assets, audio streaming, jobs, engines, settings, health | T-101, T-102 | Integration tests pass via `httpx` TestClient: create/reopen project, import audio, run real job, handle errors | `.\.venv\Scripts\python.exe -m pytest tests/integration/test_api.py -v` | VERIFIED |
| T-104 | P0 | Desktop Shell (`apps/desktop/`) — React + TypeScript + Vite + Tailwind + Electron shell, dark workstation layout, vi/en toggle, connected to live backend | T-103 | `npm run build` succeeds; Electron/UI connects to backend, creates/opens project, imports audio, runs job, shows honest Planned states | `cd apps/desktop; npm run build` | VERIFIED |
| T-105 | P0 | Phase 1 Verification, E2E smoke test, `PHASE_1_REPORT.md`, Git checkpoint | T-104 | All Phase 1 exit criteria verified & committed | `.\.venv\Scripts\python.exe -m pytest -v` | VERIFIED |

## Phase 2 — Core Music Intelligence

| ID | Priority | Description | Dependencies | Acceptance Criteria | Verification Command | Status |
|---|---|---|---|---|---|---|
| T-201 | P0 | Music Intelligence service + adaptive structure + waveform peaks cache + MIDI export + API endpoints | T-105 | Real audio analyzed, cached by hash+config, structure boundary detected, MIDI exported & parsed | `.\.venv\Scripts\python.exe -m pytest tests/integration/test_music_intelligence.py -v` | VERIFIED |
| T-202 | P0 | Interactive Canvas Waveform + Chord/Section overlay + Energy chart + MIDI export UI | T-201 | `npm run build` succeeds; click-to-seek waveform & chords wired to real audio player | `cd apps/desktop; npm run build` | VERIFIED |

## Phase 4 (P0) — Music Theory Doctor

| ID | Priority | Description | Dependencies | Acceptance Criteria | Verification Command | Status |
|---|---|---|---|---|---|---|
| T-400 | P0 | Music Theory Doctor rule engine (`engines/music_theory/doctor.py`), Roman numerals, cadences, bass & melody compatibility, non-error tension guardrails, API, UI auditioning & regression tests | T-202 | Detects injected clashes on fixtures AND 0 false-positive technical issues on valid diatonic/passing/jazz/borrowed music | `.\.venv\Scripts\python.exe -m pytest tests/unit/test_music_theory_doctor.py -v` | VERIFIED |

## Phase 3 (P1) — Stem Separation & Vocal Doctor

| ID | Priority | Description | Dependencies | Acceptance Criteria | Verification Command | Status |
|---|---|---|---|---|---|---|
| T-300 | P1 | Vocal Doctor (`engines/vocal/doctor.py`), Stem Separation isolated worker + Quality Auditor (`engines/separation/`), API & tests | T-105 | Vocal Doctor detects vibrato & +40c detune on fixture; Stem Auditor measures reconstruction SNR & bleed; API tests pass | `.\.venv\Scripts\python.exe -m pytest tests/unit/test_vocal_and_separation.py -v` | VERIFIED |

## Phase 5 (P1 — MVP Complete) — Comparison Lab, Suno Studio & AI Producer Agent

| ID | Priority | Description | Dependencies | Acceptance Criteria | Verification Command | Status |
|---|---|---|---|---|---|---|
| T-500 | P1 | Comparison Lab (`engines/comparison/`), Suno Studio (`integrations/suno/`), AI Producer Agent (`ai/`), API endpoints, MVP Desktop UI views & E2E test | T-300, T-400 | Multi-version compare ranks clean vs clash, loudness-match gain computed, local agent works offline, cloud blocked without opt-in, UI builds cleanly | `.\.venv\Scripts\python.exe -m pytest tests/integration/test_phase5_mvp.py -v` | VERIFIED |

## Phases 6, 7 & 8 (P2) — Vietnamese Vocal, Audio Editor/REAPER & Mixing/Mastering

| ID | Priority | Description | Dependencies | Acceptance Criteria | Verification Command | Status |
|---|---|---|---|---|---|---|
| T-600 | P2 | Vietnamese Vocal Intelligence (`engines/vietnamese/`): 6-tone extraction, ASR alignment, tone-melody risk heuristic & API/UI | T-500 | Extracts all 6 tones, aligns lyrics vs ASR, flags tone-melody risks honestly | `.\.venv\Scripts\python.exe -m pytest tests/unit/test_vietnamese_vocal.py -v` | VERIFIED |
| T-700 | P2 | Non-Destructive Audio Editor (`engines/editing/`) & REAPER `.rpp` + Theory Markers exporter (`integrations/reaper/`) | T-400 | Trim/fade/normalize creates derived version; `.rpp` contains tracks + Theory markers | `.\.venv\Scripts\python.exe -m pytest tests/integration/test_phases_6_7_8.py -v` | VERIFIED |
| T-800 | P2 | Permissive SciPy/NumPy DSP Mixing & Mastering Studio (`engines/dsp/chain.py`) + 4x True Peak Limiter + Before/After metrics | T-500 | Hits target LUFS, true peak <= -1.0 dBTP, 0 clipped samples, non-destructive | `.\.venv\Scripts\python.exe -m pytest tests/integration/test_phases_6_7_8.py -v` | VERIFIED |

## Phases 9–10 (P3) — Composer, Experimental Lab & Production Hardening

| ID | Priority | Description | Dependencies | Acceptance Criteria | Verification Command | Status |
|---|---|---|---|---|---|---|
| T-900 | P3 | AI Composer (`engines/composition/`: MIDI, MusicXML, legal WAV synth, lyric singability) & Experimental Music Lab (`engines/experimental/`: DNA-to-MIDI, Text-to-MIDI, Euclidean rhythm) + API & UI (16/16 modules) | T-500 | Generates valid `.mid`, `.musicxml`, `.wav` preview; all 16 UI modules live & build cleanly | `.\.venv\Scripts\python.exe -m pytest tests/unit/test_phase9_composer_lab.py -v` | VERIFIED |
| T-1000 | P3 | Production Hardening: automated Security/License/Hygiene audit (`scripts/audit_release.py`), User Guide (VI), Developer Guide & Final Verification Report | T-900 | `audit_release.py` passes (`issues: []`), `26/26 pytest PASSED`, `npm run build` 0 errors | `.\.venv\Scripts\python.exe scripts/audit_release.py` | VERIFIED |
