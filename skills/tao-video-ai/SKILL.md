---
name: tao-video-ai
description: Làm video AI ngắn từ một mô tả. Claude viết kịch bản, giao ChatGPT (Codex CLI) tạo ảnh nhân vật / khung hình, giao agent Muse trên muse.ai dựng video, rồi tải về và kiểm tra. Dùng khi người dùng nói "làm video ...", "tạo video ...", "video 10 giây về ...", hoặc mô tả một cảnh muốn thành video.
---

# Tạo video AI: Claude → ChatGPT → Muse

Scripts: `${CLAUDE_PLUGIN_ROOT}/scripts` (đặt `S="${CLAUDE_PLUGIN_ROOT}/scripts"` trong đầu). Mẫu kịch bản: `references/mau-kich-ban.md`.

## 0. Chuẩn bị (vài giây)
- `python "$S/ket_noi.py" --kiem-tra --json`. Nếu `codex_*` hoặc `muse_*` chưa `ok` → chuyển sang skill `ket-noi` (một câu hỏi, một lệnh), xong quay lại đây.
- Mặc định: **9:16, 10 giây, màu tự nhiên, chân thực**. Chỉ hỏi lại khi thiếu điều quan trọng (ví dụ không rõ nhân vật chính). Chi tiết khác tự chọn rồi nói ra.
- Tạo thư mục `video-ai/<ten-ngan-khong-dau>/` trong thư mục làm việc hiện tại.
- Nếu người dùng gửi **ảnh của chính họ** muốn làm video về mình: copy vào thư mục dự án thành `anh-goc.jpg` (hoặc .png/.webp). Script tự đính kèm ảnh cho ChatGPT và Muse để giữ đúng khuôn mặt. Chỉ làm khi đó là ảnh của chính người dùng hoặc người đã đồng ý.

## 1. Viết kịch bản
Viết `kich-ban.md` theo mẫu: bảng phân cảnh theo giây (hình ảnh + âm thanh), nhân vật, chi tiết nhận diện (đồ vật đi theo nhân vật xuyên suốt). Video 10 giây thường có 2–3 nhịp.

Viết các file prompt **bằng tiếng Anh**, UTF-8:
- `prompt-anh-A.txt`: khung đầu, mô tả đầy đủ nhân vật (tuổi, dân tộc, tóc, trang phục, đồ vật), bối cảnh, ánh sáng.
- `prompt-anh-B.txt` (C… nếu cần): bắt đầu bằng "Use the same man/woman from the reference image (same face, same hairstyle)".
- `prompt-video.txt` cho Muse:
  1. Dòng đầu: `Please generate ONE video file (mp4): <N> seconds, VERTICAL 9:16, photorealistic, natural true-to-life colors. If you cannot generate video, reply exactly KHONG TAO DUOC VIDEO and explain why.`
  2. Đoạn **Character** chép y nguyên mô tả nhân vật trong prompt-anh-A.
  3. Từng mốc thời gian (0-3s, 3-5s…) kèm chuyển động máy quay. Mốc đầu: "Start exactly on the first reference image"; cảnh cuối: "reveal the second reference image".
  4. Audio, rồi `No subtitles, no text, no logos, no watermark.`

Quy tắc prompt:
- Màu: nêu nguồn sáng và tông thật (đèn vàng ấm 3200K, da tự nhiên). Hiệu ứng ma thuật chỉ là điểm nhấn: "NOT an all-blue image".
- Bối cảnh Việt Nam: ghi cụ thể ("Vietnamese Nguyen-dynasty, Thai Hoa palace style") + "not Chinese style".
- Không đưa tên thương hiệu hay người thật vào prompt; thêm "no brand logos".
- Ảnh khởi đầu mỗi cảnh nên **cận ngang ngực**, mặt to rõ; trong prompt video bảo máy quay gần như đứng yên để khuôn mặt không bị trôi.

Cho người dùng xem bảng phân cảnh rồi làm tiếp luôn (chỉ dừng nếu họ đã dặn muốn duyệt trước).

## 2. ChatGPT tạo hình
```bash
python "$S/tao_anh.py" "<thu muc du an>" --ratio 9:16
```
- Chạy nền (run_in_background). Mỗi ảnh ~1–3 phút.
- Xong thì **mở từng ảnh ra xem** (Read), gửi người dùng (SendUserFile) và nhận xét: đúng kịch bản chưa, khuôn mặt có giữ không, màu, có chữ/logo lạ không.
- Ảnh chưa đạt: sửa đúng file prompt rồi chạy lại riêng ảnh đó: `--only B` (hoặc `--only B,C`). Ảnh cũ được đổi tên `anh-B-cu1.png`.
- Codex báo không có công cụ tạo ảnh → tài khoản ChatGPT chưa phải gói trả phí. Báo model không hỗ trợ → thêm `--model <tên>`.

## 3. Muse dựng video
```bash
python "$S/gui_muse.py" "<thu muc du an>" --wait 900
```
- Chạy nền. Script tự: kiểm tra phiên muse.ai (hết hạn thì **tự làm mới**), đánh thức agent nếu đang ngủ, tải ảnh lên workspace của agent, gửi prompt + chỉ dẫn dùng ảnh, chờ tối đa 15 phút, tải video về `<du an>/video/<ten-du-an>.mp4`.
- Đọc câu trả lời của Muse: phải xác nhận đã dùng ảnh tham chiếu. Nếu nó nói công cụ không nhận ảnh, báo lại cho người dùng.
- Chỉ gửi chữ: thêm `--no-images`.
- Muse trả lời `KHONG TAO DUOC VIDEO` hoặc không có file (mã thoát 3): báo người dùng kèm câu trả lời của Muse, không tự thử cách khác.
- Script báo "không tự làm mới được" → chạy `python "$S/ket_noi.py" --dang-nhap-lai --yes` (nền) và nhắc người dùng đăng nhập trong cửa sổ vừa mở, rồi chạy lại bước 3.

## 4. Kiểm tra và bàn giao
```bash
python "$S/kiem_tra_video.py" "<file.mp4>"
```
- Đối chiếu thời lượng, tỉ lệ khung, có âm thanh hay không.
- Mở `khung-hinh.jpg` (4 khung hình) so với kịch bản.
- Gửi video (SendUserFile, display render). Báo rõ: thông số, nội dung từng nhịp, điểm lệch so với kịch bản (logo, sai bối cảnh, nhân vật khác ảnh A/B) và những gì **chưa kiểm tra được** (ví dụ âm thanh).

## Giới hạn cần nói rõ
- Ảnh được ghi vào workspace của agent Muse, không đính kèm trong chat. Đoạn chuyển cảnh vẫn có thể lệch trang phục/bối cảnh.
- muse-cli là client không chính thức, có thể hỏng khi muse.ai cập nhật.
- Mỗi lần tạo ảnh/video đều tính vào hạn mức tài khoản ChatGPT và muse.ai của người dùng.

## Không được làm
- Không dùng `--dangerously-bypass-approvals-and-sandbox` hay sửa `approval_mode` của Codex.
- Không đọc/in cookie, không yêu cầu dán cookie, mật khẩu hay key vào chat.
- Không tạo video giả mạo người thật hay thương hiệu thật.
