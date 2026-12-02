"""Giao ChatGPT (Codex CLI) tao hinh tu cac file prompt-anh-*.txt trong thu muc du an.

Anh dau tien (theo ten) lam anh tham chieu cho cac anh sau de giu khuon mat.
Neu co anh-goc.jpg/.png/.webp (anh that cua nguoi dung) thi dinh kem cho Codex.

Cach dung:
  python tao_anh.py <thu_muc_du_an> [--ratio 9:16] [--model TEN] [--only B,C]
"""
import argparse
import glob
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import UTF8_ENV, codex_logged_in, find_codex  # noqa: E402

ORIENT = {"9:16": "VERTICAL 9:16 portrait", "16:9": "LANDSCAPE 16:9", "1:1": "SQUARE 1:1"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--ratio", default="9:16")
    ap.add_argument("--model", default="")
    ap.add_argument("--only", default="", help="chi tao lai mot so anh, vd: B hoac B,C")
    a = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    codex = find_codex()
    if not codex:
        print("LOI: chua co Codex CLI -> chay ket noi (python ket_noi.py).")
        return 1
    if not codex_logged_in(codex)[0]:
        print("LOI: Codex chua dang nhap ChatGPT -> chay ket noi (python ket_noi.py).")
        return 1

    proj = os.path.abspath(a.dir)
    prompts = sorted(glob.glob(os.path.join(proj, "prompt-anh-*.txt")))
    if not prompts:
        print(f"LOI: khong co file prompt-anh-*.txt trong {proj}")
        return 1
    only = [x.strip() for x in a.only.split(",") if x.strip()]
    goc = next((p for p in sorted(glob.glob(os.path.join(proj, "anh-goc.*")))
                if re.search(r"\.(jpe?g|png|webp)$", p, re.I)), None)

    steps, first = [], None
    for p in prompts:
        key = re.sub(r"^prompt-anh-", "", os.path.splitext(os.path.basename(p))[0])
        if key == "goc":
            continue
        out = f"anh-{key}.png"
        out_path = os.path.join(proj, out)
        if only and key not in only:
            if not first and os.path.exists(out_path):
                first = out  # khong tao lai nhung van lam anh tham chieu
            continue
        if os.path.exists(out_path):  # giu ban cu: anh-B-cu1.png ...
            n = 1
            while os.path.exists(os.path.join(proj, f"anh-{key}-cu{n}.png")):
                n += 1
            os.replace(out_path, os.path.join(proj, f"anh-{key}-cu{n}.png"))
        name = os.path.basename(p)
        if not first:
            steps.append(f"- Read {name} and generate an image from it. Save it in this folder as {out}.")
            first = out
        else:
            steps.append(f"- Read {name} and generate an image from it, using {first} as the reference "
                         f"image so the main character's face stays exactly the same. Save it as {out}.")
    if not steps:
        print("Khong co anh nao can tao (kiem tra lai --only).")
        return 1

    orient = ORIENT.get(a.ratio, f"aspect ratio {a.ratio}")
    lines = [
        "Create images with your NATIVE built-in image generation tool. Do NOT use Canva or any other "
        "app connector, and do NOT use an API-key script.",
        f"Every image must be {orient}, photorealistic, with natural true-to-life colors.",
        "If the tool saves files elsewhere (for example under ~/.codex/generated_images), copy them into this folder.",
    ]
    if goc:
        g = os.path.basename(goc)
        lines.append(f"The attached photo ({g}) is the real person (the user, who consents). In EVERY image keep "
                     "the face, glasses, hairstyle and build exactly like that photo; pass it to the image tool "
                     f"as the identity reference. Never overwrite {g}.")
    lines += ["Steps, in order:", *steps,
              "Only work inside this folder and do not modify any other file. "
              "When done, print the full path of every image."]
    instr = "\n".join(lines)

    cmd = [codex, "exec", "--skip-git-repo-check", "--sandbox", "workspace-write", "-C", proj]
    if a.model:
        cmd += ["-m", a.model]
    if goc:
        cmd += ["--image", goc]
    cmd.append("-")
    print(f"Dang giao ChatGPT tao {len(steps)} anh (moi anh ~1-3 phut)...", flush=True)
    r = subprocess.run(cmd, input=instr, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=UTF8_ENV)
    tail = (r.stdout + "\n" + r.stderr).strip().splitlines()[-15:]
    print("\n".join(tail))
    low = (r.stdout + r.stderr).lower()
    if "image" in low and ("not available" in low or "unsupported" in low or "no tool" in low):
        print("\nGOI Y: tai khoan ChatGPT co the chua phai goi tra phi (goi mien phi khong co cong cu tao anh).")

    print("--- KET QUA ---")
    made = sorted(f for f in glob.glob(os.path.join(proj, "anh-*.png")) if not re.search(r"-cu\d+\.png$", f))
    for f in made:
        print(f"{os.path.basename(f)}\t{os.path.getsize(f)} byte")
    return 0 if made else 1


if __name__ == "__main__":
    sys.exit(main())
