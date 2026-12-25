"""六種備選轉場的示範。transitions_demo.py strip|reel"""
import math
import os
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import craft
import ep1_cut as cut

W, H, FPS, ROOT = cut.W, cut.H, cut.FPS, cut.ROOT
Y, X = np.mgrid[0:H, 0:W].astype(np.float32)
HOLD = .8                                              # 前後各留的秒數
# 名稱、(前鏡, 秒)、(後鏡, 秒)、轉場秒數、建議用在哪
ITEMS = {"A": ("硬幣翻面", (5, 5.5), (7, .9), 1.5, "鏡 6 → 7"), "B": ("走馬燈轉過去", (3, 2.0), (4, 2.0), 1.6, "鏡 3 → 4 過幾天"),
         "C": ("手蓋住，打開就換了", (10, 5.6), (3, .8), 1.6, "開場 → 鏡 3"), "D": ("披風掃過", (4, 6.2), (5, 1.0), 1.0, "鏡 4 → 5"),
         "E": ("燭火燒穿", (7, 3.4), (8, 1.4), 1.5, "鏡 7 → 8"), "F": ("吹熄蠟燭，煙散開", (8, 8.0), (9, 2.0), 2.2, "鏡 8 → 9")}


def arr(n, t):
    return np.asarray(cut.raw(n, int(t * FPS)), np.float32) / 255


def ease(t, a=0.0, b=1.0):
    t = np.clip((t - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def fit(a, z, cx=.5, cy=.5):
    """以 (cx, cy) 為中心放大 z 倍；z<1 時四周補黑。"""
    im = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))
    w, h = W / z, H / z
    return np.asarray(im.transform((W, H), Image.EXTENT, (cx * W - w / 2, cy * H - h / 2, cx * W + w / 2, cy * H + h / 2), Image.BILINEAR), np.float32) / 255


def coin(A, B, u):
    """畫面縮成硬幣的一面，翻過來，另一面就是下一幕。"""
    grow = ease(u, 0, .36) * (1 - ease(u, .64, 1))
    full = math.hypot(W, H) / 2 * 1.06
    R = full + (205 - full) * grow
    th = math.pi * ease(u, .22, .78)
    side = B if th > math.pi / 2 else A
    sq = max(abs(math.cos(th)), .035)
    face = fit(side, min(1.0, 2 * R / W * 1.01), .5, .5 + .06 * grow)
    r = np.hypot(X - W / 2, Y - H / 2)
    ang = np.arctan2(Y - H / 2, X - W / 2)
    rim = np.clip((r - (R - 17)) / 2, 0, 1) * grow
    teeth = R + 3 * np.sign(np.sin(ang * 60)) * grow
    body = np.clip(teeth - r, 0, 1)
    ring = .80 + .18 * np.cos((r - R + 8) / 3.2)
    layer = (face * (1 - rim) + ring * rim)
    shade = 1 - .45 * (1 - sq) * grow

    def squash(a):
        im = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))
        w = max(2, int(W * sq))
        out = Image.new("L", (W, H), 0)
        out.paste(im.resize((w, H), Image.BILINEAR), ((W - w) // 2, 0))
        return np.asarray(out, np.float32) / 255
    layer, body = squash(layer * shade), squash(body)
    thick = 13 * math.sin(th) * grow                                   # 側邊厚度
    edge = np.clip(1 - np.abs(np.hypot((X - W / 2 - (thick if th < math.pi / 2 else -thick)) / sq, Y - H / 2) - R + 4) / 14, 0, 1) if sq < .98 else 0
    glow = np.exp(-(r / 330) ** 2) * .42 * grow
    back = .02 + glow
    back = back + (.75 - back) * edge * (grow > .5)
    return layer * body + back * (1 - body)


def lantern(A, B, u):
    """走馬燈：一格一格的剪影轉過去，停在下一幕。"""
    k = math.sin(math.pi * u) ** .8
    mids = [arr(9, 3.0), arr(5, 2.4)]
    P = [A, *mids, B]
    acc = np.zeros((H, W), np.float32)
    z = 1 - .30 * k
    for j in range(5):
        off = 3 * ease(min(max(u + (j - 2) * .009, 0), 1))
        sx = (X - W / 2) / W / z
        R = .5 / z * 1.02
        s = sx * (1 - k) + k * R * np.arcsin(np.clip(sx / R, -1, 1)) * 1.0
        s = s * (1 + .10 * k) + .5 + off
        idx = np.clip(np.floor(s), 0, 3).astype(int)
        fr = s - np.floor(s)
        y = ((Y - H / 2) / z * (1 + .10 * k * (sx / R) ** 2) + H / 2)
        yi = np.clip(y, 0, H - 1).astype(int)
        xi = np.clip(fr * W, 0, W - 1).astype(int)
        out = np.stack(P)[idx, yi, xi]
        post = np.clip((np.minimum(fr, 1 - fr) - .035) / .012, 0, 1)
        out = out * (1 - k * 2 * (1 - post)).clip(0, 1)
        out *= 1 - .55 * k * (sx / R) ** 2                              # 圓柱兩側轉暗
        lat = np.abs(y - H / 2) / (H / 2)
        cap = np.clip((lat - .955) / .01, 0, 1)
        scal = .955 + .022 * np.abs(np.sin(s * math.pi * 9))
        out = np.where(lat > 1.06, .015, np.where(lat > scal, .03 + .30 * (np.abs(lat - 1.0) < .006), out * (1 - cap) + .03 * cap)) if k > .02 else out
        acc += out
    return acc / 5


_HANDS = {}


def hand(i):
    if i not in _HANDS:
        im = Image.open(f"{ROOT}/assets/hseq/{i:02d}.png")
        _HANDS[i] = im.convert("RGBA")
    return _HANDS[i]


def grab(A, B, u):
    """一隻大手伸過來把鏡頭握住，全黑；再打開，已經是下一幕。"""
    side = A if u < .5 else B
    v = 1 - abs(2 * u - 1)                                             # 0→1→0
    v = min(v / .94, 1)
    im = hand(int(round(10 * ease(v, .46, .84))))
    s = 1.75 + .9 * ease(v, 0, .5) + 11 * ease(v, .62, 1.0) ** 2
    px, py = 212 * s, 205 * s                                          # 握住的中心
    cx = W / 2 + (1 - ease(v, 0, .34)) * 640
    cy = H / 2 + (1 - ease(v, 0, .34)) * 560
    box = ((0 - cx + px) / s, (0 - cy + py) / s, (W - cx + px) / s, (H - cy + py) / s)
    lay = im.transform((W, H), Image.EXTENT, box, Image.BILINEAR).filter(ImageFilter.GaussianBlur(float(.8 + 5 * ease(v, .6, 1))))
    q = np.asarray(lay, np.float32) / 255
    a = q[..., 3]
    dark = ease(v, .82, 1)
    out = fit(side, 1 + .10 * v) * (1 - a) + (q[..., :3].mean(-1) * .35) * a
    return out * (1 - dark) + .012 * dark


def cape(A, B, u):
    """達叔的披風從鏡頭前甩過去：破布邊、皺褶、菱形亮扣。"""
    w = W * 1.9
    left = W + 80 - ease(u, 0, 1) * (W + w + 160)
    flow = 46 * np.sin(Y / 150 + u * 7) + 20 * np.sin(Y / 47 - u * 11)
    slope = (Y - H / 2) * .28
    p = X - left - flow - slope
    lead = p + 26 * np.abs(((Y / 74) % 1) * 2 - 1)                      # 前緣破成一片一片
    tail = w - p - 34 * np.abs(((Y / 58 + .3) % 1) * 2 - 1)
    m = np.clip(lead / 7, 0, 1) * np.clip(tail / 7, 0, 1)
    fold = .030 + .055 * np.clip(np.sin(p / 62 + .5 * np.sin(Y / 190)), 0, 1) ** 5
    gx, gy = p % 104 - 52, (Y + 20 * np.sin(p / 130)) % 210 - 105
    stud = np.clip((1 - np.abs(gx) / 11 - np.abs(gy) / 19) * 6, 0, 1)
    fold = fold * (1 - stud) + .78 * stud
    base = np.where(p > w / 2, B, A)
    sh = np.exp(-np.clip(-p, 0, None) / 60) * .55
    return base * (1 - m) * (1 - sh * (p < 0)) + fold * m


_N = {}


def noise(key, *scales):
    if key not in _N:
        _N[key] = sum(craft.grain_field(W, H, a, a, key * 10 + i) * b for i, (a, b) in enumerate(scales))
        _N[key] = _N[key] / (np.abs(_N[key]).max() + 1e-6)
    return _N[key]


def burn(A, B, u):
    """羊皮紙從燭火那一點燒開，焦邊發亮，洞裡是下一幕。"""
    n = noise(3, (110, 1.0), (42, .55), (15, .30), (6, .14))
    d = np.hypot((X - W * .5) / W, (Y - H * .60) / W)
    f = d + n * .26
    T = -.32 + 1.75 * ease(u, .04, .98) ** 1.15
    e = f - T                                                           # <0 已燒穿
    hole = np.clip(-e / .006, 0, 1)
    ember = np.exp(-(e / .012) ** 2) * (.85 + .15 * np.sin(u * 60 + n * 30))
    char = np.clip(1 - e / .085, 0, 1) ** 1.3
    heat = np.exp(-np.clip(e, 0, None) / .16) * .20 * (T > -.25)
    paper = np.clip(A * (1 - char * .97) + heat * (1 - char), 0, 1)
    out = paper * (1 - hole) + B * hole
    return np.clip(out + ember * 1.0 * (T > -.31), 0, 1)


def candle(A, B, u):
    """四周暗下來只剩一支蠟燭；一口氣吹熄，煙往上飄，煙裡浮出下一幕。"""
    cx, top = W / 2, H * .64
    dim = ease(u, 0, .24)
    out_ = ease(u, .36, .42)
    fl = (1 - out_) * dim
    bend = 34 * ease(u, .30, .40)                                       # 被風吹歪
    r = np.hypot(X - cx, Y - (top - 60))
    halo = np.exp(-(r / 210) ** 2) * .46 * fl * (1 + .05 * math.sin(u * 90))
    base = A * (1 - dim) + A * np.exp(-(r / 250) ** 2) * dim * (1 - out_) * .45
    y = np.clip((top - 12 - Y) / 92, 0, 1)
    lean = cx + bend * y ** 1.5 + 2 * math.sin(u * 70) * y
    wid = 19 * np.sin(np.pi * np.clip(y, 0, 1) ** .62) + .01
    flame = np.clip((wid - np.abs(X - lean)) / 3, 0, 1) * ((Y < top - 12) & (Y > top - 104)) * fl
    wax = np.clip((27 - np.abs(X - cx)) / 2, 0, 1) * (Y > top + 6 + 4 * np.sin((X - cx) / 9)) * dim * (1 - ease(u, .62, .82))
    wick = np.clip((2.2 - np.abs(X - cx)) / 1, 0, 1) * ((Y > top - 14) & (Y < top + 8)) * dim * (1 - ease(u, .62, .82))
    v = np.clip(base + halo, 0, 1)
    v = v * (1 - flame) + flame
    v = v * (1 - wax) + (.05 + .30 * np.exp(-np.clip(Y - top, 0, None) / 60) * (1 - out_)) * wax
    v = v * (1 - wick) + (.02 + .9 * out_ * (1 - ease(u, .42, .56))) * wick
    # 煙
    s = ease(u, .40, .80)
    if s > 0:
        h = np.clip((top - 14 - Y) / (H * .62), 0, 1.4)
        reach = np.clip((s * 1.5 - h) / .18, 0, 1) * (Y < top - 14)
        path = cx + (90 * np.sin(h * 7 - u * 9) + 40 * np.sin(h * 15 - u * 13)) * h ** .8
        sw = 5 + 95 * h ** 1.3 + 260 * ease(u, .60, .92)
        n = noise(5, (60, 1.0), (24, .6), (10, .3))
        d = np.abs(X - path) / sw + n * .35 * (h + .2)
        smoke = np.exp(-(d * 1.6) ** 2) * reach
        rev = np.clip(smoke * .9 * ease(u, .56, .82), 0, 1)
        full = np.clip((ease(u, .62, 1.0) * 1.7 - .35 - n * .35 - .25 * np.abs(Y / H - .4)) / .35, 0, 1)
        rev = np.maximum(rev, full)
        v = v * (1 - rev) + B * rev + .24 * smoke * (1 - rev) * (1 - ease(u, .8, 1))
    return np.clip(v, 0, 1)


FN = {"A": coin, "B": lantern, "C": grab, "D": cape, "E": burn, "F": candle}


def picture(k, t):
    """第 k 種在 t 秒的畫面。"""
    name, (a, ta), (b, tb), L, where = ITEMS[k]
    if t < HOLD:
        v = arr(a, ta - L / 2 - HOLD + t)
    elif t >= HOLD + L:
        v = arr(b, tb + t - HOLD - L / 2)
    else:
        q = t - HOLD
        v = FN[k](arr(a, ta - L / 2 + q), arr(b, max(tb - L / 2 + q, 0)), q / L)
    return Image.fromarray((np.clip(v, 0, 1) * 255).astype(np.uint8))


def one(job):
    i, k, t = job
    im = craft.finish(picture(k, t), i / FPS, (W, H))
    im = cut.write(im, f"{k}　{ITEMS[k][0]}", 34, 66)
    im = cut.write(im, ITEMS[k][4], 21, 112, (190, 168, 124))
    im.save(f"{ROOT}/build/trans/{i:04d}.png")


def reel():
    d = f"{ROOT}/build/trans"
    os.makedirs(d, exist_ok=True)
    for f in os.listdir(d):
        os.remove(f"{d}/{f}")
    jobs, i = [], 0
    for k, it in ITEMS.items():
        for f in range(int((2 * HOLD + it[3]) * FPS)):
            jobs.append((i, k, f / FPS))
            i += 1
    with ProcessPoolExecutor(4) as ex:
        list(ex.map(one, jobs, chunksize=6))
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", str(FPS), "-i", d + "/%04d.png", "-vf", "scale=720:1280:flags=lanczos", "-c:v", "libx264",
                    "-crf", "19", "-pix_fmt", "yuv420p", "-movflags", "+faststart", f"{ROOT}/renders/ep1_transition_options.mp4"], check=True)
    print(len(jobs) / FPS, "s")


def row(k):
    it = ITEMS[k]
    out = Image.new("RGB", (7 * 190 + 30, 395), (20, 15, 10))
    for j, u in enumerate((-.2, .16, .33, .5, .67, .84, 1.2)):
        out.paste(craft.finish(picture(k, HOLD + u * it[3]), 1.0, (W, H)).resize((184, 327), Image.LANCZOS), (18 + j * 190, 4))
    return cut.write(out, f"{k}　{it[0]}（可用在 {it[4]}）", 27, 360)


def strip():
    ks = sys.argv[2] if len(sys.argv) > 2 else "ABCDEF"
    with ProcessPoolExecutor(4) as ex:
        rows = list(ex.map(row, ks))
    big = Image.new("RGB", (rows[0].width, 80 + 395 * len(rows)), (20, 15, 10))
    big = cut.write(big, "六種備選轉場", 36, 42)
    for r, im in enumerate(rows):
        big.paste(im, (0, 80 + 395 * r))
    big.save(f"{ROOT}/renders/ep1_transition_options.jpg", quality=92)


if __name__ == "__main__":
    {"strip": strip, "reel": reel}[sys.argv[1]]()
