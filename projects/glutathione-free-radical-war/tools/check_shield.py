#!/usr/bin/env python3
"""Check the Glutathion shield hold across the arm_near range, both facings and leg swings (venv python -I).
- near glove (arm art below rigs.json arm_near.cuff_line) never visible in the rendered frame (painted magenta, then searched for)
- no shield overlap with helmet or boots, no canvas clipping
- at rest the shield bottom is not below the boot soles
Exit 1 on any failure."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np
from PIL import Image
import rig_proof as rp

g = rp.R["glutathion"]; d = g["arm_near"]; lo, hi = d["range_deg"]
a = np.asarray(rp.img(d["file"])).copy(); yy, xx = np.mgrid[:a.shape[0], :a.shape[1]]
(x0, y0), (x1, y1) = d["cuff_line"]
glove = (yy > y0 + (y1 - y0) * (xx - x0) / (x1 - x0)) & (a[..., 3] > 0)
assert glove.sum() > 2000, "cuff_line selects no glove"
a[glove, :3] = (255, 0, 255)
rp._cache[d["file"]] = Image.fromarray(a, "RGBA")          # marked arm for this run only

def magenta(im):
    p = np.asarray(im).astype(int)
    return int(((p[..., 0] > 200) & (p[..., 1] < 70) & (p[..., 2] > 200) & (p[..., 3] > 128)).sum())

# control: the marker must be detectable when the shield is absent
shield_rel = g["shield"]["file"]; real = rp.img(shield_rel)
rp._cache[shield_rel] = Image.new("RGBA", real.size)
c = Image.new("RGBA", (1200, 900)); rp.glut(c, 600, 800, {"arm_near": lo}, scale=1.0, shadow_on=False)
control = magenta(c); rp._cache[shield_rel] = real
assert control > 500, ("marker control failed", control)

LEGS = [{}] + [{"head_rot": h, "leg_near": n, "leg_far": -n} for h, n in ((14, -35), (-14, 35), (0, -24), (0, -12), (0, 24))]
worst = {"glove": 0, "head": 0, "boots": 0}; below = -999
for flip in (False, True):
    for deg in range(lo, hi + 1, 5):
        for extra in LEGS:
            got = {}; c = Image.new("RGBA", (1200, 900))
            rp.glut(c, 600, 800, dict(extra, arm_near=deg), scale=1.0, flip=flip, collect=got, shadow_on=False)
            worst["glove"] = max(worst["glove"], magenta(c))
            for k in ("head", "boots"):
                worst[k] = max(worst[k], int((got["shield"] & got[k]).sum()))
            ys, xs = got["shield"].nonzero()
            assert xs.min() > 0 and xs.max() < 1199 and ys.min() > 0, ("shield clipped", deg, flip)
            if deg == 0 and not extra:
                below = max(below, int(ys.max() - got["boots"].nonzero()[0].max()))
print(f"range {lo}..{hi}: max visible glove px = {worst['glove']} (control without shield {control}), "
      f"shield/helmet px = {worst['head']}, shield/boot px = {worst['boots']}, rest shield bottom minus sole = {below} px")
sys.exit(1 if any(worst.values()) or below > 0 else 0)
