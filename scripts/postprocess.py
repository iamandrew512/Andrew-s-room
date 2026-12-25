"""柔光、暗角、顆粒，並加上標題。

  python scripts/postprocess.py raw.png final.png [--font NotoSerifCJK-Bold.ttc]
  python scripts/postprocess.py frames/ final_frames/      # 整段序列
Mac 上可用 --font 指到思源宋體 Bold 的字型檔。
"""
import argparse
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ap = argparse.ArgumentParser()
ap.add_argument("src")
ap.add_argument("dst")
ap.add_argument("--font", default="/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc")
ap.add_argument("--no-title", action="store_true")
args = ap.parse_args()


def process(src, dst, index=0):
    img = Image.open(src).convert("RGB")
    W, H = img.size
    a = np.asarray(img).astype(np.float32) / 255

    # 顏色已在場景裡定好，這裡只做亮部柔光
    a = np.clip(a, 0, 1)
    hi = Image.fromarray((np.clip((a - 0.66) / 0.34, 0, 1) * 255).astype(np.uint8))
    glow = np.asarray(hi.filter(ImageFilter.GaussianBlur(W * 0.018))).astype(np.float32) / 255
    a = 1 - (1 - a) * (1 - glow * 0.22)
    # 暗角（上方壓暗一點讓標題站得住）
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.hypot((x / W - 0.46) / 0.72, (y / H - 0.50) / 0.66)
    a *= (1 - 0.55 * np.clip((r - 0.45) / 0.6, 0, 1) ** 1.4)[..., None]
    a *= (1 - 0.30 * np.clip((0.30 - y / H) / 0.30, 0, 1))[..., None]
    # 紙紋與顆粒
    rng = np.random.default_rng(3)
    blot = Image.fromarray((rng.random((48, 27)) * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)
    a *= (1 + (np.asarray(blot).astype(np.float32) / 255 - 0.5) * 0.16)[..., None]
    a += np.random.default_rng(100 + index).normal(0, 0.020, (H, W))[..., None]
    out = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).convert("RGBA")

    # 標題：避開 Reels 上方約 220px 與下方約 420px 的介面區
    s = W / 1080


    def font(size):
        f = ImageFont.truetype(args.font, int(size * s))
        # .ttc 內含多語系，挑繁體中文
        for i in range(10):
            try:
                g = ImageFont.truetype(args.font, int(size * s), index=i)
            except OSError:
                break
            if g.getname()[0].endswith("TC"):
                return g
        return f


    lines = [] if args.no_title else [("同一招", font(164), 288 * s), ("為什麼他演就很神？", font(88), 424 * s)]
    shadow = Image.new("RGBA", out.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    for text, f, cy in lines:
        sd.text((W / 2, cy + 5 * s), text, font=f, fill=(12, 8, 4, 220), anchor="mm")
    out = Image.alpha_composite(out, shadow.filter(ImageFilter.GaussianBlur(12 * s)))
    d = ImageDraw.Draw(out)
    for text, f, cy in lines:
        d.text((W / 2, cy), text, font=f, fill=(245, 232, 200, 255), anchor="mm")
    out.convert("RGB").save(dst)


if os.path.isdir(args.src):
    os.makedirs(args.dst, exist_ok=True)
    for i, name in enumerate(sorted(n for n in os.listdir(args.src) if n[:-4].isdigit() and n.endswith(".png"))):
        process(os.path.join(args.src, name), os.path.join(args.dst, name), i)
else:
    process(args.src, args.dst)
