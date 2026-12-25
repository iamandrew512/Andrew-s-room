"""把 build/film 的格剪成動態預覽：轉場、字幕、鏡號。ep1_cut.py video|sheet"""
import glob
import os
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import craft

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H, FPS = 540, 960, 24                        # 成片 24 格；只有開場是逐格算，其餘每格停兩拍
LEN = {10: 7.7, 1: 3.5, 2: 5.5, 3: 5.5, 4: 9.0, 5: 7.5, 7: 5.5, 8: 12.0, 9: 7.5}
ORDER = [10, 3, 4, 5, 7, 8, 9]
# 進入該鏡的轉場：(種類, 秒)
TRANS = {10: ("cut", 0), 1: ("fade", .5), 2: ("light", .34), 3: ("mix", .17), 4: ("night", .5), 5: ("mix", .25), 7: ("cut", 0), 8: ("light", .34), 9: ("light", .42)}
RUSH = {10: .5, 1: .8, 2: .5, 3: .9, 4: .5, 5: .6, 7: .45, 8: .8}      # 每鏡結尾衝進去的秒數（加放射狀模糊）
OUTR = {2: .5, 3: .5, 4: 1.0, 5: .5, 7: 0, 8: .7, 9: 0}       # 開頭退出來的秒數
CAPS = {1: [(.3, 3.4, "酒館裡，一桌朋友聊得正開心。")],
        2: [(.1, 1.2, "小菜突然插一句："), (1.3, 2.3, "「欸，你看！」"), (2.8, 5.4, "大家才剛轉頭，\n硬幣就不見了。")],
        10: [(3.5, 5.35, "大家才剛放下酒杯，\n硬幣就不見了。"), (5.7, 7.1, "「喔，還不錯啊。」")],
        3: [(1.2, 2.8, "大家繼續聊。"), (3.2, 5.4, "「我明明沒有失誤啊……」")],
        4: [(.3, 2.6, "過幾天，小菜跟達叔去聚會。"), (2.8, 5.3, "達叔不急，\n等大家聊完才開口："), (5.5, 8.7, "「欸，我有一招練超久的，\n你們幫我看一下。」")],
        5: [(.7, 2.8, "酒杯放下，椅子拉近。"), (4.0, 5.5, "硬幣握進手裡。"), (5.9, 7.4, "打開，不見了。")],
        7: [(.2, 1.9, "「哇！怎麼可能！！」"), (2.2, 3.2, "小菜愣住："), (3.4, 5.3, "「咦？\n這招我不是也變過嗎？」")],
        8: [(.3, 1.5, "回家路上，小菜問："), (1.7, 3.8, "「同一招，\n為什麼差這麼多？」"), (4.3, 6.4, "「你開始的時候，\n他們知道嗎？」"),
            (6.8, 8.1, "「……他們在聊天。」"), (8.5, 11.7, "「對啊，他們都還沒準備好，\n你就變完了。」")],
        9: [(.4, 2.6, "「要先在他們心裡建立期待，"), (3.1, 6.3, "觀眾有了期待，\n自然就會靠過來。」")]}
CREDIT = "觀念取自 Darwin Ortiz《Strong Magic》"


def font(s):
    return ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc", s, index=3)


def raw(n, f):
    f = max(0, min(f, int(LEN[n] * FPS) - 1))
    if n != 10:
        f = min(f // 2, int(LEN[n] * 12) - 1)
    return Image.open(f"{ROOT}/build/film/{n}/{f:04d}.png").convert("L").resize((W, H), Image.LANCZOS)


def rush(im, n, f):
    """鏡頭衝進／退出物件時的放射狀動態模糊。"""
    t = f / FPS
    e = max(0, 1 - (LEN[n] - t) / RUSH[n]) if RUSH.get(n) else 0
    s = max(0, 1 - t / OUTR[n]) if OUTR.get(n) else 0
    k = .10 * max(e, s) ** .8
    if k < .008:
        return im
    acc = np.zeros((H, W), np.float32)
    for i in range(9):
        z = 1 + k * i / 8
        w, h = W / z, H / z
        acc += np.asarray(im.resize((W, H), Image.BILINEAR, box=((W - w) / 2, (H - h) / 2, (W + w) / 2, (H + h) / 2)), np.float32)
    return Image.fromarray((acc / 9).astype(np.uint8))


def blend(kind, a, b, u):
    A, B = np.asarray(a, np.float32) / 255, np.asarray(b, np.float32) / 255
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    if kind == "mix":
        out = A * (1 - u) + B * u
    elif kind == "light":                                   # 兩團光疊在一起，中間最亮
        out = A * (1 - u) + B * u + .35 * (1 - abs(2 * u - 1))
    elif kind == "night":                                   # 窗外天色一暗，過了幾天
        out = (A * (1 - u) + B * u) * (1 - .75 * (1 - abs(2 * u - 1)))
    return Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8))


def write(img, text, size, y, fill=(250, 236, 200)):
    lay = Image.new("L", img.size, 0)
    d = ImageDraw.Draw(lay)
    for i, row in enumerate(text.split("\n")):
        d.text((img.width / 2, y + i * size * 1.4), row, font=font(size), fill=255, anchor="mm")
    sh = lay.filter(ImageFilter.GaussianBlur(5)).point(lambda v: min(255, int(v * 2.2)))
    img = Image.composite(Image.new("RGB", img.size, (12, 9, 6)), img, sh)
    return Image.composite(Image.new("RGB", img.size, fill), img, lay)


def timeline():
    """[(鏡, 格, 轉場種類, 前一鏡, 進度)]；轉場時前一鏡停在最後一格。"""
    out = []
    for i, n in enumerate(ORDER):
        kind, s = TRANS[n]
        k = int(s * FPS)
        for f in range(int(LEN[n] * FPS)):
            out.append((n, f, kind if f < k else None, ORDER[i - 1] if i else None, (f + .5) / k if k else 0))
    return out


def frame(job):
    i, (n, f, kind, prev, u) = job
    im = rush(raw(n, f), n, f)
    if kind == "fade":
        im = im.point(lambda v: int(v * u))
    elif kind:
        im = blend(kind, rush(raw(prev, 9999), prev, int(LEN[prev] * FPS) - 1), im, u)
    t = f / FPS
    if n == 9 and t > 6.7:
        im = im.point(lambda v: int(v * max(.0, 1 - (t - 6.7) / .75)))
    if n == 10:                                             # 開場半秒全黑，只有字；硬幣從黑裡亮起來
        d = 1 - min(max((t - 1.5) / 1.4, 0), 1)
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.hypot((xx - W / 2) / W, (yy - H / 2) / W)
        spot = np.clip((.62 - r) / .30, 0, 1)
        im = Image.fromarray((np.asarray(im, np.float32) * min(max((t - .62) / .35, 0), 1) * (1 - d * (1 - spot))).astype(np.uint8))
    im = craft.finish(im, i / FPS, (W, H))
    if n == 10 and t < .58:                                 # 字只在黑畫面，硬幣出現前就消失
        im = write(im, "「欸，你看！」", 76, 480)
    for a, b, text in CAPS[n]:
        if a <= t < b:
            im = write(im, text, 34, 770)
    if n == 9 and t > 5.0:
        im = write(im, CREDIT, 17, 900, (190, 168, 124))
    no = {10: "開場", 5: "鏡 5" if t < 3.6 else "鏡 6"}.get(n, f"鏡 {n}")
    im = write(im, no, 20, 40, (170, 150, 110))
    im.save(f"{ROOT}/build/cut/{i:04d}.png")


def video():
    d = f"{ROOT}/build/cut"
    os.makedirs(d, exist_ok=True)
    for q in glob.glob(d + "/*.png"):
        os.remove(q)
    T = timeline()
    with ProcessPoolExecutor(4) as ex:
        list(ex.map(frame, enumerate(T), chunksize=12))
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", str(FPS), "-i", d + "/%04d.png", "-r", "24", "-vf", "scale=720:1280:flags=lanczos",
                    "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart", f"{ROOT}/renders/ep1_preview.mp4"], check=True)
    print(len(T) / FPS, "s")


def sheet():
    """九宮格（每鏡三格看得出運鏡）和轉場圖。"""
    big = Image.new("RGB", (3 * 660 + 40, 3 * 480 + 90), (20, 15, 10))
    big = write(big, "第 1 集 分鏡（每鏡：開始 → 中間 → 結束）", 36, 42)
    for k, (no, n, ts) in enumerate([(1, 10, (.9, 1.7, 2.6)), (2, 10, (3.0, 4.2, 5.2)), (3, 3, (.9, 2.6, 4.4)), (4, 4, (1.8, 4.2, 8.2)), (5, 5, (.9, 1.8, 2.9)),
                                     (6, 5, (3.9, 5.1, 6.5)), (7, 7, (.1, 1.5, 4.4)), (8, 8, (1.6, 5.0, 10.6)), (9, 9, (.6, 3.0, 6.6))]):
        x, y = 30 + (k % 3) * 660, 90 + (k // 3) * 480
        for j, t in enumerate(ts):
            big.paste(craft.finish(raw(n, int(t * FPS)), 1.0, (W, H)).resize((210, 373), Image.LANCZOS), (x + j * 214, y))
        lab = write(Image.new("RGB", (640, 60), (20, 15, 10)), ["開場 貼著硬幣落下拉遠", "開場 不見了，帶到朋友", "3 後退升高", "4 桌面橫移，推近", "5 環繞", "6 環繞停在手上", "7 猛拉開，轉推小菜", "8 跟著走，繞到前方", "9 升高拉遠"][k], 28, 30)
        big.paste(lab, (x, y + 385))
    big.save(f"{ROOT}/renders/ep1_nine.jpg", quality=92)
    rows = ORDER[1:]
    lab = {3: "開場 → 鏡 3：衝進朋友的黑影，從小菜腦後退出來", 4: "鏡 3 → 4：飛過整桌鑽進花窗，出來已是幾天後的晚上",
           5: "鏡 4 → 5：貼近達叔，直接繞到他背後", 7: "鏡 6 → 7：穿過打開的手，衝到觀眾臉前，再猛拉開", 8: "鏡 7 → 8：鑽進吊燈，出來是達叔手上的提燈", 9: "鏡 8 → 9：鑽進提燈，光變成月亮"}
    tr = Image.new("RGB", (6 * 190 + 40, len(rows) * 395 + 80), (20, 15, 10))
    tr = write(tr, "六個轉場：鏡頭鑽進一個東西，從下一鏡的東西出來", 34, 40)
    for r, n in enumerate(rows):
        prev = ORDER[ORDER.index(n) - 1]
        E = int(LEN[prev] * FPS)
        y = 80 + r * 395
        for j, (q, f) in enumerate([(prev, E - 20), (prev, E - 10), (prev, E - 1), (n, 2), (n, 12), (n, 28)]):
            tr.paste(craft.finish(rush(raw(q, f), q, f), 1.0, (W, H)).resize((184, 327), Image.LANCZOS), (20 + j * 190, y))
        tr.paste(write(Image.new("RGB", (1140, 52), (20, 15, 10)), lab[n], 27, 26), (20, y + 330))
    tr.save(f"{ROOT}/renders/ep1_transitions.jpg", quality=92)


if __name__ == "__main__":
    {"video": video, "sheet": sheet}[sys.argv[1]]()
