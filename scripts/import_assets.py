"""Extract product photographs from the two original Harmony Sweets PDFs.
Usage: pip install pymupdf pillow
python scripts/import_assets.py /path/to/HarmonySweets_Menu.pdf /path/to/HarmonySweets_Menu-1.pdf
"""

from pathlib import Path
import sys
import fitz
from PIL import Image

out = Path(__file__).resolve().parent.parent / "assets"
out.mkdir(exist_ok=True)
if len(sys.argv) != 3:
    raise SystemExit("Supply desserts PDF then catering PDF")
for filename, prefix in zip(sys.argv[1:], ("sweet", "food")):
    doc = fitz.open(filename)
    expected = 7 if prefix == "sweet" else 8
    if len(doc) != expected:
        raise SystemExit(f"Expected {expected} pages in {filename}")
    k = 0
    for i, page in enumerate(doc):

        def crop(x0, y0, x1, y1, name):
            w, h = page.rect.width, page.rect.height
            rect = fitz.Rect(x0 * w / 768, y0 * h / 1024, x1 * w / 768, y1 * h / 1024)
            p = page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5), clip=rect, alpha=False)
            Image.frombytes("RGB", (p.width, p.height), p.samples).save(
                out / name, "WEBP", quality=88
            )

        if i == 0:
            if prefix == "sweet":
                crop(237, 152, 532, 464, "logo.webp")
            continue
        if prefix == "food" and i == 7:
            continue
        rows = [(326, 516), (610, 799)]
        if prefix == "sweet" and i == 1:
            rows = [(282, 402), (482, 602), (682, 802)]
        if prefix == "sweet" and i == 6:
            rows = [(468, 659)]
        for y0, y1 in rows:
            for x0, x1 in [(64, 370), (399, 705)]:
                k += 1
                crop(x0, y0, x1, y1, f"{prefix}-{k:02}.webp")
    print(prefix, k)
