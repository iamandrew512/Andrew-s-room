"""小菜打翻酒杯：動畫。ep1_spill_film.py info | one 格… | cut。每秒 24 格；PCT=解析度%。
場景跟分鏡圖一樣是左右相反擺的，剪接時整張翻面（小菜在左、往右甩）。達叔的手也在同一個場景，鏡頭跟著硬幣一路滾過去，不剪不疊。"""
import math
import os
import random
import subprocess
import sys

import ep1_coin as c
from ep1_coin import FPS, N, R, ROOT, glide, lane, sm

OUT = f"{ROOT}/build/spill_f" + ("/t" if os.environ.get("OUTT") else "")      # OUTT=1：試算另外放
STEP = int(os.environ.get("STEP", 2))     # 2＝每秒 12 格的預覽；定案後 STEP=1 補齊中間的格
HITS = 3.05                              # 拳頭碰到酒杯
ENTER = HITS + .60                       # 硬幣跟酒杯同一下被撞出去；杯子一倒它就已經在滾，慢慢滾過去（使用者）
JOIN = HITS + 3.15                       # 這一刻＝ep1_coin.py 的 0 秒，之後的滾動、手、鏡頭都照那邊算
DARK = JOIN + c.FALL                     # 硬幣躺平，全黑
END = JOIN + c.END                       # 後面（發光、拿起、不見、全場驚呆）用 ep1_coin.py 算好的 build/coin2
ONLY = bool(os.environ.get("COIN"))      # COIN=1：只算硬幣那層，桌面變暗用


LAST = math.ceil(DARK * FPS / STEP) * STEP      # 躺平後的第一格
SPAN = N(float(os.environ.get("FROM", 0))), N(float(os.environ.get("TO", END)))      # 只剪一段：FROM=秒 TO=秒


FROM, V1 = 3.60, .70                     # 滾多遠、滾到指尖下的速度


def far(k):
    """硬幣離手指還有多遠（負的）。這段要慢慢滾，字幕才講得完，所以不用 ep1_coin 的速度；一路等減速，被按住才停。"""
    if k >= c.HIT:
        return -V1 / (2 * c.BRAKE) * max(c.HIT + c.BRAKE - k, 0) ** 2
    T, s = c.HIT - (ENTER - JOIN), c.HIT - k
    a = 2 * (FROM - V1 * c.BRAKE / 2 - V1 * T) / T ** 2
    return -(V1 * c.BRAKE / 2 + V1 * s + a * s * s / 2)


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
        st.pose(rig, h + .20, P(-13, -16, (1.0, 1.3), away * .5)); st.hold(rig, h + .22)
        b = HITS + .36 + (.0, .16, .08)[i]
        st.pose(rig, b, P(-4, -5, (1.0, .9), away * .3)); st.pose(rig, b + .45, P(12, bow))
        for k in range(5):
            st.pose(rig, b + 1.6 + k * 1.3, P((10, 13)[k % 2], bow + (-3, 1)[k % 2]))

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
             (HITS, CUP + V((.22, -4.5, .75)), CUP + V((.14, 0, .72))), (HITS + .36, C + V((.22, -4.2, .58)), C + V((.05, 0, .55))),
             (HITS + .85, C + V((-.1, -3.65, .42)), C + V((-.12, 0, .78))), (99, C + V((-.1, -3.55, .42)), C + V((-.12, 0, .78)))]
    keys = [(t, (*a, *b)) for t, a, b in shots]

    def roller(t):
        """滾動的硬幣和跟拍鏡頭；算法跟 ep1_coin.py 一樣，再左右反過來。"""
        k = min(t - JOIN, c.FALL)
        full = c.TURNS * math.tau * R
        X = far(k)
        live = sm(k, c.FLICK + c.PUSH, c.FLICK + .6)
        prec, lie = c.rattle(k)
        th = math.radians((90 - lie) if k > c.FALL - 1.3 else 3.5 * live)
        tilt = math.radians(2.2 * math.sin(k * 5.2) * (1 - sm(k, c.HIT - .3, c.HIT)))
        p = V((-X + ox, LANE, TOP + .006 + R * max(math.cos(th), .12)))
        D = rot(math.tau * (c.spin(k) + prec), 4, "Z") @ rot(th + tilt, 4, "X") @ rot(-math.tau * (c.TURNS * (1 + X / full) + prec), 4, "Y")
        az, el, dist, side, rise, _ = lane(k)
        ws = [math.exp(-.5 * (i / 2.5) ** 2) for i in range(-6, 7)]
        cx = sum(far(k + i / 10) * w for i, w in zip(range(-6, 7), ws)) / sum(ws)
        a, q = math.radians(az), math.radians(el)
        at = V((-(cx + side) + ox, LANE, TOP + R + rise))
        pos = at + V((-math.sin(a) * math.cos(q), -math.cos(a) * math.cos(q), math.sin(q))) * dist
        return p, M @ D @ M, pos, at
    ox = (C.x + .68) + far(ENTER - JOIN)

    # ---- 達叔的手：照 ep1_coin.py 原本的座標擺，再左右反過來放到桌子另一頭
    m, H = S.m, S.m.pose.bones
    G_ = lambda: m.matrix_world
    Q = Matrix.Translation((ox, LANE + 2.1, 0)) @ M
    stop = V((0, -2.1, TOP + .004))
    faces.GRIP["point"] = ((86, 98, 64), (84, 98, 64), (82, 96, 62), (50, -10, -6), (26, 32, 0))

    def shift(v):
        m.matrix_world = Matrix.Translation(v) @ m.matrix_world
        bpy.context.view_layer.update()

    def fingers(base):
        p_ = faces.GRIP["point"]
        faces.GRIP["now"] = (*p_[:3], (base, *p_[3][1:]), p_[4])
        faces.grip(m, "now")
        for n in ("finger4_1.L", "finger4_2.L"):
            H[n].matrix_basis = H[n].matrix_basis @ Matrix.Scale(.62, 4)
        bpy.context.view_layer.update()
    at_ = s3.put(m, .15, .25, 3.65, .84, 10)
    sb.arm(m, "L", at_(-1.3, 2.0), at_(-2.6, 1.6), at_(-3.2, 1.4), .25)
    H["hand.L"].matrix = H["hand.L"].matrix @ rot(math.pi, 4, "Y")
    bpy.context.view_layer.update()
    sb.arm(m, "R", at_(.7, 1.0), at_(-.25, .4), at_(-.6, .4), .25)
    s3.spin(m, 24)
    lo, hi = 0, 60
    for _ in range(12):
        bend = (lo + hi) / 2
        fingers(bend)
        shift(V((stop.x, stop.y, TOP + .006 + 2 * R + .012)) - G_() @ H["finger3_2.L"].tail)
        low = min((G_() @ H[f"finger{a}_{b}.L"].tail).z for a in range(3) for b in range(3)) - .03
        lo, hi = (lo, bend) if low > TOP + .004 else (bend, hi)
    rest, flat = G_().copy(), H["hand.L"].matrix_basis.copy()
    mbones = [H[n] for n in ("hand.L", *(f"finger{a}_{b}.L" for a in range(5) for b in range(3)))]

    def press(k):
        """跟 ep1_coin.py 的 desk() 一樣：擱在桌上等 → 按住 → 一撥 → 收走。"""
        go, out_ = sm(k, c.FLICK - .02, c.FLICK + .20), sm(k, c.FLICK + .04, c.FLICK + 1.0)
        down = sm(k, c.HIT - .17, c.HIT + .02)
        W = Matrix.Translation(V((.6 * far(max(k, c.HIT)), 0, .035 * go)) + V((1.0, .15, .42)) * out_) @ rest
        m.matrix_world = W
        H["hand.L"].matrix_basis = flat.copy()
        fingers(bend - 9 * (1 - down) - 26 * sm(k, c.FLICK + .05, c.FLICK + .24))
        hub = W @ H["hand.L"].head
        H["hand.L"].matrix = W.inverted() @ Matrix.Translation(hub) @ rot(math.radians(58 * go + 14 * out_), 4, "Z") @ Matrix.Translation(-hub) @ W @ H["hand.L"].matrix
        bpy.context.view_layer.update()
        m.matrix_world = Q @ W

    movers = [x, cam, mug, m] + [o for o in S.coin if "glow" not in o.name]
    bones = list(B) + mbones
    for o in (*movers, *bones):
        o.rotation_mode = "QUATERNION"
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"

    dust = [o for o in sc.objects if o.name.startswith("drift")]

    def state(t):
        for o in dust:
            o.hide_render = t > HITS                        # 離鏡頭近的灰塵會糊成一顆白點，剛好疊在人頭上像眼睛
        st.apply(t)
        man(t)
        mug.matrix_world = cup_m(t)
        spill(t)
        press(t - JOIN)
        if t < ENTER - .15:
            p, A = coin_state(t)
            S.place(p, A, .30 * (1 - sm(t, .95, 1.2)))
            for o in S.coin:
                if t > 1.22:
                    o.hide_render = True
            foc = path([(-1, tuple(p)), (99, tuple(p))], t) if t < .9 else None
        else:
            p, A, pos2, at2 = roller(t)
            on = sm(t - JOIN, c.FLICK + .4, c.FALL - .7)
            if on:
                at3 = at2.lerp(p + (at2 - V((-far(t - JOIN) + ox, LANE, TOP + R))), on)
                pos2, at2 = pos2 + at3 - at2, at3
            S.place(p, A, 0)
        q = path(keys, t, .16)
        pos, at = V(q[:3]), V(q[3:])
        hand = S.palm()
        look = hand.lerp(cup_m(t).translation + V((0, 0, .15)), sm(t, 2.75, HITS + .1))
        if t < .9:
            look = p.lerp(hand, sm(t, .5, .9))
        if t >= ENTER - .15:
            w = glide(((-9, 0), (ENTER + .75, 0), (ENTER + 2.45, 1), (99, 1)), t, .25)       # 先不動，硬幣滾到酒杯前才開始跟
            pos, at = pos.lerp(pos2, w), at.lerp(at2, w)
            look = look.lerp(p, sm(t, ENTER + .6, ENTER + 1.8))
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
            L = min(edge - p.x, .42)
            trail.matrix_world = Matrix.Translation((edge - L, LANE, TOP + .012)) @ Matrix.Diagonal((L, 1 - .4 * sm(L, 0, .42), 1, 1))
        for o, when, spot_, out_, across in shades:
            k = t - JOIN - when
            come = 1 - (1 - min(max(k / .95, 0), 1)) ** 2.4
            o.hide_render = k <= 0
            o.matrix_world = Matrix.Translation(spot_ + out_ * (1.0 * (1 - come) + .012 * math.sin(k * 2.1)) + across * .014 * math.sin(k * 1.5 + when))
        for r, a, b in ((S.cap, .5, .30), (S.lady, .55, .4), (S.youth, .5, .25)):
            talk = abs(math.sin(t * 9 + len(r.name))) * a * (t < HITS + .1)
            faces.mouth(r, talk + b * sm(t, HITS + .12, HITS + .3))
        bpy.context.view_layer.update()
        return pos, at, look

    # ---- 三個人頭的影子，一個一個探進桌面（「一個人停下來看。又一個。」）；硬幣倒下時跟桌面一起全黑
    p_, _, pos_, at_2 = roller(JOIN + c.AT[3])
    U = V(((at_2 - pos_).x, (at_2 - pos_).y, 0)).normalized()
    side_ = V((U.y, -U.x, 0))
    veil = sb.emis("shade", (.02, .014, .007), .15)

    def head(e_, rx, ry, brim, bun):
        """頭、脖子、肩膀連在一起的輪廓；從頭頂往下，每一段多寬。e_＝往外擴多少（疊幾層，邊緣才會柔）。"""
        rows = [(ry - (ry + e_) * math.cos(q), (rx + e_) * math.sin(q) - e_) for q in (math.pi * k / 24 for k in range(23)) if q < 1.6 or rx * math.sin(q) > .055]      # 圓的頭
        a0_ = rows[-1][0]
        rows += [(a0_ + .03 + .36 * u, .055 + .29 * (1 - (1 - u) ** 2.6)) for u in (k / 14 for k in range(15))] + [(1.6, .36)]      # 脖子、圓肩膀
        lo_ = [(a_, w + e_) for a_, w in rows]
        if bun:                                             # 髮髻
            lo_ = [(-.085 - e_ + k * .017, (.045 + e_) * math.sqrt(max(0, 1 - (1 - k / 5) ** 2))) for k in range(6)] + [(a_, max(w, .045 + e_ if a_ < .05 else 0)) for a_, w in lo_[1:]]
        return lo_
    shades = []
    for when, (sx, sy), kind in ((c.AT[1] - .15, (.31, .33), (.130, .160, 0, 0)), (c.AT[2] - .1, (-.31, .36), (.115, .16, 0, 1)), (c.AT[3] - .1, (.02, -.60), (.125, .17, 0, 0))):
        spot_ = side_ * sx + U * sy
        out_ = (spot_ + U * .25).normalized()
        across = V((out_.y, -out_.x, 0))
        for k in range(7):
            rows = head(-.022 + .010 * k, *kind)
            vs = [out_ * (a_ - kind[1]) + across * (w * s_) for a_, w in rows for s_ in (-1, 1)]
            o = sb.mesh("shade", vs, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(rows) - 1)], veil)
            shades.append((o, when, V((p_.x, p_.y, TOP + .0046 + .0004 * k)) + spot_, out_, across))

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
        s3.follow(e.behind(pos, at) if (pos - at).z < .85 * (pos - at).length else pos.lerp(V((-.2, -9, 5)), .9))
        if ONLY:
            for o in sc.objects:
                if o.type != "CAMERA" and o not in S.coin:
                    o.hide_render = True
        sc.render.use_motion_blur, sc.render.motion_blur_shutter = True, 2.0
        sc.frame_set(1)
        sc.render.filepath = path_
        bpy.ops.render.render(write_still=True)


def grade(job):
    import numpy as np
    from PIL import Image, ImageOps

    import craft
    G = lambda p: Image.open(p).convert("L").resize((720, 1280), Image.LANCZOS)
    A = lambda p: np.asarray(G(p), np.float32)
    first = JOIN + c.clinks()[0]
    for n in range(*SPAN, STEP)[job[0]::job[1]]:
        t = n / FPS
        if t < first:
            im = ImageOps.mirror(G(f"{OUT}/{n:04d}.png"))
        elif t < JOIN + c.GLOW:                             # 桌面閃暗到全滅，硬幣亮度不變；躺平後硬幣完全不動
            im = A(f"{OUT}/c/{min(n, LAST):04d}.png")
            if t < DARK:
                im = im + np.maximum(A(f"{OUT}/{n:04d}.png") - im, 0) * c.dim(t - JOIN)
            im = ImageOps.mirror(Image.fromarray(np.clip(im, 0, 255).astype(np.uint8)))
        else:
            im = G(f"{ROOT}/build/coin2/{min(max(round((t - JOIN) * FPS), 247), c.N(c.END) - 1):04d}.png")
        craft.finish(im, t, (720, 1280)).save(f"{OUT}/o/{(n - SPAN[0]) // STEP:04d}.png")


def cut():
    """只看畫面：沒有聲音、沒有字幕（使用者要求先弄好畫面）。"""
    import shutil
    from multiprocessing import Pool
    shutil.rmtree(f"{OUT}/o", ignore_errors=True)
    os.makedirs(f"{OUT}/o")
    with Pool(4) as pool:
        pool.map(grade, [(k, 4) for k in range(4)])
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS // STEP), "-i", f"{OUT}/o/%04d.png", "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart", f"{ROOT}/renders/{os.environ.get('NAME', 'ep1_main')}.mp4"], check=True)


if __name__ == "__main__":
    if sys.argv[1] == "one":
        import ep1_spill
        ep1_spill.render([int(v) for v in sys.argv[2:]], film=True)
    elif sys.argv[1] == "cut":
        cut()
    else:
        print("frames", len(range(0, N(END), STEP)), "dark", round(DARK, 2), "last", LAST, "clinks", N(JOIN + c.clinks()[0]), "end", round(END, 2), "enter", round(ENTER, 2), "join", round(JOIN, 2), "stop", round(JOIN + c.STOP, 2))
