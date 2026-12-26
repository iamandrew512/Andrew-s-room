"""開場動畫（一鏡到底）：黑暗中硬幣落下 → 握起不見 → 朋友看一眼又轉回去 → 沒人看見 → 拿出第二枚。最後一格接 ep1_spill_film.py 的第 0 格。
ep1_open_film.py one 格… | cut。每秒 24 格；PCT=解析度%，STEP=2＝每秒 12 格，COIN=1 只算硬幣那層（開頭全黑用），OUTT=1 試算另外放。"""
import math
import os
import subprocess
import sys

from ep1_coin import FPS, ROOT, glide, sm

OUT = f"{ROOT}/build/open_f" + ("/t" if os.environ.get("OUTT") else "")
STEP = int(os.environ.get("STEP", 2))
ONLY = bool(os.environ.get("COIN"))
LAND = 1.0                               # 硬幣掉進手心
LIT = (LAND - .12, LAND + .30)           # 酒館亮起來
SHUT = LAND + .85                        # 拳頭握緊
BARE = SHUT + .80                        # 手打開，空的
PAN = BARE + 1.15                        # 鏡頭往朋友那邊移
PEEK = PAN + .45                         # 朋友轉頭看一眼
BACK = PEEK + .85                        # 又轉回去
WIDE = BACK + .55                        # 拉開
L = WIDE + 2.25                          # 接打翻酒杯那段的第 0 秒
LAST = round(L * FPS)
G = 11.0


def path(keys, t, width=.12):
    return [glide([(k, v[i]) for k, v in keys], t, width) for i in range(len(keys[0][1]))]


def run(todo, S):
    import bpy
    from mathutils import Matrix, Vector as V
    x, B, C, faces, s3, e, sc, cam, rot, TOP = S.x, S.B, S.CUP + V((-.75, .10, 0)), S.faces, S.s3, S.e, S.sc, S.cam, S.rot, S.TOP
    s3.gone(S.m)
    S.clear()
    S.cup(S.CUP, 0)
    f = lambda *q: [v for p in q for v in p]
    pair = lambda q: [(q[0], q[1]), (q[2], q[3]), (q[4], q[5])]

    def twist(rig, deg):                                    # 只轉頭
        pb, M = rig.pose.bones["head"], rig.matrix_world
        h = M @ pb.head
        pb.matrix = M.inverted() @ Matrix.Translation(h) @ rot(math.radians(deg), 4, "Z") @ Matrix.Translation(-h) @ M @ pb.matrix
        bpy.context.view_layer.update()

    # ---- 朋友：位置和節拍都跟打翻酒杯那段一樣，往前倒著排，接過去不會跳
    st, dy = e.Stage(), C.y + 1.75
    rest = {r.name: r.pose.bones["head"].matrix_basis.copy() for r in (S.cap, S.lady, S.youth)}

    def pose(rig, a, side, lean, hand, turn, n, look=0):
        rig.pose.bones["head"].matrix_basis = rest[rig.name].copy()      # 頭先歸位，角度才不會越疊越多
        s3.folk(rig, *a, lean=lean, hand=hand, turn=turn)
        S.nod(rig, n, side)
        twist(rig, look)
    who = ((S.cap, (C.x - 1.75, 1.0 + dy, True, .80), 24, 1), (S.lady, (C.x - .55, 2.3 + dy, True, .78), 40, 1), (S.youth, (C.x + 1.35, 1.7 + dy, False, .79), 26, -1))
    for i, (rig, a, turn, side) in enumerate(who):
        away = (0, 45, 0)[i]
        for j in range(12, -2, -1):
            t, k = L - .3 * i - .85 * j, j % 2
            if rig is S.youth and PEEK - .15 < t < BACK + .55:
                continue
            st.pose(rig, t, lambda: pose(rig, a, side, (-4, 3)[k], ((1.25, 1.2), (1.1, .7))[k], turn + away, (-9, 3 if j > 0 else -6)[k]))
    for t, tw, look in ((PEEK - .10, 0, 0), (PEEK + .28, 34, 92), (BACK, 36, 95), (BACK + .42, 0, 0)):
        rig, a, turn, side = who[2]
        st.pose(rig, t, lambda: pose(rig, a, side, 0, (1.15, .9), turn + tw, 6 if look else 0, look))
    st.keys[S.youth.name][1].sort(key=lambda k: k[0])

    # ---- 小菜；最後一秒的數字照打翻酒杯那段的開頭
    FR, SH = f(*S.FRONT), f((-.75, 1.15), (-1.45, 1.40), (-2.0, 1.45))
    dip = [v - (.07 if i % 2 else 0) for i, v in enumerate(FR)]
    left = [(-1, FR), (LAND - .01, FR), (LAND + .10, dip), (LAND + .34, FR), (SHUT + .1, FR), (BARE + .15, FR), (BARE + .65, SH), (WIDE + .75, SH), (WIDE + 1.45, FR), (99, FR)]
    RE, PO = f(*S.REST), f((.55, 1.0), (.35, .30), (.10, .05))
    right = [(-1, RE), (WIDE + .55, RE), (WIDE + .95, PO), (WIDE + 1.12, PO), (L - .60, f((.20, 1.15), (-.55, 1.80), (-.95, 1.85))), (L - .15, f((-.055, 1.212), (-.915, 1.95), (-1.315, 1.86))), (L + .42, f((-.15, 1.25), (-1.05, 1.95), (-1.45, 1.80))), (99, f((-.15, 1.25), (-1.05, 1.95), (-1.45, 1.80)))]
    body = [(-1, (3, -.75, 3.32)), (SHUT, (4, -.75, 3.28)), (BARE + .1, (5, -.75, 3.30)), (BARE + .6, (2, -.75, 3.72)), (BACK + .2, (2, -.75, 3.70)), (WIDE + .35, (3, -.78, 3.45)),
            (WIDE + .85, (8, -.70, 3.02)), (WIDE + 1.2, (7, -.72, 3.10)), (L - .2, (4.5, -.75, 3.32)), (99, (4.6, -.75, 3.32))]

    def man(t):
        lean, hx, hz = path(body, t, .10)
        fist = glide(((-1, .12), (LAND, .12), (LAND + .08, .24), (LAND + .30, .20), (LAND + .42, .20), (SHUT, 1), (BARE - .42, 1), (BARE, 0), (99, 0)), t, .05)
        S.cai(pair(path(left, t, .07)), pair(path(right, t, .09)), lean=lean, head=(hx, hz), lgrip=("open", "fist", fist),
              rgrip=("relax", "pinch", sm(t, WIDE + .85, WIDE + 1.1)), roll=S.UPR)
        faces.mouth(x, .55 * sm(t, BARE + .35, BARE + .7) * (1 - sm(t, WIDE, WIDE + .5)))
        return fist

    def toss(t):
        """拋起來的硬幣：先到最高點再自由落下，落在手心彈一下、躺平。"""
        flat = S.palm() + V((-.03, -.04, .10))
        k = t - LAND
        h = 3.85 * t - .5 * G * t * t + (.5 * G * LAND ** 2 - 3.85 * LAND) if k < 0 else 0
        for a, v in ((0, 1.25), (2 * 1.25 / G, .5)):
            if 0 < k - a < 2 * v / G:
                h = v * (k - a) - .5 * G * (k - a) ** 2
        turn = -58 + (758 * (1 - t / LAND) if k < 0 else 9 * math.exp(-k / .10) * math.sin(k * 40))
        return flat + V((0, 0, max(h, 0))), rot(math.radians(18 * (1 - sm(t, 0, LAND))), 4, "Z") @ rot(math.radians(turn), 4, "X") @ S.face

    def pinched():
        q = sum((x.matrix_world @ B[f"finger{a}_2.R"].tail for a in (2, 3, 4)), V()) / 3
        q.y = min((x.matrix_world @ B[f"finger{a}_{b}.R"].tail).y for a in range(5) for b in range(3)) - .03
        return q

    # ---- 鏡頭
    man(L); h = S.palm()
    man(BARE + 1); hs, hd = S.palm(), V(e.spot(x))
    top = V((C.x + 1.35, 1.7 + dy, 5.75))
    shots = [(-1, h + V((.05, -1.25, .10)), h + V((0, 0, .02)), h, .4), (LAND - .42, h + V((.05, -1.25, .12)), h + V((0, 0, .03)), h, .4), (LAND + .18, h + V((.10, -2.75, .75)), h + V((.05, 0, .22)), h, .4),
             (SHUT, h + V((.12, -2.9, .60)), h + V((.06, 0, .20)), h, .4), (BARE + .05, h + V((.15, -3.2, .55)), h + V((.10, 0, .28)), h, .4),
             (BARE + .70, hs + V((.70, -5.3, .35)), hs + V((.52, 0, .72)), hd, .45), (PAN, hs + V((.62, -5.4, .35)), hs + V((.42, 0, .72)), hd, .45),
             (PEEK + .15, V((C.x + 1.62, -6.3, 5.65)), V((C.x + 1.52, 0, 5.70)), top, .6), (BACK + .30, V((C.x + 1.55, -6.4, 5.65)), V((C.x + 1.42, 0, 5.70)), top, .6),
             (WIDE + .50, V((.10, -11.4, 5.5)), V((.10, 0, 5.80)), hd, 1.0), (WIDE + 1.10, V((.12, -11.3, 5.5)), V((.12, 0, 5.80)), hd, 1.0),
             (L - .30, h + V((.25, -4.32, .55)), h + V((.12, 0, .45)), h, .35), (L + .25, h + V((.25, -4.2, .55)), h + V((.12, 0, .45)), h, .35), (99, h + V((.25, -4.2, .55)), h + V((.12, 0, .45)), h, .35)]
    keys = [(t, (*a, *b, *c, d)) for t, a, b, c, d in shots]

    movers = [x, cam] + [o for o in S.coin if "glow" not in o.name]
    bones = list(B)
    for o in (*movers, *bones):
        o.rotation_mode = "QUATERNION"
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"

    def state(t):
        st.apply(t)
        fist = man(t)
        q = path(keys, t, .15)
        pos, at, foc = V(q[:3]), V(q[3:6]), V(q[6:9])
        if t < SHUT:
            p, A = toss(t)
            S.place(p, A, .34 * (1 - sm(t, SHUT - .40, SHUT - .2)))
            high = max(p.z - S.palm().z - .10, 0)
            up = V((0, 0, high - .24 * math.tanh(high / .24) * sm(t, .50, LAND - .08) if t < LAND else 0))      # 在空中時鏡頭跟著硬幣，快落下才停住等它
            pos, at, foc = pos + up, at + up, p
            show = fist < .62
        else:
            p = pinched()
            S.place(p, S.face, .30 * sm(t, L - .75, L - .35))
            show = t > WIDE + 1.05
            foc = foc.lerp(p, sm(t, L - .7, L - .2))
        for o in S.coin:
            if not show:
                o.hide_render = True
        cam.matrix_world = Matrix.Translation(pos) @ (at - pos).to_track_quat("-Z", "Y").to_matrix().to_4x4()
        for r, a in ((S.cap, .5), (S.lady, .55), (S.youth, .5)):
            quiet = 1 - sm(t, PEEK, PEEK + .15) * (1 - sm(t, BACK + .2, BACK + .4)) if r is S.youth else 1
            faces.mouth(r, abs(math.sin((t - L) * 9 + len(r.name))) * a * quiet)
        bpy.context.view_layer.update()
        return pos, at, foc, q[9]

    os.makedirs(f"{OUT}/c", exist_ok=True)
    sc.cycles.samples = 12
    for f_ in todo:
        path_ = f"{OUT}/{'c/' if ONLY else ''}{f_:04d}.png"
        if os.path.exists(path_):
            continue
        t = f_ / FPS
        for o in movers:
            o.animation_data_clear()
        sc.render.use_motion_blur = False
        snaps = []
        for dt in (-.34 / FPS, .34 / FPS):
            pos, at, foc, stop = state(t + dt)
            snaps.append([o.matrix_world.decompose() for o in movers] + [b.matrix_basis.decompose() for b in bones])
        for i, o in enumerate((*movers, *bones)):
            for fr, sn in zip((0, 2), snaps):
                l, q, s_ = sn[i]
                if fr:
                    q.make_compatible(snaps[0][i][1])
                o.location, o.rotation_quaternion, o.scale = l, q, s_
                for ch in ("location", "rotation_quaternion", "scale"):
                    o.keyframe_insert(ch, frame=fr)
        cam.data.lens = 50 - 12 * sm(t, WIDE - .1, WIDE + .5) * (1 - sm(t, WIDE + 1.1, L - .3))
        cam.data.dof.focus_distance = (foc - pos).length
        cam.data.dof.aperture_fstop = stop
        s3.follow(e.behind(pos, at))
        hid = [o for o in sc.objects if o.type not in ("CAMERA", "LIGHT") and o not in S.coin and not o.hide_render] if ONLY else []
        for o in hid:
            o.hide_render = True
        sc.render.use_motion_blur, sc.render.motion_blur_shutter = True, 2.0
        sc.frame_set(1)
        sc.render.filepath = path_
        bpy.ops.render.render(write_still=True)
        for o in hid:
            o.hide_render = False


def picture(n):
    import numpy as np
    from PIL import Image, ImageOps

    import craft
    A = lambda p: np.asarray(Image.open(p).convert("L").resize((720, 1280), Image.LANCZOS), np.float32)
    t, im = n / FPS, None
    k = sm(t, *LIT)
    if k < 1:                                               # 開頭只有硬幣亮著，落進手心酒館才亮
        im = A(f"{OUT}/c/{n:04d}.png")
        if k > 0:
            im = im + np.maximum(A(f"{OUT}/{n:04d}.png") - im, 0) * k
    else:
        im = A(f"{OUT}/{n:04d}.png")
    return craft.finish(ImageOps.mirror(Image.fromarray(np.clip(im, 0, 255).astype(np.uint8))), t, (720, 1280))


def grade(n):
    picture(n).save(f"{OUT}/o/{n // STEP:04d}.png")


def cut():
    """預覽多留 0.4 秒看得出他又拿起硬幣；整集組合時只取到 LAST。"""
    import shutil
    from multiprocessing import Pool
    shutil.rmtree(f"{OUT}/o", ignore_errors=True)
    os.makedirs(f"{OUT}/o")
    with Pool(4) as pool:
        pool.map(grade, range(0, LAST + 10, STEP))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS // STEP), "-i", f"{OUT}/o/%04d.png", "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart", f"{ROOT}/renders/ep1_open.mp4"], check=True)


if __name__ == "__main__":
    if sys.argv[1] == "one":
        import ep1_spill
        ep1_spill.render([int(v) for v in sys.argv[2:]], run)
    elif sys.argv[1] == "cut":
        cut()
    else:
        print("last", LAST, "sec", round(L, 2), {k: round(v * FPS) for k, v in dict(LAND=LAND, SHUT=SHUT, BARE=BARE, PAN=PAN, PEEK=PEEK, BACK=BACK, WIDE=WIDE).items()}, "coin layer until", math.ceil(LIT[1] * FPS))
