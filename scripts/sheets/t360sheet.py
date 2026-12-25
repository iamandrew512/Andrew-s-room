exec(open("/tmp/claude-0/s/317301363201/scratchpad/sheet.py").read().split("def character")[0])
D = "/tmp/claude-0/s/317301363201/scratchpad/t360/"; O = "/home/user/Andrew-s-room/renders/assets/"; TAN = (215, 190, 140, 255)
im = lambda n: Image.open(D + n + ".png").convert("RGBA")
ANG = ["側面", "側後", "背面", "側後", "側面", "側前", "正面", "側前"]
def canvas(h, t): c = Image.new("RGBA", (2000, h), TAN); text(ImageDraw.Draw(c), 1000, 70, t, 60); return c
def fit(i, w, h): f = min(w / i.width, h / i.height); return i.resize((int(i.width * f), int(i.height * f)), Image.LANCZOS)
def row(c, y, names, w, h, x0=150):
    for i, n in enumerate(names):
        q = fit(im(n), w, h); c.alpha_composite(q, (x0 + i * 228 + (228 - q.width) // 2, y + h - q.height))
def head_labels(c, y):
    for i, a in enumerate(ANG): text(ImageDraw.Draw(c), 150 + i * 228 + 114, y, a, 28)
c = canvas(1420, "頭部 360 度：閉嘴、張嘴"); head_labels(c, 150)
for r, (w, j, t) in enumerate((("da", 0, "達叔\n閉嘴"), ("da", 1, "達叔\n張嘴"), ("cai", 0, "小菜\n閉嘴"), ("cai", 1, "小菜\n張嘴"))):
    y = 180 + r * 300 + (0 if r < 2 else 20); row(c, y, [f"head_{w}_{j}_{a}" for a in range(0, 360, 45)], 250, 294); ImageDraw.Draw(c).multiline_text((85, y + 170), t, font=F(30), fill=INK, anchor="mm", align="center")
c.convert("RGB").save(O + "head_360.jpg", quality=92)
c = canvas(2560, "全身 360 度"); head_labels(c, 150)
for r, (w, t) in enumerate((("da", "達叔"), ("cai", "小菜"), ("cap", "觀眾一"), ("lady", "觀眾二"), ("youth", "觀眾三"), ("cloak", "觀眾四"))):
    row(c, 170 + r * 395, [f"body_{w}_{a}" for a in range(0, 360, 45)], 228, 390); text(ImageDraw.Draw(c), 85, 370 + r * 395, t, 32)
c.convert("RGB").save(O + "body_360.jpg", quality=92)
c = canvas(2300, "零件 360 度"); head_labels(c, 150)
for r, (w, t) in enumerate((("hat", "高帽"), ("jaw", "下巴\n會開合"), ("cape", "披風"), ("tails", "下襬"), ("torso", "身體"), ("hand", "手"), ("foot", "腳"), ("hair", "小菜\n頭髮"), ("scarf", "小菜\n圍巾"))):
    y = 180 + r * 234; row(c, y, [f"part_{w}_{a}" for a in range(0, 360, 45)], 215, 215); ImageDraw.Draw(c).multiline_text((85, y + 110), t, font=F(30), fill=INK, anchor="mm", align="center")
c.convert("RGB").save(O + "parts_360.jpg", quality=92)
c = Image.new("RGBA", (1600, 2090), TAN); d = ImageDraw.Draw(c); text(d, 800, 70, "用身體演情緒", 60)
for i, (n, t, q) in enumerate((("cai_look", "興奮", "「欸，你看！」"), ("cai_frozen", "愣住", "「咦？」"), ("cai_sad", "失落", "「我明明沒有失誤啊……」"), ("cai_puzzled", "想不通", "「為什麼差這麼多？」"),
    ("da_calm", "從容", "等大家聊完"), ("da_speak", "開口", "「欸，我有一招練超久的」"), ("da_offer", "亮硬幣", "大家看過來"), ("da_teach", "講道理", "「要先建立期待」"),
    ("lady_chat", "聊天", "「正開心」".strip("「」")), ("cap_brush", "敷衍", "「喔，還不錯啊」"), ("youth_lean", "被吸引", "靠近看"), ("cloak_shock", "震驚", "「怎麼可能！！」"))):
    x, y = i % 4 * 400, 120 + i // 4 * 655; q2 = fit(im("act_" + n), 440, 520); c.alpha_composite(q2, (x + max(0, (400 - q2.width) // 2), y)) if q2.width <= 400 else c.alpha_composite(fit(im("act_" + n), 400, 520), (x, y + 40))
    text(d, x + 200, y + 550, t, 38); text(d, x + 200, y + 598, q, 26)
c.convert("RGB").save(O + "acting.jpg", quality=92)
import os
os.makedirs(D + "o", exist_ok=True)
for i in range(84):
    c = Image.new("RGBA", (1080, 1000), TAN); c.alpha_composite(im(f"v/da_{i:03d}"), (0, 100)); c.alpha_composite(im(f"v/cai_{i:03d}"), (540, 100)); c.convert("RGB").save(D + f"o/{i:03d}.jpg", quality=95)
