"""第 1 集動態分鏡：3D 攝影機運鏡＋角色在兩個姿勢間連續動作＋轉場，有配音就一起合成。

  python scripts/animatic.py render [鏡號…]  # 3D 運鏡逐格算圖到 build/frames/（已存在就跳過）
  python scripts/animatic.py video [voice/]  # 合成 renders/ep1_animatic.mp4
voice/ 內放 tts.py 產生的 1.mp3 … 9.mp3；鏡頭長度會自動配合旁白。
"""
import json
import math
import os
import subprocess
import sys

import bpy
import numpy as np
from mathutils import Quaternion, Vector
from PIL import Image, ImageDraw, ImageFilter

import storyboard as sb

FRAMES = os.path.join(sb.ROOT, "build", "frames")
OUT = os.path.join(sb.ROOT, "renders", "ep1_animatic.mp4")
W, H, FPS = 1080, 1920, 30
BASE = [4, 6, 6, 9, 5, 5, 6, 10, 7]        # 分鏡表的秒數
# 轉場：shadow 黑影掃過、ink 墨煙化開、bleach 亮成一片再浮出、dive 沉進黑暗
TRANS = ["", "shadow", "ink", "bleach", "shadow", "dive", "bleach", "ink", "shadow"]
# 動作發生的區間（佔鏡頭長度的比例）
MOVE = [None, (.40, .55), (.30, .60), (.40, .62), (.12, .60), (.48, .56), (.34, .44), None, (.40, .85)]
# 每鏡攝影機起點→終點：(水平角, 俯角, 畫面涵蓋高度px, 注視點x, 注視點y, 注視點深度, 側傾)
CAM = [
    ((-22, 16, 2250, 540, 960, 0, 0), (8, 5, 1700, 450, 1080, 0, 0)),
    ((24, -6, 2150, 540, 980, -2, -4), (-8, 3, 1620, 520, 960, -2, 1)),
    ((18, 8, 1900, 540, 1040, 0, 0), (-10, 3, 1180, 680, 1110, 0, 0)),
    ((-24, 9, 1950, 480, 1050, 0, 0), (14, 6, 1720, 580, 1080, 0, 0)),
    ((14, 14, 2000, 540, 1100, 0, 0), (-10, 4, 1220, 450, 1110, -1, 0)),
    ((-28, 8, 1950, 560, 990, -2, 0), (18, 0, 1650, 520, 960, -2, 0)),
    ((0, 0, 1350, 500, 1080, 0, 0), (16, 8, 2050, 545, 1010, 0, 2)),
    ((22, 2, 1900, 620, 1050, 0, 0), (-16, 7, 1750, 540, 1060, 0, 0)),
    ((-10, 1, 1500, 470, 1050, 0, 0), (12, 14, 2150, 540, 940, 0, 0)),
]
DIST = 17.0                                # 攝影機距離（越近透視越強）


def ease(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def build(n, pose):
    """執行分鏡函式但不算圖，回傳字幕；場景停留在 Blender 裡。"""
    got = {}
    sb.POSE = pose

    def keep(img, items):
        got["text"] = items
        return img

    sb.write, sb.save = keep, lambda img, name: None
    sb.render = lambda name, frame=None: Image.new("RGBA", (W, H))
    sb.SHOTS[n][0]()
    return got["text"]


def state():
    bpy.context.view_layer.update()
    st = {}
    for o in bpy.context.scene.collection.objects:
        if o.parent is None and o.type in ("MESH", "ARMATURE"):
            bones = {b.name: b.matrix_basis.copy() for b in o.pose.bones} if o.type == "ARMATURE" else {}
            verts = [v.co.copy() for v in o.data.vertices] if o.type == "MESH" else []
            st[o.name] = (o.matrix_world.copy(), bones, verts)
    return st


def place_camera(n, u, t, lens_s, shake):
    a, b = CAM[n]
    k = ease(u) * 0.8 + u * 0.2                    # 起步、收尾柔和，中段不停
    az, el, hpx, cx, cy, cd, roll = (x + (y - x) * k for x, y in zip(a, b))
    az += 1.2 * math.sin(t * 1.3)                  # 手持感
    el += 0.6 * math.sin(t * 1.9)
    target = sb.P(cx, cy, cd) + Vector((shake[0], 0, shake[1]))
    az, el = math.radians(az), math.radians(el)
    pos = target + DIST * Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    cam = bpy.context.scene.camera
    cam.location = pos
    q = (target - pos).to_track_quat("-Z", "Y")
    cam.rotation_euler = (q @ Quaternion((0, 0, 1), math.radians(roll))).to_euler()
    cam.data.lens = 36.0 * DIST / (hpx / sb.PPU)
    cam.data.dof.focus_distance = DIST
    cam.data.dof.aperture_fstop = 0.22


def render(picks):
    for n in picks:
        folder = os.path.join(FRAMES, str(n + 1))
        raw = os.path.join(folder, "raw")
        os.makedirs(raw, exist_ok=True)
        text0 = build(n, 0)
        old = state()
        objs0 = set(old)
        text1 = build(n, 1)
        new = state()
        json.dump([text0, text1], open(os.path.join(folder, "text.json"), "w"), ensure_ascii=False)
        sc = bpy.context.scene
        sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 50
        sc.cycles.samples = 10
        sc.render.use_persistent_data = True
        L = BASE[n]
        count = int(round(L * AFPS))
        move = MOVE[n]
        for f in range(count):
            path = os.path.join(raw, f"{f:04d}.png")
            if os.path.exists(path):
                continue
            t = f / AFPS
            u = f / max(count - 1, 1)
            if n == 0:                              # 笑得前仰後合
                m = 0.5 - 0.5 * math.cos(t * 6.5)
            elif n == 7:                            # 走路
                m = 0.5 - 0.5 * math.cos(t * 5.2)
            else:
                m = ease((u - move[0]) / (move[1] - move[0]))
                if n == 6 and u > move[0]:          # 嚇到往後彈，過頭再彈回
                    x = (u - move[0]) / (move[1] - move[0])
                    m = 1 - math.exp(-4 * x) * math.cos(7 * x)
            for name, (world, bones, verts) in new.items():
                o = sc.collection.objects[name]
                if name in objs0:
                    w0, b0, v0 = old[name]
                    o.matrix_world = w0.lerp(world, m)
                    for bn, mat in bones.items():
                        o.pose.bones[bn].matrix_basis = b0[bn].lerp(mat, m)
                    if len(v0) == len(verts) and any((p - q).length > 1e-4 for p, q in zip(v0, verts)):
                        for v, p, q in zip(o.data.vertices, v0, verts):
                            v.co = p.lerp(q, m)
                        o.data.update()
                else:
                    o.hide_render = m < 0.5
            shake = (0.0, 0.0)
            if n == 6 and 0 <= t - move[0] * L < 0.6:
                d = t - move[0] * L
                shake = (0.25 * math.sin(d * 55) * math.exp(-d * 6), 0.18 * math.cos(d * 47) * math.exp(-d * 6))
            place_camera(n, u, t, L, shake)
            if n == 7:
                sc.camera.location.z += 0.06 * abs(math.sin(t * 5.2))
            sc.render.filepath = path
            bpy.ops.render.render(write_still=True)
        subprocess.run([sys.executable, os.path.join(sb.ROOT, "scripts", "postprocess.py"), raw,
                        os.path.join(folder, "done"), "--no-title"], check=True)
        print("shot", n + 1, "frames", count, flush=True)


def duration(path):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path])
    return float(out)


_write = sb.write


_STOPS = [0, 34, 80, 140, 200, 255]
_COLS = [(11, 10, 7), (33, 29, 18), (80, 71, 46), (140, 129, 90), (196, 187, 146), (226, 219, 182)]
_LUT = np.stack([np.interp(np.arange(256), _STOPS, [c[i] for c in _COLS]) for i in range(3)], 1).astype(np.uint8)


def parchment(img):
    """低彩度橄欖羊皮紙色調。"""
    g = np.asarray(img.resize((W, H), Image.BICUBIC).convert("L"))
    return Image.fromarray(_LUT[g])


def layer(items):
    clear = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    return _write(clear, [(t, s, x, y, tuple(c)) for t, s, x, y, c in items])


def video(voice=None):
    files, text, clips, lens = [], [], [], []
    for i, base in enumerate(BASE, 1):
        folder = os.path.join(FRAMES, str(i))
        done = os.path.join(folder, "done")
        files.append([os.path.join(done, n) for n in sorted(os.listdir(done))])
        text.append([layer(x) for x in json.load(open(os.path.join(folder, "text.json")))])
        clip = os.path.join(voice, f"{i}.mp3") if voice else None
        if clip and os.path.exists(clip):
            clips.append(clip)
            lens.append(duration(clip) + (1.2 if i == 9 else 0.45))
        else:
            clips.append(None)
            lens.append(float(base))

    def frame(n, t):
        """第 n 鏡在 t 秒時的畫面；旁白較長時，運鏡跟著放慢。"""
        u = min(max(t / lens[n], 0), 1)
        img = Image.open(files[n][min(int(u * len(files[n])), len(files[n]) - 1)]).convert("RGB")
        img = parchment(img)
        switch = sum(MOVE[n]) / 2 if MOVE[n] else 0.5
        pose = int(u >= switch) if n not in (0, 7) else 1
        top = text[n][pose]
        a = ease((t - (switch * lens[n] if pose and MOVE[n] else 0)) / 0.3)
        if a < 1:
            top = top.copy()
            top.putalpha(top.getchannel("A").point(lambda v: int(v * a)))
        return Image.alpha_composite(img.convert("RGBA"), top).convert("RGB")

    yy, xx = np.mgrid[0:H // 4, 0:W // 4].astype(np.float32)
    smoke = sb.noise2(H // 4, W // 4, 77, 6)
    smoke = (smoke - smoke.min()) / (smoke.max() - smoke.min())
    frayed = sb.noise2(H // 4, W // 4, 91, 10)

    def mask_of(a):
        return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR)

    def zoomed(img, z):
        return img.resize((W, H), Image.BILINEAR, box=(W / 2 - W / z / 2, H / 2 - H / z / 2,
                                                       W / 2 + W / z / 2, H / 2 + H / z / 2))

    def blend(kind, a, b, u):
        dark = Image.new("RGB", (W, H), (13, 11, 7))
        if kind == "shadow":                                # 毛邊黑影掃過鏡頭，後面是下一景
            x = xx / (W / 4) + frayed * 0.35 + (yy / (H / 4) - 0.5) * 0.25
            head = -0.5 + u * 3.3
            body = np.clip((head - x) / 0.12, 0, 1) * np.clip((x - (head - 1.7)) / 0.12, 0, 1)
            under = Image.composite(b, a, mask_of((head - 0.85 - x) / 0.1 + 0.5))
            return Image.composite(dark, under, mask_of(body))
        if kind == "ink":                                   # 墨煙從畫面裡化開
            edge = ease(u) * 1.4 - 0.2
            out = Image.composite(b, a, mask_of((edge - smoke) / 0.10 + 0.5))
            rim = np.exp(-((smoke - edge) / 0.07) ** 2) * math.sin(math.pi * u)
            return Image.composite(dark, out, mask_of(rim * 1.1))
        light = Image.new("RGB", (W, H), (214, 205, 164))
        if kind == "bleach":                                # 光暈開成一片，下一景從光裡浮出
            k = ease(1 - abs(u * 2 - 1))
            base = zoomed(a, 1 + 0.25 * u) if u < .5 else zoomed(b, 1 + 0.25 * (1 - u))
            return Image.blend(base, light, min(k * 1.15, 1))
        # dive：衝進黑暗，再退出來
        k = ease(1 - abs(u * 2 - 1))
        base = zoomed(a, 1 + 1.3 * ease(u * 2)) if u < .5 else zoomed(b, 1 + 0.5 * ease(2 - u * 2))
        return Image.blend(base, dark, min(k * 1.2, 1))

    starts = [sum(lens[:i]) for i in range(len(lens))]
    total = sum(lens)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-"]
    have = [(c, s) for c, s in zip(clips, starts) if c]
    for c, _ in have:
        cmd += ["-i", c]
    if have:
        chains = [f"[{j + 1}]adelay={int((s + 0.2) * 1000)}:all=1[a{j}]" for j, (_, s) in enumerate(have)]
        mix = "".join(f"[a{j}]" for j in range(len(have))) + f"amix=inputs={len(have)}:normalize=0[a]"
        cmd += ["-filter_complex", ";".join(chains + [mix]), "-map", "0:v", "-map", "[a]", "-c:a", "aac", "-b:a", "160k"]
    cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "medium", "-t", f"{total:.2f}", OUT]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    T = 0.9
    for f in range(int(total * FPS)):
        now = f / FPS
        n = max(i for i, s in enumerate(starts) if s <= now)
        img = frame(n, now - starts[n])
        nxt = n + 1
        if nxt < 9 and starts[nxt] - now < T / 2:
            img = blend(TRANS[nxt], img, frame(nxt, 0), 0.5 - (starts[nxt] - now) / T)
        elif n > 0 and now - starts[n] < T / 2:
            img = blend(TRANS[n], frame(n - 1, lens[n - 1]), img, 0.5 + (now - starts[n]) / T)
        proc.stdin.write(img.tobytes())
    proc.stdin.close()
    proc.wait()
    print(f"seconds={total:.1f} voiced={len(have)} -> {OUT}")


if __name__ == "__main__":
    if sys.argv[1] == "render":
        render([int(a) - 1 for a in sys.argv[2:]] or range(9))
    else:
        video(sys.argv[2] if len(sys.argv) > 2 else None)
