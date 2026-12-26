"""轉硬幣到拿起的小片段。ep1_coin.py render 起格 迄格 | still | cut（24 格）"""
import math
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D, FPS = f"{ROOT}/build/coin", 24
rows = [l.split("|") for l in open(f"{ROOT}/renders/ep1_timing.md") if re.match(r"\| \d", l)]
want = ["達叔撿起", "一個人停下來", "又一個", "等硬幣倒下", "他拿起硬幣"]
K = [next(i for i, r in enumerate(rows) if r[6].strip().startswith(w)) for w in want]
DUR = [float(rows[k][4]) for k in K]
TXT = [rows[k][6].strip() for k in K]
AT, t = [], .2
for d in DUR[:4]:
    AT.append(t)
    t += d + .5
FALL = AT[3] + DUR[3]                    # 「整桌都安靜了」唸完，硬幣倒下
GLOW = FALL + 1.5                        # 全黑安靜 1.5 秒才發光
OPEN = GLOW + .6                         # 黑色開始退開
LIFT = OPEN + 1.6
AT.append(LIFT + .2)
UP = LIFT + 2.6
END = max(AT[4] + DUR[4], UP + 1.6) + .4
N = lambda s: int(round(s * FPS))


def sm(t, a, b):
    t = min(max((t - a) / (b - a), 0), 1)
    return t * t * (3 - 2 * t)


def render(frames, stills):
    sys.argv = ["x", "11", "0", "1", "27"]
    import bpy
    from mathutils import Matrix, Vector

    import ep1_film as e
    from ep1_film import faces, s3, sb

    TOP, r = s3.TOP, .078
    sb.POSE = 1
    m, x = sb.load()
    cap, lady, youth = s3.cast(m, "cap", "lady", "youth")
    s3.arena(.92)
    F, st = s3.folk, e.Stage()

    def dashu(offer, lean, raised):
        s3.uncle_da(m, .15, .25, offer=offer, lean=lean, turn=24)
        if raised:
            e.raise_wrist(m)
        faces.grip(m, "pinch")
    st.pose(m, 0, lambda: dashu(.25, 14, False)); st.hold(m, LIFT)
    st.pose(m, UP, lambda: dashu(1.0, 3, True)); st.hold(m, END)
    for i, (rig, a) in enumerate(((cap, (-3.05, -1.3, True, .80)), (lady, (-2.75, .95, True, .78)), (youth, (2.3, 1.2, False, .79)))):
        turn = (10, 30, 16)[i]
        P = lambda lean, nod, rig=rig, a=a, turn=turn: (lambda: F(rig, a[0], a[1], a[2], a[3], lean=lean, hand=(1.2, .55), turn=turn, nod=nod))
        st.pose(rig, 0, P(0, -.1)); st.hold(rig, AT[1] + .4 * i); st.pose(rig, AT[1] + 1.2 + .4 * i, P(12, .5)); st.hold(rig, LIFT + .5 + .2 * i)
        st.pose(rig, UP + .5 + .25 * i, P(5, -.15)); st.hold(rig, END)
    s3.xiao_cai(x, 3.3, -1.9, turn=-14, scale=.78)
    sc = bpy.context.scene
    old = set(sc.objects)
    wood = s3.lit("board_wood", (.60, .42, .20), .55, .9, (.25, 3.0, 1), .30)
    c = Vector((0, -2.1, TOP + .012))
    board = sb.mesh("board", [c + Vector((u, v, -.008)) for u, v in ((-1.6, -1.9), (1.6, -1.9), (1.6, 1.9), (-1.6, 1.9))], [(0, 1, 2, 3)], wood)
    nt = wood.node_tree
    em = next(n for n in nt.nodes if n.type == "EMISSION")
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    nt.links.new(em.inputs["Strength"].links[0].from_socket, mul.inputs[0])
    nt.links.new(mul.outputs[0], em.inputs["Strength"])
    coin = s3.coin_solid(c)
    cam = sc.camera
    others = [o for o in sc.objects if o.type == "MESH" and o not in coin]
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1080, 1920, 27
    sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.denoiser = 8, True, "OPENIMAGEDENOISE"
    sc.render.use_persistent_data = True

    def shoot(pos, at, lens, stop, path):
        cam.location = pos
        cam.rotation_euler = (at - pos).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        cam.data.dof.focus_distance = (at - pos).length
        cam.data.dof.aperture_fstop = stop
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)

    def place(p, mat, glow):
        for o in coin:
            if "glow" in o.name:
                o.matrix_world = Matrix.Translation(p) @ Matrix.Scale(glow, 4) @ Matrix.Translation(-c)
                o.hide_render = glow <= 0
            else:
                o.matrix_world = Matrix.Translation(p) @ mat @ Matrix.Translation(-c)
                o.hide_render = False

    def top_cam(u):
        el = math.radians(9 + 80.9 * u)
        dist = 11.0 - 9.1 * u
        at = c + Vector((0, 1.0 * (1 - u), .75 * (1 - u)))
        return at + Vector((0, -math.cos(el), math.sin(el))) * dist, at

    flat = Matrix.Rotation(math.radians(90), 4, "X")
    for f in frames:
        t = f / FPS
        path = f"{D}/{f:04d}.png"
        if os.path.exists(path):
            continue
        st.apply(t)
        if t < FALL:                                        # 轉硬幣：越轉越慢，最後越晃越急、躺平
            for o in others:
                o.hide_render = False
            phi = 2 * math.pi * (4.2 * t - 3.1 * t * t / (2 * FALL))
            wob = sm(t, FALL - 1.5, FALL)
            phi += 2 * math.pi * 3.5 * wob ** 3
            th = math.radians(6 + 84 * wob ** 2.2)
            mat = Matrix.Rotation(phi, 4, "Z") @ Matrix.Rotation(th, 4, "X")
            p = Vector((c.x, c.y, TOP + .012 + r * max(math.cos(th), .12)))
            place(p, mat, .28 + .27 * sm(t, AT[2], FALL - .6))
            u = sm(t, AT[2], FALL - .6)
            mul.inputs[1].default_value = sm(u, .25, .8)
            board.hide_render = u < .25
            pos, at = top_cam(u)
            s3.follow(pos.lerp(Vector((.5, -9, 5)), 1 - u))
            shoot(pos, at, 32 + 18 * u, .4, path)
        else:                                               # 達叔兩指拿起
            for o in others:
                o.hide_render = False
            board.hide_render = True
            tipw = e.tip(m)
            head = e.spot(m)
            mid = tipw.lerp(head, .45)
            place(tipw, flat @ Matrix.Rotation(0, 4, "Y") if False else Matrix.Identity(4), .45)
            A = (tipw + Vector((0, -2.05, 0)), tipw)
            B = (mid + Vector((-.5, -4.3, .1)), mid + Vector((-.15, 0, -.05)))
            C = (mid + Vector((-.3, -8.4, -.2)), mid + Vector((-.35, 0, -.1)))
            k1, k2 = sm(t, OPEN + .5, LIFT + 1.2), sm(t, UP - .6, END - .4)
            pos = A[0].lerp(B[0], k1).lerp(C[0], k2)
            at = A[1].lerp(B[1], k1).lerp(C[1], k2)
            lens = 50 + 2 * k1 - 8 * k2
            s3.follow(e.behind(pos, at))
            shoot(pos, at, lens, .4, path)
    if stills:                                              # 倒下後的俯視：不發光／發光各一張
        for o in others:
            o.hide_render = True
        pos, at = top_cam(1)
        for name, g in (("dark", 0), ("glow", .75)):
            place(Vector((c.x, c.y, TOP + .022)), flat, g)
            shoot(pos, at, 50, .4, f"{D}/{name}.png")


def cut():
    import numpy as np
    from PIL import Image

    import craft
    from ep1_cut import write
    W, H = 540, 960
    L = lambda p: craft.finish(Image.open(p).convert("L"), 1.0, (W, H)).convert("RGB")
    A = lambda im: np.asarray(im, np.float32)
    glow = A(L(f"{D}/glow.png"))
    dark = np.clip(A(L(f"{D}/dark.png")) - 8, 0, 255) * .55
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    os.makedirs(f"{D}/o", exist_ok=True)
    for f in range(N(END)):
        t = f / FPS
        if t < FALL:
            im = A(L(f"{D}/{f:04d}.png"))
        elif t < GLOW:
            im = dark
        elif t < OPEN:
            k = sm(t, GLOW, OPEN - .15)
            im = dark * (1 - k) + glow * k
        else:
            hand = A(L(f"{D}/{f:04d}.png"))
            k = sm(t, OPEN, OPEN + .45)                      # 光從硬幣換到手上的硬幣
            u = sm(t, OPEN + .2, LIFT + .4)                  # 黑色慢慢退開
            rad = 120 + 1100 * u ** 1.6
            m = np.clip((rad - np.hypot(x - W / 2, y - H / 2)) / (90 + 220 * u), 0, 1)[..., None]
            im = glow * (1 - k) + hand * m * k
        im = Image.fromarray(np.clip(im, 0, 255).astype(np.uint8)).convert("RGB")
        for i, (a, d) in enumerate(zip(AT, DUR)):
            if a <= t < a + d:
                s = TXT[i]
                if len(s) > 14:
                    s = s.replace("，", "，\n", 1)
                im = write(im, s, 34, 770)
        im.save(f"{D}/o/{f:04d}.png")
    ins = sum([["-i", f"{ROOT}/build/rough/s{k:02d}.wav"] for k in K], [])
    chain = "".join(f"[{i + 1}]adelay={int(a * 1000)}:all=1[a{i}];" for i, a in enumerate(AT))
    chain += "".join(f"[a{i}]" for i in range(5)) + f"amix=inputs=5:normalize=0,apad,atrim=0:{END}[a]"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", f"{D}/o/%04d.png", *ins, "-filter_complex", chain, "-map", "0:v", "-map", "[a]",
                    "-vf", "scale=720:1280:flags=lanczos", "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
                    "-shortest", "-movflags", "+faststart", f"{ROOT}/renders/ep1_coin.mp4"], check=True)


if __name__ == "__main__":
    os.makedirs(D, exist_ok=True)
    todo = [f for f in range(N(END)) if f < N(FALL) or f / FPS >= OPEN]
    if sys.argv[1] == "render":
        render(todo[int(sys.argv[2]):int(sys.argv[3])], False)
    elif sys.argv[1] == "still":
        render([], True)
    elif sys.argv[1] == "test":
        D = f"{ROOT}/build/coin_t"
        os.makedirs(D, exist_ok=True)
        fs = [N(v) for v in (.3, AT[1] + 1, AT[2] + 1, FALL - 1.6, FALL - .05, OPEN + .2, LIFT, UP - .8, END - .1)]
        render(fs[int(sys.argv[2])::4], sys.argv[2] == "0")
    elif sys.argv[1] == "cut":
        cut()
    else:
        print(len(todo), round(FALL, 2), round(END, 2))
