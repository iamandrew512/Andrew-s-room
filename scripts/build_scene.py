"""第 1 集主視覺：3D 骨架木偶 + 2D 剪影畫面（全部用發光材質，不打燈、不算體積霧）。

用法（Blender 5.x 或 pip 的 bpy 皆可）：
  blender -b -P scripts/build_scene.py -- --blend out.blend --render out.png
  python scripts/build_scene.py --blend out.blend --render out.png
選項：--engine CYCLES|EEVEE  --samples N  --scale 0.25..1.0

座標以參考圖的像素來設計：P(px, py, depth) 會換算成 1080x1920 畫面上的位置。
"""
import argparse
import math
import os
import random
import sys
import time

import bpy
import bmesh  # 要在 bpy 之後匯入
import numpy as np
from mathutils import Matrix, Vector, noise

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
ap = argparse.ArgumentParser()
ap.add_argument("--blend")
ap.add_argument("--render")
ap.add_argument("--engine", default="CYCLES", choices=["CYCLES", "EEVEE"])
ap.add_argument("--samples", type=int, default=24)
ap.add_argument("--raise", dest="raise_arm", type=float, default=0.0)
ap.add_argument("--scale", type=float, default=1.0)
args = ap.parse_args(argv)

random.seed(7)
PPU = 150.0            # 每個世界單位 = 畫面 150 px（在 y=0 平面）
CAM_D = 40.0           # 相機距離


def P(px, py, y=0.0):
    k = (CAM_D + y) / CAM_D          # 透視補償：不同深度仍落在指定像素
    return Vector(((px - 540) / PPU * k, y, 6.4 + (960 - py) / PPU * k))


def R(px):
    return px / PPU


bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


# ---------------------------------------------------------------- 材質（顏色一律用 sRGB 填）
def lin(c):
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def sculpt(nt, emit, color, strength, grain):
    """不打燈的假立體：左前方柔光 + 月亮側的金色邊光 + 木紋 / 布紋。"""
    def node(kind, **kw):
        n = nt.nodes.new(kind)
        for k, v in kw.items():
            setattr(n, k, v)
        return n

    def math_(op, a, b):
        n = node("ShaderNodeMath", operation=op)
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                nt.links.new(v, n.inputs[i])
        return n.outputs[0]

    geo = node("ShaderNodeNewGeometry")
    tc = node("ShaderNodeTexCoord")
    mp = node("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = grain
    nz = node("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 11.0
    nz.inputs["Detail"].default_value = 4.0
    nz.inputs["Distortion"].default_value = 1.4
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], nz.inputs["Vector"])
    bump = node("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.55
    bump.inputs["Distance"].default_value = 0.07
    nt.links.new(nz.outputs["Fac"], bump.inputs["Height"])

    def toward(vec, power):
        d = node("ShaderNodeVectorMath", operation="DOT_PRODUCT")
        nt.links.new(bump.outputs["Normal"], d.inputs[0])
        d.inputs[1].default_value = Vector(vec).normalized()
        return math_("POWER", math_("MAXIMUM", d.outputs["Value"], 0.0), power)

    key = toward((-0.75, -0.55, 0.45), 1.6)                      # 左前上方
    sides = math_("ADD", toward((-1.0, 0.15, 0.25), 3.0), toward((0.95, 0.15, 0.35), 3.0))
    tex = math_("ADD", math_("MULTIPLY", math_("SUBTRACT", nz.outputs["Fac"], 0.5), 2.4), 1.0)
    key = math_("MULTIPLY", math_("MULTIPLY", key, tex), strength)
    rim = math_("MULTIPLY", math_("MINIMUM", sides, 1.0), strength)

    def mix(fac, a, b):
        n = node("ShaderNodeMix", data_type="RGBA")
        n.clamp_factor = True
        nt.links.new(fac, n.inputs["Factor"])
        if isinstance(a, tuple):
            n.inputs["A"].default_value = (*lin(a), 1)
        else:
            nt.links.new(a, n.inputs["A"])
        n.inputs["B"].default_value = (*lin(b), 1)
        return n.outputs["Result"]

    col = mix(math_("MULTIPLY", key, 0.62), color, (0.30, 0.215, 0.11))
    col = mix(math_("MULTIPLY", rim, 0.80), col, (0.56, 0.44, 0.235))
    nt.links.new(col, emit.inputs["Color"])


def flat(name, color, edge=None, alpha=1.0, form=0.0, grain=(1.0, 1.0, 0.14)):
    """平塗色塊；edge 給邊緣一點透光，保留 3D 的體積感；alpha<1 是薄紗。"""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*lin(color), 1)
    out = nt.nodes["Material Output"].inputs["Surface"]
    if edge:
        lw = nt.nodes.new("ShaderNodeLayerWeight")
        lw.inputs["Blend"].default_value = 0.12
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.inputs["A"].default_value = (*lin(color), 1)
        mix.inputs["B"].default_value = (*lin(edge), 1)
        nt.links.new(lw.outputs["Facing"], mix.inputs["Factor"])
        nt.links.new(mix.outputs["Result"], e.inputs["Color"])
    if form:
        sculpt(nt, e, color, form, grain)
    if alpha < 1:
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        ms = nt.nodes.new("ShaderNodeMixShader")
        ms.inputs["Fac"].default_value = alpha
        nt.links.new(tr.outputs[0], ms.inputs[1])
        nt.links.new(e.outputs[0], ms.inputs[2])
        nt.links.new(ms.outputs[0], out)
    else:
        nt.links.new(e.outputs[0], out)
    return m


INK = (0.055, 0.042, 0.022)
WOOD = flat("ink", INK, form=1.0)
WOOD_D = flat("ink_deep", (0.045, 0.034, 0.018), form=0.8)
CLOTH = flat("cloth", INK, alpha=0.96, form=0.75, grain=(1.6, 1.6, 0.5))
CLOTH_R = flat("cloth_sheer", (0.085, 0.064, 0.032), alpha=0.80, form=0.8, grain=(2.0, 2.0, 0.6))
VEIL = flat("veil", (0.09, 0.068, 0.034), alpha=0.62)
HAT = WOOD
HEAD_M = flat("head_ink", INK, form=1.0)
AUD = flat("audience", (0.045, 0.034, 0.018), form=0.55)
GROUND = flat("ground", (0.050, 0.038, 0.020))


# ---------------------------------------------------------------- 幾何工具
def obj_from(name, verts, faces, mat, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    if smooth:
        me.shade_smooth()
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    return o


def tube(name, pts, radii, mat, seg=14, squash=1.0, rough=0.0):
    """沿折線放樣的圓管，兩端封口。"""
    verts, faces = [], []
    n = len(pts)
    prev_side = None
    for i, (p, r) in enumerate(zip(pts, radii)):
        t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        if prev_side is None:
            ref = Vector((0, 1, 0)) if abs(t.y) < 0.9 else Vector((1, 0, 0))
            side = t.cross(ref).normalized()
        else:
            side = (prev_side - t * prev_side.dot(t)).normalized()
        prev_side = side
        up = t.cross(side).normalized()
        for j in range(seg):
            a = 2 * math.pi * j / seg
            rr = r * (1 + rough * noise.noise(p * 7 + Vector((j, i, 0))))
            verts.append(p + side * math.cos(a) * rr + up * math.sin(a) * rr * squash)
    for i in range(n - 1):
        for j in range(seg):
            a, b = i * seg + j, i * seg + (j + 1) % seg
            faces.append((a, b, b + seg, a + seg))
    faces.append(tuple(range(seg))[::-1])
    faces.append(tuple(range((n - 1) * seg, n * seg)))
    return obj_from(name, verts, faces, mat)


def limb(name, a, b, ra, rm, rb, mat=WOOD):
    """一節木偶肢體：兩端收窄、中段微鼓，端點有車削的環。"""
    fr = [0, 0.05, 0.09, 0.14, 0.45, 0.86, 0.91, 0.95, 1]
    rad = [ra * 0.7, ra * 1.15, ra * 0.82, ra, rm, rb, rb * 0.8, rb * 1.15, rb * 0.7]
    return tube(name, [a.lerp(b, f) for f in fr], rad, mat)


def ball(name, c, r, mat=WOOD_D, scale=(1, 1, 1), sub=3):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r)
    bmesh.ops.scale(bm, vec=scale, verts=bm.verts)
    bmesh.ops.translate(bm, vec=c, verts=bm.verts)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    return o


def carved_head(name, center, h, facing, mat, hair=True, mouth_open=0.0, sub=6, depth_f=0.86):
    """雕刻頭：在球面上用函數刻出眉骨、眼窩、鼻、顴骨、嘴、髮絲溝槽與鑿刀面。

    facing 是臉朝向的單位向量；h 是頭的全高。
    """
    fwd = facing.normalized()
    right = fwd.cross(Vector((0, 0, 1))).normalized()
    up = right.cross(fwd).normalized()
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)

    def g(d, c, s):
        return math.exp(-((d - c).length / s) ** 2)

    def V(f, r, u):
        return Vector((f, r, u)).normalized()

    for v in bm.verts:
        d = v.co.normalized()
        f, r, u = d.x, d.y, d.z          # 前、右、上
        k = 1.0
        for sgn in (-1, 1):
            k -= 0.22 * g(d, V(0.86, 0.36 * sgn, 0.08), 0.2)     # 眼窩
            k += 0.10 * g(d, V(0.9, 0.36 * sgn, 0.08), 0.075)    # 眼珠
            k += 0.15 * g(d, V(0.83, 0.34 * sgn, 0.30), 0.18)    # 眉骨
            k += 0.11 * g(d, V(0.72, 0.55 * sgn, -0.14), 0.17)   # 顴骨
            k -= 0.13 * g(d, V(0.70, 0.45 * sgn, -0.44), 0.2)    # 凹頰
            ear = (d - V(-0.05, sgn, 0.0)).length
            k += 0.11 * math.exp(-((ear - 0.17) / 0.06) ** 2)   # 耳輪
        k += 0.30 * g(d, V(1, 0, 0.02), 0.10) + 0.55 * g(d, V(1, 0, -0.16), 0.13)  # 鼻
        k -= 0.14 * g(d, V(0.9, 0, -0.44), 0.11) * (1 + mouth_open * 1.6)          # 嘴縫
        k += 0.08 * (g(d, V(0.93, 0, -0.35), 0.11) + g(d, V(0.9, 0, -0.52), 0.11))  # 唇
        k += 0.22 * g(d, V(0.72, 0, -0.72), 0.2)                                    # 下巴
        if hair and (u > 0.42 - 0.75 * max(0, -f)) and f < 0.72:
            ang = math.atan2(r, u + 0.25)
            k += 0.05 + 0.040 * math.sin(ang * 34 + 3.5 * noise.noise(d * 3))       # 髮絲刻痕
        # 鑿刀削面與木紋坑
        cell = noise.voronoi(d * 5.5)[0]
        k += 0.050 * (cell[1] - cell[0]) - 0.020
        k += 0.012 * noise.noise(d * 14)
        taper = 1.0 - 0.34 * max(0.0, -u) ** 1.6      # 下顎收窄
        local = Vector((f * k * depth_f * taper, r * k * 0.74 * taper, u * k * 1.0)) * (h / 2)
        v.co = center + fwd * local.x + right * local.y + up * local.z
    bm.normal_update()
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)        # 保留平面著色，削面才看得出來
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    return o


def ragged_shell(name, rings, mat, a0, a1, nu=72, nv=24, jag=0.0, teeth=9, fold=0.0, folds=11):
    """披肩 / 燕尾：rings = [(中心, 半寬x, 半深y), ...] 由上到下；角度 a0~a1 為開口弧段。"""
    verts, faces = [], []
    m = len(rings) - 1
    drop = []
    for i in range(nu + 1):
        t = i / nu * teeth
        tri = abs((t % 1.0) - 0.5) * 2
        drop.append(jag * (tri ** 1.6 + 0.45 * random.random()))
    for j in range(nv + 1):
        s = j / nv * m
        k = min(int(s), m - 1)
        f = s - k
        c = rings[k][0].lerp(rings[k + 1][0], f)
        rx = rings[k][1] * (1 - f) + rings[k + 1][1] * f
        ry = rings[k][2] * (1 - f) + rings[k + 1][2] * f
        t = j / nv
        for i in range(nu + 1):
            a = a0 + (a1 - a0) * i / nu
            w = 1 + fold * t * math.sin(a * folds + 1.3 * noise.noise(Vector((a * 2, t * 3, 0))))
            p = c + Vector((math.cos(a) * rx * w, math.sin(a) * ry * w, 0))
            p.z -= drop[i] * t ** 5
            p += noise.noise_vector(p * 2.6) * 0.035 * t
            verts.append(p)
    for j in range(nv):
        for i in range(nu):
            a = j * (nu + 1) + i
            faces.append((a, a + 1, a + nu + 2, a + nu + 1))
    o = obj_from(name, verts, faces, mat)
    sol = o.modifiers.new("solid", "SOLIDIFY")
    sol.thickness = 0.022
    return o


# ---------------------------------------------------------------- 骨架
J = {   # 關節位置（像素, 像素, 深度）
    "pelvis": (668, 1112, 0.0), "waist": (662, 1052, 0.0), "chest": (652, 890, 0.0),
    "neck": (642, 838, 0.0), "head": (622, 726, 0.0), "head_top": (618, 646, 0.0),
    "sh.L": (590, 872, -0.35), "el.L": (440, 1000, -0.55), "wr.L": (305, 912, -0.7), "hand.L": (262, 896, -0.7),
    "sh.R": (728, 872, 0.35), "el.R": (800, 1056, 0.2), "wr.R": (826, 1236, -0.1), "hand.R": (828, 1280, -0.1),
    "hip.L": (640, 1130, -0.25), "kn.L": (598, 1420, -0.35), "an.L": (606, 1690, -0.35), "toe.L": (516, 1728, -0.55),
    "hip.R": (700, 1130, 0.25), "kn.R": (728, 1418, 0.25), "an.R": (756, 1680, 0.3), "toe.R": (672, 1722, 0.15),
}
J = {k: P(*v) for k, v in J.items()}

arm_data = bpy.data.armatures.new("magician_rig")
rig = bpy.data.objects.new("magician_rig", arm_data)
scene.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
rig.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")


def bone(name, a, b, parent=None):
    e = arm_data.edit_bones.new(name)
    e.head, e.tail = a, b
    if parent:
        e.parent = arm_data.edit_bones[parent]
    return name


bone("pelvis", J["pelvis"], J["waist"])
bone("spine", J["waist"], J["chest"], "pelvis")
bone("chest", J["chest"], J["neck"], "spine")
bone("neck", J["neck"], J["head"], "chest")
bone("head", J["head"], J["head_top"], "neck")
for s in "LR":
    bone(f"upperarm.{s}", J[f"sh.{s}"], J[f"el.{s}"], "chest")
    bone(f"forearm.{s}", J[f"el.{s}"], J[f"wr.{s}"], f"upperarm.{s}")
    bone(f"hand.{s}", J[f"wr.{s}"], J[f"hand.{s}"], f"forearm.{s}")
    bone(f"thigh.{s}", J[f"hip.{s}"], J[f"kn.{s}"], "pelvis")
    bone(f"shin.{s}", J[f"kn.{s}"], J[f"an.{s}"], f"thigh.{s}")
    bone(f"foot.{s}", J[f"an.{s}"], J[f"toe.{s}"], f"shin.{s}")

# 手指：每根三節
FINGERS = {
    "L": [  # 掌心向上托牌
        [(276, 896), (240, 886), (214, 868), (196, 846)],
        [(270, 902), (228, 898), (196, 884), (172, 868)],
        [(272, 912), (232, 918), (200, 914), (176, 904)],
        [(280, 918), (248, 932), (222, 938), (200, 936)],
        [(300, 902), (284, 872), (268, 852), (262, 828)],
    ],
    "R": [  # 自然下垂
        [(816, 1274), (806, 1318), (798, 1356), (796, 1390)],
        [(828, 1284), (826, 1332), (820, 1374), (814, 1408)],
        [(840, 1282), (844, 1328), (842, 1368), (836, 1400)],
        [(850, 1274), (860, 1310), (862, 1346), (858, 1374)],
        [(810, 1262), (788, 1290), (776, 1316), (774, 1342)],
    ],
}
FPTS = {}
for s, chains in FINGERS.items():
    depth = -0.7 if s == "L" else -0.1
    for fi, ch in enumerate(chains):
        pts = [P(px, py, depth + (fi - 1.5) * 0.09) for px, py in ch]
        parent = f"hand.{s}"
        for k in range(3):
            parent = bone(f"finger{fi}_{k}.{s}", pts[k], pts[k + 1], parent)
        FPTS[s, fi] = pts
bpy.ops.object.mode_set(mode="OBJECT")
rig.show_in_front = True
bpy.context.view_layer.update()


def attach(o, bone_name):
    """剛性綁定到骨頭（木偶不需要蒙皮）。"""
    b = arm_data.bones[bone_name]
    o.parent, o.parent_type, o.parent_bone = rig, "BONE", bone_name
    o.matrix_parent_inverse = (rig.matrix_world @ rig.pose.bones[bone_name].matrix
                               @ Matrix.Translation((0, b.length, 0))).inverted()
    return o


# ---------------------------------------------------------------- 魔術師本體
for s in "LR":
    A, E, W = J[f"sh.{s}"], J[f"el.{s}"], J[f"wr.{s}"]
    attach(ball(f"shoulder.{s}", A, R(17)), f"upperarm.{s}")
    attach(limb(f"upperarm_m.{s}", A, E, R(11), R(13), R(9)), f"upperarm.{s}")
    attach(ball(f"elbow.{s}", E, R(14)), f"forearm.{s}")
    attach(limb(f"forearm_m.{s}", E, W, R(9), R(12), R(6.5)), f"forearm.{s}")
    attach(ball(f"wrist.{s}", W, R(10)), f"hand.{s}")
    attach(tube(f"palm.{s}", [W, W.lerp(J[f"hand.{s}"], 0.55), J[f"hand.{s}"]],
                [R(9), R(17), R(12)], WOOD, squash=0.45), f"hand.{s}")
    for fi in range(5):
        pts = FPTS[s, fi]
        attach(tube(f"knuckle_base{fi}.{s}", [J[f"wr.{s}"].lerp(J[f"hand.{s}"], 0.6), pts[0]],
                    [R(6), R(5.5)], WOOD), f"hand.{s}")
        for k in range(3):
            r = R(6.2 - k * 1.3)
            attach(limb(f"f{fi}_{k}m.{s}", pts[k], pts[k + 1], r, r * 0.8, r * 0.7), f"finger{fi}_{k}.{s}")
            attach(ball(f"f{fi}_{k}j.{s}", pts[k], r * 1.25, sub=2), f"finger{fi}_{k}.{s}")

    H, K, A2, T = J[f"hip.{s}"], J[f"kn.{s}"], J[f"an.{s}"], J[f"toe.{s}"]
    attach(ball(f"hipj.{s}", H, R(18)), f"thigh.{s}")
    attach(limb(f"thigh_m.{s}", H, K, R(15), R(16), R(10)), f"thigh.{s}")
    attach(ball(f"knee.{s}", K, R(15)), f"shin.{s}")
    attach(limb(f"shin_m.{s}", K, A2, R(10), R(12), R(6)), f"shin.{s}")
    attach(ball(f"ankle.{s}", A2, R(10)), f"foot.{s}")
    heel = A2 + Vector((R(12), 0, -R(30)))
    mid = A2.lerp(T, 0.55) + Vector((0, 0, -R(10)))
    curl = T + Vector((-R(22), 0, R(20)))
    attach(tube(f"shoe.{s}", [heel, A2 + Vector((0, 0, -R(22))), mid, T, curl],
                [R(10), R(16), R(14), R(7), R(1.5)], WOOD_D, squash=0.7), f"foot.{s}")

# 軀幹：極細腰、窄胸
attach(tube("abdomen", [J["pelvis"] + Vector((0, 0, -R(14))), J["pelvis"], J["waist"], J["waist"].lerp(J["chest"], 0.5)],
            [R(24), R(34), R(20), R(27)], CLOTH, seg=24, squash=0.8), "pelvis")
attach(tube("torso", [J["waist"].lerp(J["chest"], 0.4), J["chest"] + Vector((0, 0, -R(20))),
                      J["neck"] + Vector((0, 0, -R(20))), J["neck"]],
            [R(25), R(52), R(46), R(14)], CLOTH, seg=24, squash=0.62), "spine")
for i in range(4):      # 背心釦
    attach(ball(f"button{i}", P(636 + i * 5, 930 + i * 34, -0.33 + i * 0.04), R(5)), "spine")
attach(tube("belt", [P(663, 1046), P(664, 1062)], [R(23), R(24)], WOOD_D, seg=24, squash=0.85), "pelvis")

# 長脖子（分節）與領結
attach(limb("neck_m", J["neck"], J["head"] + Vector((0, 0, -R(22))), R(12), R(9), R(9)), "neck")
attach(ball("neck_base", J["neck"], R(16)), "neck")
for sgn in (-1, 1):
    c = J["neck"] + Vector((-R(16), -0.3, -R(8)))
    attach(tube(f"bow{sgn}", [c, c + Vector((R(26) * sgn, -0.02, R(8))), c + Vector((R(38) * sgn, 0, -R(4)))],
                [R(5), R(13), R(2)], CLOTH_R, squash=0.35), "chest")

# 頭：相對身體偏小，側臉朝左（略朝鏡頭）
FACE = Vector((-0.99, -0.12, -0.06))
attach(carved_head("head_m", J["head"], R(138), FACE, HEAD_M, hair=False, depth_f=0.74), "head")
H0 = J["head"]


def hp(dx, dz, dy=-0.05):
    return H0 + Vector((R(dx), dy, -R(dz)))


attach(tube("nose", [hp(-42, -10), hp(-72, 6), hp(-96, 30)], [R(12), R(7), R(1)], HEAD_M), "head")
attach(tube("brow", [hp(-30, -24), hp(-58, -22), hp(-66, -12)], [R(10), R(6), R(1)], HEAD_M), "head")
attach(tube("chin", [hp(-20, 42), hp(-48, 58), hp(-62, 60)], [R(15), R(9), R(3)], HEAD_M), "head")
attach(tube("goatee", [hp(-50, 58), hp(-66, 82), hp(-62, 112), hp(-74, 128)], [R(8), R(5), R(2.5), R(0.4)], HEAD_M, rough=0.4), "head")
for i in range(34):     # 後腦垂下的木絲髮
    a = random.uniform(-0.4, math.pi + 0.4)
    st = J["head"] + Vector((R(34) + math.sin(a) * R(18), math.cos(a) * R(38), R(random.uniform(-10, 18))))
    md = st + Vector((R(random.uniform(12, 30)), random.uniform(-.06, .06), -R(random.uniform(20, 40))))
    en = md + Vector((R(random.uniform(-4, 22)), random.uniform(-.06, .06), -R(random.uniform(24, 55))))
    attach(tube(f"hair{i}", [st, md, en], [R(3.2), R(2.2), R(0.4)], WOOD_D, seg=6), "head")

# 高禮帽（微歪、帽身內收）
brim_c = P(628, 662)
tilt = Matrix.Rotation(math.radians(7), 3, "Y")
up = tilt @ Vector((0, 0, 1))
prof = [(0, 50), (6, 104), (13, 106), (15, 55), (30, 50), (44, 46), (100, 44), (150, 55), (160, 57), (166, 46), (167, 1)]
attach(tube("tophat", [brim_c + up * R(h) for h, _ in prof], [R(r) for _, r in prof], HAT, seg=40, squash=0.9, rough=0.05), "head")
attach(tube("hatband", [brim_c + up * R(16), brim_c + up * R(38)], [R(53), R(49)], WOOD, seg=40, squash=0.91), "head")

# 破布短披肩（兩層，高領）
for i, (dz, w, mat) in enumerate([(0, 1.0, CLOTH), (22, 1.12, CLOTH_R)]):
    top = J["neck"] + Vector((0, 0, -R(4 + i * 3)))
    attach(ragged_shell(f"cape{i}", [
        (top, R(20), R(18)),
        (P(650, 872 - dz * 0.2), R(80 * w), R(62 * w)),
        (P(654, 935 - dz), R(112 * w - i * 24), R(84 * w - i * 14)),
        (P(662, 1000 - dz * 1.6), R(126 * w - i * 30), R(94 * w - i * 16)),
    ] if i == 0 else [
        (top + Vector((0, 0, R(6))), R(24), R(22)),
        (P(650, 868), R(84), R(66)),
        (P(652, 912), R(108), R(80)),
    ], mat, 0, 2 * math.pi, nu=120, jag=R(62 if i == 0 else 34), teeth=17 if i == 0 else 23, fold=0.09, folds=13), "chest")
for sgn, yy in ((1, 0.1),):
    attach(tube("collar", [P(672, 852, yy), P(702, 815, yy), P(714, 778, yy)],
                [R(22), R(17), R(1)], CLOTH, squash=0.28), "chest")

# 開衩燕尾服：上身短前襟 + 後面兩片長尾（中間開衩，看得到腿）
waist_ring = (J["waist"] + Vector((0, 0, -R(4))), R(27), R(25))


def tail(name, yside, pts, wpx):
    """一片燕尾：沿中心線放寬度遞減的曲面，末端尖。"""
    path = [P(px, py, d * yside) for (px, py), d in zip(pts, (0.18, 0.25, 0.35, 0.45, 0.55))]
    widths = [R(w) for w in wpx]
    nu, nv = 16, 40
    verts, faces = [], []
    for j in range(nv + 1):
        s = j / nv * 4
        k = min(int(s), 3)
        f = s - k
        c = path[k].lerp(path[k + 1], f)
        w = widths[k] * (1 - f) + widths[k + 1] * f
        for i in range(nu + 1):
            u = i / nu * 2 - 1
            p = c + Vector((u * w, abs(u) * w * -0.35 * yside + 0.02 * math.sin(u * 9 + j * 0.3), 0))
            if j > nv * 0.6 and i % 3 == 0:
                p.z -= random.random() * R(34) * (j / nv)
            p += noise.noise_vector(p * 3) * 0.03
            verts.append(p)
    for j in range(nv):
        for i in range(nu):
            a = j * (nu + 1) + i
            faces.append((a, a + 1, a + nu + 2, a + nu + 1))
    o = obj_from(name, verts, faces, CLOTH)
    o.modifiers.new("solid", "SOLIDIFY").thickness = 0.022
    return attach(o, "pelvis")


tail("tail.L", -1, [(660, 1052), (662, 1150), (660, 1270), (658, 1380), (668, 1490)], (24, 36, 36, 26, 2))
tail("tail.R", 1, [(690, 1052), (736, 1150), (784, 1270), (824, 1400), (872, 1548)], (22, 38, 42, 30, 2))
attach(ragged_shell("coat_front", [
    (P(652, 884), R(48), R(36)), (P(660, 990), R(32), R(28)), waist_ring,
], CLOTH, math.radians(-55), math.radians(235), nu=60, nv=12, jag=R(8)), "spine")
for sgn in (-1, 1):     # 翻領
    attach(tube(f"lapel{sgn}", [P(640 + sgn * 12, 858, -0.3), P(626 + sgn * 24, 920, -0.45), P(658 + sgn * 6, 1035, -0.3)],
                [R(4), R(13), R(2)], CLOTH_R, squash=0.3), "spine")


def veil(name, pts, wpx, depth, bone_name, mat):
    """飄起的薄紗帶。"""
    path = [P(px, py, depth) for px, py in pts]
    nu, nv = 6, 36
    verts, faces = [], []
    ext = [path[0]] + path + [path[-1]]

    def curve(t):               # Catmull-Rom，轉折才不會自己疊到自己
        k = min(int(t), len(path) - 2)
        f = t - k
        p0, p1, p2, p3 = ext[k:k + 4]
        return 0.5 * (2 * p1 + (p2 - p0) * f + (2 * p0 - 5 * p1 + 4 * p2 - p3) * f * f + (3 * p1 - p0 - 3 * p2 + p3) * f ** 3), k, f

    for j in range(nv + 1):
        t = j / nv * (len(path) - 1)
        c, k, f = curve(t)
        wd = R(wpx[k] * (1 - f) + wpx[k + 1] * f)
        tangent = curve(min(t + 0.25, len(path) - 1))[0] - curve(max(t - 0.25, 0))[0]
        side = tangent.normalized().cross(Vector((0, 1, 0)))
        wave = math.sin(j * 0.3) * wd * 0.12 * math.sin(math.pi * j / nv)
        for i in range(nu + 1):
            u = i / nu * 2 - 1
            verts.append(c + side * (u * wd + wave) + Vector((0, 0.03 * u, 0)))
    for j in range(nv):
        for i in range(nu):
            a = j * (nu + 1) + i
            faces.append((a, a + 1, a + nu + 2, a + nu + 1))
    return attach(obj_from(name, verts, faces, mat), bone_name)


veil("veil_a", [(700, 900), (800, 975), (862, 1100), (960, 1190), (1040, 1150)], (24, 52, 58, 40, 1), 0.6, "chest", VEIL)
veil("veil_b", [(690, 870), (780, 900), (860, 985), (935, 1010), (1005, 950)], (16, 34, 34, 20, 1), 0.75, "chest", VEIL)
veil("veil_c", [(700, 1060), (775, 1200), (800, 1350), (880, 1450), (985, 1430)], (20, 48, 52, 34, 1), 0.8, "pelvis", VEIL)


# ---------------------------------------------------------------- 紙牌
CARD_EDGE = flat("card_edge", INK)
CARD_FACE = flat("card_face", (0.97, 0.95, 0.80))
CARD_INK = flat("card_ink", INK)


def poly(name, pts, mat, M, z):
    return obj_from(name, [M @ Vector((x, z, y)) for x, y in pts], [tuple(range(len(pts)))], mat, smooth=False)


def card(i, c, size, rx, ry, rz, spade):
    w, h = size * 0.34, size * 0.49
    cr = w * 0.22
    outline = []
    for cx, cy, a0 in ((w - cr, h - cr, 0), (-w + cr, h - cr, 90), (-w + cr, -h + cr, 180), (w - cr, -h + cr, 270)):
        for k in range(6):
            a = math.radians(a0 + k * 18)
            outline.append((cx + cr * math.cos(a), cy + cr * math.sin(a)))
    M = Matrix.Translation(c) @ Matrix.Rotation(rz, 4, "Y") @ Matrix.Rotation(rx, 4, "X") @ Matrix.Rotation(ry, 4, "Z")
    grp = bpy.data.objects.new(f"card{i:02d}", None)
    scene.collection.objects.link(grp)
    grp.location = c
    bpy.context.view_layer.update()
    parts = [poly(f"card{i}_f", outline, CARD_FACE, M, 0.0),
             poly(f"card{i}_e", [(x * 1.09, y * 1.065) for x, y in outline], CARD_EDGE, M, 0.004)]

    def pip(x, y, s, tag):
        if spade:
            pts = [(0, s)]
            for k in range(0, 13):
                a = math.radians(30 - k * 17.5)
                pts.append((s * 0.45 + s * 0.45 * math.cos(a), -s * 0.15 + s * 0.45 * math.sin(a)))
            pts += [(s * 0.1, -s * 0.45), (s * 0.28, -s), (-s * 0.28, -s), (-s * 0.1, -s * 0.45)]
            for k in range(12, -1, -1):
                a = math.radians(30 - k * 17.5)
                pts.append((-(s * 0.45 + s * 0.45 * math.cos(a)), -s * 0.15 + s * 0.45 * math.sin(a)))
        else:
            pts = [(0, s), (s * 0.68, 0), (0, -s), (-s * 0.68, 0)]
        parts.append(poly(f"card{i}_{tag}", [(x + px, y + py) for px, py in pts], CARD_INK, M, -0.006))

    pip(0, 0, w * 0.46, "c")
    pip(-w * 0.64, h * 0.68, w * 0.14, "tl")
    pip(w * 0.64, -h * 0.68, w * 0.14, "br")
    for o in parts:
        o.parent = grp
        o.matrix_parent_inverse = grp.matrix_world.inverted()


# 由手掌盤旋升起
CARDS = [(238, 815, 88), (290, 792, 92), (350, 765, 96), (398, 720, 102), (420, 662, 108), (392, 606, 112),
         (330, 578, 112), (262, 580, 108), (204, 566, 102), (182, 540, 92), (232, 530, 70)]
for i, (px, py, sz) in enumerate(CARDS):
    card(i, P(px + random.uniform(-12, 12), py + random.uniform(-12, 12), -0.7 + 0.5 * math.sin(i * 0.9)), R(sz * (0.72 + 0.25 * math.sin(i * 1.7) ** 2)),
         random.uniform(-0.45, 0.45), random.uniform(-0.6, 0.6), random.uniform(-0.6, 0.6), i % 2 == 0)


# ---------------------------------------------------------------- 岩台、觀眾、枯樹
def _unused_rock(name, c, rx, ry, rz, mat):
    o = ball(name, Vector((0, 0, 0)), 1.0, mat, sub=6)
    for v in o.data.vertices:
        d = v.co.normalized()
        k = 1 + 0.16 * noise.noise(d * 2.2) + 0.07 * noise.noise(d * 6) + 0.025 * noise.noise(d * 18)
        v.co = Vector((d.x * rx * k, d.y * ry * k, min(d.z, 0.55) * rz / 0.55 * k))
    o.location = c
    return o


def ground(name, profile, depth, mat):
    pts = [P(px, py, depth) for px, py in profile]
    pts += [P(1250, 2050, depth), P(-170, 2050, depth)]
    return obj_from(name, pts, [tuple(range(len(pts)))], mat, smooth=False)


def tufts(name, x0, x1, ytop, depth, n, h, mat):
    """草葉剪影。ytop(px) 回傳地面高度。"""
    for i in range(n):
        px = random.uniform(x0, x1)
        py = ytop(px) + 6
        lean = random.uniform(-14, 14)
        tube(f"{name}{i}", [P(px, py, depth), P(px + lean * 0.4, py - h * 0.6, depth),
                            P(px + lean, py - h * random.uniform(0.6, 1.3), depth)],
             [R(3.2), R(2), R(0.2)], mat, seg=4)


GTOP = [(-170, 1790), (80, 1762), (300, 1772), (470, 1736), (600, 1722), (790, 1724), (900, 1750), (1080, 1738), (1250, 1760)]


def gy(px):
    for (a, b), (c, d) in zip(GTOP, GTOP[1:]):
        if a <= px <= c:
            return b + (d - b) * (px - a) / (c - a)
    return 1760


ground("ground", GTOP, 0.1, GROUND)
tufts("grass", -20, 1100, gy, 0.05, 260, 34, GROUND)


def spectator(i, px, py, hpx, depth, turn, open_mouth):
    c = P(px, py, depth)
    k = (CAM_D + depth) / CAM_D
    h = R(hpx) * k
    face = Vector((turn, 0.05, 0.30))
    carved_head(f"aud{i}_head", c, h, face, AUD, mouth_open=open_mouth)
    brow = c + Vector((turn * h * 0.30, 0, h * 0.02))
    tube(f"aud{i}_nose", [brow, brow + Vector((turn * h * 0.16, 0, -h * 0.07)), brow + Vector((turn * h * 0.24, 0, -h * 0.17))],
         [h * 0.07, h * 0.045, h * 0.008], AUD)
    for n in range(16):   # 刻出來的髮束，讓輪廓有木雕感
        a = math.radians(55 + n * 11 + random.uniform(-4, 4))
        root_p = c + Vector((turn * math.cos(a) * h * 0.30, random.uniform(-.1, .1), math.sin(a) * h * 0.40))
        out = Vector((turn * math.cos(a + 0.5), 0, math.sin(a + 0.5)))
        tube(f"aud{i}_lock{n}", [root_p, root_p + out * h * 0.11, root_p + out * h * 0.17 + Vector((-turn * h * 0.07, 0, -h * 0.02))],
             [h * 0.05, h * 0.028, h * 0.003], AUD, seg=5)
    base = c + Vector((-0.05 * turn, -0.02, -h * 0.34))
    limb(f"aud{i}_neck", base + Vector((-0.14 * turn, -0.05, -h * 0.75)), base, h * 0.14, h * 0.11, h * 0.13, AUD)
    for n in range(3):   # 脖子的車削環
        z = base.z - h * (0.16 + 0.2 * n)
        tube(f"aud{i}_ring{n}", [Vector((base.x - 0.03 * turn * n, base.y, z)), Vector((base.x - 0.03 * turn * n, base.y, z - h * 0.05))],
             [h * 0.165, h * 0.165], AUD, seg=24)
    sh = base + Vector((-0.16 * turn, -0.05, -h * 0.95))
    ball(f"aud{i}_torso", sh + Vector((0, 0, -h * 0.55)), 1.0, AUD, (h * 0.95, h * 0.5, h * 0.72), sub=5)
    ragged_shell(f"aud{i}_shawl", [(sh + Vector((0, 0, h * 0.24)), h * 0.18, h * 0.16),
                                   (sh + Vector((0, 0, -h * 0.08)), h * 0.72, h * 0.45),
                                   (sh + Vector((0, 0, -h * 0.5)), h * 1.05, h * 0.62)],
                 CLOTH_R, 0, 2 * math.pi, nu=90, jag=h * 0.3, teeth=19, fold=0.08)


spectator(0, 165, 1545, 225, -4.0, 1.0, 0.6)
spectator(1, 400, 1668, 180, -2.6, 1.0, 0.3)
spectator(2, 990, 1612, 200, -5.0, -1.0, 0.5)


def tree(name, base, direction, length, radius, depth, mat):
    pts, rad = [base], [radius]
    d = direction.normalized()
    p = base
    for i in range(4):
        d = (d + Vector((random.uniform(-.35, .35), random.uniform(-.1, .1), random.uniform(-.2, .3)))).normalized()
        p = p + d * length / 4
        pts.append(p)
        rad.append(radius * (1 - 0.11 * (i + 1)))
    tube(name, pts, rad, mat, seg=7, rough=0.3)
    if depth > 0:
        for n in range(3):
            i = random.choice([2, 3, 4])
            side = random.choice([-1, 1])
            nd = Vector((d.x + side * random.uniform(0.5, 1.2), d.y, d.z + random.uniform(-0.1, 0.8)))
            tree(f"{name}{n}", pts[i], nd, length * random.uniform(0.55, 0.75), rad[i] * 0.65, depth - 1, mat)


def shade(name, t):
    """t=0 近（墨黑）→ t=1 遠（融進天色）。"""
    a, b = Vector(INK), Vector((0.56, 0.47, 0.29))
    return flat(name, tuple(a.lerp(b, t)))


def bare_tree(name, px, py, depth, length, rad, lean, levels, mat):
    tree(name, P(px, py, depth), Vector((lean, 0, 1)), length, rad, levels, mat)


bare_tree("tree_big", 1085, 1760, 3.0, 4.6, 0.30, -0.12, 4, shade("t_near", 0.06))
bare_tree("tree_mid", -10, 1700, 14, 4.2, 0.22, 0.25, 4, shade("t_mid", 0.42))
bare_tree("tree_far", 330, 1700, 24, 3.0, 0.14, 0.05, 3, shade("t_far", 0.68))


def woods(name, depth, base_y, amp, height, n, t):
    """遠山上的細樹林。"""
    mat = shade(f"{name}_m", t)

    def hill(px):
        return base_y - amp * math.sin(px / 260 + depth) - amp * 0.5 * math.sin(px / 97)

    ground(f"{name}_hill", [(px, hill(px)) for px in range(-170, 1260, 40)], depth, mat)
    k = (CAM_D + depth) / CAM_D
    for i in range(n):
        px = random.uniform(-150, 1230)
        py = hill(px) + 8
        hh = height * random.uniform(0.45, 1.25)
        lean = random.uniform(-7, 7)
        top = P(px + lean, py - hh, depth)
        tube(f"{name}{i}", [P(px, py, depth), P(px + lean * .5, py - hh * .55, depth), top],
             [R(3.6) * k, R(2.0) * k, R(0.3) * k], mat, seg=4)
        for _ in range(3):
            by = py - hh * random.uniform(0.35, 0.85)
            sg = random.choice((-1, 1))
            tube(f"{name}{i}b{_}", [P(px + lean * .5, by, depth), P(px + lean * .5 + sg * hh * .16, by - hh * .2, depth)],
                 [R(1.5) * k, R(0.2) * k], mat, seg=3)


woods("woods_near", 18.0, 1640, 34, 130, 190, 0.55)
woods("woods_far", 28.0, 1500, 40, 95, 220, 0.78)


# ---------------------------------------------------------------- 背景、相機
def fractal(h, w, seed):
    rng = np.random.default_rng(seed)
    acc, amp, tot = np.zeros((h, w), np.float32), 1.0, 0.0
    for cells in (4, 8, 16, 32, 64, 128):
        g = rng.random((cells * 2 + 2, cells + 2)).astype(np.float32)
        y = np.linspace(0, cells * 2, h, endpoint=False)
        x = np.linspace(0, cells, w, endpoint=False)
        yi, xi = y.astype(int), x.astype(int)
        fy, fx = (y - yi)[:, None], (x - xi)[None, :]
        fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
        v = (g[yi][:, xi] * (1 - fx) + g[yi][:, xi + 1] * fx) * (1 - fy) \
            + (g[yi + 1][:, xi] * (1 - fx) + g[yi + 1][:, xi + 1] * fx) * fy
        acc += v * amp
        tot += amp
        amp *= 0.6
    return acc / tot - 0.5


def backdrop():
    # 畫布範圍（像素座標）：x -270..1350, y -480..2400
    w, h = 810, 1440
    X = np.linspace(-270, 1350, w, dtype=np.float32)[None, :].repeat(h, 0)
    Y = np.linspace(-480, 2400, h, dtype=np.float32)[:, None].repeat(w, 1)
    mx, my = 610.0, 935.0
    d = np.hypot(X - mx, (Y - my) * 0.86) + fractal(h, w, 1) * 260
    stops = [0, 300, 520, 760, 1000, 1300]
    cols = [(0.87, 0.86, 0.68), (0.82, 0.77, 0.55), (0.69, 0.60, 0.39), (0.50, 0.40, 0.23), (0.28, 0.21, 0.11), (0.11, 0.08, 0.045)]
    img = np.stack([np.interp(d, stops, [c[i] for c in cols]) for i in range(3)], axis=2).astype(np.float32)
    img *= (1 + fractal(h, w, 2) * 0.55 + fractal(h, w, 5) * 0.20)[..., None]
    # 月亮：邊緣柔、帶一點紙紋
    dm = np.hypot(X - mx, Y - my)
    moon = np.clip((318 - dm) / 16, 0, 1)[..., None] * 0.92
    halo = (np.exp(-np.clip(dm - 318, 0, None) / 90) * 0.30)[..., None]
    mc = np.array((0.93, 0.93, 0.79), np.float32) * (1 + fractal(h, w, 9) * 0.10)[..., None]
    img = img + (mc - img) * halo
    img = img * (1 - moon) + mc * moon
    rgba = np.ones((h, w, 4), np.float32)
    rgba[..., :3] = np.clip(img[::-1], 0, 1)
    bim = bpy.data.images.new("sky", w, h, alpha=True)
    bim.pixels.foreach_set(rgba.ravel())
    bim.pack()
    depth = 34.0
    quad = [P(-270, 2400, depth), P(1350, 2400, depth), P(1350, -480, depth), P(-270, -480, depth)]
    o = obj_from("backdrop", quad, [(0, 1, 2, 3)], flat("sky", (1.0, 1.0, 1.0)), smooth=False)
    uv = o.data.uv_layers.new(name="UVMap")
    for loop, c in zip(uv.data, [(0, 0), (1, 0), (1, 1), (0, 1)]):
        loop.uv = c
    nt = o.data.materials[0].node_tree
    for l_ in list(nt.nodes["Emission"].inputs["Color"].links):
        nt.links.remove(l_)
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = bim
    nt.links.new(tx.outputs["Color"], nt.nodes["Emission"].inputs["Color"])


backdrop()


cam = bpy.data.cameras.new("cam")
cam.sensor_fit = "VERTICAL"
cam.sensor_height = 36.0
cam.lens = 36.0 * CAM_D / (1920 / PPU)
cam.dof.use_dof = True
cam.dof.focus_distance = CAM_D
cam.dof.aperture_fstop = 0.6
cam_o = bpy.data.objects.new("cam", cam)
scene.collection.objects.link(cam_o)
cam_o.location = (0, -CAM_D, 6.4)
cam_o.rotation_euler = (math.radians(90), 0, 0)
scene.camera = cam_o

scene.render.resolution_x, scene.render.resolution_y = 1080, 1920
scene.render.resolution_percentage = int(args.scale * 100)
scene.render.fps = 30
scene.view_settings.view_transform = "Standard"
if args.engine == "CYCLES":
    scene.render.engine = "CYCLES"
    cy = scene.cycles
    cy.samples = args.samples
    cy.use_denoising = False
    cy.max_bounces = 4
    cy.transparent_max_bounces = 32
    cy.filter_width = 1.2
    cy.device = "CPU"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("METAL", "OPTIX", "CUDA", "HIP", "ONEAPI"):
        try:
            prefs.compute_device_type = backend
        except TypeError:
            continue
        prefs.refresh_devices()
        gpus = [d for d in prefs.devices if d.type == backend]
        if gpus:
            for d in prefs.devices:
                d.use = d.type == backend
            cy.device = "GPU"
            break
    else:
        prefs.compute_device_type = "NONE"
    print("Cycles device:", cy.device, flush=True)
else:
    scene.render.engine = "BLENDER_EEVEE"
    scene.eevee.taa_render_samples = args.samples

if args.raise_arm:
    pb = rig.pose.bones["upperarm.L"]
    head = pb.head.copy()
    pb.matrix = (Matrix.Translation(head) @ Matrix.Rotation(math.radians(args.raise_arm), 4, "Y")
                 @ Matrix.Translation(-head) @ pb.matrix)

if args.blend:
    path = os.path.abspath(args.blend)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
    print("saved", path, flush=True)
if args.render:
    scene.render.filepath = os.path.abspath(args.render)
    t = time.time()
    bpy.ops.render.render(write_still=True)
    print(f"render_seconds={time.time() - t:.1f}", flush=True)
