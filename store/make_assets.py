"""Make the Microsoft Store logo images from reproprep.ico (run: python make_assets.py)."""
import os
from PIL import Image

here = os.path.dirname(os.path.abspath(__file__))
ico = Image.open(os.path.join(here, "..", "reproprep.ico"))
best = max(ico.info.get("sizes", [ico.size]))
ico.size = best
src = ico.convert("RGBA")
out = os.path.join(here, "Assets")
os.makedirs(out, exist_ok=True)

def square(name, size, pad=0.0, plated=True):
    """The icon centred on a transparent square, `pad` = empty margin as a fraction of the size."""
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    inner = max(1, round(size * (1 - 2 * pad)))
    img = src.resize((inner, inner), Image.LANCZOS)
    canvas.paste(img, ((size - inner) // 2, (size - inner) // 2), img)
    canvas.save(os.path.join(out, name))

def wide(name, w, h):
    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    inner = round(h * 0.6)
    img = src.resize((inner, inner), Image.LANCZOS)
    canvas.paste(img, ((w - inner) // 2, (h - inner) // 2), img)
    canvas.save(os.path.join(out, name))

for scale in (100, 200):
    f = scale / 100
    sfx = f".scale-{scale}.png"
    square("Square44x44Logo" + sfx, round(44 * f))
    square("Square150x150Logo" + sfx, round(150 * f), pad=0.2)
    square("Square71x71Logo" + sfx, round(71 * f), pad=0.15)
    square("Square310x310Logo" + sfx, round(310 * f), pad=0.2)
    wide("Wide310x150Logo" + sfx, round(310 * f), round(150 * f))
    square("StoreLogo" + sfx, round(50 * f))
# taskbar / Start list icons without the coloured plate
for t in (16, 24, 32, 48, 256):
    square(f"Square44x44Logo.targetsize-{t}_altform-unplated.png", t)
    square(f"Square44x44Logo.targetsize-{t}.png", t)
print("icon source", best, "->", len(os.listdir(out)), "images in", out)
