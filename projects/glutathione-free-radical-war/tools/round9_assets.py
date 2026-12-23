#!/usr/bin/env python3
"""Round 9: put the locked master's back-of-hand fists on the round-4 Glutathion arms (the r4 fists showed the palm).
Run: <venv python> tools/round9_assets.py
Reads assets/master (read-only), raw/parts and assets/puppets/_r8_backup/. Writes new *_r9 part files; r4 files stay."""
import json, pathlib, sys
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import round4_assets as r4

A, BK = r4.A, r4.A / "_r8_backup"
MASTER = r4.P / "assets/master/glutathion_sheet.jpeg"

# name: (r4 arm piece, rotation, master crop, master cuff bottom line, arm-file cuff bottom line)
SPEC = {
    "far":  (1, 28,  (1090, 1335, 1200, 1430), ((1113, 1353), (1166, 1365)), ((76, 398), (188, 398))),
    "near": (3, -28, (1550, 1335, 1660, 1430), ((1568, 1363), (1618, 1353)), ((192, 402), (301, 398))),
}
# near overlay (drawn over the shield) = fist + whole cuff, so the shield never cuts through the glove
OVERLAY = [(138, 325), (150, 306), (190, 282), (240, 264), (290, 255), (420, 255), (420, 600), (138, 600)]


def arm_only(idx, deg, old):
    """The r4 arm without its glove, pixel-aligned with the r4 file (same transforms as round4_assets.build_arm)."""
    arr, _ = r4.pieces(r4.load("glut_arms"), 4)[idx]
    teal = r4.median_fill(r4.ref_arr("glutathion/torso_blank.png"), 115, 145)
    arr = r4.match(arr, r4.median_fill(arr, 115, 145), teal, 105, 160)
    arr, _pad = r4.outline(arr, r4.GL_INK, 13)
    arm = r4.resize(r4.to_img(arr), r4.ARM_K * r4.PX)
    canvas = Image.new("RGBA", (arm.width + 200, arm.height + 200)); canvas.alpha_composite(arm, (100, 100))
    rot, _ = r4.rot_about(canvas, deg, [])
    # register against the r4 file by the opaque upper arm (above the glove the two are identical)
    a, o = np.asarray(rot)[..., 3] > 128, np.asarray(old)[..., 3] > 128
    y0, x0 = [s.start for s in ndi.find_objects(a.astype(int))[0]]
    top = 200
    best = min(((np.logical_xor(a[y0+dy:y0+dy+top, x0+dx:x0+dx+old.width], o[:top, :a[:, x0+dx:x0+dx+old.width].shape[1]]).sum(), dx, dy)
                for dx in range(-90, 6) for dy in range(-6, 7) if x0 + dx >= 0 and y0 + dy >= 0))
    _, dx, dy = best
    return rot.crop((x0+dx, y0+dy, x0+dx+old.width, y0+dy+old.height))


UP = 3                                                            # matte at 3x so the silhouette can be smoothed


def master_fist(crop, line):
    """Matte the fist below the cuff line from the master sheet (paper and its drop shadow excluded). Returns a UPx image."""
    src = Image.open(MASTER).convert("RGB").crop(crop)
    rgb = np.asarray(src.resize((src.width*UP, src.height*UP), Image.Resampling.BICUBIC)).astype(np.float32)
    mx, mn, lum = rgb.max(-1), rgb.min(-1), rgb.mean(-1)
    m = (mx - mn > 42) | (lum < 100)
    m = ndi.binary_fill_holes(ndi.binary_closing(ndi.binary_opening(m, r4.disk(3)), r4.disk(5)))
    m = ndi.gaussian_filter(m.astype(np.float32), 2.5) > 0.5
    (x0, y0), (x1, y1) = [((x - crop[0])*UP, (y - crop[1])*UP) for x, y in line]
    yy, xx = np.mgrid[:m.shape[0], :m.shape[1]]
    m &= yy > y0 + (y1 - y0) * (xx - x0) / (x1 - x0) - 6*UP       # 6 master px of wrist tuck under the arm's cuff
    lab, k = ndi.label(m); m = lab == 1 + np.argmax(ndi.sum(m, lab, range(1, k+1)))
    m = ndi.binary_erosion(m, r4.disk(3), border_value=1)
    inner = ndi.binary_erosion(m, r4.disk(5), border_value=1)
    _, (iy, ix) = ndi.distance_transform_edt(~inner, return_indices=True)
    rgb[~inner] = rgb[iy[~inner], ix[~inner]]                     # edge colour from inside: no pale halo
    ink = (lum < 110) & m                                         # master outline -> the rig's ink colour
    w = ndi.gaussian_filter(ink.astype(np.float32), 1.5)[..., None]
    rgb = rgb + (np.array(r4.GL_INK, np.float32) - np.median(rgb[ink], 0)) * w
    al = ndi.gaussian_filter(m.astype(np.float32), 1.0)
    return r4.to_img(np.dstack([rgb, al * 255]))


def place_fist(fist, crop, src, dst, size, pad):
    """Similarity transform taking the master cuff line onto the arm's cuff line; returns a padded layer."""
    s0, s1 = [complex((x - crop[0])*UP, (y - crop[1])*UP) for x, y in src]
    d0, d1 = [complex(x + pad, y + pad) for x, y in dst]
    a = (d1 - d0) / (s1 - s0); b = d0 - a * s0
    ia, ib = 1 / a, -b / a                                        # output -> input, as PIL wants it
    W, H = size[0] + 2*pad, size[1] + 2*pad
    return fist.convert("RGBa").transform((W, H), Image.Transform.AFFINE,
        (ia.real, -ia.imag, ib.real, ia.imag, ia.real, ib.imag), Image.Resampling.BICUBIC).convert("RGBA")


def main():
    rigs = json.loads((BK / "rigs.json").read_text()); parts = json.loads((BK / "parts.json").read_text())
    g = rigs["glutathion"]; report = {}
    for side, (idx, deg, crop, mline, aline) in SPEC.items():
        old = Image.open(A / f"glutathion/arm_{side}_r4.png").convert("RGBA")
        arm = arm_only(idx, deg, old)
        pad = 40
        fist = place_fist(master_fist(crop, mline), crop, mline, aline, old.size, pad)
        full = fist.copy(); full.alpha_composite(arm, (pad, pad))
        bb = full.getbbox(); x0, y0 = min(pad, bb[0]), min(pad, bb[1])   # keep the r4 origin unless art sticks out
        box = (x0, y0, max(bb[2], x0 + 1), bb[3])
        full = full.crop(box); name = f"arm_{side}_r9"
        full.save(A / f"glutathion/{name}.png")
        off = (pad - x0, pad - y0)
        ys, xs = np.nonzero(np.asarray(fist.crop(box))[..., 3] > 128)
        low = ys > aline[0][1] + off[1]                              # visible fist only
        hand = ((xs[low].min() + xs[low].max()) / 2, ys[low].min() + 0.5 * (ys[low].max() - ys[low].min()))
        e = g[f"arm_{side}"]; k = e["px_scale"]
        piv = [round(e["pivot"][0] + off[0]/k, 1), round(e["pivot"][1] + off[1]/k, 1)]
        e.update(file=f"glutathion/{name}.png", pivot=piv, hand=[round(float(v)/k, 1) for v in hand])
        e["note"] = "r4 arm, fist from the master sheet (back of hand, thumb on the body side)"
        report[name] = {"size": list(full.size), "pivot": e["pivot"], "hand": e["hand"]}
        if side == "near":
            m = Image.new("L", full.size, 0)
            ImageDraw.Draw(m).polygon([(x + off[0], y + off[1]) for x, y in OVERLAY], fill=255)
            top = np.asarray(full).copy(); top[..., 3] = np.minimum(top[..., 3], np.asarray(m))
            Image.fromarray(top, "RGBA").save(A / f"glutathion/{name}_hand.png")
        entry = {"name": name, "file": f"glutathion/{name}.png", "size": list(full.size), "px_scale": k,
                 "pivot_px": [round(v*k) for v in piv], "role": "rig part",
                 "source": "raw/parts (round 4 arm) + assets/master/glutathion_sheet.jpeg (fist)"}
        for p in parts["glutathion"]:
            if p["name"] == f"arm_{side}_r4": p["role"] = "superseded by " + name
        parts["glutathion"] = [p for p in parts["glutathion"] if p["name"] != name] + [entry]
    cur = json.loads((A / "rigs.json").read_text())                    # keep later rig changes (shield placement): merge the arm art only
    for side in SPEC:
        cur["glutathion"][f"arm_{side}"].update({k: g[f"arm_{side}"][k] for k in ("file", "pivot", "hand")})
    (A / "rigs.json").write_text(json.dumps(cur, indent=1))
    (A / "parts.json").write_text(json.dumps(parts, indent=1))
    print(json.dumps(report, default=float))


if __name__ == "__main__":
    main()
