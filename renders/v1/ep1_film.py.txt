"""第 1 集動態預覽。ep1_film.py 鏡號 起格 迄格 解析度% [步距]；格數以每秒 12 格計。"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

import animatic as an
import faces
import scene3d as s3

sb, TOP, FLOOR = s3.sb, s3.TOP, s3.FLOOR
FPS = 24 if len(sys.argv) > 1 and sys.argv[1] == "10" else 12              # 開場硬幣要順，用 24 格；其餘一拍二
LEN = {10: 12.7, 11: 22.3, 12: 21.8, 1: 3.5, 2: 5.5, 3: 5.5, 4: 9.0, 5: 7.5, 7: 5.5, 8: 12.0, 9: 7.5}
OUT = os.path.join(sb.ROOT, "build", os.environ.get("FILM", "film"))


def sm(t, a, b):
    t = min(max((t - a) / (b - a), 0), 1)
    return t * t * (3 - 2 * t)


class Stage:
    """每個角色存幾個關鍵姿勢，依時間在中間補。"""

    def __init__(self):
        self.keys, self.talks, self.extra, self.cam = {}, {}, [], []

    def pose(self, rig, t, fn):
        fn()
        bpy.context.view_layer.update()
        self.keys.setdefault(rig.name, (rig, []))[1].append((t, rig.matrix_world.copy(), {b.name: b.matrix_basis.copy() for b in rig.pose.bones}))

    def hold(self, rig, t):
        """把上一個姿勢撐到 t 秒。"""
        k = self.keys[rig.name][1]
        k.append((t, k[-1][1], k[-1][2]))

    def talk(self, rig, *spans, loud=.75):
        self.talks[rig.name] = (rig, spans, loud)

    def look(self, t, pos, at, lens, roll=0, on=None):
        f = (Vector(on) - Vector(pos)).length / (Vector(at) - Vector(pos)).length if on else 1.0
        self.cam.append((t, tuple(pos), tuple(at), lens, roll, f))

    def apply(self, t):
        for rig, k in self.keys.values():
            i = next((j for j, q in enumerate(k) if q[0] >= t), None)
            if i is None or i == 0:
                a = b = k[-1 if i is None else 0]
                m = 0
            else:
                a, b = k[i - 1], k[i]
                m = sm(t, a[0], b[0])
            M = a[1].lerp(b[1], m)
            hip = rig.data.bones["pelvis"].head_local
            M.translation += (a[1] @ hip).lerp(b[1] @ hip, m) - M @ hip
            rig.matrix_world = M
            for n, x in a[2].items():
                rig.pose.bones[n].matrix_basis = x.lerp(b[2][n], m)
        bpy.context.view_layer.update()
        for rig, spans, loud in self.talks.values():
            for a, b in spans:
                if a <= t < b:
                    q = [.2, .8, .4, 1, .3, .7, .1, .9, .5, .2, .75, .35][int(t * 9 + len(rig.name)) % 12]
                    faces.mouth(rig, q * loud)
                    break
            else:
                if spans:
                    faces.mouth(rig, 0)
        for fn in self.extra:
            fn(t)
        for o in bpy.context.scene.collection.objects:
            if o.name.startswith("drift"):
                o.location = Vector(o["vel"]) * t


def camera(cam, t):
    T = cam[-1][0]
    path = [(k[0] / T, *k[1:]) for k in cam]
    u = t / T                                                       # place_camera 會再加緩動，先反推回來才能對準秒數
    lo, hi = 0.0, 1.0
    for _ in range(24):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if an.ease(mid) * .55 + mid * .45 < u else (lo, mid)
    an.place_camera(path, (lo + hi) / 2, t, (0, 0))


def spot(rig, bone="head"):
    """骨頭中點的世界座標。"""
    bpy.context.view_layer.update()
    b = rig.pose.bones[bone]
    return rig.matrix_world @ ((b.head + b.tail) / 2)


def at_pose(st, rig, i):
    """把角色擺回第 i 個關鍵姿勢。"""
    _, M, B = st.keys[rig.name][1][i]
    rig.matrix_world = M
    for n, b in B.items():
        rig.pose.bones[n].matrix_basis = b
    bpy.context.view_layer.update()


def grips(st, rig, plan, coin_from=None):
    """plan：[(秒, 手勢)]；硬幣跟著手，握緊之後消失。"""
    parts = []
    if coin_from is not None:
        faces.grip(rig, "pinch")
        c0 = tip(rig)
        parts = s3.coin3(c0)

    def run(t):
        i = next((j for j, q in enumerate(plan) if q[0] >= t), len(plan))
        if i == 0 or i == len(plan):
            faces.grip(rig, plan[0 if i == 0 else -1][1])
        else:
            a, b = plan[i - 1], plan[i]
            faces.grip(rig, a[1], other=b[1], mix=sm(t, a[0], b[0]))
        if parts:
            m = sm(t, coin_from[0], coin_from[1])
            W, B = rig.matrix_world, rig.pose.bones
            palm = (W @ B["hand.L"].head).lerp(W @ B["hand.L"].tail, .9) + Vector((0, -.1, .06))
            now = coin_at(rig).lerp(palm, m)
            for o in parts:
                o.location = now - c0
                o.hide_render = t >= coin_from[1]
    st.extra.append(run)


def tip(rig):
    W, B = rig.matrix_world, rig.pose.bones
    q = [W @ B[f"finger{k}_2.L"].tail for k in (1, 2, 4)]
    c = sum(q, Vector()) / 3
    out = (c - W @ B["hand.L"].head).normalized()
    p = Vector((c.x + out.x * .02, min(v.y for v in q) - .05, c.z + out.z * .02))
    rig["tip"] = tuple((W @ B["hand.L"].matrix).inverted() @ p)
    return p


def coin_at(rig):
    return rig.matrix_world @ rig.pose.bones["hand.L"].matrix @ Vector(rig["tip"])


def raise_wrist(rig):
    x, y = sb.screen(rig, "hand.L")
    sb.aim(rig, "hand.L", x - 300, y - 330, 0)


def sway(st, rig, T, a, b, every=.9, start=0.0):
    """聊天：在兩個姿勢之間來回。"""
    t, k = start, 0
    while t < T + every:
        st.pose(rig, t, a if k % 2 == 0 else b)
        t, k = t + every, k + 1


# ---------------------------------------------------------------- 各鏡
def shot1(st):
    m, x = sb.load()
    cap, lady, youth = s3.cast(m, "cap", "lady", "youth")
    s3.gone(m)
    s3.arena()
    F = s3.folk
    sway(st, cap, 3.5, lambda: F(cap, -3.2, -1.2, True, lean=-5, hand=(1.3, 1.5), turn=6), lambda: F(cap, -3.2, -1.2, True, lean=6, hand=(1.4, .7), turn=6), .95)
    sway(st, lady, 3.5, lambda: F(lady, -1.3, .5, True, .78, lean=7, hand=(1.2, .7), turn=12), lambda: F(lady, -1.3, .5, True, .78, lean=-6, hand=(1.0, 1.3), turn=12), .8)
    sway(st, youth, 3.5, lambda: F(youth, 1.3, .5, False, .79, lean=6, hand=(1.4, 1.2), turn=12), lambda: F(youth, 1.3, .5, False, .79, lean=-6, hand=(1.2, .6), turn=12), .85)
    st.pose(x, 0, lambda: s3.xiao_cai(x, 2.3, -5.6, turn=-50, scale=.8))
    st.pose(x, 1.2, lambda: s3.xiao_cai(x, 2.3, -5.6, turn=-50, scale=.8, lift=.0))
    st.pose(x, 2.0, lambda: s3.xiao_cai(x, 2.3, -5.6, turn=-50, scale=.8, lift=.55))
    st.pose(x, 3.4, lambda: s3.xiao_cai(x, 2.3, -5.6, turn=-50, scale=.8, lift=.1))
    st.talk(cap, (0, 1.4), (2.4, 3.6)); st.talk(lady, (1.0, 2.6)); st.talk(youth, (1.8, 3.6))
    s3.candle(-.2, -2.2); s3.mug(1.0, -1.8); s3.mug(-1.9, -1.9, turn=190)
    st.look(0, (4.9, -11.2, 5.9), (2.0, -4.6, 6.5), 38, -2, on=(2.3, -5.6, 6))
    st.look(1.6, (3.4, -10.6, 5.3), (.7, -1.6, 6.5), 37, -1, on=(1.0, -3.0, 6))
    st.look(2.6, (.5, -9.0, 5.05), (-.25, -.8, 6.2), 36, 1, on=(-.6, 0, 6))
    f = Vector((-.2, -2.2, TOP + .98))                  # 鑽進燭火
    st.look(3.42, f + Vector((.04, -.50, 0)), f, 44, 0)
    st.light = lambda t: Vector((.4, -8.6, 5))


def shot2(st):
    m, x = sb.load()
    cap, lady = s3.cast(m, "cap", "lady")
    s3.gone(m)
    s3.arena(.62)

    def hand(lift):
        s3.xiao_cai(x, 2.5, -1.2, turn=24, lift=lift, scale=.84)
        raise_wrist(x)
        faces.mouth(x, 0)
    st.pose(x, 0, lambda: hand(.62))
    st.pose(x, .9, lambda: hand(.62))
    h = x.matrix_world @ x.pose.bones["hand.L"].tail
    st.hold(x, 3.4)
    st.pose(x, 4.6, lambda: hand(.50))
    x.matrix_world = st.keys[x.name][1][1][1]
    for n, b in st.keys[x.name][1][1][2].items():
        x.pose.bones[n].matrix_basis = b
    bpy.context.view_layer.update()
    grips(st, x, [(0, "pinch"), (1.9, "pinch"), (2.12, "fist"), (2.45, "fist"), (2.7, "open")], (1.88, 2.1))
    coin0 = coin_at(x)
    st.talk(x, (1.3, 2.2), loud=1)
    F = s3.folk
    a, b = h.x - 1.75, h.x - .75
    st.pose(cap, 0, lambda: F(cap, a, 1.1, False, .84, lean=3)); st.hold(cap, 2.9)
    st.pose(cap, 3.5, lambda: F(cap, a, 1.1, True, .84, lean=6))
    st.pose(lady, 0, lambda: F(lady, b, 2.4, False, .80, lean=-3)); st.hold(lady, 3.2)
    st.pose(lady, 3.9, lambda: F(lady, b, 2.4, True, .80, lean=5))
    st.talk(cap, (0, 2.8)); st.talk(lady, (.6, 1.6), (2.2, 3.0))
    s3.candle(-2.5, -.6)
    c, up = h + Vector((-.15, 0, .42)), Vector((0, 0, .1))
    coin = coin0
    st.look(0, coin + Vector((-.02, -.42, 0)), coin, 50, 0)
    st.look(.25, coin + Vector((-.05, -.75, -.02)), coin, 50, -1)
    st.look(1.2, h + Vector((-.9, -5.4, -.25)), c, 50, 0, on=h)
    st.look(2.9, h + Vector((-.2, -4.2, -.2)), c - Vector((.05, 0, 0)), 50, 0, on=h)
    st.look(4.0, h + Vector((.55, -4.3, .0)), c - Vector((.45, 0, 0)), 50, 1, on=(a, 1.1, 6.5))
    st.look(4.8, h + Vector((.6, -4.2, .0)), c - Vector((.6, 0, 0)), 50, 1, on=(a, 1.1, 6.5))
    at_pose(st, cap, -1)
    k = spot(cap)
    st.look(5.45, k + Vector((.02, -.30, -.05)), k, 50, 0)
    st.light = lambda t: Vector((h.x, -6, 6))


def palm_of(rig):
    """手掌中心和掌心朝向（用手指彎曲的方向判斷）。"""
    W, B = rig.matrix_world, rig.pose.bones
    tips = lambda: sum((W @ B[f"finger{k}_2.L"].tail for k in range(4)), Vector()) / 4
    faces.grip(rig, "open"); bpy.context.view_layer.update(); a = tips()
    faces.grip(rig, "open", other="relax", mix=1); bpy.context.view_layer.update(); b = tips()
    faces.grip(rig, "open"); bpy.context.view_layer.update()
    base = sum((W @ B[f"finger{k}_0.L"].head for k in range(4)), Vector()) / 4
    root = W @ B["hand.L"].head
    ax = (base - root).normalized()
    n = b - a
    n = (n - ax * n.dot(ax)).normalized()
    return root.lerp(base, .95), n, ax


def behind(cam, who):
    """背光要放在哪，才會剛好在某人正後方的牆上（給 st.light 用）。"""
    c, d = Vector(cam) - s3.CENTER, Vector(who) - Vector(cam)
    c.z = d.z = 0
    d.normalize()
    b = c.dot(d)
    w = c + d * (-b + math.sqrt(b * b - c.dot(c) + 10.4 ** 2))
    return s3.CENTER - w


def palm_up(rig, pose, lift=-40):
    """手掌朝上攤開。回傳「擺好姿勢」的函式；兩個人變同一招，用同一種手勢。"""
    pb = rig.pose.bones["hand.L"]
    clean = pb.matrix_basis.copy()

    def go(r):
        pose()
        pb.matrix_basis = clean
        bpy.context.view_layer.update()
        a, b = sb.screen(rig, "hand.L")
        sb.aim(rig, "hand.L", a - 300, b + lift, 0)
        pb.matrix_basis = pb.matrix_basis @ Matrix.Rotation(math.radians(r), 4, "Y")
        bpy.context.view_layer.update()

    def score(r):
        go(r)
        return palm_of(rig)[1].dot(Vector((0, -.60, .80)))
    best = max(range(-180, 180, 10), key=score)
    return lambda: go(best)


def shot10(st):
    """開場：硬幣貼著鏡頭翻轉落下，掉在小菜掌心彈一下、躺平；握起、打開、不見；朋友慢半拍才轉頭。"""
    m, x = sb.load()
    cap, lady = s3.cast(m, "cap", "lady")
    s3.gone(m)
    s3.arena(.62)
    LAND, D = 2.5, .10
    roll = [0]
    clean = x.pose.bones["hand.L"].matrix_basis.copy()

    def hand(lift, dip=0, r=None):
        s3.xiao_cai(x, 2.5, -1.2, turn=24, lift=lift, scale=.84)
        pb = x.pose.bones["hand.L"]
        pb.matrix_basis = clean                                      # 不清掉的話，轉過的角度會一直累加
        bpy.context.view_layer.update()
        px_, py_ = sb.screen(x, "hand.L")
        sb.aim(x, "hand.L", px_ - 300, py_ - 40 + dip, 0)
        pb.matrix_basis = pb.matrix_basis @ Matrix.Rotation(math.radians(roll[0] if r is None else r), 4, "Y")
        faces.mouth(x, 0)
    want, best = Vector((0, -.60, .80)), -9                          # 掌心朝上、微微朝鏡頭
    for q in range(-180, 180, 10):
        hand(.62, r=q)
        k = palm_of(x)[1].dot(want)
        if k > best:
            best, roll[0] = k, q
    print("roll", roll[0], round(best, 2), flush=True)
    st.pose(x, 0, lambda: hand(.62)); st.hold(x, LAND)
    st.pose(x, LAND + .14, lambda: hand(.57, 14))                    # 接到硬幣，手沉一下
    st.pose(x, LAND + .45, lambda: hand(.62)); st.hold(x, 5.0)
    st.pose(x, 6.2, lambda: hand(.48))
    at_pose(st, x, 0)
    h = x.matrix_world @ x.pose.bones["hand.L"].tail
    pc, n0, ax0 = palm_of(x)
    rest = pc + n0 * .085 + Vector((0, -.05, 0))
    c0 = rest + Vector((0, 0, 2.6))
    H = x.pose.bones["hand.L"]
    local = (x.matrix_world @ H.matrix).inverted()
    rl, nl = local @ rest, local.to_3x3() @ n0
    parts = s3.coin_solid(c0)
    axis = Vector((1, .0, .16)).normalized()                         # 稍微歪的軸，翻起來才自然
    lay = Vector((0, -1, 0)).rotation_difference(n0).to_matrix().to_4x4()
    first = max(range(0, 360, 5), key=lambda q: -(Matrix.Rotation(math.radians(q), 3, axis) @ n0).y)

    def coin(t):
        """位置和還剩多少角度沒翻完。"""
        W = x.matrix_world @ H.matrix
        g = W @ rl
        full = first + 360 * 2
        if t < LAND:
            u = max(0, (t - .55) / (LAND - .55))
            p = c0.lerp(rest, .25 * u + .75 * u ** 2.4)
            return p, full * (1 - u)
        k = t - LAND
        hop = .07 * max(0, math.sin(math.pi * k / .20)) if k < .20 else 0
        wob = 24 * math.exp(-5 * k) * math.sin(k * 21)               # 彈一下，晃一晃，躺平
        return g + Vector((0, 0, hop)), wob

    def run(t):
        plan = [(LAND + .06, "open"), (LAND + .42, "fist"), (LAND + .62, "fist"), (LAND + .98, "open")]        # 一落手就順勢握起
        i = next((j for j, q in enumerate(plan) if q[0] >= t), len(plan))
        if i in (0, len(plan)):
            faces.grip(x, "open")
        else:
            a, b = plan[i - 1], plan[i]
            faces.grip(x, a[1], other=b[1], mix=sm(t, a[0], b[0]))
        bpy.context.view_layer.update()
        p, left = coin(t)
        R = Matrix.Rotation(math.radians(left), 4, axis) @ lay
        near = .10 + .38 * sm(t, .9, LAND) + .25 * math.exp(-((t - LAND - .05) / .10) ** 2)
        for o in parts:
            r = Matrix.Scale(near, 4) if "glow" in o.name else R
            o.matrix_world = Matrix.Translation(p) @ r @ Matrix.Translation(-c0)
            o.hide_render = t >= LAND + .36
    st.extra.append(run)
    F = s3.folk
    a, b = h.x - 1.75, h.x - .75

    def sip(rig, px_, y, right, scale, up, lean, nod=0.0):
        """拿杯子的朋友：up=1 杯子貼著嘴、頭微仰；up=0 杯子放在桌上。"""
        F(rig, px_, y, right, scale, lean=lean)
        f = 1 if right else -1
        at = lambda dx, dz: s3.px(px_ + f * dx * scale, y, FLOOR + 4.1 * scale + dz * scale)
        e = (.72 + .10 * up, .72 + .78 * up)
        w = (1.05 - .14 * up, .82 + 1.6 * up)
        sb.arm(rig, "L", at(*e), at(*w), at(w[0] + .28 * (1 - up) - .10 * up, w[1] + .04 + .34 * up), y)
        faces.grip(rig, "open", other="fist", mix=.30 + .25 * up)      # 手指圈住杯子
        if nod:
            sb.aim(rig, "head", *at(nod, 3.45), y)

    def cup(rig, right, down, kind):
        """杯子跟著手走，放下之後留在桌上。"""
        old = set(bpy.data.objects)
        s3.mug(0, 0, 0, kind=kind)
        e = next(o for o in set(bpy.data.objects) - old if o.type == "EMPTY")
        f = 1 if right else -1

        def go(t):
            g = rig.matrix_world @ rig.pose.bones["hand.L"].matrix
            q = g.translation.lerp(rig.matrix_world @ rig.pose.bones["hand.L"].tail, .55)
            k = 1 - sm(t, *down)
            z = q.z - .22
            z = z * k + (TOP + .30) * (1 - k)                       # 杯子露在桌緣上
            e.matrix_world = (Matrix.Translation((q.x + f * .02, q.y - .10, z)) @ Matrix.Rotation(math.radians(-f * 52 * k), 4, "Y") @ Matrix.Scale(.58, 4))
        st.extra.append(go)
    C = lambda up, lean, nod=0.0: (lambda: sip(cap, a, 1.1, True, .84, up, lean, nod))
    st.pose(cap, 0, C(1, -5, -.30)); st.pose(cap, 2.0, C(1, -8, -.42)); st.hold(cap, 3.85)
    st.pose(cap, 4.55, C(0, 5, .30)); st.hold(cap, 4.85)              # 放下酒杯
    st.pose(cap, 5.10, C(0, -4, -.02)); st.pose(cap, 5.45, C(0, -1, .06)); st.hold(cap, 5.7)          # 「哦？」頭一抬，注意到了
    for t, nod in ((5.98, .78), (6.24, .06), (6.48, .55), (6.76, .10)):      # 「喔，還不錯啊」：點兩下頭
        st.pose(cap, t, C(0, 1, nod))
    L = lambda up, lean, nod=0.0: (lambda: sip(lady, a - 2.35, 4.6, True, .78, up, lean, nod))
    st.pose(lady, 0, L(0, 3)); st.pose(lady, 1.6, L(0, -3)); st.pose(lady, 3.2, L(0, 4)); st.hold(lady, 4.9); st.pose(lady, 5.4, L(0, -3))
    cup(cap, True, (3.85, 4.5), "tankard")
    st.talk(cap, (5.75, 6.9)); st.talk(lady, (.3, 1.8), (2.4, 4.9))
    st.extra.append(lambda t: faces.mouth(cap, .75 * sm(t, 4.95, 5.12) * (1 - sm(t, 5.4, 5.6))) if 4.9 < t < 5.7 else None)
    old = set(bpy.data.objects)
    s3.candle(1.80, -2.3)                                               # 在小菜面前；開場和朋友的畫面裡拍不到
    cand = list(set(bpy.data.objects) - old)
    st.extra.append(lambda t: [setattr(o, "hide_render", t < 3.9) for o in cand] and None)      # 硬幣特寫時別搶戲；鏡頭離開後才放上桌
    c = h + Vector((-.15, 0, .42))
    for t, dist, up in ((0, .46, 0), (.6, .50, 0), (1.2, .80, .05), (1.8, 1.35, .15), (LAND, 2.2, .45)):
        q = coin(min(t, LAND - .001))[0]                             # 跟著硬幣往下，同時往後退：大變小
        st.look(t, q + Vector((-.05 * dist, -dist, up)), q + Vector((0, 0, .06 * dist)), 50, 0)
    st.look(3.35, h + Vector((-.25, -3.5, .1)), c - Vector((.03, 0, .12)), 50, 0, on=h)
    st.look(4.35, h + Vector((.15, -5.3, .1)), c - Vector((.74, 0, .10)), 50, 1, on=(a, 1.1, 6.5))
    st.look(6.9, h + Vector((.10, -4.9, .1)), c - Vector((.80, 0, .10)), 50, 1, on=(a, 1.1, 6.5))
    # 不切：鏡頭從朋友橫移到旁邊的小菜（側臉襯著亮牆），他低頭看著面前的蠟燭
    D3 = lambda d: (lambda: s3.xiao_cai(x, 2.5, -1.2, turn=10, droop=d, scale=.84, lift=.05 * (1 - d)))
    st.hold(x, 7.0); st.pose(x, 8.3, D3(.0)); st.hold(x, 9.3); st.pose(x, 10.4, D3(.5)); st.hold(x, 12.7)
    for k_ in range(6):
        st.pose(cap, 7.7 + k_ * .9, C(0, (5, -4)[k_ % 2], (.35, .0)[k_ % 2]))
        st.pose(lady, 7.6 + k_ * .95, L(0, (-4, 5)[k_ % 2], (.0, .3)[k_ % 2]))
    st.talk(cap, (5.75, 6.9), (8.2, 9.3), (10.6, 12.0)); st.talk(lady, (.3, 1.8), (2.4, 4.9), (7.2, 8.2), (9.3, 10.6))
    st.talk(x, (9.6, 11.4), loud=.6)
    at_pose(st, x, -1)
    k = spot(x)
    st.look(7.4, (1.3, -7.0, 6.2), (.9, -.6, 6.2), 46, 0, on=(1.2, -.8, 6.3))
    st.look(8.9, k + Vector((-.55, -6.3, -.3)), k + Vector((-.55, 0, -.55)), 44, 0, on=k)
    st.look(11.5, k + Vector((-.65, -5.5, -.2)), k + Vector((-.60, 0, -.60)), 44, 0, on=k)
    fl = Vector((1.80, -2.3, TOP + .98))
    st.look(12.65, fl + Vector((.05, -.42, 0)), fl, 44, 0)

    def light(t):
        c = bpy.context.scene.camera.location
        return Vector((h.x, -6, 6)).lerp(behind(c, k), sm(t, 7.2, 8.5)) if t < 11.5 else behind((k.x - .65, k.y - 5.5, 6), k)
    st.light = light
    st.fstop = lambda t: .16 + .5 * sm(t, 1.6, 2.4) * (1 - sm(t, 3.4, 4.2))      # 落手時手指也要清楚


def shot3(st):
    m, x = sb.load()
    cap, cloak = s3.cast(m, "cap", "cloak")
    s3.gone(m)
    s3.arena()
    C = lambda d: (lambda: s3.xiao_cai(x, 3.0, .6, turn=8, droop=d, scale=.8, lift=.35 * (1 - d / .55)))
    st.pose(x, 0, C(0.0)); st.hold(x, 1.2); st.pose(x, 2.6, C(.55)); st.hold(x, 5.5)
    F = s3.folk
    A = lambda hz, l: (lambda: F(cap, -3.4, -2.4, True, lean=l, hand=(1.2, hz), turn=-40))
    st.pose(cap, 0, A(1.0, 4)); st.pose(cap, .5, A(1.7, -4)); st.pose(cap, 1.0, A(1.1, -6))
    sway(st, cap, 5.5, A(.8, 4), A(1.3, -4), .9, 1.9)
    sway(st, cloak, 5.5, lambda: F(cloak, -1.5, -4.7, True, .84, hand=(1.1, .8), turn=150), lambda: F(cloak, -1.5, -4.7, True, .84, lean=8, hand=(1.2, 1.3), turn=150), 1.0)
    st.talk(cap, (.1, 1.4), (2.2, 3.4)); st.talk(cloak, (1.5, 2.4), (3.4, 5.4))
    s3.candle(-2.0, -2.9); s3.mug(1.5, -.2)
    at_pose(st, x, 0)
    k = spot(x)
    st.look(0, k + Vector((.08, .22, 0)), k + Vector((-.25, -.8, 0)), 40, 0)
    st.look(.9, (4.2, 4.2, 5.9), (2.2, -.4, 6.5), 40, 1, on=(3.0, .6, 6))
    st.look(2.4, (4.6, 5.6, 6.3), (1.3, -.9, 6.8), 39, 0, on=(3.0, .6, 6))
    st.look(4.4, (4.7, 6.8, 8.1), (.5, -1.4, 6.6), 31, -1, on=(3.0, .6, 6))
    w = wall(238, 12.75, 7.45)
    st.look(5.45, wall(238, 11.3, 7.45), w, 36, 0)
    st.light = lambda t: Vector((5.2, 8.6, 6))


def wall(deg, r, z):
    a = math.radians(deg)
    return Vector((s3.CENTER.x + r * math.cos(a), s3.CENTER.y + r * math.sin(a), z))


HAT = .95                                               # 頭中心到帽筒中心


def shot4(st):
    m, x = sb.load()
    cap, lady, youth = s3.cast(m, "cap", "lady", "youth")
    s3.gone(x)
    s3.arena()
    F = s3.folk
    D = lambda o, l=0: (lambda: s3.uncle_da(m, .5, .2, offer=o, lean=l))
    st.pose(m, 0, D(-.4)); st.hold(m, 4.9); st.pose(m, 6.0, D(.75, 3)); st.pose(m, 7.4, D(.6, 4)); st.hold(m, 9)
    sway(st, cap, 2.6, lambda: F(cap, -3.0, -1.3, True, lean=6, hand=(1.4, 1.2), turn=8), lambda: F(cap, -3.0, -1.3, True, lean=-4, hand=(1.3, .7), turn=8), .9)
    st.pose(cap, 5.0, lambda: F(cap, -3.0, -1.3, True, lean=2, turn=8)); st.pose(cap, 6.2, lambda: F(cap, -3.0, -1.3, True, lean=9, turn=8))
    sway(st, lady, 2.8, lambda: F(lady, -1.7, .8, False, .78, lean=6, hand=(1.2, 1.1), turn=8), lambda: F(lady, -1.7, .8, False, .78, lean=-5, hand=(1.2, .6), turn=8), .8)
    st.hold(lady, 5.1); st.pose(lady, 5.8, lambda: F(lady, -1.7, .8, True, .78, lean=6, turn=20))
    st.pose(youth, 0, lambda: F(youth, 3.0, -.6, True, .79, lean=2, turn=0)); st.hold(youth, 5.2)
    st.pose(youth, 6.0, lambda: F(youth, 3.0, -.6, False, .79, lean=7, turn=8))
    st.talk(cap, (0, 2.4)); st.talk(lady, (.8, 3.3)); st.talk(youth, (2.0, 4.0)); st.talk(m, (5.5, 5.9), (6.2, 8.5))
    s3.mug(-1.6, -3.2, turn=30); s3.mug(-.3, -2.6, turn=30, kind="goblet"); s3.candle(-2.9, -3.0)
    fl = Vector((-2.9, -3.0, TOP + .98))                                  # 窗戶的光變成桌上的燭火，從燭火退出來
    st.look(0, fl + Vector((-.06, -.42, 0)), fl, 44, 0)
    st.look(.35, fl + Vector((-.25, -1.0, .02)), fl + Vector((.1, 0, .15)), 42, 0)
    st.look(1.5, (-5.0, -7.2, 4.7), (-2.6, -.4, 6.3), 36, 1, on=(-2.6, -.6, 6))
    st.light = lambda t: Vector((-5, -7.2, 5)).lerp(Vector((0, -8, 5)), sm(t, 1.5, 6))
    st.look(3.6, (-2.2, -8.6, 4.4), (-.7, 0, 6.8), 38, 1, on=(.4, 0, 6.5))
    st.look(6.0, (-1.0, -7.8, 4.5), (-.25, 0, 6.85), 40, 1, on=(.4, 0, 6.5))
    st.look(8.3, (-.1, -5.3, 5.2), (.25, 0, 6.5), 40, 0, on=(.4, 0, 6.5))
    at_pose(st, m, -1)
    hat = spot(m) + Vector((.04, 0, HAT))
    st.look(8.92, hat + Vector((0, -.42, 0)), hat, 40, 0)                 # 鑽進高帽


def shot5(st):
    """5 接 6：一鏡到底。從披風的黑裡退出來，環繞整桌，停在手上。"""
    m, x = sb.load()
    cap, lady, youth, cloak = s3.cast(m, "cap", "lady", "youth", "cloak")
    s3.arena(.80)
    F = s3.folk

    def da():
        s3.uncle_da(m, .15, .25, offer=1.0, turn=24)
        raise_wrist(m)
    st.pose(m, 0, da)
    h = m.matrix_world @ m.pose.bones["hand.L"].tail
    grips(st, m, [(0, "pinch"), (4.0, "pinch"), (4.8, "fist"), (5.3, "fist"), (6.2, "open")], (4.0, 4.75))
    for r, fn in ((cap, lambda k: F(cap, -3.35 + .3 * k, -1.3, True, lean=13 * k, hand=(1.2, .5), turn=10)),
                  (lady, lambda k: F(lady, -2.1 + .2 * k, .75, True, .78, lean=11 * k, hand=(1.1, .55), turn=30)),
                  (youth, lambda k: F(youth, 3.2 - .3 * k, -1.0, False, .79, lean=12 * k, hand=(1.2, .55), turn=8)),
                  (cloak, lambda k: F(cloak, -3.2 + .1 * k, -4.4, True, .84, lean=9 * k, hand=(1.1, .5), turn=-50))):
        st.pose(r, .4, lambda: fn(0)); st.pose(r, 2.6, lambda: fn(1))
    st.pose(x, .4, lambda: s3.xiao_cai(x, 3.1, -4.4, turn=-52)); st.pose(x, 2.6, lambda: s3.xiao_cai(x, 2.9, -4.2, turn=-52))
    s3.candle(1.9, -1.9); s3.mug(-1.9, -2.2, turn=190); s3.mug(1.2, -3.0, turn=20)
    on = (.0, .1, 6.2)
    hat = spot(m) + Vector((.04, 0, HAT))
    st.look(0, hat + Vector((.10, .40, 0)), hat + Vector((0, -.6, 0)), 34, 0)       # 從高帽後面升起來
    st.look(.30, hat + Vector((.35, 1.7, .35)), hat + Vector((0, -.6, -.25)), 33, 0)
    P = lambda a, r, z: (s3.CENTER.x + r * math.sin(math.radians(a)), s3.CENTER.y - r * math.cos(math.radians(a)), z)
    st.look(.9, P(150, 7.4, 6.8), (0, -1.0, 6.1), 32, -3, on)
    st.look(1.8, P(104, 8.0, 6.3), (0, -.9, 6.1), 32, -2, on)
    st.look(2.7, P(50, 7.8, 5.7), (0, -.6, 6.2), 34, 0, on)
    st.look(4.0, h + Vector((.1, -4.5, -.2)), h + Vector((.1, 0, .40)), 46, 0, h)
    st.look(6.7, h + Vector((-.25, -4.0, -.25)), h + Vector((.08, 0, .38)), 50, 0, h)
    at_pose(st, lady, -1)
    k = spot(lady)
    st.light = lambda t: bpy.context.scene.camera.location.lerp(Vector((.8, -9, 5)), sm(t, 4.2, 6.2))
    st.look(7.42, k + Vector((-.30, -2.10, -.85)), k + Vector((.18, 0, -.10)), 42, 0)
    st.fstop = lambda t: .16 + .5 * sm(t, 6.8, 7.3)


def shot7(st):
    m, x = sb.load()
    cap, lady, youth = s3.cast(m, "cap", "lady", "youth")
    s3.arena()
    F = s3.folk
    st.pose(m, 0, lambda: (s3.uncle_da(m, .15, .25, offer=1.0, turn=24), raise_wrist(m)))
    grips(st, m, [(0, "open")])
    calm = {cap: lambda: F(cap, -3.05, -1.3, True, lean=13, hand=(1.2, .5), turn=10), lady: lambda: F(lady, -1.9, .75, True, .78, lean=11, hand=(1.1, .55), turn=30),
            youth: lambda: F(youth, 2.2, 1.2, False, .79, lean=12, hand=(1.2, .55), turn=16)}
    wild = {cap: lambda: F(cap, -3.3, -1.3, True, lean=-11, hand=(1.1, 3.5), other=(.1, 3.7), turn=10), lady: lambda: F(lady, -2.1, .75, True, .78, lean=-9, hand=(.75, 2.9), other=(.45, 2.7), turn=30),
            youth: lambda: F(youth, 2.4, 1.2, False, .79, lean=-11, hand=(.9, 3.7), other=(-.2, 3.6), turn=16)}
    for i, r in enumerate(calm):
        st.pose(r, .32 + .07 * i, calm[r]); st.pose(r, .64 + .07 * i, wild[r])
        for k in range(1, 7):
            st.pose(r, .64 + .07 * i + k * .42, (lambda q=r, j=k: (wild[q]() if j % 2 == 0 else (wild[q](), setattr(q, "matrix_world", Matrix.Translation((0, 0, .10)) @ q.matrix_world)))))
        st.talk(r, (.75, 3.0), loud=1.15)
    st.pose(x, 0, lambda: s3.xiao_cai(x, 3.7, -1.9, turn=-14, scale=.78)); st.hold(x, 2.3)
    st.pose(x, 3.0, lambda: s3.xiao_cai(x, 3.75, -1.9, turn=-14, scale=.78, lift=.28)); st.hold(x, 5.5)
    st.talk(x, (3.4, 5.1), loud=.8)
    s3.candle(1.4, -1.2); s3.mug(-1.6, -2.0, TOP + .2, tilt=-88, turn=170); s3.mug(2.2, -2.7, turn=20)
    at_pose(st, lady, 0)
    k = spot(lady)
    st.look(0, k + Vector((-.30, -2.10, -.85)), k + Vector((.18, 0, -.10)), 42, 0)
    for t in (.38, .48):                                             # 停住看他張嘴，再猛拉開
        st.look(t, k + Vector((-.30, -2.10 - .1 * t, -.85)), k + Vector((.18, 0, -.10)), 42, 0)
    st.fstop = lambda t: .66 - .5 * sm(t, .5, 1.0)
    st.extra.append(lambda t: faces.mouth(lady, .95 * sm(t, .04, .22)) if t < .75 else None)
    st.look(1.0, (-.3, -12.4, 5.2), (0, 0, 7.0), 36, 2, on=(0, 0, 6))
    st.look(2.1, (.2, -12.0, 5.1), (.35, 0, 6.9), 36, 1, on=(0, 0, 6))
    st.look(3.3, (1.6, -8.4, 5.3), (3.2, -1.6, 6.3), 42, 0, on=(3.7, -1.9, 6))
    st.look(4.9, (1.9, -7.4, 5.4), (3.2, -1.6, 6.35), 43, 0, on=(3.7, -1.9, 6))
    L = lampc(Vector((5.4, 2.6, 9.3)))                  # 鑽進吊燈
    st.look(5.45, L + Vector((-.1, -.62, 0)), L, 46, 0)
    st.light = lambda t: Vector((.8, -9, 5))


def lampc(near):
    """離某點最近的燈罩中心（發光的那塊）。"""
    best = None
    for o in bpy.data.objects:
        if o.type == "MESH" and o.name.split(".")[0] == "lamp":
            c = sum((o.matrix_world @ Vector(q) for q in o.bound_box), Vector()) / 8
            if best is None or (c - near).length < (best - near).length:
                best = c
    return best


STEP = 1.15


def night(st, x0, stop):
    m, x = sb.load()
    s3.grove()
    before = set(bpy.data.objects)
    sb.POSE = 1
    s3.walkers(m, x)
    lamp = [o for o in set(bpy.data.objects) - before if o.type == "MESH"]
    legs = {}
    for r in (m, x):
        legs[r.name] = [None, {b.name: b.matrix_basis.copy() for b in r.pose.bones}, r.matrix_world.copy()]
    b2 = set(bpy.data.objects)
    sb.POSE = 0
    s3.walkers(m, x)
    for o in set(bpy.data.objects) - b2:
        bpy.data.objects.remove(o)
    for r in (m, x):
        legs[r.name][0] = {b.name: b.matrix_basis.copy() for b in r.pose.bones}
    sb.POSE = 1
    y = -.4
    at = lambda dx, dz: s3.px(2.35 + dx * .7, y, 3.08 + dz * .7)
    sb.arm(x, "L", at(-.55, .7), at(-.95, 0), at(-1.0, -.3), y)
    sb.arm(x, "R", at(.55, .7), at(.4, -.2), depth=y)
    arms = {n: x.pose.bones[n].matrix_basis.copy() for n in ("upperarm.L", "forearm.L", "hand.L", "upperarm.R", "forearm.R")}
    for k in (0, 1):
        legs[x.name][k].update(arms)

    def go(t):
        w = min(t, stop)
        slow = 0 if stop <= 0 else w - .5 * max(0, (w - (stop - .8))) ** 2 / .8      # 停下來前放慢
        m_ = .5 - .5 * math.cos(math.pi * slow / STEP) if stop > 0 else .5
        if stop > 0:
            m_ += (.5 - m_) * sm(t, stop - .5, stop + .3)
        dx = x0 - 1.45 * slow
        for r in (m, x):
            a, b, W = legs[r.name]
            for n in a:
                if n != "jaw":
                    r.pose.bones[n].matrix_basis = a[n].lerp(b[n], m_)
            r.matrix_world = Matrix.Translation((dx, 0, .05 * math.sin(math.pi * slow / STEP * 2))) @ W
        for o in lamp:
            o.location.x = dx
        bpy.context.view_layer.update()
        st.dx = dx
    st.go, st.lamp, st.legs = go, lamp, legs
    return m, x


def shot8(st):
    m, x = night(st, 5.0, 7.0)
    for o in list(bpy.data.objects):                    # 停下來之後，鏡頭和人之間不能有樹
        if o.name.startswith("scroll_tree"):
            c = sum((o.matrix_world @ Vector(q) for q in o.bound_box), Vector()) / 8
            if -22 < c.x < -4 and c.y < 0:
                bpy.data.objects.remove(o)
    st.clear_trees = True
    st.extra.append(st.go)
    st.talk(x, (1.7, 3.8), (6.9, 8.0)); st.talk(m, (4.3, 6.4), (8.5, 11.6))
    st.follow = True
    L = lampc(Vector((-2.5, 0, 4)))
    st.look(0, L + Vector((-.1, -.60, 0)), L, 46, 0)
    st.look(1.5, (-3.4, -14.5, 3.0), (.2, 0, 6.2), 40, 1, on=(.7, 0, 5))
    st.look(4.0, (-1.4, -12.5, 3.3), (.5, 0, 5.9), 40, 0, on=(.7, 0, 5))
    st.look(7.2, (-7.2, -8.0, 3.2), (.6, 0, 5.8), 38, -1, on=(.7, 0, 5))
    st.look(11.0, (-8.0, -6.8, 3.6), (.8, 0, 5.8), 40, 0, on=(.7, 0, 5))
    st.look(11.95, L + Vector((-.45, -.42, 0)), L, 46, 0)


def shot9(st):
    m, x = night(st, 0.0, 0)
    for o in list(bpy.data.objects):
        if o.name.startswith("scroll_tree"):
            c = sum((Vector(q) for q in o.bound_box), Vector()) / 8
            if c.y < -5 and abs(c.x) < 9:
                bpy.data.objects.remove(o)
    base = {}

    def lean(t):
        st.go(t)
        k = sm(t, 4.7, 6.2)
        W = x.matrix_world
        hip = W @ x.data.bones["pelvis"].head_local
        x.matrix_world = Matrix.Translation((-.62 * k, 0, 0)) @ Matrix.Translation(hip) @ Matrix.Rotation(math.radians(-11 * k), 4, "Y") @ Matrix.Translation(-hip) @ W
        bpy.context.view_layer.update()
    st.extra.append(lean)
    st.talk(m, (.4, 2.5), (3.1, 6.2), loud=.6)
    st.look(0, (1.4, -10.5, 2.4), (.6, 0, 5.5), 190, 0, on=(.7, 0, 5))
    st.look(1.2, (1.4, -10.8, 2.4), (.6, 0, 5.5), 52, 0, on=(.7, 0, 5))
    st.look(2.0, (1.5, -11.6, 2.5), (.58, 0, 5.7), 40, 0, on=(.7, 0, 5))
    st.look(7.5, (2.6, -19.0, 4.2), (.2, 0, 8.3), 38, 0, on=(.7, 0, 5))


def shot11(st):
    """第二段一鏡到底：燭光 → 達叔開口 → 繞到桌子另一側 → 攤開、握起、不見 → 拉開看全場 → 從小菜身邊滑過 → 身後的窗戶，窗外有一盞提燈。"""
    m, x = sb.load()
    cap, lady, youth = s3.cast(m, "cap", "lady", "youth")
    WIN = 58                                                            # 小菜身後的窗；窗外掛著一盞提燈
    s3.arena(.92, ((112, 1.0), (238, .8), (WIN, 1.0)), ((-5.2, 3.4, 8.8), (6.0, -7.0, 8.7), (-5.6, -6.8, 9.2)))
    MO = wall(WIN, 12.90, 6.75)
    old = set(bpy.data.objects)
    s3.hanging(MO.x, MO.y, MO.z - .28, MO.z + 1.6)
    bpy.context.view_layer.update()
    away = Vector((math.cos(math.radians(WIN)), math.sin(math.radians(WIN)), 0))
    for o in set(bpy.data.objects) - old:                               # 壓扁貼在窗格後面，看起來就在窗外
        W = o.matrix_world.copy()
        back = W.inverted()
        for v in o.data.vertices:
            q = W @ v.co
            v.co = back @ (q - away * ((q - MO).dot(away) * .88))
    F = s3.folk
    T5, T7 = 9.0, 16.3
    D = lambda o, l=0, tu=0: (lambda: s3.uncle_da(m, .15, .25, offer=o, lean=l, turn=tu))
    st.pose(m, 0, D(-.4)); st.hold(m, 4.9); st.pose(m, 6.0, D(.75, 3)); st.pose(m, 7.4, D(.6, 4)); st.hold(m, 9.2)

    show = palm_up(m, lambda: s3.uncle_da(m, .15, .25, offer=1.0, turn=24))
    st.pose(m, 10.4, show); st.hold(m, 22.3)
    h = m.matrix_world @ m.pose.bones["hand.L"].tail
    pc, n0, _ = palm_of(m)
    c0 = pc + n0 * .085 + Vector((0, -.05, 0))
    parts = s3.coin_solid(c0)
    H = m.pose.bones["hand.L"]
    G0 = (m.matrix_world @ H.matrix).inverted()
    lay = Matrix.Translation(c0) @ Vector((0, -1, 0)).rotation_difference(n0).to_matrix().to_4x4() @ Matrix.Translation(-c0)

    def trick(t):
        """跟小菜同一招：手打開，硬幣躺在掌心；握起；再打開，沒了。硬幣固定在手掌上，不會穿過手指。"""
        plan = [(0, "relax"), (9.2, "relax"), (9.8, "fist"), (10.9, "fist"), (11.4, "open"), (13.5, "open"), (13.95, "fist"), (14.7, "fist"), (15.2, "open")]
        i = next((j for j, q in enumerate(plan) if q[0] >= t), len(plan))
        if i in (0, len(plan)):
            faces.grip(m, plan[0 if i == 0 else -1][1])
        else:
            a, b = plan[i - 1], plan[i]
            faces.grip(m, a[1], other=b[1], mix=sm(t, a[0], b[0]))
        G = m.matrix_world @ H.matrix @ G0
        near = .30 + .25 * sm(t, 12.2, 13.0)
        for o in parts:
            if "glow" in o.name:
                o.matrix_world = Matrix.Translation(G @ c0) @ Matrix.Scale(near, 4) @ Matrix.Translation(-c0)
            else:
                o.matrix_world = G @ lay
            o.hide_render = not 11.1 <= t < 13.78
    st.extra.append(trick)
    # 朋友：聊天 → 安靜轉向達叔 → 放下酒杯往前靠 → 嚇到
    sway(st, cap, 2.6, lambda: F(cap, -3.05, -1.3, True, lean=6, hand=(1.4, 1.2), turn=8), lambda: F(cap, -3.05, -1.3, True, lean=-4, hand=(1.3, .7), turn=8), .9)
    st.pose(cap, 5.0, lambda: F(cap, -3.05, -1.3, True, lean=2, turn=8)); st.pose(cap, 6.2, lambda: F(cap, -3.05, -1.3, True, lean=6, turn=10))
    sway(st, lady, 2.8, lambda: F(lady, -2.75, .95, False, .78, lean=6, hand=(1.2, 1.1), turn=8), lambda: F(lady, -2.75, .95, False, .78, lean=-5, hand=(1.2, .6), turn=8), .8)
    st.hold(lady, 5.1); st.pose(lady, 5.8, lambda: F(lady, -2.75, .95, True, .78, lean=3, turn=30))
    st.pose(youth, 0, lambda: F(youth, 2.3, 1.2, False, .79, lean=2, turn=16)); st.hold(youth, 6)
    lean = {cap: lambda: F(cap, -3.05, -1.3, True, lean=13, hand=(1.2, .5), turn=10), lady: lambda: F(lady, -2.75, .95, True, .78, lean=5, hand=(1.1, .55), turn=30),
            youth: lambda: F(youth, 2.3, 1.2, False, .79, lean=12, hand=(1.2, .55), turn=16)}
    wild = {cap: lambda: F(cap, -3.3, -1.3, True, lean=-11, hand=(1.1, 3.5), other=(.1, 3.7), turn=10), lady: lambda: F(lady, -2.6, .95, True, .78, lean=-9, hand=(.75, 2.9), other=(.45, 2.7), turn=30),
            youth: lambda: F(youth, 2.4, 1.2, False, .79, lean=-11, hand=(.9, 3.7), other=(-.2, 3.6), turn=16)}
    for i, r in enumerate(lean):
        st.hold(r, 9.4 + .2 * i); st.pose(r, 11.6 + .2 * i, lean[r]); st.hold(r, T7 + .10 + .08 * i)
        st.pose(r, T7 + .46 + .08 * i, wild[r])
        for k in range(1, 11):
            st.pose(r, T7 + .46 + .08 * i + k * .42, (lambda q=r, j=k: (wild[q](), j % 2 and setattr(q, "matrix_world", Matrix.Translation((0, 0, .10)) @ q.matrix_world))))
    st.talk(cap, (0, 2.4), (T7 + .1, T7 + 3), loud=1.1); st.talk(lady, (.8, 3.3), (T7 + .1, T7 + 3), loud=1.1)
    st.talk(youth, (2.0, 4.0), (T7 + .1, T7 + 3), loud=1.1); st.talk(m, (5.5, 5.9), (6.2, 8.5))
    X = lambda l: (lambda: s3.xiao_cai(x, 3.7, -1.9, turn=-14, scale=.78, lift=l))
    st.pose(x, 0, X(.0)); st.hold(x, T7 + 2.3); st.pose(x, T7 + 3.0, X(.28)); st.hold(x, 22.3)
    st.talk(x, (T7 + 3.4, T7 + 5.1), loud=.8)
    s3.candle(.55, -2.9); s3.mug(-1.6, -3.2, turn=30); s3.mug(-.5, -3.0, turn=30, kind="goblet"); s3.mug(2.2, -2.7, turn=20)
    # 攝影機
    fl = Vector((.55, -2.9, TOP + .98))                                  # 蠟燭就在達叔面前
    face = Vector((.1, .2, 6.6))
    P = lambda a, r, z: Vector((s3.CENTER.x + r * math.sin(math.radians(a)), s3.CENTER.y - r * math.cos(math.radians(a)), z))
    st.look(0, fl + Vector((.06, -.42, 0)), fl, 44, 0)
    st.look(.40, fl + Vector((.30, -1.2, .05)), fl + Vector((-.10, 0, .25)), 43, 0)
    st.look(1.7, P(33, 6.6, 4.9), (-.35, 0, 6.3), 38, 1, on=face)
    st.look(5.5, P(30, 6.2, 4.9), (-.35, 0, 6.5), 39, 1, on=face)
    st.look(8.7, P(24, 5.7, 5.1), (-.35, 0, 6.5), 40, 0, on=face)
    st.look(10.6, P(-8, 6.4, 5.6), (-.5, -.2, 6.3), 36, -1, on=face)          # 只繞到對面，不轉圈
    st.look(12.4, h + Vector((-.60, -4.4, .30)), h + Vector((.20, 0, .25)), 48, 0, h)
    st.look(T7 - .05, h + Vector((-.70, -3.5, .22)), h + Vector((.08, 0, .22)), 50, 0, h)
    st.look(T7 + .95, (-.3, -12.2, 5.2), (0, 0, 7.0), 36, 0, on=(0, 0, 6))             # 直接拉開
    st.look(T7 + 2.1, (0, -12.0, 5.1), (.35, 0, 6.9), 36, 1, on=(0, 0, 6))
    at_pose(st, x, -1)
    k = spot(x)
    side = Vector((1.05, 0, .12))                                           # 從他腦後的肩膀旁邊滑過去，不碰到人
    d = (MO - k - side).normalized()
    line = lambda q: k + side + d * q
    st.look(T7 + 3.3, line(-6.4), line(0) + Vector((-.55, 0, -.1)), 42, 0, on=k)
    st.look(T7 + 4.9, line(-5.2), line(0) + Vector((-.45, 0, -.05)), 43, 0, on=k)
    st.look(T7 + 5.40, line(-.2), line(6), 43, 0)
    st.look(T7 + 5.95, MO - d * .75, MO, 46, 0)

    def light(t):
        c = bpy.context.scene.camera.location
        if t < 8.7:
            return behind(P(29, 6.0, 5), face)
        if t < T7 + 2:
            return behind(P(29, 6.0, 5), face).lerp(c, sm(t, 8.7, 10.2))
        return c.lerp(behind(line(-5), k + side * .5), sm(t, T7 + 2.0, T7 + 3.2)) if t < T7 + 4.9 else behind(line(-5), k + side * .5)
    st.light = light


def shot12(st):
    """第三段一鏡到底：提燈 → 夜路 → 達叔回頭、轉身，邊比邊講 → 小菜恍然大悟 → 月亮下拉遠。"""
    m, x = night(st, .9, 4.0)
    for o in list(bpy.data.objects):                                    # 停下來之後，鏡頭和人之間不能有樹
        if o.name.startswith("scroll_tree"):
            c = sum((o.matrix_world @ Vector(q) for q in o.bound_box), Vector()) / 8
            if (-22 < c.x < 5 and c.y < 0) or math.hypot(c.x + 5.4, c.y - 11.5) < 6:      # 還有擋在月亮前面那棵
                bpy.data.objects.remove(o)
    st.clear_trees = True

    # 手勢庫：在還沒走動、沒轉身的位置擺好，記下骨頭角度。往前＝面向的方向
    base = {m.name: (m, -.9, 0, 3.72, .86), x.name: (x, 2.35, -.4, 3.08, .70)}
    lib = {}

    def pose(name, rig, nod, R=None, L=None):
        r, cx, y, z, k = base[rig.name]
        A, B, W = st.legs[r.name]
        for n in A:
            if n != "jaw":
                r.pose.bones[n].matrix_basis = A[n].lerp(B[n], .5)
        r.matrix_world = W
        bpy.context.view_layer.update()
        at = lambda f, h: s3.px(cx - f * k, y, z + h * k)
        sb.aim(r, "head", *at(nod, 3.45), y)
        for sd, q in (("R", R), ("L", L)):
            if q:
                sb.arm(r, sd, *(at(*p) for p in q), y)
        lib[name] = {n: r.pose.bones[n].matrix_basis.copy() for n in ("head", "upperarm.R", "forearm.R", "hand.R", "upperarm.L", "forearm.L", "hand.L")}
    down = ((-.45, .75), (-.10, .05), (.05, -.25))
    pose("m_rest", m, .10, down)
    pose("m_ask", m, .30, ((.45, .95), (1.10, 1.55), (1.45, 1.75)))             # 攤手問
    pose("m_back", m, .00, ((.50, 1.05), (1.15, 1.75), (1.40, 2.10)))             # 手一抬：「對啊」
    pose("m_cut", m, .42, ((.35, .75), (1.05, .72), (1.40, .55)))               # 手往下一放：「你就變完了」
    pose("m_heart", m, .34, ((.25, .72), (.30, 1.45), (.05, 1.70)))             # 手按胸口：「心裡」
    pose("m_give", m, .26, ((.60, 1.10), (1.35, 1.60), (1.70, 1.85)))           # 往小菜遞出去：「建立期待」
    pose("m_wide", m, -.02, ((.55, 1.40), (1.15, 2.15), (1.30, 2.55)))          # 手張開舉高：「觀眾有了期待」
    pose("m_come", m, .30, ((.50, .85), (.85, 1.35), (.50, 1.50)))              # 往自己這邊收：「靠過來」
    pose("m_nod", m, .62, down)
    hang = ((.45, .75), (.65, .05), (.68, -.28))
    pose("x_up", x, .00, down, hang)
    pose("x_ask", x, -.05, down, ((.50, .90), (1.00, 1.20), (1.25, 1.40)))
    pose("x_low", x, .85, down, hang)
    pose("x_think", x, .38, down, ((.45, .85), (.55, 1.75), (.42, 2.10)))       # 手摸下巴想
    pose("x_aha", x, -.35, ((-.55, .95), (-.95, 1.35), (-1.05, 1.65)), ((.60, 1.15), (.85, 2.05), (.90, 2.45)))    # 頭一抬，手舉起來
    pose("x_nod", x, .62, down, ((.55, .95), (.90, 1.55), (.95, 1.95)))
    pose("x_ok", x, .02, down, ((.55, .95), (.90, 1.60), (.95, 2.00)))
    plan = {m.name: [(4.6, None), (5.2, "m_ask"), (6.3, "m_ask"), (7.0, "m_rest"), (8.3, "m_rest"), (8.7, "m_back"), (9.9, "m_back"), (10.4, "m_cut"), (11.5, "m_cut"),
                     (12.2, "m_rest"), (12.8, "m_heart"), (13.5, "m_heart"), (14.1, "m_give"), (14.8, "m_give"), (15.4, "m_wide"), (16.3, "m_wide"), (17.1, "m_come"), (18.3, "m_come"), (19.0, "m_rest"), (19.9, "m_rest"), (20.2, "m_nod"), (20.6, "m_rest"), (22, "m_rest")],
            x.name: [(1.6, None), (2.1, "x_ask"), (3.6, "x_ask"), (4.5, "x_up"), (6.6, "x_up"), (7.2, "x_low"), (8.4, "x_low"), (8.9, "x_up"), (10.4, "x_up"), (11.1, "x_low"), (12.1, "x_low"),
                     (12.8, "x_up"), (14.4, "x_up"), (15.2, "x_think"), (18.2, "x_think"), (18.5, "x_aha"), (19.2, "x_aha"), (19.5, "x_nod"), (19.8, "x_ok"), (20.1, "x_nod"), (20.45, "x_ok"), (22, "x_ok")]}
    tilt = {m.name: [(4.6, 0), (5.3, 5), (6.6, 0), (8.7, -4), (10.4, 5), (12.2, 0), (14.1, 7), (15.4, -4), (17.1, 3), (19.0, 0), (22, 0)],
            x.name: [(6.6, 0), (7.3, 4), (8.9, 0), (16.4, 0), (17.9, 11), (18.2, 11), (18.5, -6), (19.5, 3), (20.4, 0), (22, 0)]}
    THIGH = ("thigh.L", "thigh.R", "shin.L", "shin.R")
    lamp = {}

    def between(keys, t):
        i = next((j for j, q in enumerate(keys) if q[0] >= t), len(keys) - 1)
        a, b = keys[max(i - 1, 0)], keys[i]
        return a[1], b[1], sm(t, a[0], b[0]) if b[0] > a[0] else 1.0

    def turn_at(t):
        return 180 * sm(t, 3.85, 5.55) + 5 * math.sin(math.pi * sm(t, 5.2, 6.2))

    def act(t):
        st.go(t)
        for r in (m, x):
            a, b, k = between(plan[r.name], t)
            for n in lib["m_rest"]:
                pb = r.pose.bones[n]
                if r is m and n.endswith(".L"):                         # 左手一直提著燈
                    continue
                p = lib[a][n] if a else pb.matrix_basis.copy()
                q = lib[b][n] if b else pb.matrix_basis.copy()
                pb.matrix_basis = p.lerp(q, k)
        # 轉身：頭先回過來，身體再跟上，腳踏兩步
        w = sm(t, 3.8, 4.2) * (1 - sm(t, 5.2, 5.7))
        if w > 0:
            A, B, _ = st.legs[m.name]
            mm = .5 + .42 * w * math.sin(math.tau * (t - 3.8) / .95)
            for n in THIGH:
                m.pose.bones[n].matrix_basis = A[n].lerp(B[n], mm)
        th = turn_at(t)
        hip = m.matrix_world @ m.data.bones["pelvis"].head_local
        R = Matrix.Translation(hip) @ Matrix.Rotation(math.radians(th), 4, "Z") @ Matrix.Translation(-hip)
        bob = Matrix.Translation((0, 0, .05 * w * abs(math.sin(math.tau * (t - 3.8) / .95)) - .05 * w))
        R = bob @ R
        m.matrix_world = R @ m.matrix_world
        bpy.context.view_layer.update()
        lead = min(max(180 * sm(t, 3.45, 4.8) - th, 0), 58)
        if lead > .5:
            pb = m.pose.bones["head"]
            G = m.matrix_world @ pb.matrix
            c = G.translation
            pb.matrix = m.matrix_world.inverted() @ Matrix.Translation(c) @ Matrix.Rotation(math.radians(lead), 4, "Z") @ Matrix.Translation(-c) @ G
            bpy.context.view_layer.update()
        hand = m.matrix_world @ m.pose.bones["hand.L"].tail
        T = Matrix.Identity(4)
        for r in (m, x):                                                # 說話時身體前傾、後仰（燈不跟著歪，只跟著手移動）
            a, b, k = between(tilt[r.name], t)
            g = a + (b - a) * k
            f = -1 if r is x or th < 90 else 1
            h_ = r.matrix_world @ r.data.bones["pelvis"].head_local
            Q = Matrix.Translation(h_) @ Matrix.Rotation(math.radians(f * g), 4, "Y") @ Matrix.Translation(-h_)
            up = Vector((0, 0, 0))
            if r is x:
                up = Vector((-.34 * sm(t, 16.5, 17.8), 0, .10 * math.sin(math.pi * min(max((t - 18.3) / .35, 0), 1))))
            else:
                T = Matrix.Translation(Q @ hand - hand)
            r.matrix_world = Matrix.Translation(up) @ Q @ r.matrix_world
        bpy.context.view_layer.update()
        # 提燈：轉身時慢半拍，停下來再晃幾下
        s_ = sm(t, 3.85, 5.55)
        sw = -13 * math.sin(math.pi * s_) if s_ < 1 else 0
        if t > 5.0:
            sw += 12 * sm(t, 5.0, 5.5) * math.exp(-(t - 5.0) * .9) * math.sin((t - 5.0) * 4.6)
        rad = (hand - hip)
        rad.z = 0
        P = Matrix.Translation(hand) @ Matrix.Rotation(math.radians(sw), 4, rad.normalized()) @ Matrix.Translation(-hand)
        for o in st.lamp:
            o.matrix_world = T @ P @ R @ Matrix.Translation((st.dx, 0, 0)) @ lamp.setdefault(o.name, Matrix.Translation((-o.matrix_world.translation.x, 0, 0)) @ o.matrix_world)
        bpy.context.view_layer.update()
    st.talk(x, (1.7, 3.6), (6.9, 8.0)); st.talk(m, (4.5, 6.4), (8.5, 11.6), (12.4, 14.5), (15.1, 18.2))
    st.extra.append(lambda t: faces.mouth(x, 1.0 * sm(t, 18.35, 18.5) * (1 - .6 * sm(t, 18.9, 19.3))) if 18.3 < t < 19.3 else faces.mouth(x, (.5, .1, .6, .2)[int(t * 9) % 4]) if 19.3 <= t < 20.1 else None)
    st.extra.append(act)
    st.follow = True
    on = (.7, 0, 5)
    L = lampc(Vector((-2.5, 0, 4)))
    Q = lambda a, r, z: Vector((.7 + r * math.sin(math.radians(a)), -r * math.cos(math.radians(a)), z))
    st.look(0, L + Vector((-.10, -1.0, 0)), L, 46, 0)                       # 跟窗外那盞燈一樣大，接過來
    st.look(.40, L + Vector((-.6, -2.0, .02)), L + Vector((.12, 0, .12)), 44, 0)
    st.look(1.7, Q(-41, 12.6, 3.2), (.5, 0, 5.9), 40, 0, on=on)
    st.look(4.6, Q(-38, 11.6, 3.1), (.7, 0, 5.8), 40, 0, on=on)
    st.look(10.5, Q(-22, 11.4, 3.0), (.7, 0, 5.8), 40, 0, on=on)            # 只往一個方向慢慢繞
    st.look(15.2, Q(-5, 11.8, 2.8), (.7, 0, 6.0), 39, 0, on=on)
    st.look(19.8, Q(0, 11.4, 2.9), (.75, 0, 6.0), 39, 0, on=on)
    st.look(21.8, Q(2, 16.5, 3.8), (.7, 0, 7.4), 38, 0, on=on)


def main():
    n, a, b, res = (int(q) for q in sys.argv[1:5])
    step = int(sys.argv[5]) if len(sys.argv) > 5 else 1
    sb.POSE = 1
    st = Stage()
    globals()[f"shot{n}"](st)
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1080, 1920, res
    sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.denoiser = 8, True, "OPENIMAGEDENOISE"
    sc.render.use_persistent_data = True
    if getattr(st, "clear_trees", False):               # 鏡頭會撞到的樹先拿掉
        path = []
        for f in range(int(LEN[n] * FPS)):
            st.apply(f / FPS)
            camera(st.cam, f / FPS)
            path.append(sc.camera.location + Vector((st.dx, 0, 0)))
        trees = []                                      # 依建立順序，主幹（貼地）開始一棵新的樹
        for o in sorted((o for o in bpy.data.objects if o.name.startswith("scroll_tree")), key=lambda o: o.name):
            vs = [o.matrix_world @ v.co for v in o.data.vertices]
            pts = [a.lerp(b, k / 6) for a, b in zip(vs, vs[5:]) for k in range(6)]
            if not trees or min(v.z for v in vs) < 1:
                trees.append([[], []])
            trees[-1][0].append(o)
            trees[-1][1].extend(pts[::3])
        for objs, pts in trees:
            if any((v - q).length < 1.2 for q in path[::4] for v in pts):
                print("remove tree", len(objs), flush=True)
                for o in objs:
                    bpy.data.objects.remove(o)
    d = os.path.join(OUT, str(n))
    os.makedirs(d, exist_ok=True)
    only = os.environ.get("ONLY")
    for f in ([int(q) for q in only.split(",")] if only else range(a, min(b, int(LEN[n] * FPS)), step)):
        sc.render.filepath = os.path.join(d, f"{f:04d}.png")
        if os.path.exists(sc.render.filepath) or (n == 10 and f > 172 and f % 2):      # 開場後段回到一拍二
            continue
        t = f / FPS
        st.apply(t)
        camera(st.cam, t)
        if getattr(st, "follow", False):
            sc.camera.location.x += st.dx
        if sc.get("orbit"):                                 # 不准穿牆
            v = sc.camera.location - s3.CENTER
            if math.hypot(v.x, v.y) > 11.9:
                k = 11.9 / math.hypot(v.x, v.y)
                sc.camera.location = s3.CENTER + Vector((v.x * k, v.y * k, v.z))
        if getattr(st, "fstop", None):
            sc.camera.data.dof.aperture_fstop = st.fstop(t)
        if getattr(st, "light", None):
            s3.follow(st.light(t))
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
