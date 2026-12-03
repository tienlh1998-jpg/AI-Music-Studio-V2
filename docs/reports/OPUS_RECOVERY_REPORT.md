# OPUS RECOVERY REPORT — AI Music Studio V2

- **Ngày thực hiện phục hồi:** 2026-12-03 16:51–16:58 (+07:00)
- **Model khởi tạo trước:** Claude Opus 5.5 (bị gián đoạn do hết third-party quota)
- **Model tiếp quản:** Gemini 4 Neon
- **Workspace:** `d:\OLD\AI_Music_Studio_v2`

---

## 1. Existing Implementation (Đã phục hồi từ Opus)

| File | Dòng / Trạng thái | Ghi chú kiểm tra |
|---|---|---|
| `backend/core/config.py` | Hoàn chỉnh (core) | Quản lý đường dẫn (`AMS_DATA_DIR`, portable mode, `%LOCALAPPDATA%/AMS_V2`), thread-safe `Settings` JSON, chặn unknown key và chặn lưu `api_key`. |
| `backend/core/utils.py` | Hoàn chỉnh (core) | `new_id`, `sha256_file`, `stable_hash`, `cache_key`, `safe_join` (chống path traversal), `slugify` (hỗ trợ tiếng Việt `đ`/`Đ`), `redact` (che API keys), `RotatingFileHandler`. |
| `backend/project_manager/manager.py` | Hoàn chỉnh (core) | `Project` & `ProjectManager` dùng SQLite + `project.json` di động, import nguyên bản read-only + SHA-256 + deduplicate, derived versions, lyrics/prompts/version_links, analysis cache, backup zip & portable package zip. |
| `schemas/music.py`, `schemas/__init__.py` | Hoàn chỉnh (v1.0.0) | 23 Pydantic v2 models (`extra="forbid"`), hệ quy chiếu thời gian thống nhất (giây tính từ sample 0), `FindingCategory` (6 mức), `AnalysisResult` có đầy đủ provenance. |
| `engines/common/audio_io.py` | Hoàn chỉnh (core) | `probe`, `load` (stereo/mono + resample `scipy.signal.resample_poly`), `save` (WAV/FLAC qua `soundfile`, MP3 qua `ffmpeg` CLI fallback). |
| `engines/music_intelligence/librosa_engine.py` | Baseline hoạt động | HPSS, onsets, tempo + candidates, beats, meter/downbeat heuristic, global/local key (Krumhansl), Viterbi chords, chromagram, mel spectrogram, energy curve, structure segmentation, monophonic melody & bassline (pYIN). |
| `tests/fixtures/generate_fixtures.py` | Hoàn chỉnh (1 lỗi đã sửa) | Tạo 16 fixture audio/MIDI có ground truth xác định (`ground_truth.json`). |
| `docs/research/OSS_RESEARCH_REPORT.md` | Hoàn chỉnh | Báo cáo nghiên cứu OSS chi tiết kèm nguồn GitHub/PyPI/HF API. |
| `docs/research/install_probes/*` | Hoàn chỉnh | Kết quả probe thực tế trên Win11 + Py3.12 cho `essentia`, `madmom`, `basic-pitch`. |

## 2. Verified Functionality (Đã kiểm thử thực tế)

Chạy `pytest tests/unit/test_recovered_core.py -v` (không dùng mock cho audio engine): **6/6 PASSED** (`43.25s`, gồm Numba JIT lần đầu):

- `test_settings_persistence_and_validation`: PASSED
- `test_utils_security_and_helpers`: PASSED (chống path traversal Windows, redact API key, slugify tiếng Việt, hash/cache_key)
- `test_umdl_schemas_validation_and_roundtrip`: PASSED (23 models, `extra="forbid"`, JSON roundtrip)
- `test_audio_io_probe_load_resample_save`: PASSED (WAV, FLAC, MP3 qua FFmpeg thực tế)
- `test_project_manager_lifecycle_and_integrity`: PASSED (import read-only, SHA-256, duplicate detection, derived version, lyrics/prompts/links, analysis cache, backup/portable zip)
- `test_librosa_engine_real_fixtures`: PASSED (click 120 BPM, C major I-V-vi-IV, vocal contour pYIN)

## 3. Broken / Bug Found & Fixed

1. **Lỗi +3.01 dB trong `tests/fixtures/generate_fixtures.py` (ĐÃ SỬA):**
   - *Nguyên nhân:* Code cũ chuẩn hóa loudness trên tín hiệu **mono** rồi stack thành **stereo** (`np.stack([yy, yy], axis=1)`), làm loudness thực tế tăng thêm $+3.0103$ dB (được phát hiện nhờ benchmark `pyloudnorm`: đo `-19.99` thay vì `-23.00` LUFS).
   - *Khắc phục:* Chuẩn hóa `pyloudnorm` trực tiếp trên mảng stereo trước khi ghi file và lưu `ground_truth.json`.
2. **Thiếu `__init__.py` và `pyproject.toml` (ĐÃ BỔ SUNG):**
   - Bổ sung `pyproject.toml` và `__init__.py` cho `backend/`, `backend/core/`, `backend/project_manager/`, `engines/`, `engines/common/`, `engines/music_intelligence/`.
3. **Thiếu `.gitignore` và toàn bộ file Continuity (ĐÃ TẠO & COMMIT):**
   - Đã tạo `.gitignore`, `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `PROJECT_STATE.md`, `TASK_QUEUE.md`, `HANDOFF.md`, `MASTER_PLAN.md` và commit checkpoint đầu tiên (`ae37ff8`).

## 4. Incomplete Functionality (Chưa triển khai lúc tiếp quản)

- Chưa có Engine Registry (`backend/engine_registry/`), Job Manager (`backend/task_manager/`), FastAPI backend (`backend/api/`), Desktop UI (`apps/desktop/`).
- Chưa có các tài liệu hoàn tất Phase 0 (`ENVIRONMENT_REPORT.md`, `BENCHMARK_REPORT.md`, `ARCHITECTURE.md`, `ENGINE_REGISTRY.md`, ADRs, `PHASE_0_REPORT.md`).
- Các giới hạn baseline đo được ở `librosa_engine.py`:
  - `segment_structure()` có cửa sổ `wait=16` (8s) nên không tách được clip ngắn 17s (`structure_AB.wav`) — cần tinh chỉnh adaptive window ở Phase 2.
  - `local_keys()` trên `modulation_C_to_D.wav` nhận nhầm đoạn sau thành `G major` thay vì `D major` do trùng hợp âm chung — cần cải thiện/kết hợp chord progression ở Phase 2/4.

## 5. Dependency Status

- `.venv`: Sạch, 100% giấy phép permissive (`fastapi`, `uvicorn`, `pydantic`, `numpy`, `scipy`, `soundfile`, `librosa`, `pyloudnorm`, `music21`, `pretty-midi`, `mido`, `psutil`, `pytest`, `httpx`). Opus đã gỡ `pedalboard` & `matchering` (GPL-3.0).
- `envs/separation`: `torch 2.15.0+cpu`, `torchaudio 2.11.1+cpu`, `demucs 4.1.0` — smoke test OK.
- `envs/asr`: `faster-whisper 1.2.1`, `ctranslate2 4.9.1`, `onnxruntime 1.32.0` — smoke test OK.
- Install probes thất bại có bằng chứng: `essentia` (`exit=1`, không có wheel Windows), `madmom` (`exit=1`, thiếu Cython), `basic-pitch` (`exit=1`, thiếu `distutils` khi kéo TF cũ trên Py3.12).

## 6. Known Blockers

- **Không có NVIDIA CUDA GPU** -> Chạy CPU-only (`ADR-0004`).
- **Không có Rust / VS Build Tools** -> Chọn Electron + React/TS/Vite thay cho Tauri 2 (`ADR-0001`).

## 7. Next Tasks

1. Hoàn tất `BENCHMARK_REPORT.md`, `ARCHITECTURE.md`, `ENGINE_REGISTRY.md`, `PRODUCT_REQUIREMENTS.md`, `PHASE_0_REPORT.md` và commit kết thúc Phase 0 (`T-005`).
2. Triển khai Phase 1: Engine Registry (`T-101`), Job Manager (`T-102`), FastAPI Backend (`T-103`), Desktop Shell (`T-104`), kiểm thử tích hợp & `PHASE_1_REPORT.md` (`T-105`).
