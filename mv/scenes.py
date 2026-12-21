"""Procedurally painted background illustrations (no characters). Each scene -> (back RGB, mid RGBA) at SW x SH."""
import math, random, os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageChops

D = os.path.dirname(os.path.abspath(__file__))
SW, SH = 1472, 828
RED = (215, 18, 45)

def vgrad(c1, c2, w=SW, h=SH):
    t = np.linspace(0, 1, h)[:, None, None]
    a = np.array(c1, np.float32) * (1 - t) + np.array(c2, np.float32) * t
    return Image.fromarray(np.repeat(a, w, 1).astype(np.uint8))

def radial(cx, cy, r, col, alpha=255, w=SW, h=SH, power=2.0):
    yy, xx = np.mgrid[0:h, 0:w]
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / r
    a = np.clip(1 - d, 0, 1) ** power * alpha
    im = np.zeros((h, w, 4), np.uint8); im[..., :3] = col; im[..., 3] = a.astype(np.uint8)
    return Image.fromarray(im, "RGBA")

def glow(layer, rad=18, k=1.0):
    g = layer.filter(ImageFilter.GaussianBlur(rad))
    if k != 1:
        a = g.getchannel("A").point(lambda v: min(255, int(v * k))); g.putalpha(a)
    out = Image.new("RGBA", layer.size, (0, 0, 0, 0)); out.alpha_composite(g); out.alpha_composite(layer); return out

def noise_tex(img, amt=10, seed=0):
    a = np.asarray(img).astype(np.float32)
    n = np.random.default_rng(seed).normal(0, amt, a.shape[:2])[..., None]
    if a.shape[2] == 4: a[..., :3] += n
    else: a += n
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), img.mode)

def L(): return Image.new("RGBA", (SW, SH), (0, 0, 0, 0))

# ---------------- A: hospital room at night ----------------
def hospital_room():
    back = vgrad((14, 16, 26), (4, 4, 8)).convert("RGBA")
    d = ImageDraw.Draw(back)
    # wall/floor
    d.polygon([(0, SH * .72), (SW, SH * .72), (SW, SH), (0, SH)], fill=(10, 10, 14))
    for i in range(14):  # floor tiles perspective
        x = SW / 2 + (i - 7) * 220
        d.line([(SW / 2 + (i - 7) * 60, SH * .72), (x, SH)], fill=(22, 22, 30), width=2)
    for j in range(5):
        y = SH * .72 + (SH * .28) * (j / 5) ** 1.6
        d.line([(0, y), (SW, y)], fill=(22, 22, 30), width=2)
    # window with moon + blinds
    wx0, wy0, wx1, wy1 = SW * .52, SH * .10, SW * .88, SH * .58
    sky = vgrad((20, 26, 48), (60, 30, 50), int(wx1 - wx0), int(wy1 - wy0)).convert("RGBA")
    back.alpha_composite(sky, (int(wx0), int(wy0)))
    moon = L(); md = ImageDraw.Draw(moon)
    mx, my = SW * .76, SH * .22
    md.ellipse([mx - 46, my - 46, mx + 46, my + 46], fill=(250, 235, 235, 255))
    md.ellipse([mx - 30, my - 52, mx + 62, my + 40], fill=(0, 0, 0, 0))
    back.alpha_composite(glow(moon, 30, 2.0))
    back.alpha_composite(radial(mx, my, 260, (255, 120, 140), 70))
    d = ImageDraw.Draw(back)
    for y in np.arange(wy0, wy1, 18):
        d.rectangle([wx0, y, wx1, y + 8], fill=(8, 8, 12))
    d.rectangle([wx0 - 14, wy0 - 14, wx1 + 14, wy1 + 14], outline=(30, 30, 40), width=14)
    d.line([((wx0 + wx1) / 2, wy0), ((wx0 + wx1) / 2, wy1)], fill=(30, 30, 40), width=10)
    # light shaft to floor
    shaft = L(); sd = ImageDraw.Draw(shaft)
    for k, y in enumerate(np.arange(wy0, wy1, 18)):
        sd.polygon([(wx0, y + 8), (wx1, y + 8), (wx1 - 40, y + 18), (wx0 - 340 + y * .2, SH * .95 - (wy1 - y) * .3), (wx0 - 420 + y * .2, SH * .95 - (wy1 - y) * .3 - 6)], fill=(180, 160, 210, 10))
    back.alpha_composite(shaft.filter(ImageFilter.GaussianBlur(6)))
    # curtain left of window
    d = ImageDraw.Draw(back)
    for i in range(8):
        x = wx0 - 150 + i * 18
        d.rectangle([x, wy0 - 40, x + 14, SH * .74], fill=(26 + i * 3, 24, 30))
    mid = L(); m = ImageDraw.Draw(mid)
    # bed
    bx, by = SW * .12, SH * .50
    m.rectangle([bx, by - 120, bx + 16, SH * .86], fill=(60, 62, 70, 255))  # headboard post
    m.rectangle([bx + 6, by - 110, bx + 40, by + 70], fill=(70, 72, 82, 255))
    m.rounded_rectangle([bx + 30, by + 20, bx + 620, by + 110], 20, fill=(215, 215, 222, 255))  # mattress/sheet
    m.polygon([(bx + 250, by + 10), (bx + 620, by + 20), (bx + 640, by + 160), (bx + 230, by + 170)], fill=(235, 235, 240, 255))  # blanket
    for k in range(6):
        m.line([(bx + 280 + k * 60, by + 25), (bx + 300 + k * 55, by + 160)], fill=(190, 190, 200, 255), width=3)
    m.ellipse([bx + 50, by - 5, bx + 200, by + 50], fill=(240, 240, 245, 255))  # pillow
    m.rectangle([bx + 40, by + 110, bx + 640, by + 128], fill=(50, 52, 60, 255))
    for lx in (bx + 60, bx + 600):
        m.rectangle([lx, by + 128, lx + 12, SH * .86], fill=(50, 52, 60, 255))
    # IV stand
    ix = SW * .48
    m.line([(ix, SH * .18), (ix, SH * .86)], fill=(150, 150, 160, 255), width=6)
    m.line([(ix - 50, SH * .18), (ix + 50, SH * .18)], fill=(150, 150, 160, 255), width=5)
    for a in range(5):
        an = a * 1.256
        m.line([(ix, SH * .86), (ix + 60 * math.cos(an), SH * .86 + 14 * math.sin(an))], fill=(120, 120, 130, 255), width=5)
    bag = L(); bd = ImageDraw.Draw(bag)
    bd.rounded_rectangle([ix - 95, SH * .20, ix - 25, SH * .36], 18, fill=(230, 20, 50, 235), outline=(255, 200, 210, 255), width=3)
    mid.alpha_composite(glow(bag, 22, 1.6))
    m = ImageDraw.Draw(mid)
    m.line([(ix - 60, SH * .36), (ix - 60, SH * .42), (bx + 300, by + 60)], fill=(240, 60, 80, 200), width=3)
    # shading on mid (moon light rim)
    mid.alpha_composite(radial(SW * .6, SH * .3, 900, (0, 0, 20), 0))
    return noise_tex(back.convert("RGB"), 5), mid

# ---------------- B: corridor ----------------
def corridor(thread=True):
    back = Image.new("RGBA", (SW, SH), (6, 7, 10, 255)); d = ImageDraw.Draw(back)
    vx, vy = SW / 2, SH * .48
    def P(u, v, z):  # u,v in [-1,1] at depth z
        s = 1 / z
        return (vx + u * SW * .6 * s, vy + v * SH * .6 * s)
    for zi in range(40, 0, -1):
        z0 = .9 + zi * .5; z1 = z0 + .5
        sh = max(0, 1 - z0 / 20)
        c = int(18 + 40 * sh)
        d.polygon([P(-1, 1, z0), P(1, 1, z0), P(1, 1, z1), P(-1, 1, z1)], fill=(c, c, c + 4))  # floor
        d.polygon([P(-1, -1, z0), P(1, -1, z0), P(1, -1, z1), P(-1, -1, z1)], fill=(c - 6, c - 6, c - 2))
        d.polygon([P(-1, -1, z0), P(-1, 1, z0), P(-1, 1, z1), P(-1, -1, z1)], fill=(c + 6, c + 6, c + 10))
        d.polygon([P(1, -1, z0), P(1, 1, z0), P(1, 1, z1), P(1, -1, z1)], fill=(c + 6, c + 6, c + 10))
        if zi % 4 == 0:  # doors
            for s in (-1, 1):
                d.polygon([P(s, -.4, z0), P(s, 1, z0), P(s, 1, z0 + .35), P(s, -.4, z0 + .35)], fill=(c // 2, c // 2, c // 2 + 6))
        if zi % 3 == 0:  # ceiling lamp
            lamp = L(); ld = ImageDraw.Draw(lamp)
            ld.polygon([P(-.25, -.99, z0), P(.25, -.99, z0), P(.25, -.99, z0 + .2), P(-.25, -.99, z0 + .2)], fill=(220, 240, 235, int(255 * (0.4 + .6 * sh))))
            back.alpha_composite(glow(lamp, 14, 1.4)); d = ImageDraw.Draw(back)
    back.alpha_composite(radial(vx, vy, 240, (0, 0, 0), 230, power=.8))
    mid = L()
    if thread:
        th = L(); td = ImageDraw.Draw(th)
        pts = [P(-.95 + 1.9 * k / 60, .2 + .35 * math.sin(k / 6), 1.0 + k * .25) for k in range(60)]
        td.line(pts, fill=RED + (255,), width=6)
        pts2 = [P(.9 - 1.8 * k / 60, -.1 + .3 * math.cos(k / 5), 1.0 + k * .25) for k in range(60)]
        td.line(pts2, fill=RED + (255,), width=5)
        mid.alpha_composite(glow(th, 10, 1.5))
    return noise_tex(back.convert("RGB"), 6, 1), mid

# ---------------- C: heart ----------------
def heart():
    back = vgrad((40, 2, 10), (6, 0, 4)).convert("RGBA")
    back.alpha_composite(radial(SW / 2, SH / 2, 700, (150, 0, 25), 150))
    d = ImageDraw.Draw(back)
    rr = random.Random(3)
    for i in range(70):  # vein-like background lines
        x, y = rr.uniform(0, SW), rr.uniform(0, SH); a = rr.uniform(0, 6.28); pts = [(x, y)]
        for k in range(20): a += rr.uniform(-.4, .4); x += 18 * math.cos(a); y += 18 * math.sin(a); pts.append((x, y))
        d.line(pts, fill=(90, 0, 20), width=rr.choice([1, 2, 3]))
    mid = L()
    cx, cy, s = SW / 2, SH * .52, 250
    # heart body with shading
    body = L(); bd = ImageDraw.Draw(body)
    pts = [(cx + s * 16 * math.sin(u) ** 3 / 16, cy - s * (13 * math.cos(u) - 5 * math.cos(2 * u) - 2 * math.cos(3 * u) - math.cos(4 * u)) / 16) for u in np.linspace(0, 6.283, 200)]
    bd.polygon(pts, fill=(235, 230, 228, 255))
    # shading via radial darken
    sh = radial(cx + 120, cy + 120, 420, (60, 10, 20), 200, power=.7)
    hi = radial(cx - 100, cy - 120, 220, (255, 255, 255), 160)
    body2 = body.copy(); body2.alpha_composite(sh); body2.alpha_composite(hi)
    body2.putalpha(body.getchannel("A"))
    bd = ImageDraw.Draw(body2)
    # cracks
    for b in range(12):
        x, y = cx + rr.uniform(-60, 60), cy + rr.uniform(-40, 40); a = rr.uniform(0, 6.28); pp = [(x, y)]
        for k in range(rr.randint(5, 12)): a += rr.uniform(-.6, .6); x += 22 * math.cos(a); y += 22 * math.sin(a); pp.append((x, y))
        bd.line(pp, fill=(40, 10, 15, 255), width=2)
    # the hole
    bd.ellipse([cx - 62, cy - 70, cx + 62, cy + 40], fill=(0, 0, 0, 0))
    a = np.array(body2); a[..., 3] = np.where(np.array(body.getchannel("A")) > 0, a[..., 3], 0)
    hole = Image.new("L", (SW, SH), 0); ImageDraw.Draw(hole).ellipse([cx - 62, cy - 70, cx + 62, cy + 40], fill=255)
    a[..., 3] = np.where(np.array(hole) > 0, 0, a[..., 3]); body2 = Image.fromarray(a, "RGBA")
    ImageDraw.Draw(body2).ellipse([cx - 62, cy - 70, cx + 62, cy + 40], outline=(120, 0, 20, 255), width=6)
    mid.alpha_composite(glow(body2, 40, .9))
    # threads wrapping heart
    th = L(); td = ImageDraw.Draw(th)
    for k in range(5):
        ang = -.5 + k * .25
        pp = []
        for u in np.linspace(-1.3, 1.3, 80):
            x = cx + u * 330; y = cy + math.tan(ang) * u * 330 + 40 * math.sin(u * 4 + k)
            pp.append((x, y))
        td.line(pp, fill=RED + (255,), width=5)
    # IV tube coming from top
    td.line([(cx + 60, 0), (cx + 90, cy - 300), (cx + 40, cy - 200)], fill=(240, 200, 210, 180), width=6)
    mid.alpha_composite(glow(th, 8, 1.6))
    return noise_tex(back.convert("RGB"), 5, 2), mid

# ---------------- D: rainy window with flower ----------------
def rain_window():
    back = vgrad((18, 22, 36), (8, 8, 14)).convert("RGBA")
    d = ImageDraw.Draw(back)
    rr = random.Random(5)
    # distant city bokeh
    for i in range(90):
        x, y, r = rr.uniform(0, SW), rr.uniform(SH * .2, SH * .7), rr.uniform(10, 40)
        c = rr.choice([(255, 80, 100), (255, 200, 160), (120, 150, 255)])
        back.alpha_composite(radial(x, y, r, c, rr.randint(40, 110), power=1.2))
        if i > 40: break
    back = back.filter(ImageFilter.GaussianBlur(4))
    # static drops on glass
    gl = L(); gd = ImageDraw.Draw(gl)
    for i in range(500):
        x, y, r = rr.uniform(0, SW), rr.uniform(0, SH), rr.uniform(1, 5)
        gd.ellipse([x - r, y - r * 1.2, x + r, y + r * 1.2], fill=(200, 210, 240, 70))
        gd.ellipse([x - r * .4, y - r * .9, x, y - r * .4], fill=(255, 255, 255, 120))
    back.alpha_composite(gl)
    d = ImageDraw.Draw(back)
    # window frame
    d.rectangle([0, 0, SW, SH], outline=(14, 14, 18), width=50)
    d.rectangle([SW / 2 - 14, 0, SW / 2 + 14, SH], fill=(16, 16, 20))
    d.rectangle([0, SH * .78, SW, SH], fill=(20, 20, 26))  # sill
    d.rectangle([0, SH * .78, SW, SH * .80], fill=(46, 46, 56))
    mid = L(); m = ImageDraw.Draw(mid)
    # vase
    vx, vy = SW * .70, SH * .78
    m.polygon([(vx - 50, vy), (vx + 50, vy), (vx + 60, vy - 90), (vx + 25, vy - 150), (vx + 25, vy - 210), (vx - 25, vy - 210), (vx - 25, vy - 150), (vx - 60, vy - 90)], fill=(160, 180, 200, 90), outline=(220, 230, 255, 180))
    m.rectangle([vx - 52, vy - 70, vx + 52, vy - 4], fill=(120, 0, 20, 80))
    # wilting spider lily stem
    pts = [(vx + 120 * (u ** 2.2) * .9, vy - 200 - 230 * u + 140 * u ** 3) for u in np.linspace(0, 1, 40)]
    m.line(pts, fill=(70, 110, 70, 255), width=6)
    hx, hy = pts[-1]
    fl = L(); fd = ImageDraw.Draw(fl)
    for k in range(7):  # spider lily curled petals
        a = -1.2 + k * .55
        pp = [(hx + 90 * u * math.cos(a + .9 * u), hy + 20 + 90 * u * math.sin(a + .9 * u) + 30 * u * u) for u in np.linspace(0, 1, 20)]
        fd.line(pp, fill=RED + (255,), width=9)
        fd.line([(hx, hy + 20), (hx + 120 * math.cos(a), hy + 20 + 120 * math.sin(a) + 40)], fill=(255, 60, 80, 220), width=2)  # stamens
    mid.alpha_composite(glow(fl, 16, 1.3))
    for i in range(6):  # fallen petals on sill
        x = vx + rr.uniform(-260, 220)
        ImageDraw.Draw(mid).ellipse([x - 14, vy + 6, x + 14, vy + 16], fill=RED + (230,))
    return noise_tex(back.convert("RGB"), 5, 3), mid

# ---------------- E: medical tray (top-down) ----------------
def tray():
    back = vgrad((30, 30, 36), (12, 12, 16)).convert("RGBA")
    d = ImageDraw.Draw(back)
    d.rounded_rectangle([SW * .08, SH * .10, SW * .92, SH * .90], 40, fill=(150, 155, 165), outline=(200, 205, 215), width=6)
    back.alpha_composite(radial(SW * .4, SH * .3, 900, (255, 255, 255), 90, power=1.2))
    back.alpha_composite(radial(SW * .9, SH * .9, 700, (0, 0, 0), 160, power=.8))
    mid = L(); m = ImageDraw.Draw(mid)
    rr = random.Random(9)
    # gauze with blood
    g = L(); gd = ImageDraw.Draw(g)
    gd.polygon([(SW * .55, SH * .55), (SW * .82, SH * .48), (SW * .86, SH * .80), (SW * .58, SH * .84)], fill=(245, 242, 235, 255))
    for k in range(30):
        x = SW * .56 + k * 10
        gd.line([(x, SH * .52), (x + 12, SH * .84)], fill=(225, 220, 212, 255), width=1)
    gd.ellipse([SW * .66, SH * .60, SW * .76, SH * .72], fill=(170, 10, 30, 220))
    gd.ellipse([SW * .70, SH * .64, SW * .80, SH * .74], fill=(140, 0, 20, 180))
    g = g.filter(ImageFilter.GaussianBlur(1.2))
    mid.alpha_composite(g)
    # syringe diagonal
    sy = L(); sd = ImageDraw.Draw(sy)
    ang = -.35; cx, cy = SW * .36, SH * .42
    def Q(x, y): return (cx + x * math.cos(ang) - y * math.sin(ang), cy + x * math.sin(ang) + y * math.cos(ang))
    sd.polygon([Q(-260, -34), Q(200, -34), Q(200, 34), Q(-260, 34)], fill=(220, 235, 245, 120), outline=(255, 255, 255, 255))
    sd.polygon([Q(-60, -30), Q(200, -30), Q(200, 30), Q(-60, 30)], fill=(220, 20, 50, 200))
    sd.polygon([Q(-300, -10), Q(-60, -10), Q(-60, 10), Q(-300, 10)], fill=(210, 210, 220, 255))
    sd.polygon([Q(-320, -40), Q(-300, -40), Q(-300, 40), Q(-320, 40)], fill=(210, 210, 220, 255))
    sd.line([Q(200, 0), Q(400, 0)], fill=(230, 230, 240, 255), width=4)
    for i in range(10): sd.line([Q(-240 + i * 44, -34), Q(-240 + i * 44, -16)], fill=(40, 40, 50, 255), width=2)
    mid.alpha_composite(glow(sy, 8, .8))
    # pills
    for i in range(14):
        x, y = SW * rr.uniform(.15, .5), SH * rr.uniform(.6, .85); a = rr.uniform(0, 3.14)
        pill = Image.new("RGBA", (70, 30), (0, 0, 0, 0)); pdd = ImageDraw.Draw(pill)
        pdd.rounded_rectangle([0, 0, 69, 29], 15, fill=(245, 245, 245, 255)); pdd.rounded_rectangle([35, 0, 69, 29], 15, fill=RED + (255,)); pdd.rectangle([35, 0, 50, 29], fill=RED + (255,))
        pill = pill.rotate(math.degrees(a), expand=True, resample=Image.BICUBIC)
        mid.alpha_composite(pill, (int(x), int(y)))
    # shadow
    sh = mid.getchannel("A").filter(ImageFilter.GaussianBlur(10)).point(lambda v: v // 2)
    shadow = Image.new("RGBA", (SW, SH), (0, 0, 0, 0)); shadow.putalpha(sh)
    s2 = L(); s2.alpha_composite(shadow, (14, 18)); s2.alpha_composite(mid)
    return noise_tex(back.convert("RGB"), 4, 4), s2

# ---------------- F: theater stage ----------------
def stage():
    back = Image.new("RGBA", (SW, SH), (4, 2, 4, 255)); d = ImageDraw.Draw(back)
    d.polygon([(0, SH * .74), (SW, SH * .74), (SW, SH), (0, SH)], fill=(30, 16, 12))
    for i in range(40): d.line([(i * 40, SH * .74), (i * 40 - 300 + i * 15, SH)], fill=(24, 12, 10), width=2)
    spot = L(); sd = ImageDraw.Draw(spot)
    sd.polygon([(SW / 2 - 40, 0), (SW / 2 + 40, 0), (SW / 2 + 300, SH * .82), (SW / 2 - 300, SH * .82)], fill=(255, 235, 210, 45))
    back.alpha_composite(spot.filter(ImageFilter.GaussianBlur(20)))
    back.alpha_composite(radial(SW / 2, SH * .80, 340, (255, 230, 200), 120))
    d = ImageDraw.Draw(back)
    # bed in spotlight (small)
    bx, by = SW / 2, SH * .72
    d.rounded_rectangle([bx - 170, by - 40, bx + 170, by + 10], 12, fill=(235, 232, 228))
    d.rectangle([bx - 180, by - 110, bx - 166, by + 50], fill=(70, 70, 80))
    d.rectangle([bx - 170, by + 10, bx + 170, by + 20], fill=(70, 70, 80))
    d.ellipse([bx - 160, by - 60, bx - 80, by - 30], fill=(245, 245, 250))
    d.ellipse([bx - 20, by - 46, bx + 10, by - 30], fill=RED)  # a single flower on the bed
    mid = L(); m = ImageDraw.Draw(mid)
    # curtains with folds
    for side in (0, 1):
        for i in range(16):
            x = i * 26 if side == 0 else SW - (i + 1) * 26
            shade = int(60 + 70 * (0.5 + .5 * math.sin(i * 1.3)))
            m.rectangle([x, 0, x + 26, SH], fill=(shade + 60, 0, 14 + shade // 8, 255))
    # valance
    for i in range(30):
        x = i * SW / 29
        m.ellipse([x - 40, -60, x + 40, 90], fill=(150, 0, 24, 255))
    m.rectangle([0, 0, SW, 40], fill=(120, 0, 20, 255))
    for i in range(30): m.line([(i * SW / 29, 40), (i * SW / 29, 86)], fill=(220, 170, 60, 255), width=3)
    return noise_tex(back.convert("RGB"), 5, 5), mid

# ---------------- G: moonlit petal field ----------------
def petal_field():
    back = vgrad((10, 8, 30), (60, 10, 40)).convert("RGBA")
    rr = random.Random(11); d = ImageDraw.Draw(back)
    for i in range(300): x, y = rr.uniform(0, SW), rr.uniform(0, SH * .6); d.point((x, y), fill=(255, 255, 255))
    moon = L(); ImageDraw.Draw(moon).ellipse([SW * .5 - 140, SH * .2 - 140, SW * .5 + 140, SH * .2 + 140], fill=(250, 230, 235, 255))
    back.alpha_composite(glow(moon, 60, 2.5))
    back.alpha_composite(radial(SW * .5, SH * .2, 600, (255, 150, 180), 60))
    mid = L(); m = ImageDraw.Draw(mid)
    # hills silhouette
    pts = [(x, SH * .70 + 30 * math.sin(x / 200) + 20 * math.sin(x / 73)) for x in range(0, SW + 10, 10)] + [(SW, SH), (0, SH)]
    m.polygon(pts, fill=(14, 4, 10, 255))
    # spider lily field
    for i in range(260):
        x = rr.uniform(0, SW); y = rr.uniform(SH * .72, SH * 1.02); s = (y - SH * .65) / (SH * .35) * 22
        m.line([(x, y), (x, y - s * 2)], fill=(30, 60, 30, 255), width=max(1, int(s / 8)))
        for k in range(6):
            a = -3.14 + k * .55 + rr.uniform(-.2, .2)
            m.line([(x, y - s * 2), (x + s * math.cos(a), y - s * 2 + s * .7 * math.sin(a) - s * .3)], fill=RED + (255,), width=max(1, int(s / 6)))
    return noise_tex(back.convert("RGB"), 5, 6), glow(mid, 6, .6)

# ---------------- H: burning ward ----------------
def fire_ward():
    back = vgrad((10, 4, 6), (90, 20, 8)).convert("RGBA")
    back.alpha_composite(radial(SW / 2, SH, 900, (255, 90, 20), 180, power=1.3))
    mid = L(); m = ImageDraw.Draw(mid)
    # hospital building silhouette with red cross
    bx0, bx1, by0 = SW * .2, SW * .8, SH * .25
    m.rectangle([bx0, by0, bx1, SH], fill=(8, 4, 6, 255))
    m.rectangle([SW * .42, SH * .12, SW * .58, by0], fill=(8, 4, 6, 255))
    cr = L(); cd = ImageDraw.Draw(cr)
    cd.rectangle([SW / 2 - 50, SH * .15, SW / 2 + 50, SH * .19], fill=RED + (255,)); cd.rectangle([SW / 2 - 14, SH * .11, SW / 2 + 14, SH * .23], fill=RED + (255,))
    rr = random.Random(13)
    for r in range(5):
        for c in range(9):
            x = bx0 + 40 + c * (bx1 - bx0 - 60) / 9; y = by0 + 40 + r * 100
            lit = rr.random() < .5
            cd.rectangle([x, y, x + 40, y + 55], fill=((255, 140, 40, 255) if lit else (30, 14, 12, 255)))
    mid.alpha_composite(glow(cr, 14, 1.5))
    return noise_tex(back.convert("RGB"), 6, 7), mid

# ---------------- I: monitor ----------------
def monitor():
    back = Image.new("RGBA", (SW, SH), (2, 6, 4, 255)); d = ImageDraw.Draw(back)
    for x in range(0, SW, 46): d.line([(x, 0), (x, SH)], fill=(10, 40, 26))
    for y in range(0, SH, 46): d.line([(0, y), (SW, y)], fill=(10, 40, 26))
    back.alpha_composite(radial(SW / 2, SH / 2, 900, (40, 255, 160), 30, power=1))
    return noise_tex(back.convert("RGB"), 6, 8), L()

BUILDERS = dict(room=hospital_room, corridor=corridor, heart=heart, rain=rain_window, tray=tray, stage=stage, field=petal_field, fire=fire_ward, monitor=monitor)

def build_all():
    os.makedirs(os.path.join(D, "scenes"), exist_ok=True)
    for k, f in BUILDERS.items():
        b, m = f()
        b.save(os.path.join(D, "scenes", f"{k}_b.png")); m.save(os.path.join(D, "scenes", f"{k}_m.png"))
        prev = b.convert("RGBA"); prev.alpha_composite(m); prev.convert("RGB").resize((SW // 2, SH // 2)).save(os.path.join(D, "scenes", f"{k}_prev.jpg"))

if __name__ == "__main__":
    build_all()
