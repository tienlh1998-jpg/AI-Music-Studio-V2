# PHASE 4 REPORT — Music Theory Doctor (P0)

- **Ngày hoàn tất:** 2026-12-03
- **Trạng thái:** **DONE / VERIFIED**

## Objectives
Xây dựng **Music Theory Doctor** — hệ thống kiểm định nhạc lý có ngữ cảnh dựa trên UMDL + `music21`, phát hiện xung đột hòa âm/bass/giai điệu thực sự đồng thời **tuyệt đối không đánh đồng** nốt lướt (passing tone), jazz tension (7th/9th/11th/13th), hợp âm mượn (modal interchange) hay chuyển giọng (modulation) với "lỗi".

## Implementation Summary
1. **Rule Engine (`engines/music_theory/doctor.py` — `theory.doctor_rules` v0.1.0):**
   - **Roman Numeral & Harmonic Function:** Dùng `music21` trên thế gốc hợp âm (`I, V, vi, IV`), phân loại chức năng (`Tonic`, `Subdominant`, `Dominant`), nhận diện hợp âm mượn (borrowed chord / modal interchange → `intentional_musical_tension`).
   - **Cadence Detection:** Nhận diện Authentic (`V→I`), Plagal (`IV→I`), Half (`*→V`), Deceptive (`V→vi`).
   - **Bass–Chord Compatibility:** Phát hiện nốt bass ngân dài xung đột với hợp âm (ví dụ `F#` dưới `C`, `C#` dưới `G`), bỏ qua bass lướt ngắn đi liền bậc, kèm `alternative_interpretations` (slash chord / pedal point), đề xuất sửa trực tiếp và gợi ý Suno.
   - **Melody/Vocal–Chord Compatibility:** Phát hiện nốt giai điệu ngân dài không giải quyết gây nghịch (b9 / tritone), bỏ qua passing tone ngắn giải quyết liền bậc, phân loại 7th/9th/13th là `intentional_musical_tension`, và đánh dấu bước nhảy quãng rộng (>1 quãng 8) là `needs_human_review`.
   - **Low-Confidence Guardrail:** Khi độ tin cậy hợp âm đầu vào quá thấp, hạ mức xuống `insufficient_evidence`.
2. **Cải tiến DSP cho Chord Recognition (`engines/music_intelligence/librosa_engine.py`):**
   - Lọc thông cao `>200 Hz` (`fmin=C3`, `n_octaves=5`) cho nhận diện hợp âm để nốt bass sai/mạnh không đè mất hợp âm tầng trên — giúp phát hiện chính xác `prog_bass_conflict.wav` trên audio thật!
3. **Backend & UI Integration:**
   - Đăng ký `theory.doctor_rules` trong `EngineRegistry`.
   - Thêm job handler `music_theory.audit` (tự động chạy `music_intelligence` nếu chưa có + cache theo hash/genre) và endpoint `POST /projects/{pid}/theory-audit`.
   - Mở khóa màn hình **Theory Doctor** trong Desktop UI với bộ chọn thể loại (`Pop`, `Jazz/R&B`, `Rock`, `EDM`), Waveform tô vùng phát hiện, dải Roman Progression, bảng Findings kèm nút **Nghe đoạn này (Audition)** nhảy thẳng tới timestamp.

## Tests & Verification
- `.\.venv\Scripts\python.exe -m pytest -v` -> **15/15 PASSED (`17.69s`)**
  - `test_valid_diatonic_progression_has_zero_technical_issues` PASSED (`['I', 'V', 'vi', 'IV']`, `0` lỗi giả)
  - `test_bass_conflict_fixture_detected` PASSED (phát hiện xung đột bass trên audio thật `prog_bass_conflict.wav`)
  - `test_sustained_melody_clash_detected_but_passing_tone_not_flagged` PASSED (bắt đúng `Bb` ngân dài trên `Am`, không báo sai nốt lướt `F` trên `C`)
  - `test_jazz_extensions_and_borrowed_chords_are_intentional_not_errors` PASSED (`Fm` borrowed + `Maj7` xếp loại `intentional_musical_tension`, `0` lỗi kỹ thuật)
  - `test_waveform_peaks_and_midi_export_via_api` PASSED (kiểm tra cả luồng API `/theory-audit`)
- `cd apps/desktop; npm run build` -> **PASSED (`577ms`, 0 lỗi)**

## Next Tasks (P1 — MVP Completion)
1. **Phase 3 (`T-300`):** Stem Separation Studio (`envs/separation` Demucs worker + bleed/reconstruction audit) & Vocal Doctor (pYIN pitch stability, vibrato, detune, range, vocal-instrumental balance).
2. **Phase 5 (`T-500`):** Suno Production Studio (lyrics/prompt workspace, version linking), Reference & Comparison Lab (multi-version ranking + loudness-matched A/B), AI Producer Agent (multi-provider Advisor/Copilot/Autopilot).
