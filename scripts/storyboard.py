"""第 1 集分鏡（9 鏡）：沿用已認可的 2.5D 剪影風格，以主場景 .blend 為素材重新佈景。

  python scripts/build_scene.py --blend blend/ep1_magician.blend
  python scripts/storyboard.py [鏡號 ...]      # 需要 bpy 與 pillow；輸出到 renders/storyboard/

座標都用 1080x1920 畫面像素：P(px, py, depth)，depth 越大越遠。
"""
import math
import os
import random
import subprocess
import sys
import tempfile

import bpy
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLEND = os.path.join(ROOT, "blend", "ep1_magician.blend")
OUT = os.path.join(ROOT, "renders", "storyboard")
TMP = tempfile.mkdtemp()
FONT = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc"
PPU, D = 150.0, 40.0
POSE = 1          # 0=動作前、1=動作後（動態分鏡在兩者間切換）
CREAM, DIM = (245, 232, 200), (190, 174, 138)


def P(px, py, y=0.0):
    k = (D + y) / D
    return Vector(((px - 540) / PPU * k, y, 6.4 + (960 - py) / PPU * k))


def R(px, y=0.0):
    return px / PPU * (D + y) / D


# ---------------------------------------------------------------- 幾何
def M_(name):
    return bpy.data.materials[name]


def emis(name, color, alpha=1.0):
    def lin(c):
        return ((c + 0.055) / 1.055) ** 2.4 if c > 0.04045 else c / 12.92
    if name in bpy.data.materials:
        return M_(name)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*[lin(c) for c in color], 1)
    out = nt.nodes["Material Output"].inputs["Surface"]
    if alpha < 1:
        tr, ms = nt.nodes.new("ShaderNodeBsdfTransparent"), nt.nodes.new("ShaderNodeMixShader")
        ms.inputs["Fac"].default_value = alpha
        nt.links.new(tr.outputs[0], ms.inputs[1])
        nt.links.new(e.outputs[0], ms.inputs[2])
        nt.links.new(ms.outputs[0], out)
    else:
        nt.links.new(e.outputs[0], out)
    return m


def mesh(name, verts, faces, mat):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def poly(pts, depth, mat, name="poly"):
    return mesh(name, [P(x, y, depth) for x, y in pts], [tuple(range(len(pts)))], mat)


def box(x0, y0, x1, y1, depth, mat):
    return poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], depth, mat, "box")


def disc(cx, cy, r, depth, mat, squash=1.0):
    return poly([(cx + r * math.cos(a), cy + r * squash * math.sin(a)) for a in np.linspace(0, math.tau, 48)[:-1]],
                depth, mat, "disc")


def tube(name, pts, radii, mat, seg=12, squash=1.0):
    verts, faces = [], []
    n, prev = len(pts), None
    for i, (p, r) in enumerate(zip(pts, radii)):
        t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        side = t.cross(Vector((0, 1, 0))).normalized() if prev is None else (prev - t * prev.dot(t)).normalized()
        prev = side
        up = t.cross(side).normalized()
        for j in range(seg):
            a = math.tau * j / seg
            verts.append(p + side * math.cos(a) * r + up * math.sin(a) * r * squash)
    for i in range(n - 1):
        for j in range(seg):
            a, b = i * seg + j, i * seg + (j + 1) % seg
            faces.append((a, b, b + seg, a + seg))
    faces += [tuple(range(seg))[::-1], tuple(range((n - 1) * seg, n * seg))]
    o = mesh(name, verts, faces, mat)
    o.data.shade_smooth()
    return o


def line(pts, widths, depth, mat, name="line"):
    return tube(name, [P(x, y, depth) for x, y in pts], [R(w, depth) for w in widths], mat)


# ---------------------------------------------------------------- 角色
def group(prefix):
    return [o for o in bpy.data.objects if o.name.startswith(prefix)]


def copy_objs(objs):
    out = []
    for o in objs:
        c = o.copy()
        bpy.context.scene.collection.objects.link(c)
        out.append(c)
    return out


def remove(objs):
    for o in objs:
        for c in list(o.children_recursive):
            bpy.data.objects.remove(c)
        bpy.data.objects.remove(o)


def copy_rig(rig):
    new = rig.copy()
    bpy.context.scene.collection.objects.link(new)
    for child in list(rig.children):
        c = child.copy()
        bpy.context.scene.collection.objects.link(c)
        c.parent = new
        c.matrix_parent_inverse = child.matrix_parent_inverse.copy()
    return new


def attach(o, rig, bone):
    b = rig.data.bones[bone]
    o.parent, o.parent_type, o.parent_bone = rig, "BONE", bone
    o.matrix_parent_inverse = (rig.matrix_world @ rig.pose.bones[bone].matrix
                               @ Matrix.Translation((0, b.length, 0))).inverted()


def drop(rig, *prefixes):
    for c in list(rig.children):
        if c.name.startswith(prefixes):
            bpy.data.objects.remove(c)


def make_apprentice(rig):
    """小菜：沒有高帽和披肩，頭比例大一點、翹髮、長圍巾、短外套。"""
    new = copy_rig(rig)
    bpy.context.view_layer.update()
    old_head = next(c for c in new.children if c.name.startswith("head_m"))
    head = old_head.copy()
    head.data = old_head.data.copy()
    head.name = "a_headbase"                    # 避免被下面的 drop() 一起清掉
    bpy.context.scene.collection.objects.link(head)
    c = P(622, 726)
    head.data.transform(Matrix.Translation(c) @ Matrix.Diagonal((1.06, 1.1, 1.1, 1)) @ Matrix.Translation(-c))
    drop(new, "cut", "head_m", "tophat", "hatband", "cape", "collar", "goatee", "tail", "hair", "veil", "chin", "nose", "lapel")
    attach(head, new, "head")
    ink, deep, cloth = M_("ink"), M_("ink_deep"), M_("cloth")

    def add(name, pts, radii, bone, mat=ink, **kw):
        o = tube(name, [P(*p) for p in pts], [R(r) for r in radii], mat, **kw)
        attach(o, new, bone)

    add("a_nose", [(578, 728, -.05), (556, 744, -.05), (548, 750, -.05)], (12, 7, 2), "head")
    add("a_chin", [(596, 768, -.05), (586, 788, -.05), (580, 794, -.05)], (18, 11, 3), "head")
    random.seed(11)
    for i in range(46):                     # 往上翹的亂髮
        a = math.radians(random.uniform(20, 185))
        x, y = 632 + 52 * math.cos(a), 714 - 60 * math.sin(a)
        dy = random.uniform(-.3, .3)
        add(f"a_hair{i}", [(x, y, dy), (x + 24 * math.cos(a) + 8, y - 26 * math.sin(a), dy),
                           (x + 30 * math.cos(a) + 30, y - 40 * math.sin(a) - 4, dy)], (10, 6, 0.5), "head", deep)
    add("a_scarf", [(610, 836, -.2), (648, 850, -.45), (690, 834, -.1)], (17, 22, 17), "chest", cloth)
    add("a_scarf_tail", [(678, 845, .2), (742, 900, .4), (772, 990, .5), (826, 1040, .5)], (15, 20, 17, 2), "chest", cloth)
    add("a_jacket", [(650, 880, 0), (658, 985, 0), (668, 1100, 0), (676, 1150, 0)], (50, 44, 48, 40), "spine", cloth, squash=0.6)
    return new


PIVOT = P(668, 1112)


def stand(rig, px, py, scale=1.0, depth=0.0, face_right=False, lean=0.0):
    """把角色的骨盆放到畫面 (px, py)。lean>0 上身往畫面左邊傾。"""
    k = (D + depth) / D
    turn = Matrix.Rotation(math.pi, 4, "Z") if face_right else Matrix()
    rig.matrix_world = (Matrix.Translation(P(px, py, depth)) @ Matrix.Rotation(math.radians(-lean), 4, "Y")
                        @ turn @ Matrix.Scale(scale * k, 4) @ Matrix.Translation(-PIVOT))
    bpy.context.view_layer.update()


def aim(rig, bone, px, py, depth=0.0):
    """在畫面平面內轉動骨頭，讓它指向 (px, py)。"""
    bpy.context.view_layer.update()
    pb = rig.pose.bones[bone]
    W = rig.matrix_world
    h, t, goal = W @ pb.head, W @ pb.tail, P(px, py, depth)
    cur = math.atan2(t.z - h.z, t.x - h.x)
    want = math.atan2(goal.z - h.z, goal.x - h.x)
    Mw = Matrix.Translation(h) @ Matrix.Rotation(cur - want, 4, "Y") @ Matrix.Translation(-h) @ W @ pb.matrix
    pb.matrix = W.inverted() @ Mw
    bpy.context.view_layer.update()


def screen(rig, bone, tail=False):
    pb = rig.pose.bones[bone]
    w = rig.matrix_world @ (pb.tail if tail else pb.head)
    k = (D + w.y) / D
    return 540 + w.x * PPU / k, 960 - (w.z - 6.4) * PPU / k


def arm(rig, side, elbow, wrist, fingers=None, depth=0.0):
    aim(rig, f"upperarm.{side}", *elbow, depth)
    aim(rig, f"forearm.{side}", *wrist, depth)
    if fingers:
        aim(rig, f"hand.{side}", *fingers, depth)


AUD_SRC = [((165, 1545, -4.0), 225), ((400, 1668, -2.6), 180), ((990, 1612, -5.0), 200)]


def friend(i, px, py, head_px, depth=0.4, face_right=True, lean=0.0, look=0.0):
    """朋友：i 選三種頭型；(px, py) 是頭的中心。"""
    (sx, sy, sd), h = AUD_SRC[i]
    objs = copy_objs(TEMPLATES[i])
    src = P(sx, sy, sd)
    s = R(head_px, depth) / R(h, sd)
    native_right = i < 2
    turn = Matrix.Rotation(math.pi, 4, "Z") if face_right != native_right else Matrix()
    pivot = Matrix.Translation((0, 0, -R(head_px, depth) * 1.6))
    base = P(px, py, depth)
    M = (Matrix.Translation(base) @ pivot @ Matrix.Rotation(math.radians(-lean), 4, "Y") @ pivot.inverted()
         @ Matrix.Rotation(math.radians(-look), 4, "Y") @ turn @ Matrix.Scale(s, 4) @ Matrix.Translation(-src))
    for o in objs:
        o.matrix_world = M @ TEMPLATE_M[o.name.split(".")[0]]
    return objs


def friend_arm(shoulder, elbow, hand, depth=0.1):
    ink = M_("audience")
    line([shoulder, elbow, hand], (24, 14, 9), depth, ink)
    hx, hy = hand
    dx, dy = hx - elbow[0], hy - elbow[1]
    base = math.atan2(dy, dx)
    for j, off in enumerate((-0.9, -0.3, 0.2, 0.7)):
        a = base + off
        line([(hx, hy), (hx + 34 * math.cos(a), hy + 34 * math.sin(a)),
              (hx + 62 * math.cos(a + .12), hy + 62 * math.sin(a + .12))], (7, 5, 1.5), depth - .02 * j, ink)


# ---------------------------------------------------------------- 佈景
TEMPLATES, TEMPLATE_M = {}, {}


def load():
    """載入主場景，回傳 (老達, 小菜)；清掉紙牌、薄紗與原本的觀眾。"""
    bpy.ops.wm.open_mainfile(filepath=BLEND)
    bpy.context.scene.cycles.samples = 16
    remove([o for o in bpy.data.objects if o.type == "EMPTY" and o.name.startswith("card")])
    remove([o for o in bpy.data.objects if o.name.startswith("veil")])
    bpy.context.view_layer.update()
    rig = bpy.data.objects["magician_rig"]
    cutwork(rig)
    bpy.context.view_layer.update()
    TEMPLATES.clear()
    TEMPLATE_M.clear()
    lib = bpy.data.collections.new("lib")           # 不連到場景，只當範本
    for i in range(3):
        objs = group(f"aud{i}_")
        TEMPLATES[i] = objs
        for o in objs:
            TEMPLATE_M[o.name] = o.matrix_world.copy()
            lib.objects.link(o)
            bpy.context.scene.collection.objects.unlink(o)
    return rig, make_apprentice(rig)


def noise2(h, w, seed, cells=6):
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), np.float32)
    amp = 1.0
    for c in (cells, cells * 2, cells * 4, cells * 8):
        im = Image.fromarray((rng.random((c * 2, c)) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
        acc += (np.asarray(im, np.float32) / 255 - 0.5) * amp
        amp *= 0.55
    return acc


X0, X1, Y0, Y1 = -1900, 2980, -1500, 3300      # 背景實際畫的範圍，鏡頭繞動也不露邊


def wide_grid():
    h, w = 1200, 1220
    return (np.linspace(X0, X1, w, dtype=np.float32)[None, :].repeat(h, 0),
            np.linspace(Y0, Y1, h, dtype=np.float32)[:, None].repeat(w, 1))


def noise_w(seed, cells=18):
    rng = np.random.default_rng(seed)
    acc, amp = np.zeros((1200, 1220), np.float32), 1.0
    for c in (cells, cells * 2, cells * 4, cells * 8):
        im = Image.fromarray((rng.random((c, c)) * 255).astype(np.uint8)).resize((1220, 1200), Image.BICUBIC)
        acc += (np.asarray(im, np.float32) / 255 - 0.5) * amp
        amp *= 0.55
    return acc


def paint(name, d, stops, cols, shade, depth, extra=None):
    img = np.stack([np.interp(d, stops, [c[i] for c in cols]) for i in range(3)], 2).astype(np.float32)
    img *= shade[..., None]
    if extra is not None:
        k, col = extra
        img = img * (1 - k[..., None]) + np.array(col, np.float32) * k[..., None]
    rgba = np.ones((*d.shape, 4), np.float32)
    rgba[..., :3] = np.clip(img, 0, 1)
    plane_image(name, rgba, X0, Y0, X1, Y1, depth)


def plane_image(name, rgba, x0, y0, x1, y1, depth):
    """把一張 numpy RGBA（上到下）貼成發光平面。"""
    h, w = rgba.shape[:2]
    bim = bpy.data.images.new(name, w, h, alpha=True)
    bim.pixels.foreach_set(np.ascontiguousarray(rgba[::-1]).astype(np.float32).ravel())
    bim.pack()
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    tx, e = nt.nodes.new("ShaderNodeTexImage"), nt.nodes.new("ShaderNodeEmission")
    tr, ms = nt.nodes.new("ShaderNodeBsdfTransparent"), nt.nodes.new("ShaderNodeMixShader")
    tx.image = bim
    nt.links.new(tx.outputs["Color"], e.inputs["Color"])
    nt.links.new(tx.outputs["Alpha"], ms.inputs["Fac"])
    nt.links.new(tr.outputs[0], ms.inputs[1])
    nt.links.new(e.outputs[0], ms.inputs[2])
    nt.links.new(ms.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
    pts = [P(x0, y1, depth), P(x1, y1, depth), P(x1, y0, depth), P(x0, y0, depth)]
    o = mesh(name, pts, [(0, 1, 2, 3)], m)
    uv = o.data.uv_layers.new(name="UVMap")
    for loop, c in zip(uv.data, [(0, 0), (1, 0), (1, 1), (0, 1)]):
        loop.uv = c
    return o


def tavern(gx=540, gy=980, window=True, warm=1.0, props=True, shelves=True):
    """酒館牆面：燭光暈在人物背後，拱窗、酒架、木樑。"""
    for o in list(bpy.context.scene.collection.objects):
        if o.name.startswith(("tree", "woods", "t_", "grass", "ground", "backdrop")):
            bpy.data.objects.remove(o)
    X, Y = wide_grid()
    d = np.hypot(X - gx, (Y - gy) * 0.8) + noise_w(1) * 170
    stops = [0, 360, 650, 950, 1250, 1700]
    cols = [(0.90, 0.82, 0.56), (0.76, 0.63, 0.38), (0.53, 0.41, 0.22), (0.33, 0.25, 0.13), (0.19, 0.14, 0.075),
            (0.09, 0.066, 0.036)]
    plank = (np.abs(((X + 40) % 150) - 75) > 72).astype(np.float32)
    paint("wall", d, stops, cols, 1 - plank * 0.05 + noise_w(2) * 0.34 + noise_w(3, 90) * 0.12, 9.0)
    ink, far = M_("ground"), emis("wall_far", (0.16, 0.125, 0.065), 0.6)
    if window:
        arch = [(120 + 105 * math.cos(a), 640 - 105 * math.sin(a)) for a in np.linspace(0, math.pi, 24)]
        frame = arch + [(15, 930), (225, 930)]
        line(frame + [frame[0]], [13] * (len(frame) + 1), 8.0, far)
        for k in range(-2, 5):                              # 菱格窗花
            for sg in (1, -1):
                seg = []
                for y in range(545, 931, 12):
                    x = 120 + sg * ((y - 545) * .55 - k * 70)
                    half = 98 if y > 640 else math.sqrt(max(98 ** 2 - (640 - y) ** 2, 0))
                    if abs(x - 120) < half:
                        seg.append((x, y))
                if len(seg) > 2:
                    line([seg[0], seg[-1]], (4, 4), 8.0, far)
    random.seed(3)
    for y in ((610, 770) if shelves else ()):               # 酒架
        box(820, y, 1100, y + 16, 8.0, far)
        x = 840
        while x < 1070:
            bw, bh = random.uniform(16, 30), random.uniform(48, 96)
            poly([(x, y), (x + bw * 2, y), (x + bw * 2, y - bh * .6), (x + bw * 1.3, y - bh * .75), (x + bw * 1.3, y - bh),
                  (x + bw * .7, y - bh), (x + bw * .7, y - bh * .75), (x, y - bh * .6)], 7.9, far)
            x += bw * 2 + random.uniform(10, 26)
    if props:
        foreground()
        line([(-60, 150), (1140, 205)], (44, 44), 3.0, ink)     # 木樑
        line([(120, 170), (-30, 420)], (22, 22), 3.0, ink)
        line([(970, 195), (1110, 430)], (22, 22), 3.0, ink)
        line([(860, 200), (860, 400)], (4, 4), 2.0, ink)        # 吊燈
        poly([(820, 400), (900, 400), (915, 480), (805, 480)], 2.0, ink)
        box(836, 414, 884, 466, 1.95, emis("flame_dim", (0.93, 0.78, 0.45)))


def fireplace(cx=170, base=1340):
    ink = M_("ground")
    box(cx - 230, base - 640, cx + 230, base - 590, 7.5, ink)
    poly([(cx - 190, base - 590), (cx + 190, base - 590), (cx + 150, base - 1000), (cx - 150, base - 1000)], 7.6, ink)
    for x in (cx - 205, cx + 135):
        box(x, base - 600, x + 70, base + 60, 7.5, ink)
    box(cx - 135, base - 590, cx + 135, base + 60, 7.7, emis("hearth", (0.93, 0.74, 0.40)))
    random.seed(5)
    for i in range(9):
        x = cx - 105 + i * 26
        h = random.uniform(150, 330)
        poly([(x - 34, base), (x + 34, base), (x + random.uniform(-22, 22), base - h)], 7.4 - i * .01,
             emis("fire", (0.99, 0.91, 0.60)))


def echo(src, px, py, scale=1.9, depth=6.5, alpha=0.20, name="echo"):
    """身後的巨大虛影（皮影戲的感覺）：複製角色或物件群，改半透明材質放到遠處。"""
    mat = emis(f"{name}_{alpha}", (0.11, 0.085, 0.045), alpha)
    bpy.context.view_layer.update()
    if isinstance(src, list):                       # 朋友（一群物件）
        objs = copy_objs(src)
        pivot = src[0].matrix_world @ (sum((v.co for v in src[0].data.vertices), Vector()) / len(src[0].data.vertices))
        tops, meshes = objs, objs
    else:                                           # 角色（骨架＋零件）
        rig = copy_rig(src)
        for b_ in src.pose.bones:
            rig.pose.bones[b_.name].matrix_basis = b_.matrix_basis.copy()
        pivot = src.matrix_world @ src.pose.bones["pelvis"].head
        tops, meshes = [rig], list(rig.children)
    for o in meshes:
        if o.type == "MESH":
            o.data = o.data.copy()
            o.data.materials.clear()
            o.data.materials.append(mat)
    k = (D + depth) / D
    M = Matrix.Translation(P(px, py, depth)) @ Matrix.Scale(scale * k, 4) @ Matrix.Translation(-pivot)
    for o in tops:
        o.matrix_world = M @ o.matrix_world


def void(cx, cy, tone=1.0, seed=8):
    """抽象背景：一圈舞台光，外面沉進黑色。"""
    for o in list(bpy.context.scene.collection.objects):
        if o.name.startswith(("tree", "woods", "t_", "grass", "ground", "backdrop", "wall")):
            bpy.data.objects.remove(o)
    X, Y = wide_grid()
    d = np.hypot(X - cx, Y - cy) + noise_w(seed) * 220
    paint("void", d, [0, 330, 600, 900, 1400],
          [(0.93 * tone, 0.85 * tone, 0.60 * tone), (0.76, 0.62, 0.36), (0.46, 0.35, 0.19), (0.20, 0.15, 0.08),
           (0.07, 0.052, 0.028)], 1 + noise_w(seed + 1, 60) * 0.3, 9.0)
    veil_cloth(150, -260, 330, 1500, 4.0, seed)


def cyl(px, py_bottom, height, radius, depth, mat, seg=28):
    """直立圓柱（有體積，鏡頭繞過去不會變紙片）。"""
    base, top = P(px, py_bottom, depth), P(px, py_bottom - height, depth)
    r = R(radius, depth)
    return tube("cyl", [base, base.lerp(top, 0.5), top], [r, r * 0.95, r * 0.93], mat, seg=seg)


def candle(px, py, depth=-1.3, s=1.0):
    ink = M_("ink")
    cyl(px, py + 6 * s, 14 * s, 56 * s, depth, ink)
    cyl(px, py, 92 * s, 17 * s, depth, emis("wax", (0.55, 0.45, 0.27)))
    fy = py - 92 * s
    f0 = P(px, fy - 4 * s, depth)
    tube("flame", [f0, P(px, fy - 30 * s, depth), P(px + 3 * s, fy - 76 * s, depth)],
         [R(8 * s), R(15 * s), R(1)], emis("flame", (1.0, 0.93, 0.62)), seg=16)
    for r, a in ((150, 0.012), (120, 0.014), (95, 0.018), (72, 0.022), (52, 0.028)):
        disc(px, fy - 34 * s, r * s, depth - .1 - r / 5000, emis(f"glow{r}", (1.0, 0.82, 0.42), a))


def mug(px, py, depth=-1.3, s=1.0, tilt=0.0):
    ink = M_("ink")
    parts = [cyl(px, py, 104 * s, 37 * s, depth, ink)]
    for yy in (22, 78):
        parts.append(cyl(px, py - yy * s, 9 * s, 39 * s, depth, emis("band", (0.30, 0.23, 0.12))))
    parts.append(line([(px + 34 * s, py - 86 * s), (px + 68 * s, py - 70 * s), (px + 66 * s, py - 36 * s),
                       (px + 36 * s, py - 22 * s)], [9 * s] * 4, depth, ink))
    if tilt:
        pivot = P(px, py, depth)
        turn = Matrix.Translation(pivot) @ Matrix.Rotation(math.radians(tilt), 4, "Y") @ Matrix.Translation(-pivot)
        for o in parts:
            o.data.transform(turn)


def slab(name, x0, x1, y0, y1, z0, z1, mat):
    v = [Vector((x, y, z)) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
    return mesh(name, v, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], mat)


def table(top=1340, depth=-1.0):
    z = P(540, top, depth).z
    y0, y1 = depth - 0.9, depth + 0.6
    slab("tabletop", -12, 12, y0, y1, z - 0.3, z, emis("table_top", (0.105, 0.078, 0.040)))
    slab("tablebody", -11.5, 11.5, y0 + 0.25, y1 - 0.2, -5, z - 0.3, M_("ground"))
    slab("rim", -12, 12, y0 - 0.03, y0, z - 0.05, z, emis("table_rim", (0.46, 0.36, 0.19)))
    for i in range(-10, 11):
        x = i * 1.25
        slab("seam", x, x + 0.03, y0 + 0.2, y0 + 0.25, -5, z - 0.3, emis("seam", (0.085, 0.065, 0.034)))


def twig(px, py, ang, length, width, depth, levels, mat, name, pivot):
    """扭曲的枝條，末端帶葉。"""
    pts, a = [(px, py)], ang
    for _ in range(4):
        a += random.uniform(-0.45, 0.45)
        px, py = px + math.cos(a) * length / 4, py + math.sin(a) * length / 4
        pts.append((px, py))
    o = line(pts, [width * (1 - 0.18 * i) for i in range(5)], depth, mat, name)
    o["pivot"] = pivot
    if levels:
        for _ in range(3):
            i = random.choice((2, 3, 4))
            twig(*pts[i], a + random.choice((-1, 1)) * random.uniform(0.4, 1.0), length * 0.62, width * 0.5, depth,
                 levels - 1, mat, name, pivot)
    else:
        for i in (1, 2, 3, 4):
            x, y = pts[i]
            b = a + random.choice((-1, 1)) * random.uniform(0.5, 1.2)
            L, w = random.uniform(30, 52), random.uniform(7, 12)
            c, sn = math.cos(b), math.sin(b)
            leaf = [(0, 0), (L * .35, w), (L * .7, w * .7), (L, 0), (L * .7, -w * .7), (L * .35, -w)]
            q = poly([(x + u * c - v * sn, y + u * sn + v * c) for u, v in leaf], depth - .01, mat, name)
            q["pivot"] = pivot


def branches(corners, depth=-5.5, seed=31):
    """前景的枯枝剪影：corners = [(起點x, 起點y, 角度deg, 長度)]，會隨風微微擺動。"""
    random.seed(seed)
    for k, (x, y, deg, length) in enumerate(corners):
        twig(x, y, math.radians(deg), length, 17, depth - k * .3, 2, M_("ground"), f"sway{k}", tuple(P(x, y, depth)))


def veil_cloth(x0, y0, width, height, depth, seed=1, alpha=0.30):
    """半透明薄紗，由上垂下，下緣破碎。"""
    random.seed(seed)
    nu, nv = 26, 30
    ph = random.uniform(0, 6)
    verts, faces = [], []
    ragged = [random.uniform(0, 130) for _ in range(nu + 1)]
    for j in range(nv + 1):
        v = j / nv
        for i in range(nu + 1):
            u = i / nu
            x = x0 + u * width * (0.75 + 0.5 * v) + 26 * math.sin(v * 5 + ph) * v
            y = y0 + v * (height - ragged[i])
            verts.append(P(x, y, depth + 0.35 * math.sin(u * 17 + v * 2)))
    for j in range(nv):
        for i in range(nu):
            a = j * (nu + 1) + i
            faces.append((a, a + 1, a + nu + 2, a + nu + 1))
    o = mesh("swayveil", verts, faces, emis(f"gauze{alpha}", (0.20, 0.15, 0.075), alpha))
    o["pivot"] = tuple(P(x0 + width / 2, y0, depth))


def diamond(cx, cy, r, y, mat, name):
    return mesh(name, [Vector((cx, y, cy + r * 1.7)), Vector((cx + r, y, cy)), Vector((cx, y, cy - r * 1.7)),
                       Vector((cx - r, y, cy))], [(0, 1, 2, 3)], mat)


def cutwork(rig):
    """老達披肩與朋友披肩上的鏤空刻紋（像紙雕透光）。"""
    glow = emis("cutwork", (0.62, 0.49, 0.27))
    for row, (py, n, r) in enumerate(((962, 7, .035), (925, 6, .022))):
        for i in range(n):
            f = i / (n - 1) * 2 - 1
            c = P(655 + f * 78, py + abs(f) * 14)
            for y in (-0.98, 0.98):
                attach(diamond(c.x, c.z, r, y * (1 - .25 * abs(f)), glow, "cut"), rig, "chest")
    for i, ((sx, sy, sd), hpx) in enumerate(AUD_SRC):
        c, h = P(sx, sy, sd), R(hpx, sd)
        for k in range(9):
            f = k / 8 * 2 - 1
            for tag, side in (("f", -1), ("b", 1)):
                y = c.y + side * h * 0.70 * math.sqrt(1 - 0.55 * f * f)
                diamond(c.x + f * h * 0.72, c.z - h * (1.62 - 0.10 * abs(f)), h * (.035 if k % 2 else .022), y, glow,
                        f"aud{i}_cut{k}{tag}")


def foreground():
    """靠近鏡頭的枯枝與薄紗，鏡頭一動就有遠近感。"""
    branches([(-170, 90, 24, 430), (1250, 150, 172, 330)])
    veil_cloth(-190, -250, 330, 1250, 3.4, 5)
    veil_cloth(930, -250, 300, 1000, 4.2, 9, 0.24)


def coin(px, py, r, depth):
    """零件都以 coin 開頭命名，動畫才找得到它、讓它消失。"""
    before = set(bpy.data.objects.keys())
    disc(px, py, r, depth, emis("coin_rim", (0.42, 0.31, 0.12)))
    disc(px, py, r * .84, depth - .02, emis("coin", (0.96, 0.83, 0.45)))
    disc(px, py, r * .5, depth - .04, emis("coin_in", (0.78, 0.62, 0.28)))
    for i, k in enumerate(sorted(set(bpy.data.objects.keys()) - before)):
        bpy.data.objects[k].name = f"coin_part{i}"


def big_hand(master, fist=False, ox=0.0, oy=0.0, s=1.0, depth=-2.0):
    """手部特寫。第 2、6 鏡共用同一角度；老達有排釦袖口，小菜是破布袖。"""
    ink, deep, cloth = M_("ink"), M_("ink_deep"), M_("cloth")

    def T(x, y):
        return 540 + (x - 540) * s + ox, 960 + (y - 960) * s + oy

    def seg(pts, widths, d=depth, mat=ink):
        line([T(*p) for p in pts], [w * s for w in widths], d, mat)

    def knob(x, y, r, d=depth):
        seg([(x - 1, y), (x, y), (x + 1, y)], (r * .5, r, r * .5), d - .02, deep)

    seg([(1240, 1520), (990, 1340), (800, 1210)], (74, 52, 38))
    knob(790, 1205, 54)
    if master:
        seg([(1300, 1570), (1060, 1400), (935, 1315)], (150, 112, 92), depth - .1, cloth)
        for k in range(3):
            disc(*T(985 + k * 52, 1430 + k * 34), 17 * s, depth - .4, emis("button", (0.55, 0.43, 0.22)))
    else:
        seg([(1300, 1570), (1070, 1400)], (128, 92), depth - .1, cloth)
        for k in range(6):
            seg([(1080 - k * 8, 1330 + k * 28), (1000 - k * 10, 1300 + k * 30)], (20, 1), depth - .15, cloth)
    opened = [[(640, 1070), (505, 955), (400, 885), (318, 850)], [(600, 1090), (440, 1030), (320, 985), (228, 978)],
              [(590, 1125), (430, 1120), (310, 1112), (218, 1128)], [(620, 1160), (500, 1205), (412, 1230), (338, 1262)],
              [(740, 1120), (715, 975), (670, 885), (648, 798)]]
    closed = [[(640, 1065), (535, 985), (560, 1075), (640, 1100)], [(605, 1085), (492, 1030), (525, 1118), (612, 1135)],
              [(592, 1120), (482, 1085), (520, 1165), (610, 1170)], [(615, 1155), (520, 1145), (556, 1212), (640, 1205)],
              [(740, 1120), (690, 1010), (600, 1015), (540, 1060)]]
    if fist:
        seg([(790, 1200), (700, 1140), (610, 1110)], (48, 100, 82))
    else:
        seg([(790, 1200), (690, 1140), (590, 1105)], (48, 104, 86))
    for f, ch in enumerate(closed if fist else opened):
        front = 0.75 if fist else 0.0
        for k in range(3):
            d = depth - .05 * f - front * (k + 1) / 3
            seg([ch[k], ((ch[k][0] + ch[k + 1][0]) / 2, (ch[k][1] + ch[k + 1][1]) / 2), ch[k + 1]],
                (31 - k * 6, 24 - k * 5, 22 - k * 5), d)
            knob(*ch[k], 36 - k * 7, d)


def fog(y, height, alpha, depth, seed):
    w, h = 540, 160
    rng = np.random.default_rng(seed)
    soft = Image.fromarray((rng.random((3, 9)) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
    a = np.clip(np.asarray(soft, np.float32) / 255 * 0.8 + 0.25, 0, 1) * np.sin(np.linspace(0, math.pi, h))[:, None] ** 1.5
    rgba = np.zeros((h, w, 4), np.float32)
    rgba[..., :3] = (0.78, 0.69, 0.47)
    rgba[..., 3] = a * alpha
    plane_image(f"fog{seed}", rgba, -270, y - height / 2, 1350, y + height / 2, depth)


def lantern(px, py, depth):
    ink = M_("ink")
    line([(px, py - 74), (px, py - 36)], (3, 3), depth, ink)
    poly([(px - 36, py - 36), (px + 36, py - 36), (px + 22, py - 58), (px - 22, py - 58)], depth, ink)
    box(px - 27, py - 36, px + 27, py + 38, depth, emis("lamp", (1.0, 0.88, 0.52)))
    for x in (-28, 0, 28):
        line([(px + x, py - 36), (px + x, py + 40)], (4, 4), depth - .03, ink)
    box(px - 34, py + 36, px + 34, py + 50, depth - .02, ink)
    for r, a in ((190, 0.022), (150, 0.026), (115, 0.032), (85, 0.04), (60, 0.05)):
        disc(px, py, r, depth - .2 - r / 5000, emis(f"glow{r}", (1.0, 0.82, 0.42), a))


# ---------------------------------------------------------------- 出圖與字幕
def render(name, frame=None):
    sc = bpy.context.scene
    if frame:                                   # (中心x, 中心y, 畫面涵蓋高度)：推近
        cx, cy, hpx = frame
        c = P(cx, cy)
        sc.camera.location = (c.x, -D, c.z)
        sc.camera.data.lens = 36.0 * D / (hpx / PPU)
    raw, done = os.path.join(TMP, name + ".png"), os.path.join(TMP, name + "_p.png")
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1080, 1920, 100
    sc.render.filepath = raw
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
        d.text((x, y + 4), text, font=font(size), fill=(8, 5, 2, 255), anchor="mm", stroke_width=7,
               stroke_fill=(8, 5, 2, 215))
    img = Image.alpha_composite(img, sh.filter(ImageFilter.GaussianBlur(9)))
    d = ImageDraw.Draw(img)
    for text, size, x, y, color in items:
        d.text((x, y), text, font=font(size), fill=color, anchor="mm")
    return img


def subs(*lines, y=1450):
    return [(t, 50, 540, y + i * 72, CREAM) for i, t in enumerate(lines)]


def save(img, name):
    img.convert("RGB").save(os.path.join(OUT, name + ".png"))
    print("done", name, flush=True)


# ---------------------------------------------------------------- 九鏡
def shot1():
    master, xc = load()
    remove([*master.children, master])
    tavern(470, 1000)
    stand(xc, 930, 1350, 0.66, 0.5)
    for i, (x, y) in enumerate(((250, 760), (760, 700))):
        ghost = friend(i, x, y, 300, depth=6.5, face_right=i == 0)
        for o in ghost:
            o.data = o.data.copy()
            o.data.materials.clear()
            o.data.materials.append(emis("ghost", (0.11, 0.085, 0.045), 0.16))
    arm(xc, "L", (880, 1270), (800, 1320))
    arm(xc, "R", (990, 1260), (900, 1330))
    friend(0, 165, 1100, 185, lean=-8 if POSE else 6)
    friend(1, 420, 1045 - 24 * POSE, 165, depth=1.2, face_right=False, lean=4 if POSE else -8)
    friend(2, 665, 1110, 180, face_right=False, lean=8 if POSE else -6)
    table()
    candle(430, 1345)
    mug(255, 1300 + 45 * (1 - POSE), tilt=-24 * POSE)
    mug(580, 1300 + 45 * (1 - POSE), tilt=26 * POSE)
    mug(760, 1348)
    friend_arm((230, 1330), (300, 1290), (262, 1250), -1.25)
    save(write(render("s1"), [("哈哈哈！", 46, 300, 800, DIM), ("然後咧？", 46, 610, 760, DIM)]
               + subs("酒館裡，一桌朋友聊得正開心。")), "1_酒館")


def shot2():
    master, xc = load()
    remove([*master.children, master, *xc.children, xc])
    void(500, 1000, tone=0.95)
    friend(0, 150, 1420, 210, depth=2.5, face_right=POSE == 1, look=8)
    friend(1, 420, 1500, 190, depth=3.0, face_right=POSE == 1, look=14)
    big_hand(master=False, oy=-20, fist=not POSE)
    coin(655, 1108, 50, -2.75)
    save(write(render("s2"), [("「欸，你看！」", 96, 540, 330, CREAM), ("？", 70, 300, 1240, DIM)]
               + subs("大家才剛轉頭，硬幣就不見了。", y=1600)), "2_欸你看")


def shot3():
    master, xc = load()
    remove([*master.children, master])
    tavern(760, 1060, window=False, warm=0.95)
    stand(xc, 800, 1350, 0.80, 0.3)
    if POSE:
        aim(xc, "neck", 610, 1070)
        aim(xc, "head", 590, 1140)
    arm(xc, "L", (720, 1280), (620, 1270), (560, 1262))
    arm(xc, "R", (870, 1290), (780, 1340))
    friend(0, 60, 1100, 185, lean=-4)
    friend(1, 215, 1035, 165, depth=1.2, face_right=not POSE, lean=-3)
    friend(2, 345, 1105, 180, face_right=not POSE, lean=2, look=-4)
    echo(xc, 470, 1190, scale=1.8, alpha=0.15)
    table()
    candle(250, 1345)
    mug(110, 1350)
    mug(430, 1350)
    save(write(render("s3", frame=(575, 1110, 1400)), [("「喔，還不錯啊。」", 56, 320, 620, CREAM),
                              ("（我明明沒有失誤啊……）", 46, 700, 800, DIM)]
               + subs("大家繼續聊。")), "3_還不錯")


def seated_pair(master, xc, lean=0.0):
    stand(master, 640, 1370, 0.84, 0.6, lean=lean)
    stand(xc, 975, 1350, 0.60, 0.2)
    arm(xc, "L", (930, 1270), (860, 1320))
    arm(xc, "R", (1020, 1270), (950, 1340))


def shot4():
    master, xc = load()
    tavern(150, 1150, window=False, warm=1.06, shelves=False)
    fireplace(150)
    seated_pair(master, xc)
    if POSE:
        arm(master, "L", (525, 1210), (430, 1170), (395, 1145))
    else:
        arm(master, "L", (545, 1225), (440, 1300), (400, 1302))
    arm(master, "R", (720, 1225), (600, 1310), (555, 1312))
    friend(0, 120, 1105, 180, lean=6 if POSE else -6)
    friend(1, 300, 1040, 160, depth=1.4, face_right=not POSE, lean=-6)
    friend(2, 835, 1140, 170, depth=0.2, face_right=False, lean=4)
    echo(master, 700, 1090, scale=1.75, alpha=0.17)
    table()
    candle(300, 1345)
    mug(120, 1348)
    mug(730, 1348)
    mug(890, 1352)
    save(write(render("s4"), [("過幾天，小菜跟老達去聚會。", 46, 540, 330, DIM),
                              ("老達不急，等大家聊完才開口：", 46, 540, 400, DIM)]
               + subs("「欸，我有一招練超久的，", "你們幫我看一下。」")), "4_老達開口")


def shot5():
    master, xc = load()
    tavern(470, 1150, warm=1.04)
    seated_pair(master, xc, lean=9 * POSE)
    arm(master, "L", (505, 1205), (455, 1165), (425, 1130))
    arm(master, "R", (715, 1230), (600, 1270), (520, 1235))
    friend(0, 165 - 70 * (1 - POSE), 1140, 215, depth=-0.2, lean=-19 * POSE)
    friend(1, 320 - 60 * (1 - POSE), 1015, 165, depth=1.5, lean=-12 * POSE, look=-6)
    friend(2, 815 + 70 * (1 - POSE), 1125, 200, depth=0.1, face_right=False, lean=18 * POSE)
    echo(master, 760, 1230, scale=1.6, alpha=0.18)
    table()
    candle(470, 1345, s=1.15)
    mug(100, 1352 - 50 * (1 - POSE))
    mug(690, 1352 - 50 * (1 - POSE))
    mug(860, 1354)
    coin(430, 1122, 30, -1.6)
    img = render("s5", frame=(505, 1140, 1520))
    save(write(img, subs("酒杯放下，椅子拉近。", y=1520)), "5_靠過來")


def shot6():
    master, xc = load()
    remove([*xc.children, xc, *master.children, master])
    void(520, 960, tone=1.0, seed=14)
    big_hand(master=True, oy=-20, fist=not POSE)
    coin(655, 1108, 50, -2.75)
    save(write(render("s6"), subs("硬幣握進手裡。打開，不見了。", y=1520)), "6_不見了")


def shot7():
    master, xc = load()
    tavern(520, 940)
    stand(master, 630, 1370, 0.84, 0.8)
    arm(master, "L", (525, 1195), (430, 1135), (390, 1120))
    arm(master, "R", (720, 1225), (610, 1300), (570, 1305))
    stand(xc, 960, 1340, 0.66, -0.1, lean=-4)
    aim(xc, "head", 950, 940)
    arm(xc, "L", (905, 1220), (880, 1110), (890, 1075))
    arm(xc, "R", (1030, 1250), (970, 1340))
    if POSE:
        friend(0, 130, 1095, 190, lean=26, look=-10)
        friend(1, 350, 970, 165, depth=1.4, face_right=False, lean=-20, look=12)
        friend(2, 830, 1085, 170, depth=0.3, face_right=False, lean=-24, look=8)
        arms = [((85, 1270), (40, 1080), (150, 895)), ((190, 1270), (300, 1100), (260, 925)),
                ((300, 1150), (230, 960), (285, 790)), ((880, 1250), (980, 1080), (905, 880))]
    else:
        arm(master, "L", (525, 1195), (430, 1135), (390, 1120))
        friend(0, 140, 1110, 190, lean=-8)
        friend(1, 350, 1030, 165, depth=1.4, lean=-6)
        friend(2, 840, 1120, 170, depth=0.3, face_right=False, lean=8)
        arms = [((85, 1290), (60, 1400), (170, 1440)), ((190, 1290), (250, 1400), (300, 1440)),
                ((300, 1250), (260, 1400), (330, 1440)), ((880, 1290), (920, 1400), (860, 1440))]
    for a_, d_ in zip(arms, (0.1, 0.1, 1.0, 0.15)):
        friend_arm(*a_, d_)
    table()
    candle(430, 1345)
    mug(200, 1310 + 40 * (1 - POSE), tilt=-96 * POSE)
    mug(680, 1270 + 78 * (1 - POSE), tilt=-30 * POSE)
    if POSE:
        spill = emis("spill", (0.55, 0.43, 0.22), 0.85)
        disc(95, 1352, 80, -1.45, spill, 0.14)
        for x, y, r in ((135, 1250, 11), (100, 1285, 8), (165, 1215, 7), (60, 1310, 10)):
            disc(x, y, r, -1.5, spill)
    echo(master, 720, 1130, scale=1.75, alpha=0.18)
    img = render("s7", frame=(545, 1010, 1780))
    words = [("「哇！怎麼可能！！」", 84, 540, 420, CREAM), ("？", 130, 990, 850, CREAM)] if POSE else []
    save(write(img, words + subs("小菜愣住：", "「咦？這招我不是也變過嗎？」")), "7_怎麼可能")


def road(master, xc, mx, xx, close=False):
    """霧中小路，兩人提燈往左走。"""
    for o in list(bpy.context.scene.collection.objects):
        if o.name.startswith(("tree_big",)):
            bpy.data.objects.remove(o)
    bpy.data.objects.remove(bpy.data.objects["backdrop"])
    X, Y = wide_grid()
    d = np.hypot(X - 640, (Y - 860) * 0.86) + noise_w(41) * 260
    dm = np.hypot(X - 640, Y - 860)
    paint("sky", d, [0, 320, 600, 950, 1350, 1900],
          [(0.88, 0.84, 0.62), (0.80, 0.71, 0.46), (0.62, 0.50, 0.29), (0.42, 0.32, 0.17), (0.24, 0.18, 0.09),
           (0.12, 0.09, 0.05)], 1 + noise_w(42) * 0.5 + noise_w(43, 70) * 0.12, 34.0,
          extra=(np.clip((300 - dm) / 22, 0, 1) * 0.9, (0.93, 0.90, 0.72)))
    branches([(-190, 200, 12, 430), (1260, 110, 166, 430), (-120, 1900, -58, 330), (1210, 1910, -122, 300)], seed=52)
    z = P(0, 1748, 0).z
    slab("roadbed", -40, 40, -14, 33, z - 8, z, emis("road", (0.085, 0.064, 0.032)))
    stand(master, mx, 1220, 0.86, 0.0)
    stand(xc, xx, 1330, 0.70, -0.5)
    for rig, x, y, s in ((master, mx, 1220, 0.86), (xc, xx, 1330, 0.70)):
        d = 0.0 if rig is master else -0.5
        front, back = ("L", "R") if POSE else ("R", "L")
        aim(rig, f"thigh.{front}", x - 90 * s, y + 250 * s, d)
        aim(rig, f"shin.{front}", x - 150 * s, y + 560 * s, d)
        aim(rig, f"thigh.{back}", x + 80 * s, y + 250 * s, d)
        aim(rig, f"shin.{back}", x + 190 * s, y + 530 * s, d)
    arm(master, "L", (mx - 130, 1110), (mx - 210, 1105), (mx - 240, 1112))
    echo(master, mx + 400, 1010, scale=1.9, depth=12.0, alpha=0.20)
    hx, hy = screen(master, "hand.L", tail=True)
    lantern(hx, hy + 70, -1.0)
    fog(1420, 560, 0.42, 5.0, 21)
    fog(1640, 420, 0.26, 1.5, 22)
    fog(1800, 420, 0.26, -2.5, 23)
    return hx, hy


def shot8():
    master, xc = load()
    road(master, xc, 430, 790)
    aim(xc, "neck", 720, 1090, -0.5)
    aim(xc, "head", 700, 1140, -0.5)
    arm(xc, "L", (730, 1270), (690, 1350), (680, 1385), -0.5)
    arm(xc, "R", (850, 1270), (830, 1380), depth=-0.5)
    aim(master, "head", 450, 580)
    save(write(render("s8"), [("小菜：「同一招，為什麼差這麼多？」", 48, 540, 300, CREAM),
                              ("老達：「你開始的時候，他們知道嗎？」", 48, 540, 380, CREAM),
                              ("小菜：「……他們在聊天。」", 48, 540, 460, DIM)]
               + subs("老達：「對啊，他們都還沒準備好，", "你就變完了。」")), "8_回家路上")


def shot9():
    master, xc = load()
    xx = 640 + 110 * (1 - POSE)
    road(master, xc, 380, xx)
    if POSE:                                        # 不自覺往老達靠近一步
        aim(xc, "spine", xx - 28, 1200, -0.5)
        aim(xc, "head", xx - 95, 960, -0.5)
    arm(xc, "L", (xx - 80, 1255), (xx - 130, 1240 + 90 * (1 - POSE)), depth=-0.5)
    arm(xc, "R", (xx + 60, 1280), (xx + 50, 1390), depth=-0.5)
    img = render("s9", frame=(470, 990, 1560))
    save(write(img, [("老達：「要先在他們心裡建立期待，」", 46, 540, 290, DIM),
                     ("觀眾有了期待，", 112, 540, 430, CREAM), ("自然就會靠過來。", 112, 540, 570, CREAM),
                     ("觀念取自 Darwin Ortiz《Strong Magic》", 36, 540, 1490, CREAM)]), "9_靠過來")


SHOTS = [(shot1, "1　0–4 秒"), (shot2, "2　4–10 秒"), (shot3, "3　10–16 秒"), (shot4, "4　16–25 秒"),
         (shot5, "5　25–30 秒"), (shot6, "6　30–35 秒"), (shot7, "7　35–41 秒"), (shot8, "8　41–51 秒"),
         (shot9, "9　51–58 秒")]


def sheet():
    canvas = Image.new("RGB", (3 * 540 + 40, 3 * (960 + 80) - 10), (0, 0, 0))
    names = sorted(n for n in os.listdir(OUT) if n[0].isdigit() and n.endswith(".png"))
    for i, (n, (_, label)) in enumerate(zip(names, SHOTS)):
        x, y = (i % 3) * 560, (i // 3) * 1040
        canvas.paste(Image.open(os.path.join(OUT, n)).resize((540, 960), Image.LANCZOS), (x, y))
        ImageDraw.Draw(canvas).text((x + 270, y + 995), label, font=font(44), fill=CREAM, anchor="mm")
    canvas.save(os.path.join(OUT, "sheet.jpg"), quality=90)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    picks = [int(a) for a in sys.argv[1:]] or range(1, 10)
    if not sys.argv[1:]:
        for n in os.listdir(OUT):
            os.remove(os.path.join(OUT, n))
    for i in picks:
        SHOTS[i - 1][0]()
    if len([n for n in os.listdir(OUT) if n.endswith(".png")]) == 9:
        sheet()
