#!/usr/bin/env python3
"""Derive goc_tu_do/arm_a_closed.png (closed/clenched claw) from the existing open arm_a.png (venv python).
Fingers radiate from the knuckle centre C; inside the finger wedge their angular spread is compressed
(fused beak, finger slits kept as thin dark lines), curled clockwise and shortened slightly. The forearm is
untouched (weight fades to 0 by 90 deg off the finger axis). Same origin/shoulder pivot as arm_a (canvas padded
right/bottom only). assets/master is not touched."""
import math, pathlib
import numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates
P = pathlib.Path(__file__).resolve().parent.parent
src = Image.open(P / "assets/puppets/goc_tu_do/arm_a.png").convert("RGBA")
W, H = 260, 260
C = (152.0, 155.0)           # knuckle centre (arm_a pixels)
R0 = 12.0                    # palm radius left untouched
M = math.radians(42)         # mean finger direction (image angle, y down)
CURL = math.radians(36)      # extra clockwise curl
RS = 0.82                    # reach scale
s = np.asarray(src).astype(np.float32)
pm = s.copy(); pm[..., :3] *= pm[..., 3:4] / 255.0       # premultiplied for clean sampling
pm = np.pad(pm, ((0, H - pm.shape[0]), (0, W - pm.shape[1]), (0, 0)))
yy, xx = np.mgrid[:H, :W].astype(np.float32)
dx, dy = xx - C[0], yy - C[1]
r, th = np.hypot(dx, dy), np.arctan2(dy, dx)
d_out = ((th - M + math.pi) % (2*math.pi)) - math.pi
w = np.clip((math.radians(90) - np.abs(d_out)) / math.radians(45), 0, 1)
beyond = (r > R0) & (np.abs(d_out) < math.radians(90))
d_c = d_out - CURL * w
src_ad = np.interp(np.abs(d_c), np.radians([0, 14, 90, 181]), np.radians([0, 55, 90, 181]))
ths = np.where(beyond, M + np.sign(d_c) * src_ad, th)
rs = np.where(beyond, R0 + (r - R0) / (1 - (1 - RS) * w), r)
sx, sy = C[0] + rs*np.cos(ths), C[1] + rs*np.sin(ths)
out = np.stack([map_coordinates(pm[..., c], [sy, sx], order=1, mode="constant", cval=0) for c in range(4)], -1)
al = out[..., 3:4]; rgb = np.where(al > 1, out[..., :3] * 255.0 / np.maximum(al, 1), 0)
res = np.concatenate([rgb, al], -1).clip(0, 255).astype(np.uint8)
res[..., 3] = np.where((res[..., 3] < 40) | (res[..., :3].min(-1) > 190), 0, res[..., 3])   # also drops the pale paper speck at the wrist
Image.fromarray(res, "RGBA").save(P / "assets/puppets/goc_tu_do/arm_a_closed.png")
print("bbox", Image.fromarray(res).getbbox())
