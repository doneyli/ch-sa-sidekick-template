#!/usr/bin/env python3
"""Tile rendered slide images (p-01.png, p-02.png, ...) into contact sheets of 6, two columns.

usage: contact_sheet.py <png dir> <output prefix>      writes <prefix>-1.png, <prefix>-2.png, ...
"""
import glob
import sys

from PIL import Image

PER, COLS, GAP = 6, 2, 10


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    files = sorted(glob.glob(f"{sys.argv[1]}/p-*.png"))
    if not files:
        sys.exit(f"no p-*.png in {sys.argv[1]}")
    for start in range(0, len(files), PER):
        ims = [Image.open(f).convert("RGB") for f in files[start:start + PER]]
        w, h = ims[0].size
        rows = (len(ims) + COLS - 1) // COLS
        sheet = Image.new("RGB", (COLS * w + (COLS + 1) * GAP, rows * h + (rows + 1) * GAP), "#888888")
        for i, im in enumerate(ims):
            sheet.paste(im, (GAP + (i % COLS) * (w + GAP), GAP + (i // COLS) * (h + GAP)))
        out = f"{sys.argv[2]}-{start // PER + 1}.png"
        sheet.save(out)
        print(f"  sheet {start + 1}-{start + len(ims)} -> {out}")


if __name__ == "__main__":
    main()
