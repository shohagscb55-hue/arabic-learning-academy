"""Usage: backend/.venv/Scripts/python brand/make_logo.py brand/logo-source.png . preview.png

Cut the emblem out of the supplied logo and write every icon size the website and the app need."""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

SRC = Path(sys.argv[1])
ROOT = Path(sys.argv[2])
OUT_PREVIEW = Path(sys.argv[3])

src = Image.open(SRC).convert("RGB")
W, H = src.size  # 1536 x 1024

# Emblem (mosque arch + open book + العربية), without the Bengali wordmark.
box = (290, 20, 1246, 630)
emblem = src.crop(box)
ew, eh = emblem.size


def feather_mask(size, border):
    w, h = size
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).rectangle([border, border, w - border, h - border], fill=255)
    return m.filter(ImageFilter.GaussianBlur(border / 2))


def square(scale=1.0, side=1024, bg=(0, 0, 0)):
    """Emblem centred on a black square; edges faded so the crop has no visible seam."""
    canvas = Image.new("RGB", (side, side), bg)
    target = int(side * scale)
    e = emblem.copy()
    e.thumbnail((target, target), Image.LANCZOS)
    mask = feather_mask(e.size, max(6, e.size[0] // 40))
    canvas.paste(e, ((side - e.size[0]) // 2, (side - e.size[1]) // 2), mask)
    return canvas


def save(img, path, size=None):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    out = img if size is None else img.resize((size, size), Image.LANCZOS)
    if path.parent.name == "app":
        out = out.convert("RGBA")
    out.save(path, optimize=True)
    print("wrote", path.relative_to(ROOT), out.size)


full_sq = square(0.96)
# ---- website
web = ROOT / "apps/web"
save(full_sq, web / "src/app/icon.png", 512)          # Next.js file convention -> <link rel=icon>
save(full_sq, web / "src/app/apple-icon.png", 180)
save(full_sq, web / "public/logo-mark.png", 256)      # header / sidebar
wide = src.copy()
wide.thumbnail((1200, 1200), Image.LANCZOS)
og = Image.new("RGB", (1200, 630), (0, 0, 0))
og.paste(wide.resize((945, 630), Image.LANCZOS), ((1200 - 945) // 2, 0))
save(og, web / "public/og-logo.png")                  # social preview (1200x630)
save(wide, web / "public/logo.png")                    # full logo with the Bengali name
ico = full_sq.convert("RGBA").resize((256, 256), Image.LANCZOS)  # Next.js only decodes RGBA / BMP icons
ico.save(web / "src/app/favicon.ico", sizes=[(16, 16), (32, 32), (48, 48), (64, 64)], bitmap_format="bmp")
print("wrote apps/web/src/app/favicon.ico")

# ---- Android app
mob = ROOT / "apps/mobile/assets"
save(full_sq, mob / "icon.png", 1024)
save(full_sq, mob / "favicon.png", 48)
save(square(0.62), mob / "android-icon-foreground.png", 1024)   # adaptive icon: keep inside the safe zone
save(Image.new("RGB", (1024, 1024), (0, 0, 0)), mob / "android-icon-background.png")
save(square(0.9), mob / "splash-icon.png", 1024)

# preview sheet for checking by eye
sheet = Image.new("RGB", (1024 + 512 + 40, 1024), (40, 40, 40))
sheet.paste(full_sq, (0, 0))
fg = square(0.62).resize((512, 512))
circle = Image.new("L", (512, 512), 0)
ImageDraw.Draw(circle).ellipse([0, 0, 511, 511], fill=255)
sheet.paste(fg, (1024 + 20, 0), circle)
sheet.paste(full_sq.resize((64, 64)), (1024 + 20, 560))
sheet.paste(full_sq.resize((32, 32)), (1024 + 100, 576))
sheet.save(OUT_PREVIEW)
print("preview", OUT_PREVIEW)
