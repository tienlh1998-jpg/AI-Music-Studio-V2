# ADR-0001: Desktop Shell Selection (Electron + React/TypeScript/Vite vs Tauri 2 vs PySide6)

- **Status:** Accepted
- **Date:** 2026-12-03
- **Context:** The master directive proposes Tauri 2 + React + TypeScript + Tailwind as the initial desktop option, while explicitly instructing us to evaluate Electron or PySide6 if Tauri is not suitable on the target environment and record an ADR.
  - Measured workstation environment: Windows 11 x64, Node.js `v24.21.0`, npm `12.2.0`, Python `3.12.10`.
  - **Rust (`cargo`, `rustc`) and Visual Studio Build Tools (`vswhere.exe`, MSVC C++ workload) are NOT installed.**
  - Core audio/ML visualizations (`WaveSurfer.js`, `ECharts`, `OpenSheetMusicDisplay`, Canvas, Web Audio API) are web-native libraries.
  - Because the Python ML runtime (PyTorch CPU + ONNX Runtime + librosa) is several hundred MB, Tauri's smaller shell binary (~10 MB vs ~100 MB Electron) has negligible relative impact on total package size.

- **Decision:** Adopt **React + TypeScript + Vite + Tailwind CSS** for the workstation UI, packaged in **Electron** as the desktop shell, communicating with the local Python FastAPI backend over `127.0.0.1` loopback with per-session bearer token authentication.

- **Alternatives Considered:**
  1. **Tauri 2:** Smaller shell binary, native Rust IPC. *Rejected for now* because building Tauri 2 requires installing Rust toolchain + Visual Studio C++ Build Tools (system-wide multi-GB toolchain not present on workstation), creating an immediate build blocker and onboarding friction. Because the UI is pure React + TypeScript + HTTP/WebSocket to local FastAPI, migrating the wrapper from Electron to Tauri 2 later remains straightforward without rewriting the UI.
  2. **PySide6 (used in V1):** Pure Python, no Node.js required. *Rejected* because `WaveSurfer.js`, `OpenSheetMusicDisplay`, `ECharts`, and modern dockable multi-panel DAW layouts are significantly cleaner, faster to iterate, and better supported in Chromium/Web technologies.

- **Consequences:**
  - Immediate buildability and testability using existing Node `v24.21.0` + npm `12.2.0`.
  - Clean separation between UI (`apps/desktop/`) and local backend (`backend/api/`), enabling browser-based dev mode and automated Playwright E2E testing.
  - Larger desktop shell binary (~100 MB), acceptable given the local-first audio/ML payload.
