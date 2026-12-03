# HƯỚNG DẪN SỬ DỤNG — AI Music Studio V2 (AMS V2)

## 1. Khởi chạy ứng dụng (Windows 10/11 x64)

### Chế độ Desktop (Electron + Backend cục bộ tự động)
1. Nếu lần đầu chạy với npm 12, cấp quyền tải binary Electron một lần:
   ```powershell
   cd apps\desktop
   npm install-scripts approve electron
   ```
2. Khởi chạy bằng script:
   ```powershell
   .\scripts\launch.ps1
   ```

### Chế độ Trình duyệt / Phát triển (Không cần Electron binary)
1. Terminal 1 — chạy Local FastAPI Backend (`127.0.0.1:18765`):
   ```powershell
   $env:AMS_API_TOKEN = "dev-local-token"
   .\.venv\Scripts\python.exe -m backend.api.app
   ```
2. Terminal 2 — chạy giao diện Vite:
   ```powershell
   cd apps\desktop
   $env:VITE_API_TOKEN = "dev-local-token"
   npm run dev
   ```
   Mở `http://127.0.0.1:5173`.

## 2. Quy trình sản xuất nhạc Suno khuyên dùng
1. **Tổng quan (Overview):** Tạo dự án mới (mỗi dự án là một thư mục độc lập có thể sao lưu/di chuyển sang máy khác).
2. **Thư viện Media (Library):** Nhập nhiều phiên bản bài hát từ Suno (WAV/MP3/FLAC/M4A). File gốc được sao chép vào `media/originals/` ở chế độ **chỉ đọc (read-only)** và kiểm tra SHA-256 — không bao giờ bị ghi đè.
3. **Phân tích Âm nhạc (Music Intelligence):** Chạy phân tích local (BPM, Key, Chords, Energy Curve, Structure, Loudness LUFS), xem Waveform tương tác, click từng hợp âm để nghe và xuất **MIDI**.
4. **Bác sĩ Nhạc lý (Theory Doctor):** Chọn thể loại (`Pop`, `Jazz/R&B`, `Rock`, `EDM`) → nhấn **Kiểm định Nhạc lý**. Hệ thống tách biệt lỗi kỹ thuật với *Intentional Musical Tension* và cho phép nhấn **Nghe đoạn này (Audition)** ngay tại timestamp phát hiện.
5. **Tách Stem & Bác sĩ Vocal / Vocal Tiếng Việt:** Tách 4 stem (Demucs CPU cô lập kèm đo reconstruction SNR & bleed), kiểm tra vibrato/độ lệch cao độ/sibilance và rà soát nguy cơ biến dạng 6 thanh điệu tiếng Việt.
6. **So sánh Phiên bản & Suno Studio:** So sánh nhiều bản nhạc với bù âm lượng A/B (`loudness_match_gain_db`), tạo prompt Suno mới và xem kế hoạch sửa 7 điểm.
7. **Chỉnh sửa Audio / REAPER & Mixing/Mastering:** Cắt/fade/normalize không phá hủy, xuất `.rpp` sang **REAPER** kèm marker từ Theory Doctor, hoặc master nhanh với chuỗi DSP permissive bảo vệ **True Peak ≤ -1.0 dBTP**.
8. **AI Producer Agent (Thanh phải):** Mặc định chạy **100% offline (`Local Advisor`)** không cần API key; hỗ trợ thêm Ollama, OpenAI, Anthropic, Gemini khi bạn tự cấu hình key và bật quyền cloud.
