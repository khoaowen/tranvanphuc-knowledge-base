#!/usr/bin/env python3
"""Round-2 asset cleanup (venv python). Idempotent: first run backs the round-1 parts up to assets/puppets/_r1_backup/
and always re-derives from the backup, so re-running never compounds smoothing.

* Glutathion parts: supersampled silhouette clean (islands/pinholes removed, smooth AA matte, edge colour taken from the
  inner artwork instead of the halo) and, for arms, a complete dark ink outline (the arm root cap had none, which read as a
  flat teal disc past the torso).
* Te Bao bodies: notch/fray smoothing of arm roots and tips, speck removal, edge decontamination.
* Goc Tu Do arms: re-cut at 2x (arm_a_hr.png) with a clean anti-aliased matte + uniform ink edge; closed fist redrawn
  geometrically (arm_a_closed_hr.png = forearm+palm behind, claw_fingers_hr.png = fingers in front of the electron).
* Occluders: assets/sets/cell/occ_mid_sides_<variant>_clean.png (components with a hard vertical crop edge or tiny strays removed).
assets/master is never touched."""
import math, pathlib, shutil
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

P = pathlib.Path(__file__).resolve().parent.parent
A = P / "assets/puppets"
BK = A / "_r1_backup"

def _src(rel):
    """Round-1 original (backed up on first run)."""
    f = A / rel; b = BK / rel
    if not b.exists():
        b.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(f, b)
    return Image.open(b).convert("RGBA")

def _resize_f(arr, size, flt):
    return np.asarray(Image.fromarray(arr.astype(np.float32), "F").resize(size, flt))

def _premul_resize(im, k_up):
    a = np.asarray(im).astype(np.float32) / 255.0
    pm = a.copy(); pm[..., :3] *= pm[..., 3:]
    size = (im.width * k_up, im.height * k_up)
    pm = np.stack([_resize_f(pm[..., c], size, Image.LANCZOS) for c in range(4)], -1).clip(0, 1)
    al = pm[..., 3]
    rgb = np.where(al[..., None] > 1e-3, pm[..., :3] / np.maximum(al[..., None], 1e-3), 0)
    return rgb.clip(0, 1), al

def _dil(m, r): return ndi.distance_transform_edt(~m) <= r
def _ero(m, r): return ndi.distance_transform_edt(m) > r

def clean(im, ss=3, out_k=1, close=2.0, open_=1.5, smooth=1.1, min_island=200, hole=120, band=3.0,
          ink=None, ink_w=0.0, ink_light=55, despeck_pale=False, pad=0):
    """Return a cleaned RGBA image of size (w*out_k, h*out_k). Lengths are in source px."""
    if pad: im = Image.fromarray(np.pad(np.asarray(im), ((pad, pad), (pad, pad), (0, 0))), "RGBA")
    rgb, al = _premul_resize(im, ss)
    solid = al > 0.5
    lab, n = ndi.label(solid)
    if n:
        sizes = ndi.sum(solid, lab, range(1, n + 1)); solid = np.isin(lab, 1 + np.nonzero(sizes >= min_island * ss * ss)[0])
    inv = ~solid; lab, n = ndi.label(inv)
    if n:
        sizes = ndi.sum(inv, lab, range(1, n + 1)); border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]])))
        for i in range(1, n + 1):
            if i not in border and sizes[i - 1] < hole * ss * ss: solid |= lab == i
    if close: solid = _ero(_dil(solid, close * ss), close * ss)
    if open_: solid = _dil(_ero(solid, open_ * ss), open_ * ss)
    d_in = ndi.distance_transform_edt(solid)
    # edge colour: nearest pixel deeper than `band` px inside (kills halo / light fringe)
    inner = d_in > band * ss
    if despeck_pale:
        pale = (rgb.min(-1) > 0.66) & solid
        inner &= ~_dil(pale, 1.5 * ss)
    _, (iy, ix) = ndi.distance_transform_edt(~inner, return_indices=True)
    d_out = ndi.distance_transform_edt(~solid)
    zone = (d_in <= band * ss) | (d_out <= 3 * ss)
    zone |= (despeck_pale & (rgb.min(-1) > 0.66)) if despeck_pale else False
    rgb2 = rgb.copy(); rgb2[zone] = rgb[iy[zone], ix[zone]]
    if despeck_pale:
        pale = (rgb.min(-1) > 0.66) & solid; rgb2[pale] = rgb[iy[pale], ix[pale]]
    if ink is not None and ink_w:
        ink_c = np.array(ink, np.float32) / 255.0; lum = lambda c: (c * np.array([.3, .59, .11])).sum(-1)
        light = lum(rgb2) > lum(ink_c) + ink_light / 255.0
        w = np.clip((ink_w * ss - d_in) / (0.9 * ss) + 0.0, 0, 1) * (d_in >= 0)
        w = np.where(solid | (d_out <= 1.5 * ss), np.clip(w, 0, 1), 0) * light
        outside = (~solid) & (d_out <= 1.5 * ss); w[outside] = light[outside] * 1.0
        rgb2 = rgb2 * (1 - w[..., None]) + ink_c * w[..., None]
    f = ndi.gaussian_filter(solid.astype(np.float32), smooth * ss)
    a2 = np.clip((f - 0.30) / 0.40, 0, 1); a2 = a2 * a2 * (3 - 2 * a2)
    a2 = np.where(d_out > 3 * ss, 0, a2)
    k = ss // out_k
    size = (im.width * out_k, im.height * out_k)
    pm = np.concatenate([rgb2 * a2[..., None], a2[..., None]], -1)
    pm = np.stack([_resize_f(pm[..., c], size, Image.BOX) for c in range(4)], -1)
    al = pm[..., 3:]; col = np.where(al > 1e-3, pm[..., :3] / np.maximum(al, 1e-3), 0)
    return Image.fromarray((np.concatenate([col, al], -1).clip(0, 1) * 255 + 0.5).astype(np.uint8), "RGBA")

GL_INK = (24, 50, 60)
def glutathion():
    for n in ("arm_a", "arm_b"):
        clean(_src(f"glutathion/{n}.png"), ss=4, close=5.0, open_=2.5, smooth=1.5, band=5.5, ink=GL_INK, ink_w=4.2, ink_light=-255).save(A / f"glutathion/{n}.png")
    for n in ("leg_a", "leg_b", "torso_blank", "cape", "shield", "head_determined", "head_strained", "head_triumphant"):
        clean(_src(f"glutathion/{n}.png"), ss=3, close=1.2, open_=0.8, smooth=0.9, band=2.5, min_island=120, hole=60).save(A / f"glutathion/{n}.png")

def te_bao():
    for n in ("body_front_blank", "body_3q_blank"):
        clean(_src(f"te_bao/{n}.png"), ss=3, close=5.0, open_=4.0, smooth=1.6, band=3.5, min_island=400, hole=300).save(A / f"te_bao/{n}.png")

def _line_colour(arr):
    al = arr[..., 3] > 200; return tuple(int(v) for v in np.median(arr[al][..., :3], 0))

def _tile_tex(op, K):
    """Luminance texture of the felt, tiled from a clean forearm patch, so the drawn palm/fingers match the arm's grain."""
    a = np.asarray(op).astype(np.float32); patch = a[147*K:154*K, 62*K:104*K, :3]; assert (np.asarray(op)[147*K:154*K, 62*K:104*K, 3] > 250).all()
    lum = patch.mean(-1); lum = lum / lum.mean()
    return np.tile(lum, (int(np.ceil(500*K / lum.shape[0])), int(np.ceil(500*K / lum.shape[1]))))

def _apply_tex(im, tex, only_after=None, skip_back=None):
    a = np.asarray(im).astype(np.float32); H, W = a.shape[:2]; t = tex[:H, :W]
    f = (1 + (t - 1) * 0.9).clip(0.8, 1.2)[..., None]
    if skip_back is not None:      # keep the original (already textured) forearm pixels untouched
        keep = (np.asarray(skip_back)[..., 3] > 200)[..., None]; f = np.where(keep, 1.0, f)
    a[..., :3] = (a[..., :3] * f).clip(0, 255)
    return Image.fromarray(a.astype(np.uint8), "RGBA")

def goc_arms():
    K = 2
    op = clean(_src("goc_tu_do/arm_a.png"), ss=4, out_k=K, close=2.0, open_=1.6, smooth=1.1, band=4.5, ink=(52, 26, 60), ink_w=3.4, ink_light=-255, despeck_pale=True, pad=0)
    op.save(A / "goc_tu_do/arm_a_hr.png")
    W, H = op.size
    fill = _line_colour(np.asarray(op)); ink = (52, 26, 60)
    # forearm axis in unit coords: through (60,140),(100,154); cut the open hand off at a plane perpendicular to it.
    ux, uy = math.cos(math.radians(19.3)), math.sin(math.radians(19.3))
    t_cut = (120 - 60) * ux + (156 - 140) * uy
    yy, xx = np.mgrid[:H, :W] / K
    proj = (xx - 60) * ux + (yy - 140) * uy
    arr = np.asarray(op).copy(); arr[..., 3] = np.where(proj > t_cut, 0, arr[..., 3])
    back = Image.fromarray(arr, "RGBA")
    SS = 4
    def layer(): return Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    def S(p): return (p[0] * K * SS, p[1] * K * SS)
    def stroke(d, pts, w, col, rounded=True):
        pts = [S(p) for p in pts]; ww = w * K * SS; d.line(pts, fill=col + (255,), width=int(ww), joint="curve")
        if rounded:
            for p in (pts[0], pts[-1]): d.ellipse((p[0] - ww / 2, p[1] - ww / 2, p[0] + ww / 2, p[1] + ww / 2), fill=col + (255,))
    def bez(p0, p1, p2, n=24):
        return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0], (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]) for t in np.linspace(0, 1, n)]
    # palm (behind the electron): rounded block continuing the forearm
    pl = layer(); d = ImageDraw.Draw(pl)
    c = (136, 161); rx, ry = 25, 21
    pts = []
    for a in np.linspace(0, 2 * math.pi, 60, endpoint=False):
        x_, y_ = rx * math.cos(a), ry * math.sin(a); r_ = math.radians(19)
        pts.append(S((c[0] + x_ * math.cos(r_) - y_ * math.sin(r_), c[1] + x_ * math.sin(r_) + y_ * math.cos(r_))))
    d.polygon(pts, fill=ink + (255,)); sh = ImageDraw.Draw(pl)
    pts2 = []
    for a in np.linspace(0, 2 * math.pi, 60, endpoint=False):
        x_, y_ = (rx - 2.6) * math.cos(a), (ry - 2.6) * math.sin(a); r_ = math.radians(19)
        pts2.append(S((c[0] + x_ * math.cos(r_) - y_ * math.sin(r_), c[1] + x_ * math.sin(r_) + y_ * math.cos(r_))))
    sh.polygon(pts2, fill=fill + (255,))
    pal = pl.resize((W, H), Image.LANCZOS)
    # keep the forearm ink join clean: palm sits under the cut forearm
    comb = Image.new("RGBA", (W, H), (0, 0, 0, 0)); comb.alpha_composite(pal); comb.alpha_composite(back)
    # re-ink the seam between palm and forearm by redrawing the palm fill over the cut edge
    seam = layer(); ds = ImageDraw.Draw(seam)
    pts3 = []
    for a in np.linspace(0, 2 * math.pi, 60, endpoint=False):
        x_, y_ = (rx - 3.4) * math.cos(a), (ry - 3.4) * math.sin(a); r_ = math.radians(19)
        pts3.append(S((c[0] + x_ * math.cos(r_) - y_ * math.sin(r_), c[1] + x_ * math.sin(r_) + y_ * math.cos(r_))))
    ds.polygon(pts3, fill=fill + (255,)); comb.alpha_composite(seam.resize((W, H), Image.LANCZOS))
    tex = _tile_tex(op, K)
    comb = _apply_tex(comb, tex, only_after=None, skip_back=back)
    comb.save(A / "goc_tu_do/arm_a_closed_hr.png")
    # fingers (in front of the electron): three fat curled bars crossing the ball + short thumb, each with ink edge + knuckle crease
    fl = layer(); d = ImageDraw.Draw(fl)
    E = (166, 160)
    fingers = [((144, 143), (176, 130), (190, 152)), ((146, 157), (182, 150), (196, 166)), ((144, 172), (176, 172), (190, 182))]
    lite = tuple(min(255, int(v * 1.18)) for v in fill); darkc = tuple(int(v * 0.8) for v in fill)
    for p0, p1, p2 in fingers:
        pts = bez(p0, p1, p2); stroke(d, pts, 12.4, ink)
    for p0, p1, p2 in fingers:
        pts = bez(p0, p1, p2); stroke(d, pts, 8.2, fill)
        stroke(d, [(q[0] - 0.6, q[1] - 1.6) for q in pts[3:-4]], 2.0, lite, rounded=True)
        k_ = pts[len(pts) // 2]; d.line([S((k_[0] - 1, k_[1] - 4)), S((k_[0] + 1, k_[1] + 4))], fill=darkc + (255,), width=int(1.6 * K * SS))
    th = bez((140, 184), (156, 196), (176, 190)); stroke(d, th, 11.0, ink); stroke(d, th, 7.0, fill)
    _apply_tex(fl.resize((W, H), Image.LANCZOS), tex).save(A / "goc_tu_do/claw_fingers_hr.png")
    print("goc arms", op.size, "fill", fill)

def occluders():
    cell = P / "assets/sets/cell"
    for v in ("calm", "attack", "restored"):
        im = Image.open(cell / f"occ_mid_sides_{v}.png").convert("RGBA"); a = np.asarray(im)[..., 3] > 128
        lab, n = ndi.label(a); H, W = a.shape; drop = []
        for i in range(1, n + 1):
            m = lab == i; ys, xs = np.nonzero(m)
            if m.sum() < 600: drop.append(i); continue
            for edge in (xs.max(), xs.min()):                       # a hard vertical crop edge: many pixels share one extreme column
                if (xs == edge).sum() >= 14 and edge not in (0, W - 1) and (edge > W * 0.1 and edge < W * 0.9): drop.append(i); break
        keep = a & ~np.isin(lab, drop)
        out = np.asarray(im).copy(); out[..., 3] = np.where(keep, out[..., 3], 0)
        # soften remaining alpha edge
        out[..., 3] = (ndi.gaussian_filter(out[..., 3].astype(np.float32), 0.8)).clip(0, 255).astype(np.uint8) * (keep | _dil(keep, 2))
        Image.fromarray(out, "RGBA").save(cell / f"occ_mid_sides_{v}_clean.png")
        print("occ", v, "components", n, "dropped", len(drop))

if __name__ == "__main__":
    glutathion(); te_bao(); goc_arms(); occluders(); print("done")
