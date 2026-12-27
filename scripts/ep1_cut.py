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
LEN = {10: 12.7, 11: 22.3, 12: 21.8}
ORDER = [10, 11, 12]                            # 三個長鏡頭；中間只換場兩次：燭光→燭光、窗外的提燈→達叔的提燈
TRANS = {10: ("cut", 0), 11: ("light", .3), 12: ("light", .34)}   # 進入該段的轉場：(種類, 秒)
RUSH = {10: .5, 11: .5}                         # 結尾衝進去的秒數（加放射狀模糊）
OUTR = {11: .5}                         # 開頭退出來的秒數
CAPS = {10: [(3.5, 5.35, "大家才剛放下酒杯，\n硬幣就不見了。"), (5.7, 7.1, "「喔，還不錯啊。」"), (7.8, 9.1, "大家繼續聊。"), (9.5, 11.7, "「我明明沒有失誤啊……」")],
        11: [(.4, 2.6, "過幾天，小菜跟達叔去聚會。"), (2.8, 5.3, "達叔不急，\n等大家聊完才開口："), (5.5, 8.7, "「欸，我有一招練超久的，\n你們幫我看一下。」"),
             (9.6, 11.8, "酒杯放下，椅子拉近。"), (13.2, 14.6, "硬幣握進手裡。"), (14.9, 16.2, "打開，不見了。"),
             (16.5, 18.2, "「哇！怎麼可能！！」"), (18.5, 19.4, "小菜愣住："), (19.6, 21.4, "「咦？\n這招我不是也變過嗎？」")],
        12: [(.6, 1.6, "回家路上，小菜問："), (1.7, 3.8, "「同一招，\n為什麼差這麼多？」"), (4.3, 6.4, "「你開始的時候，\n他們知道嗎？」"),
             (6.8, 8.1, "「……他們在聊天。」"), (8.5, 11.7, "「對啊，他們都還沒準備好，\n你就變完了。」"),
             (12.4, 14.6, "「要先在他們心裡建立期待，"), (15.1, 18.3, "觀眾有了期待，\n自然就會靠過來。」"), (18.4, 19.2, "「喔～」"), (19.3, 20.8, "「了解了。」")]}
CREDIT = "觀念取自 Darwin Ortiz《Strong Magic》"


def font(s):
    return ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc", s, index=3)


def raw(n, f):
    f = max(0, min(f, int(LEN[n] * FPS) - 1))
    if n != 10:
        f = min(f // 2, int(LEN[n] * 12) - 1)
    elif f > 172:                                           # 開場後段一拍二
        f -= f % 2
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


def write(img, text, size, y, fill=(250, 236, 200), soft=5):
    lay = Image.new("L", img.size, 0)
    d = ImageDraw.Draw(lay)
    for i, row in enumerate(text.split("\n")):
        d.text((img.width / 2, y + i * size * 1.4), row, font=font(size), fill=255, anchor="mm")
    sh = lay.filter(ImageFilter.GaussianBlur(soft)).point(lambda v: min(255, int(v * 2.2)))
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
    if n == 12 and t > 20.95:
        im = im.point(lambda v: int(v * max(.0, 1 - (t - 20.95) / .8)))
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
            yy = np.arange(H, dtype=np.float32)[:, None, None]      # 字後面壓一條柔和的暗帶，亮畫面也讀得到
            im = Image.fromarray((np.asarray(im, np.float32) * (1 - .55 * np.exp(-((yy - 790) / 75) ** 2))).astype(np.uint8))
            im = write(im, text, 34, 770)
    if n == 12 and t > 18.4:
        im = write(im, CREDIT, 17, 900, (190, 168, 124))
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
    """三段長鏡頭，每段等距抽 12 格。"""
    big = Image.new("RGB", (12 * 170 + 20, 3 * 370 + 60), (20, 15, 10))
    big = write(big, "第 1 集：三個長鏡頭", 32, 32)
    for r, n in enumerate(ORDER):
        for c in range(12):
            f = int((.05 + .93 * c / 11) * LEN[n] * FPS)
            big.paste(craft.finish(raw(n, f), 1.0, (W, H)).resize((164, 292), Image.LANCZOS), (12 + c * 170, 62 + r * 370))
        big.paste(write(Image.new("RGB", (2040, 60), (20, 15, 10)), ["一　開場 → 朋友 → 運鏡帶到小菜 → 推進燭光", "二　燭光 → 達叔 → 繞半圈 → 手 → 拉開看全場 → 小菜 → 身後窗外的提燈", "三　提燈 → 夜路 → 轉身對話 → 恍然大悟 → 月亮下拉遠"][r], 28, 28), (0, 62 + r * 370 + 296))
    big.save(f"{ROOT}/renders/ep1_takes.jpg", quality=92)


if __name__ == "__main__":
    {"video": video, "sheet": sheet}[sys.argv[1]]()
