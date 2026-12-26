"""硬幣特寫一鏡到底：滾 → 一指按住 → 轉 → 俯視 → 倒下全黑 → 發光 → 達叔拿起。
ep1_coin.py info | render 第幾份 共幾份 | test 第幾份 共幾份 | cut（24 格）
硬幣從頭到轉場都是同一個距離、同一顆鏡頭，所以大小不變；倒下是月亮面，拿起來也是月亮面、同方向。"""
import math
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D, FPS = f"{ROOT}/build/coin2", 24
rows = [l.split("|") for l in open(f"{ROOT}/renders/ep1_timing.md") if re.match(r"\| \d", l)]
K = [next(i for i, r in enumerate(rows) if r[6].strip().startswith(w)) for w in ("達叔撿起", "一個人停下來", "又一個", "等硬幣倒下", "他拿起硬幣")]
DUR = [float(rows[k][4]) for k in K]
TXT = [rows[k][6].strip() for k in K]
STOP = 2.0                               # 手指按住硬幣
AT = [1.4]
for d in DUR[:3]:
    AT.append(AT[-1] + d + .5)
FLICK = AT[0] + 2.1                      # 「在桌上輕輕一轉」
FALL = AT[3] + DUR[3]                    # 倒下，立刻全黑
GLOW = FALL + 1.5                        # 安靜 1.5 秒才發光
TOUCH = GLOW + 1.3                       # 手指捏住
UP = TOUCH + 3.0
AT.append(TOUCH + .1)
END = UP + 1.3
DIST, LENS, R = 2.4, 50, .078
TURNS = 5                                # 滾五圈整，停下時圖案剛好是正的
N = lambda s: int(round(s * FPS))


def sm(t, a, b):
    t = min(max((t - a) / (b - a), 0), 1)
    return t * t * (3 - 2 * t)


def roll(t):
    """滾了幾成（0–1）：等速滾，快到手指下才慢下來。"""
    u = min(max(t / STOP, 0), 1)
    return u * 1.25 if u < .6 else 1 - (1 - u) ** 2 * (.25 / .16)


def spin(t):
    """轉的角度（圈）：起手快、慢慢變慢，倒下前晃得急，最後停在整數圈。"""
    s = min(max(t - FLICK, 0), FALL - FLICK)
    L = FALL - FLICK
    w = sm(t, FALL - 1.3, FALL)
    f = lambda s, w: 3.1 * s - .95 * s * s / L + 2.5 * w ** 3
    back = .16 * sm(t, FLICK - .6, FLICK - .15) * (1 - sm(t, FLICK - .1, FLICK + .08))   # 蓄力：先被手指往回帶一點
    return f(s, w) * round(f(L, 1)) / f(L, 1) - back


def twist(t):
    """手繞著指尖轉幾度：往回蓄力 → 快速一撥 → 慢慢回正。"""
    return -30 * sm(t, FLICK - .6, FLICK - .15) + 72 * sm(t, FLICK - .1, FLICK + .1) - 42 * sm(t, FLICK + .3, FLICK + .9)


def render(frames, out):
    sys.argv = ["x", "11", "0", "1", "27"]
    import bpy
    from mathutils import Matrix, Vector

    import ep1_film as e
    from ep1_film import faces, s3, sb

    TOP = s3.TOP
    faces.GRIP["point"] = ((86, 98, 64), (84, 98, 64), (82, 96, 62), (50, -10, -6), (26, 32, 0))      # 3 號是食指、4 號拇指
    faces.GRIP["flick"] = (*faces.GRIP["point"][:3], (18, -14, -12), faces.GRIP["point"][4])
    faces.GRIP["load"] = (*faces.GRIP["point"][:3], (66, 4, 6), faces.GRIP["point"][4])
    sb.POSE = 1
    m, x = sb.load()
    cap, lady, youth = s3.cast(m, "cap", "lady", "youth")
    s3.arena(.92)
    sc, st, st2 = bpy.context.scene, e.Stage(), e.Stage()
    G = lambda o: o.matrix_world
    rot = Matrix.Rotation

    # ---- 觀眾：前段一個個停下、轉過來；後段跟著硬幣抬頭
    for i, (rig, a) in enumerate(((cap, (-1.75, .75, True, .80)), (lady, (-.75, 1.75, True, .78)), (youth, (1.9, 1.9, False, .79)))):
        P = lambda lean, nod, turn, rig=rig, a=a: (lambda: s3.folk(rig, *a, lean=lean, hand=(1.2, .55), turn=turn, nod=nod))
        s = (AT[1] - .2, AT[2] - .3, AT[2] + .3)[i]
        st.pose(rig, 0, P(-5, -.2, -20)); st.hold(rig, s); st.pose(rig, s + .7, P(11, .45, 20)); st.hold(rig, FALL)
    spots = ((cap, (-3.0, -1.0, True, .80)), (lady, (-2.75, .95, True, .78)), (youth, (2.3, 1.4, False, .79)))
    for i, (rig, a) in enumerate(spots):
        P = lambda lean, nod, rig=rig, a=a, i=i: (lambda: s3.folk(rig, *a, lean=lean, hand=(1.2, .55), turn=(10, 30, 16)[i], nod=nod))
        st2.pose(rig, 0, P(14, .6)); st2.hold(rig, TOUCH + .5 + .2 * i); st2.pose(rig, UP + .1 + .2 * i, P(5, -.2)); st2.hold(rig, END)

    flat_hand = m.pose.bones["hand.L"].matrix_basis.copy()

    def press(t=0):                                         # 手從上面伸下來，食指朝下
        at = s3.put(m, .15, .25, 3.65, .84, 10)
        sb.arm(m, "L", at(-1.3, 2.0), at(-2.6, 1.6), at(-3.2, 1.4), .25)
        pb = m.pose.bones["hand.L"]                          # 前臂翻過來：手背朝上
        pb.matrix = pb.matrix @ rot(math.pi, 4, "Y")
        bpy.context.view_layer.update()
        sb.arm(m, "R", at(.7, 1.0), at(-.25, .4), at(-.6, .4), .25)
        s3.spin(m, 24)
        faces.grip(m, "point")

    def lift(offer, lean, up):
        m.pose.bones["hand.L"].matrix_basis = flat_hand.copy()
        s3.uncle_da(m, .15, .25, offer=offer, lean=lean, turn=24)
        if up:
            e.raise_wrist(m)
        faces.grip(m, "pinch")
    st.pose(m, 0, press); st.hold(m, FALL)
    st2.pose(m, 0, lambda: lift(.45, 13, True)); st2.hold(m, TOUCH + .15); st2.pose(m, UP, lambda: lift(1.0, 4, True)); st2.hold(m, END)
    st2.apply(0)
    p0 = e.tip(m).copy()                                    # 捏住硬幣的位置
    s3.xiao_cai(x, 3.3, -1.9, turn=-14, scale=.78)

    c = Vector((0, -2.1, TOP + .004))
    wood = s3.lit("board_wood", (.60, .42, .20), .55, .9, (.25, 3.0, 1), .30)
    board = sb.mesh("board", [Vector((u, v, TOP + .004)) for u, v in ((-3.08, -3.55), (3.08, -3.55), (3.08, -.62), (-3.08, -.62))], [(0, 1, 2, 3)], wood)
    coin = s3.coin_solid(c)

    # ---- 所有會亮的東西（硬幣除外）都接上總開關，黑畫面靠它慢慢亮回來
    dim = []
    for mat in bpy.data.materials:
        if not mat.use_nodes or mat.name.startswith(("coin_", "glow_")):
            continue
        nt = mat.node_tree
        for em in [n for n in nt.nodes if n.type == "EMISSION"]:
            q = em.inputs["Strength"]
            mul = nt.nodes.new("ShaderNodeMath")
            mul.operation = "MULTIPLY"
            if q.links:
                nt.links.new(q.links[0].from_socket, mul.inputs[0])
            else:
                mul.inputs[0].default_value = q.default_value
            nt.links.new(mul.outputs[0], q)
            dim.append((mat.name, mul.inputs[1]))
    lamps = [o for o in sc.objects if o.type == "MESH" and o not in coin and any(s.material and s.material.name.startswith("glow_") for s in o.material_slots)]
    drift = [o for o in sc.objects if o.name.startswith("drift")]

    def level(v, table):
        for n, q in dim:
            q.default_value = table if n == "board_wood" else v
        for o in lamps + drift:
            o.hide_render = v < .999 or o in drift and v < 1

    cam = sc.camera
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1080, 1920, int(os.environ.get("PCT", 27))
    sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.denoiser = 8, True, "OPENIMAGEDENOISE"
    sc.render.use_persistent_data = True

    def shoot(pos, at, path):
        cam.location = pos
        cam.rotation_euler = (at - pos).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = LENS
        cam.data.dof.focus_distance = (at - pos).length
        cam.data.dof.aperture_fstop = .4
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)

    def place(p, mat, glow):
        for o in coin:
            if "glow" in o.name:
                o.matrix_world = Matrix.Translation(p) @ Matrix.Scale(max(glow, .01), 4) @ Matrix.Translation(-c)
                o.hide_render = glow <= 0
            else:
                o.matrix_world = Matrix.Translation(p) @ mat @ Matrix.Translation(-c)

    def shift(v):
        m.matrix_world = Matrix.Translation(v) @ m.matrix_world
        bpy.context.view_layer.update()

    for f in frames:
        t = f / FPS
        path = f"{out}/{f:04d}.png"
        if os.path.exists(path):
            continue
        if t < FALL + 1 / FPS:                              # ---- 桌上
            fell = t >= FALL
            t = min(t, FALL)
            st.apply(t)
            if t < FLICK - .1:                              # 蓄力時食指彎、撥出去時彈直
                faces.grip(m, "point", other="load", mix=sm(t, FLICK - .6, FLICK - .15))
            else:
                faces.grip(m, "load", other="flick", mix=sm(t, FLICK - .1, FLICK + .1))
            for q in ("finger4_1.L", "finger4_2.L"):          # 拇指收在拳頭上（朝鏡頭彎，看起來較短）
                m.pose.bones[q].matrix_basis = m.pose.bones[q].matrix_basis @ Matrix.Scale(.62, 4)
            k = roll(t)
            X = -(1 - k) * TURNS * math.tau * R
            wob = sm(t, FALL - 1.3, FALL)
            th = math.radians(90) * wob ** 2.2
            if t < FLICK - .6:
                mat = rot(TURNS * math.tau * k, 4, "Y")
            else:
                mat = rot(math.tau * spin(t), 4, "Z") @ rot(th, 4, "X")
            p = Vector((c.x + X, c.y, TOP + .006 + R * max(math.cos(th), .12)))
            place(p, mat, 0 if fell else .4)
            # 食指：伸進來按住，再撥開
            a, pop, b = sm(t, STOP - .75, STOP), sm(t, FLICK - .03, FLICK + .14), sm(t, FLICK + .35, FLICK + 1.05)
            push = -.008 * sm(t, STOP, STOP + .12) * (1 - pop)
            goal = Vector((c.x, c.y, TOP + .006 + 2 * R + .012 + push)) + Vector((.55, .1, .75)) * (1 - a) + Vector((.10, -.05, .17)) * pop + Vector((.85, .1, .5)) * b
            pb, W = m.pose.bones["hand.L"], G(m)               # 主要靠手腕撥，身體只帶一點點
            hub = W @ pb.head
            pb.matrix = W.inverted() @ Matrix.Translation(hub) @ rot(math.radians(.85 * twist(t)), 4, "Z") @ Matrix.Translation(-hub) @ W @ pb.matrix
            m.matrix_world = Matrix.Translation(hub) @ rot(math.radians(.1 * twist(t)), 4, "Z") @ Matrix.Translation(-hub) @ W
            bpy.context.view_layer.update()
            shift(goal - G(m) @ m.pose.bones["finger3_2.L"].tail)
            u = sm(t, FLICK + .5, FALL - 1.0)
            pan = .19 * sm(t, STOP - .7, STOP) * (1 - sm(t, FLICK + .4, FLICK + 1.3))       # 按住時往右帶一點，整隻手入鏡
            at = p + Vector((pan, 0, .17 * (1 - u)))
            el = math.radians(7 + 82.95 * u - 5 * pan / .19)        # 按住時鏡頭低一點，拳頭才會落在亮的背景上
            pos = at + Vector((0, -math.cos(el), math.sin(el))) * DIST
            level(0 if fell else 1, 0 if fell else .10 + .9 * sm(u, .05, .75))
            m.hide_render = False
            s3.follow(pos.lerp(Vector((.2, -9, 5)), .9))
        else:                                               # ---- 手上
            st2.apply(t)
            faces.grip(m, "relax", other="pinch", mix=sm(t, TOUCH - .45, TOUCH))
            into = sm(t, GLOW + .25, TOUCH)
            shift(Vector((.62, .05, -.62)) * (1 - into))
            if t < TOUCH:
                p = p0
            else:
                p = e.tip(m)
            place(p, rot(math.pi, 4, "X"), .4 + .3 * sm(t, GLOW, GLOW + .8) * (1 - sm(t, TOUCH + .6, UP)))
            level(sm(t, TOUCH - .1, TOUCH + 2.0) ** 1.5, 0)
            board.hide_render = True
            back = sm(t, TOUCH + 1.5, END - .1)
            rise = p - p0
            at = p0 + rise * (.55 + .45 * back) + Vector((.42, 0, -.12)) * back
            dist = DIST + 3.1 * back
            pos = at + Vector((-.25 * back, -dist, .05 * back))
            s3.follow(e.behind(pos, at))
        shoot(pos, at, path)


def sound(path):
    """酒館人聲（旁白倒放疊成的雜聲）、滾動、轉動、倒下；轉起來後背景聲慢慢收掉，倒下後全靜。"""
    import wave

    import numpy as np
    sr, n = 48000, int(END * 48000)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", f"{ROOT}/renders/voice/旁白_原版.wav", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    v = np.frombuffer(raw, np.float32)[::-1]
    rng, T = np.random.default_rng(3), np.arange(n) / sr

    def band(s, lo, hi):
        F, q = np.fft.rfft(s), np.fft.rfftfreq(len(s), 1 / sr)
        return np.fft.irfft(F / (1 + (lo / np.maximum(q, 1)) ** 4) / (1 + (q / hi) ** 4), len(s))
    ramp = lambda a, b: np.clip((T - a) / (b - a), 0, 1)
    talk = sum(np.interp((np.arange(n) * k + o) % len(v), np.arange(len(v)), v) for k, o in zip(rng.uniform(.62, 1.25, 14), rng.integers(0, len(v), 14)))
    talk = band(talk, 140, 1100)
    talk /= np.sqrt((talk ** 2).mean())
    out = talk * .045 * np.minimum(ramp(0, .3), 1 - ramp(FLICK, FALL - .9)) ** 1.5
    k = np.array([roll(s) for s in np.arange(0, STOP + .02, .01)])
    speed = np.interp(T, np.arange(0, STOP + .01, .01)[:len(k) - 1], np.diff(k) / .01, right=0) * STOP
    ang = np.interp(T, np.arange(0, STOP + .02, .01)[:len(k)], k) * TURNS * math.tau
    noise = rng.normal(0, 1, n)
    out += band(noise, 900, 4200) * .05 * speed * (.65 + .35 * np.cos(ang * 2)) * (T < STOP)

    def ting(at, vol, decay, fs=(3150, 5230, 7480)):
        s = T - at
        on = s >= 0
        return on * vol * np.exp(-np.maximum(s, 0) / decay) * sum(np.sin(math.tau * f * s) / (i + 1.3) for i, f in enumerate(fs)) * np.minimum(np.maximum(s, 0) * 900, 1)
    out += ting(STOP, .05, .03, (900, 1900, 3100)) + ting(FLICK, .05, .12)
    ts = np.arange(FLICK, FALL, 1 / 200)
    turns = np.interp(T, ts, [spin(s) for s in ts])
    env = np.minimum(ramp(FLICK, FLICK + .15), 1 - ramp(FALL - .02, FALL)) * (T < FALL)
    out += band(rng.normal(0, 1, n), 2400, 6500) * .035 * env * (.45 + .55 * np.abs(np.cos(math.tau * turns)))
    s = FALL - 1.15                                          # 快倒時敲桌面越來越密
    gap = .17
    while s < FALL - .03:
        out += ting(s, .03 + .03 * (s - FALL + 1.15), .05)
        s += gap
        gap = max(gap * .84, .028)
    out += ting(FALL - .02, .11, .05)
    out *= np.where(T > FALL + .12, 0, 1)
    glow = sum(np.sin(math.tau * f * T) * a for f, a in ((196, .5), (294, .35), (392, .3), (588, .12)))
    out += glow * .018 * ramp(GLOW, GLOW + 1.4) * (1 - ramp(END - 1, END))
    with wave.open(path, "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(sr)
        w.writeframes((np.clip(out, -1, 1) * 32767).astype("<i2").tobytes())


def frame(f, A, dark):
    import numpy as np
    t = f / FPS
    if t < FALL:
        return A(f)
    if t < GLOW:
        return dark
    k = sm(t, GLOW, GLOW + .9)
    return np.asarray(dark * (1 - k) + A(f) * k)


def cut():
    import numpy as np
    from PIL import Image

    import craft
    from ep1_cut import write
    W, H = 720, 1280
    A = lambda f: np.asarray(craft.finish(Image.open(f"{D}/{f:04d}.png").convert("L"), 1.0, (W, H)), np.float32)
    dark = np.clip(A(math.ceil(FALL * FPS)) - 8, 0, 255) * .5
    os.makedirs(f"{D}/o", exist_ok=True)
    for f in range(N(END)):
        t = f / FPS
        im = Image.fromarray(np.clip(frame(f, A, dark), 0, 255).astype(np.uint8))
        for a, d, s in zip(AT, DUR, TXT):
            if a <= t < a + d:
                im = write(im, s.replace("，", "，\n", 1) if len(s) > 14 else s, 45, 1027)
        im.save(f"{D}/o/{f:04d}.png")
    sound(f"{D}/fx.wav")
    ins = sum([["-i", f"{ROOT}/build/rough/s{k:02d}.wav"] for k in K], [])
    chain = "".join(f"[{i + 1}]aresample=48000,adelay={int(a * 1000)}:all=1[a{i}];" for i, a in enumerate(AT))
    chain += "".join(f"[a{i}]" for i in range(5)) + f"[6]amix=inputs=6:normalize=0,apad,atrim=0:{END}[a]"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", f"{D}/o/%04d.png", *ins, "-i", f"{D}/fx.wav", "-filter_complex", chain, "-map", "0:v", "-map", "[a]",
                    "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", f"{ROOT}/renders/ep1_coin.mp4"], check=True)


if __name__ == "__main__":
    last = math.ceil(FALL * FPS)                             # 第一格「倒下後」：不發光的硬幣
    todo = [f for f in range(N(END)) if f <= last or f / FPS >= GLOW]
    if sys.argv[1] == "render":
        os.makedirs(D, exist_ok=True)
        render(todo[int(sys.argv[2])::int(sys.argv[3])], D)
    elif sys.argv[1] == "test":
        T = f"{ROOT}/build/coin2_t"
        os.makedirs(T, exist_ok=True)
        fs = [N(v) for v in (.5, 1.6, STOP + .5, FLICK + .25, AT[1] + .5, AT[2] + .3, FALL - .8, FALL - .08)] + [last] + [N(v) for v in (GLOW + .1, GLOW + .8, TOUCH + .1, TOUCH + 1, TOUCH + 1.8, UP - .4, END - .1)]
        render(fs[int(sys.argv[2])::int(sys.argv[3])], T)
    elif sys.argv[1] == "one":                                # 只算指定的格
        render([int(v) for v in sys.argv[3:]], f"{ROOT}/build/{sys.argv[2]}")
    elif sys.argv[1] == "cut":
        cut()
    else:
        print(len(todo), [round(v, 2) for v in (*AT, FLICK, FALL, GLOW, TOUCH, UP, END)], last, N(FALL))
