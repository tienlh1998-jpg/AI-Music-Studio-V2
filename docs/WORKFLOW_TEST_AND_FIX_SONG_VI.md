# QUY TRÌNH CHUẨN 7 BƯỚC KIỂM ĐỊNH & SỬA LỖI BÀI HÁT (AMS V2 SOP)

Quy trình thực chiến rút ra từ kiểm thử trực tiếp trên **Lửa và Tro** — áp dụng được cho **mọi bài hát Suno / AI hoặc thu âm thật** về sau.

---

## Bước 1 — Khởi tạo Dự án & Import Nguyên bản (Non-Destructive)
- Vào **Tổng quan** → tạo dự án mới (ví dụ tên bài hát).
- Vào **Thư viện Media** → **Nhập file âm thanh** (có thể nhập 2–5 bản Suno cùng lúc: `v1`, `v2`, `v3`).
- *Nguyên tắc an toàn:* File gốc luôn nằm trong `media/originals/` ở chế độ **chỉ đọc (`Read-only Original`)** và có mã SHA-256 — không bao giờ bị ghi đè.

## Bước 2 — Chạy Phân tích Âm nhạc & Bác sĩ Nhạc lý (Sàng lọc nhanh trong ~1 phút)
- Mở **Phân tích Âm nhạc** → bấm **Phân tích âm nhạc**:
  - Kiểm tra **BPM** (và độ ổn định nhịp), **Key**, **Integrated LUFS**, **Sample Peak**, **Clipping** (`0` là tốt), **Stereo Correlation** (`> 0.3` là an toàn mono).
  - Nếu cần phối lại trong DAW → bấm **Export MIDI**.
- Mở **Bác sĩ Nhạc lý** → chọn đúng thể loại (`Pop/Ballad`, `Jazz/R&B`, `Rock`, `EDM`) → bấm **Kiểm định Nhạc lý**:
  - Bỏ qua các mục **`intentional_musical_tension`** (hợp âm mượn, nốt màu sắc) — đó là nghệ thuật, không phải lỗi.
  - Tập trung nghe thử (**Audition**) các mục **`confirmed_technical_issue`** và **`likely_issue`** (đặc biệt là xung đột bass–hợp âm hoặc giai điệu ngân dài lệch hợp âm).

## Bước 3 — So sánh Đa phiên bản (Nếu có từ 2 bản Suno trở lên)
- Mở **So sánh Phiên bản (Comparison Lab)** → bấm **So sánh tất cả phiên bản**.
- Nghe A/B ở mức âm lượng đã bù (`loudness_match_gain_db`), xem bảng tách bạch: *Kỹ thuật*, *Số lỗi nhạc lý*, *Đánh giá của bạn (0–5)* → chọn **1 bản ứng viên tốt nhất** để đi tiếp sang hậu kỳ (không tự động xóa các bản kia).

## Bước 4 — Tách 4 Stems & Chẩn đoán Vocal Chính xác
- Mở **Tách Stem** → chọn bản tốt nhất → bấm **Tách 4 Stems (Demucs CPU)** *(~3–6 phút trên CPU cho bài 5 phút; có thanh tiến độ & nút Hủy)*.
- Kiểm tra **Stem Quality Audit** (*Reconstruction SNR > 15 dB* là tốt).
- Bấm **Mở Bác sĩ Vocal** ngay trên stem **`vocals`** (tách riêng nhạc nền sẽ đo cao độ & vibrato chính xác hơn hẳn full mix!):
  - Kiểm tra **Dải giọng**, **Vibrato** (~4.5–6.5 Hz tự nhiên), **Sibilance** (`> 0.35` thì cần de-ess).
  - Nghe thử (**Audition**) từng mốc **Pitch Issues (`≥ 25 cents`)** để xác nhận nốt nào thực sự phô vs nốt nào là luyến láy có chủ ý.
  - Nếu là nhạc Việt có lời chuẩn → mở **Vocal Tiếng Việt**, dán lời bài hát để rà soát 6 thanh điệu và nguy cơ biến dạng dấu sắc/huyền/nặng.

## Bước 5 — Quyết định: Sửa Trực tiếp hay Regenerate trên Suno?
- Mở **Suno Studio** → bấm **Build Prompt & Plan**:
  - **Trường hợp A (Ít lỗi cục bộ, giai điệu/cảm xúc rất hay):** Giữ nguyên bài, chuyển sang **Bước 6** để **sửa trực tiếp trên stem** (hoặc gửi sang REAPER).
  - **Trường hợp B (Clip nặng toàn bài, đảo pha stereo `< 0`, sai hòa âm/vocal quá nhiều):** Copy **Improved Style Prompt** + **Negative Tags** từ Suno Studio để regenerate trên Suno, rồi quay lại Bước 1.

## Bước 6 — Sửa Lỗi Phẫu thuật trên Stem & Re-Mix + Master (Không phá hủy)
- **Cách 1 — Tự động ngay trong AMS V2 (`/repair-and-remix`):**
  - Chỉnh cao độ cục bộ (`repair_vocal_pitch_segments` với crossfade 35 ms, giữ nguyên vibrato tự nhiên) chỉ tại các mốc vocal đã duyệt ở Bước 4.
  - Làm dịu (`-6 dB`, ramp 50 ms) các đoạn bass xung đột hòa âm ở Bước 2.
  - Phối lại 4 stem (`vocals` có lọc 85 Hz + EQ sáng nhẹ + de-ess nhẹ) → chạy chuỗi **Mastering AI** (`streaming_balanced_-14` hoặc `ballad_dynamic_-16`).
- **Cách 2 — Tinh chỉnh chuyên sâu bằng DAW (REAPER):**
  - Vào **Chỉnh sửa Audio** → bấm **Export REAPER (.rpp) + Markers** để mở toàn bộ tracks kèm marker màu từ Bác sĩ Nhạc lý trực tiếp trong REAPER.

## Bước 7 — Kiểm định Đầu ra Cuối cùng (Final QA Gate trước khi phát hành)
Chỉ duyệt bản thành phẩm (`repaired_master`) khi đạt đủ **5 tiêu chí đo thật**:
1. **Integrated LUFS** đúng mục tiêu thể loại (`-14.0 ± 0.5 LUFS` cho Streaming Pop/Ballad, `-16 LUFS` cho Acoustic/Ballad dynamic).
2. **True Peak (4× oversampled)** ≤ **`-1.0 dBTP`** *(không nhầm với Sample Peak)*.
3. **Clipped Samples = `0`**.
4. **Stereo Correlation > `0.2`** (nghe mono không bị rỗng tiếng).
5. **Nghe đối chiếu A/B thực tế** bản gốc vs bản đã sửa tại chính những giây từng có lỗi (ví dụ mốc `1:36` của *Lửa và Tro*) — tai người là trọng tài cuối cùng!
