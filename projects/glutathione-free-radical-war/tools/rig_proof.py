#!/usr/bin/env python3
"""Reference implementation of assets/puppets/rigs.json (cutout-rig v1) used by the proof generators (venv python).
Round 2: plates are produced by tools/foundry_round2_proofs.py (this module is the library; run that script)."""
import json, math, pathlib
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage as ndi
P = pathlib.Path(__file__).resolve().parent.parent
A = P / "assets/puppets"
R = json.loads((A / "rigs.json").read_text())
_cache = {}
def img(rel):
    if rel not in _cache: _cache[rel] = Image.open(A / rel).convert("RGBA")
    return _cache[rel]

import composite as cp
from composite import set_mode, plate, grade, foreground, shadow, contact_shadow, ground_shadows, sole_centre, review_rim, stage

def place(canvas, part, pivot, dest, deg=0.0, scale=1.0, flip=False):
    """Draw `part` so its `pivot` lands on `dest` (canvas px), rotated clockwise by deg."""
    if flip: part = part.transpose(Image.FLIP_LEFT_RIGHT); pivot = (part.width - pivot[0], pivot[1])
    if scale != 1: part = part.resize((max(1, round(part.width*scale)), max(1, round(part.height*scale))), Image.Resampling.LANCZOS); pivot = (pivot[0]*scale, pivot[1]*scale)
    r = int(math.hypot(max(pivot[0], part.width-pivot[0]), max(pivot[1], part.height-pivot[1]))) + 4
    pad = Image.new("RGBA", (2*r, 2*r), (0, 0, 0, 0)); pad.paste(part, (round(r-pivot[0]), round(r-pivot[1])))
    if deg: pad = pad.rotate(-deg, resample=Image.Resampling.BICUBIC)
    canvas.alpha_composite(pad, (round(dest[0]-r), round(dest[1]-r)))

def contacts(sprite, band=9, gap=5, thresh=128):
    """Ground-contact runs of a sprite: columns whose lowest opaque pixel is within `band` px of the lowest row of the silhouette.
    Returns [(centre_x, half_width, bottom_y)] in sprite px. Measures the whole sole (not just the lowest toe pixel)."""
    a = np.asarray(sprite.getchannel("A")) >= thresh
    if not a.any(): return []
    H = a.shape[0]; ymax = np.nonzero(a.any(1))[0][-1]
    bot = np.where(a.any(0), H - 1 - np.argmax(a[::-1], 0), -1)
    cols = np.nonzero(bot >= ymax - band)[0]; runs = []; st = pv = None
    for c in cols:
        if st is None: st = pv = c
        elif c - pv <= gap: pv = c
        else: runs.append((st, pv)); st = pv = c
    if st is not None: runs.append((st, pv))
    return [((s_ + e_) / 2, (e_ - s_ + 1) / 2, ymax) for s_, e_ in runs]

def probe_contacts(draw_fn, size, band=9):
    probe = Image.new("RGBA", size, (0, 0, 0, 0)); draw_fn(probe); return contacts(probe, band), probe

def glut(canvas, x, floor, pose=None, scale=None, flip=False, head="determined", shadow_on=True, shadow_canvas=None, collect=None):
    out_canvas = canvas; sh_cv = shadow_canvas or canvas; canvas = Image.new("RGBA", out_canvas.size, (0, 0, 0, 0))
    g = R["glutathion"]; s = scale or g["scale_default"]; pose = pose or {}; f = -1 if flip else 1
    legs = []
    for key, sock in (("leg_far", "hip_l"), ("leg_near", "hip_r")):
        d = g[key]; sx, sy = g["torso"]["sockets"][sock]; ox, oy = g["torso"]["origin"]
        probe = Image.new("RGBA", (1200, 1200))
        place(probe, img(d["file"]), d["pivot"], (600 + f*(ox+sx)*s, 600 + (oy+sy)*s), f*pose.get(key, 0), s, flip)
        runs = contacts(probe, band=max(5, 9*s))
        if runs:
            cx, hw, yb = max(runs, key=lambda r_: (r_[2], r_[1]))   # widest/lowest run of this boot
            legs.append((cx - 600, hw, yb - 600))
    correction = -max(y for _, _, y in legs) if legs else 0
    ground = floor; floor += correction
    t = g["torso"]; ox, oy = t["origin"]; so = t["sockets"]
    W = lambda lx, ly: (x + f*(ox+lx)*s, floor + (oy+ly)*s)
    sk = lambda n: W(*so[n])
    if shadow_on:
        lowest = max(y for _, _, y in legs); sx0 = sole_centre([(dx, hw, dy) for dx, hw, dy in legs], 0)
        cp.ambient_shadow(sh_cv, x + sx0, ground, max(80*s, max(abs(dx - sx0) + hw for dx, hw, _ in legs) + 40*s), 9*s, 0.30)
        for dx, hw, dy in legs:
            h = max(0.0, lowest - dy); k = min(1.0, h / (70*s))
            contact_shadow(sh_cv, x + dx, ground - 1*s, hw + (8 + 16*k)*s, s, 150*(1 - 0.65*k))
    ar = {k: g[k] for k in ("arm_far", "arm_near")}
    def limb(key, sock, deg):
        d = g[key]; place(canvas, img(d["file"]), d["pivot"], sk(sock), f*deg, s, flip)
    def arm_part(cv, key, sock, deg, rel=None):
        d = ar[key]; k = d.get("px_scale", 1)
        place(cv, img(rel or d["file"]), (d["pivot"][0]*k, d["pivot"][1]*k), sk(sock), f*deg, s/k, flip)
    def layer(): return Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    place(canvas, img(g["cape"]["file"]), g["cape"]["pivot"], sk("cape"), f*pose.get("cape", 0), s, flip)
    limb("leg_far", "hip_l", pose.get("leg_far", 0)); limb("leg_near", "hip_r", pose.get("leg_near", 0))
    far, near = pose.get("arm_far", 0), pose.get("arm_near", 0)
    bl = g["arm_near"]["boot_lift"]; near = min(near, -bl["per_deg"]*max(0, -pose.get("leg_near", 0) - bl["from_deg"]))   # raise the shield off an outward boot
    arm_part(canvas, "arm_far", "shoulder_l", far); arm_part(canvas, "arm_near", "shoulder_r", near)   # both shoulder tabs tuck under the torso
    tp = img(t["file"]); tw = tp.resize((round(tp.width*s), round(tp.height*s)), Image.Resampling.LANCZOS)
    if flip: tw = tw.transpose(Image.FLIP_LEFT_RIGHT)
    tl = W(0, 0); canvas.alpha_composite(tw, (round(tl[0] - (tw.width if flip else 0)), round(tl[1])))
    em = img(g["emblem"]["file"]); place(canvas, em, (em.width/2, em.height/2), sk("emblem"), 0, s, flip)
    h = g["head"]; head_l = layer(); place(head_l, img(h["files"][head]), h["pivot"], sk("neck"), f*pose.get("head_rot", 0), s, flip); canvas.alpha_composite(head_l)
    d = ar["arm_near"]; a = math.radians(near); hx, hy = d["hand"][0]-d["pivot"][0], d["hand"][1]-d["pivot"][1]
    sp = sk("shoulder_r"); hand = (sp[0] + f*(hx*math.cos(a)-hy*math.sin(a))*s, sp[1] + (hx*math.sin(a)+hy*math.cos(a))*s)
    sh = g["shield"]; gx, gy = sh["grip_offset"]
    shield_l = layer(); place(shield_l, img(sh["file"]), sh["pivot"], (hand[0] + f*gx*s, hand[1] + gy*s), f*(near*sh["follow"] + sh.get("tilt", 0)), sh["scale"]*s, flip)
    canvas.alpha_composite(shield_l)                                                                    # shield in front: covers fist and grip
    if collect is not None:
        boots = layer(); tmp = [("leg_far", "hip_l"), ("leg_near", "hip_r")]
        for key, sock in tmp:
            dd = g[key]; place(boots, img(dd["file"]), dd["pivot"], sk(sock), f*pose.get(key, 0), s, flip)
        ba = np.asarray(boots).copy(); ys = np.nonzero(ba[..., 3].any(1))[0]; ba[:int(ys.max() - 75*s), :, 3] = 0    # boot = lowest 75 unit px
        collect.update(head=np.asarray(head_l)[..., 3] > 128, shield=np.asarray(shield_l)[..., 3] > 128, boots=ba[..., 3] > 128)
    out_canvas.alpha_composite(review_rim(canvas))

# ---- Te Bao: body + face composited at 3x (true 2x+ output) with a cleaned face matte
HQ = 3
def clean_face(im, up=HQ):
    """Strokes only: supersampled, edge colour from the stroke core, smooth AA alpha (no fringe)."""
    a = np.asarray(im).astype(np.float32) / 255.0; pm = a.copy(); pm[..., :3] *= pm[..., 3:]
    size = (im.width*up*2, im.height*up*2)
    ch = [np.asarray(Image.fromarray(pm[..., c], "F").resize(size, Image.LANCZOS)) for c in range(4)]
    al = np.clip(ch[3], 0, 1); rgb = np.stack(ch[:3], -1) / np.maximum(al[..., None], 1e-3)
    solid0 = al > 0.55; d0 = ndi.distance_transform_edt(solid0); solid = d0 > 7; core = d0 > 11     # drop the pale rim of the painted stroke
    _, (iy, ix) = ndi.distance_transform_edt(~core, return_indices=True)
    rgb = np.where(core[..., None], rgb, rgb[iy, ix]).clip(0, 1)
    solid = ndi.binary_closing(solid, iterations=2); f = ndi.gaussian_filter(solid.astype(np.float32), 2.2); a2 = np.clip((f - 0.3) / 0.4, 0, 1); a2 = a2*a2*(3-2*a2)
    out = np.concatenate([rgb, a2[..., None]], -1)
    out = Image.fromarray((out*255 + 0.5).astype(np.uint8), "RGBA")
    return out.resize((im.width*up, im.height*up), Image.Resampling.BOX)
_face = {}
PAD = 260                                                   # unit px of margin around the armless body so raised arms fit
DEFAULT_ARMS = ("hang_l", "hang_r")
def tebao_sprite(expr="calm", body="front", arms=None, arm_deg=(0, 0)):
    """Body+face(+arm parts) composite at HQ x source res. Returns (image, bbox, eye_mid_in_sprite, body_axis_x)."""
    if body == "front": arms = arms or DEFAULT_ARMS
    else: arms = None                                       # the 3/4 body keeps its painted arms
    key = (expr, body, arms, arm_deg)
    if key in _face: return _face[key]
    r = R["te_bao"]
    al = json.loads((A / "te_bao/_align.json").read_text()); pl = json.loads((A / "te_bao/_expr_placement.json").read_text())
    key2 = "body_front" if body == "front" else "body_3q"
    b = img(r["bodies"]["front_noarms" if arms else "three_quarter"])
    p = pl[key2]; eyes = al[key2]
    bm = ((eyes[0][0]+eyes[1][0])/2, (eyes[0][1]+eyes[1][1])/2); dm = p["disc_eye_mid"]; es = p["scale"]
    pad = PAD*HQ if arms else 0
    comp = Image.new("RGBA", (b.width*HQ + 2*pad, b.height*HQ + 2*pad), (0, 0, 0, 0))
    if arms:
        ar = r["arms"]; k = ar["px_scale"]
        for name, sock, deg in zip(arms, (ar["sockets_l"], ar["sockets_r"]), arm_deg):
            d = ar["parts"][name]
            place(comp, img(d["file"]), (d["pivot"][0]*k, d["pivot"][1]*k), (pad + (sock[0] + d.get("socket_dx", 0))*HQ, pad + sock[1]*HQ), deg, HQ/k)
    comp.alpha_composite(b.resize((b.width*HQ, b.height*HQ), Image.Resampling.LANCZOS), (pad, pad))
    rel = r["expressions"][expr]
    if rel.endswith("_hq.png"):
        meta = json.loads((A / "te_bao/_expr_stressed_hq.json").read_text()); e = img(rel)
        e2 = e.resize((round(e.width*es), round(e.height*es)), Image.Resampling.LANCZOS)
        comp.alpha_composite(e2, (round(pad + bm[0]*HQ - meta["eye_mid"][0]*es), round(pad + bm[1]*HQ - meta["eye_mid"][1]*es)))
    else:
        off = al[f"expr_{expr}"]["disc_offset"]; e = clean_face(img(rel))        # already HQ x source
        e2 = e.resize((round(e.width*es), round(e.height*es)), Image.Resampling.LANCZOS)
        comp.alpha_composite(e2, (round(pad + (bm[0]-(dm[0]-off[0])*es)*HQ), round(pad + (bm[1]-(dm[1]-off[1])*es)*HQ)))
    bb = comp.getbbox(); axis = pad + b.width*HQ/2 if arms else (bb[0]+bb[2])/2
    _face[key] = (comp, bb, (pad + bm[0]*HQ, pad + bm[1]*HQ), axis); return _face[key]

def tebao(canvas, x, floor, expr="calm", body="front", scale=None, bob=0.0, tilt=0.0, squash=1.0, shadow_on=True, shadow_canvas=None, arms=None, arm_deg=(0, 0)):
    sh_cv = shadow_canvas or canvas; r = R["te_bao"]; s = scale or r["scale_default"]
    comp, bb, _bm, axis = tebao_sprite(expr, body, arms, arm_deg); w0, h0 = comp.size
    pivot = (axis, bb[3]); sc = s / HQ
    if squash != 1.0:
        comp = comp.resize((round(w0/squash**0.5), round(h0*squash)), Image.Resampling.LANCZOS)
        pivot = (pivot[0]/squash**0.5, pivot[1]*squash)
    if bob <= 0 and tilt:                                   # planted: lean the body, never lift a foot
        t = math.tan(math.radians(tilt)); m = int(abs(t)*comp.height) + 4
        wide = Image.new("RGBA", (comp.width + 2*m, comp.height)); wide.paste(comp, (m, 0)); px, py = pivot[0] + m, pivot[1]
        comp = wide.transform(wide.size, Image.Transform.AFFINE, (1, t, -t*py, 0, 1, 0), resample=Image.Resampling.BICUBIC)
        pivot, tilt = (px, py), 0.0
    draw = lambda cv: place(cv, comp, pivot, (x, floor - bob*s), tilt, sc, False)
    if shadow_on:
        runs, _ = probe_contacts(draw, canvas.size, band=9*s)
        k = min(1.0, max(0, bob)*s/(70*s))                                    # airborne: ambient shadow shrinks and fades
        cp.ambient_shadow(sh_cv, x, floor + 1, 140*s*(1 - 0.2*k), 11*s, 0.30*(1 - 0.4*k))
        if bob <= 0:
            for cx_, hw, _ in runs: cp._ell(sh_cv, cx_, floor + 2*s, hw + 22*s, 9*s, (30, 8, 18, 120), 5*s)
        ground_shadows(sh_cv, runs, floor, s, 150, lift=[max(0, bob*s)]*len(runs) if bob > 0 else None)
    lay = Image.new("RGBA", canvas.size, (0, 0, 0, 0)); draw(lay); canvas.alpha_composite(review_rim(lay))

def _state(v): return v if isinstance(v, str) else ("closed" if v else "open")
def goc_arm_hand(x, yc, s, deg, state):
    """Canvas position of the grip point for the claw rotated `deg` (clockwise) about the shoulder (rigs.json goc_tu_do.arm)."""
    a = R["goc_tu_do"]["arm"]; st = a["states"][_state(state)]; pv, hp = st["pivot"], st["hand"]; sh = a["shoulder_offset"]
    px, py = x + sh[0]*s, yc + sh[1]*s; dx, dy = (hp[0]-pv[0])*s, (hp[1]-pv[1])*s; r_ = math.radians(deg)
    return (px + dx*math.cos(r_) - dy*math.sin(r_), py + dx*math.sin(r_) + dy*math.cos(r_))
def goc_arm_place(canvas, x, yc, s, deg, state, hand_only=False):
    a = R["goc_tu_do"]["arm"]; st = a["states"][_state(state)]; k = a["px_scale"]; sh = a["shoulder_offset"]
    place(canvas, img(st["hand_file" if hand_only else "file"]), (st["pivot"][0]*k, st["pivot"][1]*k), (x + sh[0]*s, yc + sh[1]*s), deg, s/k)

def goc_left_arm(canvas, x, yc, s, deg=38, hand_only=False):
    a = R["goc_tu_do"]["arm"]; st = a["states"]["hang"]; k = a["px_scale"]; sh = a["shoulder_offset"]
    place(canvas, img(st["hand_file" if hand_only else "file"]), (st["pivot"][0]*k, st["pivot"][1]*k), (x - sh[0]*s, yc + sh[1]*s), deg, s/k, True)

def fuse(canvas, pose, x, yc, s, swing, style=None):
    """Dangling electron whose fuse is tied round the upper-left spike (rigs.json goc_tu_do.spark).
    style (e.g. cp.FUSE_BOLD) draws string and knot thick, outlined and glowing; None keeps the plain string."""
    r = R["goc_tu_do"]; sk = r["spark"]; bb = img(r["poses"][pose]).getbbox(); ax, ay = (sk["anchor_bold"] if style else sk["anchor"])[pose]     # bold knot is wider than a spike tip: tie it further down
    px, py = x + (ax - (bb[0]+bb[2])/2)*s, yc + (ay - (bb[1]+bb[3])/2)*s
    place(canvas, img(sk["files"][0]), sk["string_top"], (px, py), sk["rest_deg"] + swing, s*0.8)
    k = 4; knot = Image.new("RGBA", (40*k, 40*k)); d = ImageDraw.Draw(knot); w = max(1.6, 4*s)
    for o in (-2.5, 3.5):                                    # two turns of string across the spike
        a, b = (20 - 9*s + o*s, 20 + 9*s + o*s), (20 + 9*s + o*s, 20 - 9*s + o*s)
        d.line((a[0]*k, a[1]*k, b[0]*k, b[1]*k), fill=(150, 118, 84, 255), width=round(w*k))
    knot = knot.resize((40, 40), Image.Resampling.LANCZOS)
    if style is None:
        canvas.alpha_composite(knot, (round(px) - 20, round(py) - 20)); return
    part = img(sk["files"][0]); cut = 126                     # spark_a rows above `cut` are string only; below is the electron
    string = part.copy(); string.paste((0, 0, 0, 0), (0, cut + 8, part.width, part.height))
    spark = part.copy(); spark.paste((0, 0, 0, 0), (0, 0, part.width, cut))
    line = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    place(line, string, sk["string_top"], (px, py), sk["rest_deg"] + swing, s*0.8)
    line.alpha_composite(knot, (round(px) - 20, round(py) - 20))
    rr = style["knot"]*k; dot = Image.new("RGBA", (40*k, 40*k)); ImageDraw.Draw(dot).ellipse((20*k-rr, 20*k-rr, 20*k+rr, 20*k+rr), fill=(255, 255, 255, 255))
    line.alpha_composite(dot.resize((40, 40), Image.Resampling.LANCZOS), (round(px) - 20, round(py) - 20))
    canvas.alpha_composite(cp.outline_glow(line, style))
    place(canvas, spark, sk["string_top"], (px, py), sk["rest_deg"] + swing, s*0.8)   # electron stays on top of its string

def goc(canvas, x, floor, pose="plain", scale=None, hover=90, t=0.0, spark=False, arm=None, shadow_canvas=None, spark_swing=28, fuse_style=None):
    """arm=(deg, state) with state open|closed|empty|hang: arm behind the body, hand re-drawn in front (pose must be arm-less, e.g. plain)."""
    out_canvas = canvas; sh_cv = shadow_canvas or canvas; canvas = Image.new("RGBA", out_canvas.size, (0, 0, 0, 0))
    r = R["goc_tu_do"]; s = scale or r["scale_default"]; im_ = img(r["poses"][pose]); bb = im_.getbbox()
    yb = floor - hover*s - 8*math.sin(t)*s
    hgt = (hover + 8*math.sin(t))*s / max(s, 1e-6) / 90.0
    cp.ambient_shadow(sh_cv, x, floor, 155*s*(1 - 0.18*min(hgt, 1.3)), 11*s*(1 - 0.18*min(hgt, 1.3)), 0.40*(1 - 0.4*min(hgt, 1.3)))
    if hover > 0:                                                  # hovering body: tight core reads the height
        cp.contact_shadow(sh_cv, x, floor, 85*s*(1 - 0.1*min(hgt, 1.3)), 1.6*s, 150*(1 - 0.3*min(hgt, 1.3)))
    yc = yb - (bb[3]-bb[1])*s/2
    if arm is not None:
        hp = goc_arm_hand(x, yc, s, arm[0], arm[1]); gap = max(0.0, floor - hp[1])
        if gap < 260*s: cp.ambient_shadow(sh_cv, hp[0], floor, 40*s, 6*s, 0.38*(1 - gap/(260*s)))     # claw shadow on the floor plane
        goc_arm_place(canvas, x, yc, s, arm[0], arm[1])
        goc_left_arm(canvas, x, yc, s)
    if hover == 0:
        body_draw = lambda cv: place(cv, im_, ((bb[0]+bb[2])/2, (bb[1]+bb[3])/2), (x, yc), 0, s, False)
        runs, _ = probe_contacts(body_draw, canvas.size, band=11*s)
        ground_shadows(sh_cv, runs, floor, s, 170)
    place(canvas, im_, ((bb[0]+bb[2])/2, (bb[1]+bb[3])/2), (x, yc), 0, s, False)
    if spark and pose != "defeated": fuse(canvas, pose, x, yc, s, spark_swing*math.sin(t), fuse_style)
    if arm is not None:
        goc_arm_place(canvas, x, yc, s, arm[0], arm[1], hand_only=True)
        goc_left_arm(canvas, x, yc, s, hand_only=True)
    out_canvas.alpha_composite(review_rim(canvas, lift=1.18))

def chorus(canvas, x, floor, kind="stand", scale=None, haze=None, shadow_canvas=None, rim=None, var=None):
    """Chorus on a floor baseline. haze=(r,g,b) -> receded (background) version: darker, hazed to the set, warm rim."""
    sh_cv = shadow_canvas or canvas; r = R["chorus"]; s = scale or r["scale_default"]
    im_ = cp.receded(img(r["sprites"][kind]), haze, dark=0.66, mix=0.08, rim_k=0.0, key=kind) if haze else img(r["sprites"][kind]); bb = im_.getbbox()
    draw = lambda cv: place(cv, im_, ((bb[0]+bb[2])/2, bb[3]), (x, floor), 0, s, False)
    runs, _ = probe_contacts(draw, canvas.size, band=9*s)
    cp.ambient_shadow(sh_cv, sole_centre(runs, x), floor + 1, (110 if var else 70)*s, (13 if var else 8)*s, 0.55 if var else 0.40)
    ground_shadows(sh_cv, runs, floor, s, 220 if var else 175)
    lay = Image.new("RGBA", canvas.size, (0, 0, 0, 0)); draw(lay)
    if var:                                                 # on set: graded, navy paper outline so it reads against the wall
        canvas.alpha_composite(cp.outline_layer(lay, (20, 28, 58), 4)); canvas.alpha_composite(grade(lay, var, 0.25))
    else: canvas.alpha_composite(review_rim(lay))
