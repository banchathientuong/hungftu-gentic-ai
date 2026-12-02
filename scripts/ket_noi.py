"""KET NOI 1 CHAM: Claude <-> ChatGPT (Codex CLI) <-> Muse (muse.ai).

Mot lenh lam tat ca:
  1. Cai muse-cli (+ ffmpeg nhe qua imageio-ffmpeg) neu thieu.
  2. Cai Codex CLI neu thieu (npm; neu chua co Node.js thi cai qua winget).
  3. Dang nhap Codex bang tai khoan ChatGPT (mo trinh duyet, ban bam dang nhap).
  4. Dang nhap muse.ai: mo mot cua so trinh duyet rieng, ban dang nhap nhu binh thuong,
     script TU LAY phien dang nhap (khong can F12, khong copy cookie).
  5. Kiem tra lai moi thu va in bang ket qua.

Cach dung:
  python ket_noi.py                 # hoi 1 lan roi lam tat ca
  python ket_noi.py --yes           # khong hoi (Claude dung sau khi ban da dong y)
  python ket_noi.py --kiem-tra      # chi kiem tra, khong cai / khong dang nhap
  python ket_noi.py --lam-moi       # chi lam moi phien muse.ai (an, khong mo cua so)
  python ket_noi.py --dang-nhap-lai # mo lai cua so dang nhap muse.ai
  them --json de in ket qua dang JSON.

Bao mat: cookie chi doc tu HO SO TRINH DUYET RIENG cua plugin (khong dung ho so Chrome
cua ban), luu vao ~/.config/muse-cli/cookies.txt va khoa quyen chi tai khoan cua ban
doc duoc. Script khong bao gio in gia tri cookie.
"""
import argparse
import base64
import json
import os
import socket
import struct
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (APP_DIR, BROWSER_PROFILE, COOKIES_FILE, IS_WIN, MUSE_DIR,  # noqa: E402
                    codex_logged_in, find_browser, find_codex, find_ffmpeg, find_npm,
                    has_module, protect_file, refresh_path, run)

MUSE_URL = "https://muse.ai/"
LOGIN_TIMEOUT = 15 * 60
QUIET = False


def say(msg=""):
    if not QUIET:
        print(msg, flush=True)


# ---------------------------------------------------------------- CDP (stdlib) ---
class CDP:
    """WebSocket toi gian de noi chuyen voi trinh duyet qua Chrome DevTools Protocol.
    Chi ket noi toi muc 'browser' (khong gan vao trang web nao)."""

    def __init__(self, ws_url, timeout=15):
        rest = ws_url.split("://", 1)[1]
        hostport, path = rest.split("/", 1)
        host, port = hostport.rsplit(":", 1)
        self.sock = socket.create_connection((host, int(port)), timeout=timeout)
        key = base64.b64encode(os.urandom(16)).decode()
        req = (f"GET /{path} HTTP/1.1\r\nHost: {hostport}\r\nUpgrade: websocket\r\n"
               f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n")
        self.sock.sendall(req.encode())
        head = b""
        while b"\r\n\r\n" not in head:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise ConnectionError("trinh duyet dong ket noi")
            head += chunk
        if b" 101 " not in head.split(b"\r\n", 1)[0]:
            raise ConnectionError(head.split(b"\r\n", 1)[0].decode(errors="replace"))
        self.buf = head.split(b"\r\n\r\n", 1)[1]
        self.next_id = 0

    def _recv_exact(self, n):
        while len(self.buf) < n:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise ConnectionError("trinh duyet dong ket noi")
            self.buf += chunk
        data, self.buf = self.buf[:n], self.buf[n:]
        return data

    def _send(self, text):
        payload = text.encode()
        mask = os.urandom(4)
        n = len(payload)
        if n < 126:
            hdr = struct.pack("!BB", 0x81, 0x80 | n)
        elif n < 65536:
            hdr = struct.pack("!BBH", 0x81, 0x80 | 126, n)
        else:
            hdr = struct.pack("!BBQ", 0x81, 0x80 | 127, n)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        self.sock.sendall(hdr + mask + masked)

    def _recv_msg(self):
        parts = []
        while True:
            b1, b2 = self._recv_exact(2)
            n = b2 & 0x7F
            if n == 126:
                n = struct.unpack("!H", self._recv_exact(2))[0]
            elif n == 127:
                n = struct.unpack("!Q", self._recv_exact(8))[0]
            data = self._recv_exact(n)
            op = b1 & 0x0F
            if op == 0x8:
                raise ConnectionError("trinh duyet dong ket noi")
            if op in (0x9, 0xA):  # ping/pong: bo qua
                continue
            parts.append(data)
            if b1 & 0x80:
                return b"".join(parts).decode("utf-8", "replace")

    def call(self, method, params=None):
        self.next_id += 1
        mid = self.next_id
        self._send(json.dumps({"id": mid, "method": method, "params": params or {}}))
        while True:
            msg = json.loads(self._recv_msg())
            if msg.get("id") == mid:
                if "error" in msg:
                    raise RuntimeError(msg["error"])
                return msg.get("result", {})

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def _ws_url(port, proc, timeout=30):
    end = time.time() + timeout
    while time.time() < end:
        if proc.poll() is not None:
            return None
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version", timeout=2) as r:
                return json.loads(r.read())["webSocketDebuggerUrl"]
        except Exception:  # noqa: BLE001
            time.sleep(0.5)
    return None


def open_browser(headless):
    exe = find_browser()
    if not exe:
        raise RuntimeError("khong tim thay Edge/Chrome/Brave tren may")
    os.makedirs(BROWSER_PROFILE, exist_ok=True)
    port = _free_port()
    args = [exe, f"--remote-debugging-port={port}", f"--user-data-dir={BROWSER_PROFILE}",
            "--no-first-run", "--no-default-browser-check", "--disable-sync"]
    if headless:
        args += ["--headless=new", "about:blank"]
    else:
        args += ["--new-window", MUSE_URL]
    proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ws = _ws_url(port, proc)
    if not ws:
        try:
            proc.kill()
        except OSError:
            pass
        raise RuntimeError("khong mo duoc trinh duyet (co the ho so dang bi mot cua so khac giu: "
                           "hay dong cua so dang nhap muse.ai cu roi thu lai)")
    return proc, CDP(ws)


def close_browser(proc, cdp):
    try:
        cdp.call("Browser.close")
    except Exception:  # noqa: BLE001
        pass
    cdp.close()
    try:
        proc.wait(timeout=10)
    except Exception:  # noqa: BLE001
        proc.kill()


def muse_cookies(cdp):
    cookies = cdp.call("Storage.getCookies").get("cookies", [])
    return [c for c in cookies if c.get("domain", "").lstrip(".") == "muse.ai"]


# ---------------------------------------------------------------- muse.ai ---
def jar_text(jar):
    lines = ["# Netscape HTTP Cookie File"]
    for c in jar:
        dom = c["domain"]
        exp = c.get("expires", 0) or 0
        lines.append("\t".join([dom, "TRUE" if dom.startswith(".") else "FALSE", c.get("path", "/"),
                                "TRUE" if c.get("secure") else "FALSE",
                                str(int(exp) if exp > 0 else 0), c["name"], c["value"]]))
    return "\n".join(lines) + "\n"


def cookie_header(jar):
    return "; ".join(f"{c['name']}={c['value']}" for c in jar)


def check_muse_cookies(header):
    """'ok' | 'ok-agent-ngu' | 'het-han' | 'loi:<...>'"""
    try:
        from muse_cli.gateway import AuthError, GatewayError, fetch_session_info
    except ImportError:
        return "loi:chua cai muse-cli"
    try:
        fetch_session_info(header)
        return "ok"
    except AuthError:
        return "het-han"
    except GatewayError:
        return "ok-agent-ngu"  # dang nhap dung, may ao cua agent dang ngu
    except Exception as e:  # noqa: BLE001
        return f"loi:{e.__class__.__name__}"


def muse_status():
    if not os.path.isfile(COOKIES_FILE):
        return "chua-dang-nhap"
    try:
        from muse_cli.gateway import load_cookies
        header = load_cookies(COOKIES_FILE)
    except ImportError:
        return "loi:chua cai muse-cli"
    except Exception:  # noqa: BLE001
        return "het-han"
    if "hatch_sess=" not in header:
        return "chua-dang-nhap"
    return check_muse_cookies(header)


def save_jar(jar):
    os.makedirs(MUSE_DIR, exist_ok=True)
    if os.path.exists(COOKIES_FILE):
        os.replace(COOKIES_FILE, COOKIES_FILE + ".bak")
        protect_file(COOKIES_FILE + ".bak")
    fd = os.open(COOKIES_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(jar_text(jar))
    protect_file(COOKIES_FILE)
    # token cu cua muse-cli gan voi cookie cu -> xoa de muse-cli lay lai
    try:
        os.remove(os.path.join(MUSE_DIR, "tokens.json"))
    except OSError:
        pass


def _has_sess(jar):
    now = time.time()
    return any(c["name"] == "hatch_sess" and c.get("value")
               and (not c.get("expires") or c["expires"] <= 0 or c["expires"] > now) for c in jar)


def refresh_muse_silent():
    """Lay lai phien tu ho so trinh duyet rieng, chay an. True neu thanh cong."""
    if not os.path.isdir(BROWSER_PROFILE):
        return False
    try:
        proc, cdp = open_browser(headless=True)
    except Exception:  # noqa: BLE001
        return False
    try:
        try:  # mo muse.ai de trang tu gia han phien (neu may chu cho phep)
            tgt = cdp.call("Target.createTarget", {"url": MUSE_URL})
            time.sleep(6)
            cdp.call("Target.closeTarget", {"targetId": tgt["targetId"]})
        except Exception:  # noqa: BLE001
            pass
        jar = muse_cookies(cdp)
    finally:
        close_browser(proc, cdp)
    if not _has_sess(jar) or not check_muse_cookies(cookie_header(jar)).startswith("ok"):
        return False
    save_jar(jar)
    return True


def login_muse_window():
    """Mo cua so trinh duyet rieng, cho ban dang nhap, tu luu phien. True neu thanh cong."""
    say("\n>>> Mot cua so trinh duyet vua mo trang muse.ai.")
    say("    Hay DANG NHAP muse.ai trong cua so do (nhu binh thuong). Xong thi cu de do,")
    say("    script se tu nhan ra va tu dong cua so. (Toi da 15 phut)")
    proc, cdp = open_browser(headless=False)
    last_val, end = None, time.time() + LOGIN_TIMEOUT
    try:
        while time.time() < end:
            if proc.poll() is not None and not IS_WIN:
                break
            try:
                jar = muse_cookies(cdp)
            except Exception:  # noqa: BLE001  (nguoi dung da dong cua so)
                say("    Cua so dang nhap da bi dong truoc khi dang nhap xong.")
                return False
            sess = next((c["value"] for c in jar if c["name"] == "hatch_sess"), None)
            if sess and sess != last_val and _has_sess(jar):
                last_val = sess
                st = check_muse_cookies(cookie_header(jar))
                if st.startswith("ok"):
                    save_jar(jar)
                    say("    Da nhan phien dang nhap muse.ai. Dang dong cua so...")
                    return True
            time.sleep(3)
        say("    Het thoi gian cho dang nhap.")
        return False
    finally:
        close_browser(proc, cdp)


# ---------------------------------------------------------------- kiem tra ---
def collect():
    codex = find_codex()
    logged, note = codex_logged_in(codex) if codex else (False, "")
    ff = find_ffmpeg()
    ms = muse_status() if has_module("muse_cli") else "chua-cai-muse-cli"
    return {
        "python": {"ok": True, "chi_tiet": sys.executable},
        "codex_cli": {"ok": bool(codex), "chi_tiet": codex or "chua cai (hoac ban app Store khong goi duoc tu dong lenh)"},
        "codex_dang_nhap": {"ok": logged, "chi_tiet": note[:120] if codex else "-"},
        "muse_cli": {"ok": has_module("muse_cli"), "chi_tiet": "da cai" if has_module("muse_cli") else "chua cai"},
        "muse_dang_nhap": {"ok": ms.startswith("ok"), "chi_tiet": ms},
        "trinh_duyet": {"ok": bool(find_browser()), "chi_tiet": find_browser() or "khong tim thay"},
        "ffmpeg": {"ok": bool(ff), "chi_tiet": ff or "chua co (tuy chon)"},
    }


LABELS = {"python": "Python", "codex_cli": "ChatGPT - Codex CLI", "codex_dang_nhap": "ChatGPT - dang nhap",
          "muse_cli": "Muse - muse-cli", "muse_dang_nhap": "Muse - dang nhap", "trinh_duyet": "Trinh duyet",
          "ffmpeg": "ffmpeg (tuy chon)"}


def print_table(st):
    print("\n================ KET QUA KET NOI ================")
    for k, v in st.items():
        print(f"[{'OK   ' if v['ok'] else 'THIEU'}] {LABELS[k]:<22} {v['chi_tiet']}")
    ready = all(st[k]["ok"] for k in ("codex_cli", "codex_dang_nhap", "muse_cli", "muse_dang_nhap"))
    print("=================================================")
    print("SAN SANG! Quay lai Claude va noi: lam video ..." if ready else
          "CHUA XONG: xem cac muc THIEU o tren (chay lai ket noi la duoc).")
    return ready


# ---------------------------------------------------------------- cai dat ---
def pip_install(*pkgs):
    say(f"... Dang cai {' '.join(pkgs)}")
    r = run([sys.executable, "-m", "pip", "install", "--user", "--upgrade", "--quiet", *pkgs], timeout=900)
    if r.returncode != 0:
        say(r.stdout[-800:] + r.stderr[-800:])
    return r.returncode == 0


def install_codex():
    npm = find_npm()
    if not npm and IS_WIN:
        say("... Chua co Node.js, dang cai qua winget (co the hien hop thoai xac nhan cua Windows)")
        subprocess.run(["winget", "install", "-e", "--id", "OpenJS.NodeJS.LTS",
                        "--accept-source-agreements", "--accept-package-agreements"])
        refresh_path()
        npm = find_npm()
    if not npm:
        say("!!! Khong cai duoc Node.js. Cai thu cong: https://nodejs.org roi chay lai.")
        return None
    say("... Dang cai Codex CLI: npm i -g @openai/codex")
    subprocess.run([npm, "install", "-g", "@openai/codex"])
    refresh_path()
    return find_codex()


def login_codex(codex):
    say("\n>>> Dang nhap ChatGPT cho Codex: trinh duyet se mo, chon 'Sign in with ChatGPT'.")
    say("    Can tai khoan ChatGPT TRA PHI (Plus/Pro/Business) de tao anh.")
    subprocess.run([codex, "login"])
    return codex_logged_in(codex)[0]


def main():
    global QUIET
    ap = argparse.ArgumentParser(description="Ket noi 1 cham Claude - ChatGPT - Muse")
    ap.add_argument("--yes", "-y", action="store_true", help="khong hoi xac nhan")
    ap.add_argument("--kiem-tra", action="store_true", help="chi kiem tra")
    ap.add_argument("--lam-moi", action="store_true", help="chi lam moi phien muse.ai (an)")
    ap.add_argument("--dang-nhap-lai", action="store_true", help="mo lai cua so dang nhap muse.ai")
    ap.add_argument("--bo-qua-codex", action="store_true", help="khong dong vao Codex")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    QUIET = a.json
    os.makedirs(APP_DIR, exist_ok=True)

    if a.lam_moi:
        ok = refresh_muse_silent()
        print(json.dumps({"lam_moi": ok}) if a.json else
              ("Da lam moi phien muse.ai." if ok else "Khong lam moi duoc: chay ket noi de dang nhap lai."))
        return 0 if ok else 2

    st = collect()
    if a.kiem_tra:
        if a.json:
            print(json.dumps(st, ensure_ascii=False, indent=1))
            return 0
        return 0 if print_table(st) else 1

    todo = [k for k, v in st.items() if not v["ok"] and k not in ("ffmpeg", "trinh_duyet", "python")]
    if a.bo_qua_codex:
        todo = [k for k in todo if not k.startswith("codex")]
    if a.dang_nhap_lai and "muse_dang_nhap" not in todo:
        todo.append("muse_dang_nhap")
    if not st["ffmpeg"]["ok"]:
        todo.append("ffmpeg")
    if not todo:
        if a.json:
            print(json.dumps(st, ensure_ascii=False, indent=1))
        else:
            print_table(st)
        return 0

    say("Se lam cac viec sau: " + ", ".join(LABELS[k] for k in todo))
    if not a.yes and sys.stdin.isatty():
        if input("Tiep tuc? [Y/n] ").strip().lower() in ("n", "no", "khong"):
            return 1

    if "muse_cli" in todo and pip_install("muse-cli"):
        sys.path_importer_cache.clear()
        import site
        import importlib
        importlib.invalidate_caches()
        if site.getusersitepackages() not in sys.path:
            sys.path.append(site.getusersitepackages())
    if "ffmpeg" in todo:
        pip_install("imageio-ffmpeg")

    if not a.bo_qua_codex:
        codex = find_codex() or ("codex_cli" in todo and install_codex())
        if codex and not codex_logged_in(codex)[0]:
            login_codex(codex)

    if has_module("muse_cli") and (a.dang_nhap_lai or not muse_status().startswith("ok")):
        if a.dang_nhap_lai or not refresh_muse_silent():
            try:
                login_muse_window()
            except RuntimeError as e:
                say(f"!!! Dang nhap muse.ai loi: {e}")

    st = collect()
    if a.json:
        print(json.dumps(st, ensure_ascii=False, indent=1))
        ok = all(st[k]["ok"] for k in ("codex_cli", "codex_dang_nhap", "muse_cli", "muse_dang_nhap"))
    else:
        ok = print_table(st)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
