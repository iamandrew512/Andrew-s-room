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
W, H, FPS = 540, 960, 12
LEN = {1: 3.5, 2: 5.5, 3: 5.5, 4: 9.0, 5: 7.5, 7: 5.5, 8: 12.0, 9: 7.5}
ORDER = [1, 2, 3, 4, 5, 7, 8, 9]
# 進入該鏡的轉場：(種類, 秒)
TRANS = {1: ("fade", .5), 2: ("cut", 0), 3: ("sweep", .7), 4: ("ink", 1.0), 5: ("mix", .4), 7: ("flash", .4), 8: ("flash", .8), 9: ("mix", .9)}
NAMES = {"cut": "硬切", "sweep": "人影掃過", "ink": "墨色暈開", "mix": "穿過披風的黑", "flash": "光一閃", "fade": ""}
CAPS = {1: [(.3, 3.4, "酒館裡，一桌朋友聊得正開心。")],
        2: [(.1, 1.2, "小菜突然插一句："), (1.3, 2.3, "「欸，你看！」"), (2.8, 5.4, "大家才剛轉頭，\n硬幣就不見了。")],
        3: [(.2, 1.6, "「喔，還不錯啊。」"), (1.8, 3.0, "大家繼續聊。"), (3.2, 5.4, "「我明明沒有失誤啊……」")],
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
    return Image.open(f"{ROOT}/build/film/{n}/{f:04d}.png").convert("L").resize((W, H), Image.LANCZOS)


def blend(kind, a, b, u):
    A, B = np.asarray(a, np.float32) / 255, np.asarray(b, np.float32) / 255
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    if kind == "mix":
        out = A * (1 - u) + B * u
    elif kind == "flash":                                   # 亮到全白，再浮出下一鏡
        k = 1 - abs(2 * u - 1)
        out = (A if u < .5 else B) * (1 - k) + k * .97
    elif kind == "sweep":                                   # 一個人影從右掃到左
        w = W * 1.15
        left = W - u * (W + w)
        edge = left + 34 * np.sin(y / 120) + 18 * np.sin(y / 37)
        body = np.clip((x - edge) / 40, 0, 1) * np.clip((edge + w - x) / 40, 0, 1)
        out = np.where(x > edge + w / 2, B, A) * (1 - body) + .015 * body
    else:                                                   # 墨：先暈成一片黑，再從中間化開
        n = craft.grain_field(W, H, 90, 90, 3) * .16 + craft.grain_field(W, H, 28, 28, 4) * .06
        r = np.hypot((x / W - .5) * .7, y / H - .5) + n
        if u < .5:
            m = np.clip((r - (.85 - 2.2 * u)) / .10, 0, 1)
            out = A * (1 - m) + .015 * m
        else:
            m = np.clip((r - (2.2 * (u - .5) - .15)) / .10, 0, 1)
            out = B * (1 - m) + .015 * m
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
    im = raw(n, f)
    if kind == "fade":
        im = im.point(lambda v: int(v * u))
    elif kind:
        im = blend(kind, raw(prev, 9999), im, u)
    t = f / FPS
    if n == 9 and t > 6.7:
        im = im.point(lambda v: int(v * max(.0, 1 - (t - 6.7) / .75)))
    im = craft.finish(im, i / FPS, (W, H))
    for a, b, text in CAPS[n]:
        if a <= t < b:
            im = write(im, text, 34, 770)
    if n == 9 and t > 5.0:
        im = write(im, CREDIT, 17, 900, (190, 168, 124))
    no = n if n != 5 else (5 if t < 3.6 else 6)
    im = write(im, f"鏡 {no}", 20, 40, (170, 150, 110))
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
    big = write(big, "第 1 集 九鏡（每鏡：開始 → 中間 → 結束）", 36, 42)
    for k, (no, n, ts) in enumerate([(1, 1, (.4, 1.6, 3.3)), (2, 2, (1.4, 2.8, 4.9)), (3, 3, (.3, 2.6, 5.3)), (4, 4, (.6, 4.2, 7.6)), (5, 5, (.9, 1.8, 2.9)),
                                     (6, 5, (4.0, 5.4, 7.2)), (7, 7, (.05, 1.4, 4.4)), (8, 8, (.4, 5.0, 11.0)), (9, 9, (.3, 4.0, 6.6))]):
        x, y = 30 + (k % 3) * 660, 90 + (k // 3) * 480
        for j, t in enumerate(ts):
            big.paste(craft.finish(raw(n, int(t * FPS)), 1.0, (W, H)).resize((210, 373), Image.LANCZOS), (x + j * 214, y))
        lab = write(Image.new("RGB", (640, 60), (20, 15, 10)), ["1 從肩後滑過去", "2 快推，焦點慢一步", "3 後退升高", "4 桌面橫移，推近", "5 環繞", "6 環繞停在手上", "7 猛拉開，轉推小菜", "8 跟著走，繞到前方", "9 升高拉遠"][k], 28, 30)
        big.paste(lab, (x, y + 385))
    big.save(f"{ROOT}/renders/ep1_nine.jpg", quality=92)
    rows = [n for n in ORDER if n != 1 and n != 2]
    tr = Image.new("RGB", (5 * 220 + 40, len(rows) * 445 + 80), (20, 15, 10))
    tr = write(tr, "轉場", 36, 40)
    lab = {3: "鏡 2 → 3：人影掃過", 4: "鏡 3 → 4：墨色暈開", 5: "鏡 4 → 5：穿過達叔身後，直接接環繞", 7: "鏡 6 → 7：光一閃", 8: "鏡 7 → 8：鑽進燈光裡", 9: "鏡 8 → 9：慢慢疊過去"}
    for r, n in enumerate(rows):
        prev = ORDER[ORDER.index(n) - 1]
        k = int(TRANS[n][1] * FPS)
        ims = [raw(prev, int(LEN[prev] * FPS) - 7)] + [blend(TRANS[n][0], raw(prev, 9999), raw(n, int(u * k)), u) for u in (.28, .5, .72)] + [raw(n, k + 5)]
        y = 80 + r * 445
        for j, im in enumerate(ims):
            tr.paste(craft.finish(im, 1.0, (W, H)).resize((212, 377), Image.LANCZOS), (20 + j * 220, y))
        tr.paste(write(Image.new("RGB", (1100, 52), (20, 15, 10)), lab[n], 28, 26), (20, y + 382))
    tr.save(f"{ROOT}/renders/ep1_transitions.jpg", quality=92)


if __name__ == "__main__":
    {"video": video, "sheet": sheet}[sys.argv[1]]()
