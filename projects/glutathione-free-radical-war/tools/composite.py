#!/usr/bin/env python3
"""Shared compositing module (round 3) used by every proof plate (venv python).
Grading, rim light, contact/ambient shadows, receded chorus, and the ONE foreground occluder stack live here.
Nothing here touches art files; it only combines existing parts."""
import pathlib
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage as ndi

P = pathlib.Path(__file__).resolve().parent.parent
CELL = P / "assets/sets/cell"
BGFILE = {"calm": "bg.png", "attack": "bg_attack.png", "restored": "bg_restored.png"}

# ------------------------------------------------------------------ plate mode (light / dark review floor)
MODE = {"dark": False}
def set_mode(name): MODE["dark"] = (name == "dark")
def is_dark(): return MODE["dark"]

PLATE = {"light": ((245, 240, 228, 255), (234, 226, 210, 255)), "dark": ((22, 24, 40, 255), (74, 76, 100, 255))}
def plate(w, h, bgn, floor):
    top, fl = PLATE[bgn]
    c = Image.new("RGBA", (w, h), top); ImageDraw.Draw(c).rectangle((0, floor, w, h), fill=fl)
    return c

# ------------------------------------------------------------------ shadows
def _layer(canvas): return Image.new("RGBA", canvas.size, (0, 0, 0, 0))
def _ell(canvas, cx, cy, rx, ry, col, blur):
    l = _layer(canvas); ImageDraw.Draw(l).ellipse((cx-rx, cy-ry, cx+rx, cy+ry), fill=col)
    canvas.alpha_composite(l.filter(ImageFilter.GaussianBlur(max(0.6, blur))))

def ambient_shadow(canvas, cx, cy, rx, ry, a=0.35, on_set=False):
    """One solid soft ellipse (no pale pool: that read as a broken ring on dark floors)."""
    col = (0, 0, 8) if MODE["dark"] else (30, 15, 20)
    _ell(canvas, cx, cy, rx*1.15, ry*1.6, col + (int(255*min(0.85, a*(2.0 if MODE["dark"] else 1.5))),), ry*0.55)

def contact_shadow(canvas, x, y, rx, scale, a=125):
    """Crisp shallow ellipse on the floor plane centred on the measured sole run."""
    col = (0, 0, 0, min(255, int(a*1.7))) if MODE["dark"] else (30, 15, 20, min(255, int(a*1.2)))
    _ell(canvas, x, y + 0.5*scale, rx, 4.5*scale, col, max(0.9, 1.2*scale))

def cast_shadow(canvas, layer, floor, var="calm", a=0.45, squash=0.09, shear=None):
    """Silhouette of `layer` laid onto the floor plane below `floor`, leaning away from the key light (attack light is on the right)."""
    al = layer.getchannel("A"); bb = al.getbbox()
    if not bb: return
    sil = al.crop(bb); h = max(2, int(sil.height*squash)); sil = sil.resize((sil.width, h), Image.Resampling.BILINEAR)
    sil = sil.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    lean = shear if shear is not None else (-1.3 if var == "attack" else 1.1)
    m = Image.new("L", canvas.size, 0)
    for row in range(h):
        line = sil.crop((0, row, sil.width, row+1)); m.paste(line, (bb[0] + int(lean*row), int(floor) - 3 + row), line)
    m = m.filter(ImageFilter.GaussianBlur(3)).point(lambda v: int(v*a))
    sh = Image.new("RGBA", canvas.size, (35, 8, 30, 0)); sh.putalpha(m); canvas.alpha_composite(sh)

def ground_shadows(canvas, runs, floor, s, a=140, lift=None):
    for k, (cx, hw, yb) in enumerate(runs):
        h = 0 if lift is None else lift[k]; f = min(1.0, h / (70*s)) if h else 0
        contact_shadow(canvas, cx, floor - 1*s, hw + (7 + 14*f)*s, s, a*(1 - 0.6*f))

def shadow(canvas, cx, cy, rx, ry, a=0.5):           # legacy name kept for rig_proof callers
    ambient_shadow(canvas, cx, cy, rx, ry, a)

def sole_centre(runs, fallback):
    """Ambient shadow x: mean of the measured sole runs, weighted by width (so it sits under the feet, not the sprite centre)."""
    if not runs: return fallback
    w = sum(hw for _, hw, _ in runs); return sum(cx*hw for cx, hw, _ in runs) / w

# ------------------------------------------------------------------ bold string (lit fuse on a dark set)
# Opt-in only (on-set plates and the video comp): thickened bright core, dark outline, warm glow. Sizes are canvas px at 1920x1080.
FUSE_BOLD = dict(grow=2, core=(255, 224, 128), outline=(38, 10, 28), edge=2, glow=(255, 184, 72), glow_blur=5.0, glow_gain=2.2, knot=5)

def outline_glow(layer, style):
    """Restyle a thin line layer (only its alpha is used) as glow + outline + thick core. Returns a new RGBA layer."""
    def disc(r): y, x = np.ogrid[-r:r+1, -r:r+1]; return x*x + y*y <= r*r + r
    al = np.asarray(layer.getchannel("A")).astype(np.float32) / 255.0
    core = ndi.grey_dilation(al, footprint=disc(style["grow"]))
    edge = ndi.grey_dilation(core, footprint=disc(style["edge"]))
    glow = np.clip(ndi.gaussian_filter(edge, style["glow_blur"]) * style["glow_gain"], 0, 0.85)
    out = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    for colour, a in ((style["glow"], glow), (style["outline"], edge), (style["core"], core)):
        l = Image.new("RGBA", layer.size, colour + (0,)); l.putalpha(Image.fromarray((a*255).astype(np.uint8), "L")); out.alpha_composite(l)
    return out

# ------------------------------------------------------------------ rim light / grading
def rim_light(layer, color, direction=(-4, 0), strength=0.55, blur=1.3, all_round=0.0):
    """Light the silhouette edge facing `direction` (edge = alpha minus alpha shifted away). all_round adds a thin edge on every side."""
    a = np.asarray(layer).astype(np.float32); al = a[..., 3] / 255.0; rgb = a[..., :3]
    dx, dy = direction
    e = np.clip(al - np.roll(np.roll(al, dx, 1), dy, 0), 0, 1)
    if all_round:
        er = ndi.grey_erosion(al, size=(5, 5)); e = np.maximum(e, np.clip(al - er, 0, 1) * all_round)
    e = ndi.gaussian_filter(e, blur)[..., None] * (al[..., None] > 0.2)
    rgb = rgb*(1 - strength*e) + np.array(color, np.float32)*strength*e
    return Image.fromarray(np.concatenate([rgb.clip(0, 255), a[..., 3:]], -1).astype(np.uint8), "RGBA")

# per set: (multiply, tint, tint amount, rim colour, rim dir, rim strength)
GRADE = {"calm": dict(mul=(1.03, 0.97, 0.93), tint=(255, 190, 140), amt=0.07, rim=(255, 240, 205), rdir=(6, 3), rk=0.7),
         "attack": dict(mul=(1.00, 0.80, 0.94), tint=(130, 40, 105), amt=0.17, rim=(255, 70, 55), rdir=(-9, 0), rk=0.95),
         "restored": dict(mul=(1.04, 1.0, 0.90), tint=(255, 215, 150), amt=0.09, rim=(255, 245, 200), rdir=(6, 3), rk=0.75)}
def grade(layer, var, rim_k=1.0):
    g = GRADE[var]; a = np.asarray(layer).astype(np.float32); rgb = a[..., :3] * np.array(g["mul"], np.float32)
    lum = (rgb.mean(-1, keepdims=True) / 140.0).clip(0.3, 1.2)
    rgb = rgb*(1 - g["amt"]) + np.array(g["tint"], np.float32)*g["amt"]*lum
    out = Image.fromarray(np.concatenate([rgb.clip(0, 255), a[..., 3:]], -1).astype(np.uint8), "RGBA")
    out = rim_light(out, g["rim"], g["rdir"], min(1.0, g["rk"]*rim_k), 0.8)
    if var == "attack": out = rim_light(out, (255, 150, 110), (3, 0), 0.25)              # thin warm fill rim on the left too
    return out

def separation_halo(layer, var, k=0.34):
    """Dark value halo behind a layer (blurred dilated silhouette) so a pink body separates from pink/peach set colours."""
    al = np.asarray(layer.getchannel("A")).astype(np.float32) / 255.0
    h = ndi.gaussian_filter(ndi.grey_dilation(al, size=(7, 7)), 5)
    col = {"calm": (70, 30, 35), "attack": (35, 8, 40), "restored": (85, 45, 30)}[var]
    out = np.zeros(al.shape + (4,), np.uint8); out[..., :3] = col; out[..., 3] = (h*255*k).clip(0, 255)
    return Image.fromarray(out, "RGBA")

def stage(canvas, layer, var, rim_k=1.0, halo=False):
    """Composite a transparent character layer onto a set plate: graded + rim lit (+ optional separation halo)."""
    if halo: canvas.alpha_composite(separation_halo(layer, var))
    canvas.alpha_composite(grade(layer, var, rim_k))

def outline_layer(layer, color, width=4):
    """Flat `color` silhouette `width` px larger than the layer; composite it first to get an outline."""
    al = np.asarray(layer.getchannel("A")).astype(np.float32)/255.0
    y, x = np.mgrid[-width:width+1, -width:width+1]
    big = ndi.gaussian_filter(ndi.grey_dilation(al, footprint=x*x + y*y <= width*width), 0.7)
    out = np.zeros(al.shape + (4,), np.uint8); out[..., :3] = color; out[..., 3] = (big*255).clip(0, 255)
    return Image.fromarray(out, "RGBA")

def review_rim(layer, lift=1.0):
    """Review-plate lighting. One narrow directional rim inside the silhouette (no all-round edge: that read as a lilac halo).
    Light floor: warm rim on the upper left. Dark floor: cool rim on the upper right. `lift` brightens a dark body on navy."""
    if not MODE["dark"]: return rim_light(layer, (255, 244, 215), (4, 3), 0.45, 0.8)
    if lift != 1.0:
        a = np.asarray(layer).astype(np.float32).copy(); a[..., :3] = (a[..., :3]*lift).clip(0, 255); layer = Image.fromarray(a.astype(np.uint8), "RGBA")
    return rim_light(layer, (185, 200, 215), (-4, 3), 0.40, 0.8)

# ------------------------------------------------------------------ receded (background) chorus
_rec = {}
def receded(src, haze, dark=0.80, mix=0.20, rim=(255, 205, 150), rim_k=0.6, key=None):
    """Background chorus: darker value + haze toward the set; warm rim keeps it separate from hero teal; dark-ish outline lift."""
    k = (key, haze, dark, mix, rim)
    if k in _rec: return _rec[k]
    a = np.asarray(src).astype(np.float32); rgb = a[..., :3]*dark; rgb = rgb*(1-mix) + np.array(haze, np.float32)*mix
    out = Image.fromarray(np.concatenate([rgb.clip(0, 255), a[..., 3:]], -1).astype(np.uint8), "RGBA")
    if rim_k: out = rim_light(out, rim, (3, -2), rim_k, 1.0, all_round=0.25)
    _rec[k] = out; return out

# ------------------------------------------------------------------ foreground occluder stack
_fg = {}
def _opaque(im, hole_max=900):
    """Make an occluder opaque wherever it exists: interior alpha -> 255, small holes filled with the nearest occluder colour,
    only a ~1px AA edge stays soft. Prevents see-through outlines of a rear character behind coral."""
    a = np.asarray(im).copy(); al = a[..., 3]
    solid = ndi.binary_closing(al > 100, iterations=2)
    holes = ndi.binary_fill_holes(solid) & ~solid; lab, n = ndi.label(holes)
    if n:
        sz = ndi.sum(holes, lab, range(1, n+1)); solid |= np.isin(lab, [i+1 for i, s_ in enumerate(sz) if s_ <= hole_max])
    soft = ndi.gaussian_filter(solid.astype(np.float32), 0.8)
    a[..., 3] = np.where(ndi.binary_erosion(solid, iterations=1), 255, np.where(solid, (soft*255).clip(160, 255), 0)).astype(np.uint8)
    miss = solid & (al < 100)
    if miss.any():
        _, (iy, ix) = ndi.distance_transform_edt(miss, return_indices=True)
        for c in range(3): a[..., c] = np.where(miss, a[iy, ix, c], a[..., c])
    return Image.fromarray(a, "RGBA")

def ledge(var):
    """Painted foreground lip at both stage sides, 4x supersampled polygon cut from the plate (opaque)."""
    bg = Image.open(CELL / BGFILE[var]).convert("RGBA")
    left = [(-20, 898), (80, 920), (175, 932), (240, 933), (275, 942), (330, 945), (390, 948), (432, 958), (475, 985), (525, 1028), (566, 1085), (300, 1100), (-20, 1100)]
    al = np.maximum(_mask(bg.size, left), _mask(bg.size, [(1920 - x, y) for x, y in left]))     # smooth painted lip contour
    bg.putalpha(Image.fromarray((al*255).astype(np.uint8))); return bg

LIP_LIFT = 15
def lip_edge(var):
    """Per-column y of the painted front lip (floor edge) of the stage, measured on the plate and smoothed."""
    a = ndi.gaussian_filter(np.asarray(Image.open(CELL / BGFILE[var]).convert("L")).astype(np.float32), 1.5)
    ys = []
    for x in range(1920):
        g = np.diff(a[925:972, x]); ys.append(925 + int(np.argmin(g)))
    return ndi.gaussian_filter1d(ndi.median_filter(np.array(ys, np.float32), 41), 12)

def floor_y(x, var, cover=7):
    """Baseline for a character at column x so that `cover` px of the soles sit behind the front lip occluder."""
    return float(lip_edge(var)[int(x)]) - LIP_LIFT + cover

def floor_lip(var, x0=330, x1=1590):
    """Raised stage-lip occluder: the plate's own front riser band, lifted LIP_LIFT px, so it covers soles/lower legs in the middle of the stage.
    Opaque, fades in/out horizontally into the side ledges."""
    key = ("lip", var)
    if key in _fg: return _fg[key]
    bg = np.asarray(Image.open(CELL / BGFILE[var]).convert("RGBA")); ye = lip_edge(var); H, W = bg.shape[:2]
    out = np.zeros((H, W, 4), np.uint8); depth = 22
    for x in range(x0, x1):
        top = int(round(ye[x])) - LIP_LIFT; bot = top + LIP_LIFT + depth
        for y in range(top, bot):
            out[y, x, :3] = bg[y + LIP_LIFT, x, :3]
            out[y, x, 3] = int(255*max(0.0, min(1.0, (y - top + 1)/1.5, (bot - y)/8.0)))
    im = Image.fromarray(out, "RGBA"); al = np.asarray(im.getchannel("A")).astype(np.float32)
    ex = np.zeros(W, np.float32); ramp = 40; ex[x0:x1] = 1; ex[x0:x0+ramp] = np.linspace(0, 1, ramp); ex[x1-ramp:x1] = np.linspace(1, 0, ramp)
    im.putalpha(Image.fromarray((al*ex[None, :]).astype(np.uint8))); _fg[key] = im; return im

def _spline(pts, n=12):
    """Closed Catmull-Rom through `pts`."""
    out = []; m = len(pts)
    for i in range(m):
        p0, p1, p2, p3 = (np.array(pts[(i+j-1) % m], float) for j in range(4))
        for t in np.linspace(0, 1, n, endpoint=False):
            out.append(0.5*(2*p1 + (p2-p0)*t + (2*p0-5*p1+4*p2-p3)*t*t + (3*p1-p0-3*p2+p3)*t**3))
    return out
def _mask(size, pts, k=4):
    m = Image.new("L", (size[0]*k, size[1]*k), 0); ImageDraw.Draw(m).polygon([(x*k, y*k) for x, y in _spline(pts)], fill=255)
    return np.asarray(m.resize(size, Image.Resampling.LANCZOS)).astype(np.float32)/255.0

# traced on bg.png: the two coral fingers and lower stub that the matte chopped on the straight line x=341
CORAL_TIPS = [[(322, 826), (334, 806), (346, 783), (363, 772), (371, 781), (370, 795), (359, 807), (340, 823), (322, 834)],
              [(322, 876), (338, 865), (350, 848), (364, 835), (375, 840), (376, 855), (366, 868), (348, 874), (322, 892)],
              [(320, 896), (330, 895), (340, 897), (341.5, 905), (336, 915), (320, 920)]]
# wall seen through the vine loop (matte edge there was stair-stepped)
VINE_GAP = [(1759, 828), (1773, 818), (1784, 808), (1791, 801), (1794, 815), (1796, 840), (1795, 864), (1780, 882), (1765, 895),
            (1750, 909), (1735, 894), (1722, 880), (1721, 870), (1732, 862), (1748, 846)]

def organic_frame(var):
    """Frame matte, anti-aliased along its own painted contour (no straight re-cuts)."""
    src = Image.open(CELL / f"occ_fg_frame_{var}.png").convert("RGBA"); bg = Image.open(CELL / BGFILE[var]).convert("RGB")
    al = np.asarray(_opaque(src).getchannel("A")).astype(np.float32)/255.0
    al = np.clip((ndi.gaussian_filter(al, 2.0) - 0.5)*3.0 + 0.5, 0, 1)                     # removes stair steps, ~1px soft edge
    gap = _mask(src.size, VINE_GAP); near = ndi.binary_dilation(gap > 0.5, iterations=6)
    al = np.where(near, 1 - gap, al)
    for tip in CORAL_TIPS: al = np.maximum(al, _mask(src.size, tip))
    out = bg.convert("RGBA"); out.putalpha(Image.fromarray((al*255).astype(np.uint8))); return out

def foreground(c, var, lip=True):
    """The ONE foreground stack used by every on-set plate: floor lip (covers soles), opaque painted side ledges, opaque frame.
    (occ_mid_sides_*_clean.png now only holds three stray fragments, so it is no longer part of the stack.)"""
    if lip: c.alpha_composite(floor_lip(var))
    if ("ledge", var) not in _fg: _fg[("ledge", var)] = _opaque(ledge(var))
    c.alpha_composite(_fg[("ledge", var)])
    if ("frame", var) not in _fg: _fg[("frame", var)] = organic_frame(var)
    c.alpha_composite(_fg[("frame", var)])
