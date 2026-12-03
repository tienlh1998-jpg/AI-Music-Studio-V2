# PHASE 5 REPORT — Comparison Lab, Suno Studio & AI Producer Agent (MVP Complete)

- **Ngày hoàn tất:** 2026-12-03
- **Trạng thái:** **DONE / VERIFIED — USABLE MVP REACHED (Phases 0–5)**

## Objectives
Hoàn thiện MVP thực tế cho quy trình sản xuất nhạc Suno: nhập nhiều phiên bản bài hát, phân tích & kiểm định nhạc lý/vocal, so sánh đa phiên bản (kèm loudness-match A/B), sinh đề xuất sửa & prompt Suno từ bằng chứng thực tế, và tích hợp AI Producer Agent đa provider có ranh giới bảo mật rõ ràng.

## Implementation Summary
1. **Reference & Comparison Lab (`engines/comparison/lab.py`):**
   - So sánh đồng thời nhiều `AudioVersion`, tính độ bù âm lượng `loudness_match_gain_db` cho A/B công bằng.
   - Tách bạch hoàn toàn: `objective_technical_metrics`, `music_theory_findings`, `vocal_metrics`, `user_preference_score`, `analysis_confidence` kèm disclaimer rõ ràng; không bao giờ tự động xóa bản nhạc.
2. **Suno Production Studio (`integrations/suno/studio.py`):**
   - Thư viện preset thể loại (`vpop_ballad`, `indie_pop`, `rnb_soul`, `lofi_chill`, `pop_rock`, `edm_future_bass`) và phong cách vocal.
   - Trình tạo style prompt + negative tags + khung cấu trúc lời (luôn kèm caveat rằng Suno không đảm bảo chính xác tuyệt đối BPM/key/note).
   - **Regeneration Planner 7 điểm** sinh đề xuất sửa trực tiếp & prompt cải thiện dựa trên bằng chứng đo thật từ Music Intelligence, Theory Doctor và Vocal Doctor.
3. **AI Producer Agent (`ai/{providers,tools,agents}/`):**
   - `SecretStore`: lưu API key riêng ngoài `settings.json` và Git, chỉ trả về dạng masked (`sk-1...cdef`).
   - Multi-provider adapter: `local_offline` (mặc định chạy 100% offline không cần API key), `ollama`, `openai`, `anthropic`, `gemini`, `openai_compatible`.
   - `AIToolRegistry` allowlist (cấm thực thi shell tùy ý).
   - Chu trình `Observe → Plan → Execute → Verify → Report` với 3 chế độ `ADVISOR` / `COPILOT` / `AUTOPILOT` và chặn cứng cloud provider (HTTP `403`) khi người dùng chưa bật opt-in.
4. **Desktop Workstation UI (`apps/desktop/src/App.tsx`):**
   - Mở khóa đầy đủ 10/16 module MVP: Overview, Library, Music Intelligence (Waveform + Energy + MIDI Export), Theory Doctor (Audition), Stem Studio, Vocal Doctor (Audition), Suno Studio, Comparison Lab, Engine Manager, Settings + thanh **AI Producer Agent** bên phải. Các module Phase 6–9 vẫn giữ nhãn `Planned` trung thực.

## Tests & Verification
- `.\.venv\Scripts\python.exe -m pytest -v` -> **19/19 PASSED (`22.49s`)**
  - `tests/integration/test_phase5_mvp.py::test_mvp_multi_version_compare_suno_and_ai_producer` PASSED: kiểm chứng trọn bộ quy trình import 2 bản nhạc (clean vs bass clash) → phân tích → liên kết lyrics/prompt/rating → xếp hạng Comparison Lab → sinh Regeneration Plan → chạy Local AI Producer Agent → xác minh HTTP 403 chặn cloud và che kín API key.
- `cd apps/desktop; npm run build` -> **PASSED (`684ms`, 0 lỗi TypeScript)**.

## Next Tasks (Post-MVP — P2/P3)
1. **Phase 6 (`T-600`):** Vietnamese Vocal Intelligence (baseline `faster-whisper` / PhoWhisper trong `envs/asr`, syllable/tone research & honest benchmark).
2. **Phase 7 (`T-700`):** Audio Editor (trim/split/fade/normalize non-destructive) & REAPER Bridge (tái sử dụng giao thức File-IPC + Lua từ V1, gửi marker từ Theory Doctor sang REAPER 7.86).
3. **Phase 8 (`T-800`):** AI Mixing & Mastering Studio (permissive SciPy/NumPy DSP chain + `pyloudnorm` + true peak + A/B bypass/rollback).
