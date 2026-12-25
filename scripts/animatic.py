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
from mathutils import Matrix, Quaternion, Vector
from PIL import Image, ImageDraw, ImageFilter

import scene3d
import storyboard as sb
from ep1_script import PAUSE, PAUSE_LAST, SHOTS

FRAMES = os.path.join(sb.ROOT, "build", "frames")
OUT = os.path.join(sb.ROOT, "renders", "ep1_animatic.mp4")
W, H, FPS = 1080, 1920, 30
AFPS = 15                                  # 木偶動畫「一拍二」
BASE = [4, 6, 6, 9, 5, 5, 6, 10, 7]        # 分鏡表的秒數
# 轉場：shadow 黑影掃過、ink 墨煙化開、bleach 亮成一片再浮出、dive 沉進黑暗
TRANS = ["", "shadow", "ink", "bleach", "shadow", "dive", "bleach", "ink", "shadow"]
# 動作發生的區間（佔鏡頭長度的比例）
MOVE = [None, (.40, .55), (.30, .60), (.40, .62), (.12, .60), (.48, .56), (.34, .44), None, (.40, .85)]
WALK = 1.7                                 # 回家路上每秒走幾單位
RES = 50                                   # 算圖解析度（%）
LEAD = 0.45                                # 每鏡開頭留給轉場的時間
GRIP = {1: (.10, .24, .36, .50), 5: (.16, .38, .56, .80)}   # 手：開始握、握緊、開始開、全開


def ease(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def build(n, pose):
    """搭出第 n 鏡的場景，回傳攝影機路徑。"""
    sb.POSE = pose
    return scene3d.SHOTS[n]()


def state():
    bpy.context.view_layer.update()
    st = {}
    for o in bpy.context.scene.collection.objects:
        if o.parent is None and o.type in ("MESH", "ARMATURE", "EMPTY"):
            bones = {b.name: b.matrix_basis.copy() for b in o.pose.bones} if o.type == "ARMATURE" else {}
            verts = [v.co.copy() for v in o.data.vertices] if o.type == "MESH" else []
            st[o.name] = (o.matrix_world.copy(), bones, verts)
    return st


def place_camera(path, u, t, shake):
    """沿著空間曲線走的攝影機：位置、注視點、鏡頭、側傾都平滑通過每個關鍵點。"""
    u = ease(u) * 0.55 + u * 0.45                       # 起步、收尾柔和，中段不停
    keys = [(k[0], (*k[1], *k[2], k[3], k[4], k[5] if len(k) > 5 else 1.0)) for k in path]
    i = max(min(next((j for j, k in enumerate(keys) if k[0] >= u), len(keys) - 1), len(keys) - 1), 1)
    (t1, b), (t2, c) = keys[i - 1], keys[i]
    t0, a = keys[i - 2] if i > 1 else (t1 - (t2 - t1), b)
    t3, d = keys[i + 1] if i + 1 < len(keys) else (t2 + (t2 - t1), c)
    h, w = t2 - t1, min(max((u - t1) / (t2 - t1), 0), 1)
    v = []
    for p0, p1, p2, p3 in zip(a, b, c, d):
        m1, m2 = (p2 - p0) / (t2 - t0) * h, (p3 - p1) / (t3 - t1) * h
        v.append((2 * w ** 3 - 3 * w ** 2 + 1) * p1 + (w ** 3 - 2 * w ** 2 + w) * m1
                 + (3 * w ** 2 - 2 * w ** 3) * p2 + (w ** 3 - w ** 2) * m2)
    pos, target = Vector(v[:3]), Vector(v[3:6])
    pos += Vector((.05 * math.sin(t * 1.3) + shake[0], 0, .04 * math.sin(t * 1.9) + shake[1]))     # 手持感
    cam = bpy.context.scene.camera
    cam.location = pos
    if bpy.context.scene.get("orbit"):
        scene3d.follow(pos)
    q = (target - pos).to_track_quat("-Z", "Y")
    cam.rotation_euler = (q @ Quaternion((0, 0, 1), math.radians(v[7]))).to_euler()
    cam.data.lens = v[6]
    cam.data.dof.focus_distance = (target - pos).length * v[8]      # v[8] 讓焦點前後轉換
    cam.data.dof.aperture_fstop = 0.16


def render(picks):
    for n in picks:
        folder = os.path.join(FRAMES, str(n + 1))
        raw = os.path.join(folder, "raw")
        os.makedirs(raw, exist_ok=True)
        build(n, 0)
        old = state()
        objs0 = set(old)
        path3d = build(n, 1)
        new = state()
        sc = bpy.context.scene
        sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, RES
        sc.cycles.samples = 12
        sc.cycles.use_denoising = True
        sc.cycles.denoiser = "OPENIMAGEDENOISE"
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
            tp, up = math.floor(t * 12) / 12, math.floor(t * 12) / 12 / L      # 木偶一秒 12 格，鏡頭保持順
            t_cam, u_cam, t, u = t, u, tp, up
            if n == 0:                              # 笑得前仰後合
                m = 0.5 - 0.5 * math.cos(t * 4.4)
            elif n == 7:                            # 走路
                m = 0.5 - 0.5 * math.cos(t * 3.9)
            elif n in GRIP:                         # 張開（有硬幣）→握拳→張開（空的）
                c0, c1, o0, o1 = GRIP[n]
                m = 1 - ease((u - c0) / (c1 - c0)) + ease((u - o0) / (o1 - o0))
            else:
                m = ease((u - move[0]) / (move[1] - move[0]))
            for name, (world, bones, verts) in new.items():
                o = sc.collection.objects[name]
                if name in objs0:
                    w0, b0, v0 = old[name]
                    M = w0.lerp(world, m)
                    if o.type == "ARMATURE":            # 以骨盆為軸心轉身，不會甩出去
                        hip = o.data.bones["pelvis"].head_local
                        M.translation += (w0 @ hip).lerp(world @ hip, m) - M @ hip
                    o.matrix_world = M
                    for bn, mat in bones.items():
                        o.pose.bones[bn].matrix_basis = b0[bn].lerp(mat, m)
                    if len(v0) == len(verts) and any((p - q).length > 1e-4 for p, q in zip(v0, verts)):
                        for v, p, q in zip(o.data.vertices, v0, verts):
                            v.co = p.lerp(q, m)
                        o.data.update()
                else:
                    o.hide_render = m < 0.5
                if n in GRIP and name.startswith("coin"):
                    o.hide_render = u > GRIP[n][1]
                if name.startswith("scroll"):       # 樹往後退＝人往前走，循環不斷
                    o.location.x = WALK * t
                if name.startswith("drift"):
                    o.location = Vector(o["vel"]) * t
                if name.startswith("sway"):         # 爐火搖曳
                    piv = Vector(o["pivot"])
                    amp = 7
                    a = math.radians(amp) * math.sin(t * 6 + piv.x * 9)
                    o.matrix_world = (Matrix.Translation(piv) @ Matrix.Rotation(a, 4, "Y") @ Matrix.Translation(-piv))
            shake = (0.0, 0.0)
            place_camera(path3d, u_cam, t_cam, shake)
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
_COLS = [(13, 10, 7), (38, 29, 18), (92, 71, 43), (156, 127, 82), (208, 181, 130), (235, 215, 172)]
_LUT = np.stack([np.interp(np.arange(256), _STOPS, [c[i] for c in _COLS]) for i in range(3)], 1).astype(np.uint8)


def parchment(img):
    """舊羊皮紙：褐、煙燻棕、褪色琥珀。"""
    g = np.asarray(img.resize((W, H), Image.BICUBIC).convert("L"))
    return Image.fromarray(_LUT[g])


def caption(who, text):
    """一句字幕；對白加引號，太長就在逗號處換行。"""
    if who != "旁白":
        text = f"「{text}」"
    size = 78 if text.startswith("「哇") else 54
    rows = [text]
    if len(text) > 15:
        cut = min((i for i, c in enumerate(text[:-2]) if c in "，。"), key=lambda i: abs(i - len(text) / 2), default=None)
        if cut is not None:
            rows = [text[:cut + 1], text[cut + 1:]]
    clear = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    return _write(clear, [(r, size, 540, 1470 + k * (size + 22), sb.CREAM) for k, r in enumerate(rows)])


def finale():
    clear = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    return _write(clear, [("觀眾有了期待，", 112, 540, 360, sb.CREAM), ("自然就會靠過來。", 112, 540, 505, sb.CREAM),
                          ("觀念取自 Darwin Ortiz《Strong Magic》", 34, 540, 1500, sb.DIM)])


def ease_a(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def paper():
    """紙纖維、斑駁與毛邊暗框：回傳乘在畫面上的係數。"""
    rng = np.random.default_rng(12)
    fib = Image.new("L", (W, H), 128)
    d = ImageDraw.Draw(fib)
    for _ in range(5200):
        x, y, a, n = rng.uniform(0, W), rng.uniform(0, H), rng.uniform(0, math.tau), rng.uniform(14, 60)
        bend = rng.uniform(-.5, .5)
        pts = [(x + math.cos(a + bend * k / 4) * n * k / 4, y + math.sin(a + bend * k / 4) * n * k / 4) for k in range(5)]
        d.line(pts, fill=int(128 + rng.choice((-1, 1)) * rng.uniform(14, 52)), width=1)
    fib = np.asarray(fib.filter(ImageFilter.GaussianBlur(0.7)), np.float32) / 128 - 1
    blot = sb.noise2(H, W, 61, 5)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    edge = np.minimum(np.minimum(xx, W - xx), np.minimum(yy, H - yy)) + sb.noise2(H, W, 62, 6) * 60
    frame = ease_a((edge + 6) / 95)
    return ((1 + fib * 0.34 + blot * 0.16) * (0.12 + 0.88 * frame))[..., None]


def dust_field(n=70):
    rng = np.random.default_rng(23)
    return [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(1.0, 3.6), rng.uniform(4, 17), rng.uniform(0, 6.3))
            for _ in range(n)]


def add_dust(img, now, field):
    """飄在光裡的灰塵。"""
    lay = Image.new("L", (W // 2, H // 2), 0)
    d = ImageDraw.Draw(lay)
    for x, y, r, v, ph in field:
        px = (x + 28 * math.sin(now * 0.35 + ph) + now * v * 0.5) % W / 2
        py = (y - now * v) % H / 2
        glow = 90 + 70 * math.sin(now * 0.8 + ph)
        d.ellipse((px - r, py - r, px + r, py + r), fill=int(glow))
    lay = lay.filter(ImageFilter.GaussianBlur(1.6)).resize((W, H), Image.BILINEAR)
    return Image.composite(Image.new("RGB", (W, H), (236, 212, 160)), img, lay.point(lambda v: int(v * 0.75)))


def video(voice=None):
    files, clips, lens, cues = [], [], [], []
    for i, base in enumerate(BASE, 1):
        done = os.path.join(FRAMES, str(i), "done")
        files.append([os.path.join(done, n) for n in sorted(os.listdir(done))])
        lines = SHOTS[i - 1]
        clip = os.path.join(voice, f"{i}.mp3") if voice else None
        lead = LEAD
        if clip and os.path.exists(clip):
            clips.append(clip)
            spans = [duration(os.path.join(voice, f"{i}_{j}.mp3")) + (PAUSE_LAST if i == 9 else PAUSE)
                     for j in range(len(lines))]
            lens.append(lead + sum(spans) + (2.6 if i == 9 else 0.35))
        else:
            clips.append(None)
            lens.append(float(base))
            total_chars = sum(len(x) for _, x in lines)
            spans = [(base - lead - 0.4) * len(x) / total_chars for _, x in lines]
        t0, row = lead, []
        for (who, line), span in zip(lines, spans):
            row.append((t0, t0 + span, finale() if "自然就會靠過來" in line else caption(who, line)))
            t0 += span
        if i == 9:
            row[-1] = (row[-1][0], 1e9, row[-1][2])
        cues.append(row)

    def frame(n, t):
        """第 n 鏡在 t 秒時的畫面（不含字幕）；旁白較長時，運鏡跟著放慢。"""
        u = min(max(t / lens[n], 0), 1) * (len(files[n]) - 1)
        i = int(u)
        img = Image.open(files[n][i]).convert("RGB")
        if u - i > 0.05 and i + 1 < len(files[n]):          # 補間，動作更柔
            img = Image.blend(img, Image.open(files[n][i + 1]).convert("RGB"), u - i)
        return parchment(img)

    def with_text(img, n, t):
        for t0, t1, top in cues[n]:
            a = ease((t - t0) / 0.25) * ease((t1 - t) / 0.15)
            if a > 0.01:
                if a < 1:
                    top = top.copy()
                    top.putalpha(top.getchannel("A").point(lambda v: int(v * a)))
                img = Image.alpha_composite(img.convert("RGBA"), top).convert("RGB")
        return img

    grit, motes = paper(), dust_field()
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
        light = Image.new("RGB", (W, H), (222, 199, 150))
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
        chains = [f"[{j + 1}]adelay={int((s + LEAD) * 1000)}:all=1[a{j}]" for j, (_, s) in enumerate(have)]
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
        img = add_dust(img, now, motes)
        jitter = 1 + 0.018 * math.sin(now * 7.3) * math.sin(now * 3.1)          # 燭光呼吸
        img = Image.fromarray(np.clip(np.asarray(img, np.float32) * grit * jitter, 0, 255).astype(np.uint8))
        proc.stdin.write(with_text(img, n, now - starts[n]).tobytes())
    proc.stdin.close()
    proc.wait()
    print(f"seconds={total:.1f} voiced={len(have)} -> {OUT}")


if __name__ == "__main__":
    if sys.argv[1] == "render":
        render([int(a) - 1 for a in sys.argv[2:]] or range(9))
    else:
        video(sys.argv[2] if len(sys.argv) > 2 else None)
