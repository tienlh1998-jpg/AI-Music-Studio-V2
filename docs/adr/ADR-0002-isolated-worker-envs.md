# ADR-0002: Isolated Python Worker Environments for Heavy/ML Engines

- **Status:** Accepted
- **Date:** 2026-12-03
- **Context:** Audio and ML libraries have frequent version and binary conflicts on Windows + Python 3.12 (e.g., `librosa 1.0.1` requires Python ≥3.12, `basic-pitch 0.4.0` expects `tensorflow<2.15.1` which has no cp312 wheel, `WhisperX` pins `torch~=2.8`, `demucs` pulls `torch`, `faster-whisper` pulls `ctranslate2` + `onnxruntime`). Installing everything into one Python environment causes dependency hell and fragile upgrades.
- **Decision:** Split runtimes into:
  1. **Core environment (`.venv`):** FastAPI, Pydantic, SQLite, NumPy, SciPy, SoundFile, librosa, pyloudnorm, music21, pretty_midi, mido, pytest, httpx, psutil. Strictly permissive licenses (`ADR-0003`).
  2. **Isolated engine environments (`envs/<group>/`):**
     - `envs/separation`: PyTorch CPU + torchaudio + demucs (and later `audio-separator`, `beat_this`).
     - `envs/asr`: faster-whisper + CTranslate2 + onnxruntime (and later PhoWhisper CT2).
     - Additional isolated envs as needed (e.g., `envs/transcription` for `basic-pitch --no-deps` ONNX).
  - Heavy engines are invoked as **separate OS subprocesses** by the Job Manager, communicating structured JSON progress/results via stdout/files so UI and API threads never block and crashed workers cannot take down the backend.
- **Alternatives Considered:** Single monolithic `.venv` (rejected: dependency conflicts and crash blast radius).
- **Consequences:** Slightly higher disk footprint (~1.5–3 GB across envs; workstation has >1,800 GB free on `D:`), dramatically higher reliability, clean cancellation via process termination, and independent engine upgrades.
