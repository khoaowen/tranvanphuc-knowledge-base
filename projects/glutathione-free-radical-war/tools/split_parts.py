#!/usr/bin/env python3
"""Split a matted sheet (RGBA) into connected-component parts. Run with the 2d-tools venv python.
Usage: split_parts.py sheet.png outdir prefix [min_area]"""
import sys, json
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
src, out, prefix = sys.argv[1:4]
min_area = int(sys.argv[4]) if len(sys.argv) > 4 else 6000
import pathlib; pathlib.Path(out).mkdir(parents=True, exist_ok=True)
im = Image.open(src).convert("RGBA"); a = np.array(im)
alpha = a[..., 3]
mask = alpha > 40
mask = ndi.binary_closing(mask, iterations=6)
lab, n = ndi.label(mask)
objs = ndi.find_objects(lab)
parts = []
for i, sl in enumerate(objs, 1):
    area = int((lab[sl] == i).sum())
    if area < min_area: continue
    y0, y1, x0, x1 = sl[0].start, sl[0].stop, sl[1].start, sl[1].stop
    parts.append((y0 // 300, x0, y0, y1, x1, i, area))
parts.sort()
meta = []
for k, (_, x0, y0, y1, x1, i, area) in enumerate(parts):
    pad = 8
    X0, Y0, X1, Y1 = max(x0-pad,0), max(y0-pad,0), min(x1+pad,im.width), min(y1+pad,im.height)
    crop = a[Y0:Y1, X0:X1].copy()
    keep = ndi.binary_dilation(lab[Y0:Y1, X0:X1] == i, iterations=8)
    crop[..., 3] = np.where(keep, crop[..., 3], 0)
    name = f"{prefix}_{k:02d}.png"
    Image.fromarray(crop).save(f"{out}/{name}")
    meta.append({"file": name, "bbox": [X0, Y0, X1, Y1], "size": [X1-X0, Y1-Y0], "area": area})
json.dump(meta, open(f"{out}/_index.json", "w"), indent=1)
# labelled contact sheet on checker
from PIL import ImageDraw
W = 2400; cols = 6; cell = W // cols
rows = (len(meta) + cols - 1) // cols
sheet = Image.new("RGB", (W, rows * cell), (60, 60, 70))
d = ImageDraw.Draw(sheet)
for k, m in enumerate(meta):
    p = Image.open(f"{out}/{m['file']}"); p.thumbnail((cell-20, cell-40))
    x, y = (k % cols) * cell, (k // cols) * cell
    sheet.paste(p, (x+10, y+30), p); d.text((x+10, y+8), m["file"], fill=(255, 255, 0))
sheet.save(f"{out}/_contact.png")
print(prefix, len(meta), "parts")
