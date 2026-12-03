# ADR-0003: Permissive-Only Core License Boundary

- **Status:** Accepted
- **Date:** 2026-12-03
- **Context:** Phase 0 OSS license audit (`docs/research/OSS_RESEARCH_REPORT.md`) revealed several prominent audio libraries carry copyleft (GPL/AGPL) or non-commercial (CC-BY-NC) licenses:
  - **AGPL-3.0 + CC-BY-NC-SA:** `essentia` (also lacks Windows wheels).
  - **GPL-3.0:** `spotify/pedalboard`, `sergree/matchering`, `praat-parselmouth`.
  - **GPL-2.0+:** Rubber Band Library / `pyrubberband`.
  - **Unclear / potentially NC weights:** `demucs` (`htdemucs_6s`), `madmom` models, `torchaudio MMS_FA`, `nguyenvulebinh/wav2vec2-base-vietnamese-250h`.
- **Decision:**
  1. The **core `.venv`** and core application code must use **permissive licenses only** (MIT, BSD, ISC, Apache-2.0) plus dynamically linked LGPL (`libsndfile` via `soundfile`).
  2. `pedalboard` and `matchering` were uninstalled from `.venv`. Core DSP (EQ, filtering, compression, limiting, stereo processing, reference matching) will be implemented cleanly on `NumPy` + `SciPy` + `pyloudnorm` (all BSD/MIT).
  3. External CLI/DAW binaries (`ffmpeg`, `REAPER`) are invoked strictly as separate OS processes via documented CLIs / IPC protocols, never linked in-process.
  4. Optional engines with unclear/NC weights (such as `demucs` or community UVR models) live in isolated `envs/` and carry explicit license metadata (`model_weight_license`) in the Engine Registry so users see clear warnings before use.
- **Consequences:** Clean commercial/distribution posture for the core workstation; avoids accidental GPL contamination while preserving extensibility via isolated optional engines.
