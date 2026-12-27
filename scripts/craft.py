"""做工：紙雕輪廓、半透明布料、車工道具、羊皮紙燈幕與電影質感收尾。

衣服和頭都用平滑曲線剪出輪廓，再前後疊幾層，人物用同一條輪廓鼓成立體雕塑，再打燭光與背光。
座標沿用 storyboard 的設計像素（角色原始站姿、面向左）。
"""
import math
import random

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.geometry import delaunay_2d_cdt
from PIL import Image, ImageFilter

import storyboard as sb


# ---------------------------------------------------------------- 材質
CANDLE, BACK = Vector((-.4, -4.6, 5.2)), Vector((0, 5.5, 8.6))       # 燭光（前方偏低）、背光


def figure(name="silhouette", base=(.40, .27, .135), key=.20, rim=.55, floor=.006):
    """人物與道具：暗部近黑，燭光帶出起伏，背光沿著邊緣勾一圈。"""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    N, K = nt.nodes.new, nt.links.new

    def calc(op, a, b=None, c=None):
        n = N("ShaderNodeMath")
        n.operation = op
        for i, v in enumerate((a, b, c)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            elif v is not None:
                K(v, n.inputs[i])
        return n.outputs[0]

    geo = N("ShaderNodeNewGeometry")

    def toward(pos):
        sub, nrm, dot, ln = (N("ShaderNodeVectorMath") for _ in range(4))
        sub.operation, nrm.operation, dot.operation, ln.operation = "SUBTRACT", "NORMALIZE", "DOT_PRODUCT", "LENGTH"
        sub.inputs[0].default_value = pos
        K(geo.outputs["Position"], sub.inputs[1])
        K(sub.outputs[0], nrm.inputs[0])
        K(sub.outputs[0], ln.inputs[0])
        K(nrm.outputs[0], dot.inputs[0])
        K(geo.outputs["Normal"], dot.inputs[1])
        return dot.outputs["Value"], ln.outputs["Value"]

    d1, l1 = toward(CANDLE)
    d2, _ = toward(BACK)
    front = calc("POWER", calc("MAXIMUM", calc("MULTIPLY_ADD", d1, .8, .2), 0.0), 1.5)
    front = calc("DIVIDE", calc("MULTIPLY", front, key), calc("ADD", 1.0, calc("POWER", calc("DIVIDE", l1, 5.0), 2.0)))
    lw = N("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = .5
    edge = calc("MULTIPLY", calc("POWER", lw.outputs["Facing"], 3.2), calc("MAXIMUM", calc("MULTIPLY_ADD", d2, .75, .25), 0.0))
    ao = N("ShaderNodeAmbientOcclusion")
    ao.samples, ao.inputs["Distance"].default_value = 4, .45
    shade = calc("POWER", ao.outputs["AO"], 1.6)
    tot = calc("ADD", calc("MULTIPLY", calc("ADD", front, calc("MULTIPLY", edge, rim)), shade), floor)
    e = N("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*base, 1)
    K(tot, e.inputs["Strength"])
    K(e.outputs[0], N("ShaderNodeOutputMaterial").inputs["Surface"])
    return m


def black(name="silhouette", tone=1.0):
    return figure()


def skin():
    return figure("silhouette_skin", (.52, .36, .19), .30, .6, .008)


def sheer(alpha=.6, name="sheer"):
    return sb.emis(f"{name}{alpha}", (.115, .083, .043), alpha)


def silhouettes():
    """主角的零件也換成同一種有體積的打光。"""
    for o in bpy.data.objects:
        if o.type == "MESH":
            for sl in o.material_slots:
                if sl.material and sl.material.name in ("ink", "ink_deep", "cloth", "head_ink", "audience"):
                    sl.material = skin() if sl.material.name == "head_ink" or o.name.startswith(("palm", "f0", "f1", "f2", "f3", "f4", "knuckle")) else figure()


# ---------------------------------------------------------------- 剪紙
def curve(pts, closed=True, n=7):
    """平滑通過控制點；點帶第三個值 1 表示保留尖角。"""
    out, m = [], len(pts)
    for i in range(m if closed else m - 1):
        a, b, c, d = (pts[(i + k) % m] if closed else pts[min(max(i + k, 0), m - 1)] for k in (-1, 0, 1, 2))
        t1 = (0, 0) if len(b) > 2 and b[2] else ((c[0] - a[0]) / 2, (c[1] - a[1]) / 2)
        t2 = (0, 0) if len(c) > 2 and c[2] else ((d[0] - b[0]) / 2, (d[1] - b[1]) / 2)
        for j in range(n):
            t = j / n
            h1, h2, h3, h4 = 2 * t ** 3 - 3 * t ** 2 + 1, t ** 3 - 2 * t ** 2 + t, 3 * t ** 2 - 2 * t ** 3, t ** 3 - t ** 2
            out.append(tuple(h1 * b[k] + h2 * t1[k] + h3 * c[k] + h4 * t2[k] for k in (0, 1)))
    if not closed:
        out.append(pts[-1][:2])
    return out


DEPTHS = {}


def swell(pts, y, mat, high, round_=26, step=7, folds=None, dents=(), flat=.0, name="v_form"):
    """把輪廓鼓成立體：離邊緣越遠越厚，邊緣自然收圓。

    high 最大半厚（世界單位）、round_ 收圓的寬度（px）、
    folds=(週期px, 深度, 斜度) 布褶或髮流、dents=[(x, y, 半徑, 高低)] 眼窩顴骨等起伏。
    """
    ring = curve(pts)
    R = np.array(ring, np.float32)
    A, B = R, np.roll(R, -1, 0)
    lo, hi = R.min(0), R.max(0)
    gx, gy = np.meshgrid(np.arange(lo[0] + step / 2, hi[0], step), np.arange(lo[1] + step / 2, hi[1], step))
    gx[1::2] += step / 2
    P = np.stack([gx.ravel(), gy.ravel()], 1)

    def dist(q):
        d = B - A
        t = np.clip(((q[:, None] - A) * d).sum(2) / np.maximum((d * d).sum(1), 1e-6), 0, 1)
        return np.sqrt((((A + t[..., None] * d) - q[:, None]) ** 2).sum(2)).min(1)

    def inside(q):
        x, yy = q[:, None, 0], q[:, None, 1]
        cr = ((A[:, 1] > yy) != (B[:, 1] > yy)) & (x < (B[:, 0] - A[:, 0]) * (yy - A[:, 1]) / (B[:, 1] - A[:, 1] + 1e-9) + A[:, 0])
        return cr.sum(1) % 2 == 1

    P = P[inside(P)]
    P = P[dist(P) > step * .45]

    def height(q):
        t = np.clip(dist(q) / round_, 0, 1)
        h = high * np.sqrt(np.maximum(1 - (1 - t) ** 2, 0))
        if folds:
            per, amp, slope = folds
            k = np.clip((q[:, 1] - lo[1]) / max(hi[1] - lo[1], 1), 0, 1) if slope >= 0 else 1.0
            ph = (q[:, 0] + slope * (q[:, 1] - lo[1])) / per * math.tau
            h = h + amp * (np.sin(ph + 1.3 * np.sin(q[:, 1] / 70)) * .7 + .3 * np.sin(ph * 2.3 + 1)) * t * (.35 + .65 * k)
        for dx, dy, r, up in dents:
            h = h + up * np.exp(-(((q[:, 0] - dx) ** 2 + (q[:, 1] - dy) ** 2) / r ** 2)) * np.clip(t * 2, 0, 1)
        return np.maximum(h, 0)

    n = len(ring)
    co = [Vector(v) for v in ring] + [Vector((float(a), float(b))) for a, b in P]
    V, _, F, *_ = delaunay_2d_cdt(co, [(i, (i + 1) % n) for i in range(n)], [], 1, 1e-4)
    Q = np.array([(v.x, v.y) for v in V], np.float32)
    hh = height(Q)
    k = len(V)
    verts = [sb.P(float(q[0]), float(q[1]), y - float(h)) for q, h in zip(Q, hh)] + \
            [sb.P(float(q[0]), float(q[1]), y + float(h)) for q, h in zip(Q, hh)]
    faces = [tuple(f) for f in F] + [tuple(i + k for i in reversed(f)) for f in F]
    o = sb.mesh(name, verts, faces, mat)
    # 縫合邊緣、統一法線，讓背光能順著邊繞過來
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-3)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(o.data)
    bm.free()
    o.data.shade_smooth()
    DEPTHS[o.name] = lambda a, b: float(height(np.array([(a, b)], np.float32))[0])
    return o


def cutout(pts, y, mat, thick=.10, name="v_cut"):
    """薄件（花邊、碎布）：微微鼓起的薄片。"""
    return swell(pts, y, mat, max(thick / 2, .012), 14, 14, name=name)


def ragged(x0, x1, y, rng, depth=46, step=15):
    """破碎的下襬，由右往左。"""
    out, x = [], x1
    while x > x0:
        out.append((x, y + rng.uniform(-6, 6)))
        x -= step * rng.uniform(.5, 1.0)
        out.append((x, y + depth * rng.uniform(.25, 1.0), 1))
        x -= step * rng.uniform(.4, .9)
    return out


def strands(rng, x, y, n, dx, dy, spread, w, depth=0.0, curl=16):
    """一束髮絲或線頭。"""
    out = []
    for _ in range(n):
        a, b = x + rng.uniform(-spread, spread), y + rng.uniform(-spread, spread)
        ex, ey = dx * rng.uniform(.6, 1.2), dy * rng.uniform(.6, 1.2)
        d = depth + rng.uniform(-.12, .12)
        pts = [(a, b), (a + ex * .35 + rng.uniform(-curl, curl) * .5, b + ey * .35),
               (a + ex * .72 + rng.uniform(-curl, curl), b + ey * .72), (a + ex, b + ey)]
        path = curve(pts, closed=False, n=4)
        k = len(path)
        out.append(sb.tube("v_strand", [sb.P(p[0], p[1], d) for p in path],
                           [sb.R(max(w * (1 - i / k) ** .8, .25)) for i in range(k)], black(), seg=6))
    return out


def slit(pts, w, half, tone=1.0, name="v_slit"):
    on_form = callable(half)
    """紙雕的透光刻線：兩端收尖，前後兩面都刻。half=所在紙板的半厚。"""
    path = curve(pts, closed=False, n=6)
    k = len(path)
    mat = sb.emis(f"slit{tone}", (.50 * tone, .37 * tone, .19 * tone))
    out = []
    for sg in (-1, 1):
        rr = [max(w * math.sin(math.pi * (i + .3) / (k - .4)) ** .7, .2) for i in range(k)]
        up, dn = [], []
        for i, (a, b) in enumerate(path):
            c, d = path[min(i + 1, k - 1)], path[max(i - 1, 0)]
            tx, ty = c[0] - d[0], c[1] - d[1]
            L = math.hypot(tx, ty) or 1
            up.append((a - ty / L * rr[i], b + tx / L * rr[i]))
            dn.append((a + ty / L * rr[i], b - tx / L * rr[i]))
        Y = [sg * ((half(a, b) if on_form else half) + .014) for a, b in path]
        verts = [sb.P(a, b, y) for (a, b), y in zip(up, Y)] + [sb.P(a, b, y) for (a, b), y in zip(dn, Y)]
        out.append(sb.mesh(name, verts, [(i, i + 1, k + i + 1, k + i) for i in range(k - 1)], mat))
    return out


def beads(pts, r, half, tone=1.0):
    """一排菱形小孔。"""
    out = []
    for i, (a, b) in enumerate(pts):
        q = r * (1 if i % 2 == 0 else .55)
        mat = sb.emis(f"slit{tone}", (.50 * tone, .37 * tone, .19 * tone))
        for y in (-(half(a, b) if callable(half) else half) - .02, (half(a, b) if callable(half) else half) + .02):
            out.append(sb.mesh("v_bead", [sb.P(a, b - q * 1.7, y), sb.P(a + q, b, y), sb.P(a, b + q * 1.7, y), sb.P(a - q, b, y)], [(0, 1, 2, 3)], mat))
    return out


def vine(x, y, h, side, half, tone=.75):
    """沿衣襟往上長的藤蔓紋。"""
    out = slit([(x, y), (x + side * 9, y - h * .25), (x - side * 5, y - h * .55), (x + side * 7, y - h * .8), (x + side * 2, y - h)], 1.7, half, tone)
    for i in range(5):
        t, d = (i + .6) / 5.4, side * (1 if i % 2 else -1)
        a, b = x + side * 3, y - h * t
        out += slit([(a, b), (a + d * 11, b - 9), (a + d * 20, b - 3), (a + d * 17, b + 5), (a + d * 12, b + 1)], 2.0, half, tone)
    return out


# ---------------------------------------------------------------- 衣服
SHOULDER = {"L": ((589, 873), (441, 999), (309, 913), -.42), "R": (((729, 872)), (801, 1056), (825, 1236), .30)}


def sleeves(rig, rng, puff=1.0, lace=True, mat=None):
    """有份量的袖子，加上從前臂垂下的半透明碎布。"""
    mat = mat or black()
    for s, (a, b, c, y) in SHOULDER.items():
        for (p, q), bone, ws in (((a, b), "upperarm", (30, 44, 37, 27)), ((b, c), "forearm", (27, 33, 25, 17))):
            end = 1.03 if bone == "upperarm" else .92
            ts = [-.10 + (end + .10) * i / 13 for i in range(14)]
            v = [(p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t + 7 * math.sin(max(t, 0) * math.pi)) for t in ts]
            rr = [np.interp(i / 13, (0, .33, .7, 1), ws) * min(1, math.sqrt(max(1 - (1 - min(i / 3.0, 1)) ** 2, .02))) for i in range(14)]
            o = sb.tube("v_sleeve", [sb.P(*k, y) for k in v], [sb.R(w * puff * (1 + .05 * math.sin(i * 2.1))) for i, w in enumerate(rr)], mat, seg=24, squash=.8)
            sb.attach(o, rig, f"{bone}.{s}")
        o = sb.tube("v_elbow", [sb.P(b[0] - 1, b[1] - 24, y), sb.P(*b, y), sb.P(b[0] + 1, b[1] + 24, y)],
                    [sb.R(12), sb.R(28 * puff), sb.R(12)], mat, seg=18, squash=.7)
        sb.attach(o, rig, f"forearm.{s}")
        if not lace:
            continue
        ux, uy = c[0] - b[0], c[1] - b[1]
        L = math.hypot(ux, uy)
        ux, uy = ux / L, uy / L
        for t, w in ((.80, 1.6), (.86, 1.2)):                 # 袖口繡線
            m = (b[0] + ux * L * t, b[1] + uy * L * t)
            for o in slit([(m[0] - uy * 17, m[1] + ux * 17), (m[0] + ux * 4, m[1] + uy * 4), (m[0] + uy * 17, m[1] - ux * 17)], w, .24):
                o.location.y += y
                bpy.context.view_layer.update()
                sb.attach(o, rig, f"forearm.{s}")
        nx, ny = (-uy, ux) if (s == "L") == (ux < 0 and False) else (uy, -ux)
        if ny < 0:
            nx, ny = -nx, -ny
        for layer, (al, deep, off) in enumerate(((.62, 74, .05), (.45, 108, -.07))):
            top = [(b[0] + ux * L * t, b[1] + uy * L * t) for t in (.22, .5, .88)]
            low = []
            for i in range(9):
                t = .88 - .62 * i / 8
                d = deep * (.45 + .55 * math.sin(math.pi * (i + 1) / 10)) * (rng.uniform(.8, 1.1) if i % 2 else rng.uniform(.5, .7))
                low.append((b[0] + ux * L * t + nx * d, b[1] + uy * L * t + ny * d, i % 2))
            sb.attach(cutout(top + low, y + off, sheer(al), .01, "v_lace"), rig, f"forearm.{s}")


PROFILE = {       # 相對頭中心 (625,724)；面向左
    "lady": [(-38, -36), (-46, -14), (-45, -6), (-66, 14, 1), (-50, 20), (-57, 28), (-49, 33), (-54, 40), (-46, 47),
             (-49, 60), (-34, 68), (-8, 58), (6, 72), (4, 118), (40, 118), (38, 60), (46, 20), (50, -12), (30, -46), (-10, -54)],
    "cap": [(-40, -30), (-52, -16), (-46, -6), (-72, 10), (-80, 24), (-66, 32), (-50, 30), (-58, 40), (-50, 46), (-56, 54),
            (-60, 72), (-44, 84), (-16, 68), (4, 78), (4, 118), (46, 118), (42, 60), (50, 16), (52, -16), (30, -48), (-12, -52)],
    "cloak": [(-36, -40), (-50, -20), (-44, -8), (-84, 26, 1), (-58, 28), (-52, 36), (-60, 44), (-50, 50), (-58, 66), (-74, 92, 1),
              (-40, 84), (-10, 66), (4, 80), (2, 118), (42, 118), (40, 58), (48, 10), (48, -20), (26, -48), (-10, -54)],
    "youth": [(-38, -34), (-48, -14), (-46, -4), (-76, 2, 1), (-54, 18), (-60, 27), (-50, 33), (-57, 40), (-48, 48), (-52, 62),
              (-34, 72), (-6, 60), (6, 74), (4, 118), (38, 118), (38, 58), (46, 16), (50, -14), (28, -48), (-10, -54)],
}


def dress(src, kind):
    """用主角的骨架做一位觀眾：輪廓頭像、外套、領子、袖子。"""
    rig = sb.copy_rig(src)
    for c in list(rig.children):
        if c.parent_bone in ("head", "neck", "chest", "spine", "pelvis") or \
                c.name.startswith(("shoulder", "elbow", "wrist", "upperarm_m", "hipj", "thigh", "shin", "knee", "ankle", "shoe")):
            bpy.data.objects.remove(c)
    rng = random.Random(kind)
    ink = black()

    def on(bone, *objs):
        for o in objs:
            sb.attach(o, rig, bone)

    H = lambda pts: [(625 + p[0], 724 + p[1], *p[2:]) for p in pts]
    face = [(-27, -6, 9, -.10), (-30, -19, 11, .05), (-20, 16, 15, .05), (-22, 38, 12, -.05), (16, 6, 9, .07), (17, 7, 4, -.06), (-6, 44, 16, .04)]
    head = swell(H(PROFILE[kind]), 0, skin(), .40, 34, 5, dents=[(625 + a, 724 + b, r, u) for a, b, r, u in face])
    on("head", head)
    for sg in (-1, 1):                                       # 眼睛：小圓珠加眼皮
        ey = sg * (DEPTHS[head.name](597, 718) - .015)
        eye = sb.tube("v_eye", [sb.P(597, 712, ey), sb.P(597, 718, ey), sb.P(597, 724, ey)], [sb.R(2), sb.R(6), sb.R(2)], ink, seg=12)
        lid = sb.tube("v_lid", [sb.P(586, 716, ey + sg * .03), sb.P(596, 710, ey + sg * .05), sb.P(607, 717, ey + sg * .03)], [sb.R(1), sb.R(2.6), sb.R(1)], skin(), seg=8)
        on("head", eye, lid)
    wide = {"lady": -16, "cap": 8, "cloak": 26, "youth": -4}[kind]
    coat = [(634, 818), (600, 866), (580 - wide * .5, 930), (590 - wide * .3, 1020), (606 - wide, 1090), (586 - wide, 1210),
            (566 - wide * 1.6, 1420)] + ragged(566 - wide * 1.6, 780 + wide * 1.6, 1440, rng)[::-1] \
        + [(772 + wide * 1.5, 1410), (752 + wide, 1200), (728 + wide * .6, 1080), (742 + wide * .4, 960), (724 + wide * .4, 880), (682, 822)]
    body = swell(coat, 0, ink, .62, 74, 11, folds=(44, .07, .12))
    on("spine", body)
    CB = DEPTHS[body.name]
    # 衣身再疊一層透光外布，邊緣有布料感
    shawl = [(622, 836), (584, 884), (548 - wide * .5, 968), (538 - wide * .5, 1036)] \
        + ragged(540 - wide * .5, 790 + wide * .5, 1040, rng, 90, 20)[::-1] \
        + [(794 + wide * .5, 1030), (766 + wide * .4, 930), (716, 850), (680, 826)]
    cloth = swell(shawl, 0, ink, .74, 60, 10, folds=(34, .09, .2))
    on("chest", cloth)
    CS = DEPTHS[cloth.name]
    if kind == "lady":                                      # 高盤髮、蕾絲立領、髮簪
        hair = H([(-44, -26), (-34, -58), (-4, -78), (18, -104), (52, -122), (84, -104), (90, -72), (72, -48), (70, -12), (58, 26),
                  (44, 44), (30, 14), (10, -20), (-18, -34)])
        hr = swell(hair, 0, ink, .48, 40, 6, folds=(17, .035, -.9))
        on("head", hr)
        HR = DEPTHS[hr.name]
        on("head", *strands(rng, 700, 640, 9, 34, -26, 18, 5), *strands(rng, 672, 760, 7, 12, 74, 9, 4.5),
           *strands(rng, 584, 690, 4, -18, 34, 5, 3))
        for q in ([(-30, -44), (0, -50), (34, -22), (52, 18)], [(-22, -56), (8, -66), (44, -40), (62, -8)], [(0, -72), (28, -84), (58, -66), (72, -34)],
                  [(22, -98), (50, -112), (76, -98), (80, -76)], [(30, -90), (52, -98), (66, -86), (62, -70)]):
            on("head", *slit(H(q), 1.3, HR, .5))
        on("head", *slit([(655, 742), (660, 752), (656, 762)], 2.2, .30, .9))
        on("chest", *beads([(604 + i * 13, 884 + abs(i - 4) * 3) for i in range(9)], 4.0, CS))
        pin = [sb.P(652, 660, -.2), sb.P(724, 588, -.2)]
        on("head", sb.tube("v_pin", pin, [sb.R(2.4), sb.R(3.4)], ink, seg=8))
        for dx, dy in ((0, 0), (9, 12), (-9, 10)):
            on("head", sb.disc(728 + dx, 582 + dy, 6, -.2, ink))
        frill = [(612, 838)] + [(604 + i * 11, 802 + (12 if i % 2 else -6), i % 2 ^ 1) for i in range(9)] + [(700, 842)]
        on("chest", cutout(frill, -.2, sheer(.8), .02), cutout([(a, b + 6, *r) for a, b, *r in frill], .2, ink, .02))
    elif kind == "cap":                                     # 報童帽、翹鬍子、豎領與圍巾
        on("head", cutout(H([(-92, -28, 1), (-66, -44), (-46, -70), (4, -88), (56, -70), (66, -34), (40, -22), (-30, -24), (-66, -24)]), 0, ink, .95),
           sb.disc(637, 634, 8, 0, ink))
        on("head", cutout(H([(-50, 28), (-72, 30), (-94, 18), (-102, 4, 1), (-90, 34), (-68, 46), (-46, 42)]), -.1, ink, .2))
        on("head", *strands(rng, 672, 716, 14, 26, 26, 12, 5.5))
        on("chest", cutout([(622, 850), (596, 806), (604, 782, 1), (634, 806), (668, 818), (706, 776, 1), (716, 820), (712, 868)], -.25, ink, .1))
        on("chest", *strands(rng, 700, 850, 7, 74, 104, 12, 9, .2, 26))
        on("head", *slit(H([(-84, -31), (-30, -32), (30, -29), (58, -34)]), 1.4, .30, .6), *slit(H([(4, -86), (-14, -62), (-28, -38)]), 1.2, .44, .4),
           *slit(H([(6, -86), (24, -62), (36, -36)]), 1.2, .44, .4))
        for i in range(5):                                  # 雙排扣與衣縫
            on("spine", *beads([(612, 910 + i * 46), (648, 906 + i * 46)], 4.0, lambda a, b: max(CB(a, b), CS(a, b))))
        pass
    elif kind == "cloak":                                   # 寬簷尖帽、尖鬍、厚斗篷
        on("head", cutout(H([(-126, -20, 1), (-84, -36), (-44, -50), (-30, -96), (6, -140), (44, -168), (92, -166, 1), (62, -138), (58, -92),
                             (64, -50), (104, -44), (138, -20, 1), (84, -24), (0, -30), (-70, -22)]), 0, ink, 1.15))
        on("head", *strands(rng, 580, 800, 9, -16, 54, 9, 4.5), *strands(rng, 672, 760, 12, 20, 88, 12, 6))
        cape = [(620, 812), (578, 862), (526, 960), (498, 1090), (484, 1230)] + ragged(484, 850, 1250, rng, 120, 24)[::-1] \
            + [(852, 1220), (822, 1060), (776, 920), (712, 830), (690, 800)]
        on("chest", swell(cape, 0, ink, .95, 90, 12, folds=(52, .13, .15)))
        on("head", *slit(H([(-46, -52), (0, -58), (62, -52)]), 1.6, .5, .7))
        on("chest", *beads([(596 + i * 15, 902 + abs(i - 5) * 4) for i in range(11)], 4.6, lambda a, b: 1.0))
    else:                                                   # 亂髮馬尾、蝴蝶結領巾、背心
        on("head", cutout(H([(-46, -20), (-66, -42), (-50, -70), (-14, -84), (28, -78), (58, -52), (68, -14), (74, 22), (58, 44), (38, 36), (24, -4), (-8, -26), (-30, -30)]), 0, ink, .96))
        on("head", *strands(rng, 690, 756, 22, 44, 120, 9, 8), *strands(rng, 588, 672, 12, -34, 40, 12, 6), *strands(rng, 640, 648, 10, 40, -22, 24, 5))
        for q in ([(-44, -46), (-8, -62), (34, -50), (58, -8)], [(-30, -40), (4, -48), (36, -26), (52, 18)], [(-20, -72), (20, -70), (54, -40), (66, 4)]):
            on("head", *slit(H(q), 1.2, .46, .4))
        for i in range(6):
            on("spine", *beads([(622 - (i == 0) * 2, 900 + i * 38)], 4.0, lambda a, b: max(CB(a, b), CS(a, b))))
        for f in (-1, 1):
            on("chest", cutout([(634, 838), (634 + f * 26, 812), (634 + f * 52, 822, 1), (634 + f * 46, 846), (634 + f * 50, 866, 1), (634 + f * 20, 856)], -.45, ink, .03))
        on("chest", *strands(rng, 634, 846, 4, -8, 74, 5, 7, -.45))
    sleeves(rig, rng, {"lady": 1.15, "cap": 1.0, "cloak": 1.1, "youth": .95}[kind])
    return rig


def refine_leads(master, xc):
    """主角補上衣服細節，保留原本造型。"""
    rng = random.Random(4)
    for rig in (master, xc):
        for c in list(rig.children):
            if c.name.startswith(("shoulder", "elbow", "cut")):
                bpy.data.objects.remove(c)
        for c in rig.children:
            if c.type == "MESH":
                if c.data.users > 1:
                    c.data = c.data.copy()
                c.data.shade_smooth()
                if c.parent_bone == "head" and len(c.data.vertices) < 900 and not c.name.startswith(("hair", "a_hair", "tophat", "hatband")):
                    c.modifiers.new("soft", "SUBSURF").render_levels = 2      # 臉部去掉塊面
    sleeves(xc, rng, .85)
    sleeves(master, rng, 1.0)
    H = lambda pts, k=1: [(625 + p[0], 724 + p[1], *p[2:]) for p in pts]
    # 達叔：豎領、層疊披肩
    ink = black()
    sb.attach(cutout([(618, 868), (586, 822), (590, 770, 1), (628, 808), (668, 818), (716, 752, 1), (738, 812), (724, 880)], .3, ink, .08), master, "chest")
    cape = [(620, 830), (570, 880), (528, 960), (506, 1040)] + ragged(506, 838, 1050, rng, 130, 24)[::-1] \
        + [(842, 1030), (806, 920), (736, 846), (690, 826)]
    big = swell(cape, 0, ink, .98, 90, 11, folds=(46, .14, .18))
    sb.attach(big, master, "chest")
    CM = DEPTHS[big.name]
    for o in beads(H([(-30 + i * 14, -92 + (i - 4) ** 2 * .25) for i in range(9)]), 4.6, .56, .9):
        sb.attach(o, master, "head")
    for i, (yy, n, w, r) in enumerate(((905, 7, 62, 4.4), (948, 9, 84, 5.6), (990, 11, 100, 4.4))):
        for o in beads([(664 + (k / (n - 1) * 2 - 1) * w, yy + abs(k / (n - 1) * 2 - 1) * 16) for k in range(n)], r, CM, .8):
            sb.attach(o, master, "chest")
    # 小菜：翻領短外套、圍巾鬚邊
    coat = [(632, 836), (604, 872), (590, 950), (606, 1050), (590, 1150)] + ragged(590, 760, 1160, rng, 34, 14)[::-1] \
        + [(752, 1140), (732, 1040), (742, 940), (722, 872), (690, 838)]
    jk = swell(coat, 0, ink, .60, 66, 10, folds=(40, .06, .12))
    sb.attach(jk, xc, "spine")
    CJ = DEPTHS[jk.name]
    sb.attach(cutout([(620, 852), (598, 818), (612, 796, 1), (640, 822), (672, 828), (704, 790, 1), (716, 828), (708, 862)], -.4, ink, .05), xc, "chest")
    for q in ([(612, 868), (640, 930), (628, 1000), (622, 1090)], [(704, 850), (684, 950), (700, 1080)]):
        for o in slit(q, 1.3, CJ, .5):
            sb.attach(o, xc, "spine")
    for o in beads([(610, 930 + i * 44) for i in range(4)], 4.2, CJ):
        sb.attach(o, xc, "spine")
    for o in strands(rng, 818, 1034, 8, 30, 44, 8, 4, .5):
        sb.attach(o, xc, "chest")


# ---------------------------------------------------------------- 道具
def turned(x, y, z, prof, mat, n=5, seg=48, name="turned"):
    """車工道具：輪廓線平滑、邊緣圓順。"""
    pts = curve(prof, closed=False, n=n)
    verts = [(x + r * math.cos(a), y + r * math.sin(a), z + h) for r, h in pts for a in (math.tau * i / seg for i in range(seg))]
    faces = [(j * seg + i, j * seg + (i + 1) % seg, (j + 1) * seg + (i + 1) % seg, (j + 1) * seg + i)
             for j in range(len(pts) - 1) for i in range(seg)]
    faces.append(tuple(range((len(pts) - 1) * seg, len(pts) * seg)))
    o = sb.mesh(name, verts, faces, mat)
    o.data.shade_smooth()
    return o


CANDLESTICK = [(.52, 0, 1), (.56, .05), (.40, .11), (.17, .17), (.11, .27), (.19, .36), (.21, .42), (.10, .50), (.075, .66),
               (.13, .76), (.16, .82), (.08, .90), (.11, .97), (.27, 1.05, 1), (.29, 1.09, 1), (.15, 1.10, 1)]
GOBLET = [(.27, 0, 1), (.28, .03), (.12, .08), (.05, .15), (.045, .27), (.09, .32), (.05, .37), (.12, .43), (.25, .56),
          (.285, .74), (.255, .92, 1), (.235, .92, 1), (.2, .7, 1)]
TANKARD = [(.31, 0, 1), (.32, .05), (.285, .09), (.28, .2), (.265, .45), (.245, .7), (.265, .74), (.265, .79, 1), (.23, .79, 1), (.2, .7, 1)]


def scroll(cx, cz, y, r, turns, w, start, parent_xyz=(0, 0, 0)):
    pts = []
    for i in range(46):
        t = i / 45
        a, q = start + turns * math.tau * t, r * (1 - .86 * t)
        pts.append(Vector((parent_xyz[0] + cx + q * math.cos(a), parent_xyz[1] + y, parent_xyz[2] + cz + q * math.sin(a))))
    return sb.tube("scrollwork", pts, [w * (1 - .45 * i / 45) for i in range(46)], black(), seg=10)


# ---------------------------------------------------------------- 收尾
_noise = {}


def grain_field(w, h, sx, sy, seed):
    key = (w, h, sx, sy, seed)
    if key not in _noise:
        r = np.random.default_rng(seed).random((max(int(h / sy), 2), max(int(w / sx), 2)))
        _noise[key] = np.asarray(Image.fromarray((r * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), np.float32) / 255 - .5
    return _noise[key]


STOPS = [0, 22, 60, 110, 165, 215, 255]
COLS = [(9, 7, 5), (17, 13, 9), (62, 46, 27), (132, 104, 64), (196, 168, 116), (233, 213, 167), (250, 239, 208)]
LUT = np.stack([np.interp(np.arange(4096) / 4095 * 255, STOPS, [c[i] for c in COLS]) for i in range(3)], 1).astype(np.float32)


def finish(img, now=0.0, size=(1080, 1920), base=None):
    """電影收尾：光暈滲進黑影邊緣、反差、紙紋、暗角、細顆粒。"""
    W, H = size
    k = W / base if base else 1                                                 # base=720：放大輸出時光暈和紙紋等比例放大，質感跟 720 寬的預覽一樣
    field = grain_field if k == 1 else lambda w, h, *a: np.asarray(Image.fromarray(grain_field(base, round(h / k), *a).astype(np.float32)).resize((w, h), Image.BICUBIC))
    g = np.asarray(img.convert("L").resize(size, Image.LANCZOS), np.float32) / 255
    small = Image.fromarray((np.clip(g, 0, 1) * 255).astype(np.uint8)).resize((W // 4, H // 4), Image.BILINEAR)
    near = np.asarray(small.filter(ImageFilter.GaussianBlur(5 * k)).resize(size, Image.BILINEAR), np.float32) / 255
    far = np.asarray(small.filter(ImageFilter.GaussianBlur(26 * k)).resize(size, Image.BILINEAR), np.float32) / 255
    g = g + (near ** 1.6) * .07 + (far ** 2.0) * .07                        # 光滲
    streak = field(W, H, 11, 340, 3) * .035 + field(W, H, 5, 90, 8) * .02 + field(W, H, 260, 9, 4) * .012     # 直橫紙絲
    stain = field(W, H, 330, 280, 5) * .26 + field(W, H, 90, 84, 6) * .12 + field(W, H, 26, 24, 7) * .05       # 水漬
    g = g * (1 + streak + stain)
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.hypot((x / W - .5) / .66, (y / H - .45) / .66)
    v = 1 - .80 * np.clip((r - .48) / .62, 0, 1) ** 1.5
    g = np.clip(g * v * (1 + .012 * math.sin(now * 7.1)), 0, 1)
    g = g + (g * g * (3 - 2 * g) - g) * .45                                   # S 曲線
    rng = np.random.default_rng(int(now * 30) + 9)
    fine = rng.normal(0, 1, (round(H / k / 2), round(W / k / 2))).astype(np.float32)
    fine = np.asarray(Image.fromarray(fine).resize(size, Image.BILINEAR))
    g = np.clip(g + fine * .013 * (0.4 + g), 0, 1)
    return Image.fromarray(np.clip(LUT[(g * 4095).astype(np.int32)], 0, 255).astype(np.uint8))
