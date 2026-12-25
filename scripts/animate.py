"""在靜態場景上加 4 秒動態：抬手、紙牌升起、薄紗飄動、霧流動、鏡頭慢推。

  blender -b blend/ep1_magician.blend -P scripts/animate.py -- --out frames/
  python scripts/animate.py --scene blend/ep1_magician.blend --out frames/
選項：--frames 1,30,120（只算這幾格）  --scale 0.35  --samples 12  --blend 另存動畫檔
已經算好的格子會跳過，中斷後可直接重跑。
"""
import argparse
import math
import os
import random
import sys
import time

import bpy
import numpy as np
from mathutils import Quaternion, Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
ap = argparse.ArgumentParser()
ap.add_argument("--scene", help="用 pip 的 bpy 執行時指定 .blend")
ap.add_argument("--out")
ap.add_argument("--frames")
ap.add_argument("--blend")
ap.add_argument("--scale", type=float, default=1.0)
ap.add_argument("--samples", type=int, default=12)
args = ap.parse_args(argv)

if args.scene:
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(args.scene))
scene = bpy.context.scene
objs = bpy.data.objects
random.seed(11)

N = 120
scene.frame_start, scene.frame_end = 1, N
scene.render.fps = 30
PPU, CAM_D = 150.0, 40.0      # 與 build_scene.py 相同


def P(px, py, y=0.0):
    k = (CAM_D + y) / CAM_D
    return Vector(((px - 540) / PPU * k, y, 6.4 + (960 - py) / PPU * k))


def ease(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- 抬手、轉頭
rig = objs["magician_rig"]


def turn(bone, frame, deg):
    """繞世界 Y 軸（畫面平面）旋轉骨頭。"""
    pb = rig.pose.bones[bone]
    pb.rotation_mode = "QUATERNION"
    axis = pb.bone.matrix_local.to_3x3().inverted() @ Vector((0, 1, 0))
    pb.rotation_quaternion = Quaternion(axis, math.radians(deg))
    pb.keyframe_insert("rotation_quaternion", frame=frame)


for f in range(1, N + 1):
    lift = ease((f - 4) / 36)                     # 約 1.2 秒抬到定位
    over = 4.0 * math.exp(-((f - 43) / 6.0) ** 2)  # 到位時微微過頭再回來
    breathe = math.sin(f / N * math.tau * 1.5)
    turn("upperarm.L", f, -44 * (1 - lift) + over + 0.8 * breathe * lift)
    turn("forearm.L", f, -20 * (1 - ease((f - 10) / 36)) + over * 0.8)
    turn("hand.L", f, 16 * (1 - ease((f - 16) / 34)) + over)
    turn("upperarm.R", f, 1.2 * breathe)
    turn("neck", f, 3.0 * (1 - lift) - 2.0 * ease((f - 50) / 50))   # 低頭 → 抬眼看牌
    turn("head", f, 4.0 * (1 - lift) - 3.0 * ease((f - 55) / 50))
    for fi in range(5):
        for k in range(3):
            turn(f"finger{fi}_{k}.L", f, -9 * (1 - ease((f - 22 - fi * 3) / 20)))  # 手指依序張開

# ---------------------------------------------------------------- 紙牌：沿螺旋從掌心升起
cards = sorted((o for o in objs if o.type == "EMPTY" and o.name.startswith("card")), key=lambda o: o.name)
rest = [c.location.copy() for c in cards]
origin = P(248, 868, -0.7)
for i, c in enumerate(cards):
    path = [origin] + rest[: i + 1]
    start, dur = 34 + i * 5, 14 + i * 2.6
    base = c.rotation_euler.copy()
    spin = random.choice((-1, 1)) * random.uniform(1.6, 3.2)
    for f in range(1, N + 1):
        t = ease((f - start) / dur)
        s = t * (len(path) - 1)
        k = min(int(s), len(path) - 2)
        p = path[k].lerp(path[k + 1], s - k)
        p.z += 0.05 * math.sin(f * 0.11 + i * 1.3) * t
        grow = 0.001 if f < start else 0.25 + 0.75 * ease((f - start) / (dur * 0.7))
        c.location = p
        c.scale = (grow, grow, grow)
        c.rotation_euler = (base.x, base.y + 0.10 * math.sin(f * 0.09 + i), base.z + spin * (1 - t))
        for path_name in ("location", "scale", "rotation_euler"):
            c.keyframe_insert(path_name, frame=f)


# ---------------------------------------------------------------- 薄紗、燕尾、披肩飄動
def wave(o, amp, length, cycles, pin_top=True):
    """兩個形狀鍵（sin、cos）合成行進波。上緣固定，越往下擺幅越大。"""
    me = o.data
    co = np.array([v.co for v in me.vertices], np.float32)
    top, bot = co[:, 2].max(), co[:, 2].min()
    span = max(top - bot, 1e-6)
    d = (top - co[:, 2]) / span if pin_top else np.ones(len(co))
    if o.name.startswith("veil"):            # 薄紗：從靠身體那端往外傳
        left = co[:, 0].min()
        d = (co[:, 0] - left) / max(co[:, 0].max() - left, 1e-6)
    phase = (co[:, 0] + co[:, 2] * 0.6) / length * math.tau
    o.shape_key_add(name="Basis", from_mix=False)
    keys = []
    for name, fn in (("s", np.sin), ("c", np.cos)):
        k = o.shape_key_add(name=name, from_mix=False)
        k.slider_min, k.slider_max = -1.0, 1.0
        off = fn(phase) * amp * d ** 1.4
        for j, v in enumerate(k.data):
            v.co = (float(co[j, 0] + off[j] * 0.6), float(co[j, 1]), float(co[j, 2] + off[j] * 0.45))
        keys.append(k)
    for f in range(1, N + 1):
        a = (f - 1) / N * math.tau * cycles
        keys[0].value, keys[1].value = math.cos(a), -math.sin(a)
        for k in keys:
            k.keyframe_insert("value", frame=f)


for i, name in enumerate(("veil_a", "veil_b", "veil_c")):
    wave(objs[name], 0.24, 2.4 + 0.3 * i, 3)
for name in ("tail.L", "tail.R"):
    wave(objs[name], 0.09, 2.0, 2)
for name in ("cape0", "cape1"):
    wave(objs[name], 0.05, 1.1, 3)


# ---------------------------------------------------------------- 霧
def mist_image(name, seed, w=768, h=192):
    rng = np.random.default_rng(seed)
    acc, amp, tot = np.zeros((h, w), np.float32), 1.0, 0.0
    for cells in (6, 12, 24, 48):
        gx, gyy = cells, max(cells // 3, 2)
        g = rng.random((gyy + 2, gx + 2)).astype(np.float32)
        x, y = np.linspace(0, gx, w, endpoint=False), np.linspace(0, gyy, h, endpoint=False)
        xi, yi = x.astype(int), y.astype(int)
        fx, fy = (x - xi)[None, :], (y - yi)[:, None]
        fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
        acc += amp * ((g[yi][:, xi] * (1 - fx) + g[yi][:, xi + 1] * fx) * (1 - fy)
                      + (g[yi + 1][:, xi] * (1 - fx) + g[yi + 1][:, xi + 1] * fx) * fy)
        tot += amp
        amp *= 0.55
    a = np.clip((acc / tot - 0.36) * 3.0, 0, 1)
    a *= np.exp(-((np.linspace(-1, 1, h)[:, None]) / 0.5) ** 2)
    a *= np.clip(np.minimum(np.linspace(0, 8, w), np.linspace(8, 0, w)), 0, 1)[None, :]
    rgba = np.ones((h, w, 4), np.float32)
    rgba[..., 3] = a
    im = bpy.data.images.new(name, w, h, alpha=True)
    im.pixels.foreach_set(rgba.astype(np.float32).ravel())
    im.pack()
    return im


def lin(c):
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def mist(name, seed, py, height, depth, opacity, drift, color):
    quad = [P(-600, py + height / 2, depth), P(1700, py + height / 2, depth),
            P(1700, py - height / 2, depth), P(-600, py - height / 2, depth)]
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in quad], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new(name="UVMap")
    for loop, c in zip(uv.data, [(0, 0), (1, 0), (1, 1), (0, 1)]):
        loop.uv = c
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image, tex.extension = mist_image(name, seed), "CLIP"
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = opacity
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*lin(color), 1)
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(tex.outputs["Alpha"], mul.inputs[0])
    nt.links.new(mul.outputs[0], mix.inputs["Fac"])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
    me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    for f in range(1, N + 1):
        o.location.x = drift / PPU * ((f - 1) / (N - 1) - 0.5)
        o.keyframe_insert("location", frame=f)


mist("mist_far", 3, 1520, 520, 16.0, 0.75, 260, (0.74, 0.65, 0.45))
mist("mist_mid", 5, 1650, 430, 6.0, 0.60, -340, (0.66, 0.56, 0.37))
mist("mist_back", 8, 1700, 300, 1.4, 0.50, 420, (0.58, 0.49, 0.31))
mist("mist_front", 13, 1800, 360, -1.6, 0.28, -460, (0.42, 0.34, 0.20))

# ---------------------------------------------------------------- 鏡頭慢推
cam = scene.camera
for f in range(1, N + 1):
    t = (f - 1) / (N - 1)
    t = 0.6 * t + 0.4 * ease(t)
    cam.location = (-0.10 * t, -CAM_D + 2.6 * t, 6.4 + 0.12 * t)
    cam.keyframe_insert("location", frame=f)
cam.data.dof.focus_distance = CAM_D - 1.3

scene.render.resolution_percentage = int(args.scale * 100)
scene.cycles.samples = args.samples
scene.cycles.seed = 1
scene.render.use_persistent_data = True

if args.blend:
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.blend), compress=True)
if args.out:
    frames = [int(x) for x in args.frames.split(",")] if args.frames else range(1, N + 1)
    os.makedirs(args.out, exist_ok=True)
    for f in frames:
        path = os.path.abspath(os.path.join(args.out, f"{f:04d}.png"))
        if os.path.exists(path):
            continue
        scene.frame_set(f)
        scene.render.filepath = path
        t = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"frame={f} render_seconds={time.time() - t:.1f}", flush=True)
