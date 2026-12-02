"""Ham dung chung cho plugin video-ai-1cham (chi dung thu vien chuan Python)."""
import importlib.util
import os
import shutil
import subprocess
import sys

IS_WIN = os.name == "nt"
HOME = os.path.expanduser("~")

# muse-cli doc cookie tu day (giu nguyen duong dan de dung chung voi muse-cli)
MUSE_DIR = os.path.join(HOME, ".config", "muse-cli")
COOKIES_FILE = os.path.join(MUSE_DIR, "cookies.txt")

# Thu muc rieng cua plugin: ho so trinh duyet dang nhap muse.ai
if IS_WIN:
    APP_DIR = os.path.join(os.environ.get("LOCALAPPDATA", HOME), "video-ai-1cham")
else:
    APP_DIR = os.path.join(HOME, ".video-ai-1cham")
BROWSER_PROFILE = os.path.join(APP_DIR, "trinh-duyet-muse")

UTF8_ENV = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")


def run(cmd, timeout=None, **kw):
    """Chay lenh, tra ve CompletedProcess (stdout+stderr dang text UTF-8)."""
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=timeout, env=kw.pop("env", UTF8_ENV), **kw)


def refresh_path():
    """Nap lai PATH tu registry (sau khi winget/npm vua cai xong)."""
    if not IS_WIN:
        return
    try:
        import winreg
        parts = []
        for root, key in ((winreg.HKEY_LOCAL_MACHINE,
                           r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
                          (winreg.HKEY_CURRENT_USER, "Environment")):
            try:
                with winreg.OpenKey(root, key) as k:
                    parts.append(os.path.expandvars(winreg.QueryValueEx(k, "Path")[0]))
            except OSError:
                pass
        extra = [os.path.join(os.environ.get("APPDATA", ""), "npm"),
                 r"C:\Program Files\nodejs"]
        os.environ["PATH"] = os.pathsep.join(parts + extra + [os.environ.get("PATH", "")])
    except Exception:  # noqa: BLE001
        pass


def _runs(exe):
    """Chi nhan ban Codex goi duoc that (ban trong WindowsApps thuong bi 'Access is denied')."""
    try:
        return run([exe, "--version"], timeout=60).returncode == 0
    except Exception:  # noqa: BLE001
        return False


def find_codex():
    """Codex CLI chay duoc: tren PATH, npm global, hoac ban app Codex (Microsoft Store)."""
    cands = [shutil.which(n) for n in ("codex", "codex.cmd")]
    if IS_WIN:
        cands.append(os.path.join(os.environ.get("APPDATA", ""), "npm", "codex.cmd"))
        r = run(["powershell", "-NoProfile", "-Command",
                 "(Get-AppxPackage -Name 'OpenAI.Codex' | Sort-Object Version -Descending | "
                 "Select-Object -First 1).InstallLocation"], timeout=30)
        if r.stdout.strip():
            cands.append(os.path.join(r.stdout.strip(), "app", "resources", "codex.exe"))
    seen = set()
    for c in cands:
        if c and c not in seen and os.path.isfile(c):
            seen.add(c)
            if _runs(c):
                return c
    return None


def codex_logged_in(codex):
    try:
        r = run([codex, "login", "status"], timeout=60)
    except Exception as e:  # noqa: BLE001
        return False, str(e)
    text = (r.stdout + r.stderr).strip()
    return ("logged in" in text.lower() and "not logged in" not in text.lower()), text


def find_npm():
    p = shutil.which("npm") or shutil.which("npm.cmd")
    if not p and IS_WIN and os.path.isfile(r"C:\Program Files\nodejs\npm.cmd"):
        p = r"C:\Program Files\nodejs\npm.cmd"
    return p


def has_module(name):
    return importlib.util.find_spec(name) is not None


def find_ffmpeg():
    ff = shutil.which("ffmpeg")
    if ff:
        return ff
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:  # noqa: BLE001
        return None


def find_browser():
    """Trinh duyet nhan Chromium (Edge co san tren moi may Windows 10/11)."""
    cands = []
    if IS_WIN:
        pf = [os.environ.get(k, "") for k in ("PROGRAMFILES(X86)", "PROGRAMFILES", "LOCALAPPDATA")]
        for base in pf:
            cands += [os.path.join(base, r"Microsoft\Edge\Application\msedge.exe"),
                      os.path.join(base, r"Google\Chrome\Application\chrome.exe"),
                      os.path.join(base, r"BraveSoftware\Brave-Browser\Application\brave.exe")]
    elif sys.platform == "darwin":
        cands += ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                  "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
                  "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
                  "/Applications/Chromium.app/Contents/MacOS/Chromium"]
    else:
        for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
                  "microsoft-edge", "brave-browser"):
            p = shutil.which(n)
            if p:
                cands.append(p)
    for c in cands:
        if c and os.path.isfile(c):
            return c
    return None


def protect_file(path):
    """Chi tai khoan hien tai doc/ghi duoc file (cookie la phien dang nhap)."""
    if IS_WIN:
        user = os.environ.get("USERNAME", "")
        if user:
            run(["icacls", path, "/inheritance:r", "/grant:r", f"{user}:(R,W)"], timeout=30)
    else:
        os.chmod(path, 0o600)


def slug(name):
    import re
    import unicodedata
    s = unicodedata.normalize("NFD", name)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn").replace("đ", "d").replace("Đ", "D")
    return re.sub(r"[^a-z0-9-]+", "-", s.lower()).strip("-") or "du-an"

