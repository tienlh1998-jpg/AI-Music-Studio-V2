# AI Music Studio V2 — Music Intelligence Workstation

Local-first, modular, plugin-based desktop workstation for analyzing, auditing, comparing, repairing, mixing, mastering, and exporting AI-generated music (especially Suno), with Vietnamese & English UI and model-agnostic AI Producer orchestration.

## Status
- **Phase 0 (Research, Environment & Architecture):** VERIFIED — see [PHASE_0_REPORT.md](docs/reports/PHASE_0_REPORT.md) and [BENCHMARK_REPORT.md](docs/reports/BENCHMARK_REPORT.md).
- **Phase 1 (Application Foundation):** Starting next (`T-101`..`T-105`).

## Quick Commands (Windows PowerShell)
```powershell
# Run tests
.\.venv\Scripts\python.exe -m pytest -v

# Regenerate deterministic audio/MIDI fixtures
.\.venv\Scripts\python.exe tests\fixtures\generate_fixtures.py

# Run Phase 0 benchmarks
.\.venv\Scripts\python.exe benchmarks\run_phase0_benchmarks.py
```

## Key Documentation
- [AGENTS.md](AGENTS.md) — Shared rules & cross-model continuity protocol
- [ARCHITECTURE.md](ARCHITECTURE.md) — System architecture
- [MASTER_PLAN.md](MASTER_PLAN.md) — Roadmap & phase exit criteria
- [ENGINE_REGISTRY.md](ENGINE_REGISTRY.md) — Modular engines & license metadata
- [PROJECT_STATE.md](PROJECT_STATE.md) / [TASK_QUEUE.md](TASK_QUEUE.md) / [HANDOFF.md](HANDOFF.md) — Live state
