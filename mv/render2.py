import sys, math, random, subprocess, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from multiprocessing import Pool
import render as R
from render import L, ZH, ease, draw_ecg, glitch, is_chorus, RED_CH

D = R.D
W, H, FPS, DUR = 1280, 720, 24, 232.3
SERIF = os.path.join(D, "NotoSerifCJKjp-Black.otf")
SANS = os.path.join(D, "NotoSansCJKjp-Black.otf")
_f = {}
def F(s, serif=True):
    k = (int(s), serif)
    if k not in _f: _f[k] = ImageFont.truetype(SERIF if serif else SANS, int(s))
    return _f[k]

_spr = {}
def sprite(ch, size, col, stroke=None, serif=True):
    k = (ch, size, col, stroke, serif)
    if k not in _spr:
        f = F(size, serif)
        sw = max(3, size // 30) if stroke else 0
        asc, desc = f.getmetrics()
        im = Image.new("RGBA", (int(f.getlength(ch)) + 2 * sw + 4, asc + desc + 2 * sw + 4), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((sw, sw), ch, font=f, fill=col + (255,), stroke_width=sw, stroke_fill=(stroke or col) + (255,))
        _spr[k] = im
    return _spr[k]

def paste_sprite(canvas, sp, x, y, scale=1.0, alpha=1.0, rot=0):
    if alpha <= 0.01: return
    if scale != 1.0:
        sp = sp.resize((max(1, int(sp.width * scale)), max(1, int(sp.height * scale))), Image.BILINEAR)
    if rot: sp = sp.rotate(rot, Image.BILINEAR, expand=True)
    if alpha < 1:
        a = sp.getchannel("A").point(lambda v: int(v * alpha)); sp = sp.copy(); sp.putalpha(a)
    canvas.alpha_composite(sp, (int(x - sp.width / 2), int(y - sp.height / 2)))

def heart_pts(cx, cy, s, n=80):
    return [(cx + s * 16 * math.sin(u) ** 3 / 16, cy - s * (13 * math.cos(u) - 5 * math.cos(2 * u) - 2 * math.cos(3 * u) - math.cos(4 * u)) / 16)
            for u in [2 * math.pi * i / n for i in range(n + 1)]]

# ---------------- motifs (background illustrations per lyric) ----------------
def m_hourglass(d, t, lt, e, r):
    cx, cy = W * .78, H * .5
    d.polygon([(cx - 90, cy - 170), (cx + 90, cy - 170), (cx + 8, cy), (cx + 90, cy + 170), (cx - 90, cy + 170), (cx - 8, cy)], outline=(220, 220, 230, 120), width=3)
    k = min(lt / 3, 1)
    top = 150 * (1 - k)
    d.polygon([(cx - 90 * top / 170, cy - top), (cx + 90 * top / 170, cy - top), (cx, cy)], fill=(230, 30, 60, 150))
    hb = 150 * k
    d.polygon([(cx - 90, cy + 170), (cx + 90, cy + 170), (cx + 90 * (170 - hb) / 170, cy + 170 - hb), (cx - 90 * (170 - hb) / 170, cy + 170 - hb)], fill=(230, 30, 60, 150))
    d.line([(cx, cy), (cx, cy + 170)], fill=(230, 30, 60, 200), width=2)
    for i in range(40):
        y = (r.uniform(0, H) + t * 60 * (1 + i % 3)) % H
        d.text((r.uniform(0, W * .5), y), str(r.randint(1, 99)), font=F(18, False), fill=(255, 255, 255, 25))

def m_drip(d, t, lt, e, r):
    for j, cx in enumerate([W * .18, W * .82]):
        d.rounded_rectangle([cx - 70, 60, cx + 70, 260], 30, outline=(200, 220, 240, 140), width=3)
        lv = 60 + 200 * (0.3 + 0.3 * math.sin(t * .3 + j))
        d.rounded_rectangle([cx - 66, lv, cx + 66, 256], 26, fill=(220, 30, 60, 90))
        d.text((cx - 30, 110), "Rx", font=F(40, False), fill=(255, 255, 255, 120))
        d.line([(cx, 260), (cx, H)], fill=(200, 220, 240, 90), width=3)
        for k in range(3):
            p = ((t * 1.1 + k / 3 + j * .5) % 1) ** 1.8
            y = 270 + p * (H - 270)
            d.ellipse([cx - 7, y - 11, cx + 7, y + 11], fill=(240, 40, 70, 230))

def m_lily(d, t, lt, e, r):
    for i in range(45):
        pr = random.Random(i * 13)
        x = (pr.uniform(0, W) + math.sin(t + i) * 40) % W
        y = (pr.uniform(0, H) + t * pr.uniform(25, 60)) % (H + 40) - 20
        s = pr.uniform(6, 14); ro = t * 2 + i
        d.ellipse([x - s * abs(math.cos(ro)) - 2, y - s * .5, x + s * abs(math.cos(ro)) + 2, y + s * .5], fill=(245, 240, 235, 150))
    for k in range(5):  # candles
        cx = W * (.2 + .15 * k); cy = H * .84
        d.rectangle([cx - 10, cy - 50, cx + 10, cy + 40], fill=(230, 225, 215, 120))
        fl = 12 + 4 * math.sin(t * 9 + k * 2)
        d.ellipse([cx - 7, cy - 50 - fl * 2, cx + 7, cy - 50], fill=(255, 190, 90, 200))
        d.ellipse([cx - 40, cy - 100, cx + 40, cy - 20], fill=(255, 150, 60, 20))

def m_chart(d, t, lt, e, r):
    d.rectangle([W * .62, 70, W * .95, H - 70], fill=(240, 236, 228, 35), outline=(240, 236, 228, 120), width=2)
    for i in range(14):
        y = 120 + i * 34
        w = r.uniform(.4, 1) * W * .28 * min(1, lt * 2 - i * .08)
        if w > 0: d.line([(W * .64, y), (W * .64 + w, y)], fill=(240, 236, 228, 110), width=4)
    k = ease((lt - .6) / .3)
    if k > 0:
        s = 2.2 - 1.2 * k
        cx, cy = W * .8, H * .62
        d.ellipse([cx - 80 * s, cy - 80 * s, cx + 80 * s, cy + 80 * s], outline=(230, 20, 50, int(230 * k)), width=6)
        f = F(int(54 * s))
        d.text((cx - f.getlength("保留") / 2, cy - 40 * s), "保留", font=f, fill=(230, 20, 50, int(230 * k)))

def m_question(d, t, lt, e, r):
    for i in range(30):
        pr = random.Random(i * 7)
        s = int(pr.uniform(30, 160))
        x = pr.uniform(0, W) + math.sin(t * .5 + i) * 30
        y = pr.uniform(0, H) + math.cos(t * .4 + i) * 30
        d.text((x, y), "?", font=F(s), fill=(255, 255, 255, int(pr.uniform(10, 45))))

def m_cells(d, t, lt, e, r):
    for i in range(26):
        pr = random.Random(i * 31)
        x = pr.uniform(0, W) + math.sin(t * .7 + i) * 50
        y = pr.uniform(0, H) + math.cos(t * .6 + i * 2) * 50
        s = pr.uniform(30, 110) * (1 + .15 * math.sin(t * 3 + i) + .2 * e)
        d.ellipse([x - s, y - s, x + s, y + s], fill=(150, 10, 40, 40), outline=(240, 60, 90, 110), width=2)
        d.ellipse([x - s * .3, y - s * .3, x + s * .3, y + s * .3], fill=(240, 60, 90, 90))

def m_thermo(d, t, lt, e, r):
    cx = W * .85
    d.rounded_rectangle([cx - 22, 80, cx + 22, H - 160], 22, outline=(255, 255, 255, 160), width=3)
    d.ellipse([cx - 45, H - 200, cx + 45, H - 110], fill=(240, 20, 40, 230))
    k = ease(lt / 1.4)
    d.rectangle([cx - 12, H - 170 - (H - 280) * k, cx + 12, H - 160], fill=(240, 20, 40, 230))
    for i in range(10):
        y = 100 + i * 45
        d.line([(cx + 30, y), (cx + 50, y)], fill=(255, 255, 255, 140), width=2)
        d.text((cx + 56, y - 10), f"{42 - i * .5:.1f}", font=F(16, False), fill=(255, 255, 255, 140))
    d.rectangle([0, 0, W, H], fill=(255, 40, 0, int(40 * k)))

def m_fire(d, t, lt, e, r):
    for i in range(140):
        pr = random.Random(i * 3)
        life = (t * pr.uniform(.3, .7) + pr.random()) % 1
        x = pr.uniform(0, W) + math.sin(t * 3 + i) * 20 * life
        y = H + 20 - life * H * pr.uniform(.6, 1.2)
        s = pr.uniform(2, 6) * (1 - life)
        c = (255, int(200 - 170 * life), 40)
        d.ellipse([x - s, y - s, x + s, y + s], fill=c + (int(255 * (1 - life)),))
    d.rectangle([0, H * .7, W, H], fill=(255, 80, 0, 25))
    d.rectangle([0, H * .85, W, H], fill=(255, 60, 0, 35))

def m_heart_hole(d, t, lt, e, r):
    s = 240 * (1 + .06 * e)
    cx, cy = W / 2, H / 2 + 10
    d.polygon(heart_pts(cx, cy, s), outline=(240, 30, 60, 180), width=1)
    d.line(heart_pts(cx, cy, s), fill=(240, 30, 60, 200), width=5)
    k = ease(lt / 1.5)
    hr = 70 * k
    d.ellipse([cx - hr, cy - hr - 30, cx + hr, cy + hr - 30], fill=(0, 0, 0, 255), outline=(240, 30, 60, 230), width=3)
    for i in range(10):
        a = r.uniform(0, 6.28); L1 = hr + r.uniform(10, 80) * k
        d.line([(cx + hr * math.cos(a), cy - 30 + hr * math.sin(a)), (cx + L1 * math.cos(a), cy - 30 + L1 * math.sin(a))], fill=(240, 30, 60, 150), width=2)

def m_tears(d, t, lt, e, r):
    for i in range(120):
        pr = random.Random(i * 11)
        x = pr.uniform(0, W)
        y = (pr.uniform(0, H) + t * pr.uniform(300, 700)) % (H + 60) - 30
        ln = pr.uniform(15, 50)
        d.line([(x, y), (x - 3, y + ln)], fill=(170, 200, 255, int(pr.uniform(40, 120))), width=2)
    # back silhouette with tear trace
    cx = W * .5
    d.ellipse([cx - 60, H * .32 - 60, cx + 60, H * .32 + 60], fill=(255, 255, 255, 18))
    d.rounded_rectangle([cx - 170, H * .45, cx + 170, H + 40], 120, fill=(255, 255, 255, 18))
    k = ease(lt / 2.5)
    d.line([(cx + 20, H * .5), (cx + 30, H * .5 + 300 * k)], fill=(255, 40, 70, 160), width=6)

def m_wilt(d, t, lt, e, r):
    cx, cy = W * .82, H * .75
    bend = ease(lt / 3) * .9
    pts = []
    for i in range(30):
        u = i / 29
        pts.append((cx + math.sin(u * bend * 1.6) * 160 * u, cy - u * 320 * (1 - .3 * bend)))
    d.line(pts, fill=(90, 140, 90, 180), width=5)
    hx, hy = pts[-1]
    for k in range(6):
        a = k * 1.047 + bend * 2
        d.ellipse([hx + 30 * math.cos(a) - 24, hy + 30 * math.sin(a) + bend * 30 - 16, hx + 30 * math.cos(a) + 24, hy + 30 * math.sin(a) + bend * 30 + 16], fill=(200, 30, 60, int(200 - 90 * bend)))
    for i in range(int(lt * 3)):
        pr = random.Random(i)
        y = hy + (lt - i / 3) * 120
        if y < H: d.ellipse([hx + pr.uniform(-40, 40) - 9, y - 6, hx + pr.uniform(-40, 40) + 9, y + 6], fill=(200, 30, 60, 160))

def m_thread(d, t, lt, e, r, tight=0.0):
    for j in range(2):
        pts = []
        for x in range(-20, W + 21, 8):
            amp = 160 * (1 - tight) + 10
            y = H / 2 + amp * math.sin(x / 130 + t * 2 + j * math.pi) * math.cos(x / 400 - t * .5)
            pts.append((x, y))
        d.line(pts, fill=(225, 10, 40, 230), width=5 - j)
    # knot
    cx, cy = W / 2, H / 2
    s = 40 * (1 - tight * .5)
    for k in range(3):
        a = t * 3 + k * 2.09
        d.ellipse([cx + 25 * math.cos(a) - s, cy + 25 * math.sin(a) - s * .6, cx + 25 * math.cos(a) + s, cy + 25 * math.sin(a) + s * .6], outline=(225, 10, 40, 240), width=5)

def m_suffocate(d, t, lt, e, r):
    m_thread(d, t, lt, e, r, tight=min(lt / 1.4, 1))
    k = ease(lt / 1.4)
    rr = int(900 - 500 * k)
    d.rectangle([0, 0, W, H], fill=(0, 0, 0, int(120 * k)))
    for i in range(12):
        w = 40
        d.ellipse([W / 2 - rr - i * w, H / 2 - rr - i * w, W / 2 + rr + i * w, H / 2 + rr + i * w], outline=(0, 0, 0, 120), width=w)

def m_syringe(d, t, lt, e, r):
    cx, cy = W * .5, H * .2
    ang = -0.25
    def P(x, y): return (cx + x * math.cos(ang) - y * math.sin(ang), cy + x * math.sin(ang) + y * math.cos(ang))
    d.polygon([P(-300, -30), P(150, -30), P(150, 30), P(-300, 30)], outline=(220, 230, 240, 180), width=3)
    k = ease(lt / 2)
    d.polygon([P(-300 + 400 * k, -26), P(150, -26), P(150, 26), P(-300 + 400 * k, 26)], fill=(120, 200, 255, 90))
    d.line([P(-380 + 400 * k, 0), P(-300 + 400 * k, 0)], fill=(220, 230, 240, 200), width=8)
    d.line([P(150, 0), P(330, 0)], fill=(220, 230, 240, 220), width=3)
    for i in range(10):
        x = -280 + i * 42
        d.line([P(x, -30), P(x, -14)], fill=(220, 230, 240, 150), width=2)

def m_crack(d, t, lt, e, r):
    k = ease(lt / 1.2)
    rr = random.Random(77)
    for b in range(9):
        x, y = W / 2, H / 2
        a = rr.uniform(0, 6.28)
        pts = [(x, y)]
        for s in range(int(14 * k)):
            a += rr.uniform(-.5, .5); x += 55 * math.cos(a); y += 55 * math.sin(a); pts.append((x, y))
        if len(pts) > 1: d.line(pts, fill=(255, 255, 255, 160), width=2)
    # gauze cross covering
    g = ease((lt - 1.5) / 1)
    if g > 0:
        d.rectangle([W / 2 - 220, H / 2 - 60, W / 2 + 220, H / 2 + 60], fill=(245, 240, 232, int(70 * g)))
        d.rectangle([W / 2 - 60, H / 2 - 220, W / 2 + 60, H / 2 + 220], fill=(245, 240, 232, int(70 * g)))

def m_gauze(d, t, lt, e, r):
    for i in range(8):
        pr = random.Random(i * 5)
        cx = pr.uniform(100, W - 100); cy = pr.uniform(80, H - 80)
        k = ease((lt - i * .15) / .4)
        if k <= 0: continue
        s = pr.uniform(60, 120)
        d.rectangle([cx - s, cy - s * .6, cx + s, cy + s * .6], fill=(245, 240, 232, int(50 * k)), outline=(245, 240, 232, int(100 * k)))
        for g in range(0, int(2 * s), 10): d.line([(cx - s + g, cy - s * .6), (cx - s + g, cy + s * .6)], fill=(255, 255, 255, int(25 * k)))
        d.ellipse([cx - 14, cy - 10, cx + 14, cy + 10], fill=(200, 20, 40, int(160 * k)))

def m_warm(d, t, lt, e, r):
    for i in range(30):
        pr = random.Random(i * 19)
        x = pr.uniform(0, W) + math.sin(t * .4 + i) * 40
        y = pr.uniform(0, H) - t * 15 % H
        s = pr.uniform(20, 90)
        d.ellipse([x - s, y - s, x + s, y + s], fill=(255, 170, 90, int(pr.uniform(15, 40))))

def m_shards(d, t, lt, e, r):
    for i in range(22):
        pr = random.Random(i * 23)
        cx = pr.uniform(0, W); cy = pr.uniform(0, H)
        a = t * pr.uniform(-.8, .8) + i; s = pr.uniform(40, 130)
        pts = [(cx + s * math.cos(a + k * pr.uniform(1.5, 2.3)), cy + s * math.sin(a + k * pr.uniform(1.5, 2.3))) for k in range(3)]
        d.polygon(pts, fill=(255, 220, 235, 22), outline=(255, 220, 235, 110))

def m_curtain(d, t, lt, e, r):
    k = ease(lt / 2)
    for side in (0, 1):
        for i in range(10):
            x0 = (i * 30) * (1 - k * .7)
            x = x0 if side == 0 else W - x0 - 30
            d.rectangle([x, 0, x + 30, H], fill=(140 - i * 6, 0, 20, 200))
    d.polygon([(W / 2 - 60, 0), (W / 2 + 60, 0), (W / 2 + 320, H), (W / 2 - 320, H)], fill=(255, 240, 210, int(40 * k)))

def m_bubbles(d, t, lt, e, r):
    for i in range(50):
        pr = random.Random(i * 29)
        x = pr.uniform(0, W) + math.sin(t + i) * 25
        y = H + 50 - ((t * pr.uniform(30, 90) + pr.uniform(0, H)) % (H + 100))
        s = pr.uniform(8, 40)
        d.ellipse([x - s, y - s, x + s, y + s], outline=(230, 200, 255, 120), width=2)
        d.ellipse([x - s * .5, y - s * .6, x - s * .2, y - s * .3], fill=(255, 255, 255, 120))

def m_curse(d, t, lt, e, r):
    for i in range(18):
        pr = random.Random(i * 37)
        x = pr.uniform(0, W); y = pr.uniform(0, H)
        d.text((x, y + math.sin(t * 2 + i) * 10), pr.choice("呪病祟熱痛死"), font=F(int(pr.uniform(40, 110))), fill=(160, 0, 30, int(40 + 30 * math.sin(t * 4 + i))))

def m_flatline(d, t, lt, e, r):
    k = min(lt / 2.5, 1)
    draw_ecg(d, t, H * .78, (80, 255, 170, 200), 70 * (1 - k) + 2, 3)

def m_ink(d, t, lt, e, r):
    k = ease(lt / 2.5)
    for i in range(int(10 * k) + 1):
        y = 120 + i * 50
        d.line([(W * .08, y), (W * .08 + W * .84 * min(1, k * 2 - i * .1), y)], fill=(255, 255, 255, 30), width=1)
    m_flatline(d, t, lt, e, r)

MOTIFS = [
    ("余命", m_hourglass), ("点滴", m_drip), ("弔い", m_lily), ("ドクター", m_chart), ("行方", m_question),
    ("病巣", m_cells), ("発熱", m_thermo), ("然れば", m_fire), ("放火", m_fire), ("穴", m_heart_hole),
    ("たったそれだけ", m_heart_hole), ("涙痕", m_tears), ("枯れ", m_wilt), ("持ち腐れ", m_hourglass),
    ("延命", m_drip), ("加害者", m_syringe), ("ペイシェント", m_chart), ("赤い糸", m_thread), ("首を", m_thread),
    ("呼吸", m_suffocate), ("解けない", m_suffocate), ("麻酔", m_syringe), ("心の溝", m_crack), ("ガーゼ", m_gauze),
    ("温もり", m_warm), ("美しい嘘", m_shards), ("会に合わぬ花", m_lily), ("死期", m_flatline), ("フィナーレ", m_curtain),
    ("浅ましい夢", m_bubbles), ("不例", m_curse), ("息も", m_suffocate), ("死に目", m_ink),
]
def motif_for(txt):
    for k, f in MOTIFS:
        if k in txt: return f
    return m_cells

CHORUS_A = 255
PALETTES = [  # chorus colour schemes (bg, fg, accent)
    ((150, 0, 20), (255, 255, 255), (255, 200, 210)),
    ((245, 240, 236), (180, 0, 25), (20, 20, 25)),
    ((10, 8, 12), (235, 20, 50), (255, 255, 255)),
    ((255, 255, 255), (10, 10, 12), (220, 0, 40)),
]

# ---------------- chorus ----------------
def chorus(img, d, t, lt, dur, e, on, cn, final, rnd):
    bg, fg, ac = PALETTES[cn % 4]
    img.alpha_composite(Image.new('RGBA', (W, H), bg + (CHORUS_A,)))
    style = cn % 4 if final else (cn % 2)
    beat = max(0, 1 - lt / .35)
    # radial speed lines
    for i in range(48):
        a = i * 6.283 / 48 + t * .2
        r0 = 160 + 60 * math.sin(t * 3 + i)
        d.line([(W / 2 + r0 * math.cos(a), H / 2 + r0 * math.sin(a)), (W / 2 + 900 * math.cos(a), H / 2 + 900 * math.sin(a))], fill=fg + (int(20 + 25 * e),), width=2)
    # pulsing hearts
    for k in range(3):
        s = 120 + k * 110 + 40 * e + ((lt * 200) % 110)
        d.line(heart_pts(W / 2, H / 2 + 20, s), fill=ac + (int(90 / (k + 1)),), width=3)
    # burst particles from line start
    br = random.Random(cn * 99)
    for i in range(160):
        a = br.uniform(0, 6.283); sp = br.uniform(200, 900)
        dd = sp * (1 - math.exp(-lt * 2.5))
        x = W / 2 + dd * math.cos(a); y = H / 2 + dd * math.sin(a) + 80 * lt * lt
        s = br.uniform(2, 7) * max(0, 1 - lt / dur)
        if br.random() < .25:
            d.rectangle([x - s * 2, y - s * .6, x + s * 2, y + s * .6], fill=fg + (200,)); d.rectangle([x - s * .6, y - s * 2, x + s * .6, y + s * 2], fill=fg + (200,))
        else:
            d.ellipse([x - s, y - s, x + s, y + s], fill=ac + (220,))
    sh = (4 + 14 * e) * (1.5 if final else 1)
    jx, jy = rnd.uniform(-sh, sh), rnd.uniform(-sh, sh)
    stroke = bg
    if style == 0:
        sc = 1 + .35 * beat
        sp = sprite("愛", 400, fg, stroke=(60, 0, 10) if fg == (255, 255, 255) else bg)
        paste_sprite(img, sprite("愛", 400, ac), W / 2 + jx * 4 + 14, H / 2 + 40 + jy * 4 + 10, sc * 1.04, .35)
        paste_sprite(img, sp, W / 2 + jx, H / 2 + 40 + jy, sc)
        p1 = ease(lt / .4); p2 = ease((lt - 1.0) / .4)
        for i, ch in enumerate("病名は"):
            paste_sprite(img, sprite(ch, 86, fg), 120 + i * 92, 130 - 60 * (1 - ease(lt / .4 - i * .3)), 1, ease(lt / .4 - i * .3))
        for i, ch in enumerate("だった"):
            paste_sprite(img, sprite(ch, 86, fg), W - 300 + i * 92, H - 120 + 60 * (1 - ease((lt - 1) / .4 - i * .3)), 1, ease((lt - 1) / .4 - i * .3))
    elif style == 1:  # vertical giant
        s = "病名は愛だった"
        cum = 50
        for i, ch in enumerate(s):
            p = ease(lt / .18 - i * .35)
            big = ch == "愛"
            sz = 150 if big else 64
            y = cum + sz * .55; cum += sz * 1.02
            col = ac if big and bg != (10, 8, 12) else fg
            paste_sprite(img, sprite(ch, sz, col), W / 2 + jx * (2 if big else .5), y + jy, (1 + 1.5 * (1 - p)), p)
        for side in (-1, 1):
            d.text((W / 2 + side * 260 - 60, H / 2 - 20), "DIAGNOSIS" if side < 0 else "L O V E", font=F(30, False), fill=fg + (160,))
    elif style == 2:  # marquee rows
        row = "病名は愛だった　" * 6
        f = F(110)
        for k in range(5):
            dirn = 1 if k % 2 else -1
            off = (t * 260 * dirn) % f.getlength("病名は愛だった　")
            y = -40 + k * 150
            a = 255 if k == 2 else 60
            d.text((-off, y), row, font=f, fill=(fg if k == 2 else ac) + (a,))
        paste_sprite(img, sprite("愛", 300, fg, stroke=bg), W / 2 + jx, H / 2 + jy, 1 + .4 * beat)
    else:  # shattered
        sp = sprite("愛", 460, fg, stroke=ac)
        n = 9; hh = sp.height // n
        for k in range(n):
            piece = sp.crop((0, k * hh, sp.width, (k + 1) * hh))
            spread = max(0, 1 - lt / .8) * 300
            dx = math.sin(k * 2.3 + t) * (spread + 25 * e)
            img.alpha_composite(piece, (int(W / 2 - sp.width / 2 + dx + jx), int(H / 2 - sp.height / 2 + 30 + k * hh + jy)))
        d.text((60, 60), "病名は", font=F(70), fill=fg + (255,))
        d.text((W - 300, H - 140), "だった", font=F(70), fill=fg + (255,))
    zh = "病名為愛"
    d.text((W - 60 - F(26, False).getlength(zh), 36), zh, font=F(26, False), fill=fg + (200,))
    draw_ecg(d, t, H - 34, fg + (150,), 30 + 40 * e, 3)
    if beat > 0: d.rectangle([0, 0, W, H], fill=(255, 255, 255, int(220 * beat ** 2)))

# ---------------- verse text ----------------
def verse_text(img, d, txt, lt, dur, e, srnd, rnd, bridge):
    n = max(len(txt), 1)
    layout = srnd.randint(0, 3)
    speed = max(min(dur * .5, 2.0), .5) / n
    base = (248, 246, 242); red = (240, 25, 60)
    vertical = layout == 3 and n <= 11
    if vertical:
        size = min(92, int((H - 140) / n / 1.02))
        x0 = W * (.3 if srnd.random() < .5 else .7); y0 = (H - n * size * 1.02) / 2 + size / 2
    else:
        size = min(110, int((W - 140) / n))
        f = F(size)
        tw = f.getlength(txt)
        x0 = [(W - tw) / 2, 90, W - 90 - tw, (W - tw) / 2][layout]
        y0 = [H * .44, H * .32, H * .58, H * .44][layout]
    anim = srnd.randint(0, 3)  # 0 drop 1 zoom 2 slide 3 scatter
    out = max(0, (lt - (dur - .3)) / .3)
    cx = x0
    for i, ch in enumerate(txt):
        p = ease((lt - i * speed) / .35)
        col = red if ch in RED_CH else base
        sp = sprite(ch, size, col, stroke=(25, 0, 8))
        if vertical:
            px, py = x0, y0 + i * size * 1.02
        else:
            w = F(size).getlength(ch); px, py = cx + w / 2, y0 + size * .65; cx += w
        sc, a, dx, dy, rot = 1, p, 0, 0, 0
        if anim == 0: dy = -(1 - p) * 70
        elif anim == 1: sc = 1 + 2.2 * (1 - p)
        elif anim == 2: dx = (1 - p) * 120
        else:
            cr = random.Random(i * 7 + len(txt)); dx = cr.uniform(-300, 300) * (1 - p); dy = cr.uniform(-200, 200) * (1 - p); rot = cr.uniform(-90, 90) * (1 - p)
        if out > 0:
            cr = random.Random(i * 3); dx += cr.uniform(-1, 1) * 200 * out; dy += -150 * out * cr.random(); a *= 1 - out
        jit = .6 + 2.5 * e
        if ch in RED_CH and p > .9:  # red glow
            paste_sprite(img, sprite(ch, size, (255, 0, 40)), px + 4, py + 4, sc * 1.02, a * .4)
        paste_sprite(img, sp, px + dx + rnd.uniform(-jit, jit), py + dy + rnd.uniform(-jit, jit), sc, a, rot)
    zh = ZH.get(txt, "")
    k = ease((lt - n * speed * .6) / .5) * (1 - out)
    zf = F(28, False)
    if vertical:
        zx = x0 + size * .9 if x0 < W / 2 else x0 - size * .9 - zf.getlength(zh)
        zy = H / 2
    else:
        zx = (W - zf.getlength(zh)) / 2 if layout in (0, 3) else (x0 if layout == 1 else W - 90 - zf.getlength(zh)); zy = y0 + size * 1.35
    d.line([(zx, zy - 10), (zx + 140 * k, zy - 10)], fill=(240, 25, 60, int(255 * k)), width=3)
    d.text((zx, zy), zh, font=zf, fill=(230, 228, 225, int(230 * k)))

# ---------------- frame ----------------
def frame(fi):
    t = fi / FPS
    e = float(R.ENV[min(fi, len(R.ENV) - 1)]); on = float(R.ONS[min(fi, len(R.ONS) - 1)])
    rnd = random.Random(fi * 7919)
    idx = max([k for k, (st, _) in enumerate(L) if st <= t], default=-1)
    txt = L[idx][1] if idx >= 0 else ""
    st = L[idx][0] if idx >= 0 else 0
    en = L[idx + 1][0] if 0 <= idx < len(L) - 1 else DUR
    dur = max(en - st, .5); lt = t - st
    srnd = random.Random(idx * 131 + 5)
    chor = is_chorus(txt); final = t >= 165; bridge = 143.4 <= t < 165
    img = Image.new("RGBA", (W, H), (8, 8, 12, 255))
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    g = 0; zoom = 1.0; rot = 0.0

    if idx < 0:
        img.paste((5, 6, 9), (0, 0, W, H))
        for x in range(0, W, 40): d.line([(x, 0), (x, H)], fill=(40, 140, 100, 25))
        for y in range(0, H, 40): d.line([(0, y), (W, y)], fill=(40, 140, 100, 25))
        draw_ecg(d, t, H * .74, (80, 255, 170, 230), 70 + 90 * e, 3)
        d.text((40, 30), "PATIENT MONITOR   ● REC", font=F(20, False), fill=(80, 255, 170, 200))
        d.text((W - 220, 30), f"HR {int(70 + 50 * e):3d}", font=F(30, False), fill=(80, 255, 170, 230))
        img.alpha_composite(ov); ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
        for i, ch in enumerate("病名為愛"):
            p = ease((t - 2.2 - i * .45) / .8)
            paste_sprite(img, sprite(ch, 150, (235, 20, 50), stroke=(255, 255, 255)), W / 2 - 240 + i * 160, H * .38, 1 + 1.5 * (1 - p), p)
        a = ease((t - 5) / 1)
        s2 = "— DIAGNOSIS :  L O V E —"
        d.text(((W - F(24, False).getlength(s2)) / 2, H * .55), s2, font=F(24, False), fill=(230, 230, 230, int(220 * a)))
        zoom = 1 + .03 * t / 11
        if t > 9.8: g = (t - 9.8) * 1.0; zoom += (t - 9.8) * .15
        if t < 1: d.rectangle([0, 0, W, H], fill=(0, 0, 0, int(255 * (1 - t))))
    elif chor:
        cn = sum(1 for _, x in L[:idx] if is_chorus(x))
        chorus(img, d, t, lt, dur, e, on, cn, final, rnd)
        zoom = 1 + .08 * max(0, 1 - lt / .4) + .02 * e
        rot = math.sin(t * 1.3) * (1.5 if final else .6)
        g = .1 + .7 * on + (.3 if final else 0) + (.6 if lt > dur - .15 else 0)
    else:
        if bridge: bgc = (24, 6, 16)
        else: bgc = [(10, 10, 16), (14, 8, 12), (6, 12, 18)][idx % 3]
        img.paste(bgc, (0, 0, W, H))
        for x in range(0, W, 64): d.line([(x, 0), (x, H)], fill=(255, 255, 255, 9))
        for y in range(0, H, 64): d.line([(0, y), (W, y)], fill=(255, 255, 255, 9))
        motif_for(txt)(d, t, lt, e, srnd)
        if bridge:
            for p in range(50):
                pr = random.Random(p * 17)
                px = (pr.uniform(0, W) + math.sin(t * pr.uniform(.5, 1.5) + p) * 60) % W
                py = (pr.uniform(0, H) + t * pr.uniform(40, 110)) % (H + 40) - 20
                sz = pr.uniform(6, 14); ro = t * pr.uniform(1, 3) + p
                d.ellipse([px - sz * abs(math.cos(ro)) - 3, py - sz * .6, px + sz * abs(math.cos(ro)) + 3, py + sz * .6], fill=(230, 70, 120, 150))
        d.text((40, 28), f"CASE No.{idx:03d}", font=F(18, False), fill=(240, 40, 70, 210))
        d.text((W - 150, 28), f"{int(t // 60):02d}:{t % 60:05.2f}", font=F(18, False), fill=(210, 210, 210, 150))
        draw_ecg(d, t, H - 50, (230, 30, 60, 130), 20 + 45 * e, 2)
        img.alpha_composite(ov); ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
        verse_text(img, d, txt, lt, dur, e, srnd, rnd, bridge)
        zoom = 1.0 + .05 * (lt / dur) + .015 * on
        rot = (srnd.random() - .5) * 2 * (lt / dur)
        if lt < .1: g = .7
        g += .25 * on
        if any(k in txt for k in ("死因", "呼吸", "絶え", "解けない", "死に目")): g += .3
        # transition: line-start slice wipe
        if lt < .25 and idx > 0:
            k = 1 - lt / .25
            for s in range(8):
                y0 = s * H / 8
                d.rectangle([0, y0, W * k * (1 if s % 2 else 1), y0 + H / 16 * k], fill=(240, 25, 60, int(255 * k)))
    if t >= 229.3:
        k = min((t - 229.3) / 2.5, 1)
        d.rectangle([0, 0, W, H], fill=(0, 0, 0, int(255 * k)))
        d.line([(0, H / 2), (W, H / 2)], fill=(80, 255, 170, int(255 * min(2 * k, 1))), width=3)
        d.text((W - 230, H / 2 + 16), "— 0 bpm", font=F(28, False), fill=(80, 255, 170, int(255 * min(2 * k, 1))))
        g *= (1 - k); zoom = 1; rot = 0

    img.alpha_composite(ov)
    img = img.convert("RGB")
    if zoom != 1 or rot:
        img = img.rotate(rot, Image.BILINEAR, center=(W / 2, H / 2), fillcolor=(0, 0, 0))
        cw, ch_ = W / zoom, H / zoom
        img = img.resize((W, H), Image.BILINEAR, box=((W - cw) / 2, (H - ch_) / 2, (W + cw) / 2, (H + ch_) / 2))
    # bloom
    small = img.resize((W // 4, H // 4), Image.BILINEAR).filter(ImageFilter.GaussianBlur(6))
    arr = np.asarray(img).astype(np.float32)
    bl = np.asarray(small.resize((W, H), Image.BILINEAR)).astype(np.float32)
    arr = arr + np.clip(bl - 90, 0, 255) * .55
    arr = glitch(np.clip(arr, 0, 255).astype(np.uint8), rnd, min(g, 1.2)).astype(np.float32)
    arr[::3] *= .9
    arr *= VIG
    arr += GRAIN[fi % 4]
    return np.clip(arr, 0, 255).astype(np.uint8)

yy, xx = np.mgrid[0:H, 0:W]
VIG = (1 - .5 * (((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) / 2)[..., None].astype(np.float32)
GRAIN = [np.random.default_rng(i).normal(0, 3, (H, W, 1)).astype(np.float32) for i in range(4)]

def init(): R.ENV, R.ONS = R.envelope()

def seg(args):
    k, a, b = args
    out = os.path.join(D, f"s2_{k:02d}.mp4")
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    for fi in range(a, b): p.stdin.write(frame(fi).tobytes())
    p.stdin.close(); p.wait(); return out

if __name__ == "__main__":
    if len(sys.argv) > 1:
        init()
        for s in sys.argv[1:]: Image.fromarray(frame(int(float(s) * FPS))).save(os.path.join(D, f"p2_{s}.png"))
        sys.exit()
    N = int(DUR * FPS); C = 24
    with Pool(4, initializer=init) as pool: segs = pool.map(seg, [(k, k * N // C, (k + 1) * N // C) for k in range(C)])
    with open(os.path.join(D, "list2.txt"), "w") as fh:
        for s in segs: fh.write(f"file '{s}'\n")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", os.path.join(D, "list2.txt"), "-i", os.path.join(D, "song.m4a"),
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", os.path.join(D, "mv2.mp4")])
