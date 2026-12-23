#!/usr/bin/env python3
"""Foundry gate-2 proof plates, round 3 (venv python, run from tools/). Needs tools/round2_assets.py to have run once.
Writes qa/foundry/rig_*.png and crop2x_* plates listed in qa/foundry/BATCHES.md. No grading or verdict is produced here."""
import math, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))   # works under python -I
import numpy as np
from scipy import ndimage as ndi
from PIL import Image, ImageDraw
import rig_proof as rp
from rig_proof import P, R, img, place, goc, glut, tebao, chorus, goc_arm_hand, set_mode
import composite as cp
from composite import foreground, grade, plate, stage, floor_y

out = P / "qa/foundry"; out.mkdir(parents=True, exist_ok=True)
BG = {"light": ((245, 240, 228, 255), (90, 30, 30, 255)), "dark": (cp.PLATE["dark"][0], (255, 215, 100, 255))}
FLOORCOL = {k: v[1] for k, v in cp.PLATE.items()}
GREEN = (120, 200, 120, 255)

def sheet_for(bgn, w, h):
    return Image.new("RGBA", (w, h), BG[bgn][0])
def floor_band(c, x0, x1, fl, bgn):
    ImageDraw.Draw(c).rectangle((x0, fl, x1, fl + 80), fill=FLOORCOL[bgn])
def save(c, name): c.convert("RGB").save(out / name)

# ---------------------------------------------------------------- Glutathion
# round 4: ranges from rigs.json (arm_far -10..100, arm_near -95..0); the shield is drawn over the near fist and covers it
EXTREME = {"arm_far": 100, "arm_near": -95, "leg_far": 32, "leg_near": -32, "head_rot": 12, "cape": 10}
CHEER = {"arm_far": 92, "arm_near": -75, "head_rot": 6, "cape": -8}
POSES = [("rest", {}, "determined"), ("walk A", {"leg_far": -24, "leg_near": 24, "arm_far": -10, "arm_near": 0, "cape": 5}, "determined"),
         ("walk B", {"leg_far": 24, "leg_near": -24, "arm_far": 30, "arm_near": -25, "cape": -5}, "determined"),
         ("cheer", CHEER, "triumphant"),
         ("shield up (arm_near -48)", {"arm_near": -48, "arm_far": 8, "leg_far": -8, "leg_near": 10, "head_rot": -6}, "determined"),
         ("strained", {"arm_near": 0, "arm_far": 14, "head_rot": 10, "cape": 9, "leg_far": -12, "leg_near": 12}, "strained"),
         ("extreme limit (far 100, near -95)", EXTREME, "triumphant")]
def glut_poses():
    for bgn in BG:
        set_mode(bgn); cw, ch = 800, 640; fl = ch - 60
        sheet = sheet_for(bgn, cw*len(POSES), ch); floor_band(sheet, 0, sheet.width, fl, bgn); d = ImageDraw.Draw(sheet)
        for i, (n, ps, hd) in enumerate(POSES):
            glut(sheet, i*cw + 350, fl, ps, scale=0.8, head=hd)
            d.line((i*cw, fl, (i+1)*cw, fl), fill=GREEN); d.text((i*cw+10, 10), n, fill=BG[bgn][1])
        save(sheet, f"rig_glutathion_poses_{bgn}.png")

def shield_motion():
    set_mode("light"); angles = [-95, -75, -55, -35, -18, 0]
    for flip in (False, True):
        sheet = Image.new("RGBA", (len(angles)*540, 2*520), BG["light"][0]); d = ImageDraw.Draw(sheet)
        for row in range(2):
            fl = row*520 + 480; floor_band(sheet, 0, sheet.width, fl, "light")
            shield = rp.img(R["glutathion"]["shield"]["file"]); orig = rp.place
            def place_(canvas, part, *a, _row=row, **k):
                if _row == 1 and part is shield:
                    part = part.copy(); part.putalpha(part.getchannel("A").point(lambda v: round(v*.35)))
                return orig(canvas, part, *a, **k)
            rp.place = place_
            for i, ang in enumerate(angles):
                glut(sheet, i*540 + (330 if flip else 210), fl, {"arm_near": ang}, scale=.6, flip=flip)
                d.text((i*540+10, row*520+10), f"{ang} degrees " + ("X-ray" if row else "normal"), fill=(40, 20, 20, 255))
            rp.place = orig
        d.text((10, 1030), "Usable arm_near range -95..0 (rigs.json); tools/check_shield.py checks hidden fist and helmet/boot overlap over this range.", fill=(40, 20, 20, 255))
        save(sheet, "rig_shield_motion_flipped.png" if flip else "rig_shield_motion.png")

def glut_crops():
    for nm, ps, hd in (("extreme", EXTREME, "triumphant"), ("cheer", CHEER, "triumphant"), ("rest", {}, "determined")):
        for bgn in BG:
            set_mode(bgn); c = plate(960, 800, bgn, 720); glut(c, 420, 720, ps, scale=1.0, head=hd); save(c, f"crop2x_rig_glut_{nm}_{bgn}.png")
    for bgn in BG:
        set_mode(bgn); c = plate(900, 760, bgn, 700); tebao(c, 450, 700, "calm", "front", scale=1.0); save(c, f"crop2x_rig_tebao_shoulders_{bgn}.png")

# ---------------------------------------------------------------- Goc Tu Do
def disc_centre(rel):
    a = np.asarray(img(rel)).astype(int); m = (a[..., 3] > 200) & (a[..., 0] > 220) & (a[..., 1] > 150) & (a[..., 2] < 140)
    ys, xs = np.nonzero(m); return (xs.mean(), ys.mean())
def electron(canvas, x, y, s, deg=0.0):
    place(canvas, img("goc_tu_do/spark_b.png"), disc_centre("goc_tu_do/spark_b.png"), (x, y), deg, s)

CLAW_PARTS = ("open", "closed", "empty", "hang")
def snatch(bgn):
    set_mode(bgn); col, ink = BG[bgn]; s = 0.8; cw, ch, floor, cols = 900, 600, 560, 3; hov = 45
    bb = img(R["goc_tu_do"]["poses"]["plain"]).getbbox(); half = (bb[3]-bb[1])*s/2
    # label, state, claw deg, target free?, bob phase, body dx (recoil), extra hover (lift)
    frames = [("1 idle: relaxed hanging claw", "hang", -34, True, -1.2, 0, 0), ("2 wind-up: body leans back, claw low, clear of the electron", "open", 30, True, -0.6, -110, 0),
              ("3 reach: open claw on the electron", "open", 4, True, 0.0, 0, 0), ("4 SNATCH: fist closed on the electron", "closed", 4, False, 0.0, 0, 0),
              ("5 pull back: body recoils + lifts, fist raised", "closed", -36, False, 1.0, -80, 30)]
    sheet = sheet_for(bgn, cw*cols, ch*2); d = ImageDraw.Draw(sheet)
    for i, (lab, state, deg, free, t, dx, lift) in enumerate(frames):
        ox, oy = (i % cols)*cw, (i // cols)*ch; x0 = ox + 420; x = x0 + dx; fl = oy + floor; hv = hov + lift
        floor_band(sheet, ox, ox+cw, fl, bgn); d.text((ox+10, oy+10), lab, fill=ink); d.line((ox, fl, ox+cw, fl), fill=GREEN)
        yc = fl - hv*s - 8*math.sin(t)*s - half
        target = goc_arm_hand(x0, fl - hov*s - half, s, 4, "closed")          # where the fist will hold it (frame 3/4 geometry)
        goc(sheet, x, fl, "plain", scale=s, hover=hv, t=t, spark=True, arm=(deg, state))
        if free: electron(sheet, target[0], target[1], s*0.95, 0)
        grip = goc_arm_hand(x, yc, s, deg, state)
        if free: print("  snatch", i+1, "grip-to-electron px:", round(math.dist(grip, target), 1))
        print("  snatch", i+1, "grip height above floor:", round(fl - grip[1], 1))
    ox, oy = 2*cw, ch; d.text((ox+10, oy+10), "6 claw parts: open | fist + electron | empty fist | hanging", fill=ink)
    a = R["goc_tu_do"]["arm"]
    for j, st in enumerate(CLAW_PARTS):
        im_ = img(a["states"][st]["file"]); k = 0.52
        cp_ = cp.review_rim(im_.resize((round(im_.width*k), round(im_.height*k)), Image.Resampling.LANCZOS), lift=1.18)
        sheet.alpha_composite(cp_, (ox + 40 + (j % 2)*350, oy + 40 + (j//2)*240 + (0 if j < 2 else 10)))
    save(sheet, f"rig_goc_snatch_{bgn}.png")

def floor_plate(bgn):
    set_mode(bgn); col, ink = BG[bgn]; s = 0.5; cw, ch, floor = 560, 620, 560
    cases = [("scheming, hover 90, bob top", "scheming", 90, 1.57, True), ("scheming, hover 90, bob bottom", "scheming", 90, -1.57, True),
             ("attack lunge, hover 30", "attack", 30, 0.0, True), ("defeated, hover 0 (on floor)", "defeated", 0, 0.0, False),
             ("hands together, hover 0 (landed)", "hands_together", 0, 0.0, False)]
    sheet = sheet_for(bgn, cw*len(cases), ch); floor_band(sheet, 0, sheet.width, floor, bgn); d = ImageDraw.Draw(sheet)
    for i, (lab, pose, hov, t, sp) in enumerate(cases):
        x = i*cw + cw//2; d.text((i*cw+10, 10), lab, fill=ink); d.line((i*cw, floor, (i+1)*cw, floor), fill=GREEN)
        goc(sheet, x, floor, pose, scale=s, hover=hov, t=t, spark=sp)
        if hov:
            yb = floor - hov*s - 8*math.sin(t)*s
            d.line((i*cw+40, floor, i*cw+40, yb), fill=ink, width=2); d.text((i*cw+46, (floor+yb)/2-5), f"{round((floor-yb)/s)} px", fill=ink)
    save(sheet, f"rig_goc_floor_{bgn}.png")

def swing(bgn):
    """The electron is held in the fist, so it follows the hand; the dangling spark swings +/-28 degrees."""
    set_mode(bgn); col, ink = BG[bgn]; s = 0.55; cw, fl = 600, 640; c = sheet_for(bgn, cw*5, 700); floor_band(c, 0, cw*5, fl, bgn); d = ImageDraw.Draw(c)
    degs = (26, 8, -10, -28, -46); bb = img(R["goc_tu_do"]["poses"]["plain"]).getbbox()
    for i, (t, deg) in enumerate(zip((-1.5, -0.7, 0, 0.7, 1.5), degs)):
        x = 300 + i*cw; goc(c, x, fl, "plain", scale=s, hover=70, t=t, spark=True, arm=(deg, "closed"))
        yc = fl - 70*s - 8*math.sin(t)*s - (bb[3]-bb[1])*s/2
        for dg in degs:                                                       # arc of grip positions; current one filled
            hx, hy = goc_arm_hand(x, yc, s, dg, "closed"); d.ellipse((hx-4, hy-4, hx+4, hy+4), outline=ink, fill=ink if dg == deg else None)
        d.text((i*cw+10, 10), f"frame {i+1}: arm {deg:+} deg (dots = grip path)", fill=ink)
    save(c, f"rig_goc_swing_{bgn}.png")

def reach(bgn):
    """Claw state/angle study. 3x2 grid, wide margins so no hand touches a cell edge."""
    set_mode(bgn); col, ink = BG[bgn]; cw, ch, fl, s = 880, 700, 640, 0.75
    c = sheet_for(bgn, cw*3, ch*2); d = ImageDraw.Draw(c)
    for i, (st, ang) in enumerate((("hang", -30), ("open", 25), ("open", 4), ("open", -25), ("open", -48), ("empty", -12))):
        ox, oy = (i % 3)*cw, (i // 3)*ch; x = ox + 340; f_ = oy + fl
        floor_band(c, ox, ox+cw, f_, bgn); d.line((ox, f_, ox+cw, f_), fill=GREEN); d.text((ox+14, oy+14), f"{st} claw, arm {ang:+} degrees", fill=ink)
        goc(c, x, f_, "plain", scale=s, hover=60, spark=True, arm=(ang, st))
    save(c, f"rig_goc_reach_{bgn}.png")

# ---------------------------------------------------------------- Te Bao
OTHERS = [("calm", "front", 0, 0, 1.0, ("hang_l", "hang_r"), (0, 0)), ("stressed", "front", 0, 7, 0.90, ("hang_l", "hang_r"), (-22, 22)),
          ("relieved", "front", 30, -5, 1.07, ("raised_l", "raised_r"), (0, 0)), ("calm", "front", 0, 4, 1.02, ("side_l", "side_r"), (0, 0)),
          ("relieved", "front", 14, -8, 1.03, ("hang_l", "raised_r"), (0, -10)), ("calm", "three_quarter", 10, 4, 1.03, None, (0, 0))]
ARMLABEL = ("hanging", "flat (hanging rotated in)", "raised (airborne hop)", "side", "one up, one down (hop)", "3/4 body (painted arms)")
def others(bgn):
    set_mode(bgn); sheet = sheet_for(bgn, 2880, 1500); d = ImageDraw.Draw(sheet)
    for fl in (520, 1000, 1420): floor_band(sheet, 0, 2880, fl, bgn)
    for i, (ex, body, bob, tilt, sq, arms, ad) in enumerate(OTHERS):
        tebao(sheet, 240+i*480, 520, ex, body, scale=0.55, bob=bob, tilt=tilt, squash=sq, arms=arms, arm_deg=ad); d.text((i*480+10, 10), ARMLABEL[i], fill=BG[bgn][1])
    for i, p in enumerate(R["goc_tu_do"]["poses"]): goc(sheet, 250+i*470, 1000, p, scale=0.5, hover=0 if p == "defeated" else 30, spark=p != "defeated")
    for i, k in enumerate(R["chorus"]["sprites"]): chorus(sheet, 250+i*470, 1420, k, scale=0.45)
    save(sheet, f"rig_others_{bgn}.png")

def expression_plates():
    set_mode("light"); c = Image.new("RGBA", (2550, 700), BG["light"][0]); floor_band(c, 0, 2550, 650, "light")
    for i, ex in enumerate(("calm", "stressed", "relieved")): tebao(c, 425+i*850, 650, ex, "front", scale=1.0)
    save(c, "te_bao_expression_composite.png")
    # stressed face composited ON the pink body at 2x output scale (body native 670px -> 1340px; face strokes supersampled 6x)
    s = 2.0; comp, bb, bm, px = rp.tebao_sprite("stressed", "front")
    for bgn in BG:
        set_mode(bgn); fl = 1500; c = plate(1500, 1560, bgn, fl); tebao(c, 750, fl, "stressed", "front", scale=s, shadow_on=False)
        ex = 750 + (bm[0]-px)*s/rp.HQ; ey = fl + (bm[1]-bb[3])*s/rp.HQ
        c.crop((int(ex-380), int(ey-250), int(ex+380), int(ey+250))).convert("RGB").save(out / f"crop2x_tebao_expr_stressed_{bgn}.png")

# ---------------------------------------------------------------- on set / occlusion
HAZE = {"calm": (205, 150, 140), "attack": (130, 60, 95), "restored": (235, 195, 140)}
CHORUS = ("stand", "cheer")                                # two members, placed in the measured gaps between the leads
CHORUS_S, CHORUS_Y = 0.30, 868
def set_bg(var): return Image.open(P / "assets/sets/cell" / cp.BGFILE[var]).convert("RGBA")
def hero(c, var, fn, halo=False, rim_k=1.0, cast=None):
    l = Image.new("RGBA", c.size, (0, 0, 0, 0)); fn(l)
    if cast is not None: cp.cast_shadow(c, l, cast, var)
    stage(c, l, var, rim_k, halo)
def chorus_slots(heroes, var, cs):
    """x per chorus member with the least overlap (chorus silhouette + outline vs. the leads and each other)."""
    used = np.zeros((1080, 1920), bool)
    for fn in heroes:
        l = Image.new("RGBA", (1920, 1080)); fn(l, Image.new("RGBA", (1920, 1080))); used |= np.asarray(l)[..., 3] > 60
    slots = []
    for kind in CHORUS:
        best = None
        for x in range(380, 1545, 10):
            l = Image.new("RGBA", (1920, 1080)); chorus(l, x, CHORUS_Y, kind, scale=cs, shadow_canvas=Image.new("RGBA", l.size))
            m = ndi.binary_dilation(np.asarray(l)[..., 3] > 60, iterations=8)
            score = ((m & used).sum()/m.sum(), min([abs(x - 960)] + [0]))
            if any(abs(x - o) < 200 for o in slots): continue
            if best is None or score < best[0]: best = (score, x, m)
        slots.append(best[1]); used |= best[2]; print(f"  {var} chorus {kind}: x={best[1]} overlap={best[0][0]:.3f}")
    return slots

def on_set(var, hero_pose, hero_head, tebao_kw, goc_pose, goc_hover, goc_spark):
    c = set_bg(var); set_mode("light")
    tx, gx, ox = (420, 935, 1575) if var == "attack" else (425, 965, 1555)
    cs = 0.27 if var == "attack" else CHORUS_S
    feet = lambda x: floor_y(x, var, -10)                      # stand just behind the lip edge so contact shadows are not covered by it
    tb = lambda l, sc: tebao(l, tx, feet(tx), shadow_canvas=sc, scale=0.56, **tebao_kw)
    gl = lambda l, sc: glut(l, gx, feet(gx), hero_pose, scale=0.64, head=hero_head, shadow_canvas=sc)
    rad = lambda l, sc: goc(l, ox, feet(ox), goc_pose, hover=goc_hover, spark=goc_spark, fuse_style=cp.FUSE_BOLD,
                              shadow_canvas=Image.new("RGBA", c.size) if goc_hover else sc)     # hovering: rig shadows dropped, one drawn below
    for cx, kind in zip(chorus_slots((tb, gl, rad), var, cs), CHORUS):           # upstage baseline, graded, outlined, soles shadowed
        chorus(c, cx, CHORUS_Y, kind, scale=cs, haze=HAZE[var], var=var)
    foreground(c, var)                                         # lip first here: the shadows fall across it
    hero(c, var, lambda l: tb(l, c), halo=True, rim_k=1.4, cast=feet(tx))
    hero(c, var, lambda l: gl(l, c), cast=feet(gx))
    if goc_hover:                                              # ONE soft shadow under the hovering villain, centred on the body
        col, rx, ry, blur = {"attack": ((6, 0, 12, 240), 116, 17, 8), "calm": ((45, 16, 22, 130), 108, 15, 9)}[var]
        cp._ell(c, ox, feet(ox) - 7, rx, ry, col, blur)
    else: cp.contact_shadow(c, ox, feet(ox), 72, 2.2, 170)     # landed: tight contact on the set floor
    hero(c, var, lambda l: rad(l, c), rim_k=1.2, cast=feet(ox) if goc_hover == 0 else None)
    foreground(c, var, lip=False); save(c, f"rig_on_set_{var}.png")            # ledges + frame stay in front of everyone
    if goc_hover:
        c.crop((ox - 240, 500, ox + 220, 960)).resize((920, 920), Image.Resampling.LANCZOS).convert("RGB").save(out / f"crop2x_on_set_villain_{var}.png")

def occlusion_cross():
    var = "calm"; set_mode("light"); c = set_bg(var); floor = 1022
    for x, ps in ((250, {"leg_far": -18, "leg_near": 18, "arm_far": -15, "arm_near": 15}), (480, {"leg_far": 18, "leg_near": -18, "arm_far": 15, "arm_near": -15}), (780, {"leg_far": -8, "leg_near": 10})):
        hero(c, var, lambda l, x=x, ps=ps: glut(l, x, floor, ps, scale=0.66, shadow_canvas=c))
    for x, ex, kw in ((1710, "stressed", dict(tilt=6, squash=0.93)), (1500, "calm", dict(tilt=-4, squash=1.04)), (1230, "relieved", dict(tilt=5, squash=1.06, arms=("raised_l", "raised_r")))):
        hero(c, var, lambda l, x=x, ex=ex, kw=kw: tebao(l, x, floor, ex, "front", scale=0.5, shadow_canvas=c, **kw), halo=True, rim_k=1.25)
    foreground(c, var, lip=False)                              # these characters stand below the lip (front steps); side ledges/frame cross them
    ImageDraw.Draw(c).line((0, floor, 1920, floor), fill=(0, 255, 120, 255), width=1)       # ONE continuous debug baseline (no gap)
    strip = c.crop((0, 620, 1920, 1080)); hdr = Image.new("RGBA", (1920, 44), (30, 24, 24, 255))
    ImageDraw.Draw(hdr).text((12, 14), f"debug: green line = constant floor baseline y={floor} (continuous). Left: Glutathion steps out from behind the ledge; right: Te Bao steps behind it. (caption lives in this header, never over artwork)", fill=(255, 235, 200, 255))
    sheet = Image.new("RGBA", (1920, 44+460)); sheet.alpha_composite(hdr); sheet.alpha_composite(strip, (0, 44)); save(sheet, "rig_occlusion_cross.png")
    c.crop((0, 800, 900, 1080)).resize((1800, 560), Image.Resampling.LANCZOS).convert("RGB").save(out / "crop2x_occlusion_cross_left.png")
    c.crop((1100, 800, 1920, 1080)).resize((1640, 560), Image.Resampling.LANCZOS).convert("RGB").save(out / "crop2x_occlusion_cross_right.png")

def lip_contacts(c, var, layers):
    """Contact shadows ON the lip surface: the lip covers the lowest sole pixels, and with them the floor-level shadows.
    One ellipse per visible foot, measured on the row just above the lip edge; clipped so it never paints over the character."""
    top = cp.lip_edge(var) - cp.LIP_LIFT; xs = np.arange(1920)
    sh = Image.new("RGBA", c.size, (0, 0, 0, 0))
    for l in layers:
        a = np.asarray(l)[..., 3]; row = a[top.astype(int) - 2, xs] > 128
        lab, n = ndi.label(ndi.binary_closing(row, iterations=3))
        for i in range(1, n+1):
            cols = np.nonzero(lab == i)[0]
            if len(cols) < 8: continue
            cx = (cols[0] + cols[-1]) / 2; y = float(top[int(cx)]) + 2
            cp._ell(sh, cx, y + 4, len(cols)/2 + 34, 15, (60, 22, 24, 150), 6)
            cp._ell(sh, cx, y + 1, len(cols)/2 + 14, 7, (45, 14, 18, 225), 2)
    al = np.asarray(sh).copy(); yy = np.arange(1080)[:, None]; al[..., 3] = np.where(yy >= top[None, :] - 0.5, al[..., 3], 0)
    c.alpha_composite(Image.fromarray(al, "RGBA"))

def occlusion_test():
    """Three crossings in ONE plate: Glutathion half behind the left ledge/frame, Te Bao half behind the right ledge/frame, Te Bao mid-stage with soles behind the floor lip."""
    var = "calm"; set_mode("light"); c = set_bg(var)
    gx, bx, mx = 360, 1565, 960
    feet_layers = []
    def tracked(fn):
        def draw(l): fn(l); feet_layers.append(l.copy())
        return draw
    hero(c, var, tracked(lambda l: glut(l, gx, floor_y(gx, var, 4), {"leg_far": -20, "leg_near": 20, "arm_far": -20, "arm_near": 20}, scale=0.7, shadow_canvas=c)))
    hero(c, var, tracked(lambda l: tebao(l, bx, floor_y(bx, var, 4), "stressed", "front", scale=0.62, tilt=-5, squash=0.95, shadow_canvas=c)), halo=True, rim_k=1.25)
    hero(c, var, tracked(lambda l: tebao(l, mx, floor_y(mx, var), "relieved", "front", scale=0.55, bob=0, tilt=4, squash=1.04, shadow_canvas=c)), halo=True, rim_k=1.25)
    c.alpha_composite(cp.floor_lip(var)); lip_contacts(c, var, feet_layers)
    foreground(c, var, lip=False); save(c, "rig_occlusion_test.png")

def main(only=None):
    steps = [("glutathion poses", glut_poses), ("shield motion", shield_motion), ("glut crops", glut_crops),
             ("snatch", lambda: [snatch(b) for b in BG]), ("floor", lambda: [floor_plate(b) for b in BG]), ("swing", lambda: [swing(b) for b in BG]),
             ("reach", lambda: [reach(b) for b in BG]), ("others", lambda: [others(b) for b in BG]), ("expression", expression_plates),
             ("on_set calm", lambda: on_set("calm", {}, "determined", dict(expr="calm", tilt=3, squash=1.03, arms=("hang_l", "hang_r")), "scheming", 58, True)),
             ("on_set attack", lambda: on_set("attack", {"arm_near": -45}, "determined", dict(expr="stressed", tilt=-8, squash=0.91, bob=0, arms=("side_l", "side_r")), "attack", 58, True)),
             ("on_set restored", lambda: on_set("restored", CHEER, "triumphant", dict(expr="relieved", tilt=-5, squash=1.06, arms=("raised_l", "raised_r")), "defeated", 0, False)),
             ("occlusion cross", occlusion_cross), ("occlusion test", occlusion_test)]
    for n, fn in steps:
        if only and not any(o in n for o in only): continue
        print(n, flush=True); fn()
    print("done")

if __name__ == "__main__": main(sys.argv[1:] or None)
