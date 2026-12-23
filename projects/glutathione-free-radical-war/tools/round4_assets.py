#!/usr/bin/env python3
"""Round 4: matte the new art in raw/parts/ and build rig parts. Run: <venv python> -I tools/round4_assets.py
Idempotent (reads only raw/parts/ and assets/puppets/_r3_backup/). assets/master is never touched.
Coordinates marked "disp" are in raw-image px divided by the sheet's `k` (the values were picked on a downscaled view)."""
import json, pathlib
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi, optimize

P = pathlib.Path(__file__).resolve().parent.parent
A, RAW = P / "assets/puppets", P / "raw/parts"
BK = A / "_r3_backup"

def load(n): return np.asarray(Image.open(RAW / f"{n}.png").convert("RGB")).astype(np.float32)

def disk(r):
    y, x = np.mgrid[-r:r+1, -r:r+1]; return x*x + y*y <= r*r

def pieces(rgb, n, chroma=50, dark=115, min_area=20000, erode=2):
    """Foreground = coloured or dark (paper and its soft drop shadow are neither). Returns [(rgba_crop, (x0,y0))] sorted row-major."""
    mx, mn = rgb.max(-1), rgb.min(-1); lum = rgb.mean(-1)
    m = (mx - mn > chroma) | (lum < dark)
    m = ndi.binary_opening(m, disk(2))
    m = ndi.binary_fill_holes(ndi.binary_closing(m, disk(4)))
    lab, k = ndi.label(m); sizes = ndi.sum(m, lab, range(1, k+1))
    keep = [i+1 for i in range(k) if sizes[i] >= min_area]
    assert len(keep) == n, f"expected {n} pieces, got {len(keep)}: {sorted(sizes, reverse=True)[:12]}"
    out = []
    for i, sl in enumerate(ndi.find_objects(lab), 1):
        if i not in keep: continue
        y, x = sl; y0, x0 = max(0, y.start-12), max(0, x.start-12); y1, x1 = y.stop+12, x.stop+12
        s = lab[y0:y1, x0:x1] == i
        if erode: s = ndi.binary_erosion(s, disk(erode))           # drop the paper-contaminated rim
        a = ndi.gaussian_filter(s.astype(np.float32), 0.8)
        crop = rgb[y0:y1, x0:x1].copy()
        _, (iy, ix) = ndi.distance_transform_edt(~ndi.binary_erosion(s, disk(2)), return_indices=True)
        edge = ~ndi.binary_erosion(s, disk(2)); crop[edge] = crop[iy[edge], ix[edge]]   # edge colour from inside: no white fringe
        out.append((np.dstack([crop, a*255]), (x0, y0)))
    return sorted(out, key=lambda p: (round((p[1][1]) / 500), p[1][0]))

def outline(arr, ink, width):
    """Uniform ink ring of `width` source px around the silhouette."""
    al = arr[..., 3] / 255.0; pad = int(width) + 4
    arr = np.pad(arr, ((pad, pad), (pad, pad), (0, 0))); al = np.pad(al, pad)
    s = al > 0.5; d = ndi.distance_transform_edt(~s)
    ring = np.clip(width + 0.5 - d, 0, 1)
    a2 = np.maximum(al, ring)
    rgb = arr[..., :3]*al[..., None] + np.array(ink, np.float32)*np.clip(a2 - al, 0, 1)[..., None]
    rgb = rgb / np.maximum(a2, 1e-3)[..., None]
    return np.dstack([rgb.clip(0, 255), a2*255]), pad

def to_img(a): return Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGBA")

def resize(im, k):
    """Premultiplied downscale -> clean AA edges."""
    size = (max(1, round(im.width*k)), max(1, round(im.height*k)))
    return im.convert("RGBa").resize(size, Image.Resampling.LANCZOS).convert("RGBA")

def median_fill(arr, lo, hi):
    """Median RGB of opaque pixels in a hue window (PIL 0..255 hue), saturated and not dark."""
    rgb = arr[..., :3].astype(np.uint8); h = np.asarray(Image.fromarray(rgb, "RGB").convert("HSV"))
    s = (arr[..., 3] > 250) & (h[..., 0] >= lo) & (h[..., 0] <= hi) & (h[..., 1] > 60) & (h[..., 2] > 70)
    return np.median(rgb[s], 0)

def match(arr, src, ref, lo=0, hi=255):
    """Gain the pixels of one hue window only (so gold cuffs are not tinted by the teal correction)."""
    h = np.asarray(Image.fromarray(arr[..., :3].astype(np.uint8), "RGB").convert("HSV"))
    w = ndi.gaussian_filter(((h[..., 0] >= lo) & (h[..., 0] <= hi)).astype(np.float32), 1.0)[..., None]
    a = arr.copy(); a[..., :3] = a[..., :3]*(1-w) + (a[..., :3] * (ref / src)).clip(0, 255)*w; return a

def ref_arr(rel): return np.asarray(Image.open(BK / rel).convert("RGBA")).astype(np.float32)

def rot_about(im, deg_cw, pts):
    """Rotate (clockwise, expand) and map points."""
    w, h = im.size; r = np.radians(deg_cw); out = im.rotate(-deg_cw, resample=Image.Resampling.BICUBIC, expand=True)
    c, s = np.cos(r), np.sin(r); res = []
    for x, y in pts:
        dx, dy = x - w/2, y - h/2; res.append((out.width/2 + c*dx - s*dy, out.height/2 + s*dx + c*dy))
    return out, res

def trim(im, pts):
    bb = im.getbbox(); return im.crop(bb), [(x-bb[0], y-bb[1]) for x, y in pts]

report = {}
# ------------------------------------------------------------------ Glutathion arms + hands (baked arm+glove)
GL_INK = (24, 50, 60)
ARM_K, HAND_K, PX = 0.27, 0.30, 2            # unit scale per source px; files are stored at 2x unit

def glutathion():
    arms = pieces(load("glut_arms"), 4)
    hands = pieces(load("glut_hands"), 6, min_area=40000)
    teal_ref = median_fill(ref_arr("glutathion/torso_blank.png"), 115, 145)
    old = ref_arr("glutathion/arm_a.png"); hsv = np.asarray(Image.fromarray(old[..., :3].astype(np.uint8)).convert("HSV"))
    cream = np.median(old[(old[..., 3] > 250) & (hsv[..., 0] < 35) & (hsv[..., 1] < 110) & (hsv[..., 2] > 190)][:, :3], 0)
    report["cream_hand_colour"] = cream.tolist()
    def skin(arr):
        """Master hands are cream skin; the new sheet painted teal gloves. Recolour teal -> master cream, keep shading + ink."""
        rgb = arr[..., :3].astype(np.uint8); h = np.asarray(Image.fromarray(rgb, "RGB").convert("HSV"))
        t = (h[..., 0] >= 110) & (h[..., 0] <= 150) & (h[..., 2] > 78)
        v = arr[..., :3].mean(-1); med = np.median(v[t & (arr[..., 3] > 250)])
        out = arr.copy(); f = np.clip(v/med, 0.7, 1.15)[..., None]
        soft = ndi.gaussian_filter(t.astype(np.float32), 1.0)[..., None]
        out[..., :3] = arr[..., :3]*(1-soft) + (cream*f).clip(0, 255)*soft
        return out
    def disp(p, off, k=1.042): return (p[0]*k - off[0], p[1]*k - off[1])
    def build_arm(idx, hand_idx, rivet, cuff_bottom, deg, name):
        arr, off = arms[idx]; arr = match(arr, median_fill(arr, 115, 145), teal_ref, 105, 160)
        arr, pad = outline(arr, GL_INK, 13); off = (off[0]-pad, off[1]-pad)
        arm = resize(to_img(arr), ARM_K*PX)
        piv = np.array(disp(rivet, off))*ARM_K*PX; cb = np.array(disp(cuff_bottom, off))*ARM_K*PX
        harr, hoff = hands[hand_idx]
        harr = harr.copy()
        ys = np.nonzero(harr[..., 3] > 128)[0]; H = ys.max() - ys.min()
        cut = int(ys.min() + H*0.70)                                # drop the glove's own cuff (the arm already has one)
        harr[cut:, :, 3] = 0
        hand = to_img(skin(harr)); hand = resize(hand.crop(hand.getbbox()), HAND_K*PX).rotate(180)   # knuckles down, wrist up
        if idx == 3: hand = hand.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        canvas = Image.new("RGBA", (arm.width + 200, arm.height + 200)); o = 100
        hx, hy = o + cb[0] - hand.width/2, o + cb[1] - 16*PX       # wrist tucks under the cuff
        canvas.alpha_composite(hand, (round(hx), round(hy))); canvas.alpha_composite(arm, (o, o))
        grip = (hx + hand.width/2, hy + hand.height*0.55)
        rot, pts = rot_about(canvas, deg, [(o+piv[0], o+piv[1]), grip])
        rot, pts = trim(rot, pts)
        hand_only = Image.new("RGBA", rot.size)
        hrot, hp = rot_about(Image.new("RGBA", canvas.size), deg, [])
        lay = Image.new("RGBA", canvas.size); lay.alpha_composite(hand, (round(hx), round(hy)))
        cover = np.asarray(Image.new("RGBA", canvas.size)).copy(); tmp = Image.new("RGBA", canvas.size); tmp.alpha_composite(arm, (o, o))
        la = np.asarray(lay).copy(); la[..., 3] = (la[..., 3] * (1 - np.asarray(tmp)[..., 3]/255.0)).astype(np.uint8)
        lr, _ = rot_about(Image.fromarray(la, "RGBA"), deg, []); full, _ = rot_about(canvas, deg, []); bb = full.getbbox()
        hand_only = lr.crop(bb)
        rot.save(A / f"glutathion/{name}.png"); hand_only.save(A / f"glutathion/{name}_hand.png")
        report[name] = {"size": list(rot.size), "pivot": [round(v/PX, 1) for v in pts[0]], "hand": [round(v/PX, 1) for v in pts[1]]}
    # arm pieces: 0 slight bend (cap right) | 1 bent, cap right | 2 straight (cap left) | 3 bent, cap left
    build_arm(1, 3, (871, 572), (915, 1208), 28, "arm_far_r4")     # viewer-left, raised-fist glove
    build_arm(3, 3, (1720, 572), (1730, 1208), -28, "arm_near_r4")  # viewer-right, fist that holds the shield rim
    for i, n in ((0, "arm_straight_l"), (2, "arm_straight_r")):     # kept as spares (not rigged)
        arr, _ = arms[i]; arr = match(arr, median_fill(arr, 115, 145), teal_ref, 105, 160); arr, _p = outline(arr, GL_INK, 13)
        im = resize(to_img(arr), ARM_K*PX); im.save(A / f"glutathion/{n}.png"); report[n] = {"size": list(im.size)}
    for i, n in enumerate(("hand_rim_front", "hand_rim_side", "hand_open_l", "hand_fist", "hand_open_r", "hand_point")):
        arr, _ = hands[i]; im = resize(to_img(skin(arr)), HAND_K*PX); im.save(A / f"glutathion/{n}.png"); report[n] = {"size": list(im.size)}

# ------------------------------------------------------------------ Goc claw arms
GOC_K = 0.38
def goc():
    ps = pieces(load("goc_claws"), 4, chroma=34, dark=100, erode=5)
    ref = median_fill(ref_arr("goc_tu_do/pose_plain.png"), 180, 225)
    # disp coords: shoulder tab centre, grip/electron centre, wrist cut (hand part = beyond it)
    spec = [("claw_open", (655, 940), (300, 668), (360, 850)), ("claw_fist_e", (1140, 915), (855, 695), (880, 840)),
            ("claw_fist", (1640, 900), (1355, 725), (1385, 840)), ("claw_hang", (1775, 615), (1890, 1095), (1880, 975))]
    for (name, sh, grip, wrist), (arr, off) in zip(spec, ps):
        pur = median_fill(arr, 180, 225); h = np.asarray(Image.fromarray(arr[..., :3].astype(np.uint8)).convert("HSV"))
        purple = ((h[..., 0] >= 180) | (h[..., 0] < 10))[..., None]                     # leave the yellow electron alone
        arr = arr.copy(); arr[..., :3] = np.where(purple, (arr[..., :3]*(ref/pur)).clip(0, 255), arr[..., :3])
        pts = [(x*1.042 - off[0], y*1.042 - off[1]) for x, y in (sh, grip, wrist)]
        im = to_img(arr)
        if name != "claw_hang":                                    # mirror so the shoulder is on the left, hand up-right
            im = im.transpose(Image.Transpose.FLIP_LEFT_RIGHT); pts = [(im.width - x, y) for x, y in pts]
        sh_, gr, wr = [np.array(p) for p in pts]
        yy, xx = np.mgrid[:im.height, :im.width]
        ax = gr - wr; ax /= np.linalg.norm(ax)
        hand = ((xx - wr[0])*ax[0] + (yy - wr[1])*ax[1] > 0) & (np.hypot(xx - gr[0], yy - gr[1]) < 230)
        a = np.asarray(im).copy(); a[..., 3] = np.where(hand, a[..., 3], 0)
        full = resize(im, GOC_K*PX); front = resize(Image.fromarray(a, "RGBA"), GOC_K*PX)
        full.save(A / f"goc_tu_do/{name}.png"); front.save(A / f"goc_tu_do/{name}_hand.png")
        report[name] = {"size": list(full.size), "pivot": [round(float(v)*GOC_K, 1) for v in sh_], "hand": [round(float(v)*GOC_K, 1) for v in gr]}

# ------------------------------------------------------------------ Te Bao: arm poses, armless front body, stressed face
TB_INK = (158, 88, 92)
def te_bao_arms():
    ps = pieces(load("tebao_arms"), 8, chroma=30, dark=140, erode=3)
    body = ref_arr("te_bao/body_front_blank.png")
    light = lambda a, sel: np.median(a[sel & (a[..., 3] > 250) & (a[..., :3].mean(-1) > 165) & (a[..., :3].mean(-1) < 225)][:, :3], 0)
    armzone = np.zeros(body.shape[:2], bool); armzone[280:430, :68] = True; armzone[280:430, -68:] = True
    ref = light(body, armzone)                                     # match the painted arm on the body itself (highlights excluded)
    report["tb_arm_ref"] = ref.tolist()
    k = 195/395.0 * 2                                              # 2x unit; master arm is 195 unit px tall
    # sheet order: top row 0..3, bottom row 4..7. 3 duplicates 0 and 7 duplicates 4 (no "flat" pose delivered).
    spec = {"hang_l": (0, (575, 440)), "raised_l": (1, (985, 610)), "side_l": (2, (1455, 510)),
            "hang_r": (4, (425, 1020)), "raised_r": (5, (800, 1180)), "side_r": (6, (1195, 1085))}
    for name, (i, root) in spec.items():
        arr, off = ps[i]
        arr = match(arr, light(arr, np.ones(arr.shape[:2], bool)), ref)
        im = resize(to_img(arr), k)
        piv = [(root[0]*1.042 - off[0])*k, (root[1]*1.042 - off[1])*k]
        im.save(A / f"te_bao/arm_{name}.png")
        report[f"tb_arm_{name}"] = {"size": list(im.size), "pivot": [round(float(v)/2, 1) for v in piv]}

def te_bao_body():
    """Front blank body without its painted arms: fit a superellipse to the outline rows that have no arm, clip, re-ink."""
    a = ref_arr("te_bao/body_front_blank.png"); m = a[..., 3] > 128; H, W = m.shape
    pts = []
    for y in list(range(20, 262, 4)) + list(range(456, 556, 4)):
        x = np.nonzero(m[y])[0]
        if len(x): pts += [(x[0], y), (x[-1], y)]
    top = np.nonzero(m.any(1))[0][0]
    pts += [(x, np.nonzero(m[:, x])[0][0]) for x in range(150, 520, 8)]
    pts = np.array(pts, float)
    def res(p):
        cx, cy, ra, rb, n = p
        r = (np.abs((pts[:, 0]-cx)/ra)**n + np.abs((pts[:, 1]-cy)/rb)**n)**(1/n)
        return (r - 1)*min(ra, rb)
    fit = optimize.least_squares(res, [335, 300, 290, 285, 2.2], loss="soft_l1", f_scale=4).x
    cx, cy, ra, rb, n = fit
    report["tb_body_fit"] = {"cx": cx, "cy": cy, "rx": ra, "ry": rb, "n": n, "median_abs_err_px": float(np.median(np.abs(res(fit))))}
    ss = 4
    yy, xx = (np.mgrid[:H*ss, :W*ss] + 0.5)/ss
    bot = np.median([np.nonzero(m[:, x])[0][-1] for x in range(265, 410, 5)]) + 0.5      # painted bottom of the egg between the legs
    rb_low = bot - cy; report["tb_body_fit"]["ry_low"] = float(rb_low)
    def egg(shrink): return (np.abs((xx-cx)/(ra-shrink))**n + np.abs((yy-cy)/(np.where(yy > cy, rb_low, rb)-shrink))**n) <= 1
    def cover(mask): return mask.reshape(H, ss, W, ss).mean((1, 3))
    body_al = a[..., 3]/255.0
    shape, inner = cover(egg(0)), cover(egg(9))
    gy, gx = np.mgrid[:H, :W]
    rgb = a[..., :3].copy()
    # holes left where an arm root used to sit (alpha < shape): fill from nearest opaque body colour
    miss = (shape > 0) & (body_al < 0.95)
    _, (iy, ix) = ndi.distance_transform_edt(body_al < 0.95, return_indices=True); rgb[miss] = rgb[iy[miss], ix[miss]]
    rgb = repaint_right_side(rgb, cx, cy, ra, rb, n)
    # round 5: legs are a separate layer UNDER the egg, so the rim runs unbroken across both joins (no wedges)
    pim = Image.new("L", (W*4, H*4), 0); dr = ImageDraw.Draw(pim)
    left = [(187, 495), (286, 495), (281.5, 556), (290, 640), (150, 640), (150, 580), (196, 556)]    # one painted leg, traced
    for poly in (left, [(2*cx - x, y) for x, y in left]): dr.polygon([(x*4, y*4) for x, y in poly], fill=255)
    leg_al = body_al*np.asarray(pim.resize((W, H), Image.Resampling.LANCZOS)).astype(np.float32)/255.0
    leg_rgb = a[..., :3].copy()
    # dark strokes of the old body rim just below the new rim are repainted with leg pink
    rmax = np.abs((gx-cx)/(ra+7))**n + np.abs((gy-cy)/(rb_low+7))**n
    pink = np.median(a[(gy > 585) & (gy < 610) & (body_al > 0.95) & (a[..., :3].mean(-1) > 170)][:, :3], 0)
    stale = (rmax <= 1) & (leg_al > 0) & (a[..., :3].mean(-1) < 160)
    soft = ndi.gaussian_filter(ndi.binary_dilation(stale, disk(1)).astype(np.float32), 0.8)[..., None]*(rmax <= 1)[..., None]
    leg_rgb = leg_rgb*(1-soft) + pink*soft
    edge = np.clip(5.5 - ndi.distance_transform_edt(leg_al > 0.5), 0, 1)[..., None]*(gy < 575)[..., None]       # outline runs up to the rim
    leg_rgb = leg_rgb*(1-edge) + np.array((162, 100, 100), np.float32)*edge
    ring = np.clip(shape - inner, 0, 1)[..., None]
    egg_rgb = rgb*(1 - ring/np.maximum(shape, 1e-3)[..., None]) + np.array(TB_INK, np.float32)*ring/np.maximum(shape, 1e-3)[..., None]
    al = shape + leg_al*(1 - shape)
    out = (egg_rgb*shape[..., None] + leg_rgb*(leg_al*(1 - shape))[..., None]) / np.maximum(al, 1e-3)[..., None]
    to_img(np.dstack([out, al*255])).save(A / "te_bao/body_front_noarms.png")

def repaint_right_side(rgb, cx, cy, ra, rb, n):
    """Round 5: the upper-right smear (pale patch, hard vertical edge). Re-wash that sector by blending the clean colours
    above and below it along concentric egg arcs (so the inner rim stays continuous), then add paper grain."""
    H, W = rgb.shape[:2]; gy, gx = np.mgrid[:H, :W]
    u, v = (gx-cx)/ra, (gy-cy)/rb
    r = (np.abs(u)**n + np.abs(v)**n)**(1/n); th = np.degrees(np.arctan2(v, u))
    t0, t1 = -64.0, 24.0
    def sample(rr, t):
        c, s = np.cos(np.radians(t)), np.sin(np.radians(t))
        k = rr / (np.abs(c)**n + np.abs(s)**n)**(1/n)
        yy, xx = cy + rb*k*s, cx + ra*k*c
        return np.stack([ndi.map_coordinates(low[..., i], [yy, xx], order=1) for i in range(3)], -1)
    low = ndi.gaussian_filter(rgb, (1.6, 1.6, 0))
    w = np.clip((th - t0)/(t1 - t0), 0, 1)[..., None]
    wash = sample(r, np.full(r.shape, t0))*(1-w) + sample(r, np.full(r.shape, t1))*w
    noise = ndi.gaussian_filter(np.random.default_rng(5).standard_normal((H, W)), 0.9)   # paper grain (not copied: mirroring copied highlights)
    grain = (noise / noise.std() * 1.7)[..., None]
    mask = ((th > t0) & (th < t1) & (r > 0.36) & (r < 0.935)).astype(np.float32)
    mask = ndi.gaussian_filter(mask, 6)
    mask *= 1 - ndi.gaussian_filter((((gx-457)/38.0)**2 + ((gy-245)/25.0)**2 <= 1).astype(np.float32), 2.5)   # keep the painted blush
    return rgb*(1-mask[..., None]) + (wash + grain)*mask[..., None]

def te_bao_face():
    rgb = load("tebao_face_stressed"); lum = rgb.mean(-1); H, W = lum.shape
    yy, xx = np.mgrid[:H, :W]
    disc = np.hypot(xx - 1021, yy - 1027) < 560                    # strictly inside the disc outline
    bg = np.stack([ndi.median_filter(rgb[::8, ::8, c], 31) for c in range(3)], -1).repeat(8, 0).repeat(8, 1)[:H, :W]
    def comps(mask, min_area):
        lab, k = ndi.label(mask); s = ndi.sum(mask, lab, range(1, k+1)); return np.isin(lab, 1 + np.nonzero(s >= min_area)[0]), lab
    strokes, _ = comps((lum < 150) & disc, 900)                    # specks are far smaller than the smallest stroke
    soft_s = ndi.gaussian_filter(ndi.binary_dilation(strokes, disk(1)).astype(np.float32), 1.0)
    al_s = np.clip((200 - lum)/70.0, 0, 1) * ndi.binary_dilation(strokes, disk(4))
    al_s = np.maximum(al_s, strokes*1.0) * (soft_s > 0.02)
    out = np.dstack([rgb, al_s*255])
    # sweat drop: everything that differs from the pink inside its box
    box = np.zeros_like(disc); box[820:1050, 1430:1545] = True
    drop, _ = comps(ndi.binary_opening((np.abs(rgb - bg).sum(-1) > 38) & box, disk(3)), 3000)
    drop = ndi.binary_fill_holes(ndi.binary_closing(drop, disk(5)))
    al_d = ndi.gaussian_filter(drop.astype(np.float32), 1.5)
    out[..., 3] = np.maximum(out[..., 3], al_d*255)
    # no blush here: the blank bodies already carry painted blush
    eyes, lab = comps(strokes & (yy > 950) & (yy < 1110), 900)
    cents = sorted(ndi.center_of_mass(eyes, ndi.label(eyes)[0], range(1, ndi.label(eyes)[1]+1)), key=lambda c: c[1])
    em = np.array([(cents[0][1]+cents[-1][1])/2, (cents[0][0]+cents[-1][0])/2]); dist = cents[-1][1]-cents[0][1]
    k = 157.8/dist*3                                               # 3 = rig_proof.HQ; 157.8 = unit eye distance of the old disc
    im = to_img(out); bb = im.getchannel("A").point(lambda v: 255 if v > 6 else 0).getbbox(); im = resize(im.crop(bb), k)
    im.save(A / "te_bao/expr_stressed_hq.png")
    pl = {"eye_mid": [float((em[0]-bb[0])*k), float((em[1]-bb[1])*k)], "size": list(im.size)}
    (A / "te_bao/_expr_stressed_hq.json").write_text(json.dumps(pl)); report["tb_face"] = pl

# ------------------------------------------------------------------ registry
def registry():
    rigs = json.loads((BK / "rigs.json").read_text()); parts = json.loads((BK / "parts.json").read_text())
    g = rigs["glutathion"]
    g["z_order"] = ["cape", "leg_far", "leg_near", "arm_far", "arm_near", "torso", "emblem", "head", "shield", "arm_near.hand"]
    g["torso"]["sockets"]["shoulder_l"] = [40, 165]; g["torso"]["sockets"]["shoulder_r"] = [303, 165]
    g["arm_far"] = {"file": "glutathion/arm_far_r4.png", "px_scale": PX, "pivot": report["arm_far_r4"]["pivot"], "hand": report["arm_far_r4"]["hand"],
                    "socket": "shoulder_l", "rest_deg": 0, "range_deg": [-10, 100], "note": "r4 art; shoulder tab tucks under the torso"}
    g["arm_near"] = {"file": "glutathion/arm_near_r4.png", "hand_file": "glutathion/arm_near_r4_hand.png", "px_scale": PX,
                     "pivot": report["arm_near_r4"]["pivot"], "hand": report["arm_near_r4"]["hand"], "socket": "shoulder_r", "rest_deg": 0,
                     "range_deg": [-95, 0], "note": "r4 art; fist sits on the shield rim (drawn over the shield)"}
    g["shield"] = {"file": "glutathion/shield.png", "pivot": [154, 154], "scale": 0.72, "attach": "arm_near.hand", "grip_radius": 90, "tilt": 22.5,
                   "follow": 0.3, "note": "centre = hand + grip_radius * (cos, sin)(follow*arm_deg): always outboard of the hand, never behind the helmet"}
    g.pop("tuck_above_deg", None)
    goc_ = rigs["goc_tu_do"]; old = goc_["arm"]
    states = {"open": "claw_open", "closed": "claw_fist_e", "empty": "claw_fist", "hang": "claw_hang"}
    goc_["arm"] = {"px_scale": PX, "shoulder_offset": [185, 62], "range_deg": [-55, 30],
                   "states": {s: {"file": f"goc_tu_do/{n}.png", "hand_file": f"goc_tu_do/{n}_hand.png", "pivot": report[n]["pivot"], "hand": report[n]["hand"]} for s, n in states.items()},
                   "note": "r4 art drawn behind the body, hand layer re-drawn in front. closed = fist holding the electron (electron is painted in the part)."}
    rigs["te_bao"]["bodies"]["front_noarms"] = "te_bao/body_front_noarms.png"
    rigs["te_bao"]["expressions"]["stressed"] = "te_bao/expr_stressed_hq.png"
    rigs["te_bao"]["arms"] = {"px_scale": 2, "sockets_l": [70, 318], "sockets_r": [600, 318],
                              "parts": {n: {"file": f"te_bao/arm_{n}.png", "pivot": report[f"tb_arm_{n}"]["pivot"]} for n in ("hang_l", "raised_l", "side_l", "hang_r", "raised_r", "side_r")},
                              "note": "front body only (3/4 body keeps its painted arms). flat pose was not delivered."}
    for n, dx in (("side_l", 36), ("side_r", -14)): rigs["te_bao"]["arms"]["parts"][n]["socket_dx"] = dx
    rigs["te_bao"]["motion"] = "body squash/bob/tilt about the feet; separate arm parts on the armless front body"
    (A / "rigs.json").write_text(json.dumps(rigs, indent=1))
    for char, names in (("glutathion", ["arm_far_r4", "arm_near_r4", "arm_straight_l", "arm_straight_r", "hand_rim_front", "hand_rim_side", "hand_open_l", "hand_fist", "hand_open_r", "hand_point"]),
                        ("goc_tu_do", ["claw_open", "claw_fist_e", "claw_fist", "claw_hang"])):
        for n in names:
            e = {"name": n, "file": f"{char}/{n}.png", "size": report[n]["size"], "px_scale": PX, "source": "raw/parts (round 4 art)"}
            if "pivot" in report[n]: e["pivot_px"] = [round(v*PX) for v in report[n]["pivot"]]; e["role"] = "rig part"
            else: e["role"] = "spare, not rigged"
            parts[char] = [p for p in parts[char] if p["name"] != n] + [e]
    for n in ("hang_l", "raised_l", "side_l", "hang_r", "raised_r", "side_r"):
        r = report[f"tb_arm_{n}"]
        parts["te_bao"].append({"name": f"arm_{n}", "file": f"te_bao/arm_{n}.png", "size": r["size"], "px_scale": 2, "pivot_px": [round(v*2) for v in r["pivot"]], "role": "rig part"})
    parts["te_bao"].append({"name": "body_front_noarms", "file": "te_bao/body_front_noarms.png", "size": [670, 636], "role": "rig part"})
    parts["te_bao"].append({"name": "expr_stressed_hq", "file": "te_bao/expr_stressed_hq.png", "size": report["tb_face"]["size"], "px_scale": 3, "role": "rig part"})
    (A / "parts.json").write_text(json.dumps(parts, indent=1))

if __name__ == "__main__":
    glutathion(); goc(); te_bao_arms(); te_bao_body(); te_bao_face(); registry()
    print(json.dumps(report, default=float))
