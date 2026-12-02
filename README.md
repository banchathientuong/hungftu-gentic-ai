# video-ai-1cham: Claude ↔ ChatGPT ↔ Muse, kết nối 1 chạm

Plugin Claude Code: **mô tả ý tưởng là có video**. Bản tối ưu từ
[nguyenvansuai/claude-chatgpt-muse](https://github.com/nguyenvansuai/claude-chatgpt-muse), tập trung vào một việc:
**kết nối chỉ bằng 1 thao tác**, không còn F12, không còn copy cookie.

| Bước | Ai làm | Công cụ |
|---|---|---|
| Viết kịch bản + prompt | **Claude** | skill `tao-video-ai` |
| Tạo hình nhân vật / khung hình | **ChatGPT** | Codex CLI (`codex exec`) |
| Dựng video | **Muse** (agent trên muse.ai) | muse-cli |
| Kiểm tra, bàn giao | **Claude** | ffmpeg |

## Cài đặt (2 lệnh trong Claude Code)

```
/plugin marketplace add banchathientuong/claude-chatgpt-muse-1cham
/plugin install video-ai-1cham@video-ai-1cham
```

## Kết nối: 1 thao tác

Nói với Claude: **"kết nối"** (hoặc gõ `/video-ai-1cham:ket-noi`). Claude hỏi bạn đúng **một câu** rồi tự làm hết:

1. Cài những gì còn thiếu: muse-cli, Codex CLI (và Node.js/Python nếu máy chưa có), ffmpeg nhẹ.
2. Mở trang đăng nhập ChatGPT → bạn bấm *Sign in with ChatGPT*.
3. Mở một cửa sổ trình duyệt riêng ở muse.ai → bạn đăng nhập như bình thường. **Plugin tự nhận phiên đăng nhập và tự đóng cửa sổ.**
4. In bảng kết quả: mọi mục `OK` là xong.

Không dùng Claude? **Nhấp đúp `KET-NOI.cmd`** trong thư mục plugin, kết quả y hệt.

> Đã đăng nhập Codex bằng app Codex rồi? Plugin dùng chung đăng nhập `~/.codex`, không phải đăng nhập lại.

## Làm video

> Làm video 10 giây: một cô gái Sài Gòn bước qua cánh cửa và trở thành nữ tướng thời Trưng Vương.

Hoặc `/video-ai-1cham:lam-video <mô tả>`. Claude viết kịch bản, giao ChatGPT tạo ảnh rồi gửi bạn xem, giao Muse dựng video,
tải về `video-ai/<ten>/video/`, kiểm tra lại và báo kết quả.

## Khác gì bản gốc?

| | Bản gốc | Bản 1 chạm |
|---|---|---|
| Đăng nhập muse.ai | F12 → Application → Cookies → copy `hatch_sess` → chạy script → dán | Đăng nhập trong cửa sổ tự bật lên, xong |
| Phiên muse.ai hết hạn | Làm lại toàn bộ bước F12 | **Tự làm mới ngầm** khi gửi video; chỉ khi hết hẳn mới mở lại cửa sổ |
| Cài công cụ | Tự cài từng thứ theo hướng dẫn | Một lệnh cài hết (pip, npm, winget), hỏi 1 lần |
| Codex bản Microsoft Store | Gọi thẳng `codex.exe` trong `WindowsApps` → lỗi *Access is denied* trên bản mới | Chỉ dùng bản Codex gọi được thật; không có thì tự cài bản npm |
| Tạo ảnh | PowerShell 5.1, phải viết chỉ dẫn bằng ASCII vì lỗi mã hóa | Python, UTF-8 chuẩn |
| Agent Muse đang ngủ | Thử lại 1 lần với một số lỗi | Tự đánh thức + thử lại cả khi tải ảnh lẫn khi gửi |
| Hệ điều hành | Chỉ Windows | Windows (đầy đủ); macOS/Linux chạy được phần Python |
| Lệnh tắt | Không | `/video-ai-1cham:ket-noi`, `/video-ai-1cham:lam-video` |

## Các lệnh thủ công

```bash
python scripts/ket_noi.py                 # kết nối (hỏi 1 lần)
python scripts/ket_noi.py --kiem-tra      # chỉ kiểm tra
python scripts/ket_noi.py --lam-moi       # làm mới phiên muse.ai (chạy ẩn)
python scripts/ket_noi.py --dang-nhap-lai # đăng nhập lại / đổi tài khoản muse.ai
python scripts/tao_anh.py <du-an> --ratio 9:16 [--only B]
python scripts/gui_muse.py <du-an> --wait 900 [--no-images]
python scripts/kiem_tra_video.py <file.mp4>
```

## Bảo mật: cách lấy phiên đăng nhập muse.ai

- Plugin mở **hồ sơ trình duyệt riêng** (`%LOCALAPPDATA%\video-ai-1cham\trinh-duyet-muse`), không đụng tới Chrome/Edge chính của bạn.
- Bạn tự đăng nhập. Plugin chỉ đọc cookie của `muse.ai` trong hồ sơ riêng đó qua cổng gỡ lỗi chỉ mở trên `127.0.0.1`, rồi đóng trình duyệt.
- Cookie được lưu ở `%USERPROFILE%\.config\muse-cli\cookies.txt` (định dạng muse-cli), khóa quyền chỉ tài khoản Windows của bạn đọc được. Script không bao giờ in giá trị cookie, Claude không bao giờ đọc nó.

## Yêu cầu
- Windows 10/11 (có sẵn Edge), Claude Code.
- **Tài khoản ChatGPT trả phí** (Plus/Pro/Business): gói miễn phí không có công cụ tạo ảnh trong `codex exec`.
- **Tài khoản muse.ai** có agent tạo được video.
- Python 3.10+, Node.js: plugin tự cài nếu thiếu (qua winget).

## Giới hạn
- muse-cli ([nikships/muse-cli](https://github.com/nikships/muse-cli)) là client **không chính thức**, có thể hỏng khi muse.ai cập nhật.
- Đăng nhập muse.ai bằng Google trong cửa sổ riêng đôi khi bị Google chặn ("trình duyệt không an toàn"). Khi đó hãy đăng nhập bằng email.
- Ảnh được ghi vào workspace của agent Muse; đoạn chuyển cảnh vẫn có thể lệch trang phục/bối cảnh so với ảnh.
- Mỗi lần tạo ảnh/video đều tính vào hạn mức tài khoản ChatGPT và muse.ai của bạn.

## Cấu trúc
```
.claude-plugin/plugin.json, marketplace.json   thông tin plugin + marketplace
KET-NOI.cmd                    nhấp đúp để kết nối (Windows)
commands/ket-noi.md            /video-ai-1cham:ket-noi
commands/lam-video.md          /video-ai-1cham:lam-video
skills/ket-noi/                kết nối 1 chạm
skills/tao-video-ai/           quy trình làm video + mẫu kịch bản
scripts/ket_noi.py             cài đặt + đăng nhập + tự lấy/làm mới phiên muse.ai
scripts/ket-noi.ps1            tự cài Python nếu thiếu rồi gọi ket_noi.py
scripts/tao_anh.py             giao ChatGPT tạo ảnh từ prompt-anh-*.txt
scripts/gui_muse.py            tải ảnh lên Muse + giao dựng video
scripts/kiem_tra_video.py      thông số + 4 khung hình để kiểm tra
scripts/common.py              hàm dùng chung
```

## Ghi công
Dựa trên [nguyenvansuai/claude-chatgpt-muse](https://github.com/nguyenvansuai/claude-chatgpt-muse) (MIT) và dùng
[nikships/muse-cli](https://github.com/nikships/muse-cli) (MIT).
