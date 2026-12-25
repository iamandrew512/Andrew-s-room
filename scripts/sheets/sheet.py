# 組成零件圖、骨架圖
import json, math
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np
S = "/tmp/claude-0/s/317301363201/scratchpad/parts"
F = lambda n: ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc", n, index=3)
INK, RED = (40, 27, 14), (170, 52, 24)
def paper(w, h):
    r = np.random.default_rng(3); g = np.zeros((h, w), np.float32)
    for s, a in ((200, 9), (50, 5), (3, 3)):
        n = Image.fromarray(r.normal(0, 1, (h // s + 2, w // s + 2)).astype(np.float32)).resize((w, h), Image.BICUBIC); g += np.asarray(n) * a
    return Image.fromarray(np.clip(np.array([222, 198, 148], np.float32) + g[..., None], 0, 255).astype(np.uint8)).convert("RGBA")
def get(w, k, zoom=1, rot=0):
    im = Image.open(f"{S}/{w}/{k}.png").convert("RGBA"); a = np.asarray(im).astype(np.float32)
    a[..., :3] = 255 * (a[..., :3] / 255) ** .72            # 提亮，看得到內部細節
    im = Image.fromarray(a.astype(np.uint8))
    if rot: im = im.crop(im.getbbox()).rotate(rot, expand=True, resample=Image.BICUBIC)
    im = im.crop(im.getbbox()); return im.resize((max(1, int(im.width * zoom)), max(1, int(im.height * zoom))), Image.LANCZOS)
def text(d, x, y, s, n, c=INK): d.text((x, y), s, font=F(n), fill=c, anchor="mm")
JOINT = {"head": "頭", "neck": "頸", "chest": "胸", "spine": "腰", "pelvis": "骨盆", "upperarm.L": "肩", "forearm.L": "肘", "hand.L": "腕", "thigh.L": "髖", "shin.L": "膝", "foot.L": "踝"}
def character(w, title, extra):
    H = 2330; bg = paper(1400, H); d = ImageDraw.Draw(bg); text(d, 700, 70, title, 60)
    full = Image.open(f"{S}/{w}/full.png").convert("RGBA"); x0, y0, x1, y1 = full.getbbox(); z = 900 / (y1 - y0)
    im = get(w, "full", z); ox = 370 - im.width // 2; bg.alpha_composite(im, (ox, 170)); text(d, 370, 1110, "組好的樣子", 34)
    ghost = im.copy(); ghost.putalpha(ghost.getchannel("A").point(lambda v: v // 6)); ox = 1030 - im.width // 2; bg.alpha_composite(ghost, (ox, 170))
    B = json.load(open(f"{S}/{w}/bones.json")); q = lambda p: (ox + (p[0] - x0) * z, 170 + (p[1] - y0) * z)
    d = ImageDraw.Draw(bg)
    par = {"spine": "pelvis", "chest": "spine", "upperarm.L": "chest", "upperarm.R": "chest", "thigh.L": "pelvis", "thigh.R": "pelvis"}
    for k, v in par.items(): d.line([q(B[v][1 if k[0] in "scu" else 0]), q(B[k][0])], fill=RED, width=4)
    for k, (a, b) in B.items(): d.line([q(a), q(b)], fill=RED, width=3 if "finger" in k else 7)
    for k, (a, b) in B.items():
        r = 4 if "finger" in k else 10; p = q(a); d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=(222, 198, 148), outline=RED, width=2 if r < 5 else 4)
        if k in JOINT:
            left = k.endswith(".L"); d.text((p[0] + (-18 if left else 18), p[1] - (16 if left else 0)), JOINT[k], font=F(26), fill=INK, anchor="rm" if left else "lm")
    text(d, 1030, 1110, "骨架：每個圓點都能轉動", 34)
    d.line([(80, 1160), (1320, 1160)], fill=INK, width=2)
    rows = [[("head", "頭"), ("hair", "頭髮")] + ([("hat", "高帽")] if w == "da" else []) + [("neck", "脖子"), ("torso", "身體")],
            [("cape", extra)] + ([("tails", "外套下襬")] if w == "da" else []) + [("hand", "張開的手"), ("hand_down", "垂下的手")],
            [("upperarm", "上臂"), ("forearm", "前臂"), ("thigh", "大腿"), ("shin", "小腿"), ("foot", "腳")]]
    ang = lambda k: math.degrees(math.atan2(B[k][1][0] - B[k][0][0], B[k][1][1] - B[k][0][1]))
    rot = {"upperarm": -ang("upperarm.L"), "forearm": -ang("forearm.L")}
    y = 1190
    for row, h in zip(rows, (330, 400, 300)):
        for i, (k, n) in enumerate(row):
            im = get(w, k, 1, rot.get(k, 0)); f = min(1.55, (h - 50) / im.height, 1240 / len(row) * .92 / im.width)
            im = im.resize((int(im.width * f), int(im.height * f)), Image.LANCZOS); cx = 80 + int(1240 * (i + .5) / len(row))
            bg.alpha_composite(im, (cx - im.width // 2, y + (h - 50 - im.height) // 2)); text(ImageDraw.Draw(bg), cx, y + h - 20, n, 30)
        y += h + 20
    bg.convert("RGB").save(f"{S}/{w}.jpg", quality=93)
character("da", "達叔", "披風"); character("cai", "小菜", "圍巾")
bg = paper(1400, 1500); d = ImageDraw.Draw(bg); text(d, 700, 70, "觀眾和道具", 60)
ims = [get("folk", k) for k in ("cap", "lady", "youth", "cloak")]; f = min(860 / max(i.height for i in ims), 300 / max(i.width for i in ims) * 1.0)
for i, (im, n) in enumerate(zip(ims, ("cap 觀眾", "lady 觀眾", "youth 觀眾", "cloak 觀眾"))):
    f = min(860 / im.height, 310 / im.width); im = im.resize((int(im.width * f), int(im.height * f)), Image.LANCZOS); bg.alpha_composite(im, (60 + 320 * i + (320 - im.width) // 2, 1000 - im.height)); text(d, 220 + 320 * i, 1040, n.split()[1] + "一二三四"[i], 32)
for i, (k, n) in enumerate((("coin", "硬幣"), ("candle", "燭台"), ("mug", "酒杯"), ("goblet", "高腳杯"), ("lantern", "吊燈"))):
    im = get("folk", k); f = min(270 / im.height, 220 / im.width); im = im.resize((int(im.width * f), int(im.height * f)), Image.LANCZOS); cx = 190 + 255 * i
    bg.alpha_composite(im, (cx - im.width // 2, 1240 - im.height // 2)); text(d, cx, 1430, n, 32)
bg.convert("RGB").save(f"{S}/folk.jpg", quality=93)
