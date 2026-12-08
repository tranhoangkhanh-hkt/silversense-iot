"""Make small copies of the photos in ../figures for the report PDF.

The phone photos are 4000x3000 and 3-7 MB each, which made main.pdf about 29 MB.
This script writes resized JPEG copies (long side 2000 px, about 300 dpi at full
text width) into report/figures-small/. preamble.tex looks there first and falls
back to ../figures, so the originals are never changed and the report still builds
if this folder is missing.

Run from the repository root or from report/:
    python report/shrink_figures.py
"""
from pathlib import Path

from PIL import Image, ImageOps

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "figures"
DST = HERE / "figures-small"
MAX_SIDE = 2000
QUALITY = 82

DST.mkdir(exist_ok=True)
before = after = 0
for src in sorted(SRC.iterdir()):
    if src.suffix.lower() not in (".jpg", ".jpeg"):
        continue  # screenshots (PNG) are already small and stay sharp as they are
    dst = DST / src.name
    with Image.open(src) as im:
        # phones store rotation as an EXIF tag; the copy has no EXIF, so turn the pixels
        im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((MAX_SIDE, MAX_SIDE), Image.LANCZOS)
        im.save(dst, "JPEG", quality=QUALITY, optimize=True, progressive=True)
    before += src.stat().st_size
    after += dst.stat().st_size
    print(f"{src.name:40s} {src.stat().st_size / 1e6:5.2f} MB -> {dst.stat().st_size / 1e6:5.2f} MB")
print(f"total {before / 1e6:.1f} MB -> {after / 1e6:.1f} MB")
