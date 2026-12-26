"""小菜打翻酒杯：動畫。ep1_spill_film.py info | one 格… | cut。每秒 24 格；PCT=解析度%。
場景跟分鏡圖一樣是左右相反擺的，剪接時整張翻面（小菜在左、往右甩）。結尾跟 ep1_coin.py 的開頭疊在一起接。"""
import math
import os
import random
import re
import subprocess
import sys

import ep1_coin as c
from ep1_coin import FPS, N, R, ROOT, V0, far, glide, lane, sm

OUT = f"{ROOT}/build/spill_f" + ("/t" if os.environ.get("OUTT") else "")      # OUTT=1：試算另外放
rows = [l.split("|") for l in open(f"{ROOT}/renders/ep1_timing.md") if re.match(r"\| \d", l)]
K = [next(i for i, r in enumerate(rows) if r[6].strip().startswith(w)) for w in ("他撞翻了酒", "這次", "看的是那杯酒", "達叔撿起")]
DUR = [float(rows[k][4]) for k in K]
TXT = [rows[k][6].strip() for k in K]
HITS = 3.05                              # 拳頭碰到酒杯
AT = [HITS + .15]
AT.append(AT[0] + DUR[0] + .45)
AT.append(AT[1] + DUR[1] + .45)
ENTER = AT[2] + DUR[2] + .15             # 硬幣滾進畫面
JOIN = ENTER + 1.15                      # 這一刻＝ep1_coin.py 的 0 秒
AT.append(JOIN + c.AT[0])
FADE = .42                               # 兩段疊在一起幾秒（硬幣位置大小都相同，只有背景換）
TAIL = 2.9                               # 後面接到達叔按住、撥一下
END = JOIN + TAIL


def path(keys, t, width=.12):
    """keys：[(秒, (一串數字))]，每個數字各自平滑。"""
    return [glide([(k, v[i]) for k, v in keys], t, width) for i in range(len(keys[0][1]))]


def run(todo, S):
    import bpy
    from mathutils import Matrix, Vector as V
    rot, x, B, TOP, faces, s3, sb, e, sc, cam = S.rot, S.x, S.B, S.TOP, S.faces, S.s3, S.sb, S.e, S.sc, S.cam
    M = Matrix.Diagonal((-1, 1, 1, 1))
    CUP = S.CUP
    C = CUP + V((-.75, .10, 0))                             # 酒杯最後躺的地方
    S.clear()

    # ---- 酒杯：先算出躺平和直立時最低點，任何角度都貼著桌面
    mug, _ = S.cup(CUP, 0)
    inv = mug.matrix_world.inverted()
    pts = [inv @ k.matrix_world @ v.co for k in mug.children for v in k.data.vertices]
    top = max(p.z for p in pts)
    rim = [p for p in pts if p.z > top - .02]

    def cup_m(t):
        """被拳頭推倒：先快速歪掉、滑出去、落桌彈一下、左右晃幾下停住。"""
        k = t - HITS
        tilt = 0 if k <= 0 else glide(((-1, 0), (0, 0), (.10, 30), (.24, 56), (.42, 90), (.54, 82), (.66, 90), (.76, 87), (.86, 90), (9, 90)), k, .022)
        s = 1 - math.exp(-max(k, 0) / .20)
        yaw = 22 * s + (0 if k < .42 else 9 * math.exp(-1.5 * (k - .42)) * math.sin((k - .42) * 7.5))
        A = rot(math.radians(yaw), 4, "Z") @ rot(math.radians(-tilt), 4, "Y") @ Matrix.Scale(.62, 4)
        low = min((A @ p).z for p in pts)
        hop = .10 * math.sin(math.pi * min(max(k / .40, 0), 1))
        p = CUP.lerp(C, s)
        return Matrix.Translation(V((p.x, p.y, TOP + .006 - low + hop))) @ A

    def lip(t):
        m = cup_m(t)
        return min((m @ p for p in rim), key=lambda q: q.x + q.z * .4)

    # ---- 酒：水珠用變形球黏成一股，落桌後變成一灘
    g = random.Random(7)
    G = 11.0
    mb = bpy.data.metaballs.new("wine_blob")
    mb.resolution = mb.render_resolution = .022
    mb.threshold = .5
    blob = bpy.data.objects.new("wine_blob", mb)
    sc.collection.objects.link(blob)
    mb.materials.append(S.wine)
    drops = []
    for i in range(150):
        u = (i + g.random()) / 150
        t0 = HITS + .04 + .34 * u
        o = lip(t0)
        wild = g.random() ** 3
        v = V((-(1.3 + 1.5 * g.random() * (1 - .4 * u)) * (1 + .5 * wild), g.uniform(-.35, .30) * (1 + wild), (2.7 - 2.5 * u) * g.uniform(.75, 1.1) + 1.0 * wild))
        r = (.066 - .030 * wild) * g.uniform(.7, 1.1)
        el = mb.elements.new()
        drops.append((t0, o + V((.05, g.uniform(-.06, .06), 0)), v, r, el))

    def spill(t):
        any_ = False
        for t0, o, v, r, el in drops:
            k = t - t0
            q = o + v * k + V((0, 0, -.5 * G * k * k))
            live = k > 0 and q.z > TOP - .02
            el.radius = r * 1.75 if live else .0001
            el.co = q if live else (0, 0, -30)
            any_ |= live
        blob.hide_render = not any_
    fin = lip(HITS + 4)
    P0 = V((fin.x + .02, fin.y, 0))

    def pool_mesh():
        n, vs = 110, []
        for i in range(n):
            q = math.tau * i / n
            r = 1 + .12 * math.sin(3 * q + 1) + .08 * math.sin(5 * q + 2) + .04 * math.sin(9 * q + 1) + .5 * max(0, math.cos(q - 3.5)) ** 14
            vs.append(V((.80 * r * math.cos(q) - .30, .46 * r * math.sin(q) - .16, 0)))
        return sb.mesh("wine_pool", vs, [tuple(range(n))], S.wine)
    pool = pool_mesh()
    dots = []
    for t0, o, v, r, _ in drops[::3]:                       # 落在外圍的幾滴
        k = (v.z + math.sqrt(v.z ** 2 + 2 * G * max(o.z - TOP, 0))) / G
        q = o + v * k
        n, w = 20, r * g.uniform(.35, .8)
        d = sb.mesh("wine_dot", [V((w * 1.5 * math.cos(math.tau * i / n), w * math.sin(math.tau * i / n), 0)) for i in range(n)], [tuple(range(n))], S.wine)
        dots.append((t0 + k, V((q.x, q.y, TOP + .011)), d))
    LANE = C.y - .60                                        # 硬幣滾的那條線，從酒杯前面過
    trail = sb.mesh("wine_trail", [V((0, -.018, 0)), V((1, -.018, 0)), V((1, .004, 0)), V((0, .010, 0))], [(0, 1, 2, 3)], S.wine)

    # ---- 觀眾：聊天 → 嚇一跳 → 一個個低頭看酒
    st, dy = e.Stage(), C.y + 1.75
    who = ((S.cap, (C.x - 1.75, 1.0 + dy, True, .80), 24, 26, 1), (S.lady, (C.x - .55, 2.3 + dy, True, .78), 40, 24, 1), (S.youth, (C.x + 1.35, 1.7 + dy, False, .79), 26, 26, -1))
    for i, (rig, a, turn, bow, side) in enumerate(who):
        def P(lean, n, hand=(1.0, .5), tw=0, rig=rig, a=a, turn=turn, side=side):
            return lambda: (s3.folk(rig, *a, lean=lean, hand=hand, turn=turn + tw), S.nod(rig, n, side))
        away = (0, 45, 0)[i]
        t = -.3 * i
        k = 0
        while t < HITS - .1:                                # 聊天時搖頭晃腦
            st.pose(rig, t, P((-4, 3)[k % 2], (-9, 3)[k % 2], ((1.25, 1.2), (1.1, .7))[k % 2], away)); t += .85; k += 1
        h = HITS + .10 + .05 * i
        st.pose(rig, h, P(-1, -3, (1.1, .8), away))
        st.pose(rig, h + .28, P(-9, -10, (1.0, 1.2), away * .5)); st.hold(rig, h + .55)
        b = HITS + 1.0 + (.0, .75, .4)[i]
        st.pose(rig, b, P(-4, -5, (1.0, .9), away * .3)); st.pose(rig, b + .75, P(12, bow))
        for k in range(5):
            st.pose(rig, b + 1.9 + k * 1.3, P((10, 13)[k % 2], bow + (-3, 1)[k % 2]))

    # ---- 小菜的兩隻手（肘、腕、指尖；相對骨盆）
    f = lambda *q: [v for p in q for v in p]
    HL, RAISE = f(*S.HIT), f((-.95, .95), (-1.45, 1.55), (-1.55, 2.1))
    FR = f(*S.FRONT)
    left = [(-1, FR), (.62, FR), (.74, [v - (.05 if i % 2 else 0) for i, v in enumerate(FR)]), (.95, FR), (1.45, FR), (2.0, RAISE), (2.45, RAISE),
            (2.80, f((-.62, 1.05), (-.95, 1.75), (-.90, 2.35))), (2.89, f((-.85, 1.10), (-1.45, 1.50), (-1.95, 1.65))), (HITS - .04, HL), (HITS + .09, f((-1.12, 1.1), (-2.28, .85), (-2.85, .8))),
            (HITS + .7, f((-.8, 1.0), (-1.4, 1.0), (-1.9, 1.1))), (99, f((-.8, 1.0), (-1.4, 1.0), (-1.9, 1.1)))]
    right = [(-1, f((.10, 1.15), (-.70, 1.95), (-1.10, 1.95))), (.42, f((-.15, 1.25), (-1.05, 1.95), (-1.45, 1.80))), (.62, f((-.15, 1.15), (-1.02, 1.72), (-1.42, 1.50))),
             (.78, f((-.13, 1.15), (-1.0, 1.72), (-1.38, 1.52))), (1.15, f((.1, 1.1), (-.55, 1.45), (-.95, 1.35))), (1.7, f((.75, 1.2), (.35, .85), (.05, 1.0))), (99, f((.75, 1.2), (.35, .85), (.05, 1.0)))]
    body = [(-1, (4, 0)), (.7, (5, 0)), (1.6, (5, 0)), (2.0, (9, 1)), (2.45, (9, 1)), (2.8, (3, .8)), (HITS, (17, .9)), (HITS + .5, (13, .7)), (99, (8, .5))]
    pair = lambda q: [(q[0], q[1]), (q[2], q[3]), (q[4], q[5])]

    def man(t):
        L, Q = path(left, t, .045), path(right, t, .07)
        if 1.9 < t < 2.8:                                   # 氣到發抖
            k = sm(t, 1.9, 2.2) * (1 - sm(t, 2.55, 2.8))
            L = [v + .016 * k * math.sin(t * 74 + i // 2) * (i // 2) / 2 for i, v in enumerate(L)]
        lean, h = path(body, t, .06)
        fist = sm(t, .86, 1.28)
        S.cai(pair(L), pair(Q), lean=lean, head=(-.75 - .30 * h, 3.32 - .2 * h), lgrip=("open", "fist", fist),
              rgrip=("pinch", "relax", sm(t, .62, .80)), roll=S.UPR + 90 * sm(t, 2.72, 2.98))

    def coin_state(t):
        """手上那顆：另一隻手捏著 → 放進手心 → 握住看不到。"""
        q = sum((x.matrix_world @ B[f"finger{a}_2.R"].tail for a in (2, 3, 4)), V()) / 3
        q.y = min((x.matrix_world @ B[f"finger{a}_{b}.R"].tail).y for a in range(5) for b in range(3)) - .03
        flat = S.palm() + V((-.02, -.05, .10))
        k = sm(t, .60, .76)
        A = S.face.to_quaternion().slerp((rot(math.radians(-62), 4, "X") @ S.face).to_quaternion(), k).to_matrix().to_4x4()
        return q.lerp(flat, k), A

    # ---- 鏡頭（先用幾個定住的姿勢量出手在哪）
    man(.3); h1 = S.palm()
    man(2.2); h2 = S.palm()
    shots = [(-1, h1 + V((.25, -4.3, .55)), h1 + V((.12, 0, .45))), (.25, h1 + V((.25, -4.2, .55)), h1 + V((.12, 0, .45))), (1.0, h1 + V((.10, -3.3, .55)), h1 + V((.05, 0, .22))),
             (1.3, h1 + V((.10, -3.4, .55)), h1 + V((.05, 0, .24))), (2.15, h2 + V((.0, -5.4, .5)), h2 + V((-.05, 0, .20))), (2.65, h2 + V((-.05, -5.2, .4)), h2 + V((-.15, 0, .15))),
             (HITS, CUP + V((.22, -4.5, .75)), CUP + V((.14, 0, .72))), (HITS + .40, C + V((.22, -4.2, .58)), C + V((.05, 0, .55))),
             (HITS + 1.15, C + V((-.1, -3.65, .42)), C + V((-.12, 0, .78))), (99, C + V((-.1, -3.55, .42)), C + V((-.12, 0, .78)))]
    keys = [(t, (*a, *b)) for t, a, b in shots]
    ox = -.02 + C.x + .52 - V0 * (JOIN - ENTER) - far(0)    # 讓硬幣在 ENTER 從畫面邊緣進來

    def roller(t):
        """滾動的硬幣和跟拍鏡頭；算法跟 ep1_coin.py 一樣，再左右反過來。"""
        k = t - JOIN
        full = c.TURNS * math.tau * R
        X = far(k)
        p = V((-(X) + ox + 2 * far(0) * 0, LANE, TOP + .006 + R))
        tilt = math.radians(2.2 * math.sin(k * 5.2))
        D = rot(math.tau * c.spin(0), 4, "Z") @ rot(math.radians(0) + tilt, 4, "X") @ rot(-math.tau * c.TURNS * (1 + X / full), 4, "Y")
        az, el, dist, side, rise, cx = lane(k)
        a, q = math.radians(az), math.radians(el)
        at = V((-(cx + side) + ox, LANE, TOP + R + rise))
        pos = at + V((-math.sin(a) * math.cos(q), -math.cos(a) * math.cos(q), math.sin(q))) * dist
        return p, M @ D @ M, pos, at
    ox = (C.x + .50) + far(ENTER - JOIN)

    movers = [x, cam, mug] + [o for o in S.coin if "glow" not in o.name]
    bones = list(B)
    for o in (*movers, *bones):
        o.rotation_mode = "QUATERNION"
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"

    def state(t):
        for o in (*movers, *bones):
            pass
        st.apply(t)
        man(t)
        mug.matrix_world = cup_m(t)
        spill(t)
        if t < ENTER - .15:
            p, A = coin_state(t)
            S.place(p, A, .30 * (1 - sm(t, .95, 1.2)))
            for o in S.coin:
                if t > 1.22:
                    o.hide_render = True
            foc = path([(-1, tuple(p)), (99, tuple(p))], t) if t < .9 else None
        else:
            p, A, pos2, at2 = roller(t)
            S.place(p, A, 0)
        q = path(keys, t, .16)
        pos, at = V(q[:3]), V(q[3:])
        hand = S.palm()
        look = hand.lerp(cup_m(t).translation + V((0, 0, .15)), sm(t, 2.75, HITS + .1))
        if t < .9:
            look = p.lerp(hand, sm(t, .5, .9))
        if t >= ENTER - .15:
            w = glide(((-9, 0), (ENTER + .42, 0), (ENTER + 1.0, 1), (99, 1)), t, .16)       # 先不動，硬幣滾到酒杯前才開始跟
            pos, at = pos.lerp(pos2, w), at.lerp(at2, w)
            look = look.lerp(p, sm(t, ENTER, ENTER + .45))
        cam.matrix_world = Matrix.Translation(pos) @ (at - pos).to_track_quat("-Z", "Y").to_matrix().to_4x4()
        # 桌上的酒
        k = max(t - HITS - .22, 0)
        grow = 1 - math.exp(-k / .9)
        pool.hide_render = k <= 0
        pool.matrix_world = Matrix.Translation((P0.x, P0.y, TOP + .010)) @ Matrix.Scale(max(grow, .01), 4)
        for when, where, d in dots:
            d.hide_render = t < when
            d.matrix_world = Matrix.Translation(where)
        edge = P0.x - .95
        trail.hide_render = not (t > ENTER and p.x < edge - .02)
        if not trail.hide_render:
            L = min(edge - p.x, .9)
            trail.matrix_world = Matrix.Translation((p.x, LANE, TOP + .012)) @ Matrix.Diagonal((L, 1 - .4 * sm(L, 0, .9), 1, 1))
        for r, a, b in ((S.cap, .5, .30), (S.lady, .55, .4), (S.youth, .5, .25)):
            talk = abs(math.sin(t * 9 + len(r.name))) * a * (t < HITS + .1)
            faces.mouth(r, talk + b * sm(t, HITS + .12, HITS + .3))
        bpy.context.view_layer.update()
        return pos, at, look

    os.makedirs(OUT, exist_ok=True)
    sc.cycles.samples = 12
    for f_ in todo:
        path_ = f"{OUT}/{f_:04d}.png"
        if os.path.exists(path_):
            continue
        t = f_ / FPS
        for o in movers:
            o.animation_data_clear()
        sc.render.use_motion_blur = False
        snaps = []
        for dt in (-.34 / FPS, .34 / FPS):
            pos, at, look = state(t + dt)
            snaps.append([o.matrix_world.decompose() for o in movers] + [b.matrix_basis.decompose() for b in bones])
        for i, o in enumerate((*movers, *bones)):
            for fr, sn in zip((0, 2), snaps):
                l, q, s_ = sn[i]
                if fr:
                    q.make_compatible(snaps[0][i][1])
                o.location, o.rotation_quaternion, o.scale = l, q, s_
                for ch in ("location", "rotation_quaternion", "scale"):
                    o.keyframe_insert(ch, frame=fr)
        cam.data.lens = 50
        cam.data.dof.focus_distance = (look - pos).length
        cam.data.dof.aperture_fstop = glide(((-1, .35), (1.4, .35), (2.1, .45), (HITS, .55), (ENTER, .6), (ENTER + 1.4, .5), (99, .5)), t)
        s3.follow(e.behind(pos, at))
        sc.render.use_motion_blur, sc.render.motion_blur_shutter = True, 2.0
        sc.frame_set(1)
        sc.render.filepath = path_
        bpy.ops.render.render(write_still=True)


def sound(path):
    """酒館人聲、放硬幣、揮手、撞杯、潑酒、杯子晃、硬幣滾；後面接 ep1_coin 的聲音。"""
    import wave

    import numpy as np
    sr, n = 48000, int(END * 48000)
    read = lambda p: np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"], capture_output=True, check=True).stdout, np.float32)
    v = read(f"{ROOT}/renders/voice/旁白_原版.wav")[::-1]
    rng, T = np.random.default_rng(5), np.arange(n) / sr

    def band(s, lo, hi):
        F, q = np.fft.rfft(s), np.fft.rfftfreq(len(s), 1 / sr)
        return np.fft.irfft(F / (1 + (lo / np.maximum(q, 1)) ** 4) / (1 + (q / hi) ** 4), len(s))
    ramp = lambda a, b: np.clip((T - a) / (b - a), 0, 1)
    talk = sum(np.interp((np.arange(n) * k + o) % len(v), np.arange(len(v)), v) for k, o in zip(rng.uniform(.62, 1.25, 14), rng.integers(0, len(v), 14)))
    talk = band(talk, 140, 1100)
    talk /= np.sqrt((talk ** 2).mean())
    out = talk * .05 * ramp(0, .3) * (1 - .9 * ramp(HITS + .02, HITS + .22) + .75 * ramp(ENTER + .3, JOIN)) * (T < JOIN + .5)
    noise = rng.normal(0, 1, n)
    bump = lambda a, up, down: np.clip((T - a) / up, 0, 1) * np.exp(-np.maximum(T - a - up, 0) / down)

    def ting(at, vol, decay, fs):
        s = T - at
        return (s >= 0) * vol * np.exp(-np.maximum(s, 0) / decay) * sum(np.sin(math.tau * f * s) / (i + 1.3) for i, f in enumerate(fs)) * np.minimum(np.maximum(s, 0) * 900, 1)
    out += ting(.72, .03, .05, (3150, 5230, 7480))
    out += band(noise, 300, 1400) * .22 * bump(HITS - .22, .20, .04)                       # 揮手
    out += band(noise, 60, 260) * .9 * bump(HITS, .004, .05)                                # 撞上去
    for a, w, d in ((0, .20, .16), (.42, .16, .10), (.66, .08, .08), (.86, .05, .06)):
        out += ting(HITS + a, w, d, (980, 1730, 2650, 4100))
    out += band(noise, 500, 5000) * .16 * bump(HITS + .06, .10, .16) + band(noise, 900, 3500) * .10 * bump(HITS + .40, .05, .30)
    go = ramp(ENTER - .1, ENTER + .4) * (T < JOIN)
    out += band(noise, 900, 4200) * .05 * V0 / 1.2 * go * (.65 + .35 * np.cos((T - JOIN) * V0 / R * 2))
    c.sound(f"{OUT}/coin.wav")
    b = read(f"{OUT}/coin.wav")
    i = int(JOIN * sr)
    out[i:] += b[:n - i]
    out *= 1 - ramp(END - .25, END)
    with wave.open(path, "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(sr)
        w.writeframes((np.clip(out, -1, 1) * 32767).astype("<i2").tobytes())


def grade(job):
    from PIL import Image, ImageOps

    import craft
    from ep1_cut import write
    W, H = 720, 1280
    for f in range(N(END))[job[0]::job[1]]:
        t = f / FPS
        im = None
        if t < JOIN + FADE:
            im = ImageOps.mirror(Image.open(f"{OUT}/{f:04d}.png").convert("L")).resize((W, H), Image.LANCZOS)
        if f >= N(JOIN):
            b = Image.open(f"{ROOT}/build/coin2/{f - N(JOIN):04d}.png").convert("L").resize((W, H), Image.LANCZOS)
            im = Image.blend(im, b, sm(t, JOIN, JOIN + FADE)) if im else b
        im = craft.finish(im, t, (W, H))
        for a, d, s in zip(AT, DUR, TXT):
            if a <= t < a + d:
                im = write(im, s.replace("，", "，\n", 1) if len(s) > 14 else s, 45, 1027)
        im.save(f"{OUT}/o/{f:04d}.png")


def cut():
    from multiprocessing import Pool
    os.makedirs(f"{OUT}/o", exist_ok=True)
    with Pool(4) as pool:
        pool.map(grade, [(k, 4) for k in range(4)])
    sound(f"{OUT}/fx.wav")
    ins = sum([["-i", f"{ROOT}/build/rough/s{k:02d}.wav"] for k in K], [])
    chain = "".join(f"[{i + 1}]aresample=48000,adelay={int(a * 1000)}:all=1[a{i}];" for i, a in enumerate(AT))
    chain += "".join(f"[a{i}]" for i in range(len(K))) + f"[{len(K) + 1}]amix=inputs={len(K) + 1}:normalize=0,apad,atrim=0:{END}[a]"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", f"{OUT}/o/%04d.png", *ins, "-i", f"{OUT}/fx.wav", "-filter_complex", chain, "-map", "0:v", "-map", "[a]",
                    "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", f"{ROOT}/renders/ep1_spill.mp4"], check=True)


if __name__ == "__main__":
    if sys.argv[1] == "one":
        import ep1_spill
        ep1_spill.render([int(v) for v in sys.argv[2:]], film=True)
    elif sys.argv[1] == "cut":
        cut()
    else:
        print("frames", N(JOIN + FADE), "end", round(END, 2), "enter", round(ENTER, 2), "join", round(JOIN, 2), [round(a, 2) for a in AT], TXT)
