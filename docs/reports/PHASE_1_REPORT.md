# PHASE 1 REPORT — Application Foundation

- **Ngày hoàn tất:** 2026-12-03
- **Trạng thái:** **DONE / VERIFIED** (Core Backend + Engine Registry + Job Manager + React/TS/Vite/Electron Shell built & tested; Electron binary postinstall requires explicit `npm install-scripts approve electron` on npm 12)

## Objectives
Xây dựng nền tảng ứng dụng hoàn chỉnh: Engine Registry, Job Manager có SQLite persistence, FastAPI Local Backend (loopback + bearer auth + i18n vi/en + audio streaming + real analysis job), và Desktop Workstation UI (React + TypeScript + Vite + Electron shell).

## Implementation Summary
1. **Engine Registry (`backend/engine_registry/registry.py`):** Quản lý 8 engine (core `.venv`, isolated `envs/separation` & `envs/asr`, external `ffmpeg` & `REAPER`), khai báo đầy đủ ID, version, capabilities, I/O schema, hardware/runtime requirements, code license, model weight license warnings, enable/disable và health check thực tế.
2. **Job Manager (`backend/task_manager/manager.py`):** Hàng đợi có SQLite persistence (`jobs.sqlite`), priority, 2 pool concurrency riêng (`light=2`, `heavy=1` theo `ADR-0004`), honest progress reporting, cooperative cancellation, retry, timeout và phục hồi orphan jobs khi khởi động lại.
3. **Analysis Service (`backend/services/analysis_service.py`):** Kết nối thật `librosa_engine` + `pyloudnorm` + clipping + stereo correlation với analysis cache theo `(sha256, engine_id, engine_version, config)` và lưu chuẩn UMDL `AnalysisResult`.
4. **FastAPI Local Backend (`backend/api/app.py`, `backend/core/i18n.py`):** Chỉ bind `127.0.0.1`, xác thực per-session bearer token, hỗ trợ song ngữ `vi`/`en`, CRUD dự án, import/upload/stream audio, kích hoạt job phân tích thật, chẩn đoán engine và xử lý lỗi chuẩn HTTP (400/401/403/404).
5. **Desktop Shell (`apps/desktop/`):** React 19 + TypeScript + Vite 6 + Electron preload/main (`contextIsolation: true`, `sandbox: true`), giao diện Dark/Light Workstation với đầy đủ 16 mục sidebar (các module chưa làm đánh dấu `Planned` trung thực), Transport bar phát audio thật, màn hình Overview, Library, Music Intelligence, Engine Manager, Settings.

## Files Created
- `backend/engine_registry/{__init__.py,registry.py}`
- `backend/task_manager/{__init__.py,manager.py}`
- `backend/services/{__init__.py,analysis_service.py}`
- `backend/api/{__init__.py,app.py}`
- `backend/core/i18n.py`
- `apps/desktop/{package.json,tsconfig.json,vite.config.ts,index.html,electron/{main.cjs,preload.cjs},src/{main.tsx,api.ts,styles.css,App.tsx}}`
- `scripts/launch.ps1`, `requirements/core.lock.txt`
- `tests/unit/{test_engine_registry.py,test_task_manager.py}`, `tests/integration/test_api.py`

## Dependencies Installed
- `.venv`: bổ sung `python-multipart` (Apache-2.0) cho endpoint upload file. Đã xuất lockfile 78 packages tại `requirements/core.lock.txt`.
- `apps/desktop`: `react 19`, `react-dom 19`, `vite 6.4.6`, `typescript 5.7.2`, `@vitejs/plugin-react`, `electron 35.7.5` (lockfile `package-lock.json`).

## Commands & Tests Executed
- `.\.venv\Scripts\python.exe -m pytest -v` -> **9/9 PASSED in 14.01s**
  - `tests/integration/test_api.py::test_api_auth_projects_import_real_analysis_and_errors` PASSED (auth 401/200, i18n vi/en, project CRUD, real WAV import & stream, real librosa+pyloudnorm analysis job, cache hit verified)
  - `tests/unit/test_engine_registry.py` PASSED
  - `tests/unit/test_task_manager.py` PASSED (progress, retry, cancel, timeout, error, SQLite persistence)
  - `tests/unit/test_recovered_core.py` (6 tests) PASSED
- `cd apps/desktop; npm run build` -> **PASSED (`tsc && vite build` in 581ms, 0 errors)**
- Live server smoke test `python -m backend.api.app` -> `GET http://127.0.0.1:18765/health` -> **200 OK**

## Known Issues & Limitations
- **npm 12 `allowScripts` security policy:** `electron@35.7.5` postinstall script (tải binary Electron) bị npm 12 chặn mặc định; người dùng cần chạy `cd apps/desktop; npm install-scripts approve electron` nếu muốn mở trực tiếp cửa sổ Electron, hoặc chạy `npm run dev` trong trình duyệt.
- Chưa có WaveSurfer.js waveform canvas và MIDI export trong UI (thuộc Phase 2 — `T-201`, `T-202`).

## Security & License Notes
- Backend chỉ bind `127.0.0.1` với bearer token sinh ngẫu nhiên mỗi phiên.
- Electron chạy `contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`.
- Toàn bộ dependency mới đều permissive (MIT/Apache-2.0/BSD).

## Next Tasks (Phase 2 — Core Music Intelligence)
- `T-201`: Nâng cấp `librosa_engine` (sửa adaptive structure window & modulation weighting), thêm MIDI export từ melody/chords, thêm endpoint API MIDI export & spectrogram/waveform peaks.
- `T-202`: Tích hợp WaveSurfer.js + biểu đồ energy/chords/key vào UI Music Intelligence.
- Sau Phase 2 -> Phase 3 (Stem Separation + Vocal Doctor) & Phase 4 (Music Theory Doctor).
