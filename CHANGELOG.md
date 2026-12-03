# CHANGELOG — AI Music Studio V2

## [0.1.0-phase0] — 2026-12-03
### Added
- Initial repository structure, `.gitignore`, `pyproject.toml`, and Cross-Model Continuity docs (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `PROJECT_STATE.md`, `TASK_QUEUE.md`, `HANDOFF.md`, `MASTER_PLAN.md`).
- Unified Music Data Layer (`schemas/music.py` v1.0.0 — 23 strict Pydantic v2 models).
- Core configuration & security utilities (`backend/core/config.py`, `backend/core/utils.py`).
- Portable SQLite Project & Media Manager (`backend/project_manager/manager.py`) with read-only originals, SHA-256 integrity checks, analysis cache, backup, and packaging.
- Audio I/O layer (`engines/common/audio_io.py`) with `soundfile` + `ffmpeg` fallback.
- Baseline Music Intelligence Engine (`engines/music_intelligence/librosa_engine.py`).
- Deterministic ground-truth fixture generator (`tests/fixtures/generate_fixtures.py`, 16 fixtures) and Phase 0 benchmark runner (`benchmarks/run_phase0_benchmarks.py`).
- Architecture docs, OSS research, dependency/license/engine matrices, ADRs 0001–0004, `OPUS_RECOVERY_REPORT.md`, `BENCHMARK_REPORT.md`, and `PHASE_0_REPORT.md`.

### Fixed
- Corrected mono-to-stereo +3.01 dB loudness normalization discrepancy in `tests/fixtures/generate_fixtures.py` (`pyloudnorm` error reduced from 3.01 LUFS to 0.000 LUFS).
