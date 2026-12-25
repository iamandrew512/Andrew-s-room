"""第 1 集的場景：介於平面剪影與立體之間：人物是黑色剪影，但站在有地板、有桌面的空間裡。

座標：x 向右、y 往畫面深處、z 向上（桌面 z=3.85，地板 z=FLOOR）。
每鏡回傳攝影機關鍵點 [(時間比例, 位置, 注視點, 鏡頭mm, 側傾度)]。
"""
import math
import random

import bpy
from mathutils import Matrix, Vector

import craft
import storyboard as sb

FLOOR, TOP = 0.2, 3.85
LIGHTS = []                      # (位置, 強度, 範圍)


# ---------------------------------------------------------------- 材質
def lit(name, base, grain=0.25, scale=1.2, stretch=(1, 1, 1), ambient=0.012):
    """依照與燈火的距離、面的朝向算明暗：牆、地板、柱子才會有立體感。"""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    N, K = nt.nodes.new, nt.links.new

    def calc(op, a, b=None):
        n = N("ShaderNodeMath")
        n.operation = op
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                K(v, n.inputs[i])
        return n.outputs[0]

    def vec(op, a, b, out=0):
        n = N("ShaderNodeVectorMath")
        n.operation = op
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (tuple, Vector)):
                n.inputs[i].default_value = tuple(v)
            else:
                K(v, n.inputs[i])
        return n.outputs[out]

    geo = N("ShaderNodeNewGeometry")
    total = None
    for k, (pos, power, reach) in enumerate(LIGHTS):
        to = vec("SUBTRACT", tuple(pos), geo.outputs["Position"])
        to.node.label = f"light{k}"
        dist = vec("LENGTH", to, None, 1)
        facing = calc("MAXIMUM", vec("DOT_PRODUCT", vec("NORMALIZE", to, None), geo.outputs["Normal"], 1), 0.0)
        fall = calc("DIVIDE", power, calc("ADD", 1.0, calc("POWER", calc("DIVIDE", dist, reach), 2.0)))
        part = calc("MULTIPLY", fall, calc("ADD", 0.16, calc("MULTIPLY", facing, 0.84)))
        total = part if total is None else calc("ADD", total, part)
    noise = N("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 5
    K(vec("MULTIPLY", geo.outputs["Position"], stretch), noise.inputs["Vector"])
    mottled = calc("ADD", 1.0 - grain, calc("MULTIPLY", noise.outputs[0], grain * 2))
    e = N("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*base, 1)
    K(calc("MULTIPLY", calc("ADD", total, ambient), mottled), e.inputs["Strength"])
    K(e.outputs[0], N("ShaderNodeOutputMaterial").inputs["Surface"])
    return m


def haze(color, start, span, most):
    """空氣感：離鏡頭越遠越融進霧光裡。"""
    skip = ("flame", "glow", "lamp", "fire", "hearth", "wax", "coin", "fog", "pane")
    for m in bpy.data.materials:
        if not m.use_nodes or m.name.startswith(skip) or m.get("hazed"):
            continue
        nt = m.node_tree
        out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
        if not out or not out.inputs["Surface"].links:
            continue
        src = out.inputs["Surface"].links[0].from_socket
        cam, rng = nt.nodes.new("ShaderNodeCameraData"), nt.nodes.new("ShaderNodeMapRange")
        rng.inputs["From Min"].default_value, rng.inputs["From Max"].default_value = start, start + span
        rng.inputs["To Max"].default_value = most
        em, mix = nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeMixShader")
        em.inputs["Color"].default_value = (*color, 1)
        nt.links.new(cam.outputs["View Distance"], rng.inputs["Value"])
        nt.links.new(rng.outputs[0], mix.inputs[0])
        nt.links.new(src, mix.inputs[1])
        nt.links.new(em.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs["Surface"])
        m["hazed"] = 1


# ---------------------------------------------------------------- 幾何
def px(x, y, z):
    k = sb.PPU * sb.D / (sb.D + y)
    return 540 + x * k, 960 - (z - 6.4) * k


def block(x0, x1, y0, y1, z0, z1, mat, name="block"):
    v = [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
    return sb.mesh(name, v, [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)], mat)


def lathe(x, y, z, profile, mat, name="lathe", seg=20):
    """旋轉體：profile=[(半徑, 高度)]。"""
    verts = [(x + r * math.cos(a), y + r * math.sin(a), z + h) for r, h in profile
             for a in (math.tau * i / seg for i in range(seg))]
    faces = [(j * seg + i, j * seg + (i + 1) % seg, (j + 1) * seg + (i + 1) % seg, (j + 1) * seg + i)
             for j in range(len(profile) - 1) for i in range(seg)]
    faces.append(tuple(range((len(profile) - 1) * seg, len(profile) * seg)))
    return sb.mesh(name, verts, faces, mat)


def limb(pts, radii, mat, name="limb"):
    return sb.tube(name, [Vector(p) for p in pts], radii, mat, seg=8)


# ---------------------------------------------------------------- 酒館
def clear():
    keep = ("magician_rig",)
    for o in list(bpy.context.scene.collection.objects):
        if o.name.startswith(("tree", "woods", "t_", "grass", "ground", "backdrop", "wall", "moon", "fog", "mist")) \
                and o.name not in keep:
            bpy.data.objects.remove(o)


def halo(x, y, z, r, strength=.3):
    """柔和光暈：球面越靠邊越透明，沒有硬圈。"""
    name = f"glow_{strength}"
    m = bpy.data.materials.get(name)
    if not m:
        m = sb.emis(name, (1.0, .80, .42), .5)
        nt = m.node_tree
        mix = next(n for n in nt.nodes if n.type == "MIX_SHADER")
        lw, inv, pw, mul = (nt.nodes.new(t) for t in ("ShaderNodeLayerWeight", "ShaderNodeMath", "ShaderNodeMath", "ShaderNodeMath"))
        inv.operation, pw.operation, mul.operation = "SUBTRACT", "POWER", "MULTIPLY"
        lw.inputs["Blend"].default_value = .5
        inv.inputs[0].default_value, pw.inputs[1].default_value, mul.inputs[1].default_value = 1.0, 4.2, strength / 2
        nt.links.new(lw.outputs["Facing"], inv.inputs[1])
        nt.links.new(inv.outputs[0], pw.inputs[0])
        nt.links.new(pw.outputs[0], mul.inputs[0])
        nt.links.new(mul.outputs[0], mix.inputs["Fac"])
    o = ball(x, y, z, r, m)
    o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))
    return o


def flame(x, y, z, s=1.0):
    halo(x, y, z + .3 * s, 1.7 * s, .30)
    craft.turned(x, y, z, [(.012 * s, 0), (.06 * s, .1 * s), (.075 * s, .2 * s), (.045 * s, .38 * s), (.004, .62 * s)],
                 sb.emis("flame", (1.0, .95, .74)), name="flame")


def ball(x, y, z, r, mat):
    n = 12
    return lathe(x, y, z, [(r * math.sin(math.pi * i / n) + 1e-4, -r * math.cos(math.pi * i / n)) for i in range(n + 1)],
          mat, "ball", 20)


def candle(x, y, z=TOP, s=1.0):
    """車工燭台，帶捲曲把手；連蠟燭約一個頭高，不搶人物。"""
    s *= .46
    ink = craft.black()
    craft.turned(x, y, z, [(r * s, h * s, *q) for r, h, *q in craft.CANDLESTICK], ink)
    craft.scroll(.62 * s, .30 * s, 0, .26 * s, 1.35, .045 * s, math.pi, (x, y, z))
    wax = [(.135, 1.08, 1), (.14, 1.2), (.128, 1.5), (.135, 1.78), (.12, 1.86, 1), (.07, 1.83, 1)]
    craft.turned(x, y, z, [(r * s, h * s, *q) for r, h, *q in wax], sb.emis("wax", (.50, .38, .20)))
    for dx, h in ((-.13, 1.5), (.12, 1.62), (.04, 1.4)):         # 燭淚
        limb([(x + dx * s, y - .09 * s, z + 1.84 * s), (x + dx * s * 1.08, y - .1 * s, z + h * s)], [.035 * s, .022 * s], sb.emis("wax", (.50, .38, .20)))
    flame(x, y, z + 1.86 * s, s)


def mug(x, y, z=TOP, tilt=0.0, turn=0.0, kind=None):
    """高腳杯或錫杯；沒指定就依位置交替。"""
    ink = craft.black()
    e = bpy.data.objects.new("mug", None)
    bpy.context.scene.collection.objects.link(e)
    kind = kind or ("goblet" if x > .5 else "tankard")
    parts = [craft.turned(0, 0, 0, craft.GOBLET if kind == "goblet" else craft.TANKARD, ink, name="cup")]
    if kind == "tankard":
        h = craft.curve([(.26, .66), (.44, .70), (.55, .52), (.50, .30), (.38, .22), (.30, .16), (.40, .08)], closed=False, n=5)
        parts.append(sb.tube("cuphandle", [Vector((a, 0, b)) for a, b in h], [.042 - .022 * i / len(h) for i in range(len(h))], ink, seg=10))
    for o in parts:
        o.parent = e
    e.matrix_world = (Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(turn), 4, "Z")
                      @ Matrix.Rotation(math.radians(tilt), 4, "Y") @ Matrix.Scale(.58, 4))


def hanging(x, y, z, top=11.0):
    ink = sb.M_("ink")
    limb([(x, y, z + .75), (x, y, top)], [.03, .03], ink)
    lathe(x, y, z + .55, [(.42, 0), (.1, .3)], ink, "cap", 6)
    lathe(x, y, z, [(.26, 0), (.34, .55)], sb.emis("lamp", (1.0, .88, .52)), "lamp", 6)
    lathe(x, y, z - .08, [(.36, 0), (.36, .08)], ink, "base", 6)
    for i in range(6):
        a = math.tau * i / 6
        limb([(x + .29 * math.cos(a), y + .29 * math.sin(a), z), (x + .37 * math.cos(a), y + .37 * math.sin(a), z + .56)],
             [.035, .035], ink)
    halo(x, y, z + .28, 1.6)


def table(turn=-6):
    """桌子只留一道桌緣：黑色桌面、燭光擦過的邊、垂下的鏤空桌巾。"""
    ink = craft.black()
    M = Matrix.Translation((0, -2.1, 0)) @ Matrix.Rotation(math.radians(turn), 4, "Z")
    parts = [block(-3.1, 3.1, -1.5, 1.5, TOP - .16, TOP, lit("tabletop", (.16, .11, .055), .3, 1.6, (.5, 3, 1), .008), "table"),
             block(-3.05, 3.05, -1.45, 1.45, -6, TOP - .16, ink, "cloth")]
    edge = sb.emis("table_rim", (.40, .30, .155))
    parts.append(sb.tube("rim", [Vector((-3.1, -1.5, TOP - .02)), Vector((0, -1.5, TOP - .02)), Vector((3.1, -1.5, TOP - .02))], [.014] * 3, edge, seg=6))
    pat = sb.emis("lacework", (.20, .148, .075))
    for i in range(16):                                          # 桌巾鏤空花邊
        c = -2.9 + i * .387
        arc = [Vector((c + .19 * math.cos(a), -1.52, TOP - .34 - .15 * math.sin(a))) for a in (math.pi * k / 10 for k in range(11))]
        parts.append(sb.tube("lace", arc, [.009] * 11, pat, seg=5))
        for dx, dz, r in ((0, .40, .028), (-.075, .36, .015), (.075, .36, .015), (0, .58, .013)):
            parts.append(sb.mesh("lace", [Vector((c + dx, -1.52, TOP - dz + r * 1.6)), Vector((c + dx + r, -1.52, TOP - dz)),
                                          Vector((c + dx, -1.52, TOP - dz - r * 1.6)), Vector((c + dx - r, -1.52, TOP - dz))], [(0, 1, 2, 3)], pat))
    for o in parts:
        o.matrix_world = M


def motes(n=130, seed=4):
    """飄在空氣裡的微塵，分三群、散佈在前中後；鏡頭一動就看得出遠近。"""
    rng = random.Random(seed)
    mat = sb.emis("lamp_mote", (.95, .80, .52))
    for g in range(3):
        verts, faces = [], []
        for _ in range(n // 3):
            a, q = rng.uniform(0, math.tau), 5.6 * math.sqrt(rng.random())
            c = Vector((q * math.cos(a), -1.5 + q * math.sin(a), rng.uniform(4.2, 10.5)))
            r = rng.uniform(.008, .022)
            k = len(verts)
            verts += [c + Vector(d) * r for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]
            faces += [(k + a, k + b, k + d) for a, b, d in ((0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5))]
        o = sb.mesh(f"drift{g}", verts, faces, mat)
        o["vel"] = (rng.uniform(-.10, .10), rng.uniform(-.05, .05), rng.uniform(.03, .09))


def curtain(x, y, width, side, top=14, seed=1, drop=16):
    """畫面邊緣的厚布幕：往內側漸薄、邊緣透光有流蘇，像劇場的側幕。"""
    rng = random.Random(seed)
    for layer, (mat, extra) in enumerate(((craft.black(), 0), (craft.sheer(.9, "drape"), .22))):
        nu, nv, verts, faces = 40, 110, [], []
        ph = rng.uniform(0, 6)
        for j in range(nv + 1):
            v = j / nv
            swell = 1 + .30 * math.sin(v * 3.6 + ph) - .35 * math.exp(-((v - .62) / .13) ** 2)      # 中段用繩子束起
            for i in range(nu + 1):
                u = i / nu
                w = (width + extra) * swell
                edge = .10 * math.sin(v * 21 + ph) + .05 * math.sin(v * 47 + ph) if i == nu else 0
                verts.append((x + side * (u * w + edge * layer), y + layer * .15 + .22 * math.sin(u * 15 + ph), top - drop * v))
        for j in range(nv):
            for i in range(nu):
                a = j * (nu + 1) + i
                faces.append((a, a + 1, a + nu + 2, a + nu + 1))
        sb.mesh("swaydrape", [Vector(q) for q in verts], faces, mat)["pivot"] = (x, y, top)


def room(glow=(.3, 6.3), window=None, lamp=None, hearth=False, drapes=(-1, 1)):
    """留白的燈幕：一塊透光的舊羊皮紙，光暈就是構圖；兩側厚布幕壓暗邊緣。"""
    clear()
    gx, gz = glow
    LIGHTS[:] = [((gx, 4.4, gz), 1.15, 2.2), ((gx + .8, 5.2, gz + 2.0), .26, 3.4)]
    block(-24, 24, 7, 7.4, -8, 20, lit("wallp", (.90, .70, .40), .34, .5, (1, 1, .55), .006), "backwall")
    if window is not None:                                       # 失焦的花窗，只當氣氛
        far = craft.sheer(.55, "tracery")
        w, b = window, 5.4
        for r in (1.5, 1.25):
            ring = [(w + r, 6.8, b)] + [(w + r * math.cos(a), 6.8, b + 2.6 + r * 1.25 * math.sin(a)) for a in (math.pi * i / 24 for i in range(25))] + [(w - r, 6.8, b)]
            limb(ring + [ring[0]], [.05] * (len(ring) + 1), far)
        for sx in (-.62, .62):
            arch = [(w + sx + .6 * math.cos(a), 6.8, b + 1.9 + .85 * math.sin(a)) for a in (math.pi * i / 16 for i in range(17))]
            limb([(w + sx + .6, 6.8, b)] + arch + [(w + sx - .6, 6.8, b)], [.035] * 19, far)
        for k in range(6):
            a = math.tau * k / 6
            craft_ring = [(w + .24 * math.cos(a) + .22 * math.cos(t), 6.8, b + 3.35 + .24 * math.sin(a) + .22 * math.sin(t)) for t in (math.tau * i / 16 for i in range(17))]
            limb(craft_ring, [.025] * 17, far)
    if hearth:                                                   # 火光從左下方透上來
        LIGHTS.append(((-5.4, 4.8, 3.6), 1.5, 1.9))
    if lamp is not None:
        hanging(lamp, 1.2, 8.3)
    table()
    motes()
    for sd in drapes:
        curtain(sd * 4.6, -5.6, 1.15, -sd, seed=3 + sd)


CENTER = Vector((0, -2.1, 0))


def wall_features(r, far, windows=((112, 1.0), (238, .8))):
    """牆上每個方向都有不同的東西，鏡頭繞到哪都認得出位置；中間留白。角度 90=正面鏡頭看到的那面牆。"""
    glow = sb.emis("pane_glow", (1.0, .86, .55), .5)
    arc = lambda cx, cz, a, b, n=24, t0=0, t1=math.pi: [(cx + a * math.cos(t), cz + b * math.sin(t)) for t in (t0 + (t1 - t0) * i / n for i in range(n + 1))]

    def side(deg):
        M = Matrix.Translation(CENTER) @ Matrix.Rotation(math.radians(deg - 90), 4, "Z") @ Matrix.Translation((0, r - .25, 0))
        def line(pts, w, mat=far, dy=0):
            limb([M @ Vector((x, dy, z)) for x, z in pts], [w] * len(pts), mat)
        def fill(pts, mat=far, dy=0):
            sb.mesh("tracery", [M @ Vector((x, dy, z)) for x, z in pts], [tuple(range(len(pts)))], mat)
        return line, fill

    # 花窗：一大一小
    for deg, k in windows:
        line, _ = side(deg)
        b = 5.6
        for q in (1.5 * k, 1.25 * k):
            line([(q, b)] + arc(0, b + 2.6 * k, q, 1.25 * q) + [(-q, b), (q, b)], .05)
        for sx in (-.62 * k, .62 * k):
            line(arc(sx, b + 1.9 * k, .6 * k, .85 * k), .035)
        line([(0, b), (0, b + 2 * k)], .035)
        for i in range(6):
            t = math.tau * i / 6
            line(arc(.24 * k * math.cos(t), b + 3.35 * k + .24 * k * math.sin(t), .22 * k, .22 * k, 16, 0, math.tau), .025)
    # 拱門：木板門、鐵鉸鏈、門上小窗
    line, fill = side(25)
    line([(1.45, 2.4)] + arc(0, 6.4, 1.45, 1.5) + [(-1.45, 2.4)], .09)
    line([(1.2, 2.4)] + arc(0, 6.4, 1.2, 1.25) + [(-1.2, 2.4)], .035)
    for x in (-.72, -.24, .24, .72):
        line([(x, 2.4), (x, 6.4 + 1.2 * math.sqrt(1 - (x / 1.2) ** 2))], .022)
    for z in (4.0, 6.3):
        line([(-1.2, z), (-.3, z), (-.1, z + .14), (.05, z), (-.1, z - .14), (-.3, z)], .035)
    line(arc(.85, 4.9, .13, .13, 16, 0, math.tau), .03)
    # 酒架：三層瓶子
    line, fill = side(168)
    rng = random.Random(6)
    for z in (4.7, 6.1, 7.5):
        line([(-2.0, z), (2.0, z)], .05)
        x = -1.8
        while x < 1.7:
            w, h = rng.uniform(.12, .2), rng.uniform(.55, .95)
            if rng.random() < .78:
                fill([(x - w, z), (x + w, z), (x + w, z + h * .58), (x + w * .35, z + h * .72), (x + w * .35, z + h), (x - w * .35, z + h), (x - w * .35, z + h * .72), (x - w, z + h * .58)])
            x += w * 2 + rng.uniform(.10, .3)
    line([(-2.0, 3.0), (-2.0, 8.9), (0, 9.4), (2.0, 8.9), (2.0, 3.0)], .06)
    # 壁爐：石拱、爐火、壁爐台
    line, fill = side(302)
    line([(1.5, 2.4), (1.5, 5.4), (-1.5, 5.4), (-1.5, 2.4)], .11)
    line([(-1.95, 5.62), (1.95, 5.62)], .10)
    line([(1.1, 2.4)] + arc(0, 3.9, 1.1, .95) + [(-1.1, 2.4)], .05)
    fill([(1.05, 2.4)] + arc(0, 3.9, 1.05, .9) + [(-1.05, 2.4)], glow, .05)
    line([(-1.2, 5.7), (-.95, 13)], .05)
    line([(1.2, 5.7), (.95, 13)], .05)
    for x, h in ((-1.3, .5), (-1.0, .32), (1.2, .42)):
        line([(x, 5.7), (x, 5.7 + h)], .045)


def grove():
    """可以環繞的夜路：四周都有樹、霧、遠山；月亮在一邊，剛離開的酒館在另一邊。"""
    forest(moon=(-3, 27), near=False)
    ink = sb.M_("ground")
    for o in list(bpy.data.objects):
        if o.name.startswith("scroll_tree"):
            bpy.data.objects.remove(o)
    rng = random.Random(21)
    c = Vector((.7, 0, 0))
    before = set(bpy.data.objects)
    for i, deg in enumerate((12, 50, 118, 150, 196, 232, 262, 312, 338)):
        d = (11.5, 17, 13, 20, 12, 18, 14, 12, 19)[i]
        a = math.radians(deg)
        tree(c.x + d * math.cos(a), c.y + d * math.sin(a), rng.uniform(12, 15), rng.uniform(.3, .4), 60 + i, rng.uniform(-.12, .12))
    far = sb.emis("hill_far", (.25, .185, .10))
    for d, base, amp, seed in ((52, 2.6, 2.2, 1), (40, 1.2, 1.3, 2)):                       # 遠山，繞一整圈
        g = random.Random(seed)
        ph = [(g.randint(2, 9), g.uniform(0, 6.28), g.uniform(.3, 1)) for _ in range(5)]
        n = 180
        top = [base + amp * sum(w * math.sin(k * math.tau * i / n + q) for k, q, w in ph) / 2.2 for i in range(n)]
        ring = [(c.x + d * math.cos(math.tau * i / n), c.y + d * math.sin(math.tau * i / n)) for i in range(n)]
        v = [(x, y, -6) for x, y in ring] + [(x, y, max(z, .3)) for (x, y), z in zip(ring, top)]
        sb.mesh("hill_ring", v, [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], far if d > 45 else sb.emis("hill_near", (.17, .125, .066)))
    # 酒館：兩人剛走出來的地方，窗裡有燈
    M = Matrix.Translation((25, -9, FLOOR)) @ Matrix.Rotation(math.radians(70), 4, "Z")
    dark, lamp = sb.emis("hill_inn", (.10, .073, .038)), sb.emis("lamp_window", (1.0, .84, .48))
    q = lambda pts, mat, dy=0: sb.mesh("inn", [M @ Vector((x, dy, z)) for x, z in pts], [tuple(range(len(pts)))], mat)
    for dy in (0, -4):
        q([(-4, -2), (4, -2), (4, 3.6), (4.7, 3.4), (.6, 8.4), (-.2, 8.4), (-4.7, 3.4), (-4, 3.6)], dark, dy)
        q([(2.0, 5.5), (2.7, 5.5), (2.7, 8.8), (2.0, 8.8)], dark, dy)
    for sgn in (.06, -4.06):
        for x, z, w, h in ((-2.4, 1.4, .55, .9), (2.3, 1.4, .55, .9), (0, 4.9, .45, .8)):
            q([(x - w, z)] + [(x + w, z)] + [(x + w * math.cos(t), z + h + w * math.sin(t)) for t in (math.pi * i / 10 for i in range(11))], lamp, sgn)
        q([(-.6, -1), (.6, -1), (.6, 2.0), (0, 2.6), (-.6, 2.0)], sb.emis("hill_door", (.045, .032, .017)), sgn)
    # 路邊的木籬笆，斷斷續續
    for deg in list(range(200, 262, 5)) + list(range(28, 70, 5)):
        a = math.radians(deg)
        x, y = c.x + 9.2 * math.cos(a), c.y + 9.2 * math.sin(a)
        h = rng.uniform(1.0, 1.5)
        limb([(x, y, FLOOR - .2), (x + rng.uniform(-.1, .1), y, FLOOR + h)], [.07, .045], ink)
        b = math.radians(deg + 5)
        if rng.random() < .8:
            limb([(x, y, FLOOR + .75), (c.x + 9.2 * math.cos(b), c.y + 9.2 * math.sin(b), FLOOR + .7 + rng.uniform(-.1, .1))], [.035, .03], ink)
    for n in bpy.context.scene.world.node_tree.nodes:              # 月亮只留一顆，別疊出蛋形
        if n.type == "MAP_RANGE":
            n.inputs["From Min"].default_value, n.inputs["From Max"].default_value = 2, 3
    ramp = next(n for n in bpy.context.scene.world.node_tree.nodes if n.type == "VALTORGB").color_ramp   # 背月的天空也要夠亮，剪影才看得見
    for el in ramp.elements:
        k = min(max((el.position - .1) / .9, 0), 1)
        el.color = (.105 + .125 * k, .073 + .09 * k, .034 + .043 * k, 1)


def arena(power=1.0, windows=((112, 1.0), (238, .8)), lamps=((-5.2, 3.4, 8.8), (5.4, 2.6, 9.3), (6.0, -7.0, 8.7), (-5.6, -6.8, 9.2))):
    """可以環繞拍攝的酒館：牆是一整圈，背光永遠在鏡頭對面。"""
    clear()
    LIGHTS[:] = [((0, 8.0, 6.3), 1.15 * power, 2.9), ((0, 9.0, 8.6), .26 * power, 4.6)]
    mat = lit("wallp", (.90, .70, .40), .34, .45, (1, 1, .55), .006)
    n, r = 96, 13.0
    ring = [(CENTER.x + r * math.cos(math.tau * i / n), CENTER.y + r * math.sin(math.tau * i / n)) for i in range(n)]
    verts = [(x, y, z) for z in (-8, 46) for x, y in ring]
    o = sb.mesh("backwall", verts, [((i + 1) % n, i, n + i, n + (i + 1) % n) for i in range(n)], mat)   # 法線朝內
    o.data.shade_smooth()
    dark = craft.black()
    low = [(CENTER.x + (a - CENTER.x) * .985, CENTER.y + (b - CENTER.y) * .985, z) for z in (-8, 2.9) for a, b in ring]
    sb.mesh("wainscot", low, [((i + 1) % n, i, n + i, n + (i + 1) % n) for i in range(n)], dark)
    sb.mesh("floor", low[:n], [tuple(range(n))], dark).location.z = 8 + FLOOR
    far = craft.sheer(.55, "tracery")
    wall_features(r, far, windows)
    for x, y, z in lamps:
        hanging(x, y, z, 14)
    table(0)
    motes(105)
    bpy.context.scene["orbit"] = 1


def follow(cam):
    """背光跟著鏡頭繞，永遠從人物後面打過來。"""
    d = Vector((CENTER.x - cam.x, CENTER.y - cam.y, 0)).normalized()
    m = bpy.data.materials.get("wallp")
    for node in m.node_tree.nodes:
        if node.label in ("light0", "light1"):
            far, z = ((10.4, 6.3), (11.4, 8.6))[int(node.label[-1])]
            node.inputs[0].default_value = (*(CENTER + d * far).xy, z)


def orbit(a0, a1, r, z, look, lens, roll=(0, 0), on=None, n=9):
    """繞著桌子走的鏡頭：角度 0=正面、90=右側、180=背後；其餘參數都是（起, 終）；on=焦點鎖定的人。"""
    keys = []
    for i in range(n):
        t = i / (n - 1)
        mix = lambda p: p[0] + (p[1] - p[0]) * t
        a = math.radians(a0 + (a1 - a0) * t)
        L = Vector(look[0]).lerp(Vector(look[1]), t)
        pos = Vector((CENTER.x + mix(r) * math.sin(a), CENTER.y - mix(r) * math.cos(a), mix(z)))
        sharp = (Vector(on) - pos).length / (L - pos).length if on else 1.0
        keys.append((t, tuple(pos), tuple(L), mix(lens), mix(roll), sharp))
    return keys


# ---------------------------------------------------------------- 觀眾：跟主角同一套骨架，換髮型與衣服
def villager(src, kind):
    """src=達叔的骨架。kind：lady 盤髮長裙、cap 扁帽小鬍子、cloak 寬簷帽斗篷、youth 長髮青年。"""
    rig = sb.copy_rig(src)
    sb.drop(rig, "cut", "tophat", "hatband", "cape", "collar", "goatee", "tail", "hair", "lapel", "bow")
    if kind == "lady":
        sb.drop(rig, "chin", "coat_front")
    ink, deep, cloth = sb.M_("ink"), sb.M_("ink_deep"), sb.M_("cloth")
    rng = random.Random(kind)

    def add(pts, radii, bone, mat=ink, **kw):
        o = sb.tube("v_part", [sb.P(*q) for q in pts], [sb.R(r) for r in radii], mat, **kw)
        sb.attach(o, rig, bone)

    def strand(x, y, dx, dy, w=7):
        d = rng.uniform(-.3, .3)
        add([(x, y, d), (x + dx * .5 + rng.uniform(-5, 5), y + dy * .5, d), (x + dx, y + dy, d)], (w, w * .7, .6), "head", deep)

    if kind == "lady":
        add([(596, 676, 0), (640, 664, 0), (676, 694, 0), (680, 740, 0)], (20, 34, 32, 14), "head", deep)
        add([(668, 662, 0), (690, 640, 0), (706, 622, 0)], (24, 30, 14), "head", deep)
        for i in range(7):
            strand(684 + i * 3, 640 + i * 14, rng.uniform(16, 34), rng.uniform(-14, 26), 5)
        add([(612, 850, 0), (660, 842, 0), (706, 866, 0), (738, 960, 0)], (34, 44, 40, 5), "chest", cloth)
        add([(664, 1080, 0), (668, 1190, 0), (674, 1400, 0), (682, 1690, 0)], (40, 72, 104, 142), "pelvis", cloth)
    elif kind == "cap":
        add([(556, 690, 0), (600, 672, 0), (652, 662, 0), (694, 690, 0)], (6, 24, 36, 20), "head", ink)
        for i in range(8):
            strand(664 + rng.uniform(0, 18), 706 + i * 7, rng.uniform(14, 28), rng.uniform(4, 20), 6)
        add([(588, 762, -.1), (566, 766, -.1), (544, 754, -.1)], (9, 8, 1), "head", deep)
        add([(640, 860, 0), (660, 1000, 0), (676, 1180, 0), (700, 1340, 0)], (52, 48, 62, 78), "spine", cloth, squash=.6)
        add([(612, 838, 0), (650, 846, -.1), (694, 832, 0)], (16, 20, 16), "chest", ink)
    elif kind == "cloak":
        add([(520, 704, 0), (575, 688, 0), (640, 680, 0), (735, 694, 0)], (3, 11, 13, 3), "head", ink, squash=5)
        add([(640, 690, 0), (646, 640, 0), (662, 596, 0)], (52, 44, 22), "head", ink)
        add([(596, 772, -.05), (580, 806, -.05), (572, 836, -.05)], (22, 14, 1), "head", deep)
        add([(640, 826, 0), (662, 900, 0), (690, 1060, 0), (716, 1300, 0)], (40, 74, 92, 116), "chest", cloth, squash=.7)
    else:
        for i in range(26):
            a = math.radians(rng.uniform(5, 150))
            strand(630 + 50 * math.cos(a), 716 - 56 * math.sin(a), 24 + 16 * math.cos(a), rng.uniform(50, 118), 9)
        add([(604, 672, 0), (650, 660, 0), (684, 700, 0)], (16, 26, 26), "head", deep)
        add([(645, 850, 0), (658, 985, 0), (670, 1130, 0)], (50, 44, 50), "spine", cloth, squash=.6)
    import faces
    faces.snug(rig, 0 if kind in ("lady", "cloak") else 4)
    return rig


def folk(rig, x, y, right, scale=.80, lean=0.0, hand=(1.5, .5), other=(.9, .45), turn=0.0, nod=0.0):
    """擺一位觀眾；turn 正值＝往鏡頭這邊側轉。hand/other 是兩手相對骨盆的位置（往面向的方向為正）。"""
    f = 1 if right else -1
    at = put(rig, x, y, FLOOR + 4.1 * scale, scale, -f * lean, right)
    if nod:
        sb.aim(rig, "head", *at(f * nod, 3.45), y)
    for side, (hx, hz) in (("L", hand), ("R", other)):
        up = hz > 1.5
        sb.arm(rig, side, at(f * (.75 if not up else hx * .75), .75 if not up else 1.9), at(f * hx, hz),
               at(f * (hx + (.35 if not up else .1)), hz + (.02 if not up else .5)), y)
    if turn:
        spin(rig, -turn if right else turn)
    return rig


def cast(master, *kinds):
    """一次做好需要的觀眾（要在角色擺姿勢之前複製）。"""
    return [villager(master, k) for k in kinds]


def spin(rig, deg):
    p = rig.matrix_world @ rig.pose.bones["pelvis"].head
    rig.matrix_world = (Matrix.Translation(p) @ Matrix.Rotation(math.radians(deg), 4, "Z")
                        @ Matrix.Translation(-p) @ rig.matrix_world)
    bpy.context.view_layer.update()


def put(rig, x, y, z, scale, lean=0.0, right=False):
    sb.stand(rig, *px(x, y, z), scale, y, face_right=right, lean=lean)
    return lambda dx, dz: px(x + dx * scale, y, z + dz * scale)


def uncle_da(master, x=1.0, y=.2, lean=0.0, offer=0.0, turn=24):
    """達叔站在桌後，左手把硬幣遞到桌子中間。"""
    at = put(master, x, y, 3.65, .84, lean)
    sb.arm(master, "L", at(-.95, 1.1 + .3 * offer), at(-1.75, .75 + .9 * offer), at(-2.05, .8 + 1.0 * offer), y)
    sb.arm(master, "R", at(.7, 1.0), at(-.25, .4), at(-.6, .4), y)
    spin(master, turn)


def xiao_cai(xc, x=3.35, y=-1.3, turn=-16, droop=0.0, lift=0.0, scale=.76):
    at = put(xc, x, y, FLOOR + 4.1 * scale, scale)
    if droop:
        sb.aim(xc, "neck", *at(-.7 * droop - .05, 2.75 - .5 * droop), y)
        sb.aim(xc, "head", *at(-.7 * droop - .50, 3.13 - .5 * droop), y)
    sb.arm(xc, "L", at(-.7, .75 + lift), at(-1.5, .45 + lift * 1.9), at(-1.9, .5 + lift * 2.2), y)
    sb.arm(xc, "R", at(.6, .7), at(-.1, .3), depth=y)
    if turn:
        spin(xc, turn)


def hand_at(rig):
    return rig.matrix_world @ rig.pose.bones["hand.L"].tail


COIN = .078                                             # 照真實比例：直徑約手長的五分之一，靠發光突顯


def coin3(c, r=.078, glow=True):
    """硬幣是全片最亮的東西：亮面、深色刻紋、一圈微光。"""
    x, y, z = c
    out = []

    def face(rad, dy, mat, pts=None):
        ring = pts or [(rad * math.cos(a), rad * math.sin(a)) for a in (math.tau * i / 48 for i in range(48))]
        o = sb.mesh("coin_part", [(x + u, y + dy, z + w) for u, w in ring], [tuple(range(len(ring)))], mat)
        out.append(o)

    dark, gold = sb.emis("coin_dark", (.34, .245, .11)), sb.emis("coin_gold", (1.0, .90, .60))
    teeth = [((r if i % 2 else r * .955) * math.cos(a), (r if i % 2 else r * .955) * math.sin(a)) for i, a in enumerate(math.tau * i / 72 for i in range(72))]
    face(r, 0, dark, teeth)
    face(r * .88, -.006, gold)
    face(r * .74, -.012, dark)
    face(r * .70, -.018, gold)
    star = [((r * .54 if i % 2 == 0 else r * .20) * math.sin(math.tau * i / 16), (r * .54 if i % 2 == 0 else r * .20) * math.cos(math.tau * i / 16)) for i in range(16)]
    face(0, -.024, dark, star)
    face(r * .10, -.03, gold)
    if glow:
        for k, a in ((3.2, .85), (7.5, .55), (15, .22)):          # 三層光：核心亮、外圈柔
            h = halo(x, y + .05, z, r * k, a)
            h.name = "coin_glow"
            out.append(h)
    return out


def coin_solid(c, r=.078):
    """有厚度、兩面不同的硬幣（正面星、背面月），翻轉特寫用。以 c 為中心，正面朝 -y。"""
    c = Vector(c)
    dark, gold, edge = sb.emis("coin_dark", (.34, .245, .11)), sb.emis("coin_gold", (1.0, .90, .60)), sb.emis("coin_edge", (.72, .54, .26))
    out, th = [], r * .10
    circ = lambda q, n=48: [(q * math.cos(math.tau * i / n), q * math.sin(math.tau * i / n)) for i in range(n)]

    def face(sgn, pts, k, mat):
        out.append(sb.mesh("coin_part", [c + Vector((u * r, sgn * (th + k * r * .012), w * r)) for u, w in pts], [tuple(range(len(pts)))], mat))
    star = [((.54 if i % 2 == 0 else .2) * math.sin(math.tau * i / 16), (.54 if i % 2 == 0 else .2) * math.cos(math.tau * i / 16)) for i in range(16)]
    a0 = math.radians(62)
    moon = [(.5 * math.cos(t), .5 * math.sin(t)) for t in (a0 + (math.tau - 2 * a0) * i / 24 for i in range(25))]
    x0, y0 = moon[-1]
    R = math.hypot(x0 - .42, y0)
    b0 = math.atan2(-y0, x0 - .42)
    moon += [(.42 + R * math.cos(t), R * math.sin(t)) for t in (-b0 - (math.tau - 2 * b0) * i / 24 for i in range(1, 24))]
    for sgn, mark in ((-1, star), (1, moon)):
        for k, (pts, mat) in enumerate(((circ(1), dark), (circ(.90), gold), (circ(.76), dark), (circ(.72), gold), (mark, dark))):
            face(sgn, pts, k, mat)
    n = 72                                                       # 側邊的齒紋
    ring = [c + Vector((r * math.cos(math.tau * i / n), y, r * math.sin(math.tau * i / n))) for y in (-th, th) for i in range(n)]
    for j, mat in ((0, edge), (1, dark)):
        out.append(sb.mesh("coin_part", ring, [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(j, n, 2)], mat))
    for k, a in ((3.2, .6), (7.5, .4)):
        h = halo(c.x, c.y + .02, c.z, r * k, a)
        h.name = "coin_glow"
        out.append(h)
    return out


# ---------------------------------------------------------------- 樹林
def tree(x, y, h, r, seed, lean=0.0):
    rng = random.Random(seed)
    mat = sb.M_("ground")
    out = []

    def grow(p, d, length, rad, level):
        pts, n = [p], 5 if level == 0 else 4
        for _ in range(n):
            d = (d + Vector([rng.uniform(-.28, .28) for _ in range(3)]) * (.55 if level == 0 else 1.1)).normalized()
            p = p + d * length / n
            pts.append(p)
        radii = [max(rad * (1 - .75 * i / n), .012) for i in range(n + 1)]
        if level == 0:
            radii[0] *= 1.7
        out.append(sb.tube("scroll_tree", pts, radii, mat, seg=9 if level == 0 else 5))
        if level < 3:
            for _ in range(5 if level == 0 else 3):
                i = rng.randint(2, n)
                side = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-.15, .75))).normalized()
                grow(pts[i], (d * .45 + side).normalized(), length * rng.uniform(.38, .58), radii[i] * .62, level + 1)

    grow(Vector((x, y, FLOOR - .2)), Vector((lean, 0, 1)).normalized(), h, r, 0)
    return out


def sky(moon):
    """天空做成環繞整個場景的背景，鏡頭轉到哪都是真的遠方。"""
    w = bpy.data.worlds.new("night")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    N, K = nt.nodes.new, nt.links.new
    tc, dot, ramp, noise, add = (N("ShaderNodeTexCoord"), N("ShaderNodeVectorMath"), N("ShaderNodeValToRGB"),
                                 N("ShaderNodeTexNoise"), N("ShaderNodeMath"))
    dot.operation = "DOT_PRODUCT"
    dot.inputs[1].default_value = Vector(moon).normalized()
    K(tc.outputs["Generated"], dot.inputs[0])
    noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = 3.2, 6
    K(tc.outputs["Generated"], noise.inputs["Vector"])
    off = N("ShaderNodeMath")
    off.operation = "MULTIPLY_ADD"
    off.inputs[1].default_value, off.inputs[2].default_value = .20, -.10
    K(noise.outputs[0], off.inputs[0])
    K(dot.outputs["Value"], add.inputs[0])
    K(off.outputs[0], add.inputs[1])
    cr = ramp.color_ramp
    for p, c in ((.1, (.02, .014, .007)), (.6, (.055, .038, .018)), (.85, (.12, .084, .039)), (1.0, (.23, .163, .077))):
        el = cr.elements.new(p)
        el.color = (*c, 1)
    cr.elements.remove(cr.elements[0])
    for el in cr.elements:                              # 預設的白色端點和新的重疊，一起蓋成夜色
        if el.position > .99:
            el.color = (.23, .163, .077, 1)
    K(add.outputs[0], ramp.inputs[0])
    disc, mix, bg = N("ShaderNodeMapRange"), N("ShaderNodeMix"), N("ShaderNodeBackground")
    disc.inputs["From Min"].default_value, disc.inputs["From Max"].default_value = .9905, .9925
    K(dot.outputs["Value"], disc.inputs["Value"])
    mix.data_type = "RGBA"
    K(disc.outputs[0], mix.inputs["Factor"])
    K(ramp.outputs[0], mix.inputs[6])
    mix.inputs[7].default_value = (1.5, 1.25, .8, 1)
    K(mix.outputs[2], bg.inputs["Color"])
    K(bg.outputs[0], N("ShaderNodeOutputWorld").inputs["Surface"])


def forest(moon=(2, 25), near=True):
    """精簡的樹林：月亮、幾棵樹分三層，地面是一條黑色剪影。"""
    clear()
    sky((moon[0] / 75, 1, moon[1] / 95))
    x, z = moon
    disc = lathe(0, 0, 0, [(.001, 0), (12.5, 0), (12.5, .01)], sb.emis("lamp_moon", (.97, .90, .68)), "moon", 64)
    disc.matrix_world = Matrix.Translation((x, 58, z)) @ Matrix.Rotation(math.pi / 2, 4, "X")
    ink = sb.M_("ground")
    rng = random.Random(8)
    LIGHTS[:] = [((4, 26, 14), 1.5, 14.0), ((-2.6, -1.0, 3.0), .5, 1.8)]
    path = lit("path", (.36, .255, .125), .5, .7, (.3, 1.3, 1), .015)
    verts, faces, nx, ny = [], [], 70, 24
    for j in range(ny):
        for i in range(nx):
            y = -20 + 60 * j / (ny - 1)
            verts.append((-60 + 120 * i / (nx - 1), y, FLOOR + min(max(abs(y + .3) - 2.6, 0) * .10, 1.5) * rng.uniform(.6, 1.2)))
    for j in range(ny - 1):
        for i in range(nx - 1):
            a = j * nx + i
            faces.append((a, a + 1, a + nx + 1, a + nx))
    sb.mesh("terrain", verts, faces, path)
    spots = [(-8, 3.4, 13, .34), (6.5, 4.2, 14, .38), (-21, 3.8, 13, .34), (-16, 13, 14, .4), (-3, 15, 14, .4),
             (12, 14, 15, .42), (-30, 14, 14, .4), (24, 15, 14, .4)]
    if near:
        spots += [(-11, -5.0, 14, .28)]
    for k, (a, y, h, r) in enumerate(spots):
        tree(a, y, h, r, 40 + k, rng.uniform(-.12, .12))
    for k in range(150):
        a, y = rng.uniform(-34, 34), rng.choice((rng.uniform(-7, -3.4), rng.uniform(2.6, 8)))
        h, w = rng.uniform(.3, 1.0), rng.uniform(-.4, .4)
        sb.mesh("scroll_grass", [(a - .04, y, FLOOR), (a + .04, y, FLOOR), (a + w, y, FLOOR + .3 + h)], [(0, 1, 2)], ink)
    haze((.15, .106, .05), 13, 30, .78)


def walkers(master, xc, mx=-.9, gx=2.35):
    """兩人往左走；提燈掛在達叔手上。"""
    for rig, x, y, z, s in ((master, mx, 0, 3.72, .86), (xc, gx, -.4, 3.08, .70)):
        at = put(rig, x, y, z, s)
        front, back = ("L", "R") if sb.POSE else ("R", "L")
        sb.aim(rig, f"thigh.{front}", *at(-.6, -1.66), y)
        sb.aim(rig, f"shin.{front}", *at(-1.0, -3.73), y)
        sb.aim(rig, f"thigh.{back}", *at(.53, -1.66), y)
        sb.aim(rig, f"shin.{back}", *at(1.27, -3.53), y)
        rig["at"] = 1
    at = lambda dx, dz: px(mx + dx * .86, 0, 3.72 + dz * .86)
    sb.arm(master, "L", at(-1.0, .85), at(-1.65, .9), at(-1.9, .85), 0)
    h = hand_at(master)
    ink = sb.M_("ink")
    x, y, z = h.x, h.y, h.z - 1.15
    limb([(x, y, h.z), (x, y, z + .72)], [.02, .02], ink)
    lathe(x, y, z + .5, [(.3, 0), (.08, .24)], ink, "cap", 6)
    lathe(x, y, z, [(.19, 0), (.24, .5)], sb.emis("lamp", (1.0, .88, .52)), "lamp", 6)
    lathe(x, y, z - .07, [(.27, 0), (.27, .07)], ink, "base", 6)
    for i in range(6):
        a = math.tau * i / 6
        limb([(x + .21 * math.cos(a), y + .21 * math.sin(a), z), (x + .26 * math.cos(a), y + .26 * math.sin(a), z + .5)],
             [.025, .025], ink)
    halo(x, y, z + .25, 2.0, .45)


# ---------------------------------------------------------------- 九鏡
def gone(*rigs):
    for r in rigs:
        sb.remove([*r.children, r])


def shot1():
    """前景斗篷客的背影慢慢滑開，露出一桌聊天的人。"""
    p = sb.POSE
    master, xc = sb.load()
    lady, cap, cloak, youth = cast(master, "lady", "cap", "cloak", "youth")
    gone(master)
    room(glow=(.1, 6.4), window=2.6)
    folk(cap, -2.45, -.35, True, lean=-3 + 7 * p, hand=(1.35, .55 + 1.0 * p), nod=.35, turn=-14)
    folk(lady, -.95, .6, True, .78, lean=5 - 8 * p, hand=(1.2, .6 + .5 * (1 - p)), turn=24)
    folk(youth, 1.0, .6, False, .79, lean=-4 + 9 * p, hand=(1.4, .6 + .7 * p), turn=26)
    folk(cloak, -3.5, -5.6, True, .86, lean=3 * p, turn=-38)
    xiao_cai(xc, 2.65, -.35)
    candle(-1.9, -2.6)
    mug(-1.0, -1.0, TOP + .75 * p, tilt=-16 * p, turn=170)
    mug(.3, -1.4)
    mug(1.7, -2.2, turn=30)
    return [(0, (-2.4, -13.4, 6.1), (-.5, 0, 6.5), 46, -1), (1, (.7, -11.0, 5.8), (.15, 0, 6.15), 47, 0)]


def handshot(master_hand, name, other=None, mix=0.0, orbit_deg=0.0):
    """手的特寫：用角色自己的手。回傳攝影機路徑。小菜背後的人在聊天，達叔背後的人都湊過來。"""
    import faces
    master, xc = sb.load()
    a, b, c = cast(master, "cap", "lady", "youth")
    gone(xc if master_hand else master)
    arena(.60)                                          # 背光壓暗，硬幣才會是最亮的
    who = master if master_hand else xc
    if master_hand:
        uncle_da(master, 1.5, -.9, offer=1.0, turn=24)
        folk(a, -2.9, 1.5, True, .84, lean=12, turn=14)
        folk(b, -1.25, 2.6, True, .80, lean=9, turn=26)
        folk(c, 2.6, 2.4, False, .80, lean=9, turn=10)
        for r in (a, b, c):
            faces.mouth(r, .35)
    else:
        xiao_cai(xc, 2.5, -1.2, turn=24, lift=.62, scale=.84)
        gone(b, c)
    x0, y0 = sb.screen(who, "hand.L")                    # 手腕自然往上抬
    sb.aim(who, "hand.L", x0 - 300, y0 - 330, 0)
    faces.grip(who, name, other=other, mix=mix)
    W, B = who.matrix_world, who.pose.bones
    h = W @ B["hand.L"].tail
    if name == "pinch":
        tips = [W @ B[f"finger{k}_2.L"].tail for k in (1, 2, 4)]
        c = sum(tips, Vector()) / 3
        out = (c - W @ B["hand.L"].head).normalized()
        coin3(Vector((c.x + out.x * .02, min(q.y for q in tips) - .05, c.z + out.z * .02)), COIN)
    candle(-2.5, -.6)
    q = math.radians(orbit_deg)
    d = Vector((-.45, -4.3, -.3))
    pos = h + Vector((d.x * math.cos(q) - d.y * math.sin(q), d.x * math.sin(q) + d.y * math.cos(q), d.z))
    if not master_hand:                                 # 背對著小菜，跟畫面外的人聊天
        folk(a, pos.x + (h.x - .70 - pos.x) * (1.4 - pos.y) / (h.y - pos.y), 1.4, False, .82)
        faces.mouth(a, .6)
    f = (h - pos).length / (h + Vector((.05, 0, .42)) - pos).length
    return [(k, tuple(pos), tuple(h + Vector((.05, 0, .42))), 52, 0, f) for k in (0, 1)]


def closeup(master_hand):
    p = sb.POSE
    master, xc = sb.load()
    a, b = cast(master, "cap", "lady")
    gone(master if not master_hand else xc)
    who = master if master_hand else xc
    room(glow=(-.4, 6.2), window=None, lamp=None)
    looking = master_hand or p                          # 小菜那次，大家手都張開了才轉頭
    folk(a, -4.3, 1.4, True, .84, lean=8 if master_hand else 0, turn=14)
    folk(b, -2.4, 2.4, bool(looking), .82, lean=7 if master_hand else 0, turn=24)
    if master_hand:
        put(master, 3.3, -2.1, 3.2, .84)
    else:
        put(xc, 3.1, -2.1, 3.3, .84)
    for o in list(who.children):                        # 特寫手接到身體上，拿掉原本的左手
        if o.parent_bone.endswith(".L") and not o.parent_bone.startswith(("thigh", "shin", "foot")):
            bpy.data.objects.remove(o)
    s = .56
    sb.big_hand(master=master_hand, ox=20, oy=50, s=s, fist=not p, depth=-2.4)
    cx, cy, cd = 540 + (655 - 540) * s + 20, 960 + (1108 - 960) * s + 50, -2.4 - .55 * s - .12
    coin3(sb.P(cx, cy, cd), 50 * s / sb.PPU * (sb.D + cd) / sb.D * 1.05)
    candle(-2.3, -1.2)
    mug(-1.5, -.9, turn=60)


def shot2():
    """小菜的手；後面的人還在聊，等轉過頭，硬幣已經不見。"""
    closeup(False)
    return [(0, (2.0, -11.2, 5.0), (.35, -1.8, 5.85), 52, -2), (1, (-1.5, -9.9, 5.4), (0, -1.8, 5.85), 52, 1)]


def shot3():
    """從聊天的兩人滑過去，停在垂頭的小菜。"""
    p = sb.POSE
    master, xc = sb.load()
    lady, cap, youth = cast(master, "lady", "cap", "youth")
    gone(master)
    room(glow=(2.2, 6.0), window=-2.6, lamp=-.6)
    folk(cap, -3.3, -1.2, True, lean=4, hand=(1.4, .55 + .3 * p), turn=-14)
    folk(youth, -.7, .7, not p, .79, lean=3, hand=(1.3, .6), turn=26)
    folk(lady, -3.4, -6.6, True, .84, lean=4 * p, turn=-40)
    xiao_cai(xc, 3.1, -.9, droop=.55 * p, scale=.80)
    candle(-1.5, -2.3)
    mug(-1.8, -1.9, turn=190)
    mug(1.55, -1.7, turn=20)
    return [(0, (1.0, -6.6, 5.3), (2.75, -.9, 6.0), 40, 3), (.4, (.2, -8.6, 5.9), (2.2, -.8, 6.3), 38, 1),
            (1, (-2.4, -14.6, 8.0), (.7, 0, 7.1), 36, -1)]


def shot4():
    """從爐火橫移過來，停在達叔身上；他一開口，大家轉向他。"""
    p = sb.POSE
    master, xc = sb.load()
    cap, lady, cloak = cast(master, "cap", "lady", "cloak")
    room(glow=(.8, 6.4), window=None, lamp=4.4, hearth=True)
    uncle_da(master, offer=.75 * p)
    xiao_cai(xc, 3.7, -1.5, scale=.72)
    folk(cap, -3.3, -1.2, True, lean=6 * p, hand=(1.35, .5), turn=-14)
    folk(lady, -1.45, .7, bool(p), .78, lean=3, turn=24)
    folk(cloak, -3.4, -6.4, True, .86, turn=-38)
    candle(-1.9, -2.6)
    mug(-1.3, -2.6, turn=190)
    mug(2.1, -2.4)
    return [(0, (-4.6, -13.0, 5.2), (-2.6, 0, 6.0), 46, 1), (.5, (-1.8, -12.4, 5.2), (-.5, 0, 6.2), 46, 0),
            (1, (.9, -10.2, 4.75), (.35, 0, 6.35), 49, 0)]


def close_in(p, master, xc, cap, lady, youth):
    uncle_da(master, lean=5 * p, offer=1.0)
    xiao_cai(xc, 3.9 - .3 * p, -1.5, scale=.72)
    folk(cap, -4.3 + .6 * p, -1.2, True, lean=15 * p, hand=(1.35, .5), turn=-14)
    folk(lady, -2.55 + .45 * p, .7, True, .78, lean=11 * p, hand=(1.2, .55), turn=24)
    folk(youth, 3.1 - .45 * p, .7, False, .78, lean=10 * p, hand=(1.2, .55), turn=26)


def shot5():
    """從達叔背後繞過整桌人，回到他正面、停在硬幣上。"""
    p = sb.POSE
    master, xc = sb.load()
    cap, lady, youth, cloak = cast(master, "cap", "lady", "youth", "cloak")
    arena()
    uncle_da(master, .15, .25, lean=3 * p, offer=1.0, turn=24)
    folk(cap, -3.35, -1.3, True, lean=9 * p, hand=(1.2, .5), turn=10)
    folk(lady, -2.0, .45, True, .78, lean=8 * p, hand=(1.1, .55), turn=30)
    folk(youth, 3.3, -1.0, False, .79, lean=9 * p, hand=(1.2, .55), turn=8)
    folk(cloak, -1.9, -4.6, True, .84, lean=7 * p, hand=(1.1, .5), turn=-62)
    xiao_cai(xc, 2.3, -4.5, turn=-58)
    coin3(hand_at(master) + Vector((0, -.05, .14)))
    candle(1.7, -1.7)
    mug(-1.7, -2.0, TOP + .5 * (1 - p), turn=190)
    mug(.9, -3.0, turn=20)
    mug(-.6, -3.1, turn=100, kind="goblet")
    return orbit(158, -10, (8.4, 7.4), (6.9, 5.0), ((0, -1.2, 5.9), (-.25, -.2, 6.15)), (32, 40), (-3, 1), on=(-.2, 0, 6.2))


def shot6():
    """達叔的手，鏡頭慢慢繞；後面的人全都湊過來看。"""
    closeup(True)
    return [(0, (-1.8, -11.0, 4.9), (.2, -1.8, 5.85), 52, 2), (1, (1.9, -9.9, 5.9), (.05, -1.8, 5.8), 52, -1)]


def shot7():
    """鏡頭往後一退，整桌人跳起來。"""
    p = sb.POSE
    master, xc = sb.load()
    cap, lady, youth = cast(master, "cap", "lady", "youth")
    room(glow=(0, 6.8), lamp=None, window=None)
    if p:
        uncle_da(master, offer=1.0)
        xiao_cai(xc, 3.9, -1.5, lift=.5, scale=.72)
        folk(cap, -4.1, -1.2, True, lean=-9, hand=(1.1, 3.5), other=(.1, 3.7), turn=-14)
        folk(lady, -2.3, .7, True, .78, lean=-7, hand=(.75, 2.9), other=(.45, 2.7), turn=24)
        folk(youth, 3.1, .7, False, .78, lean=-9, hand=(.9, 3.7), other=(-.2, 3.6), turn=26)
    else:
        close_in(1, master, xc, cap, lady, youth)
    candle(2.0, -2.5)
    mug(-1.9, -1.7, TOP + .22 * p, tilt=-88 * p, turn=170)
    mug(1.6, -2.6, turn=20)
    return [(0, (-.7, -9.3, 5.4), (-.4, -.2, 6.0), 50, -1), (.36, (-.6, -9.0, 5.4), (-.4, -.2, 6.0), 50, -1),
            (.62, (-.3, -13.6, 5.0), (0, 0, 6.6), 45, 1), (1, (1.3, -11.6, 5.2), (1.5, 0, 6.2), 48, 0)]


def shot8():
    """跟著兩人走，樹一層層往後退。"""
    master, xc = sb.load()
    forest()
    walkers(master, xc)
    y = -.4
    at = lambda dx, dz: px(2.35 + dx * .7, y, 3.08 + dz * .7)
    sb.aim(xc, "head", *at(-1.1, 3.0), y)
    sb.arm(xc, "L", at(-.55, .7), at(-.95, 0), at(-1.0, -.3), y)
    sb.arm(xc, "R", at(.55, .7), at(.4, -.2), depth=y)
    return [(0, (-2.6, -20.0, 3.4), (.4, 0, 6.6), 42, 1), (1, (2.4, -17.5, 3.6), (.7, 0, 6.2), 43, 0)]


def shot9():
    """小菜靠過去；鏡頭慢慢拉遠升高，月亮在兩人上方。"""
    p = sb.POSE
    master, xc = sb.load()
    forest(moon=(-3, 27), near=False)
    gx = 2.35 - .75 * p
    walkers(master, xc, gx=gx)
    y = -.4
    at = lambda dx, dz: px(gx + dx * .7, y, 3.08 + dz * .7)
    if p:
        sb.aim(xc, "spine", *at(-.35, 1.2), y)
        sb.aim(xc, "head", *at(-1.0, 3.5), y)
    sb.arm(xc, "L", at(-.7, .8), at(-1.2, .2 + .6 * p), depth=y)
    sb.arm(xc, "R", at(.5, .6), at(.4, -.3), depth=y)
    return [(0, (-1.2, -12.0, 4.2), (.3, 0, 5.4), 44, 0), (1, (1.6, -18.5, 4.4), (.3, 0, 7.4), 41, 0)]


SHOTS = [shot1, shot2, shot3, shot4, shot5, shot6, shot7, shot8, shot9]
