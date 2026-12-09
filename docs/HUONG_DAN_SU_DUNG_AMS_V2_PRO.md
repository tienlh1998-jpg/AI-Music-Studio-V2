# Hướng Dẫn Sử Dụng AI Music Studio V2 Pro (AMS V2)

Tài liệu hướng dẫn ngắn gọn, dễ hiểu theo đúng **quy trình 8 bước** trên giao diện AMS V2 Pro (`http://127.0.0.1:5173/`).

> **Nguyên tắc vàng:** File nhạc gốc bạn nhập vào luôn được khóa **chỉ đọc (Read-only)** và không bao giờ bị ghi đè. Mọi bản sửa, bản phối hay bản thu mới đều tạo thành **phiên bản mới** để bạn nghe so sánh A/B thoải mái.

---

## Quy Trình 8 Bước Chuẩn Phòng Thu

### Bước 1 — `1. Dự án & Media` (Nhập nhạc & Quản lý phiên bản)
- Bấm **`+ Tạo dự án`** (đặt tên bài hát) → bấm **`+ Nhập file nhạc`** (hỗ trợ `.mp3`, `.wav`, `.flac`, `.m4a`).
- Tại bảng **Thư viện Phiên bản & Stems**:
  - Bấm **`▶ Nghe thử`** để nghe ngay bất kỳ bản nào (thanh phát nhạc nằm cố định dưới đáy màn hình).
  - Bấm **`⬇ Tải về`** để tải bản thành phẩm về máy.

### Bước 2 — `2. Phân tích & Nhạc lý` (Đo BPM, Key, Hợp âm & Bắt lỗi)
- Bấm **`1. Phân tích Âm nhạc`**: tự động đo **BPM**, **Tông (Key)**, **Vòng hợp âm**, **Độ to (LUFS)** và **Đường năng lượng cao trào (Energy Curve)**.
- Bấm **`2. Kiểm định Nhạc lý`**: Bác sĩ Nhạc lý phân loại rõ đâu là **lỗi kỹ thuật thật** (đỏ/cam) và đâu là **kỹ thuật hòa âm cố ý** (xanh) — có nút **`Nghe đoạn này`** để nhảy thẳng tới giây bị lỗi.

### Bước 3 — `3. Tách Stem (AI)` (Tách giọng hát & nhạc nền)
- Chọn bộ tách:
  - **Kim Mel-Band RoFormer (Khuyên dùng cho Vocal):** Tách giọng hát **siêu sạch**, giảm tối đa tiếng rít/tạp âm Suno.
  - **Demucs 4-Stem:** Tách đủ 4 đường tiếng riêng biệt (**Vocals, Drums, Bass, Other**) để sửa lỗi từng nhạc cụ hoặc remix lại.
- Tách xong có nút **`▶ Solo`** để nghe riêng từng nhạc cụ/giọng hát.

### Bước 4 — `4. Thu âm & Studio Vocal` (Karaoke, Tự thu giọng & Làm đẹp Vocal)
Dùng khi bạn muốn **hát đè giọng thật của mình lên Beat** hoặc **làm đẹp giọng hát đã tách**:
1. **Tạo lời chạy Karaoke:**
   - Chọn **Nguồn bóc lời** (ưu tiên `stem:vocals` để chính xác nhất).
   - *(Mẹo chuẩn 100% chính tả)*: Dán lời tiếng Việt gốc từ Suno vào ô bên dưới trước khi bấm **`Tạo lời Karaoke (Whisper)`**. App sẽ tự bỏ qua đoạn nhạc dạo `[Intro]` / `[Solo]` và căn đúng nhịp hát.
   - Bấm **`Sửa chữ tiếng Việt`** nếu muốn chỉnh lại từng câu.
2. **Thu âm đè lên Beat:**
   - **Đeo tai nghe** (để tiếng Beat không lọt vào mic).
   - Chọn **Nhạc Beat nền** (bản tách không lời `no_vocals` hoặc bản phối mới từ Tab 5).
   - Bấm **`● Bắt đầu Thu âm`** → đếm ngược **3-2-1** → hát theo chữ sáng Karaoke → bấm **`■ Dừng & Lưu`**.
3. **Làm đẹp Giọng hát & Ghép Beat 1 Chạm (Studio Vocal Chain):**
   - Chọn **Track Giọng hát** & **Track Beat**, chọn mức chỉnh cao độ (**Cân bằng 55%**), màu giọng (**Sáng phòng thu**), độ vang (**Ballad Hall**), chỉnh **Bù trễ micro (`-60ms` mặc định cho Windows)**.
   - Bấm **`Làm đẹp Vocal + Ghép Beat + Master 1 Chạm`** → tự dọn ồn phòng, chỉnh chênh tông, giảm chói âm *s/x/ch*, thêm vang phòng thu, ghép beat và Master chuẩn `-14 LUFS`.

### Bước 5 — `5. Phối khí & REAPER` (Thay toàn bộ nhạc nền AI bằng Nhạc cụ Thật)
Dùng khi bạn muốn **loại bỏ hoàn toàn tạp âm nhạc nền Suno** mà không cần đàn thật:
1. **Phối nhạc cụ thật ngay trong AMS V2 (SoundFont Studio):**
   - Chọn bộ nhạc cụ bạn muốn: **Piano / Strings**, **Guitar thùng / Guitar điện Rock**, **Bass**, **Trống Phòng Thu**.
   - Để chế độ **`★ Tự động theo bản gốc Suno`** + tích **`Bám cao trào bản gốc`** (Intro/Verse đánh êm → Điệp khúc bung full dàn nhạc).
   - Bấm **`Tạo Bản Phối & Xuất Beat Nhạc Cụ Thật`** → nhận ngay file **MIDI 4-track** + file **WAV Beat nhạc cụ thật** (dùng hát đè ở Tab 4 được ngay!).
2. **Mở sang phòng thu REAPER (Nâng cao với VST3):**
   - Bấm nút **`Mở thẳng trong REAPER`**: App tự tách sẵn 4 track MIDI riêng (`Keys_Piano`, `Acoustic_Guitar`, `Electric_Bass`, `Studio_Drums`) + Vocal sạch + Markers và bật thẳng phần mềm REAPER trên máy.

### Bước 6 — `6. Suno & So sánh A/B`
- So sánh song song tất cả các phiên bản (bản gốc, bản sửa, bản phối lại) theo **âm lượng cân bằng** (LUFS, độ động, True Peak) để chấm điểm khách quan.
- Lưu trữ & xây dựng Prompt Suno chuẩn cấu trúc tiếng Việt.

### Bước 7 — `7. Sửa, Mix & Master`
- **Tự động Sửa lỗi & Remix 4 Stem:** Sửa nhanh các nốt vocal lệch tông + giảm đụng bass trên 4 stem rồi Master lại.
- **Mastering 1 Chạm:** Chuẩn hóa độ to cho YouTube/Spotify (`-14 LUFS`, True Peak `-1.0 dBTP`, `0` clip) hoặc Ballad giàu độ động (`-16 LUFS`).

### Bước 8 — `8. Cài đặt & AI Models` + Khung **AI Producer Agent** bên phải
- Kiểm tra sức khỏe toàn bộ Engine offline (Demucs, RoFormer, Basic Pitch, Whisper, FluidSynth, REAPER).
- Chọn nhà cung cấp AI (mặc định đang cấu hình **River AI — DeepSeek-V4.1-Flash**) ở chế độ **AUTOPILOT**: bạn chỉ cần nhắn tiếng Việt bên khung chat phải (ví dụ *"Kiểm tra và tự sửa lỗi vocal + master bài này giúp mình"*), AI sẽ tự gọi công cụ thật trên app để làm giúp bạn.

---

## 3 Kịch Bản Dùng Nhanh Thường Gặp

1. **Chỉ muốn sửa nhanh bài Suno cho sạch & đạt chuẩn phát hành (3 phút):**
   `Tab 1 (Nhập bài)` → `Tab 2 (Phân tích + Nhạc lý)` → `Tab 3 (Tách 4-Stem)` → `Khung AI Chat phải (Chế độ AUTOPILOT: "Tự sửa lỗi vocal, bass và master bài này")` → `Tab 1 (Nghe & Tải về)`.
2. **Muốn tự hát giọng thật đè lên Beat bài Suno (5 phút):**
   `Tab 3 (Tách RoFormer lấy no_vocals)` → `Tab 4 (Dán lời tạo Karaoke → Thu âm → Làm đẹp Vocal + Ghép Beat + Master 1 chạm)` → `Tab 1 (Tải về)`.
3. **Muốn phối lại toàn bộ nhạc cụ mới không còn mác tạp âm AI (5–10 phút):**
   `Tab 2 (Phân tích)` → `Tab 3 (Tách Vocal sạch)` → `Tab 5 (Chọn dàn nhạc cụ ảo → Tạo Beat nhạc cụ thật HOẶC bấm Mở thẳng trong REAPER gắn VST3)` → `Tab 4 (Ghép Vocal sạch vào Beat mới + Master)`.
