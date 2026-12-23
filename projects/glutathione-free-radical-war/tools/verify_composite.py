#!/usr/bin/env python3
"""Pixel check that tools/composite.py reaches every rig_* plate and crop2x_rig/occlusion/stressed crop (venv python -I).
Renders all plates with each effect disabled, one group at a time, into a temp dir and counts pixels that differ from qa/foundry."""
import sys, pathlib, tempfile, contextlib, io
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np
from PIL import Image
import composite as cp, rig_proof as rp, foundry_round2_proofs as fp

real = fp.out
noop = lambda *a, **k: None
same = lambda layer, *a, **k: layer
clear = lambda layer, *a, **k: Image.new("RGBA", layer.size)
GROUPS = {"grade+rim": [(cp, "rim_light", same), (cp, "separation_halo", clear)],
          "shadows": [(cp, "ambient_shadow", noop), (cp, "contact_shadow", noop), (rp, "contact_shadow", noop), (cp, "cast_shadow", noop)],
          "foreground": [(fp, "foreground", noop)],
          "receded chorus": [(cp, "receded", lambda src, *a, **k: src)]}
table = {}
for group, patches in GROUPS.items():
    saved = [(m, n, getattr(m, n)) for m, n, _ in patches]
    for m, n, v in patches: setattr(m, n, v)
    fp.out = pathlib.Path(tempfile.mkdtemp())
    with contextlib.redirect_stdout(io.StringIO()): fp.main()
    for f in sorted(fp.out.glob("*.png")):
        a = np.asarray(Image.open(real / f.name).convert("RGB")).astype(int); b = np.asarray(Image.open(f).convert("RGB")).astype(int)
        table.setdefault(f.name, {})[group] = int((np.abs(a - b).max(-1) > 6).sum()) if a.shape == b.shape else -1
    for m, n, v in saved: setattr(m, n, v)
print("changed pixels when the effect is switched off (0 = effect not present in the plate)")
print(f"{'plate':44s}" + "".join(f"{g:>16s}" for g in GROUPS))
for n, row in sorted(table.items()): print(f"{n:44s}" + "".join(f"{row[g]:16d}" for g in GROUPS))
