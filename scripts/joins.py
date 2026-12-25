"""把片中每個接點剪出來：正常速度一次，慢動作一次；另出一張圖。先跑 ep1_cut.py video。"""
import os
import subprocess
from concurrent.futures import ProcessPoolExecutor

from PIL import Image

import ep1_cut as cut

ROOT, FPS = cut.ROOT, cut.FPS
start, s = {}, 0
for n in cut.ORDER:
    start[n] = s
    s += int(cut.LEN[n] * FPS)
JOINS = [("1　小菜的手 → 朋友", "鏡頭從手滑到喝酒的朋友", int(3.75 * FPS), .9), ("2　朋友 → 小菜", "衝進朋友的影子，從小菜腦後出來", start[3], .8),
         ("3　小菜 → 幾天後", "飛過整桌鑽進窗戶，出來是另一晚", start[4], 1.1), ("4　達叔正面 → 背後", "貼近達叔，出來已在他背後", start[5], .8),
         ("5　整桌人 → 達叔的手", "繞著桌子轉，停在手上", start[5] + int(2.9 * FPS), 1.3), ("6　空手 → 全場驚呼", "穿過手指衝到觀眾臉前，再拉開", start[7], .9),
         ("7　酒館 → 回家路上", "鑽進吊燈，出來是達叔的提燈", start[8], .9), ("8　提燈 → 月亮", "鑽進提燈，光變成月亮", start[9], 1.1)]


def one(job):
    i, src, title, sub = job
    im = Image.open(f"{ROOT}/build/cut/{src:04d}.png").convert("RGB")
    im = cut.write(im, title, 32, 88)
    im = cut.write(im, sub, 21, 132, (215, 192, 145))
    im.save(f"{ROOT}/build/joins/{i:04d}.png")


def main():
    d = f"{ROOT}/build/joins"
    os.makedirs(d, exist_ok=True)
    for f in os.listdir(d):
        os.remove(f"{d}/{f}")
    seq = []
    for title, sub, c, h in JOINS:
        k = int(h * FPS)
        seq += [(f, title, sub) for f in range(c - k - 8, c + k + 8)]
        seq += [(f, title, sub + "（慢動作）") for f in range(c - k, c + k) for _ in range(2)]
    with ProcessPoolExecutor(4) as ex:
        list(ex.map(one, [(i, *q) for i, q in enumerate(seq)], chunksize=16))
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", str(FPS), "-i", d + "/%04d.png", "-vf", "scale=720:1280:flags=lanczos", "-c:v", "libx264",
                    "-crf", "19", "-pix_fmt", "yuv420p", "-movflags", "+faststart", f"{ROOT}/renders/ep1_joins.mp4"], check=True)
    big = Image.new("RGB", (7 * 190 + 30, 395 * len(JOINS) + 80), (20, 15, 10))
    big = cut.write(big, "片中八個轉場（由左到右）", 36, 42)
    for r, (title, sub, c, h) in enumerate(JOINS):
        for j in range(7):
            f = c + int((j - 3) / 3 * h * FPS) - (1 if j == 3 else 0)
            big.paste(Image.open(f"{ROOT}/build/cut/{f:04d}.png").convert("RGB").resize((184, 327), Image.LANCZOS), (18 + j * 190, 84 + r * 395))
        big.paste(cut.write(Image.new("RGB", (1330, 54), (20, 15, 10)), f"{title}：{sub}", 27, 27), (15, 84 + r * 395 + 331))
    big.save(f"{ROOT}/renders/ep1_joins.jpg", quality=92)
    print(len(seq) / FPS)


if __name__ == "__main__":
    main()
