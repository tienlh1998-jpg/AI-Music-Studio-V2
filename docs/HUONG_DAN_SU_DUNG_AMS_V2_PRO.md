# Hướng Dẫn Sử Dụng AI Music Studio V2 Pro (AMS V2 — Quy Trình 7 Bước)

Tài liệu hướng dẫn ngắn gọn, thực chiến theo đúng **7 bước trên giao diện AMS V2 Pro** (`http://127.0.0.1:5173/`), tập trung vào mục tiêu: **Giữ trọn cái hay của bản gốc Suno + Khử tạp âm/chất nhựa AI + Đưa giọng hát & cảm xúc con người vào + Master chuẩn phát hành**.

> **Nguyên tắc an toàn:** File nhạc gốc nhập vào luôn khóa **Read-only**, không bao giờ bị ghi đè. Mọi bản xử lý, bản thu hay bản master đều tạo thành phiên bản mới để bạn nghe so sánh A/B.

---

## Quy Trình 7 Bước Chuẩn Phòng Thu

### Bước 1 — `1. Dự án & Media`
- Bấm **`+ Tạo dự án`** → bấm **`+ Nhập file nhạc`** (`.mp3`, `.wav`, `.flac`, `.m4a`).
- Tại bảng **Thư viện Phiên bản & Stems**: bấm **`▶ Nghe thử`** để nghe ngay hoặc **`⬇ Tải về`** để lưu file thành phẩm.

### Bước 2 — `2. Phân tích & Nhạc lý`
- Bấm **`1. Phân tích Âm nhạc`** (đo BPM, Tông Key, Hợp âm, LUFS, đường cao trào).
- Bấm **`2. Kiểm định Nhạc lý`** (Bác sĩ Nhạc lý chỉ ra các lỗi kỹ thuật thật và có nút **`Nghe đoạn này`** để nhảy tới đúng giây).

### Bước 3 — `3. Tách Stem (AI)`
- **Kim Mel-Band RoFormer (Khuyên dùng khi muốn tự hát đè):** Tách riêng **Vocal siêu sạch** và **Beat không lời (`no_vocals`)** giữ trọn 100% chất nhạc gốc của Suno.
- **Demucs 4-Stem:** Tách đủ **Vocals, Drums, Bass, Other** để sửa lỗi từng nhạc cụ mà không làm ảnh hưởng nhạc cụ khác.

### Bước 4 — `4. Thu âm & Studio Vocal` *(Đưa yếu tố Con Người vào bài hát!)*
1. **Tạo lời chạy Karaoke:**
   - Chọn **Nguồn bóc lời** (ưu tiên `stem:vocals` để chính xác nhất).
   - Dán lời bài hát chuẩn tiếng Việt từ Suno vào ô bên dưới rồi bấm **`Tạo lời Karaoke (Whisper)`** → app tự bỏ qua đoạn `[Intro]` / `[Guitar Solo]` và căn đúng nhịp hát.
   - Bấm **`Sửa chữ tiếng Việt`** nếu muốn chỉnh lại từng câu.
2. **Thu giọng thật của bạn đè lên Beat gốc Suno:**
   - **Đeo tai nghe**, chọn **Nhạc Beat nền** là `no_vocals` (nhạc nền gốc Suno không lời).
   - Bấm **`● Bắt đầu Thu âm`** → đếm ngược **3-2-1** → hát theo chữ sáng Karaoke → bấm **`■ Dừng & Lưu`**.
3. **Làm đẹp Giọng hát & Ghép Beat 1 Chạm (Studio Vocal Chain):**
   - Chọn **Track Giọng hát** của bạn + **Track Beat gốc**, chọn mức chỉnh cao độ tự nhiên (**40%–55%**), màu giọng (**Sáng phòng thu**), độ vang (**Ballad Hall**), bù trễ micro (**-60ms**).
   - Bấm **`Làm đẹp Vocal + Ghép Beat + Master 1 Chạm`** → tự dọn ồn phòng, chỉnh nhẹ nốt chênh, giảm chói âm *s/x/ch*, thêm vang phòng thu và Master chuẩn `-14 LUFS`.

### Bước 5 — `5. Khử AI, Sửa & Master` *(Giữ 100% giai điệu gốc, xóa tạp âm nhựa Suno)*
- **Khử tạp âm Suno + Làm ấm Analog (1 Chạm):**
  - Chọn preset **`★ Khử tạp âm Suno + Làm ấm Analog (-14 LUFS)`** (hoặc **`Ballad -16 LUFS`**).
  - Bấm **`Khử AI & Master bản đang chọn`**: cắt tiếng rít kim loại dải `6–10.5kHz` & tiếng xì số `>16kHz` đặc trưng của Suno, thêm độ ấm băng từ analog nhẹ, chuẩn hóa `-14 LUFS`, True Peak `-1.0 dBTP`, `0` vỡ tiếng — **giữ nguyên 100% giai điệu và cái hồn gốc của bài**.
- **Sửa lỗi + Re-Mix 4 Stems gốc + Master:** Sửa các điểm vocal phô/bass clash trên 4 stem rồi ghép lại.
- **Mở thẳng trong REAPER (.rpp):** Bấm 1 chạm để bật REAPER trên máy kèm sẵn toàn bộ stem + giọng thu + marker nếu bạn muốn đắp thêm (Layer) nhẹ 1 track Piano/Strings thật ở điệp khúc.

### Bước 6 — `6. Suno & So sánh A/B`
- So sánh song song Bản gốc Suno vs Bản Khử AI vs Bản Giọng thật theo âm lượng cân bằng để chấm điểm khách quan.

### Bước 7 — `7. Cài đặt & AI Models` + Khung **AI Producer Agent** bên phải
- Kiểm tra trạng thái engine offline và cấu hình AI (đang dùng **River AI — DeepSeek-V4.1-Flash**).
- Chọn chế độ **`AUTOPILOT`** ở khung chat phải để nhắn tiếng Việt nhờ AI tự kiểm tra và chạy công cụ sửa bài giúp bạn.

---

## 2 Kịch Bản Nhanh Hay Dùng Nhất

1. **Làm sạch tạp âm AI & Làm ấm bản gốc Suno (1 phút):**
   `Tab 1 (Chọn bài gốc)` → `Tab 5 (Chọn ★ Khử tạp âm Suno + Làm ấm Analog → Bấm Khử AI & Master)` → `Tab 1 (Nghe so sánh A/B & Tải về)`.
2. **Thay bằng Giọng Hát Thật của bạn (hoặc hát bè) trên nền nhạc đỉnh của Suno (5 phút):**
   `Tab 3 (Tách RoFormer lấy no_vocals)` → `Tab 4 (Tạo Karaoke → Thu âm → Làm đẹp Vocal + Ghép Beat + Master 1 Chạm)` → `Tab 1 (Nghe & Tải về)`.
