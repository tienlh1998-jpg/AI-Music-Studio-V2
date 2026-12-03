# DEPENDENCY MATRIX — AI Music Studio V2

Verified on **Windows 11 x64, Python 3.12.10, CPU-only** (2026-12-03).

## Core Environment (`.venv`)

| Package | Pinned Version | Python 3.12 | Win x64 Wheel | License | Status |
|---|---|---|---|---|---|
| `fastapi` | `0.165.0` | Yes | Pure Py | MIT | Installed & Verified |
| `uvicorn` | `0.55.0` | Yes | Pure Py | BSD-3 | Installed & Verified |
| `pydantic` | `2.14.4` | Yes | cp312 | MIT | Installed & Verified |
| `numpy` | `2.5.5` | Yes | cp312 | BSD-3 | Installed & Verified |
| `scipy` | `1.18.1` | Yes | cp312 | BSD-3 | Installed & Verified |
| `soundfile` | `0.14.0` | Yes | Win DLL | BSD-3 (LGPL DLL) | Installed & Verified |
| `librosa` | `1.0.1` | Yes (≥3.12) | Pure Py (+numba) | ISC | Installed & Verified |
| `pyloudnorm` | `0.2.0` | Yes | Pure Py | MIT | Installed & Verified |
| `music21` | `10.5.2` | Yes (≥3.11) | Pure Py | BSD-3 | Installed & Verified |
| `pretty-midi` | `0.2.11.post0` | Yes | Pure Py | MIT | Installed & Verified |
| `mido` | `1.3.3` | Yes | Pure Py | MIT | Installed & Verified |
| `psutil` | `7.2.2` | Yes | cp312 | BSD-3 | Installed & Verified |
| `pytest` | `9.2.0` | Yes | Pure Py | MIT | Installed & Verified |
| `httpx` | `0.29.0` | Yes | Pure Py | BSD-3 | Installed & Verified |

## Isolated Worker Environments (`envs/`)

| Env | Package | Version | Win x64 Wheel | License | Status |
|---|---|---|---|---|---|
| `envs/separation` | `torch` | `2.15.0+cpu` | cp312 CPU | BSD-3 | Installed & Smoke-tested |
| `envs/separation` | `torchaudio` | `2.11.1+cpu` | cp312 CPU | BSD-2 | Installed & Smoke-tested |
| `envs/separation` | `demucs` | `4.1.0` | Pure Py | MIT code / weights unclear | Installed & Smoke-tested |
| `envs/asr` | `faster-whisper` | `1.2.1` | Pure Py | MIT | Installed & Smoke-tested |
| `envs/asr` | `ctranslate2` | `4.9.1` | cp312 | MIT | Installed & Smoke-tested |
| `envs/asr` | `onnxruntime` | `1.32.0` | cp312 | MIT | Installed & Smoke-tested |

## Probed & Incompatible (Empirical Logs in `docs/research/install_probes/`)

| Package | Probe Exit | Failure Reason on Win11 + Py3.12 | Disposition |
|---|---|---|---|
| `essentia` | `1` | No Windows wheels; wheel build fails (`IndexError`) | **Rejected** (also AGPL + NC) |
| `madmom` | `1` | 2018 source-only tarball; `ModuleNotFoundError: Cython` | **Replaced** (`beat_this` + librosa) |
| `basic-pitch` | `1` | Pulls TF `<2.15.1` -> builds legacy numpy -> `No module named 'distutils'` | **Deferred** (isolated `--no-deps` ONNX env if needed) |
