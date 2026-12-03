# ARCHITECTURE.md — AI Music Studio V2 (Music Intelligence Workstation)

## 1. High-Level System Architecture

```mermaid
flowchart LR
    UI["Desktop Shell (Electron + React/TS/Vite/Tailwind)"]
    API["Local FastAPI Backend (127.0.0.1 + Bearer Token)"]
    PM["Project & Media Manager (SQLite + Read-only Originals)"]
    ER["Engine Registry (Discovery, Capabilities, License, Health)"]
    JM["Job Manager (Priority Queue, SQLite Persistence, Concurrency)"]
    CORE["Core Engines (.venv: librosa, music21, pyloudnorm, SciPy DSP)"]
    ISO["Isolated Workers (envs/separation, envs/asr subprocesses)"]
    EXT["Optional External Tools (FFmpeg CLI, REAPER File-IPC + Lua)"]
    AI["AI Producer Agent (Multi-Provider: OpenAI/Anthropic/Gemini/Ollama)"]

    UI <-->|HTTP/JSON + Audio Stream| API
    API --> PM
    API --> ER
    API --> JM
    API --> AI
    JM --> CORE
    JM --> ISO
    CORE --> EXT
    AI -->|Tool Registry| API
```

## 2. Core Architectural Layers

1. **Desktop UI (`apps/desktop/` — `ADR-0001`):**
   - React + TypeScript + Vite + Tailwind CSS, dark workstation theme default (light optional), Vietnamese (`vi`) & English (`en`) i18n.
   - Packaged via Electron; communicates strictly with local FastAPI backend (`127.0.0.1`).
   - Layout: Top Bar (project, import, save, language/settings, job badge), Left Sidebar (16 modules; unimplemented marked `Planned`), Center Workspace (waveform, analysis, findings, timeline), Right Sidebar (AI Producer Agent & evidence), Bottom Transport (play/pause/stop/seek/loop/volume).
2. **Local Backend (`backend/`):**
   - `backend/core/`: config (`AMS_DATA_DIR` / portable / `%LOCALAPPDATA%/AMS_V2`), thread-safe settings, `safe_join()`, `redact()`, rotating logs.
   - `backend/project_manager/`: portable per-project folders (`project.json` + `project.sqlite` + read-only `media/originals/` + `media/derived/` + `analysis/` cache + `exports/` + `backups/`).
   - `backend/engine_registry/`: metadata-driven registry with health checks, license/weight-license surfacing, env paths, and enable/disable controls.
   - `backend/task_manager/`: persistent SQLite job queue with priority, honest progress callbacks, cancellation, retry, timeout, and separate light/heavy concurrency pools (`ADR-0004`).
   - `backend/api/`: FastAPI loopback server with per-session bearer token authentication, error handling, audio range streaming, and i18n messages.
3. **Unified Music Data Layer (`schemas/music.py`):**
   - 23 strict Pydantic v2 models (`extra="forbid"`).
   - Canonical time coordinate: seconds (`float`) from sample 0 of referenced `AudioVersion`.
   - Every `AnalysisResult` stores provenance (`engine_id`, `engine_version`, `model_version`, `config`, `input_hash`, `cache_key`, `duration_s`, `confidence`, `warnings`, `data`).
4. **Modular Engines (`engines/` — `ADR-0002`, `ADR-0003`):**
   - In-process core engines in `.venv` (permissive licenses only).
   - Heavy ML engines in `envs/<name>/` run as isolated subprocesses so crashes/OOM cannot destabilize the backend and RAM is freed on exit.
5. **AI Producer Agent (`ai/` — Phase 5):**
   - Provider-agnostic adapters (OpenAI, Anthropic, Gemini, Ollama, OpenAI-compatible).
   - Observe -> Plan -> Execute -> Verify -> Report loop with `ADVISOR` / `COPILOT` / `AUTOPILOT` modes and explicit permission boundaries.
   - Secrets stored outside `settings.json` / Git / logs.
6. **External Integrations (`integrations/` — Phase 7):**
   - REAPER Bridge ported from V1's proven 26-command allowlisted File-IPC + Lua ReaScript protocol. Strictly optional.

## 3. Security & Privacy Boundaries

- Loopback-only binding (`127.0.0.1`) + per-session bearer token.
- All file paths validated via `safe_join()`.
- Originals in `media/originals/` are read-only and SHA-256 verified.
- No automatic cloud upload of audio or lyrics without explicit user opt-in (`allow_cloud_upload_audio`, `allow_cloud_upload_lyrics` default `False`).
- External tool arguments passed as argument lists (`subprocess.run([...])`, never `shell=True`).
