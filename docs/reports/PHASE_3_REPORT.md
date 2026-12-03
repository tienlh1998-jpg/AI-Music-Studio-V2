# PHASE 3 REPORT — Stem Separation Studio & Vocal Doctor (P1)

- **Ngày hoàn tất:** 2026-12-03
- **Trạng thái:** **DONE / VERIFIED**

## Objectives
Xây dựng **Vocal Doctor** (phân tích cao độ, vibrato, độ ổn định, sibilance, detune trong ngữ cảnh biểu cảm) và **Stem Separation Studio** (chạy Demucs trong subprocess cô lập `envs/separation`, báo cáo tiến độ/hủy tác vụ trung thực, kiểm định khách quan reconstruction SNR & cross-stem bleed).

## Implementation Summary
1. **Vocal Doctor (`engines/vocal/doctor.py` — `vocal.pyin_doctor` v0.1.0):**
   - Dùng `librosa.pyin` + `scipy` bandpass filter đo F0, dải giọng (`min/max MIDI`, span), tỷ lệ voiced/pause, sibilance ratio (5–10 kHz vs 0.3–3 kHz), clipping.
   - Phân đoạn nốt chịu rung giọng (±50 cents), tính vibrato bằng FFT zero-padded (3.8–8.5 Hz), tính độ lệch cao độ trung vị (tách biệt vibrato khỏi lỗi lệch cao độ), và chỉ gắn cảnh báo chỉnh cao độ cho nốt lệch kéo dài (`|offset| >= 25 cents`, `>= 0.25s`).
2. **Stem Separation Runner & Quality Auditor (`engines/separation/{worker.py,runner.py}`):**
   - `worker.py` chạy cô lập trong `envs/separation/Scripts/python.exe` (PyTorch CPU/CUDA, giới hạn luồng theo `ADR-0004`, phát JSON progress events).
   - `audit_stems()` đo **reconstruction SNR (dB)**, RMSE, energy share, clipping từng stem và **cross-stem bleed correlation** (không bao giờ tuyên bố stem sạch tuyệt đối).
   - Lưu từng stem thành derived `AudioVersion` không phá hủy file gốc và gắn cảnh báo giấy phép weights của Demucs.
3. **API & Engine Registry:**
   - Đăng ký `vocal.pyin_doctor` vào `EngineRegistry`.
   - Thêm job handlers `vocal.analyze` (light pool) và `separation.demucs` (heavy pool) + endpoints `POST /projects/{pid}/vocal-audit`, `POST /projects/{pid}/separate`.

## Tests & Verification
- `.\.venv\Scripts\python.exe -m pytest tests/unit/test_vocal_and_separation.py -v` -> **3/3 PASSED (`3.63s`)**
  - `test_vocal_doctor_measures_range_vibrato_and_detune`: khớp chính xác dải giọng `C4–G4`, vibrato ~5.5 Hz và bắt đúng nốt `E4` lệch `+40 cents`.
  - `test_stem_quality_auditor_on_ground_truth_stems`: đo `>40 dB` SNR trên stem ground-truth và giảm mạnh `>10 dB` khi stem bị suy hao.
  - `test_vocal_audit_api_endpoint`: PASSED end-to-end qua FastAPI + Job Manager.

## Known Limitations
- Demucs chạy trên CPU (`htdemucs`) chậm hơn GPU và lần đầu cần tải model weights (~80 MB); weights của Demucs có cảnh báo giấy phép rõ ràng trong Registry & output.
- Giao diện UI cho `Vocal Doctor` và `Stem Studio` sẽ mở khóa cùng đợt cập nhật UI Phase 5 MVP tiếp theo.
