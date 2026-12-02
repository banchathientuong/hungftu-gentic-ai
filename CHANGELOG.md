# Changelog

## 1.0.0 (2026-12-02)
Bản tối ưu đầu tiên từ claude-chatgpt-muse 0.1.0.
- Kết nối 1 chạm `ket_noi.py` / `KET-NOI.cmd`: tự cài muse-cli, Codex CLI (npm, Node.js qua winget), Python (winget), ffmpeg nhẹ.
- Đăng nhập muse.ai trong cửa sổ trình duyệt riêng, tự lấy phiên (bỏ bước F12 + copy cookie).
- Tự làm mới phiên muse.ai ngầm khi hết hạn (`--lam-moi`, và tự động trong `gui_muse.py`).
- Sửa lỗi: Codex bản Microsoft Store không gọi được từ dòng lệnh (Access is denied); chỉ dùng bản chạy được.
- Viết lại `tao-anh.ps1` thành `tao_anh.py` (UTF-8 chuẩn); gộp `kiem-tra.ps1` vào `ket_noi.py --kiem-tra`.
- Thêm lệnh tắt `/video-ai-1cham:ket-noi`, `/video-ai-1cham:lam-video`.
