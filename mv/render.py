import re, sys, math, random, subprocess, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from multiprocessing import Pool

D = os.path.dirname(os.path.abspath(__file__))
W, H, FPS = 1280, 720, 24
DUR = 232.3
FONT = "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"
_fc = {}
def F(s):
    s = int(s)
    if s not in _fc: _fc[s] = ImageFont.truetype(FONT, s)
    return _fc[s]

# ---------- lyrics ----------
L = []
for ln in open(os.path.join(D, "lyrics.lrc"), encoding="utf8"):
    m = re.match(r"\[(\d+):(\d+\.\d+)\](.*)", ln.strip())
    if m: L.append([int(m[1]) * 60 + float(m[2]), m[3].strip()])
ZH = {
 "余命数か月ばかりの恋に": "只剩數月壽命的戀情",
 "点滴で扶養する患者達": "靠點滴苟延殘喘的患者們",
 "被害者の甘い期待を弔い": "憑弔受害者甜美的期待",
 "悔悟の機会を躊躇うドクター": "對懺悔機會猶豫不決的醫生",
 "所以など行方知らず": "緣由早已不知去向",
 "未知の病巣に臥す患者達": "臥倒於未知病灶的患者們",
 "発熱が死因": "死因是發燒",
 "然れば早期に": "既然如此 早該",
 "躊躇すべきだったと知る放火犯": "才明白當初應當猶豫的縱火犯",
 "この心に穴が空いたくらいなのに": "明明只是心上開了個洞而已",
 "たったそれだけの違いなのに": "明明只是那一點點的差別",
 "貴方の背中に滲んでく涙痕が": "滲進你背上的淚痕",
 "枯れそうもないのはどうしてなの": "為何怎樣也不會乾涸",
 "病名は愛だった": "病名為愛",
 "今はもはや持ち腐れの恋に": "對如今已無用武之地的戀情",
 "些事な延命を乞う患者達": "乞求些微延命的患者們",
 "加害者の荒い治療に耐えたい": "想忍受加害者粗暴的治療",
 "伴侶たる者はと覚るペイシェント": "領悟何謂伴侶的病人",
 "赤い糸を固結び": "將紅線打成死結",
 "故に首を絞め合う患者達": "因而互相勒緊脖子的患者們",
 "呼吸が出来ない": "無法呼吸",
 "然れど解けない": "卻也解不開",
 "本旨に反す麻酔に縋っている": "依賴著違背本意的麻醉",
 "ただ心の溝をそっと覆いたくて": "只是想輕輕掩蓋心中的裂痕",
 "どのガーゼを充てたとしても代えられない": "無論用哪塊紗布都無法替代",
 "貴方の温もりを待っている": "我在等待你的溫度",
 "美しい嘘に騙されて": "被美麗的謊言欺騙",
 "会に合わぬ花に成り果てて": "淪為不合時宜的花",
 "緩やかに迫る死期ですら": "就連緩緩逼近的死期",
 "フィナーレのように見違える": "都錯看成了終幕",
 "浅ましい夢に化かされて": "被卑劣的夢所迷惑",
 "不例な病に祟られて": "被不祥的病所作祟",
 "息も絶え絶えな恋心": "奄奄一息的戀心",
 "その死に目を綴った": "記下了它臨終的模樣",
}
RED_CH = set("愛恋死涙血赤病熱火痛首糸傷嘘花")

def is_chorus(txt): return txt.startswith("病名は愛")

# ---------- audio envelope ----------
def envelope():
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", os.path.join(D, "song.m4a"), "-ac", "1", "-ar", "24000", "-f", "f32le", "-"], capture_output=True).stdout
    a = np.frombuffer(raw, np.float32)
    n = len(a) // 1000
    r = np.sqrt((a[:n * 1000].reshape(n, 1000) ** 2).mean(1))
    r = r / (np.percentile(r, 98) + 1e-9)
    on = np.clip(np.diff(r, prepend=0) * 4, 0, 1)
    return np.clip(r, 0, 1.2), on
ENV, ONS = None, None

def ease(x): x = min(max(x, 0), 1); return 1 - (1 - x) ** 3

# ---------- drawing helpers ----------
def text_w(s, f): return f.getlength(s)

def draw_ecg(d, t, y, col, amp, width=3, alpha=255):
    pts = []
    speed = 300
    for x in range(0, W + 1, 4):
        ph = ((x + t * speed) % 420) / 420.0
        v = 0
        if 0.40 < ph < 0.44: v = -0.25 * math.sin((ph - .40) / .04 * math.pi)
        elif 0.46 < ph < 0.48: v = 0.3 * (ph - .46) / .02
        elif 0.48 < ph < 0.51: v = 0.3 - 1.6 * (ph - .48) / .03
        elif 0.51 < ph < 0.54: v = -1.3 + 1.3 * (ph - .51) / .03
        elif 0.60 < ph < 0.68: v = -0.35 * math.sin((ph - .60) / .08 * math.pi)
        pts.append((x, y + v * amp))
    d.line(pts, fill=col, width=width)

def glitch(arr, rnd, strength):
    if strength <= 0: return arr
    out = arr.copy()
    for _ in range(int(3 + strength * 14)):
        y0 = rnd.randint(0, H - 10); h = rnd.randint(4, int(10 + 60 * strength))
        dx = int(rnd.uniform(-1, 1) * 80 * strength)
        out[y0:y0 + h] = np.roll(out[y0:y0 + h], dx, axis=1)
    s = int(2 + 10 * strength)
    out[:, :, 0] = np.roll(out[:, :, 0], s, axis=1)
    out[:, :, 2] = np.roll(out[:, :, 2], -s, axis=1)
    return out

def put_chars(d, s, x, y, size, prog, rnd, base_col, red_col, vertical=False, jitter=0):
    f = F(size)
    n = len(s)
    cx, cy = x, y
    for i, ch in enumerate(s):
        p = ease(prog * n * 1.0 - i * 0.85)
        if p <= 0:
            break
        col = red_col if ch in RED_CH else base_col
        a = int(255 * p)
        off = (1 - p) * size * 0.8
        jx = rnd.uniform(-jitter, jitter); jy = rnd.uniform(-jitter, jitter)
        if vertical:
            d.text((cx - off * .0 + jx, cy - off + jy), ch, font=f, fill=col + (a,))
        else:
            d.text((cx + jx, cy - off + jy), ch, font=f, fill=col + (a,))
        if vertical: cy += size * 1.05
        else: cx += f.getlength(ch)

# ---------- scene ----------
def frame(fi):
    t = fi / FPS
    e = float(ENV[min(fi, len(ENV) - 1)]); on = float(ONS[min(fi, len(ONS) - 1)])
    rnd = random.Random(fi * 7919)
    idx = -1
    for k, (st, _) in enumerate(L):
        if st <= t: idx = k
    txt = L[idx][1] if idx >= 0 else ""
    st = L[idx][0] if idx >= 0 else 0
    en = L[idx + 1][0] if 0 <= idx < len(L) - 1 else DUR
    dur = max(en - st, 0.5); lt = t - st
    srnd = random.Random(idx * 131 + 5)  # stable per-line

    chorus = is_chorus(txt)
    bridge = 143.4 <= t < 165.0
    final = t >= 165.0
    ending = t >= 229.3

    img = Image.new("RGB", (W, H), (8, 8, 12))
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    g = 0.0

    if idx < 0:  # ---- intro ----
        k = t / 11.0
        bgc = (6, 6, 10)
        img.paste(bgc, (0, 0, W, H))
        for x in range(0, W, 40): d.line([(x, 0), (x, H)], fill=(40, 120, 90, 30))
        for y in range(0, H, 40): d.line([(0, y), (W, y)], fill=(40, 120, 90, 30))
        draw_ecg(d, t, H // 2 + 120, (80, 255, 170, 220), 60 + 80 * e, 3)
        if t > 2.0:
            a = ease((t - 2) / 2)
            f = F(130)
            s = "病名為愛"
            d.text(((W - text_w(s, f)) / 2, H / 2 - 160 - 20 * (1 - a)), s, font=f, fill=(235, 20, 50, int(255 * a)))
            f2 = F(26); s2 = "DIAGNOSIS :  L O V E"
            d.text(((W - text_w(s2, f2)) / 2, H / 2 - 10), s2, font=f2, fill=(220, 220, 220, int(200 * a)))
        d.text((40, 30), "PATIENT MONITOR  ● REC", font=F(20), fill=(80, 255, 170, 200))
        d.text((W - 230, 30), f"HR {int(70 + 50 * e):3d} bpm", font=F(24), fill=(80, 255, 170, 220))
        if t > 10.0: g = (t - 10) * 1.2
        if k < 0.1: d.rectangle([0, 0, W, H], fill=(0, 0, 0, int(255 * (1 - k / 0.1))))
    elif chorus:  # ---- chorus ----
        cn = sum(1 for s_, x in L[:idx] if is_chorus(x))
        inv = (cn % 2 == 1)
        flash = max(0, 1 - lt / 0.35)
        bg = (245, 242, 240) if inv else (150 + int(60 * e), 0, 18)
        img.paste(bg, (0, 0, W, H))
        fg = (190, 0, 25) if inv else (255, 255, 255)
        # radial rings
        for r in range(6):
            rr = ((lt * 260 + r * 140) % 840)
            d.ellipse([W / 2 - rr, H / 2 - rr, W / 2 + rr, H / 2 + rr], outline=fg + (int(60 * (1 - rr / 840)),), width=3)
        # crosses (medical)
        for c in range(14):
            cx = srnd.uniform(0, W); cy = (srnd.uniform(0, H) - lt * srnd.uniform(30, 120)) % H
            sz = srnd.uniform(8, 26)
            d.rectangle([cx - sz, cy - sz / 3.2, cx + sz, cy + sz / 3.2], fill=fg + (70,))
            d.rectangle([cx - sz / 3.2, cy - sz, cx + sz / 3.2, cy + sz], fill=fg + (70,))
        sh = (6 + 18 * e) * (1.6 if final else 1)
        jx, jy = rnd.uniform(-sh, sh), rnd.uniform(-sh, sh)
        sc = 1 + 0.25 * flash + 0.06 * e
        fa = F(int(420 * sc))
        aw = text_w("愛", fa)
        # ghost echo
        d.text(((W - aw) / 2 + jx * 3, H / 2 - 260 * sc + jy * 3), "愛", font=fa, fill=fg + (50,))
        d.text(((W - aw) / 2 + jx, H / 2 - 260 * sc + jy), "愛", font=fa, fill=fg + (255,))
        p1 = ease(lt / 0.5)
        d.text((80 - 60 * (1 - p1), 90), "病名は", font=F(96), fill=fg + (int(255 * p1),))
        p2 = ease((lt - 1.2) / 0.5)
        dw = text_w("だった", F(96))
        d.text((W - 80 - dw + 60 * (1 - p2), H - 200), "だった", font=F(96), fill=fg + (int(255 * p2),))
        d.text((82, 200), "Diagnosis : Love", font=F(26), fill=fg + (int(200 * p1),))
        zh = "病名為愛"
        d.text((W - 80 - text_w(zh, F(30)), 100), zh, font=F(30), fill=fg + (int(220 * p2),))
        draw_ecg(d, t, H - 40, fg + (180,), 40 + 40 * e, 3)
        if flash > 0: d.rectangle([0, 0, W, H], fill=(255, 255, 255, int(200 * flash)))
        g = 0.15 + 0.6 * on + (0.35 if final else 0) + (0.5 if lt > dur - 0.2 else 0)
    else:  # ---- verse / bridge ----
        if bridge:
            img.paste((22, 6, 14), (0, 0, W, H))
            for p in range(60):
                pr = random.Random(p * 17)
                px = (pr.uniform(0, W) + math.sin(t * pr.uniform(.5, 1.5) + p) * 60) % W
                py = (pr.uniform(0, H) + t * pr.uniform(40, 110)) % (H + 40) - 20
                sz = pr.uniform(6, 16)
                rot = t * pr.uniform(1, 3) + p
                ex, ey = sz * abs(math.cos(rot)) + 3, sz * .6
                d.ellipse([px - ex, py - ey, px + ex, py + ey], fill=(230, 60 + int(pr.uniform(0, 80)), 110, 170))
        else:
            img.paste((10, 10, 16), (0, 0, W, H))
            for x in range(0, W, 64): d.line([(x, 0), (x, H)], fill=(255, 255, 255, 12))
            for y in range(0, H, 64): d.line([(0, y), (W, y)], fill=(255, 255, 255, 12))
            # IV drip
            dx = 1150 if srnd.random() < .5 else 130
            d.rectangle([dx - 30, 40, dx + 30, 150], outline=(200, 200, 210, 90), width=2)
            d.line([(dx, 150), (dx, H)], fill=(200, 200, 210, 60), width=2)
            dy = 160 + ((t * 1.3) % 1) ** 2 * (H - 160)
            d.ellipse([dx - 5, dy - 8, dx + 5, dy + 8], fill=(230, 30, 60, 200))
            # red thread
            if "糸" in txt or "首" in txt or "呼吸" in txt or "解け" in txt:
                pts = [(x, H / 2 + 200 * math.sin(x / 140 + t * 2) * math.sin(t)) for x in range(0, W + 1, 10)]
                d.line(pts, fill=(220, 10, 40, 200), width=4)
        d.text((40, 30), f"CASE No.{idx:03d}", font=F(20), fill=(230, 40, 70, 200))
        tc = f"{int(t // 60):02d}:{t % 60:05.2f}"
        d.text((W - 160, 30), tc, font=F(20), fill=(200, 200, 200, 160))
        draw_ecg(d, t, H - 60, (230, 30, 60, 150), 25 + 50 * e, 2)

        layout = srnd.randint(0, 3) if not bridge else 0
        prog = lt / max(min(dur * 0.55, 2.2), 0.4)
        n = max(len(txt), 1)
        base = (240, 240, 245); red = (240, 25, 60)
        if layout == 3 and n <= 12:  # vertical
            size = min(80, int((H - 160) / n / 1.05))
            x = W * (0.62 if srnd.random() < .5 else 0.30)
            put_chars(d, txt, x, 80, size, prog, rnd, base, red, vertical=True, jitter=1.0 + 2 * e)
            zx = x + size + 30 if x < W / 2 else x - 30 - text_w(ZH.get(txt, ""), F(28))
            d.text((zx, H / 2), ZH.get(txt, ""), font=F(28), fill=(200, 200, 205, int(220 * ease(prog - .3))))
        else:
            size = min(96 if layout != 1 else 120, int((W - 160) / n))
            f = F(size)
            tw = text_w(txt, f)
            if layout == 2: x, y = 90, H * 0.30
            elif layout == 1: x, y = (W - tw) / 2, H / 2 - size * .7
            else: x, y = (W - tw) / 2, H / 2 - size
            # drift
            x += -lt * 6
            put_chars(d, txt, x, y, size, prog, rnd, base, red, jitter=0.5 + 2.5 * e)
            zh = ZH.get(txt, "")
            zf = F(30)
            zx = x if layout == 2 else (W - text_w(zh, zf)) / 2
            d.text((zx, y + size + 30), zh, font=zf, fill=(200, 200, 205, int(220 * ease(prog - .3))))
            d.line([(zx, y + size + 18), (zx + 120 * ease(prog), y + size + 18)], fill=(240, 25, 60, 220), width=3)
        if lt < 0.12: g = 0.5
        if lt > dur - 0.15: g = 0.6
        g += 0.25 * on
        if "死因" in txt or "呼吸" in txt or "絶え" in txt: g += 0.3

    if ending:
        k = min((t - 229.3) / 3.0, 1)
        d.rectangle([0, 0, W, H], fill=(0, 0, 0, int(255 * k)))
        d.line([(0, H / 2), (W, H / 2)], fill=(80, 255, 170, int(255 * min(k * 2, 1))), width=3)
        d.text((W - 260, H / 2 + 20), "— 0 bpm", font=F(28), fill=(80, 255, 170, int(255 * min(k * 2, 1))))
        g = max(g, 0.0) * (1 - k)

    img = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")
    arr = np.asarray(img)
    arr = glitch(arr, rnd, min(g, 1.2))
    # scanlines + vignette
    arr = arr.astype(np.float32)
    arr[::3] *= 0.86
    arr *= VIG
    arr += np.random.default_rng(fi).normal(0, 6, (H, W, 1))
    return np.clip(arr, 0, 255).astype(np.uint8)

yy, xx = np.mgrid[0:H, 0:W]
VIG = (1 - 0.55 * (((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) / 2)[..., None].astype(np.float32)

def init():
    global ENV, ONS
    ENV, ONS = envelope()

def seg(args):
    k, a, b = args
    out = os.path.join(D, f"seg{k:02d}.mp4")
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    for fi in range(a, b): p.stdin.write(frame(fi).tobytes())
    p.stdin.close(); p.wait()
    return out

if __name__ == "__main__":
    if len(sys.argv) > 1:  # preview stills
        init()
        for s in sys.argv[1:]:
            Image.fromarray(frame(int(float(s) * FPS))).save(os.path.join(D, f"prev_{s}.png"))
        sys.exit()
    N = int(DUR * FPS); C = 16
    jobs = [(k, k * N // C, (k + 1) * N // C) for k in range(C)]
    with Pool(4, initializer=init) as pool: segs = pool.map(seg, jobs)
    with open(os.path.join(D, "list.txt"), "w") as fh:
        for s in segs: fh.write(f"file '{s}'\n")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", os.path.join(D, "list.txt"), "-i", os.path.join(D, "song.m4a"),
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", os.path.join(D, "mv.mp4")])
