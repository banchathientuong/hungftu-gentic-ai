"""Kiem tra video: in thoi luong / do phan giai / am thanh, va ghep 4 khung hinh
(10%, 40%, 60%, 90%) thanh 1 anh khung-hinh.jpg de Claude xem noi dung.

Cach dung: python kiem_tra_video.py <file.mp4>
"""
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import find_ffmpeg  # noqa: E402


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    video = os.path.abspath(sys.argv[1])
    ff = find_ffmpeg()
    if not ff:
        print("THIEU ffmpeg: chay ket noi (python ket_noi.py) de tu cai.")
        return 1

    info = subprocess.run([ff, "-hide_banner", "-i", video], capture_output=True,
                          text=True, encoding="utf-8", errors="replace").stderr
    for line in info.splitlines():
        if "Duration" in line or "Stream" in line:
            print(line.strip())
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", info)
    dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 10.0

    out_dir = os.path.dirname(video)
    frames = []
    for i, frac in enumerate((0.1, 0.4, 0.6, 0.9)):
        f = os.path.join(out_dir, f"_khung{i}.jpg")
        subprocess.run([ff, "-loglevel", "error", "-y", "-ss", f"{dur * frac:.2f}", "-i", video,
                        "-frames:v", "1", "-vf", "scale=360:-2", f], check=False)
        if os.path.exists(f):
            frames.append(f)
    sheet = os.path.join(out_dir, "khung-hinh.jpg")
    if len(frames) == 4:
        args = [ff, "-loglevel", "error", "-y"]
        for f in frames:
            args += ["-i", f]
        args += ["-filter_complex", "hstack=4", sheet]
        subprocess.run(args, check=False)
    for f in frames:
        os.remove(f)
    if os.path.exists(sheet):
        print(f"KHUNG HINH: {sheet}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
