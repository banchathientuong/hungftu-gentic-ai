---
name: ket-noi
description: Kết nối 1 chạm Claude với ChatGPT (Codex CLI) và Muse (muse.ai) — tự cài công cụ còn thiếu, mở cửa sổ đăng nhập, tự lấy phiên đăng nhập muse.ai (không F12, không copy cookie). Dùng khi người dùng mới cài plugin, nói "kết nối", "thiết lập", "setup", "kiểm tra máy", "đăng nhập muse/chatgpt", hoặc khi tao-video-ai báo thiếu công cụ / phiên hết hạn.
---

# Kết nối 1 chạm

Script: `${CLAUDE_PLUGIN_ROOT}/scripts/ket_noi.py` (Python 3.10+). Trên Windows nếu máy chưa có Python thì dùng `${CLAUDE_PLUGIN_ROOT}/scripts/ket-noi.ps1` (tự cài Python qua winget rồi chạy cùng script).

## Bước 1: Kiểm tra (không thay đổi gì)

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/ket_noi.py" --kiem-tra --json
```

Nếu mọi mục `codex_cli`, `codex_dang_nhap`, `muse_cli`, `muse_dang_nhap` đều `ok: true` → báo "đã kết nối" bằng một bảng ngắn và dừng.

## Bước 2: Kết nối (một lần hỏi, một lệnh chạy)

Liệt kê ngắn các mục THIẾU và hỏi người dùng **một câu duy nhất**: có đồng ý cài/kết nối tất cả không. Nói rõ những gì sẽ được cài:
- `muse-cli` (client **không chính thức**, github.com/nikships/muse-cli, MIT) và `imageio-ffmpeg` qua pip `--user`;
- Codex CLI qua `npm i -g @openai/codex` (nếu chưa có Node.js thì cài Node.js LTS qua winget).

Khi người dùng đồng ý, chạy **ở chế độ nền** (run_in_background) — lệnh chờ người dùng đăng nhập nên có thể mất vài phút:

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/ket_noi.py" --yes
```

Ngay sau khi chạy, nói với người dùng:
1. **ChatGPT**: trình duyệt sẽ mở trang đăng nhập OpenAI → chọn *Sign in with ChatGPT*. Cần gói **trả phí** (Plus/Pro/Business) mới tạo được ảnh.
2. **Muse**: một cửa sổ trình duyệt riêng mở trang muse.ai → đăng nhập như bình thường rồi để đó. Script tự nhận phiên đăng nhập và tự đóng cửa sổ.

Khi lệnh xong, đọc bảng kết quả và báo lại. Mục nào còn THIẾU thì giải thích lý do và đề nghị chạy lại.

## Các tình huống khác

| Tình huống | Lệnh |
|---|---|
| Phiên muse.ai hết hạn | `python ".../ket_noi.py" --lam-moi` (chạy ẩn). Nếu báo không làm mới được → `--dang-nhap-lai` (mở lại cửa sổ đăng nhập). |
| Đổi tài khoản muse.ai | `python ".../ket_noi.py" --dang-nhap-lai --yes` |
| Chỉ dùng Muse, không dùng ChatGPT | thêm `--bo-qua-codex` |
| Muốn tự làm ngoài Claude | Nhấp đúp `KET-NOI.cmd` trong thư mục plugin (Windows). |

## Quy tắc an toàn
- **Không bao giờ** đọc, in, hay yêu cầu người dùng dán cookie / mật khẩu / mã OTP vào chat. Script tự lưu cookie vào `~/.config/muse-cli/cookies.txt` (chỉ tài khoản Windows của người dùng đọc được).
- Không tự gõ mật khẩu hay bấm đăng nhập thay người dùng: người dùng tự đăng nhập trong cửa sổ trình duyệt.
- Không dùng `--dangerously-bypass-approvals-and-sandbox` hay sửa `approval_mode` của Codex.
- `python -m muse_cli status` có thể trả mã thoát khác 0 trên PowerShell vì ghi ra stderr; dựa vào JSON của `ket_noi.py --kiem-tra --json` thay vì mã thoát đó.
