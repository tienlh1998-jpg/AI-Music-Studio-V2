# THIRD_PARTY_LICENSES.md

AI Music Studio V2 uses the following third-party open-source packages in its core and optional isolated worker environments. Full license texts are shipped with each installed package's `dist-info/licenses/` or `node_modules/` metadata.

## Core Python Packages (Permissive + Dynamic LGPL)
- **FastAPI, Pydantic, pyloudnorm, pretty-midi, mido, pytest**: MIT License
- **NumPy, SciPy, music21, Uvicorn, httpx, psutil, python-soundfile**: BSD-3-Clause License
- **librosa**: ISC License
- **libsndfile** (bundled dynamic library via `soundfile`): LGPL-2.1-or-later

## Isolated Worker Packages
- **PyTorch (`torch`), torchaudio**: BSD-3-Clause / BSD-2-Clause
- **faster-whisper, CTranslate2, onnxruntime**: MIT License
- **demucs** (optional): MIT License (code); model weights have unclear/research-restricted provenance per upstream README — not bundled in this repository.

## External Tools (Not Bundled)
- **FFmpeg / FFprobe**: Invoked as separate OS subprocesses when present on PATH.
- **REAPER**: Independently installed commercial DAW; optional integration via documented ReaScript Lua APIs.
