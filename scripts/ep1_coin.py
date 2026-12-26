"""硬幣特寫一鏡到底：滾 → 一指按住 → 轉 → 俯視 → 倒下全黑 → 發光 → 達叔拿起。
ep1_coin.py info | render 第幾份 共幾份（COIN=1 只算硬幣層）| one 資料夾 格… | cut（24 格）
硬幣從頭到轉場都是同一個距離、同一顆鏡頭，所以大小不變；倒下是月亮面，拿起來也是月亮面、同方向。"""
import math
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D, FPS = f"{ROOT}/build/coin2", 24
rows = [l.split("|") for l in open(f"{ROOT}/renders/ep1_timing.md") if re.match(r"\| \d", l)]
K = [next(i for i, r in enumerate(rows) if r[6].strip().startswith(w)) for w in ("達叔撿起", "一個人停下來", "又一個", "等硬幣倒下", "他拿起硬幣", "他慢慢打開手", "硬幣，竟然", "全場的人")]
DUR = [float(rows[k][4]) for k in K]
TXT = [rows[k][6].strip() for k in K]
R, TURNS = .078, 5                       # 硬幣半徑；滾五圈整，停下時圖案剛好是正的
V0, V1, BRAKE = 1.45, .95, .12           # 滾動：起速、滾到指尖下的速度（等減速）、被手指按停要幾秒
HIT = (TURNS * math.tau * R - V1 * BRAKE / 2) / ((V0 + V1) / 2)      # 碰到手指
STOP = HIT + BRAKE
AT = [.3]
for d in DUR[:3]:
    AT.append(AT[-1] + d + .5)
FLICK = STOP + .16                       # 停住，馬上撥（「輕輕一轉」）
PUSH = .10                               # 手指帶著硬幣加速的時間
FALL = AT[3] + DUR[3]                    # 倒下，立刻全黑
GLOW = FALL + 1.5                        # 安靜 1.5 秒才發光
RISE = GLOW + .7                         # 發光時硬幣已經在達叔手上；從腰慢慢往上拿
UP = GLOW + 4.0                          # 舉到脖子
AT.append(GLOW + 2.5)                    # 他拿起硬幣，握在手裡。
CLOSE = UP + .35
SHUT = CLOSE + .7
AT.append(SHUT + .75)                    # 他慢慢打開手。
OPEN = SHUT + 1.35
BARE = OPEN + 2.1                        # 手完全張開
AT.append(BARE - .15)                    # 硬幣，竟然不見了！
AT.append(AT[6] + DUR[6] + .5)           # 全場的人都驚呆了。
GASP = AT[6] + .85
END = AT[7] + DUR[7] + .9
LANTERN = bool(os.environ.get("LANTERN"))   # LANTERN=1：左邊的窗戶換成跟提燈的面一樣（算 build/coin3）
AWAY = END - .45                          # 全場驚呆之後：鏡頭往左移到小菜（+1.9 到、停住看他沮喪）→ 從他肩上越過 → 停在窗戶
SAD, OVER, LAST = AWAY + 1.9, AWAY + 4.3, AWAY + 6.5
STOPPED = LAST + .45                      # 停穩＝接夜路第 0 格
DIST, LENS = 2.4, 50
AZ = -32                                 # 俯視時鏡頭繞到的角度
N = lambda s: int(round(s * FPS))


def sm(t, a, b):
    t = min(max((t - a) / (b - a), 0), 1)
    return t * t * (3 - 2 * t)


def roll(t):
    """滾了幾成（0–1）：桌面摩擦等減速，碰到手指後很快煞停。速度全程連續。"""
    full = TURNS * math.tau * R
    a = min(t, HIT)
    x = V0 * a - (V0 - V1) * a * a / (2 * HIT)
    b = min(max(t - HIT, 0), BRAKE)
    return (x + V1 * b - V1 * b * b / (2 * BRAKE)) / full


def far(t):
    """硬幣離手指還有多遠（負的，左邊）；t<0 是前一段從酒杯那邊滾過來。"""
    full = TURNS * math.tau * R
    return -(1 - roll(t)) * full if t > 0 else -full + V0 * t


def lane(t):
    """桌面鏡頭：從側面跟著硬幣滾（接小菜打翻酒杯那段）→ 按住 → 環繞升到正上方。"""
    top = FALL - .7
    w = [math.exp(-.5 * (q / 2.5) ** 2) for q in range(-6, 7)]
    cx = sum(far(t + q / 10) * k for q, k in zip(range(-6, 7), w)) / sum(w)
    az = glide(((-9, 0), (.2, 0), (HIT, 9), (FLICK + .6, -4), (top, AZ), (99, AZ)), t)
    el = glide(((-9, 5), (0, 5), (HIT, 3.5), (FLICK + .2, 6), (top, 89.95), (99, 89.95)), t)
    dist = glide(((-9, 2.35), (0, 2.35), (HIT, 2.15), (FLICK + .5, 2.0), (top, DIST), (99, DIST)), t)
    side = glide(((-9, .12), (0, .12), (HIT - .4, .16), (FLICK + .2, .17), (FLICK + 1.2, 0), (99, 0)), t)
    rise = glide(((-9, .20), (0, .20), (HIT, .16), (FLICK + .4, .14), (top, 0), (99, 0)), t)
    return az, el, dist, side, rise, cx


def spin(t):
    """轉了幾圈：手指推的瞬間加速，放手後摩擦慢慢減速，快倒時晃得越來越急；停在鏡頭看是正的角度。"""
    w0, L = 4.4, FALL - FLICK

    def f(s):
        push = w0 * min(s, PUSH) ** 2 / (2 * PUSH)
        u, F = min(max((s - PUSH) / (L - PUSH), 0), 1), L - PUSH
        return push + w0 * F / 2.2 * (1 - (1 - u) ** 2.2)
    goal = round(f(L)) - .5 + AZ / 360                        # 滾的時候月亮面朝鏡頭（星星八角對稱，滾起來像沒在轉）
    return .5 + f(min(max(t - FLICK, 0), L)) * goal / f(L)


def rattle(t):
    """快倒時的歪著打轉：回傳（歪著繞了幾圈、離桌面還有幾度）。越繞越快、越躺越平，最後一下停。"""
    x = min(max((t - FALL + 1.3) / 1.3, 0), 1)
    return 4.5 * x ** 2.5, 86.5 * (1 - x) ** .6


def clinks():
    """快倒時硬幣敲桌面的時間點，越來越密。"""
    s, gap, out = FALL - 1.3, .2, []
    while s < FALL - .04:
        out.append(s)
        s, gap = s + gap, max(gap * .86, .045)
    return out


def glide(keys, t, width=.30):
    """把幾個關鍵值連成一條平滑曲線（高斯平均），速度不會突然變。"""
    total = val = 0
    for i in range(-12, 13):
        u, w = t + i / 12 * 2.2 * width, math.exp(-.5 * (i / 12 * 2.2) ** 2)
        k = next((n for n, q in enumerate(keys) if q[0] >= u), len(keys))
        if k in (0, len(keys)):
            v = keys[0 if k == 0 else -1][1]
        else:
            (a, x), (b, y) = keys[k - 1], keys[k]
            v = x + (y - x) * (u - a) / (b - a)
        total, val = total + w, val + w * v
    return val / total


def render(frames, out):
    sys.argv = ["x", "11", "0", "1", "27"]
    import bpy
    from mathutils import Matrix, Vector

    import craft
    import ep1_film as e
    from ep1_film import faces, s3, sb

    TOP = s3.TOP
    faces.GRIP["point"] = ((86, 98, 64), (84, 98, 64), (82, 96, 62), (50, -10, -6), (26, 32, 0))      # 3 號是食指、4 號拇指
    sb.POSE = 1
    m, x = sb.load()
    cap, lady, youth = s3.cast(m, "cap", "lady", "youth")
    rot = Matrix.Rotation
    if LANTERN:                                             # 拿掉擋在那扇窗前面的吊燈
        s3.arena(.92, ((238, .8),), ((5.4, 2.6, 9.3), (6.0, -7.0, 8.7), (-5.6, -6.8, 9.2)))
    else:
        s3.arena(.92)
    # 左邊那扇窗就是提燈的一個面：一片梯形玻璃加一圈框，大小照夜路第 0 格量的，放大 5 倍貼在牆上。
    # 鏡頭停在 5 倍距離時，畫面跟夜路第 0 格（鏡頭離燈 1 個單位）完全一樣，直接接過去。
    K, away = 5.0, Vector((math.cos(math.radians(112)), math.sin(math.radians(112)), 0))
    MO, right = e.wall(112, 12.70, 6.9), Vector((away.y, -away.x, 0))
    pane = None
    if LANTERN:
        stone, glass = craft.sheer(.55, "tracery"), sb.emis("coin_window", (1.0, .88, .52))      # coin_ 開頭：不接總開關，亮度自己管
        pane = next(n for n in glass.node_tree.nodes if n.type == "EMISSION").inputs["Strength"]

        def flat(pts, mat, lift):                               # pts：停下來那格的畫面位置（離中心幾度的正切值）
            for back in (0, .015) if mat is stone else (0,):      # 半透明的疊兩層，才跟石框的圓線一樣深
                sb.mesh("window", [MO - away * K + (away + right * u + Vector((0, 0, v))) * (K - lift + back) for u, v in pts], [(0, 1, 2, 3)], mat)
        flat(((-.156, .334), (.156, .334), (.1155, -.318), (-.1155, -.318)), stone, 0)      # 細框，跟石框同一個色調，不要跳出來
        flat(((-.137, .3156), (.137, .3156), (.0985, -.299), (-.0985, -.299)), glass, .04)
        # 周圍的簡單裝飾：尖拱石框（雙線）、小圓花、窗台。都是平貼牆面的線，鏡頭停下來時剛好在畫面外
        P = lambda u, v: MO - away * K + (away + right * u + Vector((0, 0, v))) * (K + .06)
        line = lambda pts, w: s3.limb([P(u, v) for u, v in pts], [w] * len(pts), stone)

        def gothic(w, z0, z1, h):
            """尖拱：兩段弧在上面交會。"""
            up = [(w * (1 - math.sin(math.pi / 2 * k / 14) ** 1.7), z1 + h * math.sin(math.pi / 2 * k / 14) ** .9) for k in range(15)]
            return [(w, z0)] + up + [(-u, v) for u, v in up[::-1][1:]] + [(-w, z0)]
        line(gothic(.232, -.43, .36, .36), .045)
        line(gothic(.268, -.43, .37, .42), .02)
        ring = lambda cx, cz, r: [(cx + r * math.cos(math.tau * k / 24), cz + r * math.sin(math.tau * k / 24)) for k in range(25)]
        line(ring(0, .485, .072), .028)
        for k in range(4):
            line(ring(.031 * math.cos(math.tau * k / 4), .485 + .031 * math.sin(math.tau * k / 4), .031), .016)
        flat(((-.31, -.43), (.31, -.43), (.31, -.455), (-.31, -.455)), stone, 0)
        flat(((-.285, -.455), (.285, -.455), (.268, -.476), (-.268, -.476)), stone, 0)
    wink = [.4]
    sc, st, st2 = bpy.context.scene, e.Stage(), e.Stage()
    G = lambda o: o.matrix_world
    rot = Matrix.Rotation

    # ---- 觀眾：前段一個個停下、轉過來；後段跟著硬幣抬頭
    for i, (rig, a) in enumerate(((cap, (-1.75, .75, True, .80)), (lady, (-.75, 1.75, True, .78)), (youth, (1.9, 1.9, False, .79)))):
        P = lambda lean, nod, turn, rig=rig, a=a: (lambda: s3.folk(rig, *a, lean=lean, hand=(1.2, .55), turn=turn, nod=nod))
        s = (AT[1] - .2, AT[2] - .3, AT[2] + .3)[i]
        st.pose(rig, 0, P(-5, -.2, -20)); st.hold(rig, s); st.pose(rig, s + .7, P(11, .45, 20)); st.hold(rig, FALL)
    crowd = ((cap, (-3.05, -.7, True, .80), 10), (lady, (-2.2, 1.2, True, .78), 30), (youth, (2.3, 1.4, False, .79), 16))
    stun = ((-10, (.35, 3.4), (-.25, 3.4)), (-6, (.5, 2.75), (.4, 2.6)), (-10, (.8, 3.3), (-.1, 3.3)))
    far, LOOK = (-.2, -.15, .05), (34, -6)
    def bow(rig, deg):
        """低頭幾度（往面向的方向）；0 是平視。"""
        pb, W = rig.pose.bones["head"], rig.matrix_world
        h = W @ pb.head
        side = 1 if rig is not youth else -1
        pb.matrix = W.inverted() @ Matrix.Translation(h) @ Matrix.Rotation(math.radians(side * deg), 4, "Y") @ Matrix.Translation(-h) @ W @ pb.matrix
        bpy.context.view_layer.update()

    for i, (rig, a, turn) in enumerate(crowd):              # 低頭看 → 跟著硬幣抬頭 → 往前湊 → 愣住往後仰
        P = lambda lean, nod, hand=(1.2, .55), other=(.9, .45), x=0, rig=rig, a=a, turn=turn: (lambda: (s3.folk(rig, a[0] + x, *a[1:], lean=lean, hand=hand, other=other, turn=turn), bow(rig, nod)))
        d = .16 * i
        st2.pose(rig, 0, P(13, LOOK[0], x=(0, -.62, 0)[i])); st2.hold(rig, RISE + .15 + d); st2.pose(rig, UP + .15 + d, P(4, LOOK[1]))
        st2.hold(rig, SHUT); st2.pose(rig, OPEN + .4 + d, P(3, 6, x=(-.30, -.25, 0)[i])); st2.hold(rig, GASP + d * .6)
        st2.pose(rig, GASP + .5 + d * .6, P(stun[i][0] - 3, -10, *stun[i][1:], x=far[i])); st2.pose(rig, GASP + 1.1 + d, P(stun[i][0], -5, *stun[i][1:], x=far[i]))
        st2.pose(rig, END + .5, P(stun[i][0] + 1.5, -4, *stun[i][1:], x=far[i]))
        for k in range(1, 7):                               # 鏡頭移到小菜的時候，大家還在驚嘆
            q = k % 2
            st2.pose(rig, END + .5 + .75 * k + .13 * i, P(stun[i][0] + (-2, 3)[q], (-6, -1)[q], *[(u + (.05, -.06)[q], v + (.10, -.12)[q]) for u, v in stun[i][1:]], x=far[i]))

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

    LOW = -.62

    def lift(offer, lean, up):
        m.pose.bones["hand.L"].matrix_basis = flat_hand.copy()
        s3.uncle_da(m, .15, .25, offer=offer, lean=lean, turn=24)
        if up:
            e.raise_wrist(m)
        faces.grip(m, "pinch")
    st.pose(m, 0, press); st.hold(m, FALL)
    st2.pose(m, 0, lambda: lift(LOW, 12, True)); st2.hold(m, RISE); st2.pose(m, UP, lambda: lift(1.05, 3, True)); st2.hold(m, CLOSE - .1)
    m.pose.bones["hand.L"].matrix_basis = flat_hand.copy()
    show = e.palm_up(m, lambda: s3.uncle_da(m, .15, .25, offer=.95, lean=5, turn=24))
    st2.pose(m, OPEN - .1, show); st2.hold(m, GASP); st2.pose(m, GASP + 1.2, lambda: (show(), m.pose.bones["head"])); st2.hold(m, END + .5)
    st2.apply(0)
    def tip():                                              # 捏住的位置；硬幣放在所有手指前面，不被擋到
        q = e.tip(m)
        q.y = min((G(m) @ m.pose.bones[f"finger{a}_{b}.L"].tail).y for a in range(5) for b in range(3)) - .035
        q.z = max(q.z, max((G(m) @ m.pose.bones[f"finger{a}_2.L"].tail).z for a in range(5)) - .045)      # 手指不從上緣冒出來
        return q
    p0 = tip()                                    # 捏住硬幣的位置
    s3.xiao_cai(x, 3.3, -1.9, turn=-14, scale=.78)

    c = Vector((0, -2.1, TOP + .004))
    wood = s3.lit("board_wood", (.60, .42, .20), .55, .9, (.25, 3.0, 1), .30)
    board = sb.mesh("board", [Vector((u, v, TOP + .004)) for u, v in ((-3.08, -3.55), (3.08, -3.55), (3.08, -.62), (-3.08, -.62))], [(0, 1, 2, 3)], wood)
    coin = s3.coin_solid(c)
    for o in coin:
        o.data.transform(Matrix.Translation(-c) @ o.matrix_world)
        o.rotation_mode = "QUATERNION"

    nt = wood.node_tree
    gloss, add = nt.nodes.new("ShaderNodeBsdfAnisotropic"), nt.nodes.new("ShaderNodeAddShader")
    gloss.inputs["Color"].default_value = (.30, .27, .22, 1)
    gloss.inputs["Roughness"].default_value = .22
    plug = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL").inputs["Surface"]
    nt.links.new(plug.links[0].from_socket, add.inputs[0])
    nt.links.new(gloss.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], plug)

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
        if pane:
            pane.default_value = v * wink[0]
        for n, q in dim:
            q.default_value = table if n == "board_wood" else v
        for o in lamps + drift:
            o.hide_render = v < .999 or o in drift and v < 1

    cam = sc.camera
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1080, 1920, int(os.environ.get("PCT", 27))
    sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.denoiser = 12, True, "OPENIMAGEDENOISE"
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
                o.matrix_world = Matrix.Translation(p) @ Matrix.Scale(max(glow, .01), 4)
                o.hide_render = glow <= 0
            else:
                o.matrix_world = Matrix.Translation(p) @ mat

    def shift(v):
        m.matrix_world = Matrix.Translation(v) @ m.matrix_world
        bpy.context.view_layer.update()

    B = m.pose.bones
    hand = [B[n] for n in ("hand.L", *(f"finger{a}_{b}.L" for a in range(5) for b in range(3)))]

    def fingers(base):
        g = faces.GRIP["point"]
        faces.GRIP["now"] = (*g[:3], (base, *g[3][1:]), g[4])
        faces.grip(m, "now")
        for q in ("finger4_1.L", "finger4_2.L"):            # 拇指收在拳頭上（朝鏡頭彎，看起來較短）
            B[q].matrix_basis = B[q].matrix_basis @ Matrix.Scale(.62, 4)
        bpy.context.view_layer.update()

    # 手擱在桌上：找出食指該彎幾度，拳頭才剛好碰到桌面、指尖剛好在硬幣上緣
    st.apply(0)
    lo, hi = 0, 60
    for _ in range(12):
        bend = (lo + hi) / 2
        fingers(bend)
        shift(Vector((c.x, c.y, TOP + .006 + 2 * R + .012)) - G(m) @ B["finger3_2.L"].tail)
        low = min((G(m) @ B[f"finger{a}_{b}.L"].tail).z for a in range(3) for b in range(3)) - .03
        lo, hi = (lo, bend) if low > TOP + .004 else (bend, hi)
    rest = G(m).copy()
    print("BEND", round(bend, 1), round(low - TOP, 3))
    full = TURNS * math.tau * R

    def desk(t):
        """桌上那段在 t 秒的樣子：硬幣、手、鏡頭。"""
        t = min(t, FALL)                                    # 倒下後硬幣和鏡頭都完全定住，月亮不能動
        st.apply(t)
        k, (prec, lie) = roll(t), rattle(t)
        X = -(1 - k) * full
        live = sm(t, FLICK + PUSH, FLICK + .6)
        th = math.radians((90 - lie) if t > FALL - 1.3 else 3.5 * live)
        tilt = math.radians(2.2 * math.sin(t * 5.2) * (1 - sm(t, HIT - .3, HIT)))              # 滾的時候微微左右晃
        mat = rot(math.tau * (spin(t) + prec), 4, "Z") @ rot(th + tilt, 4, "X") @ rot(-math.tau * (TURNS * k + prec), 4, "Y")
        p = Vector((c.x + X, c.y, TOP + .006 + R * max(math.cos(th), .12)))
        place(p, mat, 0)
        # 手：一直擱在桌上，食指微抬；硬幣到了落下按住，手被帶動一點點，接著手腕一撥就順勢收走
        down, go, out_ = sm(t, HIT - .17, HIT + .02), sm(t, FLICK - .02, FLICK + .20), sm(t, FLICK + .04, FLICK + 1.0)
        fingers(bend - 9 * (1 - down) - 26 * sm(t, FLICK + .05, FLICK + .24))
        give = .6 * -(1 - roll(max(t, HIT))) * full
        W = Matrix.Translation(Vector((give, 0, .035 * go)) + Vector((1.0, .15, .42)) * out_) @ rest
        hub = W @ B["hand.L"].head
        ang = 58 * go + 14 * out_
        B["hand.L"].matrix = W.inverted() @ Matrix.Translation(hub) @ rot(math.radians(ang), 4, "Z") @ Matrix.Translation(-hub) @ W @ B["hand.L"].matrix
        m.matrix_world = W
        bpy.context.view_layer.update()
        # 鏡頭：貼著桌面迎著硬幣 → 繞到側面 → 一邊環繞一邊升到正上方，從頭到尾沒有停
        az, el, dist, side, rise, cx = lane(t)
        top = FALL - .7
        on = sm(t, FLICK + .4, top)
        a, e_ = math.radians(az), math.radians(el)
        at = Vector((cx, c.y, TOP + R)).lerp(p, on) + Vector((side, 0, rise))
        pos = at + Vector((math.sin(a) * math.cos(e_), -math.cos(a) * math.cos(e_), math.sin(e_))) * dist
        return pos, at, p, el

    st2.apply(UP); faces.grip(m, "pinch"); p1 = tip()
    st2.apply(OPEN); hold = e.palm_of(m)[0].copy()
    print("HEIGHT coin", round(p0.z, 2), round(p1.z, 2), "neck", round((G(m) @ B["head"].head).z, 2), "pelvis", round((G(m) @ B["pelvis"].head).z, 2), "table", TOP)

    def palm():
        return (G(m) @ B["hand.L"].head).lerp(G(m) @ B["hand.L"].tail, .95) + Vector((0, -.06, .05))

    if LANTERN:                                             # 跟打翻酒杯那段同一張長桌：小菜在左邊那頭，酒杯還倒在他面前
        for o in [o for o in sc.objects if o.name.startswith(("table", "cloth", "rim", "board"))]:
            for v in o.data.vertices:
                w = o.matrix_world @ v.co
                if w.x < -1:
                    w.x -= 2.36                             # 短邊停在小菜身體前面（他站在 -5.9），身體不能插進桌子
                    v.co = o.matrix_world.inverted() @ w
        s3.mug(0, 0, 0, kind="goblet")
        mug = next(o for o in reversed(sc.collection.objects[:]) if o.type == "EMPTY" and o.name.startswith("mug"))
        bpy.context.view_layer.update()
        T = rot(math.radians(20), 4, "Z") @ rot(math.radians(96), 4, "Y") @ Matrix.Scale(.62, 4)
        low = min((T @ mug.matrix_world.inverted() @ k.matrix_world @ v.co).z for k in mug.children for v in k.data.vertices)
        mug.matrix_world = Matrix.Translation((-5.9 + 1.45, -2.2, TOP + .005 - low)) @ T

    def glum(t):
        """小菜：看著大家為達叔驚呼 → 肩膀垮下來，頭慢慢低下去，嘆一口氣。"""
        k = glide(((0, 0), (SAD - .5, 0), (SAD + 1.0, 1), (99, 1)), t, .22)
        sigh = math.sin(math.pi * min(max((t - SAD - .9) / 1.1, 0), 1))
        X, Y, Z = -5.9, -1.0, .84
        at = s3.put(x, X, Y, s3.FLOOR + 4.1 * Z, Z, -2 - 5 * k + 1.2 * sigh, True)
        sb.aim(x, "neck", *at(.22 + .33 * k, 2.85 - .35 * k + .05 * sigh), Y)
        sb.aim(x, "head", *at(.45 + .70 * k, 3.35 - 1.05 * k + .05 * sigh), Y)
        sb.arm(x, "L", at(.30, .75), at(.85, .30), at(1.25, .20), Y)
        sb.arm(x, "R", at(.05, .75), at(.55, .28), at(.95, .18), Y)
        s3.spin(x, 20)
        faces.mouth(x, 0)
        for side in "LR":
            faces.grip(x, "relax", side=side)

    def air(t):
        """拿起之後在 t 秒的樣子：手、硬幣、觀眾的嘴、鏡頭。"""
        st2.apply(t)
        if t < OPEN:
            faces.grip(m, "pinch", other="fist", mix=sm(t, CLOSE, SHUT))
        else:                                               # 一根一根慢慢張開
            g, o = faces.GRIP["fist"], faces.GRIP["open"]
            faces.GRIP["now"] = tuple(tuple(x + (y - x) * sm(t, OPEN + .16 * q, OPEN + 1.45 + .16 * q) for x, y in zip(g[a], o[a])) for a, q in zip(range(5), (3, 2, 1, 0, 4)))
            faces.grip(m, "now")
        p = tip() if t > RISE else p0
        if t > CLOSE:
            p = p.lerp(palm(), sm(t, CLOSE, CLOSE + .55))
        halo_ = .7 * sm(t, GLOW, GLOW + .9) * (1 - .45 * sm(t, RISE + .8, UP)) * (1 - .35 * sm(t, CLOSE, SHUT)) * (1 - sm(t, OPEN, OPEN + 1.1))
        place(p, rot(math.pi, 4, "X"), halo_)
        for o in coin:
            if "glow" not in o.name:
                o.hide_render = t > CLOSE + .55                # 握緊之後就看不到了
        for i, rig in enumerate((cap, lady, youth)):
            faces.mouth(rig, .85 * sm(t, GASP + .05 * i, GASP + .3 + .05 * i))
        # 鏡頭：先不動（硬幣大小不變）→ 跟著硬幣往上、慢慢退到看得到半張臉和觀眾 → 推近手 → 一口氣拉開看全場
        lag = glide(((GLOW, 0), (RISE + .75, 0), (UP + .2, 1), (99, 1)), t, .35)      # 手先動、鏡頭才跟，不然硬幣會先往下沉
        near = glide(((GLOW, 0), (SHUT - .2, 0), (OPEN + .5, 1), (99, 1)), t, .35)
        wide = glide(((GLOW, 0), (GASP + .1, 0), (GASP + 1.5, 1), (99, 1)), t, .32)
        back = glide(((GLOW, 0), (RISE + .75, 0), (UP - .3, 1), (99, 1)), t, .45)
        high = p1.z - p0.z
        at = p0 + Vector(((p1.x - p0.x) * lag + .06 * back, (p1.y - p0.y) * lag, high * .72 * lag))      # 鏡頭升得比硬幣慢，才看得出在往上拿
        at = at.lerp(hold + Vector((.12, 0, .12)), near).lerp(Vector((-.45, 0, 5.95)), wide)
        dist = DIST + 3.1 * back - 1.55 * near - .35 * sm(t, OPEN + .3, GASP + .3) + 7.4 * wide
        turn = math.radians(-7 * back + 4 * near + 3 * wide)
        pos = at + Vector((math.sin(turn) * dist, -math.cos(turn) * dist, .05 * back - .5 * wide))
        if LANTERN:
            glum(t)
        if LANTERN and t > AWAY - 1.2:
            goal = MO - away * K
            ways = ((0, pos, at, 36, at), (AWAY, pos, at, 36, at), (AWAY + 1.0, (-2.6, -10.6, 5.5), (-3.1, 0, 5.75), 38, (-3, -1, 6)),
                    (SAD, (-4.50, -8.5, 5.80), (-4.80, 0, 5.90), 42, (-5.3, -.8, 5.7)), (OVER - .5, (-4.55, -7.7, 5.80), (-4.85, 0, 5.90), 42, (-5.3, -.8, 5.7)),
                    (OVER + .7, (-4.30, -3.8, 7.1), MO + Vector((-.1, 0, -.2)), 40, MO), (OVER + 1.35, (-3.95, .4, 7.6), MO, 43, MO),
                    (LAST, goal, MO, 46, MO), (99, goal, MO, 46, MO))
            ways = [(k, (*u, *v, l, *w)) for k, u, v, l, w in ways]
            v = [glide([(k, q[i]) for k, q in ways], t, .30) for i in range(10)]
            wink[0] = .4 + .6 * sm(t, OVER + .4, LAST)
            return Vector(v[:3]), Vector(v[3:6]), Vector(v[7:]), v[6]
        return pos, at, p, LENS - 14 * wide

    movers = [o for o in coin if "glow" not in o.name] + [m, cam]
    prefs = bpy.context.preferences.edit
    prefs.keyframe_new_interpolation_type = "LINEAR"
    m.rotation_mode = cam.rotation_mode = "QUATERNION"

    def blurred(t, state=desk):
        """拿快門開、關兩個時間點的姿勢打關鍵格，讓 Cycles 算真的動態模糊。"""
        shots = []
        for dt in (-.36 / FPS, .36 / FPS):
            pos, at, p, _ = state(t + dt)
            cam.matrix_world = Matrix.Translation(pos) @ (at - pos).to_track_quat("-Z", "Y").to_matrix().to_4x4()
            shots.append(([o.matrix_world.copy() for o in movers], [b.matrix_basis.copy() for b in hand]))
        first = {}
        for fr, (objs, bones) in zip((0, 2), shots):
            for o, M in (*zip(movers, objs), *zip(hand, bones)):
                o.rotation_mode = "QUATERNION"
                l, q, sc_ = M.decompose()
                key = o.name
                if key in first:
                    q.make_compatible(first[key])
                first[key] = q
                o.location, o.rotation_quaternion, o.scale = l, q, sc_
                for ch in ("location", "rotation_quaternion", "scale"):
                    o.keyframe_insert(ch, frame=fr)
        sc.render.use_motion_blur, sc.render.motion_blur_shutter = True, 2.0
        sc.frame_set(1)

    def unkey():
        for o in movers:
            o.animation_data_clear()
        sc.render.use_motion_blur = False

    for f in frames:
        t = f / FPS
        path = f"{out}/{f:04d}.png"
        if os.path.exists(path):
            continue
        unkey()
        if t < GLOW:                              # ---- 桌上
            fell = t >= FALL or bool(os.environ.get("COIN"))   # COIN=1：只算硬幣，合成變黑用
            pos, at, p, el = desk(t)
            level(0 if fell else 1, 0 if fell else .22 + .78 * sm(el, 12, 70))
            board.hide_render = fell
            s3.follow(e.behind(pos, at) if el < 60 else pos.lerp(Vector((.2, -9, 5)), .9))
            blurred(t)
            cam.data.lens = LENS
            cam.data.dof.focus_distance = (p - pos).length
            cam.data.dof.aperture_fstop = .5
            sc.render.filepath = path
            bpy.ops.render.render(write_still=True)
            continue
        else:                                               # ---- 手上
            pos, at, p, lens = air(t)
            if os.environ.get("PROBE"):                        # 只印硬幣在畫面上的高度（佔畫面高的比例）
                print("PROBE", f, round((p.z - at.z) / (pos - at).length * lens / 36, 4), round((p.x - at.x) / (pos - at).length * lens / 36, 4), flush=True)
                continue
            shown = .30 * sm(t, GASP, GASP + 1.0) if LANTERN else 0      # 拉開之後桌面要看得到
            level(sm(t, GLOW + .8, GLOW + 3.0) ** 1.5, shown)
            board.hide_render = shown <= 0
            s3.follow(e.behind(pos, at))
            focus = (p - pos).length + 2.2 * sm(t, GASP - .1, GASP + 1.0) * (1 - sm(t, AWAY, AWAY + .8))
            blurred(t, air)
            cam.data.lens = lens
            cam.data.dof.focus_distance = focus
            cam.data.dof.aperture_fstop = .4 + .5 * sm(t, RISE + .5, UP) - .4 * sm(t, SHUT, OPEN) + 1.5 * sm(t, GASP, GASP + 1.0)
            sc.render.filepath = path
            bpy.ops.render.render(write_still=True)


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
    for s in clinks():                                       # 快倒時敲桌面越來越密
        out += ting(s, .03 + .03 * (s - FALL + 1.3), .05)
    out += ting(FALL - .02, .11, .05)
    out *= np.where(T > FALL + .12, 0, 1)
    glow = sum(np.sin(math.tau * f * T) * a for f, a in ((196, .5), (294, .35), (392, .3), (588, .12)))
    out += glow * .018 * ramp(GLOW, GLOW + 1.4) * (1 - ramp(OPEN, OPEN + .8))
    out += talk * .05 * ramp(GASP, GASP + .35) * (1 - .6 * ramp(GASP + .6, END))          # 全場倒抽一口氣、騷動
    with wave.open(path, "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(sr)
        w.writeframes((np.clip(out, -1, 1) * 32767).astype("<i2").tobytes())


START = N(float(os.environ.get("FROM", 0)))              # FROM=秒：只剪這之後的片段，存成 ep1_lift.mp4


def dim(t):
    """倒下前桌面有多亮：每敲一下閃暗一下、整體越來越暗，躺平那一下全滅（使用者選的 A）。"""
    beat = [q for q in clinks() if q <= t]
    if t >= FALL:
        return 0
    return (1 - .5 * sm(t, clinks()[0], FALL)) * (1 - .38 * math.exp(-(t - beat[-1]) / .06)) if beat else 1


def grade(job):
    """合成並上字幕；硬幣單獨一層，亮度不受桌面變暗影響。"""
    import numpy as np
    from PIL import Image

    import craft
    from ep1_cut import write
    W, H = 720, 1280
    G = lambda p: np.asarray(Image.open(p).convert("L").resize((W, H), Image.LANCZOS), np.float32)
    for f in range(START, N(END))[job[0]::job[1]]:
        t = f / FPS
        if clinks()[0] <= t < GLOW:
            im = G(f"{D}/c/{f:04d}.png")
            if t < FALL:
                im = im + np.maximum(G(f"{D}/{f:04d}.png") - im, 0) * dim(t)
        else:
            im = G(f"{D}/{f:04d}.png")
        im = craft.finish(Image.fromarray(np.clip(im, 0, 255).astype(np.uint8)), t, (W, H))
        for a, d, s in zip(AT, DUR, TXT):
            if a <= t < a + d:
                im = write(im, s.replace("，", "，\n", 1) if len(s) > 14 else s, 45, 1027)
        im.save(f"{D}/o/{f:04d}.png")


def cut():
    from multiprocessing import Pool
    os.makedirs(f"{D}/o", exist_ok=True)
    with Pool(4) as pool:
        pool.map(grade, [(k, 4) for k in range(4)])
    sound(f"{D}/fx.wav")
    ins = sum([["-i", f"{ROOT}/build/rough/s{k:02d}.wav"] for k in K], [])
    chain = "".join(f"[{i + 1}]aresample=48000,adelay={int(a * 1000)}:all=1[a{i}];" for i, a in enumerate(AT))
    chain += "".join(f"[a{i}]" for i in range(len(K))) + f"[{len(K) + 1}]amix=inputs={len(K) + 1}:normalize=0,apad,atrim={START / FPS}:{END},asetpts=PTS-STARTPTS[a]"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-start_number", str(START), "-i", f"{D}/o/%04d.png", *ins, "-i", f"{D}/fx.wav", "-filter_complex", chain, "-map", "0:v", "-map", "[a]",
                    "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", f"{ROOT}/renders/ep1_{'lift' if START else 'coin'}.mp4"], check=True)


if __name__ == "__main__":
    full = [f for f in range(N(END)) if f / FPS < FALL or f / FPS >= GLOW]
    only = [f for f in range(N(END)) if clinks()[0] <= f / FPS < GLOW]      # 只算硬幣那層
    if sys.argv[1] == "render":
        k, n = int(sys.argv[2]), int(sys.argv[3])
        layer = bool(os.environ.get("COIN"))
        out = f"{D}/c" if layer else D
        os.makedirs(out, exist_ok=True)
        render((only if layer else full)[k::n], out)
    elif sys.argv[1] == "one":                                # 只算指定的格
        render([int(v) for v in sys.argv[3:]], f"{ROOT}/build/{sys.argv[2]}")
    elif sys.argv[1] == "cut":
        cut()
    else:
        print(len(full), len(only), [round(v, 2) for v in (*AT, FLICK, FALL, GLOW, RISE, UP, CLOSE, OPEN, GASP, END)])
