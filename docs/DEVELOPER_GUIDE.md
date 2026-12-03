# DEVELOPER GUIDE — AI Music Studio V2

## 1. Repository Layout
- `schemas/music.py`: Unified Music Data Layer (23 strict Pydantic v2 models, `extra="forbid"`).
- `backend/`: `core/` (config, utils, i18n), `project_manager/` (portable SQLite projects), `engine_registry/`, `task_manager/` (persistent SQLite job queue), `services/`, `api/` (FastAPI loopback server).
- `engines/`: modular engines — `common/audio_io.py`, `music_intelligence/`, `music_theory/`, `vocal/`, `separation/`, `comparison/`, `vietnamese/`, `editing/`, `dsp/`, `composition/`, `experimental/`.
- `ai/`: multi-provider adapters (`providers/`), allowlisted `tools/`, and `agents/producer.py`.
- `integrations/`: `suno/` (prompt builder & regen planner), `reaper/` (detector & `.rpp` + marker exporter).
- `apps/desktop/`: Electron + React 19 + TypeScript + Vite 6 workstation UI.
- `tests/`: deterministic ground-truth audio/MIDI fixtures (`tests/fixtures/generate_fixtures.py`), unit tests (`tests/unit/`), and integration tests (`tests/integration/`).

## 2. Adding a New Engine
1. Implement your engine under `engines/<domain>/` with explicit `ENGINE_ID`, `ENGINE_VERSION`, and pure Python/NumPy or isolated subprocess execution (`ADR-0002`).
2. Verify license compliance against `ADR-0003` (core `.venv` is permissive-only: MIT/BSD/ISC/Apache-2.0).
3. Register an `EngineSpec` in `backend/engine_registry/registry.py` with a real `health_check`.
4. Register a job handler in `backend/services/analysis_service.py` (`pool="light"` or `"heavy"`) and store results as UMDL `AnalysisResult` keyed by `cache_key(sha256, engine_id, engine_version, config)`.
5. Add real-audio tests under `tests/` (never mock away engine execution to claim it works).

## 3. Verification Commands
```powershell
# Full unit & integration test suite
.\.venv\Scripts\python.exe -m pytest -v

# Security, license & git hygiene audit
.\.venv\Scripts\python.exe scripts\audit_release.py

# Desktop TypeScript + Vite production build
cd apps\desktop; npm run build
```
