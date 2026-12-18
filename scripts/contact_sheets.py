"""Render the manuscript PDF into contact sheets (several pages per image) for page-by-page inspection.

Usage: python scripts/contact_sheets.py paper/main.pdf --out results/v2_local/sheets --per 6 --cols 3 --dpi 60
"""
import argparse
from pathlib import Path

import pymupdf
from PIL import Image, ImageDraw


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("--out", default="results/v2_local/sheets")
    ap.add_argument("--per", type=int, default=6)
    ap.add_argument("--cols", type=int, default=3)
    ap.add_argument("--dpi", type=int, default=60)
    ap.add_argument("--pages", default="")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for f in out.glob("sheet_*.png"):
        f.unlink()
    doc = pymupdf.open(a.pdf)
    idx = list(range(len(doc)))
    if a.pages:
        lo, hi = (int(x) for x in a.pages.split("-"))
        idx = [i for i in idx if lo - 1 <= i <= hi - 1]
    imgs = []
    for i in idx:
        pix = doc[i].get_pixmap(dpi=a.dpi)
        im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, im.width - 1, im.height - 1], outline=(160, 160, 160))
        d.text((6, 4), f"p{i + 1}", fill=(200, 0, 0))
        imgs.append(im)
    w, h = imgs[0].size
    for s in range(0, len(imgs), a.per):
        chunk = imgs[s:s + a.per]
        rows = (len(chunk) + a.cols - 1) // a.cols
        sheet = Image.new("RGB", (a.cols * w, rows * h), "white")
        for k, im in enumerate(chunk):
            sheet.paste(im, ((k % a.cols) * w, (k // a.cols) * h))
        sheet.save(out / f"sheet_{s // a.per + 1:02d}.png")
    print(len(imgs), "pages ->", (len(imgs) + a.per - 1) // a.per, "sheets in", out)


if __name__ == "__main__":
    main()
