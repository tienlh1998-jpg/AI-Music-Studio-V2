# MASTER_PLAN.md — AI Music Studio V2 (Music Intelligence Workstation)

## Vision

Local-first, modular, plugin-based Windows desktop workstation (`AMS V2`) for producing, analyzing, auditing, repairing, comparing, mixing, mastering, and exporting AI-generated music (especially Suno), with Vietnamese + English UI and model-agnostic AI Producer orchestration.

## Priority Tiers

- **P0 (Core & MVP Foundation):** Project Management, Audio Import & Playback, Unified Music Data Layer (UMDL), Music Intelligence Engine, Music Theory Doctor, Engine Registry, Job Management.
- **P1 (MVP Complete):** Stem Separation Studio, Vocal Doctor, Reference & Comparison Lab, Suno Production Studio, AI Producer Agent (multi-provider, Advisor/Copilot/Autopilot).
- **P2 (Post-Production & Vietnamese):** Vietnamese Vocal Intelligence, Audio Editor, REAPER Integration (porting proven V1 File-IPC + Lua bridge), AI Mixing Studio, AI Mastering Studio.
- **P3 (Composition & Polish):** AI Composer & Songwriting Studio, Experimental Music Lab, Production Hardening & Windows Packaging.

## Development Phases & Exit Criteria

| Phase | Scope | Exit Criteria | Status |
|---|---|---|---|
| **Phase 0** | Environment audit, OSS research, license/dependency matrices, smoke tests & benchmarks, UMDL schema, architecture, ADRs, continuity protocol | Real smoke tests & benchmarks executed on local CPU; all Phase 0 docs & ADRs committed | IN_PROGRESS |
| **Phase 1** | App foundation: Engine Registry, Job Manager, FastAPI loopback backend (auth, i18n, health), Desktop Shell (Electron + React/TS/Vite), unit & integration tests | Desktop app opens, connects to backend, creates/reopens project, imports audio, runs real job, handles errors | PENDING |
| **Phase 2** | Core Music Intelligence: playback, waveform, BPM/beat/key/chords/melody/bass/structure, analysis cache, MIDI export, visualizations | Real audio analyzed end-to-end with cached UMDL output & interactive visualization | PENDING |
| **Phase 3** | Stem Separation (`demucs` / `audio-separator` isolated worker) & Vocal Doctor (`pYIN`, pitch/vibrato/timing, stem bleed/reconstruction audit) | Stems separated & vocal analyzed on real audio with quality metrics | PENDING |
| **Phase 4** | Music Theory Doctor: Roman numerals, harmony/melody/bass compatibility, dissonance vs intentional tension classification, evidence timeline, auditioning, regression tests | Detects injected anomalies in ground-truth fixtures while minimizing false positives on valid music | PENDING |
| **Phase 5** | AI Producer Agent & Suno Production Studio + Comparison Lab (loudness-matched A/B, multi-version ranking, prompt optimization) — **Usable MVP** | Import multiple Suno versions, analyze, compare, receive grounded improvement suggestions | PENDING |
| **Phase 6** | Vietnamese Vocal Intelligence: Vietnamese ASR (PhoWhisper/faster-whisper), alignment baseline, syllable/tone research & honest benchmark | Measured accuracy, failure cases, and uncertainty documented | PENDING |
| **Phase 7** | Non-destructive Multitrack Audio Editor & REAPER Bridge (reusing V1 File-IPC + Lua protocol) | Edit or round-trip project & theory markers to REAPER 7.86 | PENDING |
| **Phase 8** | AI Mixing & Mastering Studio (permissive SciPy/NumPy DSP chain, LUFS, true peak, reference matching, A/B, bypass/rollback) | Real rendered output measured before/after, no unintended clipping | PENDING |
| **Phase 9** | AI Composer & Experimental Music Lab (lyrics, chords, melody, MIDI, MusicXML, OSMD, piano roll, algorithmic) | Generate, edit, play, and export real MIDI/MusicXML | PENDING |
| **Phase 10** | Production Hardening, Security/License Audit, Profiling, Docs & Windows Installer | Verified release build, docs, and final verification report | PENDING |
