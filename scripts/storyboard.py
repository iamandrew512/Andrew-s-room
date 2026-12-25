"""第 1 集分鏡草圖：沿用主場景，每段換構圖、姿勢與字幕，各出一張 1080x1920。

  python scripts/storyboard.py          # 需要 bpy 與 pillow；輸出到 renders/storyboard/
"""
import math
import os
import subprocess
import sys
import tempfile

import bpy
from mathutils import Matrix, Quaternion, Vector
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLEND = os.path.join(ROOT, "blend", "ep1_magician.blend")
OUT = os.path.join(ROOT, "renders", "storyboard")
TMP = tempfile.mkdtemp()
FONT = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc"
PPU, D = 150.0, 40.0
CREAM, DIM = (245, 232, 200), (168, 154, 122)


def P(px, py, y=0.0):
    k = (D + y) / D
    return Vector(((px - 540) / PPU * k, y, 6.4 + (960 - py) / PPU * k))


def load():
    bpy.ops.wm.open_mainfile(filepath=BLEND)
    bpy.context.scene.cycles.samples = 16


def named(*prefixes):
    return [o for o in bpy.data.objects if o.name.startswith(prefixes)]


def hide(*prefixes):
    for o in named(*prefixes):
        o.hide_render = True
        for c in o.children_recursive:
            c.hide_render = True


def move(objs, pivot, dx=0, dy=0, deg=0, scale=1.0, flip=False):
    """以畫面像素為單位平移；deg>0 往左傾（畫面平面內旋轉）。"""
    bpy.context.view_layer.update()
    t = Vector((dx / PPU, 0, -dy / PPU))
    s = Matrix.Diagonal((-scale if flip else scale, scale, scale, 1))
    m = (Matrix.Translation(pivot + t) @ Matrix.Rotation(math.radians(-deg), 4, "Y") @ s
         @ Matrix.Translation(-pivot))
    for o in objs:
        o.matrix_world = m @ o.matrix_world


def spectator(i, **kw):
    px, py = [(165, 1545), (400, 1668), (990, 1612)][i]
    move(named(f"aud{i}_"), P(px, py + 200, [-4.0, -2.6, -5.0][i]), **kw)


def turn(bone, deg):
    pb = bpy.data.objects["magician_rig"].pose.bones[bone]
    pb.rotation_mode = "QUATERNION"
    axis = pb.bone.matrix_local.to_3x3().inverted() @ Vector((0, 1, 0))
    pb.rotation_quaternion = Quaternion(axis, math.radians(deg))


def frame_on(px, py, height_px, w=1080, h=1920):
    """讓鏡頭對準設計座標 (px, py)，畫面高度涵蓋 height_px。"""
    sc = bpy.context.scene
    cam = sc.camera
    c = P(px, py)
    cam.location = (c.x, -D, c.z)
    cam.data.lens = 36.0 * D / (height_px / PPU)
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.resolution_percentage = 100


def render(name):
    raw, done = os.path.join(TMP, name + ".png"), os.path.join(TMP, name + "_p.png")
    bpy.context.scene.render.filepath = raw
    bpy.ops.render.render(write_still=True)
    subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "postprocess.py"), raw, done, "--no-title"],
                   check=True)
    return Image.open(done).convert("RGBA")


def font(size):
    return ImageFont.truetype(FONT, size, index=3)      # 繁體中文


def write(img, items):
    """items = [(文字, 字級, x, y, 顏色)]，帶柔和陰影。"""
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(sh)
    for text, size, x, y, _ in items:
        d.text((x, y + 4), text, font=font(size), fill=(8, 5, 2, 255), anchor="mm", stroke_width=6,
               stroke_fill=(8, 5, 2, 200))
    img = Image.alpha_composite(img, sh.filter(ImageFilter.GaussianBlur(10)))
    d = ImageDraw.Draw(img)
    for text, size, x, y, color in items:
        d.text((x, y), text, font=font(size), fill=color, anchor="mm")
    return img


def subtitle(*lines):
    y0 = 1450 - (len(lines) - 1) * 38        # 避開下方介面區
    return [(t, 52, 540, y0 + i * 76, CREAM) for i, t in enumerate(lines)]


def save(img, name):
    img.convert("RGB").save(os.path.join(OUT, name + ".png"))
    print("done", name, flush=True)


# ---------------------------------------------------------------- 各段
def shot1():
    halves = []
    for amazed in (True, False):
        load()
        if amazed:
            for i, deg in ((0, -9), (1, -9), (2, 9)):
                spectator(i, deg=deg, dy=-30)
        else:
            for o in named("card"):
                if o.type == "EMPTY":
                    hide(o.name)
            turn("upperarm.L", -30)
            turn("neck", 6)
            spectator(0, flip=True, deg=8, dy=20)       # 轉開頭
            spectator(1, deg=16, dy=40)                 # 低頭
            spectator(2, flip=True, deg=-10, dy=20)
        frame_on(540, 1150, 1180, 1080, 960)
        halves.append(render(f"s1_{amazed}"))
    img = Image.new("RGBA", (1080, 1920))
    img.paste(halves[0], (0, 0))
    img.paste(halves[1], (0, 960))
    ImageDraw.Draw(img).rectangle((0, 954, 1080, 966), fill=(10, 7, 3, 255))
    save(write(img, [("別人演", 76, 850, 300, CREAM), ("「哇！！」", 60, 850, 390, CREAM),
                     ("你演", 76, 850, 1090, CREAM), ("「再一次。」", 60, 850, 1180, DIM)]
               + [("同一個魔術，結果差這麼多？", 52, 540, 1450, CREAM)]), "1_兩種反應")


def box(name, px0, py0, px1, py1, depth, mat):
    me = bpy.data.meshes.new(name)
    v = [P(px0, py0, depth), P(px1, py0, depth), P(px1, py1, depth), P(px0, py1, depth)]
    me.from_pydata([tuple(p) for p in v], [], [(0, 1, 2, 3)])
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def shot2():
    load()
    hide("tree", "woods", "t_", "grass", "ground", "veil")
    ink, soft = bpy.data.materials["ground"], bpy.data.materials["ink"]
    # 室內：圓窗（原本的月亮加窗框）、吊燈、地板、桌子、椅背
    box("win_v", 600, 610, 622, 1260, 20, ink)
    box("win_h", 280, 924, 940, 946, 20, ink)
    n = 72
    for i in range(n):
        a, b = math.tau * i / n, math.tau * (i + 1) / n
        q = [P(610 + r * math.cos(t), 935 + r * math.sin(t), 20) for r, t in ((318, a), (350, a), (350, b), (318, b))]
        me = bpy.data.meshes.new("ring")
        me.from_pydata([tuple(p) for p in q], [], [(0, 1, 2, 3)])
        me.materials.append(ink)
        bpy.context.scene.collection.objects.link(bpy.data.objects.new("ring", me))
    box("cord", 196, -100, 204, 560, 2, ink)
    me = bpy.data.meshes.new("shade")
    me.from_pydata([tuple(P(*p, 2)) for p in ((170, 550), (230, 550), (310, 660), (90, 660))], [], [(0, 1, 2, 3)])
    me.materials.append(ink)
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("shade", me))
    box("floor", -200, 1722, 1300, 2100, 0.2, ink)
    box("table_top", 90, 1430, 560, 1462, -1.5, soft)
    for x in (130, 500):
        box(f"leg{x}", x, 1460, x + 26, 1900, -1.5, soft)
    for x0, x1 in ((20, 44), (1040, 1066)):
        box(f"chair{x0}", x0, 1420, x1, 1900, -1.0, soft)
    # 朋友坐在桌邊聊天，魔術師突然掏出一副牌
    spectator(0, dx=-20, dy=-40)
    spectator(1, dx=20, dy=-150, flip=True)
    spectator(2, dy=-40, flip=True)
    cards = [o for o in bpy.data.objects if o.type == "EMPTY" and o.name.startswith("card")]
    cards.sort(key=lambda o: o.name)
    for i, c in enumerate(cards):
        c.location = P(238 + i * 3, 850 - i * 9, -0.9 - i * 0.02)
        c.rotation_euler = (0, -0.5 + i * 0.03, 0)
    frame_on(540, 960, 1920)
    save(write(render("s2"), [("「又是那個愛玩牌的…」", 58, 540, 390, CREAM)]
               + subtitle("朋友聚會，你突然掏出一副牌，", "在他眼裡，你只是「那個愛玩牌的」。")), "2_聚會")


def shot3():
    load()
    for o in named("card"):
        if o.type == "EMPTY":
            hide(o.name)
    hide("aud")
    turn("upperarm.L", -34)
    turn("forearm.L", -16)
    frame_on(640, 800, 1500)
    save(write(render("s3"), [("威信", 300, 540, 420, CREAM)]
               + subtitle("觀眾在看到效果之前，", "就決定了要用什麼態度看你。")), "3_威信")


def shot4():
    load()
    hide("aud")
    for o in named("card"):
        if o.type == "EMPTY":
            hide(o.name)
    frame_on(330, 660, 2250)
    img = render("s4")
    panel = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(panel)
    d.rounded_rectangle((70, 300, 1010, 480), 24, fill=(20, 14, 7, 165), outline=(*DIM, 160), width=2)
    d.rounded_rectangle((70, 540, 1010, 800), 24, fill=(20, 14, 7, 215), outline=(*CREAM, 255), width=4)
    img = Image.alpha_composite(img, panel)
    img = write(img, [("✕  「我變個小東西給你看」", 54, 540, 390, DIM),
                      ("○  「這個我練很久，", 64, 540, 620, CREAM), ("你是第一批看到的」", 64, 540, 718, CREAM)]
                + subtitle("開演前，給一句真實的鋪陳。"))
    ImageDraw.Draw(img).line((210, 392, 880, 392), fill=DIM, width=5)
    save(img, "4_兩句台詞")


def shot5():
    load()
    hide("aud1_")
    spectator(0, dx=90, dy=-250, deg=-14, scale=1.35)
    spectator(2, dx=-120, dy=-230, deg=14, scale=1.35)
    frame_on(520, 960, 1720)
    save(write(render("s5"), [("接下來，值得專心看。", 78, 540, 330, CREAM)]
               + subtitle("不用吹牛，只要讓他知道這一點。")), "5_身體前傾")


def shot6():
    load()
    hide("aud")
    for o in named("card"):
        if o.type == "EMPTY":
            hide(o.name)
    turn("chest", -18)            # 行禮
    turn("neck", -10)
    turn("upperarm.L", -38)
    turn("upperarm.R", -14)
    frame_on(560, 800, 2300)
    save(write(render("s6"), [("你開場都說哪一句？", 84, 540, 330, CREAM), ("留言告訴我 ↓", 64, 540, 450, CREAM),
                              ("出處：Darwin Ortiz《Strong Magic》", 40, 540, 1470, CREAM)]), "6_留言與出處")


os.makedirs(OUT, exist_ok=True)
for fn in (shot1, shot2, shot3, shot4, shot5, shot6):
    fn()

sheet = Image.new("RGB", (3 * 540 + 40, 2 * (960 + 70) + 10), (0, 0, 0))
names = sorted(n for n in os.listdir(OUT) if n[0].isdigit())
for i, (n, sec) in enumerate(zip(names, ("0–5 秒", "5–15 秒", "15–27 秒", "27–45 秒", "45–54 秒", "54–60 秒"))):
    x, y = (i % 3) * 560, (i // 3) * 1040
    sheet.paste(Image.open(os.path.join(OUT, n)).resize((540, 960)), (x, y))
    ImageDraw.Draw(sheet).text((x + 270, y + 995), f"{i + 1}　{sec}", font=font(44), fill=CREAM, anchor="mm")
sheet.save(os.path.join(OUT, "sheet.jpg"), quality=90)
