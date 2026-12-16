r"""Store screenshots of ReproPrep, in English and Arabic.
Run:  python make_screenshots.py   → store\Screenshots\en_*.png and ar_*.png (1366×768)."""
import os, sys, time, json, shutil, tempfile, importlib.util, ctypes

try:                                         # real pixels, so the images are sharp
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass

here = os.path.dirname(os.path.abspath(__file__))
out = os.path.join(here, "Screenshots")
os.makedirs(out, exist_ok=True)
W, H = 1366, 768

work = tempfile.mkdtemp(prefix="reproprep_shots_")
home, inbox, phone = (os.path.join(work, n) for n in ("_home", "Downloads", "Phone Uploads"))
for d in (home, inbox, phone):
    os.makedirs(d)
os.environ["REPROPREP_HOME"] = home
os.environ["REPROPREP_BIND"] = "127.0.0.1"     # no firewall prompt while taking pictures

spec = importlib.util.spec_from_file_location("reproprep", os.path.join(here, "..", "reproprep.py"))
k = importlib.util.module_from_spec(spec); spec.loader.exec_module(k)

# a few realistic sample files for the renamer preview
for i, n in enumerate(["Screenshot 2026-12-14 093012.png", "Screenshot 2026-12-14 093540.png",
                       "IMG_4821.HEIC", "Screen Recording 2026-12-14 at 09.41.mov",
                       "Screenshot 2026-12-15 111502.png", "RPReplay_Final1734.mov"]):
    p = os.path.join(inbox, n); open(p, "wb").write(b"x"); t = time.time() - 86400 + i * 600; os.utime(p, (t, t))

def run(lang):
    json.dump({"language": lang, "convert_folder": inbox, "rename_folder": inbox, "phone_folder": phone,
               "notify": False, "original_action": "recycle", "phone_port": 8795, "_tray_hint_shown": True},
              open(os.path.join(home, "settings.json"), "w"))
    k.set_language(lang)
    root = k.TkinterDnD.Tk() if k.HAS_DND else k.tk.Tk()
    root.attributes("-topmost", True)
    app = k.App(root)
    root.geometry(f"{W}x{H}+0+0")
    def pump(sec):
        end = time.time() + sec
        while time.time() < end:
            root.update(); time.sleep(0.02)
    def tidy(widget=None):
        """Show neutral example folders instead of this PC's real temp paths."""
        widget = widget or root
        for w in widget.winfo_children():
            if isinstance(w, k.tk.Entry):
                txt = w.get()
                if work in txt or os.path.basename(work) in txt:
                    nice = txt.replace(phone, r"C:\Users\QA\Documents\Phone Uploads").replace(inbox, r"C:\Users\QA\Downloads")
                    st = w.cget("state"); w.configure(state="normal")
                    w.delete(0, "end"); w.insert(0, nice); w.configure(state=st)
            tidy(w)
    def shot(name):
        from PIL import ImageGrab
        pump(0.5); tidy(); pump(0.3)
        x, y, w, h = root.winfo_rootx(), root.winfo_rooty(), root.winfo_width(), root.winfo_height()
        img = ImageGrab.grab((x, y, x + w, y + h), all_screens=True)
        img.save(os.path.join(out, f"{lang}_{name}.png"))
        return img.size
    pump(1.0)
    sizes = {}
    app.show_page("video"); sizes["video"] = shot("1_video")
    app.show_page("rename"); pump(0.3)
    app.r_folder.set(inbox)                          # real folder again (tidy() showed an example)
    app.log_text["rename"].configure(state="normal"); app.log_text["rename"].delete("1.0", "end")
    app.rename_now(); pump(0.8)                      # opens the "here's what will change" preview
    win = app.preview_window
    if win is not None:
        win.attributes("-topmost", True); win.lift()
        rx, ry = root.winfo_rootx(), root.winfo_rooty()
        win.geometry(f"+{rx + (root.winfo_width() - win.winfo_width()) // 2}"
                     f"+{ry + (root.winfo_height() - win.winfo_height()) // 2}")
    sizes["rename"] = shot("2_rename")
    if win is not None:
        win.destroy(); app.preview_window = None
    app.show_page("tools"); sizes["tools"] = shot("3_tools")
    app.show_page("phone"); pump(2.0); sizes["phone"] = shot("4_phone")
    app.show_page("guide"); sizes["guide"] = shot("5_guide")
    app.show_page("settings"); sizes["settings"] = shot("6_settings")
    app.quit()
    try:
        root.destroy()
    except Exception:
        pass
    return sizes

if len(sys.argv) > 1:                        # one language per process (Tk can't safely restart)
    print(sys.argv[1], run(sys.argv[1]))
    shutil.rmtree(work, ignore_errors=True)
else:
    import subprocess
    shutil.rmtree(work, ignore_errors=True)
    for lang in ("en", "ar"):
        subprocess.run([sys.executable, "-I", os.path.abspath(__file__), lang], check=True)
