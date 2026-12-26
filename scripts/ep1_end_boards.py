"""後半段十六格分鏡圖：全場驚呆 → 小菜沮喪 → 窗戶接提燈 → 夜路 → 握起硬幣全黑。用已經算好的格子拼圖，存成 renders/ep1_end_boards.jpg。"""
import os

from PIL import Image, ImageOps

import craft
from ep1_cut import write

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = [("coin3/0500", "1 全場驚呆"), ("coin3_t/sad1", "2 鏡頭往左移到小菜"), ("coin3_t/sad2", "3 小菜沮喪低頭"), ("coin3_t/sad3", "4 越過他，看到窗戶"),
     ("coin3/0598", "5 推近，停在窗戶"), ("road_f/0000", "6 窗戶變成提燈"), ("road_f/0024", "7 退出來，達叔提燈"), ("road_f/0048", "8 回家的路上"),
     ("road_f/0084", "9 小菜問達叔"), ("road_f/0180", "10 達叔伸出拳頭"), ("road_f/0216", "11 往拳頭推近"), ("road_f/0240", "12 小菜靠過去"),
     ("road_f/0280", "13 達叔笑了"), ("road_f/0390", "14 硬幣落進手心"), ("road_f/0434", "15 推近硬幣"), ("road_f/0448", "16 一握起來就全黑")]
W, H = 432, 768
b = Image.new("RGB", (4 * (W + 12) + 12, 4 * (H + 72)), (20, 15, 10))
for i, (f, t) in enumerate(F):
    im = Image.open(f"{ROOT}/build/{f}.png").convert("L")
    im = ImageOps.mirror(im) if "road" in f else im
    im = craft.finish(im.resize((540, 960), Image.LANCZOS), 1., (540, 960)).resize((W, H))
    r, c = divmod(i, 4)
    at = 12 + c * (W + 12), r * (H + 72)
    b.paste(im, at)
    b.paste(write(Image.new("RGB", (W, 62), (20, 15, 10)), t, 28, 32), (at[0], at[1] + H + 4))
b.save(f"{ROOT}/renders/ep1_end_boards.jpg", quality=88)
