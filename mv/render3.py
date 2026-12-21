import sys, math, random, subprocess, os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from multiprocessing import Pool
import render as R
import render2 as R2
from render import L, ease, draw_ecg, glitch, is_chorus
from render2 import sprite, paste_sprite, verse_text, chorus, F, VIG, GRAIN

D = R.D
W, H, FPS, DUR = 1280, 720, 24, 232.3
SW, SH = 1472, 828

SCENE = ["room", "room", "rain", "corridor", "corridor", "room", "fire", "fire", "fire", "heart", "heart", "rain", "rain",
         None, None, None, None,
         "room", "room", "tray", "tray", "corridor", "corridor", "corridor", "corridor", "tray", "heart", "heart", "tray", "room",
         None, None, None, None,
         "field", "field", "stage", "stage", "field", "fire", "rain", "monitor"]
_sc = {}
def scene(k):
    if k not in _sc:
        m = Image.open(os.path.join(D, "scenes", f"{k}_m.png")).convert("RGBA")
        mp = Image.new("RGBA", (SW + 400, SH + 400), (0, 0, 0, 0)); mp.alpha_composite(m, (200, 200))
        _sc[k] = (Image.open(os.path.join(D, "scenes", f"{k}_b.png")).convert("RGBA"), mp)
    return _sc[k]

def camera(k, prog, srnd, zoom_extra=0.0, shake=(0, 0)):
    b, m = scene(k)
    mode = srnd.randint(0, 3)
    ex, ey = SW - W, SH - H
    if mode == 0: x0, y0, x1, y1 = 0, ey / 2, ex, ey / 2
    elif mode == 1: x0, y0, x1, y1 = ex, ey / 2, 0, ey / 2
    elif mode == 2: x0, y0, x1, y1 = ex / 2, ey, ex / 2, 0
    else: x0, y0, x1, y1 = ex / 2, ey / 2, ex / 2, ey / 2
    z = 1 + (0.10 * prog if mode == 3 else 0.03 * prog) + zoom_extra
    cx = x0 + (x1 - x0) * prog + shake[0]; cy = y0 + (y1 - y0) * prog + shake[1]
    cw, ch = W / z, H / z
    ox = min(max(cx + (W - cw) / 2, 0), SW - cw); oy = min(max(cy + (H - ch) / 2, 0), SH - ch)
    out = b.resize((W, H), Image.BILINEAR, box=(ox, oy, ox + cw, oy + ch))
    # parallax: mid layer moves 1.35x relative to centre
    px = (cx - ex / 2) * 1.35 + ex / 2; py = (cy - ey / 2) * 1.35 + ey / 2
    mx, my = px + (W - cw) / 2 + 200, py + (H - ch) / 2 + 200
    mid = m.resize((W, H), Image.BILINEAR, box=(mx, my, mx + cw, my + ch))
    out.alpha_composite(mid)
    return out

# ---------- per-scene animated fx ----------
def fx(k, d, t, lt, e):
    if k == "room":
        # dripping blood-red drops near IV, dust motes in moonlight
        for i in range(40):
            pr = random.Random(i)
            x = (pr.uniform(W * .4, W * .9) + math.sin(t * .3 + i) * 30)
            y = (pr.uniform(0, H) + t * pr.uniform(5, 15)) % H
            d.ellipse([x - 1.5, y - 1.5, x + 1.5, y + 1.5], fill=(230, 220, 255, int(60 + 60 * math.sin(t * 2 + i))))
        fl = .5 + .5 * math.sin(t * 7) * math.sin(t * 3.1)
        d.rectangle([0, 0, W, H], fill=(255, 0, 40, int(12 * e)))
    elif k == "corridor":
        if random.Random(int(t * 8)).random() < .12:
            d.rectangle([0, 0, W, H], fill=(0, 0, 0, 120))  # flicker
        for i in range(30):
            pr = random.Random(i * 5)
            z = ((pr.random() - t * .25) % 1) + .05
            x = W / 2 + (pr.uniform(-1, 1) * W * .5) / z * .3; y = H * .48 + (pr.uniform(-1, 1) * H * .4) / z * .3
            s = 2 / z
            d.ellipse([x - s, y - s, x + s, y + s], fill=(220, 240, 235, int(80 * min(1, (1 - z) * 2))))
    elif k == "rain":
        for i in range(150):
            pr = random.Random(i * 11)
            x = pr.uniform(0, W); y = (pr.uniform(0, H) + t * pr.uniform(500, 900)) % (H + 60) - 30
            d.line([(x, y), (x - 4, y + pr.uniform(18, 40))], fill=(180, 200, 255, int(pr.uniform(40, 110))), width=1)
        for i in range(12):  # trickling drops on glass
            pr = random.Random(i * 3 + 1000)
            x = pr.uniform(0, W); y = ((t * pr.uniform(20, 60) + pr.uniform(0, H)) % H)
            d.line([(x, y - 60), (x, y)], fill=(200, 220, 255, 50), width=3)
            d.ellipse([x - 5, y - 6, x + 5, y + 6], fill=(220, 235, 255, 140))
    elif k == "heart":
        k2 = (t * 1.6) % 1
        r = 200 + 400 * k2
        d.ellipse([W / 2 - r, H / 2 - r, W / 2 + r, H / 2 + r], outline=(255, 40, 70, int(120 * (1 - k2))), width=4)
        for i in range(30):
            pr = random.Random(i * 9)
            x = pr.uniform(0, W); y = (pr.uniform(0, H) - t * pr.uniform(10, 40)) % H
            d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=(255, 80, 100, 140))
    elif k == "tray":
        a = int(25 + 25 * math.sin(t * 2))
        d.polygon([(0, 0), (W * .5, 0), (0, H * .6)], fill=(255, 255, 255, a))
    elif k in ("stage", "field"):
        for p in range(70):
            pr = random.Random(p * 17)
            px = (pr.uniform(0, W) + math.sin(t * pr.uniform(.5, 1.5) + p) * 60) % W
            py = (pr.uniform(0, H) + t * pr.uniform(40, 120)) % (H + 40) - 20
            sz = pr.uniform(5, 13); ro = t * pr.uniform(1, 3) + p
            d.ellipse([px - sz * abs(math.cos(ro)) - 2, py - sz * .55, px + sz * abs(math.cos(ro)) + 2, py + sz * .55], fill=(225, 25, 60, 210))
    elif k == "fire":
        for i in range(160):
            pr = random.Random(i * 3)
            life = (t * pr.uniform(.3, .7) + pr.random()) % 1
            x = pr.uniform(0, W) + math.sin(t * 3 + i) * 25 * life
            y = H + 20 - life * H * pr.uniform(.6, 1.2)
            s = pr.uniform(2, 6) * (1 - life)
            d.ellipse([x - s, y - s, x + s, y + s], fill=(255, int(210 - 170 * life), 40, int(255 * (1 - life))))
        d.rectangle([0, 0, W, H], fill=(255, 60, 0, int(20 + 25 * e)))
    elif k == "monitor":
        kk = min(lt / 3.0, 1)
        draw_ecg(d, t, H * .62, (80, 255, 170, 230), 90 * (1 - kk) + 2, 3)

def text_scrim(d):
    for i in range(12):
        d.rectangle([0, H * .30 + i * 4, W, H * .80 - i * 4], fill=(0, 0, 0, 10))

def frame(fi):
    t = fi / FPS
    e = float(R.ENV[min(fi, len(R.ENV) - 1)]); on = float(R.ONS[min(fi, len(R.ONS) - 1)])
    rnd = random.Random(fi * 7919)
    idx = max([k for k, (st, _) in enumerate(L) if st <= t], default=-1)
    txt = L[idx][1] if idx >= 0 else ""
    st = L[idx][0] if idx >= 0 else 0
    en = L[idx + 1][0] if 0 <= idx < len(L) - 1 else DUR
    dur = max(en - st, .5); lt = t - st; prog = min(lt / dur, 1)
    srnd = random.Random(idx * 131 + 5)
    chor = is_chorus(txt); final = t >= 165
    g = 0.0
    if idx < 0:
        img = camera("room", t / 11, random.Random(3))
        d = ImageDraw.Draw(ov := Image.new("RGBA", (W, H), (0, 0, 0, 0)))
        fx("room", d, t, t, e)
        draw_ecg(d, t, H * .82, (80, 255, 170, 200), 40 + 60 * e, 3)
        d.text((40, 30), "PATIENT MONITOR   ● REC", font=F(20, False), fill=(80, 255, 170, 200))
        d.text((W - 200, 30), f"HR {int(70 + 50 * e):3d}", font=F(30, False), fill=(80, 255, 170, 230))
        img.alpha_composite(ov)
        for i, ch in enumerate("病名為愛"):
            p = ease((t - 2.2 - i * .45) / .8)
            paste_sprite(img, sprite(ch, 150, (235, 20, 50), stroke=(255, 255, 255)), W / 2 - 240 + i * 160, H * .42, 1 + 1.5 * (1 - p), p)
        a = ease((t - 5) / 1)
        d = ImageDraw.Draw(img)
        s2 = "— DIAGNOSIS :  L O V E —"
        d.text(((W - F(24, False).getlength(s2)) / 2, H * .60), s2, font=F(24, False), fill=(240, 240, 240, int(230 * a)))
        if t < 1.2: d.rectangle([0, 0, W, H], fill=(0, 0, 0, int(255 * (1 - t / 1.2))))
        if t > 9.8: g = (t - 9.8) * 1.0
    elif chor:
        cn = sum(1 for _, x in L[:idx] if is_chorus(x))
        beat = max(0, 1 - lt / .4)
        sk = ["heart", "heart", "field", "stage"][cn % 4] if final else "heart"
        sh = (rnd.uniform(-1, 1) * 10 * e, rnd.uniform(-1, 1) * 10 * e)
        img = camera(sk, prog, srnd, zoom_extra=.08 * beat + .02 * e, shake=sh)
        d = ImageDraw.Draw(img); fx(sk, d, t, lt, e)
        R2.CHORUS_A = 120 if cn % 4 in (0, 2) else 150
        chorus(img, ImageDraw.Draw(ov := Image.new("RGBA", (W, H), (0, 0, 0, 0))), t, lt, dur, e, on, cn, final, rnd)
        img.alpha_composite(ov)
        g = .1 + .7 * on + (.3 if final else 0) + (.6 if lt > dur - .15 else 0)
    else:
        k = SCENE[idx] if idx < len(SCENE) and SCENE[idx] else "monitor"
        img = camera(k, prog, srnd, shake=(rnd.uniform(-1, 1) * 3 * e, rnd.uniform(-1, 1) * 3 * e))
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
        fx(k, d, t, lt, e)
        text_scrim(d)
        d.text((40, 28), f"CASE No.{idx:03d}", font=F(18, False), fill=(240, 40, 70, 210))
        d.text((W - 150, 28), f"{int(t // 60):02d}:{t % 60:05.2f}", font=F(18, False), fill=(220, 220, 220, 160))
        img.alpha_composite(ov)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
        verse_text(img, d, txt, lt, dur, e, srnd, rnd, False)
        img.alpha_composite(ov)
        # scene-cut transition when scene changes
        prevk = SCENE[idx - 1] if idx >= 1 and idx - 1 < len(SCENE) else None
        if lt < .3 and prevk != k:
            kk = 1 - lt / .3
            dd = ImageDraw.Draw(img)
            for s in range(10):
                y0 = s * H / 10
                dd.rectangle([0 if s % 2 else W * (1 - kk), y0, W * kk if s % 2 else W, y0 + H / 10], fill=(230, 20, 50))
            g = .8
        elif lt < .1: g = .4
        g += .2 * on
        if any(x in txt for x in ("死因", "呼吸", "絶え", "解けない", "死に目")): g += .3
    if t >= 229.3:
        kk = min((t - 229.3) / 2.5, 1)
        dd = ImageDraw.Draw(img)
        dd.rectangle([0, 0, W, H], fill=(0, 0, 0, int(255 * kk)))
        dd.line([(0, H / 2), (W, H / 2)], fill=(80, 255, 170, int(255 * min(2 * kk, 1))), width=3)
        dd.text((W - 230, H / 2 + 16), "— 0 bpm", font=F(28, False), fill=(80, 255, 170, int(255 * min(2 * kk, 1))))
        g *= 1 - kk
    img = img.convert("RGB")
    small = img.resize((W // 4, H // 4), Image.BILINEAR).filter(ImageFilter.GaussianBlur(6))
    arr = np.asarray(img).astype(np.float32)
    arr = arr + np.clip(np.asarray(small.resize((W, H), Image.BILINEAR)).astype(np.float32) - 90, 0, 255) * .5
    arr = glitch(np.clip(arr, 0, 255).astype(np.uint8), rnd, min(g, 1.2)).astype(np.float32)
    arr[::3] *= .92
    arr *= VIG
    arr += GRAIN[fi % 4]
    return np.clip(arr, 0, 255).astype(np.uint8)

def init(): R.ENV, R.ONS = R.envelope()

def seg(args):
    k, a, b = args
    out = os.path.join(D, f"s3_{k:02d}.mp4")
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-c:v", "libx264", "-preset", "medium", "-crf", "22", "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    for fi in range(a, b): p.stdin.write(frame(fi).tobytes())
    p.stdin.close(); p.wait(); return out

if __name__ == "__main__":
    if len(sys.argv) > 1:
        init()
        for s in sys.argv[1:]: Image.fromarray(frame(int(float(s) * FPS))).save(os.path.join(D, f"p3_{s}.png"))
        sys.exit()
    N = int(DUR * FPS); C = 24
    with Pool(4, initializer=init) as pool: segs = pool.map(seg, [(k, k * N // C, (k + 1) * N // C) for k in range(C)])
    with open(os.path.join(D, "list3.txt"), "w") as fh:
        for s in segs: fh.write(f"file '{s}'\n")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", os.path.join(D, "list3.txt"), "-i", os.path.join(D, "song.m4a"),
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", os.path.join(D, "mv3.mp4")])
