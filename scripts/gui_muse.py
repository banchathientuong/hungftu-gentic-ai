"""Giao agent Muse tren muse.ai dung video (qua muse-cli).

1. Kiem tra phien muse.ai; het han thi TU LAM MOI (an), khong duoc moi bao ket noi lai.
2. Tai anh-goc.* va anh-*.png len workspace cua agent (workspace/claude-inputs/<du-an>/).
3. Gui prompt-video.txt + chi dan dung anh, cho ket qua, tai video ve <du an>/video/.

Cach dung: python gui_muse.py <thu_muc_du_an> [--wait GIAY] [--no-images] [--prompt FILE]
"""
import argparse
import base64
import glob
import json
import os
import re
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import UTF8_ENV, slug  # noqa: E402
import ket_noi  # noqa: E402

# Moi goi tin Noise toi da 65535 byte (JSON + base64) -> ghi tung khuc 40 KB.
CHUNK = 40 * 1024
SERVER_ERR = ("502", "503", "504", "WebSocket", "VM unavailable")


def ensure_login():
    st = ket_noi.muse_status()
    if st.startswith("ok"):
        return True
    if st in ("het-han", "chua-dang-nhap"):
        print("Phien muse.ai het han -> dang tu lam moi...", flush=True)
        if ket_noi.refresh_muse_silent():
            print("Da lam moi phien muse.ai.")
            return True
        print("LOI: khong tu lam moi duoc. Chay: python ket_noi.py --dang-nhap-lai")
        return False
    print(f"LOI muse.ai: {st}")
    return False


def muse(*args):
    return subprocess.run([sys.executable, "-m", "muse_cli", *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=UTF8_ENV)


def wake():
    print("Agent Muse dang ngu / may chu chua san sang -> danh thuc, cho 30 giay...", flush=True)
    muse("wake")
    time.sleep(30)


def pick_images(proj):
    goc = [p for p in sorted(glob.glob(os.path.join(proj, "anh-goc.*")))
           if re.search(r"\.(jpe?g|png|webp)$", p, re.I)][:1]
    imgs = [p for p in sorted(glob.glob(os.path.join(proj, "anh-*.png")))
            if not re.search(r"-cu\d*\.png$", p) and not os.path.basename(p).startswith("anh-goc.")]
    return goc + imgs


def upload_images(proj, imgs):
    from muse_cli import cli as mc  # dung chung cookie / token voi muse-cli
    gw = None
    for attempt in range(2):
        try:
            gw = mc.connect(mc.load_config())
            break
        except Exception as e:  # noqa: BLE001
            if attempt:
                raise
            print(f"Chua ket noi duoc Muse ({e.__class__.__name__}).")
            wake()
    folder = slug(os.path.basename(proj.rstrip("\\/")))
    paths = []
    for p in imgs:
        dest = f"workspace/claude-inputs/{folder}/{os.path.basename(p)}"
        with open(p, "rb") as fh:
            data = fh.read()
        for i in range(0, len(data), CHUNK):
            gw.call_json("fs.write", body={
                "path": dest, "data_base64": base64.b64encode(data[i:i + CHUNK]).decode("ascii"),
                "overwrite": i == 0, "append": i > 0, "create_parent": True}, timeout=120)
        try:
            size = (gw.call_json("fs.stat", body={"path": dest}) or {}).get("size")
        except Exception:  # noqa: BLE001
            size = None
        if size is not None and int(size) != len(data):
            raise RuntimeError(f"tai {dest} khong du: {size}/{len(data)} byte")
        print(f"Da tai len Muse: {dest} ({len(data) // 1024} KB)", flush=True)
        paths.append(dest)
    return paths


def image_instructions(paths):
    goc = [p for p in paths if os.path.basename(p).startswith("anh-goc.")]
    frames = [p for p in paths if p not in goc]
    lines = ["", "REFERENCE IMAGES (already in your workspace):"]
    if goc:
        lines.append(f"- {goc[0]}: a REAL PHOTO of the main character (the user, who consents). This is the "
                     "IDENTITY reference: the face in every frame must be this exact person (face shape, eyes, "
                     "nose, mouth, glasses, hairline, age). Do not beautify, slim, age or change them.")
    for i, p in enumerate(frames):
        role = "the FIRST shot / start frame" if i == 0 else f"shot {i + 1} / its start frame"
        lines.append(f"- {p}: key frame for {role} (same person).")
    if len(frames) >= 2:
        lines += ["", "HOW TO BUILD IT (identity lock):",
                  "- Generate EACH shot as its own image-to-video clip that starts from its key frame above, "
                  "then join the clips with the transition described in the script.",
                  "- Do NOT morph or interpolate the face between shots; the transition is a flash cut.",
                  "- Keep the face clearly visible and consistent; avoid extreme close-ups or big distortions."]
    lines.append("You MUST use these image files as visual references, not just the text description. In your "
                 "reply, say which image you used for which shot. If your video tool cannot take an image "
                 "reference, say so clearly.")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--wait", type=int, default=900)
    ap.add_argument("--prompt", default="prompt-video.txt")
    ap.add_argument("--no-images", action="store_true", help="chi gui chu, khong tai anh")
    a = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    proj = os.path.abspath(a.dir)
    prompt_file = os.path.join(proj, a.prompt)
    if not os.path.isfile(prompt_file):
        print(f"LOI: khong co {prompt_file}")
        return 1
    with open(prompt_file, encoding="utf-8") as f:
        text = f.read().strip()
    if not ensure_login():
        return 1

    if not a.no_images:
        imgs = pick_images(proj)
        if imgs:
            try:
                text += "\n" + image_instructions(upload_images(proj, imgs))
            except Exception as e:  # noqa: BLE001
                print(f"LOI khi tai anh len Muse: {e}\nChay lai voi --no-images neu muon chi gui chu.")
                return 1
        else:
            print("Khong co anh-*.png -> chi gui chu.")

    out = os.path.join(proj, "video")
    os.makedirs(out, exist_ok=True)
    send = ("send", text, "--wait", str(a.wait), "--download", out)
    print(f"Da giao Muse dung video, cho toi da {a.wait // 60} phut...", flush=True)
    r = muse(*send)
    err = r.stderr.lower()
    if r.returncode != 0 and ("auth" in err or "cookie" in err) and ensure_login():
        r = muse(*send)
    elif r.returncode != 0 and any(s.lower() in err for s in SERVER_ERR):
        wake()
        r = muse(*send)

    sys.stdout.write(r.stdout)
    if r.returncode != 0:
        sys.stdout.write(r.stderr[-1500:])
        if any(s.lower() in r.stderr.lower() for s in SERVER_ERR):
            print("\nGOI Y: may chu muse.ai dang loi hoac agent chua thuc. Mo https://muse.ai, doi agent "
                  "san sang roi chay lai.")
        return r.returncode

    try:
        data = json.loads(r.stdout)
    except ValueError:
        return 0
    files = [d["file"] for d in data.get("downloads", []) if str(d.get("file", "")).lower().endswith(".mp4")]
    if not files:
        print("\nKHONG CO FILE VIDEO NAO DUOC TRA VE - doc phan 'reply' o tren.")
        return 3
    name = os.path.basename(proj.rstrip("\\/")) + ".mp4"
    dst = os.path.join(out, name)
    if os.path.exists(dst):  # giu ban cu: <ten>-cu1.mp4 ...
        n = 1
        while os.path.exists(os.path.join(out, f"{name[:-4]}-cu{n}.mp4")):
            n += 1
        os.replace(dst, os.path.join(out, f"{name[:-4]}-cu{n}.mp4"))
    os.replace(files[0], dst)
    print(f"\nVIDEO: {dst}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
