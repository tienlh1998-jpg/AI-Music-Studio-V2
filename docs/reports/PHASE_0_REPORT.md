# PHASE 0 REPORT — Research, Environment & Architecture

- **Ngày hoàn tất:** 2026-12-03
- **Trạng thái:** **DONE / VERIFIED** (đạt toàn bộ Exit Criteria của Phase 0)

## Objectives
Kiểm tra phần cứng/phần mềm thực tế, nghiên cứu các thư viện mã nguồn mở & giấy phép, chạy probe cài đặt & smoke test/benchmark trên phần cứng thật, thiết kế kiến trúc tổng thể + Unified Music Data Layer (UMDL), và thiết lập giao thức tiếp quản đa model AI.

## Implementation Summary
1. Phục hồi toàn bộ 9 file của Claude Opus 5.5 sau gián đoạn quota (`OPUS_RECOVERY_REPORT.md`), bổ sung `pyproject.toml`, `__init__.py`, `.gitignore`.
2. Phát hiện và sửa lỗi chuẩn hóa loudness mono→stereo (+3.01 dB) trong `tests/fixtures/generate_fixtures.py`.
3. Xác minh thực tế 7 module nền tảng bằng bộ test `pytest` không mock (`6/6 PASSED`) và benchmark trên 16 fixture audio/MIDI có ground truth.
4. Hoàn tất toàn bộ tài liệu kiến trúc, ma trận dependency/license/engine, 4 ADR và hệ thống Continuity (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `PROJECT_STATE.md`, `TASK_QUEUE.md`, `HANDOFF.md`, `MASTER_PLAN.md`).

## Files Created / Modified
- Root: `.gitignore`, `pyproject.toml`, `README.md`, `CHANGELOG.md`, `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `PROJECT_STATE.md`, `TASK_QUEUE.md`, `HANDOFF.md`, `MASTER_PLAN.md`, `ARCHITECTURE.md`, `ENGINE_REGISTRY.md`, `THIRD_PARTY_LICENSES.md`
- Code: `schemas/{__init__.py,music.py}`, `backend/{__init__.py,core/{__init__.py,config.py,utils.py},project_manager/{__init__.py,manager.py}}`, `engines/{__init__.py,common/{__init__.py,audio_io.py},music_intelligence/{__init__.py,librosa_engine.py}}`
- Tests & Benchmarks: `tests/fixtures/generate_fixtures.py`, `tests/unit/test_recovered_core.py`, `benchmarks/run_phase0_benchmarks.py`, `benchmarks/phase0_results.json`
- Docs & ADRs: `docs/adr/ADR-0001..0004`, `docs/research/{OSS_RESEARCH_REPORT,ENGINE_COMPARISON_MATRIX,DEPENDENCY_MATRIX,LICENSE_MATRIX}.md`, `docs/architecture/PRODUCT_REQUIREMENTS.md`, `docs/reports/{ENVIRONMENT_REPORT,OPUS_RECOVERY_REPORT,BENCHMARK_REPORT,PHASE_0_REPORT}.md`

## Dependencies Installed
- `.venv`: `fastapi 0.165.0`, `uvicorn 0.55.0`, `pydantic 2.14.4`, `numpy 2.5.5`, `scipy 1.18.1`, `soundfile 0.14.0`, `librosa 1.0.1`, `pyloudnorm 0.2.0`, `music21 10.5.2`, `pretty-midi 0.2.11.post0`, `mido 1.3.3`, `psutil 7.2.2`, `pytest 9.2.0`, `httpx 0.29.0` (đã gỡ `pedalboard` & `matchering` vì GPL-3.0).
- `envs/separation`: `torch 2.15.0+cpu`, `torchaudio 2.11.1+cpu`, `demucs 4.1.0`, `soundfile 0.14.0`.
- `envs/asr`: `faster-whisper 1.2.1`, `ctranslate2 4.9.1`, `onnxruntime 1.32.0`, `soundfile 0.14.0`.

## Commands & Tests Executed
- `.\.venv\Scripts\python.exe tests\fixtures\generate_fixtures.py` -> **PASSED** (16 fixtures + `ground_truth.json`)
- `.\.venv\Scripts\python.exe -m pytest tests/unit/test_recovered_core.py -v` -> **6/6 PASSED**
- `.\.venv\Scripts\python.exe benchmarks\run_phase0_benchmarks.py` -> **PASSED** (kết quả tại `benchmarks/phase0_results.json`)

## Benchmark Highlights
- `librosa_engine`: Click 60/90/120 BPM sai số 0.09–2.55 BPM; C major I-V-vi-IV nhận đúng key `C major` và **100% frame chord accuracy**; pYIN nhận chính xác `+40.0 cents` detune.
- `pyloudnorm`: sai số **`0.000 LUFS`** trên cả `-23` và `-14` LUFS; clipping & stereo phase `-1.0` chính xác tuyệt đối.
- `music21 + pretty_midi`: khớp 100% MIDI và Roman numeral `['I', 'V', 'vi', 'IV']` trong `0.023s`.
- `envs/asr` & `envs/separation`: khởi chạy subprocess sạch, `OK`.

## Known Issues & Limitations
- CPU-only (Intel i5-13400, không có CUDA).
- Không có Rust/MSVC -> chọn Electron + React/TS/Vite thay Tauri 2 (`ADR-0001`).
- `essentia`, `madmom`, `basic-pitch` (default) cài đặt thất bại trên Win11 + Py3.12 (đã ghi log).
- `librosa_engine.segment_structure` và `local_keys` có giới hạn trên clip ngắn/modulation — sẽ cải thiện ở Phase 2.

## Security & License Notes
- Core `.venv` 100% permissive + LGPL DLL (`libsndfile`). Không có GPL/AGPL hay model CC-BY-NC trong core.
- Chưa commit secrets, media hay model weights.

## Current Status & Next Tasks
- **Phase 0: VERIFIED.**
- Chuyển ngay sang **Phase 1 — Application Foundation**: `T-101` (Engine Registry), `T-102` (Job Manager), `T-103` (FastAPI Backend), `T-104` (Desktop Shell), `T-105` (Phase 1 Verification & Report).
