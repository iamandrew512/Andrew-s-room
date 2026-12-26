"""一句旁白一格的分鏡圖（三張，每張八格）→ renders/ep1_lines_1..3.jpg。畫面取自各段動畫的定格。"""
import numpy as np
from PIL import Image, ImageOps

import craft
import ep1_coin as c
from ep1_cut import write
from ep1_script import SHOTS
from ep1_spill_film import JOIN

R = craft.__file__.rsplit("/scripts", 1)[0]
B = f"{R}/build"
SAY = [t for s in SHOTS for _, t in s]
# (哪一段, 格號, 左右翻面)；沒有旁白的格用文字說明
P = [("open_f", 64, 1), ("open_f", 156, 1), ("spill_f/t", 70, 1), ("spill_f/t", 78, 1), ("spill_f/t", 88, 1), ("spill_f/t", 98, 1), ("spill_f/t", 165, 1), ("spill_f/t", 205, 1),
     ("spill_f/t", 235, 1), ("spill_f/t", 298, 1), ("coin3_t", 346, 0), ("coin3_t", 413, 0), ("coin3_t", 454, 0), ("coin3_t", 516, 0), ("coin3_t", 612, "小菜看著，很沮喪"), ("road_f", 24, "鏡頭穿過窗戶，變成提燈"),
     ("road_f", 84, 1), ("road_f", 126, 1), ("road_f", 196, 1), ("road_f", 244, 1), ("road_f", 300, 1), ("road_f", 370, "=觀眾有了期待，"), ("road_f", 390, "=自然就會靠過來。"), ("road_f", 402, "=（話一講完）\n接住一握，下一格全黑")]      # 最後一句拆成兩格，動作跟著話走
say, W, H = iter(SAY), 432, 768
G = lambda p: Image.open(p).convert("L").resize((540, 960), Image.LANCZOS)


def wrap(t):
    if len(t) <= 13:
        return t
    cut = min((i + 1 for i, k in enumerate(t[:-1]) if k in "，：？、"), key=lambda i: abs(i - len(t) / 2), default=len(t) // 2)
    return t[:cut] + "\n" + t[cut:]


for page in range(3):
    b = Image.new("RGB", (4 * (W + 12) + 12, 2 * (H + 112)), (20, 15, 10))
    for i, (d, n, flip) in enumerate(P[page * 8:page * 8 + 8]):
        im = G(f"{B}/{d}/{n:04d}.png")
        if (d, n) == ("spill_f/t", 298):                    # 倒下時桌面閃暗，硬幣不變暗
            k = np.asarray(G(f"{B}/{d}/c/{n:04d}.png"), np.float32)
            im = Image.fromarray(np.clip(k + np.maximum(np.asarray(im, np.float32) - k, 0) * c.dim(n / 24 - JOIN), 0, 255).astype(np.uint8))
        if flip and d != "coin3_t":
            im = ImageOps.mirror(im)
        quiet = isinstance(flip, str)
        im = craft.finish(im, 1., (540, 960)).resize((W, H))
        r, q = divmod(i, 4)
        at = 12 + q * (W + 12), r * (H + 112)
        b.paste(im, at)
        own = quiet and flip[0] == "="
        t = flip[1:] if own else f"（沒有旁白）\n{flip}" if quiet else wrap(next(say))
        quiet = quiet and not (own and flip[1] != "（")
        b.paste(write(Image.new("RGB", (W, 104), (20, 15, 10)), f"{page * 8 + i + 1}  " + t, 27, 30, (178, 158, 120) if quiet else (250, 236, 200)), (at[0], at[1] + H + 4))
    b.save(f"{R}/renders/ep1_lines_{page + 1}.jpg", quality=90)
b.crop((0, H + 112, b.width, b.height)).save(f"{R}/renders/ep1_lines_end.jpg", quality=92)      # 只看結尾四格
assert next(say) == "觀眾有了期待，自然就會靠過來。" and next(say, None) is None
