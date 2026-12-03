# PHASE 2 REPORT — Core Music Intelligence

- **Ngày hoàn tất:** 2026-12-03
- **Trạng thái:** **DONE / VERIFIED**

## Objectives
Hoàn thiện đường ống phân tích âm nhạc cốt lõi chạy 100% local: khắc phục giới hạn structure segmentation ở Phase 0, bổ sung waveform peaks cache API, MIDI export thực tế (`pretty_midi`), và tích hợp giao diện Waveform tương tác + Energy Curve + Click-to-seek trên Chords Timeline.

## Implementation Summary
1. **Adaptive Structure Segmentation (`engines/music_intelligence/librosa_engine.py`):** Cải tiến `segment_structure()` dùng adaptive kernel `L` và `wait` theo độ dài bản nhạc kết hợp chuẩn hóa z-score cho RMS energy → tách chính xác ranh giới đoạn A/B trên `structure_AB.wav` (17s, ranh giới thực `8.5s`).
2. **Waveform Peaks Engine & Cache (`compute_waveform_peaks` + `GET /projects/{pid}/versions/{vid}/waveform`):** Tính envelope min/max vectorized bằng NumPy, lưu cache JSON theo `(sha256, bins)`.
3. **Multi-track MIDI Export (`engines/music_intelligence/midi_export.py` + `POST /projects/{pid}/versions/{vid}/export-midi`):** Xuất 3 track thực tế (`Chords`, `Melody`, `Bass`) kèm tempo map sang `.mid` và cho tải qua endpoint an toàn (`safe_join`).
4. **Interactive Workstation Visualization (`apps/desktop/src/components/WaveformView.tsx` & `App.tsx`):**
   - Canvas Waveform có playhead đồng bộ `<audio>`, lớp tô màu section, dải hợp âm bên dưới và click-to-seek.
   - Biểu đồ Energy Curve (RMS dB).
   - Nút `Export MIDI` và click-to-audition từng hợp âm trên Chords Timeline.

## Tests & Verification
- `.\.venv\Scripts\python.exe -m pytest tests/integration/test_music_intelligence.py -v` -> **2/2 PASSED (`31.07s`)**
  - `test_structure_ab_detects_boundary` PASSED (phát hiện ranh giới quanh `8.5s ± 2.5s`)
  - `test_waveform_peaks_and_midi_export_via_api` PASSED (400-bin peaks cached, file `.mid` đọc lại được bằng `pretty_midi` với ≥2 tracks và ≥16 notes)
- `cd apps/desktop; npm run build` -> **PASSED (`552ms`, 0 lỗi TypeScript)**

## Known Limitations
- Melody extraction vẫn là baseline đơn âm `pYIN` (đã ghi warning rõ trong output; tách stem ở Phase 3 sẽ cải thiện độ chính xác trên bản mix dày).

## Next Tasks
- Chuyển sang **P0: Music Theory Doctor (`T-400`)** — Rule engine nhạc lý chuyên sâu, Roman numeral, kiểm tra tương thích vocal/melody–chord & bass–chord, phân biệt lỗi kỹ thuật với tension hợp lệ, kèm audition theo timestamp.
