# ENVIRONMENT REPORT — AI Music Studio V2

- **Measured At:** 2026-12-03 16:29–16:55 (+07:00)
- **Workspace:** `d:\OLD\AI_Music_Studio_v2`

## 1. Hardware

| Component | Measured Value |
|---|---|
| OS | Microsoft Windows 11 Home Single Language, 64-bit, Version `10.0.26300` |
| CPU | 13th Gen Intel(R) Core(TM) i5-13400 (10 physical cores / 16 logical processors) |
| RAM | 32 GB (`33,235,692 KB` visible; ~8.6 GB free during inspection) |
| GPU | Intel(R) UHD Graphics 730 (Integrated, ~2 GB AdapterRAM, Driver `32.0.101.7088`) |
| NVIDIA CUDA | **NOT AVAILABLE** (`nvidia-smi` and `nvcc` absent) -> **CPU-only mode required** |
| Disk Free | `C:` 741.0 GB free, `D:` 1,823.8 GB free, `E:` 213.9 GB free |

## 2. Installed System Tools

| Tool | Status | Version / Path |
|---|---|---|
| Python | Installed | `3.12.10` (`C:\Users\tienl\AppData\Local\Microsoft\WindowsApps\python.exe`) |
| Node.js | Installed | `v24.21.0` (`C:\Program Files\nodejs\node.exe`) |
| npm | Installed | `12.2.0` |
| Git | Installed | `2.55.0.windows.5` |
| FFmpeg / FFprobe | Installed | `9.0.2-full_build-www.gyan.dev` (on PATH) |
| REAPER | Installed (Portable) | `7.86/x64` at `C:\Users\tienl\AppData\Local\REAPER\reaper.exe` |
| Rust (`cargo`/`rustc`) | **Not Installed** | Absent from PATH and `~/.cargo/bin` |
| Visual Studio Build Tools | **Not Installed** | `vswhere.exe` not found |
| `uv` / `conda` / `pnpm` | Not Installed | — |
| Ollama | Not Installed | Optional local LLM runtime |

## 3. Project Virtual Environments

| Env | Path | Purpose | Key Installed Packages |
|---|---|---|---|
| Core | `.venv/` | Backend API, project mgr, librosa MIR, music theory, MIDI, loudness, DSP | `fastapi 0.165.0`, `uvicorn 0.55.0`, `pydantic 2.14.4`, `numpy 2.5.5`, `scipy 1.18.1`, `soundfile 0.14.0`, `librosa 1.0.1`, `pyloudnorm 0.2.0`, `music21 10.5.2`, `pretty-midi 0.2.11.post0`, `mido 1.3.3`, `pytest 9.2.0`, `httpx 0.29.0`, `psutil 7.2.2` |
| Separation | `envs/separation/` | Isolated PyTorch CPU stem separation | `torch 2.15.0+cpu`, `torchaudio 2.11.1+cpu`, `demucs 4.1.0`, `soundfile 0.14.0`, `numpy 2.5.5` |
| ASR | `envs/asr/` | Isolated CTranslate2 / ONNX speech recognition | `faster-whisper 1.2.1`, `ctranslate2 4.9.1`, `onnxruntime 1.32.0`, `soundfile 0.14.0`, `numpy 2.5.5` |

## 4. Architectural Implications

1. **CPU-First (`ADR-0004`):** No CUDA GPU -> all engines must execute cleanly on 10C/16T CPU with bounded concurrency and memory cleanup.
2. **Electron over Tauri 2 (`ADR-0001`):** Node `v24.21.0` + npm `12.2.0` are ready; Rust & MSVC Build Tools are missing -> React/TS/Vite + Electron builds immediately without system toolchain installation.
3. **REAPER Ready for Phase 7:** Official portable REAPER `7.86/x64` is already present and previously verified in V1.
