#!/usr/bin/env python3
"""Defringe RGBA parts: erode matte, replace edge colour with inner colour, drop pale paper specks. Venv python."""
import sys, glob
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
def defringe(path, erode=2, band=4, speck=False):
    a = np.array(Image.open(path).convert("RGBA")); al = a[..., 3].astype(float) / 255
    solid = al > 0.5
    core = ndi.binary_erosion(solid, iterations=erode)
    if speck:  # paper slivers: bright + unsaturated pixels
        rgb = a[..., :3].astype(float); mx = rgb.max(-1); mn = rgb.min(-1)
        sat = (mx - mn) / np.maximum(mx, 1)
        paper = (mx > 175) & (sat < 0.16)
        core &= ~ndi.binary_dilation(paper, iterations=1) | ndi.binary_erosion(~paper, iterations=0)
        core = ndi.binary_opening(core, iterations=1)
    inner = ndi.binary_erosion(core, iterations=band)
    # colour of nearest inner pixel
    _, (iy, ix) = ndi.distance_transform_edt(~inner, return_indices=True)
    rgb = a[..., :3].copy()
    edge = core & ~inner
    rgb[edge] = a[iy[edge], ix[edge], :3]
    soft = ndi.gaussian_filter(core.astype(float), 0.8)
    soft = np.clip((soft - 0.15) / 0.7, 0, 1)
    out = np.dstack([rgb, (soft * 255).astype(np.uint8)])
    Image.fromarray(out.astype(np.uint8), "RGBA").save(path)
if __name__ == "__main__":
    speck = "--speck" in sys.argv
    for p in [x for x in sys.argv[1:] if not x.startswith("--")]:
        defringe(p, speck=speck)
