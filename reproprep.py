"""ReproPrep: converts recordings, renames screenshots, trims clips and makes GIFs for bug reports."""
import os, re, sys, json, time, queue, shutil, ctypes, threading, subprocess, winreg
import socket, secrets, http.server, urllib.parse
from ctypes import wintypes
if not getattr(sys, "frozen", False):          # the translations file sits next to this one
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from reproprep_lang import T, G, set_language, language, is_rtl, GUIDE, GUIDE_INTRO, bidi, RLE, PDF
import tkinter as tk
from tkinter import filedialog, messagebox, font as tkfont

# Every text shown by Tk (labels, buttons, canvas text, dialogs, text boxes) passes
# through bidi(), so Arabic lines with English words display in the right order.
# Tk would also break long labels into lines on its own, and only the first of those
# lines would keep the direction mark, so Arabic labels that wrap are broken into
# lines here instead, each marked right-to-left.
_BIDI_KEYS = {"text", "message", "detail"}
_FONTS = {}

def _font(master, spec):
    key = str(spec)
    if key not in _FONTS:
        _FONTS[key] = tkfont.Font(root=master, font=spec)
    return _FONTS[key]

RTL_LINE_MAX = 90   # Tk on Windows scrambles right-to-left lines longer than ~110 characters

def _wrap_lines(text, font, width):
    """Break text into lines no wider than width pixels (logical order, no marks)."""
    out = []
    for para in text.split("\n"):
        line = ""
        for word in para.split(" "):
            trial = f"{line} {word}" if line else word
            if line and (font.measure(trial) > width or len(trial) > RTL_LINE_MAX):
                out.append(line); line = word
            else:
                line = trial
        out.append(line)
    return "\n".join(out)

def _bidi_label(widget, d):
    """For a wrapping Arabic label: do the line breaks ourselves and switch Tk's off."""
    if "text" in d:
        widget._bidi_src = d["text"]
    if "wraplength" in d:
        widget._bidi_wrap = int(float(d["wraplength"] or 0))
    src, wrap = getattr(widget, "_bidi_src", None), getattr(widget, "_bidi_wrap", 0)
    if not (is_rtl() and isinstance(src, str) and bidi(src) != src):
        return d
    if wrap <= 0:
        if max((len(l) for l in src.split("\n")), default=0) <= RTL_LINE_MAX:
            return d
        wrap = 10 ** 6                    # no pixel limit: only break over-long lines
    spec = d.get("font")
    if spec is None:
        try: spec = widget.cget("font")
        except Exception: return d
    try:
        text = _wrap_lines(src, _font(widget.master, spec), wrap)
    except Exception:
        return d
    d["text"] = text                      # bidi() is applied per line below
    d["wraplength"] = 0
    return d

_orig_options = tk.Misc._options
def _bidi_options(self, cnf, kw=None):
    def fix(d):
        if d:
            if isinstance(self, tk.Label) and ("text" in d or "wraplength" in d):
                d = _bidi_label(self, d)
            for k in _BIDI_KEYS & set(d):
                d[k] = bidi(d[k])
        return d
    if isinstance(cnf, dict):
        cnf = fix(dict(cnf))
    return _orig_options(self, cnf, fix(dict(kw)) if kw else kw)
tk.Misc._options = _bidi_options
_orig_text_insert = tk.Text.insert
def _bidi_text_insert(self, index, chars, *args):
    return _orig_text_insert(self, index, bidi(chars), *args)
tk.Text.insert = _bidi_text_insert

APP_NAME    = "ReproPrep"
APP_VERSION = "2.1.2"
OLD_NAMES   = ("ClipKit", "Konverta")     # earlier names, newest first: settings carry over

# ── Optional libraries: each feature switches itself off if its library is missing ──
try:
    from tkinterdnd2 import TkinterDnD, DND_FILES
    HAS_DND = True
except Exception:
    HAS_DND = False
try:
    from watchdog.observers import Observer
    from watchdog.events import FileSystemEventHandler
    HAS_WATCHDOG = True
except Exception:
    HAS_WATCHDOG = False
try:
    from PIL import Image, ImageDraw, ImageTk
    HAS_PIL = True
except Exception:
    HAS_PIL = False
try:
    import pystray
    HAS_TRAY = HAS_PIL
except Exception:
    HAS_TRAY = False
try:
    from winotify import Notification
    HAS_TOAST = True
except Exception:
    HAS_TOAST = False
try:
    import pillow_heif
    pillow_heif.register_heif_opener()
    HAS_HEIF = HAS_PIL
except Exception:
    HAS_HEIF = False
try:
    import qrcode
    HAS_QR = HAS_PIL
except Exception:
    HAS_QR = False

# ── Paths & settings ──────────────────────────────────────────────────────────
FROZEN        = getattr(sys, 'frozen', False)
APPDATA       = os.environ.get("APPDATA", os.path.expanduser("~"))
DATA_DIR      = os.environ.get("REPROPREP_HOME") or os.path.join(APPDATA, APP_NAME)
SETTINGS_PATH = os.path.join(DATA_DIR, "settings.json")
UNDO_PATH     = os.path.join(DATA_DIR, "last_rename.json")
DOWNLOADS     = os.path.join(os.path.expanduser("~"), "Downloads")

def documents_folder():
    """The real Documents folder (it may be redirected to OneDrive)."""
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                             r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders")
        val, _ = winreg.QueryValueEx(key, "Personal")
        winreg.CloseKey(key)
        return os.path.expandvars(val)
    except OSError:
        return os.path.join(os.path.expanduser("~"), "Documents")

DEFAULTS = {
    "convert_folder": DOWNLOADS, "convert_output": "", "auto_convert": False,
    "rename_folder": DOWNLOADS,  "rename_output": "",  "auto_rename": False,
    "rename_only_new": True,
    "original_action": "recycle",            # recycle | keep | delete
    "formats": {"mov": True, "webm": True, "mkv": True, "heic": True},
    "compress": False, "max_mb": 25, "max_height": 1080,
    "gif_width": 480, "gif_fps": 12,
    "notify": True, "close_to_tray": True, "start_minimized": True,
    "phone_enabled": True, "phone_folder": os.path.join(documents_folder(), "Phone Uploads"),
    "phone_convert": True, "phone_port": 8765, "phone_token": "", "phone_ip": "",
    "language": "en",
    "_tray_hint_shown": False,
}

def resource_path(name):
    base = sys._MEIPASS if FROZEN else os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, name)

ICON_PATH = resource_path("reproprep.ico")

def load_settings():
    s = json.loads(json.dumps(DEFAULTS))
    try:
        with open(SETTINGS_PATH, encoding="utf-8-sig") as f:
            saved = json.load(f)
        for k, v in saved.items():
            if k in s and isinstance(s[k], dict) and isinstance(v, dict):
                s[k].update(v)
            elif k in s:
                s[k] = v
    except Exception:
        pass
    return s

def save_settings(s):
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        tmp = SETTINGS_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(s, f, indent=2)
        os.replace(tmp, SETTINGS_PATH)
    except Exception:
        pass

# ── Start with Windows ────────────────────────────────────────────────────────
# A normal install uses the registry Run key. The Microsoft Store (MSIX) version
# can't: Windows hides its registry writes, so it uses the package's StartupTask.
STARTUP_KEY  = r"Software\Microsoft\Windows\CurrentVersion\Run"
STARTUP_TASK = "ReproPrepStartup"      # must match the TaskId in AppxManifest.xml

def is_packaged():
    """True when running as an installed Microsoft Store (MSIX) app."""
    try:
        n = ctypes.c_uint32(0)
        return ctypes.windll.kernel32.GetCurrentPackageFullName(ctypes.byref(n), None) != 15700
    except Exception:
        return False

PACKAGED = is_packaged()

def _startup_task():
    import asyncio
    from winrt.windows.applicationmodel import StartupTask
    return asyncio, StartupTask

def _task_call(fn):
    """Run a StartupTask coroutine to completion; None if anything fails."""
    try:
        asyncio, StartupTask = _startup_task()
        async def go():
            task = await StartupTask.get_async(STARTUP_TASK)
            return await fn(task)
        return asyncio.run(go())
    except Exception:
        return None

def launched_by_startup_task():
    """True when the Store version was started by Windows at sign-in."""
    if not PACKAGED:
        return False
    try:
        from winrt.windows.applicationmodel import AppInstance
        from winrt.windows.applicationmodel.activation import ActivationKind
        args = AppInstance.get_activated_event_args()
        return args is not None and args.kind == ActivationKind.STARTUP_TASK
    except Exception:
        return False

def _task_enabled_state(task):
    from winrt.windows.applicationmodel import StartupTaskState
    return task.state in (StartupTaskState.ENABLED, StartupTaskState.ENABLED_BY_POLICY)

def startup_command(minimized):
    if FROZEN:
        cmd = f'"{sys.executable}"'
    else:
        pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        cmd = f'"{pyw if os.path.exists(pyw) else sys.executable}" "{os.path.abspath(__file__)}"'
    return cmd + (" --minimized" if minimized else "")

def get_startup_value(name=APP_NAME):
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_KEY, 0, winreg.KEY_READ)
        val, _ = winreg.QueryValueEx(key, name)
        winreg.CloseKey(key)
        return val
    except OSError:
        return None

def _delete_startup(name):
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_KEY, 0, winreg.KEY_SET_VALUE)
        try: winreg.DeleteValue(key, name)
        except FileNotFoundError: pass
        winreg.CloseKey(key)
    except Exception:
        pass

def set_startup(enable, minimized=True):
    """Turn Start with Windows on or off. Returns the state it actually ended up in."""
    if PACKAGED:
        async def change(task):
            if enable:
                await task.request_enable_async()
            else:
                task.disable()
            return _task_enabled_state(task)
        r = _task_call(change)
        return bool(r) if r is not None else is_startup_enabled()
    if not enable:
        _delete_startup(APP_NAME); return False
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_KEY, 0, winreg.KEY_SET_VALUE)
        winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, startup_command(minimized))
        winreg.CloseKey(key)
        return True
    except Exception:
        return False

def is_startup_enabled():
    if PACKAGED:
        async def check(task):
            return _task_enabled_state(task)
        return bool(_task_call(check))
    return get_startup_value() is not None

def migrate_old_names():
    """Carry settings and the startup entry over from the app's earlier names (ClipKit, Konverta)."""
    if not os.environ.get("REPROPREP_HOME") and not os.path.exists(SETTINGS_PATH):
        for old in OLD_NAMES:
            old_dir = os.path.join(APPDATA, old)
            if not os.path.isfile(os.path.join(old_dir, "settings.json")):
                continue
            try:
                os.makedirs(DATA_DIR, exist_ok=True)
                for n in ("settings.json", "last_rename.json"):
                    if os.path.exists(os.path.join(old_dir, n)):
                        shutil.copy2(os.path.join(old_dir, n), os.path.join(DATA_DIR, n))
            except Exception:
                pass
            break
    if FROZEN and not PACKAGED and not os.environ.get("REPROPREP_HOME"):   # test runs never touch startup
        for old in OLD_NAMES:
            if get_startup_value(old) is not None:
                _delete_startup(old)
                set_startup(True, load_settings()["start_minimized"])

def repair_startup_path(minimized):
    """If the app was moved, point the startup entry at where it is now."""
    if (FROZEN and not PACKAGED and not os.environ.get("REPROPREP_HOME")
            and is_startup_enabled() and get_startup_value() != startup_command(minimized)):
        set_startup(True, minimized)

# ── File helpers ──────────────────────────────────────────────────────────────
CREATE_NO_WINDOW = 0x08000000

def unique_path(path):
    if not os.path.exists(path):
        return path
    base, ext = os.path.splitext(path)
    n = 2
    while os.path.exists(f"{base} ({n}){ext}"):
        n += 1
    return f"{base} ({n}){ext}"

class _SHFILEOPSTRUCTW(ctypes.Structure):
    _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT),
                ("pFrom", wintypes.LPCWSTR), ("pTo", wintypes.LPCWSTR),
                ("fFlags", ctypes.c_uint16), ("fAnyOperationsAborted", wintypes.BOOL),
                ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", wintypes.LPCWSTR)]

def send_to_recycle_bin(path):
    FO_DELETE, FOF_SILENT, FOF_NOCONFIRMATION, FOF_ALLOWUNDO, FOF_NOERRORUI = 3, 0x4, 0x10, 0x40, 0x400
    op = _SHFILEOPSTRUCTW(None, FO_DELETE, os.path.abspath(path) + "\0", None,
                          FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_SILENT | FOF_NOERRORUI,
                          False, None, None)
    res = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    return res == 0 and not op.fAnyOperationsAborted and not os.path.exists(path)

def handle_original(path, action, log):
    name = os.path.basename(path)
    try:
        if action == "recycle":
            if send_to_recycle_bin(path):
                log(T("orig_recycled", name=name), "muted")
            else:
                log(T("orig_recycle_fail", name=name), "error")
        elif action == "delete":
            os.remove(path)
            log(T("orig_deleted", name=name), "muted")
    except Exception as e:
        log(T("orig_remove_fail", name=name, err=e), "error")

def wait_until_stable(path, keep_going=lambda: True, checks=2, interval=1.0, timeout=900):
    """Wait until a file stops growing and nothing else has it open for writing."""
    start, last, same = time.time(), -1, 0
    while keep_going() and time.time() - start < timeout:
        try:
            size = os.path.getsize(path)
        except OSError:
            return False
        if size == last and size > 0:
            same += 1
            if same >= checks:
                try:
                    with open(path, "ab"):
                        return True
                except OSError:
                    same = 0
        else:
            same, last = 0, size
        time.sleep(interval)
    return False

# ── FFmpeg ────────────────────────────────────────────────────────────────────
def get_ffmpeg_path():
    candidates = []
    if FROZEN:
        candidates.append(os.path.join(sys._MEIPASS, "ffmpeg.exe"))
    candidates += [resource_path("ffmpeg.exe"), r"C:\ffmpeg\bin\ffmpeg.exe", shutil.which("ffmpeg") or ""]
    for c in candidates:
        if c and os.path.exists(c):
            return c
    return r"C:\ffmpeg\bin\ffmpeg.exe"

def run_ffmpeg(args):
    ff = get_ffmpeg_path()
    if not os.path.exists(ff):
        return 1, T("ffmpeg_missing", path=ff)
    r = subprocess.run([ff, "-hide_banner", "-nostdin"] + args, stdout=subprocess.DEVNULL,
                       stderr=subprocess.PIPE, creationflags=CREATE_NO_WINDOW)
    return r.returncode, r.stderr.decode("utf-8", "replace")

def get_duration(path):
    _, err = run_ffmpeg(["-i", path])
    m = re.search(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)", err)
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else None

class TimeFormatError(ValueError):
    pass

def parse_time(text):
    """'75', '1:15' or '0:01:15' -> seconds. Empty -> None."""
    text = (text or "").strip()
    if not text:
        return None
    parts = text.split(":")
    if len(parts) > 3 or not all(re.fullmatch(r"\d+(\.\d+)?", p) for p in parts):
        raise TimeFormatError(T("bad_time", text=text))
    secs = 0.0
    for p in parts:
        secs = secs * 60 + float(p)
    return secs

def _clip_args(start, end):
    args = []
    if start is not None: args += ["-ss", f"{start:.3f}"]
    if end is not None:   args += ["-to", f"{end:.3f}"]
    return args

H264 = ["-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]

def compress_video(src, dest, max_mb, max_height):
    dur = get_duration(src)
    scale = ["-vf", f"scale=-2:'min({int(max_height)},ih)'"]
    if dur and dur > 0:
        total_kbps = max_mb * 8192 * 0.92 / dur
        v = max(int(total_kbps - 96), 120)
        rate = ["-b:v", f"{v}k", "-maxrate", f"{int(v * 1.4)}k", "-bufsize", f"{v * 2}k"]
    else:
        rate = ["-crf", "28"]
    code, err = run_ffmpeg(["-i", src] + scale + H264 + rate + ["-c:a", "aac", "-b:a", "96k", dest, "-y"])
    return code == 0 and os.path.exists(dest), err

def convert_video(src, out_dir, settings, log):
    base = os.path.splitext(os.path.basename(src))[0]
    dest = unique_path(os.path.join(out_dir, base + ".mp4"))
    ext = os.path.splitext(src)[1].lower()
    ok = False
    if ext == ".mov":   # fast path: repackage without re-encoding
        code, _ = run_ffmpeg(["-i", src, "-c", "copy", "-movflags", "+faststart", dest, "-y"])
        ok = code == 0 and os.path.exists(dest)
    if not ok:
        code, err = run_ffmpeg(["-i", src] + H264 + ["-crf", "23", "-c:a", "aac", "-b:a", "128k", dest, "-y"])
        ok = code == 0 and os.path.exists(dest)
        if not ok:
            if os.path.exists(dest): os.remove(dest)
            log(T("failed", name=os.path.basename(src)), "error")
            return None
    if settings["compress"] and os.path.getsize(dest) > settings["max_mb"] * 1024 * 1024:
        size_before = os.path.getsize(dest) / 1048576
        tmp = dest[:-4] + ".compressing.mp4"
        ok, _ = compress_video(dest, tmp, settings["max_mb"], settings["max_height"])
        if ok:
            os.replace(tmp, dest)
            log(T("shrunk", a=size_before, b=os.path.getsize(dest) / 1048576), "info")
        else:
            if os.path.exists(tmp): os.remove(tmp)
            log(T("shrink_fail"), "error")
    return dest

def heic_to_jpg(src, out_dir):
    img = Image.open(src)
    dest = unique_path(os.path.join(out_dir, os.path.splitext(os.path.basename(src))[0] + ".jpg"))
    exif = img.info.get("exif")
    rgb = img.convert("RGB")
    if exif: rgb.save(dest, "JPEG", quality=92, exif=exif)
    else:    rgb.save(dest, "JPEG", quality=92)
    return dest

def trim_video(src, start, end, out_dir):
    dest = unique_path(os.path.join(out_dir, os.path.splitext(os.path.basename(src))[0] + " (trimmed).mp4"))
    code, err = run_ffmpeg(["-i", src] + _clip_args(start, end) + H264 +
                           ["-crf", "23", "-c:a", "aac", "-b:a", "128k", dest, "-y"])
    return (dest if code == 0 and os.path.exists(dest) else None), err

def make_gif(src, start, end, out_dir, width, fps):
    dest = unique_path(os.path.join(out_dir, os.path.splitext(os.path.basename(src))[0] + ".gif"))
    vf = (f"fps={int(fps)},scale={int(width)}:-1:flags=lanczos,"
          "split[a][b];[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4")
    code, err = run_ffmpeg(["-i", src] + _clip_args(start, end) + ["-vf", vf, "-loop", "0", dest, "-y"])
    return (dest if code == 0 and os.path.exists(dest) else None), err

# ── File renamer ──────────────────────────────────────────────────────────────
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".gif", ".webp", ".tiff", ".heic"}
VIDEO_EXTS = {".mp4", ".mov", ".avi", ".mkv", ".wmv", ".flv", ".webm"}
IMG_NAME = re.compile(r"^(\d{5})(?: \(\d+\))?\.[^.]+$")
VID_NAME = re.compile(r"^Vid (\d{3,})(?: \(\d+\))?\.[^.]+$", re.I)

def media_kind(name):
    ext = os.path.splitext(name)[1].lower()
    return "img" if ext in IMAGE_EXTS else "vid" if ext in VIDEO_EXTS else None

def highest_numbers(folder):
    img = vid = 0
    try:
        for f in os.listdir(folder):
            m = IMG_NAME.match(f)
            if m: img = max(img, int(m.group(1)))
            m = VID_NAME.match(f)
            if m: vid = max(vid, int(m.group(1)))
    except OSError:
        pass
    return img, vid

def _new_name(kind, n, ext):
    return f"{n:05d}{ext}" if kind == "img" else f"Vid {n:03d}{ext}"

def plan_rename_all(folder, out_dir=None):
    """Number every image/video in the folder by creation date.
    With a different output folder, numbering continues after what's already there."""
    out_dir = out_dir or folder
    files = [f for f in os.listdir(folder)
             if os.path.isfile(os.path.join(folder, f)) and media_kind(f)]
    files.sort(key=lambda f: os.path.getctime(os.path.join(folder, f)))
    same = os.path.normcase(os.path.abspath(out_dir)) == os.path.normcase(os.path.abspath(folder))
    img_n, vid_n = (0, 0) if same else highest_numbers(out_dir)
    plan, taken = [], set()
    for f in files:
        kind, ext = media_kind(f), os.path.splitext(f)[1].lower()
        if kind == "img": img_n += 1; n = img_n
        else:             vid_n += 1; n = vid_n
        new = _new_name(kind, n, ext)
        src, dst = os.path.join(folder, f), os.path.join(out_dir, new)
        if same and f == new:
            continue
        if os.path.exists(dst) or dst.lower() in taken:
            continue
        taken.add(dst.lower())
        plan.append((src, dst))
    return plan

def plan_rename_new(paths, out_dir_for):
    """Number only the given new files, continuing after the highest number already used."""
    plan, counters = [], {}
    paths = [p for p in paths if os.path.isfile(p) and media_kind(p)]
    paths.sort(key=lambda p: os.path.getctime(p))
    for p in paths:
        out_dir = out_dir_for(p)
        if out_dir not in counters:
            counters[out_dir] = list(highest_numbers(out_dir))
        c = counters[out_dir]
        kind, ext = media_kind(p), os.path.splitext(p)[1].lower()
        idx = 0 if kind == "img" else 1
        c[idx] += 1
        dst = unique_path(os.path.join(out_dir, _new_name(kind, c[idx], ext)))
        plan.append((p, dst))
    return plan

def apply_rename_plan(plan, log):
    done = []
    for src, dst in plan:
        try:
            if os.path.exists(dst):
                log(T("skip_exists", src=os.path.basename(src), dst=os.path.basename(dst)), "error")
                continue
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.move(src, dst)
            done.append((src, dst))
            log(f"{os.path.basename(src)}  →  {os.path.basename(dst)}", "success")
        except Exception as e:
            log(T("rename_fail", name=os.path.basename(src), err=e), "error")
    if done:
        try:
            os.makedirs(DATA_DIR, exist_ok=True)
            with open(UNDO_PATH, "w", encoding="utf-8") as f:
                json.dump({"time": time.strftime("%Y-%m-%d %H:%M"), "moves": done}, f, indent=1)
        except Exception:
            pass
        log(T("renamed_n", n=len(done)), "info")
    else:
        log(T("nothing_to_rename"), "muted")
    return done

def undo_info():
    try:
        with open(UNDO_PATH, encoding="utf-8-sig") as f:
            return json.load(f)
    except Exception:
        return None

def undo_last_rename(log):
    info = undo_info()
    if not info or not info.get("moves"):
        log(T("nothing_to_undo"), "muted"); return 0
    restored = 0
    for src, dst in reversed(info["moves"]):
        if os.path.exists(dst) and not os.path.exists(src):
            try:
                shutil.move(dst, src); restored += 1
                log(f"{os.path.basename(dst)}  →  {os.path.basename(src)}", "success")
            except Exception as e:
                log(T("restore_fail", name=os.path.basename(src), err=e), "error")
        else:
            log(T("undo_skipped", name=os.path.basename(dst)), "error")
    try: os.remove(UNDO_PATH)
    except OSError: pass
    log(T("undo_done", n=restored), "info")
    return restored

# ── Folder watching (instant with watchdog, polling as a fallback) ─────────────
class FolderWatcher:
    def __init__(self, folder, on_file):
        self.folder, self.on_file = folder, on_file
        self._observer = None
        self._stop = threading.Event()

    def start(self):
        if HAS_WATCHDOG:
            watcher = self
            class Handler(FileSystemEventHandler):
                def on_created(self, e):
                    if not e.is_directory: watcher.on_file(e.src_path)
                def on_moved(self, e):
                    if not e.is_directory: watcher.on_file(e.dest_path)
            self._observer = Observer()
            self._observer.schedule(Handler(), self.folder, recursive=False)
            self._observer.daemon = True
            self._observer.start()
        else:
            threading.Thread(target=self._poll, daemon=True).start()

    def _poll(self):
        seen = set(os.listdir(self.folder))
        while not self._stop.wait(3):
            try:
                now = set(os.listdir(self.folder))
                for f in now - seen:
                    self.on_file(os.path.join(self.folder, f))
                seen = now
            except OSError:
                pass

    def stop(self):
        self._stop.set()
        if self._observer:
            try: self._observer.stop()
            except Exception: pass

class FileQueue:
    """Runs a job for each file, one at a time, after the file has finished arriving."""
    def __init__(self, job, wait=True):
        self.job, self.wait = job, wait
        self.q = queue.Queue()
        self.pending = set()
        self.active = True
        threading.Thread(target=self._worker, daemon=True).start()

    def add(self, path):
        key = os.path.normcase(os.path.abspath(path))
        if key in self.pending:
            return
        self.pending.add(key)
        self.q.put(path)

    def _worker(self):
        while True:
            path = self.q.get()
            try:
                if not self.wait or wait_until_stable(path, lambda: self.active):
                    self.job(path)
            except Exception:
                pass
            finally:
                self.pending.discard(os.path.normcase(os.path.abspath(path)))

# ── Phone upload (a small web page on the local network, opened by scanning a QR code) ──
UPLOAD_PAGE = r"""<!doctype html><html lang="%%LANG%%" dir="%%DIR%%"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>ReproPrep</title>
<style>
*{box-sizing:border-box}body{margin:0;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Tahoma,sans-serif;background:#F5F7F9;color:#0F172A}
.top{background:#0F172A;color:#fff;padding:16px 20px;display:flex;align-items:center;gap:10px;font-weight:600;font-size:18px}
.logo{width:28px;height:28px;border-radius:8px;background:linear-gradient(135deg,#34D399,#047857)}
main{padding:22px 20px 40px;max-width:520px;margin:0 auto}
h1{font-size:23px;margin:4px 0 6px}p{color:#64748B;margin:0 0 20px;font-size:15px;line-height:1.5}
.pick{display:block;border:2px dashed #6EE7B7;background:#ECFDF5;border-radius:16px;padding:36px 16px;text-align:center;color:#047857;font-weight:600;font-size:17px;cursor:pointer}
.pick small{display:block;font-weight:400;color:#64748B;font-size:13px;margin-top:6px}
input{display:none}
.btn{display:block;width:100%;margin-top:16px;padding:15px;border:0;border-radius:12px;background:#059669;color:#fff;font-size:17px;font-weight:600;font-family:inherit}
.btn:disabled{background:#CBD5E1}
.file{background:#fff;border:1px solid #E6E9EE;border-radius:12px;padding:12px 14px;margin-top:10px}
.name{font-size:14px;word-break:break-all;direction:ltr;unicode-bidi:plaintext}.meta{font-size:12px;color:#64748B;margin-top:3px}
.bar{height:6px;background:#E6E9EE;border-radius:3px;margin-top:8px;overflow:hidden}
.bar i{display:block;height:100%;width:0;background:#059669;transition:width .2s}
.ok .meta{color:#047857;font-weight:600}.err .meta{color:#DC2626}
</style></head><body>
<div class="top"><div class="logo"></div>ReproPrep</div>
<main><h1>%%w_title%%</h1>
<p>%%w_intro%%</p>
<label class="pick" for="f">%%w_pick%%<small>%%w_pick_sub%%</small></label>
<input id="f" type="file" accept="image/*,video/*" multiple>
<div id="list"></div>
<button class="btn" id="go" disabled>%%w_upload%%</button></main>
<script>
var L=%%L%%;
var f=document.getElementById('f'),go=document.getElementById('go'),list=document.getElementById('list'),items=[];
var url=location.pathname.replace(/\/$/,'')+'/upload';
function mb(n){return (n/1048576).toFixed(1)+' '+L.mb}
function fill(s,o){for(var k in o){s=s.replace('{'+k+'}',o[k])}return s}
f.onchange=function(){
  list.querySelectorAll('.file:not(.ok):not(.err)').forEach(function(d){d.remove()});
  items=Array.prototype.map.call(f.files,function(file){
    var d=document.createElement('div');d.className='file';
    d.innerHTML='<div class="name"></div><div class="meta"></div><div class="bar"><i></i></div>';
    d.querySelector('.name').textContent=file.name;d.querySelector('.meta').textContent=mb(file.size)+' · '+L.ready;
    list.appendChild(d);return {file:file,d:d}});
  go.disabled=!items.length;go.textContent=items.length>1?fill(L.uploadN,{n:items.length}):L.upload;
};
function send(it){return new Promise(function(done){
  var x=new XMLHttpRequest(),bar=it.d.querySelector('i'),meta=it.d.querySelector('.meta');
  x.open('POST',url);x.setRequestHeader('X-Filename',encodeURIComponent(it.file.name||'upload'));
  x.upload.onprogress=function(e){if(e.lengthComputable){bar.style.width=(e.loaded/e.total*100)+'%';meta.textContent=fill(L.sending,{a:mb(e.loaded),b:mb(e.total)})}};
  x.onload=function(){if(x.status==200){it.d.classList.add('ok');bar.style.width='100%';meta.textContent=L.sent}
    else{it.d.classList.add('err');meta.textContent=L.failed+(x.responseText||x.status)}done()};
  x.onerror=function(){it.d.classList.add('err');meta.textContent=L.lost;done()};
  x.send(it.file)})}
go.onclick=function(){
  var todo=items;items=[];go.disabled=true;f.disabled=true;go.textContent=L.uploading;
  todo.reduce(function(p,it){return p.then(function(){return send(it)})},Promise.resolve()).then(function(){
    f.value='';f.disabled=false;go.textContent=L.done})};
</script></body></html>"""

def build_upload_page():
    """The phone's upload page, in ReproPrep's current language."""
    import html
    words = {"mb": T("mb"), "ready": T("w_ready"), "upload": T("w_upload"), "uploadN": STRINGS_RAW("w_upload_n"),
             "sending": STRINGS_RAW("w_sending"), "sent": T("w_sent"), "failed": T("w_failed"), "lost": T("w_lost"),
             "uploading": T("w_uploading"), "done": T("w_done")}
    page = UPLOAD_PAGE.replace("%%LANG%%", language()).replace("%%DIR%%", "rtl" if is_rtl() else "ltr")
    for key in ("w_title", "w_intro", "w_pick", "w_pick_sub", "w_upload"):
        page = page.replace(f"%%{key}%%", html.escape(T(key)))
    return page.replace("%%L%%", json.dumps(words, ensure_ascii=False).replace("</", "<\\/"))

def STRINGS_RAW(key):
    """A text with its {placeholders} left in, for the phone page to fill."""
    from reproprep_lang import STRINGS
    pair = STRINGS[key]
    return pair[1] if is_rtl() else pair[0]

def safe_filename(name):
    name = os.path.basename((name or "").replace("\\", "/")).strip()
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .")
    return name[-150:] or "upload"

def local_ips():
    """This PC's network addresses, the one used for the internet first."""
    ips = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))          # no packet is sent; this just picks the route
        ips.append(s.getsockname()[0]); s.close()
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            if info[4][0] not in ips: ips.append(info[4][0])
    except OSError:
        pass
    return [ip for ip in ips if not ip.startswith(("127.", "169.254.", "0."))]

class PhoneServer:
    """Serves the upload page and saves what the phone sends. Only the secret link works."""
    MAX_BYTES = 4 * 1024 ** 3

    def __init__(self, token, folder_fn, on_saved):
        self.token, self.folder_fn, self.on_saved = token, folder_fn, on_saved
        self.httpd, self.port = None, None

    def start(self, port):
        srv = self

        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"
            def log_message(self, *a): pass

            def _send(self, code, body, ctype="text/plain; charset=utf-8"):
                b = body.encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(b)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(b)

            def do_GET(self):
                if self.path.split("?")[0].rstrip("/") == f"/u/{srv.token}":
                    self._send(200, build_upload_page(), "text/html; charset=utf-8")
                else:
                    self._send(404, T("srv_expired"))

            def _refuse(self, code, msg, length):
                # read a small body first so the phone sees this message rather than a dropped connection
                if 0 < length <= 16 * 1024 * 1024:
                    try:
                        while length > 0:
                            chunk = self.rfile.read(min(1 << 20, length))
                            if not chunk: break
                            length -= len(chunk)
                    except OSError:
                        pass
                self.close_connection = True
                self._send(code, msg)

            def do_POST(self):
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                except ValueError:
                    length = 0
                if self.path != f"/u/{srv.token}/upload":
                    self._refuse(404, T("srv_expired"), length); return
                if length <= 0 or length > srv.MAX_BYTES:
                    self._refuse(413, T("srv_too_big"), 0); return
                tmp = None
                try:
                    name = safe_filename(urllib.parse.unquote(self.headers.get("X-Filename", "upload")))
                    folder = srv.folder_fn()
                    os.makedirs(folder, exist_ok=True)
                    dest = unique_path(os.path.join(folder, name))
                    tmp = dest + ".part"
                    left = length
                    with open(tmp, "wb") as f:
                        while left > 0:
                            chunk = self.rfile.read(min(1 << 20, left))
                            if not chunk: break
                            f.write(chunk); left -= len(chunk)
                    if left:
                        os.remove(tmp)
                        self.close_connection = True
                        self._send(400, T("srv_interrupted")); return
                    dest = unique_path(dest)          # another upload may have taken the name meanwhile
                    os.replace(tmp, dest)
                    srv.on_saved(dest, length)
                    self._send(200, json.dumps({"ok": True, "name": os.path.basename(dest)}), "application/json")
                except Exception as e:
                    if tmp and os.path.exists(tmp):
                        try: os.remove(tmp)
                        except OSError: pass
                    self.close_connection = True
                    self._send(500, T("srv_save_fail", err=e))

        bind = os.environ.get("REPROPREP_BIND", "0.0.0.0")
        last_err = None
        for p in [port] + list(range(port + 1, port + 20)):
            try:
                self.httpd = http.server.ThreadingHTTPServer((bind, p), Handler)
                self.port = p
                break
            except OSError as e:
                last_err = e
        else:
            raise OSError(f"No free network port ({last_err})")
        self.httpd.daemon_threads = True
        threading.Thread(target=self.httpd.serve_forever, kwargs={"poll_interval": 0.3}, daemon=True).start()

    def stop(self):
        h, self.httpd = self.httpd, None
        if h:
            threading.Thread(target=lambda: (h.shutdown(), h.server_close()), daemon=True).start()

def qr_photo(text, size):
    q = qrcode.QRCode(border=1, error_correction=qrcode.constants.ERROR_CORRECT_M)
    q.add_data(text); q.make(fit=True)
    img = q.make_image(fill_color="#0F172A", back_color="#FFFFFF").convert("RGB")
    return ImageTk.PhotoImage(img.resize((size, size), Image.NEAREST))

# ── Notifications ─────────────────────────────────────────────────────────────
def notify(title, msg, folder=None, tray=None):
    if HAS_TOAST:
        try:
            n = Notification(app_id=APP_NAME, title=title, msg=msg, icon=ICON_PATH)
            if folder:
                n.add_actions(label=T("notif_open"), launch=folder)
            n.show()
            return
        except Exception:
            pass
    if tray is not None:
        try: tray.notify(msg, title)
        except Exception: pass

# ── Design ────────────────────────────────────────────────────────────────────
C = {
    "bg": "#F5F7F9", "card": "#FFFFFF", "border": "#E6E9EE", "input": "#F1F4F7",
    "text": "#0F172A", "muted": "#64748B", "faint": "#94A3B8",
    "accent": "#059669", "accent_hover": "#047857", "accent_lt": "#ECFDF5", "accent_text": "#047857",
    "accent_bright": "#34D399",
    "side": "#0F172A", "side_text": "#CBD5E1", "side_muted": "#64748B", "side_hover": "#172033", "side_active": "#1E293B",
    "red": "#DC2626", "log_bg": "#0F172A", "log_text": "#E2E8F0",
    "log_ok": "#34D399", "log_err": "#F87171", "log_info": "#7DD3FC", "log_muted": "#94A3B8",
    "toggle_off": "#CBD5E1",
}
FONT, FONT_DISPLAY, ICON_FONT = "Segoe UI", "Segoe UI Semibold", None

def setup_fonts(root):
    global FONT, FONT_DISPLAY, ICON_FONT
    fams = set(tkfont.families(root))
    FONT, FONT_DISPLAY = "Segoe UI", "Segoe UI Semibold"
    if not is_rtl():   # the "Variable" fonts have no Arabic letters, so Arabic uses classic Segoe UI
        if "Segoe UI Variable Text" in fams: FONT = "Segoe UI Variable Text"
        if "Segoe UI Variable Display Semib" in fams: FONT_DISPLAY = "Segoe UI Variable Display Semib"
    ICON_FONT = next((f for f in ("Segoe Fluent Icons", "Segoe MDL2 Assets") if f in fams), None)

_img_cache = {}
def rounded_photo(w, h, r, fill, outline=None):
    """Anti-aliased rounded rectangle as a Tk image (cached)."""
    key = (w, h, r, fill, outline)
    img = _img_cache.get(key)
    if img is None:
        s = 3
        im = Image.new("RGBA", (w * s, h * s), (0, 0, 0, 0))
        ImageDraw.Draw(im).rounded_rectangle((0, 0, w * s - 1, h * s - 1), radius=r * s, fill=fill,
                                             outline=outline, width=s if outline else 0)
        img = ImageTk.PhotoImage(im.resize((w, h), Image.LANCZOS))
        if len(_img_cache) > 400: _img_cache.clear()
        _img_cache[key] = img
    return img

def _mix(c1, c2, t):
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))

class RoundBox(tk.Canvas):
    """A rounded panel; put widgets in .body."""
    def __init__(self, parent, parent_bg, fill, outline=None, radius=14, pad=(18, 14), width=None):
        super().__init__(parent, bg=parent_bg, highlightthickness=0, bd=0, height=10,
                         **({"width": width} if width else {}))
        self.fill, self.outline, self.radius = fill, outline, radius
        self.px, self.py = pad
        self.body = tk.Frame(self, bg=fill)
        self._win = self.create_window(self.px, self.py, window=self.body, anchor="nw")
        self.body.bind("<Configure>", self._on_body)
        self.bind("<Configure>", self._on_canvas)
        self.bind("<Map>", self._on_body)
        self.after_idle(self._on_body)

    def _on_body(self, _=None):
        # measure the contents directly: Tk doesn't report sizes for parts outside the visible area
        try:
            h = self.body.winfo_reqheight() + 2 * self.py
        except tk.TclError:
            return
        if int(float(self.cget("height"))) != h:
            self.config(height=h)
        self._redraw()

    def _on_canvas(self, e):
        self.itemconfigure(self._win, width=max(1, e.width - 2 * self.px))
        self.after_idle(self._on_body)
        self._redraw()

    def _redraw(self):
        w, h = self.winfo_width(), int(float(self.cget("height")))
        if w < 4 or h < 4: return
        self.delete("bg")
        if HAS_PIL:
            self._img = rounded_photo(w, h, self.radius, self.fill, self.outline)
            self.create_image(0, 0, image=self._img, anchor="nw", tags="bg")
        else:
            self.create_rectangle(0, 0, w - 1, h - 1, fill=self.fill, outline=self.outline or self.fill, tags="bg")
        self.tag_lower("bg")

class RoundButton(tk.Canvas):
    STYLES = {"primary": ("accent", "accent_hover", "#FFFFFF"),
              "secondary": ("input", "border", "text"),
              "dark": ("#1E293B", "#334155", "#FFFFFF"),
              "sky": ("#0284C7", "#0369A1", "#FFFFFF")}

    def __init__(self, parent, text, command, style="primary", parent_bg=None, small=False):
        fill, hover, fg = (C.get(x, x) for x in self.STYLES[style])
        self.fill, self.hover, self.fg = fill, hover, fg
        self.font = tkfont.Font(family=FONT, size=9 if small else 10, weight="bold")
        self.w = self.font.measure(text) + (24 if small else 34)
        self.h = 30 if small else 38
        super().__init__(parent, width=self.w, height=self.h, bg=parent_bg or C["bg"],
                         highlightthickness=0, bd=0, cursor="hand2")
        self.text, self.command, self.enabled, self._hov = text, command, True, False
        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))
        self.bind("<ButtonRelease-1>", self._click)
        self._draw()

    def _set_hover(self, on):
        self._hov = on; self._draw()

    def _click(self, e):
        if self.enabled and 0 <= e.x <= self.w and 0 <= e.y <= self.h and self.command:
            self.command()

    def invoke(self):
        if self.enabled and self.command: self.command()

    def set_enabled(self, on):
        self.enabled = bool(on)
        self.config(cursor="hand2" if on else "arrow")
        self._draw()

    def _draw(self):
        self.delete("all")
        fill = (self.hover if self._hov else self.fill) if self.enabled else "#E8EBEF"
        fg = self.fg if self.enabled else "#A0AABB"
        if HAS_PIL:
            self._img = rounded_photo(self.w, self.h, 10, fill)
            self.create_image(0, 0, image=self._img, anchor="nw")
        else:
            self.create_rectangle(0, 0, self.w, self.h, fill=fill, outline=fill)
        self.create_text(self.w / 2, self.h / 2, text=self.text, fill=fg, font=self.font)

class Chip(tk.Canvas):
    """A pill that can be selected (used for choices and file types)."""
    def __init__(self, parent, text, selected, command, parent_bg):
        self.font = tkfont.Font(family=FONT, size=9, weight="bold")
        self.w, self.h = self.font.measure(text) + 30, 32
        super().__init__(parent, width=self.w, height=self.h, bg=parent_bg, highlightthickness=0,
                         bd=0, cursor="hand2")
        self.text, self.selected, self.command, self.enabled = text, selected, command, True
        self.bind("<ButtonRelease-1>", lambda e: self.enabled and self.command and self.command())
        self._draw()

    def set(self, selected):
        self.selected = selected; self._draw()

    def disable(self):
        self.enabled = False; self.config(cursor="arrow"); self._draw()

    def _draw(self):
        self.delete("all")
        if not self.enabled:
            fill, out, fg, label = C["input"], None, C["faint"], self.text
        elif self.selected:
            fill, out, fg, label = C["accent_lt"], C["accent"], C["accent_text"], "✓  " + self.text
        else:
            fill, out, fg, label = C["input"], None, C["muted"], self.text
        w = self.font.measure(label) + 30
        if w != self.w:
            self.w = w; self.config(width=w)
        if HAS_PIL:
            self._img = rounded_photo(self.w, self.h, 16, fill, out)
            self.create_image(0, 0, image=self._img, anchor="nw")
        else:
            self.create_rectangle(0, 0, self.w, self.h, fill=fill, outline=out or fill)
        self.create_text(self.w / 2, self.h / 2, text=label, fill=fg, font=self.font)

class ToggleSwitch(tk.Canvas):
    def __init__(self, parent, variable, command=None, bg=None):
        super().__init__(parent, width=44, height=24, highlightthickness=0, bd=0, cursor="hand2", bg=bg)
        self.var, self.command = variable, command
        self._pos = 1.0 if variable.get() else 0.0
        self.bind("<Button-1>", self._toggle)
        variable.trace_add("write", lambda *_: self._animate())
        self._draw()

    def _toggle(self, _=None):
        self.var.set(not self.var.get())
        if self.command:
            self.command()

    def _animate(self):
        target = 1.0 if self.var.get() else 0.0
        diff = target - self._pos
        if abs(diff) < 0.05:
            self._pos = target; self._draw(); return
        self._pos += diff * 0.35
        self._draw()
        self.after(16, self._animate)

    def _draw(self):
        self.delete("all")
        t = round(self._pos, 2)
        col = _mix(C["toggle_off"], C["accent"], t)
        cx = 32 - t * 20 if is_rtl() else 12 + t * 20     # mirrored in right-to-left layouts
        if HAS_PIL:
            self._track = rounded_photo(44, 24, 12, col)
            self._knob = rounded_photo(18, 18, 9, "#FFFFFF")
            self.create_image(0, 0, image=self._track, anchor="nw")
            self.create_image(cx - 9, 3, image=self._knob, anchor="nw")
        else:
            self.create_rectangle(0, 0, 44, 24, fill=col, outline=col)
            self.create_oval(cx - 9, 3, cx + 9, 21, fill="white", outline="")

class ScrollPage(tk.Frame):
    """A page whose content scrolls with the mouse wheel when it's taller than the window."""
    def __init__(self, parent, bg):
        super().__init__(parent, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        self.body = tk.Frame(self.canvas, bg=bg)
        self.body.bind("<Configure>", self._update)
        self._win = self.canvas.create_window((0, 0), window=self.body, anchor="nw")
        self.canvas.bind("<Configure>", lambda e: (self.canvas.itemconfigure(self._win, width=e.width), self._update()))
        self.canvas.pack(fill="both", expand=True)

    def _update(self, _=None):
        self.canvas.configure(scrollregion=(0, 0, self.body.winfo_reqwidth(), self.body.winfo_reqheight()))
        if self.body.winfo_reqheight() <= self.canvas.winfo_height():
            self.canvas.yview_moveto(0)

    def _wheel(self, e):
        if self.body.winfo_reqheight() > self.canvas.winfo_height():
            self.canvas.yview_scroll(int(-e.delta / 120) * 2, "units")

# ── Main app ──────────────────────────────────────────────────────────────────
class App:
    LOGS = ("video", "rename", "tools", "phone")

    def __init__(self, root, start_hidden=False):
        self.root = root
        self._ui_queue = queue.Queue()
        self.s = load_settings()
        set_language(self.s.get("language", "en"))
        self.tray = None
        self.quitting = False
        self.convert_watcher = self.rename_watcher = self.phone_server = None
        self.convert_queue = FileQueue(self._convert_job)
        self.rename_queue = FileQueue(self._rename_job)
        self.phone_queue = FileQueue(self._phone_convert_job, wait=False)
        self.rename_batch, self.rename_timer = [], None
        self.preview_window = None
        # activity logs live outside the widgets, so they survive a language switch
        self.log_hist = {k: [] for k in self.LOGS}
        self.log_text = {}
        self.v_log = lambda msg, tag="muted": self._log("video", msg, tag)
        self.r_log = lambda msg, tag="muted": self._log("rename", msg, tag)
        self.t_log = lambda msg, tag="muted": self._log("tools", msg, tag)
        self.p_log = lambda msg, tag="muted": self._log("phone", msg, tag)

        root.title(APP_NAME)
        root.geometry("840x720")
        root.minsize(760, 580)
        root.configure(bg=C["bg"])
        try: root.iconbitmap(ICON_PATH)
        except Exception: pass
        root.protocol("WM_DELETE_WINDOW", self.on_close)
        root.bind_all("<MouseWheel>", self._on_wheel)
        root.after(50, self._drain_ui_queue)

        self.build_ui("video")
        if not HAS_HEIF:
            self.v_log(T("heic_missing"), "error")
        self.v_log(T("v_ready"), "muted")
        self.r_log(T("r_ready"), "muted")
        self.t_log(T("t_target", mb=self.s["max_mb"]), "muted")

        if HAS_DND:
            try:
                root.drop_target_register(DND_FILES)
                root.dnd_bind("<<Drop>>", self.on_drop)
            except Exception:
                pass
        self._start_tray()
        repair_startup_path(self.s["start_minimized"])
        if self.s["auto_convert"]:  self.v_start()
        if self.s["auto_rename"]:   self.r_start()
        if self.s["phone_enabled"]: self.p_start()
        if start_hidden and self.tray is not None:
            root.withdraw()

    # ── building (and rebuilding after a language switch) ──
    def build_ui(self, page):
        setup_fonts(self.root)
        rtl = is_rtl()
        self.S, self.E = ("right", "left") if rtl else ("left", "right")   # start / end side
        self.A, self.J = ("e", "right") if rtl else ("w", "left")          # anchor / justify
        for w in self.root.winfo_children():
            if not isinstance(w, tk.Toplevel):
                w.destroy()
        self.log_text = {}
        self._build_layout()
        self._build_convert_page()
        self._build_rename_page()
        self._build_tools_page()
        self._build_phone_page()
        self._build_guide_page()
        self._build_settings_page()
        self._sync_state()
        self.show_page(page)

    def px(self, a, b):
        """Horizontal padding (start, end), mirrored for right-to-left."""
        return (b, a) if is_rtl() else (a, b)

    def set_lang(self, code):
        if code == language(): return
        self.set("language", code)
        set_language(code)
        self.build_ui(self.active_page or "video")
        if self.tray is not None:
            try: self.tray.update_menu()
            except Exception: pass

    def _sync_state(self):
        """Make buttons and status lines match what is actually running."""
        if self.convert_watcher:
            self.set_status(self.v_status, True, T("v_status_watching"))
        else:
            self.set_status(self.v_status, False, T("idle"))
        self.v_start_btn.set_enabled(not self.convert_watcher)
        self.v_stop_btn.set_enabled(bool(self.convert_watcher) and not self.v_auto.get())
        if self.rename_watcher:
            self.set_status(self.r_status, True, T("r_status_watching"))
        else:
            self.set_status(self.r_status, False, T("idle"))
        self.r_start_btn.set_enabled(not self.rename_watcher)
        self.r_stop_btn.set_enabled(bool(self.rename_watcher) and not self.r_auto.get())
        self.refresh_undo()
        self._p_refresh()

    # ── helpers ──
    def set(self, key, value):
        self.s[key] = value
        save_settings(self.s)

    def out_dir(self, key, src_path):
        d = self.s.get(key) or ""
        if d:
            os.makedirs(d, exist_ok=True)
            return d
        return os.path.dirname(src_path)

    def _on_wheel(self, e):
        try:
            if isinstance(e.widget, tk.Text) or str(e.widget.winfo_toplevel()) != str(self.root):
                return
        except Exception:
            return
        page = self.pages.get(self.active_page)
        if page: page._wheel(e)

    def ui(self, fn):
        """Run fn on the UI thread (safe to call from any thread)."""
        if threading.current_thread() is threading.main_thread():
            fn()
        else:
            self._ui_queue.put(fn)

    def _drain_ui_queue(self):
        try:
            while True:
                try: self._ui_queue.get_nowait()()
                except queue.Empty: break
                except Exception: pass
        finally:
            if not self.quitting:
                self.root.after(50, self._drain_ui_queue)

    # ── layout ──
    def _build_layout(self):
        root = self.root
        self.sidebar = tk.Frame(root, bg=C["side"], width=230)
        self.sidebar.pack(side=self.S, fill="y")
        self.sidebar.pack_propagate(False)
        self.main = tk.Frame(root, bg=C["bg"])
        self.main.pack(side=self.S, fill="both", expand=True)

        head = tk.Frame(self.sidebar, bg=C["side"])
        head.pack(fill="x", padx=22, pady=(26, 22))
        self._logo = None
        if HAS_PIL:
            try:
                self._logo = ImageTk.PhotoImage(Image.open(ICON_PATH).convert("RGBA").resize((36, 36), Image.LANCZOS))
            except Exception:
                self._logo = None
        if self._logo:
            tk.Label(head, image=self._logo, bg=C["side"]).pack(side=self.S)
        nf = tk.Frame(head, bg=C["side"])
        nf.pack(side=self.S, padx=12)
        tk.Label(nf, text=APP_NAME, font=(FONT_DISPLAY, 15), bg=C["side"], fg="#FFFFFF").pack(anchor=self.A)
        tk.Label(nf, text=T("version", v=APP_VERSION), font=(FONT, 8), bg=C["side"],
                 fg=C["side_muted"]).pack(anchor=self.A)

        tk.Label(self.sidebar, text=T("tools_hdr"), font=(FONT, 8, "bold"), bg=C["side"], fg=C["side_muted"]).pack(
            anchor=self.A, padx=26, pady=(0, 6))
        # (key, icon-font glyph, fallback, text key)
        self.nav_items = [("video", "", "▶", "nav_video"), ("rename", "", "✎", "nav_rename"),
                          ("tools", "", "✂", "nav_tools"), ("phone", "", "☎", "nav_phone"),
                          ("guide", "", "?", "nav_guide"), ("settings", "", "⚙", "nav_settings")]
        self.active_page, self.nav_btns, self.pages = None, {}, {}
        nav = tk.Frame(self.sidebar, bg=C["side"])
        nav.pack(fill="x", padx=12)
        for key, glyph, fallback, label in self.nav_items:
            if key == "guide":
                tk.Frame(nav, bg=C["side"], height=14).pack(fill="x")
            row = tk.Frame(nav, bg=C["side"], cursor="hand2")
            row.pack(fill="x", pady=1)
            bar = tk.Frame(row, bg=C["side"], width=3)
            bar.pack(side=self.S, fill="y")
            ic = tk.Label(row, text=glyph if ICON_FONT else fallback, width=2,
                          font=(ICON_FONT, 11) if ICON_FONT else (FONT, 11), bg=C["side"], fg=C["side_text"])
            ic.pack(side=self.S, padx=self.px(12, 8), pady=11)
            tx = tk.Label(row, text=T(label), font=(FONT, 10), anchor=self.A, bg=C["side"], fg=C["side_text"])
            tx.pack(side=self.S, fill="x", expand=True, padx=self.px(0, 8))
            parts = (row, ic, tx)
            for w in parts:
                w.bind("<Button-1>", lambda e, k=key: self.show_page(k))
                w.bind("<Enter>", lambda e, k=key, p=parts: self.active_page != k and [x.config(bg=C["side_hover"]) for x in p])
                w.bind("<Leave>", lambda e, k=key, p=parts: self.active_page != k and [x.config(bg=C["side"]) for x in p])
            self.nav_btns[key] = (row, ic, tx, bar)
            self.pages[key] = ScrollPage(self.main, C["bg"])

        foot = tk.Frame(self.sidebar, bg=C["side"])
        foot.pack(side="bottom", fill="x", padx=24, pady=20)
        sw = tk.Frame(foot, bg=C["side"], cursor="hand2")
        sw.pack(anchor=self.A, pady=(0, 10))
        parts = [tk.Label(sw, text="" if ICON_FONT else "", font=(ICON_FONT or FONT, 10), bg=C["side"],
                          fg=C["accent_bright"], cursor="hand2"),
                 tk.Label(sw, text=T("lang_switch"), font=("Segoe UI", 9, "bold"), bg=C["side"],
                          fg=C["accent_bright"], cursor="hand2")]
        for w in parts:
            w.pack(side=self.S, padx=self.px(0, 6))
            w.bind("<Button-1>", lambda e: self.set_lang("en" if is_rtl() else "ar"))
        if HAS_DND:
            tk.Label(foot, text=T("drop_anywhere"), font=(FONT, 8), bg=C["side"],
                     fg=C["side_text"], wraplength=180, justify=self.J).pack(anchor=self.A)
        tk.Label(foot, text=T("made_with"), font=(FONT, 8), bg=C["side"],
                 fg=C["side_muted"]).pack(anchor=self.A, pady=(2, 0))

    def show_page(self, key):
        self.active_page = key
        for k, (row, ic, tx, bar) in self.nav_btns.items():
            on = k == key
            for w in (row, ic, tx):
                w.config(bg=C["side_active"] if on else C["side"])
            ic.config(fg=C["accent_bright"] if on else C["side_text"])
            tx.config(fg="#FFFFFF" if on else C["side_text"], font=(FONT, 10, "bold") if on else (FONT, 10))
            bar.config(bg=C["accent_bright"] if on else C["side"])
        for k, p in self.pages.items():
            if k == key: p.pack(fill="both", expand=True)
            else:        p.pack_forget()

    # ── UI building blocks ──
    def wlabel(self, parent, text, font=None, fg=None, bg=None, pady=(0, 0)):
        """A label whose text wraps to the width it is given."""
        lbl = tk.Label(parent, text=text, font=font or (FONT, 10), fg=fg or C["text"], bg=bg or C["card"],
                       justify=self.J, anchor=self.A, wraplength=420)
        lbl.pack(fill="x", pady=pady)
        lbl.bind("<Configure>", lambda e: e.widget.config(wraplength=max(120, e.width - 6)))
        return lbl

    def page_title(self, parent, title, subtitle):
        hdr = tk.Frame(parent, bg=C["bg"])
        hdr.pack(fill="x", padx=32, pady=(30, 4))
        tk.Label(hdr, text=title, font=(FONT_DISPLAY, 21), bg=C["bg"], fg=C["text"]).pack(anchor=self.A)
        self.wlabel(hdr, subtitle, (FONT, 10), C["muted"], C["bg"], pady=(2, 0))

    def card(self, parent, title=None, pady=(14, 0)):
        box = RoundBox(parent, C["bg"], C["card"], outline=C["border"], radius=14, pad=(20, 16))
        box.pack(fill="x", padx=32, pady=pady)
        if title:
            tk.Label(box.body, text=title, font=(FONT, 8, "bold"), bg=C["card"], fg=C["faint"]).pack(
                anchor=self.A, pady=(0, 8))
        return box.body

    def hint(self, parent, text):
        self.wlabel(parent, text, (FONT, 8), C["muted"], pady=(8, 0))

    def text_input(self, parent, var, width=None):
        box = RoundBox(parent, C["card"], C["input"], radius=9, pad=(12, 8), width=width)
        e = tk.Entry(box.body, textvariable=var, font=(FONT, 10), bg=C["input"], fg=C["text"], relief="flat",
                     bd=0, highlightthickness=0, insertbackground=C["text"])
        e.pack(fill="x")
        return box

    def path_picker(self, parent, key, kind="folder", clearable=False, var=None):
        var = var or tk.StringVar(value=self.s.get(key, "") if key else "")
        row = tk.Frame(parent, bg=C["card"])
        row.pack(fill="x")
        if key:
            var.trace_add("write", lambda *_: self.set(key, var.get().strip()))

        def browse():
            if kind == "folder":
                p = filedialog.askdirectory(initialdir=var.get() or DOWNLOADS)
            else:
                p = filedialog.askopenfilename(filetypes=[(T("ft_videos"), "*.mp4 *.mov *.webm *.mkv *.avi"),
                                                          (T("ft_all"), "*.*")])
            if p: var.set(os.path.normpath(p))
        RoundButton(row, T("browse"), browse, "secondary", parent_bg=C["card"]).pack(side=self.E, padx=self.px(8, 0))
        if clearable:
            clr = tk.Label(row, text=T("clear"), font=(FONT, 9), bg=C["card"], fg=C["muted"], cursor="hand2")
            clr.pack(side=self.E, padx=self.px(10, 2))
            clr.bind("<Button-1>", lambda e: var.set(""))
        self.text_input(row, var).pack(side=self.S, fill="x", expand=True)
        return var

    def toggle_row(self, parent, text, subtitle, key=None, command=None, var=None):
        var = var or tk.BooleanVar(value=bool(self.s.get(key)))
        row = tk.Frame(parent, bg=C["card"])
        row.pack(fill="x", pady=2)

        def changed():
            if key: self.set(key, var.get())
            if command: command()
        ToggleSwitch(row, variable=var, command=changed, bg=C["card"]).pack(side=self.E, padx=self.px(12, 0))
        left = tk.Frame(row, bg=C["card"])
        left.pack(side=self.S, fill="x", expand=True)
        tk.Label(left, text=text, font=(FONT, 10), bg=C["card"], fg=C["text"]).pack(anchor=self.A)
        if subtitle:
            self.wlabel(left, subtitle, (FONT, 8), C["muted"])
        return var

    def divider(self, parent):
        tk.Frame(parent, bg=C["border"], height=1).pack(fill="x", pady=10)

    def status_row(self, parent):
        row = tk.Frame(parent, bg=C["card"])
        row.pack(fill="x")
        dot = tk.Canvas(row, width=12, height=12, bg=C["card"], highlightthickness=0, bd=0)
        dot.pack(side=self.S, padx=self.px(0, 10))
        lbl = tk.Label(row, font=(FONT, 10), bg=C["card"])
        lbl.pack(side=self.S)
        return {"dot": dot, "lbl": lbl}

    def set_status(self, st, active, text):
        col = C["accent"] if active else C["faint"]
        st["dot"].delete("all")
        if HAS_PIL:
            st["img"] = rounded_photo(10, 10, 5, col)
            st["dot"].create_image(1, 1, image=st["img"], anchor="nw")
        else:
            st["dot"].create_oval(1, 1, 11, 11, fill=col, outline="")
        st["lbl"].config(text=text, fg=C["accent_text"] if active else C["muted"])

    # ── activity logs ──
    def log_panel(self, parent, name, height=8):
        box = RoundBox(parent, C["bg"], C["log_bg"], radius=14, pad=(18, 14))
        box.pack(fill="x", padx=32, pady=(14, 28))
        hdr = tk.Frame(box.body, bg=C["log_bg"]); hdr.pack(fill="x", pady=(0, 6))
        tk.Label(hdr, text=T("activity"), font=(FONT, 8, "bold"), bg=C["log_bg"], fg=C["log_muted"]).pack(side=self.S)
        mono = "Cascadia Mono" if "Cascadia Mono" in tkfont.families(self.root) else "Consolas"
        txt = tk.Text(box.body, height=height, font=("Segoe UI", 9) if is_rtl() else (mono, 9),
                      bg=C["log_bg"], fg=C["log_text"], relief="flat", bd=0, highlightthickness=0,
                      state="disabled", wrap="word", insertbackground=C["log_text"], spacing1=2, spacing3=2)
        txt.pack(fill="x")
        for tag, col in (("success", C["log_ok"]), ("error", C["log_err"]), ("info", C["log_info"]), ("muted", C["log_muted"])):
            txt.tag_config(tag, foreground=col)
        txt.tag_config("time", foreground="#475569")
        txt.tag_config("dir", justify=self.J)
        clr = tk.Label(hdr, text=T("clear"), font=(FONT, 8), bg=C["log_bg"], fg=C["log_muted"], cursor="hand2")
        clr.pack(side=self.E)

        def clear(_=None):
            self.log_hist[name].clear()
            txt.config(state="normal"); txt.delete("1.0", "end"); txt.config(state="disabled")
        clr.bind("<Button-1>", clear)
        self.log_text[name] = txt
        for entry in self.log_hist[name]:
            self._write_log(name, entry)

    def _log(self, name, msg, tag="muted"):
        entry = (time.strftime("%H:%M"), tag, str(msg))
        hist = self.log_hist[name]
        hist.append(entry)
        if len(hist) > 500: del hist[:-500]
        self.ui(lambda: self._write_log(name, entry))

    def _write_log(self, name, entry):
        txt = self.log_text.get(name)
        if txt is None or not txt.winfo_exists():
            return
        stamp, tag, msg = entry
        icons = {"success": "✓", "error": "✗", "info": "←" if is_rtl() else "→", "muted": "·"}
        txt.config(state="normal")
        if is_rtl():
            # Tk lays out differently coloured pieces of a line left to right, so in Arabic the
            # message goes first and the time last: the time then sits at the right-hand edge.
            txt.insert("end", bidi(f"{icons.get(tag, '·')}  {msg}") + "  ", (tag, "dir"))
            txt.insert("end", stamp + "\n", ("time", "dir"))
        else:
            txt.insert("end", stamp + "  ", ("time", "dir"))
            txt.insert("end", f"{icons.get(tag, '·')}  {msg}\n", (tag, "dir"))
        lines = int(txt.index("end-1c").split(".")[0])
        if lines > 500: txt.delete("1.0", f"{lines - 500}.0")
        txt.see("end")
        txt.config(state="disabled")

    def button_row(self, parent):
        bf = tk.Frame(parent, bg=C["bg"])
        bf.pack(fill="x", padx=32, pady=(16, 0))
        return bf

    def buttons(self, parent, *btns):
        for i, b in enumerate(btns):
            b.pack(side=self.S, padx=self.px(0, 8))
        return btns

    # ══ VIDEO CONVERTER ═══════════════════════════════════════════════════════
    def _build_convert_page(self):
        p = self.pages["video"].body
        self.page_title(p, T("nav_video"), T("v_sub"))
        c = self.card(p, T("v_watch_folder"), pady=(18, 0))
        self.v_folder = self.path_picker(c, "convert_folder")
        c = self.card(p, T("v_save_to"))
        self.path_picker(c, "convert_output", clearable=True)
        self.hint(c, T("v_save_hint"))
        c = self.card(p)
        self.v_auto = self.toggle_row(c, T("v_auto"), T("auto_sub"), "auto_convert", self.v_auto_toggle)
        self.divider(c)
        self.v_status = self.status_row(c)
        bf = self.button_row(p)
        self.v_start_btn = RoundButton(bf, T("btn_start"), self.v_start)
        self.v_stop_btn = RoundButton(bf, T("btn_stop"), self.v_stop, "secondary")
        self.buttons(bf, self.v_start_btn, self.v_stop_btn,
                     RoundButton(bf, T("btn_convert_files"), self.v_pick_files, "secondary"))
        self.log_panel(p, "video")

    def v_start(self):
        folder = self.v_folder.get().strip()
        if self.convert_watcher: return
        if not os.path.isdir(folder):
            self.v_log(T("folder_not_found", folder=folder), "error"); return
        self.convert_queue.active = True
        self.convert_watcher = FolderWatcher(folder, self._convert_candidate)
        self.convert_watcher.start()
        self._sync_state()
        self.v_log(T("watching_log", folder=folder), "info")
        for f in os.listdir(folder):         # catch files that were already waiting
            self._convert_candidate(os.path.join(folder, f))

    def v_stop(self):
        if self.convert_watcher:
            self.convert_watcher.stop()
            self.convert_watcher = None
            self.v_log(T("stopped"), "muted")
        self.convert_queue.active = False
        self._sync_state()

    def v_auto_toggle(self):
        if self.v_auto.get(): self.v_start()
        else:                 self.v_stop()

    def _wanted_for_convert(self, path):
        ext = os.path.splitext(path)[1].lower().lstrip(".")
        if ext == "heic" and not HAS_HEIF: return False
        return self.s["formats"].get(ext, False)

    def _convert_candidate(self, path):
        if os.path.isfile(path) and self._wanted_for_convert(path):
            self.v_log(T("found", name=os.path.basename(path)), "info")
            self.convert_queue.add(path)

    def v_pick_files(self):
        paths = filedialog.askopenfilenames(filetypes=[(T("ft_recordings"), "*.mov *.webm *.mkv *.heic"),
                                                       (T("ft_all"), "*.*")])
        self.convert_now(paths)

    def convert_now(self, paths):
        for p in paths:
            ext = os.path.splitext(p)[1].lower()
            if ext in (".mov", ".webm", ".mkv") or (ext == ".heic" and HAS_HEIF):
                self.v_log(T("queued", name=os.path.basename(p)), "info")
                self.convert_queue.add(p)
            else:
                self.v_log(T("cant_convert", name=os.path.basename(p)), "error")

    def _convert_job(self, path, out=None, log=None):
        name = os.path.basename(path)
        log = log or self.v_log
        out = out or self.out_dir("convert_output", path)
        if path.lower().endswith(".heic"):
            try:
                dest = heic_to_jpg(path, out)
            except Exception as e:
                log(T("failed_err", name=name, err=e), "error"); return
        else:
            log(T("converting", name=name), "muted")
            dest = convert_video(path, out, self.s, log)
            if not dest: return
        log(T("converted", name=os.path.basename(dest)), "success")
        handle_original(path, self.s["original_action"], log)
        if self.s["notify"]:
            notify(T("n_converted"), os.path.basename(dest), os.path.dirname(dest), self.tray)

    # ══ FILE RENAMER ══════════════════════════════════════════════════════════
    def _build_rename_page(self):
        p = self.pages["rename"].body
        self.page_title(p, T("nav_rename"), T("r_sub"))
        c = self.card(p, T("r_target"), pady=(18, 0))
        self.r_folder = self.path_picker(c, "rename_folder")
        c = self.card(p, T("r_move_to"))
        self.path_picker(c, "rename_output", clearable=True)
        self.hint(c, T("r_hint"))
        c = self.card(p)
        self.r_auto = self.toggle_row(c, T("r_auto"), T("auto_sub"), "auto_rename", self.r_auto_toggle)
        self.divider(c)
        self.toggle_row(c, T("r_only_new"), T("r_only_new_sub"), "rename_only_new")
        self.divider(c)
        self.r_status = self.status_row(c)
        bf = self.button_row(p)
        self.r_undo_btn = RoundButton(bf, T("btn_undo"), self.undo_now, "secondary")
        self.r_start_btn = RoundButton(bf, T("btn_watch"), self.r_start, "dark")
        self.r_stop_btn = RoundButton(bf, T("btn_stop"), self.r_stop, "secondary")
        self.buttons(bf, RoundButton(bf, T("btn_rename_now"), self.rename_now), self.r_undo_btn,
                     self.r_start_btn, self.r_stop_btn)
        self.log_panel(p, "rename")

    def refresh_undo(self):
        self.r_undo_btn.set_enabled(bool(undo_info()))

    def preview_and_apply(self, plan, title):
        if not plan:
            self.r_log(T("nothing_to_rename"), "muted"); return
        win = tk.Toplevel(self.root)
        win.title(title)
        win.configure(bg=C["bg"])
        win.geometry("600x480")
        win.transient(self.root); win.grab_set()
        try: win.iconbitmap(ICON_PATH)
        except Exception: pass
        tk.Label(win, text=T("prev_n", n=len(plan)), font=(FONT_DISPLAY, 15),
                 bg=C["bg"], fg=C["text"]).pack(anchor=self.A, padx=24, pady=(20, 2))
        dests = {os.path.dirname(d) for _, d in plan}
        same = all(os.path.dirname(s) == os.path.dirname(d) for s, d in plan)
        tk.Label(win, text=T("prev_same") if same else T("prev_moved", dest=", ".join(sorted(dests))),
                 font=(FONT, 9), bg=C["bg"], fg=C["muted"], wraplength=540, justify=self.J).pack(anchor=self.A, padx=24)
        bf = tk.Frame(win, bg=C["bg"]); bf.pack(side="bottom", fill="x", padx=24, pady=(0, 20))
        box = RoundBox(win, C["bg"], C["card"], outline=C["border"], radius=14, pad=(14, 12))
        box.pack(fill="both", expand=True, padx=24, pady=14)
        txt = tk.Text(box.body, font=("Consolas", 9), bg=C["card"], fg=C["text"], relief="flat", bd=0,
                      highlightthickness=0, wrap="none", height=14, spacing1=2, spacing3=2)
        txt.pack(fill="both", expand=True)
        txt.tag_config("new", foreground=C["accent_text"])
        txt.tag_config("arrow", foreground=C["faint"])
        for s, d in plan:
            txt.insert("end", os.path.basename(s)); txt.insert("end", "  →  ", "arrow")
            txt.insert("end", os.path.basename(d) + "\n", "new")
        txt.config(state="disabled")

        def go():
            win.destroy()
            threading.Thread(target=lambda: (apply_rename_plan(plan, self.r_log), self.ui(self.refresh_undo)),
                             daemon=True).start()
        self.preview_confirm = RoundButton(bf, T("btn_rename"), go)
        self.preview_confirm.pack(side=self.E)
        RoundButton(bf, T("btn_cancel"), win.destroy, "secondary").pack(side=self.E, padx=self.px(0, 8))
        self.preview_window = win

    def rename_now(self):
        folder = self.r_folder.get().strip()
        if not os.path.isdir(folder):
            self.r_log(T("folder_not_found", folder=folder), "error"); return
        out = self.s["rename_output"] or folder
        os.makedirs(out, exist_ok=True)
        self.preview_and_apply(plan_rename_all(folder, out), T("prev_title"))

    def rename_dropped(self, paths):
        plan = plan_rename_new(list(paths), lambda p: self.out_dir("rename_output", p))
        if plan: self.preview_and_apply(plan, T("prev_title_drop"))
        else:    self.r_log(T("drop_none"), "error")

    def undo_now(self):
        info = undo_info()
        if not info: return
        if messagebox.askyesno(T("undo_title"), T("undo_q", n=len(info["moves"]), time=info.get("time", "?")),
                               parent=self.root):
            undo_last_rename(self.r_log)
            self.refresh_undo()

    def r_start(self):
        folder = self.r_folder.get().strip()
        if self.rename_watcher: return
        if not os.path.isdir(folder):
            self.r_log(T("folder_not_found", folder=folder), "error"); return
        self.rename_queue.active = True
        self.rename_watcher = FolderWatcher(folder, self._rename_candidate)
        self.rename_watcher.start()
        self._sync_state()
        self.r_log(T("watching_log", folder=folder), "info")
        if not self.s["rename_only_new"]:
            plan = plan_rename_all(folder, self.s["rename_output"] or folder)
            if plan:
                threading.Thread(target=lambda: (apply_rename_plan(plan, self.r_log), self.ui(self.refresh_undo)),
                                 daemon=True).start()

    def r_stop(self):
        if self.rename_watcher:
            self.rename_watcher.stop()
            self.rename_watcher = None
            self.r_log(T("stopped"), "muted")
        self.rename_queue.active = False
        self._sync_state()

    def r_auto_toggle(self):
        if self.r_auto.get(): self.r_start()
        else:                 self.r_stop()

    def _rename_candidate(self, path):
        name = os.path.basename(path)
        if os.path.isfile(path) and media_kind(name) and not IMG_NAME.match(name) and not VID_NAME.match(name):
            self.rename_queue.add(path)

    def _rename_job(self, path):
        # gather files that land together (e.g. several screenshots) into one batch
        self.rename_batch.append(path)
        if self.rename_timer: self.rename_timer.cancel()
        self.rename_timer = threading.Timer(2.0, self._flush_rename_batch)
        self.rename_timer.daemon = True
        self.rename_timer.start()

    def _flush_rename_batch(self):
        batch, self.rename_batch = self.rename_batch, []
        if self.rename_watcher is None:
            return
        if not self.s["rename_only_new"]:
            folder = self.s["rename_folder"]
            plan = plan_rename_all(folder, self.s["rename_output"] or folder)
        else:
            plan = plan_rename_new(batch, lambda p: self.out_dir("rename_output", p))
        self.r_log(T("r_batch", n=len(batch)), "info")
        done = apply_rename_plan(plan, self.r_log)
        self.ui(self.refresh_undo)
        if done and self.s["notify"]:
            notify(T("n_renamed"), T("n_renamed_msg", n=len(done)), os.path.dirname(done[-1][1]), self.tray)

    # ══ TRIM & GIF ════════════════════════════════════════════════════════════
    def _build_tools_page(self):
        p = self.pages["tools"].body
        self.page_title(p, T("nav_tools"), T("t_sub"))
        c = self.card(p, T("t_video"), pady=(18, 0))
        old = self.t_src.get() if hasattr(self, "t_src") else ""
        self.t_src = self.path_picker(c, None, kind="file", var=tk.StringVar(value=old))
        self.hint(c, T("t_hint"))
        c = self.card(p, T("t_clip"))
        row = tk.Frame(c, bg=C["card"]); row.pack(fill="x")
        keep = lambda name, default: getattr(self, name).get() if hasattr(self, name) else default
        self.t_start = tk.StringVar(value=keep("t_start", ""))
        self.t_end = tk.StringVar(value=keep("t_end", ""))
        self.t_gw = tk.StringVar(value=str(self.s["gif_width"]))
        self.t_gf = tk.StringVar(value=str(self.s["gif_fps"]))
        for label, var, w in ((T("t_start"), self.t_start, 86), (T("t_end"), self.t_end, 86),
                              (T("t_gw"), self.t_gw, 70), (T("t_gf"), self.t_gf, 70)):
            col = tk.Frame(row, bg=C["card"]); col.pack(side=self.S, padx=self.px(0, 14))
            tk.Label(col, text=label, font=(FONT, 8), bg=C["card"], fg=C["muted"]).pack(anchor=self.A, pady=(0, 3))
            self.text_input(col, var, width=w).pack(anchor=self.A)
        self.hint(c, T("t_times_hint"))
        bf = self.button_row(p)
        self.t_btns = self.buttons(bf, RoundButton(bf, T("btn_trim"), lambda: self.run_tool("trim")),
                                   RoundButton(bf, T("btn_gif"), lambda: self.run_tool("gif"), "sky"),
                                   RoundButton(bf, T("btn_shrink"), lambda: self.run_tool("shrink"), "dark"))
        self.log_panel(p, "tools")

    def run_tool(self, kind):
        src = self.t_src.get().strip().strip('"')
        if not os.path.isfile(src):
            self.t_log(T("t_pick_first"), "error"); return
        try:
            start, end = parse_time(self.t_start.get()), parse_time(self.t_end.get())
        except TimeFormatError as e:
            self.t_log(str(e), "error"); return
        try:
            gw, gf = int(self.t_gw.get() or 480), int(self.t_gf.get() or 12)
        except ValueError:
            self.t_log(T("t_whole"), "error"); return
        if start is not None and end is not None and end <= start:
            self.t_log(T("t_end_after"), "error"); return
        self.set("gif_width", gw); self.set("gif_fps", gf)
        out = self.out_dir("convert_output", src)
        for b in self.t_btns: b.set_enabled(False)
        self.t_log(T({"trim": "t_trimming", "gif": "t_gifing", "shrink": "t_shrinking"}[kind],
                     name=os.path.basename(src)), "info")

        def work():
            try:
                if kind == "trim":
                    dest, err = trim_video(src, start, end, out)
                elif kind == "gif":
                    dest, err = make_gif(src, start, end, out, gw, gf)
                else:
                    dest = unique_path(os.path.join(out, os.path.splitext(os.path.basename(src))[0] + " (small).mp4"))
                    ok, err = compress_video(src, dest, self.s["max_mb"], self.s["max_height"])
                    dest = dest if ok else None
                if dest:
                    self.t_log(T("t_saved", name=os.path.basename(dest), mb=os.path.getsize(dest) / 1048576), "success")
                    if self.s["notify"]:
                        notify(T("n_done"), os.path.basename(dest), os.path.dirname(dest), self.tray)
                else:
                    last = [l for l in err.strip().splitlines() if l.strip()][-1:] or [T("unknown_error")]
                    self.t_log(T("t_failed", err=last[0][:160]), "error")
            finally:
                self.ui(lambda: [b.set_enabled(True) for b in self.t_btns])
        threading.Thread(target=work, daemon=True).start()

    # ══ PHONE UPLOAD ══════════════════════════════════════════════════════════
    def _build_phone_page(self):
        p = self.pages["phone"].body
        self.page_title(p, T("nav_phone"), T("p_sub"))
        c = self.card(p, pady=(18, 0))
        row = tk.Frame(c, bg=C["card"]); row.pack(fill="x")
        qbox = RoundBox(row, C["card"], "#FFFFFF", outline=C["border"], radius=12, pad=(10, 10), width=220)
        qbox.pack(side=self.S, anchor="n")
        self.p_qr = tk.Label(qbox.body, bg="#FFFFFF", fg=C["muted"], font=(FONT, 9), wraplength=180)
        self.p_qr.pack(pady=2)
        right = tk.Frame(row, bg=C["card"]); right.pack(side=self.S, fill="both", expand=True, padx=self.px(22, 0))
        tk.Label(right, text=T("p_scan"), font=(FONT_DISPLAY, 13), bg=C["card"], fg=C["text"],
                 anchor=self.A).pack(fill="x")
        for key in ("p_step1", "p_step2", "p_step3"):
            self.wlabel(right, T(key), (FONT, 10), C["text"], pady=(7, 0))
        self.p_url_lbl = tk.Label(right, font=(FONT, 8), bg=C["card"], fg=C["muted"], wraplength=270,
                                  justify=self.J, anchor=self.A)
        self.p_url_lbl.pack(anchor=self.A, pady=(14, 0))
        self.p_ipbar = tk.Frame(right, bg=C["card"]); self.p_ipbar.pack(anchor=self.A, pady=(8, 0))
        self.divider(c)
        self.p_status = self.status_row(c)

        c = self.card(p, T("p_save_to"))
        self.path_picker(c, "phone_folder")
        self.hint(c, T("p_hint"))
        c = self.card(p)
        self.p_enabled = self.toggle_row(c, T("p_toggle"), T("p_toggle_sub"), "phone_enabled", self.p_toggle)
        self.divider(c)
        self.toggle_row(c, T("p_convert"), T("p_convert_sub"), "phone_convert")
        bf = self.button_row(p)
        self.buttons(bf, RoundButton(bf, T("btn_open_folder"), self.p_open_folder),
                     RoundButton(bf, T("btn_new_qr"), self.p_new_code, "secondary"))
        self.log_panel(p, "phone")

    def _phone_folder(self):
        return self.s["phone_folder"] or DEFAULTS["phone_folder"]

    def phone_url(self):
        ips = local_ips()
        ip = self.s["phone_ip"] if self.s["phone_ip"] in ips else (ips[0] if ips else "127.0.0.1")
        return f"http://{ip}:{self.phone_server.port}/u/{self.s['phone_token']}", ip, ips

    def p_start(self):
        if self.phone_server: return
        if not self.s["phone_token"]:
            self.set("phone_token", secrets.token_urlsafe(9))
        srv = PhoneServer(self.s["phone_token"], self._phone_folder, self._phone_saved)
        try:
            srv.start(int(self.s["phone_port"]))
        except OSError as e:
            self.p_log(T("p_start_fail", err=e), "error")
            self._p_refresh(); return
        self.phone_server = srv
        if srv.port != self.s["phone_port"]:
            self.set("phone_port", srv.port)
        self.p_log(T("p_on"), "info")
        self._p_refresh()

    def p_stop(self):
        if self.phone_server:
            self.phone_server.stop()
            self.phone_server = None
            self.p_log(T("p_off_log"), "muted")
        self._p_refresh()

    def p_toggle(self):
        if self.p_enabled.get(): self.p_start()
        else:                    self.p_stop()

    def p_new_code(self):
        self.set("phone_token", secrets.token_urlsafe(9))
        if self.phone_server:
            self.phone_server.token = self.s["phone_token"]
        self.p_log(T("p_new_qr_log"), "info")
        self._p_refresh()

    def p_open_folder(self):
        folder = self._phone_folder()
        os.makedirs(folder, exist_ok=True)
        os.startfile(folder)

    def _p_refresh(self):
        for w in self.p_ipbar.winfo_children(): w.destroy()
        if not self.phone_server:
            self._qr_img = None
            self.p_qr.config(image="", text="\n\n\n" + T("p_off_qr") + "\n\n\n", width=24)
            self.p_url_lbl.config(text="")
            self.set_status(self.p_status, False, T("p_off_status"))
            return
        url, ip, ips = self.phone_url()
        if HAS_QR:
            self._qr_img = qr_photo(url, 196)
            self.p_qr.config(image=self._qr_img, text="", width=0)
        else:
            self.p_qr.config(image="", text=T("p_no_qr"))
        self.p_url_lbl.config(text=f"{T('p_or_type')}\n{url}")
        if len(ips) > 1:
            tk.Label(self.p_ipbar, text=T("p_network"), font=(FONT, 8), bg=C["card"], fg=C["muted"]).pack(
                side=self.S, padx=self.px(0, 8))
            for a in ips[:4]:
                Chip(self.p_ipbar, a, a == ip, lambda a=a: (self.set("phone_ip", a), self._p_refresh()),
                     C["card"]).pack(side=self.S, padx=self.px(0, 6))
        self.set_status(self.p_status, True, T("p_ready", ip=ip))

    def _phone_saved(self, dest, size):
        """Called from the upload server's thread when a file has arrived."""
        name = os.path.basename(dest)
        self.p_log(T("p_received", name=name, mb=size / 1048576), "success")
        ext = os.path.splitext(dest)[1].lower()
        if self.s["phone_convert"] and (ext in (".mov", ".webm", ".mkv") or (ext == ".heic" and HAS_HEIF)):
            self.phone_queue.add(dest)
        elif self.s["notify"]:
            notify(T("n_received"), name, os.path.dirname(dest), self.tray)

    def _phone_convert_job(self, path):
        self._convert_job(path, out=os.path.dirname(path), log=self.p_log)

    # ══ GUIDE ═════════════════════════════════════════════════════════════════
    def _build_guide_page(self):
        p = self.pages["guide"].body
        self.page_title(p, T("nav_guide"), T("g_sub"))
        c = self.card(p, pady=(18, 0))
        self.wlabel(c, G(GUIDE_INTRO["title"]), (FONT_DISPLAY, 14), C["text"])
        self.wlabel(c, G(GUIDE_INTRO["text"]), (FONT, 10), C["muted"], pady=(4, 0))
        self.divider(c)
        tk.Label(c, text=G(GUIDE_INTRO["flow_title"]), font=(FONT, 10, "bold"), bg=C["card"],
                 fg=C["text"]).pack(anchor=self.A)
        for i, step in enumerate(G(GUIDE_INTRO["flow"]), 1):
            self.wlabel(c, f"{i}.  {step}", (FONT, 10), C["text"], pady=(6, 0))

        icons = {k: (g if ICON_FONT else f, t) for k, g, f, t in self.nav_items}
        for entry in GUIDE:
            key = entry["page"]
            glyph, title_key = icons[key]
            c = self.card(p)
            hdr = tk.Frame(c, bg=C["card"]); hdr.pack(fill="x")
            badge = RoundBox(hdr, C["card"], C["accent_lt"], radius=10, pad=(8, 6))
            tk.Label(badge.body, text=glyph, font=(ICON_FONT, 13) if ICON_FONT else (FONT, 13),
                     bg=C["accent_lt"], fg=C["accent"], width=2).pack()
            badge.config(width=48)
            badge.pack(side=self.S)
            tk.Label(hdr, text=T(title_key), font=(FONT_DISPLAY, 14), bg=C["card"], fg=C["text"]).pack(
                side=self.S, padx=self.px(12, 0))
            link = tk.Label(hdr, text=T("g_open", page=T(title_key)) + ("  ←" if is_rtl() else "  →"),
                            font=(FONT, 9, "bold"), bg=C["card"], fg=C["accent"], cursor="hand2")
            link.pack(side=self.E)
            link.bind("<Button-1>", lambda e, k=key: self.show_page(k))
            self.wlabel(c, G(entry["summary"]), (FONT, 10), C["text"], pady=(12, 0))
            tk.Label(c, text=T("g_how"), font=(FONT, 8, "bold"), bg=C["card"], fg=C["faint"]).pack(
                anchor=self.A, pady=(14, 2))
            for i, step in enumerate(G(entry["steps"]), 1):
                self.wlabel(c, f"{i}.  {step}", (FONT, 10), C["text"], pady=(4, 0))
            tip = RoundBox(c, C["card"], C["accent_lt"], radius=10, pad=(14, 10))
            tip.pack(fill="x", pady=(14, 0))
            self.wlabel(tip.body, f"{T('g_tip')}:  {G(entry['tip'])}", (FONT, 9), C["accent_text"], C["accent_lt"])
        tk.Frame(p, bg=C["bg"], height=28).pack()

    # ══ SETTINGS ══════════════════════════════════════════════════════════════
    def _build_settings_page(self):
        p = self.pages["settings"].body
        self.page_title(p, T("nav_settings"), T("s_sub"))

        c = self.card(p, T("s_language"), pady=(18, 0))
        row = tk.Frame(c, bg=C["card"]); row.pack(fill="x")
        for code, label in (("en", "English"), ("ar", "العربية")):
            Chip(row, label, language() == code, lambda c=code: self.set_lang(c), C["card"]).pack(
                side=self.S, padx=self.px(0, 8))

        c = self.card(p, T("s_orig"))
        row = tk.Frame(c, bg=C["card"]); row.pack(fill="x")
        self.orig_chips = {}
        for val, key in (("recycle", "s_recycle"), ("keep", "s_keep"), ("delete", "s_delete")):
            ch = Chip(row, T(key), self.s["original_action"] == val, lambda v=val: self._set_original(v), C["card"])
            ch.pack(side=self.S, padx=self.px(0, 8))
            self.orig_chips[val] = ch

        c = self.card(p, T("s_formats"))
        row = tk.Frame(c, bg=C["card"]); row.pack(fill="x")
        self.fmt_chips = {}
        for ext, label in (("mov", ".MOV"), ("webm", ".WEBM"), ("mkv", ".MKV"), ("heic", T("s_heic"))):
            ch = Chip(row, label, self.s["formats"].get(ext, False), lambda e=ext: self._toggle_format(e), C["card"])
            ch.pack(side=self.S, padx=self.px(0, 8))
            if ext == "heic" and not HAS_HEIF: ch.disable()
            self.fmt_chips[ext] = ch
        self.hint(c, T("s_formats_hint"))

        c = self.card(p, T("s_shrink"))
        self.toggle_row(c, T("s_shrink_t"), T("s_shrink_sub"), "compress")
        row = tk.Frame(c, bg=C["card"]); row.pack(fill="x", pady=(10, 0))
        self.mb_var = tk.StringVar(value=str(self.s["max_mb"]))
        self.h_var = tk.StringVar(value=str(self.s["max_height"]))
        for label, var, unit in ((T("s_size"), self.mb_var, T("mb")), (T("s_height"), self.h_var, T("px"))):
            col = tk.Frame(row, bg=C["card"]); col.pack(side=self.S, padx=self.px(0, 18))
            tk.Label(col, text=label, font=(FONT, 8), bg=C["card"], fg=C["muted"]).pack(anchor=self.A, pady=(0, 3))
            r2 = tk.Frame(col, bg=C["card"]); r2.pack(anchor=self.A)
            self.text_input(r2, var, width=80).pack(side=self.S)
            tk.Label(r2, text=unit, font=(FONT, 9), bg=C["card"], fg=C["muted"]).pack(side=self.S, padx=self.px(6, 0))
        self.mb_var.trace_add("write", lambda *_: self._save_number("max_mb", self.mb_var, 1, 4000))
        self.h_var.trace_add("write", lambda *_: self._save_number("max_height", self.h_var, 144, 4320))

        c = self.card(p, T("s_app"))
        self.toggle_row(c, T("s_notify"), T("s_notify_sub"), "notify")
        self.divider(c)
        self.toggle_row(c, T("s_tray"), T("s_tray_sub") if HAS_TRAY else T("s_na"), "close_to_tray")
        self.divider(c)
        self.startup_var = tk.BooleanVar(value=is_startup_enabled())
        self.toggle_row(c, T("s_startup"), T("s_startup_sub"), command=self._startup_changed, var=self.startup_var)
        self.divider(c)
        self.toggle_row(c, T("s_min"), T("s_min_sub"), "start_minimized", self._startup_changed)

        foot = tk.Frame(p, bg=C["bg"]); foot.pack(fill="x", padx=34, pady=(16, 28))
        self.wlabel(foot, T("s_footer", app=APP_NAME, ver=APP_VERSION, path=SETTINGS_PATH), (FONT, 8), C["faint"], C["bg"])

    def _set_original(self, val):
        self.set("original_action", val)
        for k, ch in self.orig_chips.items(): ch.set(k == val)

    def _toggle_format(self, ext):
        f = dict(self.s["formats"]); f[ext] = not f.get(ext, False)
        self.set("formats", f)
        self.fmt_chips[ext].set(f[ext])

    def _save_number(self, key, var, lo, hi):
        try:
            n = int(var.get())
            if lo <= n <= hi: self.set(key, n)
        except ValueError:
            pass

    def _startup_changed(self):
        wanted = self.startup_var.get()
        on = set_startup(wanted, self.s["start_minimized"])
        if PACKAGED and on != wanted:
            # Windows refused, usually because the user switched it off in Task Manager or Settings
            self.startup_var.set(on)
            if wanted:
                messagebox.showinfo(APP_NAME, T("s_startup_blocked", app=APP_NAME))

    # ══ Drag & drop ═══════════════════════════════════════════════════════════
    def on_drop(self, event):
        paths = [p for p in self.root.tk.splitlist(event.data) if os.path.isfile(p)]
        if not paths: return
        page = self.active_page
        if page == "rename":
            self.rename_dropped(paths)
        elif page == "tools":
            self.t_src.set(os.path.normpath(paths[0]))
            self.t_log(T("t_loaded", name=os.path.basename(paths[0])), "info")
        else:
            if page != "video": self.show_page("video")
            self.convert_now(paths)

    # ══ Tray & closing ════════════════════════════════════════════════════════
    def _start_tray(self):
        if not HAS_TRAY: return
        try:
            img = Image.open(ICON_PATH)
        except Exception:
            img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
            ImageDraw.Draw(img).ellipse((0, 0, 63, 63), fill=C["accent"])
        menu = pystray.Menu(pystray.MenuItem(lambda item: T("tray_show"), lambda: self.ui(self.show_window), default=True),
                            pystray.Menu.SEPARATOR,
                            pystray.MenuItem(lambda item: T("tray_quit"), lambda: self.ui(self.quit)))
        try:
            self.tray = pystray.Icon(APP_NAME, img, f"{APP_NAME} {APP_VERSION}", menu)
            self.tray.run_detached()
        except Exception:
            self.tray = None

    def show_window(self):
        self.root.deiconify(); self.root.lift()
        # briefly "always on top" so the window really comes in front of other apps
        self.root.attributes("-topmost", True)
        self.root.after(300, lambda: self.root.attributes("-topmost", False))
        self.root.focus_force()

    def on_close(self):
        if self.s["close_to_tray"] and self.tray is not None:
            self.root.withdraw()
            if not self.s.get("_tray_hint_shown"):
                notify(APP_NAME, T("tray_hint"), tray=self.tray)
                self.set("_tray_hint_shown", True)
        else:
            self.quit()

    def quit(self):
        if self.quitting: return
        self.quitting = True
        for w in (self.convert_watcher, self.rename_watcher, self.phone_server):
            if w: w.stop()
        if self.tray is not None:
            try: self.tray.stop()
            except Exception: pass
        self.root.destroy()

# ── Single instance ───────────────────────────────────────────────────────────
# Opening ReproPrep while it already runs just brings the running window to the front:
# the second copy signals a named event and quits quietly.
_mutex = None
SHOW_EVENT = "Local\\ReproPrepShowWindow"
_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_k32.CreateMutexW.restype = wintypes.HANDLE
_k32.CreateEventW.restype = wintypes.HANDLE
_k32.OpenEventW.restype = wintypes.HANDLE
_k32.OpenEventW.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR)
_k32.SetEvent.argtypes = (wintypes.HANDLE,)
_k32.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)

def already_running():
    global _mutex
    _mutex = _k32.CreateMutexW(None, False, "Local\\ReproPrepSingleInstance")
    return ctypes.get_last_error() == 183   # ERROR_ALREADY_EXISTS

def ask_running_copy_to_show():
    """Tell the copy that is already running to show its window. True if it got the message."""
    try:
        ctypes.windll.user32.AllowSetForegroundWindow(-1)   # let it come to the front
    except Exception:
        pass
    h = _k32.OpenEventW(0x0002, False, SHOW_EVENT)            # EVENT_MODIFY_STATE
    if not h:
        return False
    ok = bool(_k32.SetEvent(h))
    _k32.CloseHandle(h)
    return ok

def listen_for_show_requests(app):
    """In the running copy: show the window whenever another launch asks for it."""
    h = _k32.CreateEventW(None, False, False, SHOW_EVENT)     # auto-reset
    if not h:
        return
    def wait():
        while True:
            if _k32.WaitForSingleObject(h, 0xFFFFFFFF) != 0:  # WAIT_OBJECT_0
                return
            if app.quitting:
                return
            app.ui(app.show_window)
    threading.Thread(target=wait, daemon=True, name="show-requests").start()

def start_app():
    if already_running():
        # Started again at sign-in (--minimized) → nothing to do. Otherwise bring the window forward.
        if "--minimized" not in sys.argv and not ask_running_copy_to_show():
            set_language(load_settings().get("language", "en"))
            r = tk.Tk(); r.withdraw()
            messagebox.showinfo(APP_NAME, T("already_running", app=APP_NAME))   # older copy without the listener
            r.destroy()
        return
    migrate_old_names()
    root = TkinterDnD.Tk() if HAS_DND else tk.Tk()
    hidden = "--minimized" in sys.argv or (launched_by_startup_task() and load_settings()["start_minimized"])
    app = App(root, start_hidden=hidden)
    listen_for_show_requests(app)
    root.mainloop()

if __name__ == "__main__":
    start_app()
