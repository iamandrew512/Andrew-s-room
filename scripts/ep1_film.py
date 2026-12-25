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
FPS = 12
LEN = {1: 3.5, 2: 5.5, 3: 5.5, 4: 9.0, 5: 7.5, 7: 5.5, 8: 12.0, 9: 7.5}
OUT = os.path.join(sb.ROOT, "build", "film")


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
    st.look(3.5, (.4, -8.6, 5.0), (-.35, -.4, 6.4), 36, 1, on=(-.6, 0, 6))


def shot2(st):
    m, x = sb.load()
    cap, lady = s3.cast(m, "cap", "lady")
    s3.gone(m)
    s3.arena(.62)

    def hand(lift):
        s3.xiao_cai(x, 2.5, -1.2, turn=24, lift=lift, scale=.84)
        raise_wrist(x)
        faces.mouth(x, 0)
    st.pose(x, 0, lambda: hand(.25))
    st.pose(x, .9, lambda: hand(.62))
    h = x.matrix_world @ x.pose.bones["hand.L"].tail
    st.hold(x, 3.4)
    st.pose(x, 4.6, lambda: hand(.50))
    x.matrix_world = st.keys[x.name][1][1][1]
    for n, b in st.keys[x.name][1][1][2].items():
        x.pose.bones[n].matrix_basis = b
    bpy.context.view_layer.update()
    grips(st, x, [(0, "pinch"), (1.9, "pinch"), (2.12, "fist"), (2.45, "fist"), (2.7, "open")], (1.88, 2.1))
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
    st.look(0, h + Vector((-1.9, -7.4, .3)), c, 46, -2, on=h)
    st.look(1.1, h + Vector((-.7, -4.5, -.25)), c, 50, 0, on=h)
    st.look(2.9, h + Vector((-.2, -4.2, -.2)), c - Vector((.05, 0, 0)), 50, 0, on=h)
    st.look(4.0, h + Vector((.55, -4.3, .0)), c - Vector((.45, 0, 0)), 50, 1, on=(a, 1.1, 6.5))
    st.look(5.5, h + Vector((.9, -4.5, .1)), c - Vector((.6, 0, 0)), 50, 1, on=(a, 1.1, 6.5))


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
    st.look(0, (4.3, 4.4, 5.9), (2.2, -.4, 6.5), 40, 1, on=(3.0, .6, 6))
    st.look(2.4, (4.9, 6.4, 6.3), (1.3, -.9, 6.8), 39, 0, on=(3.0, .6, 6))
    st.look(5.5, (5.2, 8.6, 8.4), (.5, -1.4, 6.6), 33, -1, on=(3.0, .6, 6))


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
    st.look(0, (-5.0, -7.2, 4.5), (-2.6, -.4, 6.3), 36, 1, on=(-2.6, -.6, 6))
    st.look(3.6, (-2.2, -8.6, 4.4), (-.7, 0, 6.8), 38, 1, on=(.4, 0, 6.5))
    st.look(6.0, (-1.0, -7.8, 4.5), (-.25, 0, 6.85), 40, 1, on=(.4, 0, 6.5))
    st.look(8.3, (-.1, -5.3, 5.2), (.25, 0, 6.5), 40, 0, on=(.4, 0, 6.5))
    st.look(9.0, (.42, -1.05, 5.75), (.5, .2, 5.7), 40, 0)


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
    grips(st, m, [(0, "pinch"), (4.1, "pinch"), (5.0, "fist"), (5.7, "fist"), (6.7, "open")], (4.1, 4.95))
    for r, fn in ((cap, lambda k: F(cap, -3.35 + .3 * k, -1.3, True, lean=13 * k, hand=(1.2, .5), turn=10)),
                  (lady, lambda k: F(lady, -2.1 + .2 * k, .75, True, .78, lean=11 * k, hand=(1.1, .55), turn=30)),
                  (youth, lambda k: F(youth, 3.2 - .3 * k, -1.0, False, .79, lean=12 * k, hand=(1.2, .55), turn=8)),
                  (cloak, lambda k: F(cloak, -3.2 + .1 * k, -4.4, True, .84, lean=9 * k, hand=(1.1, .5), turn=-50))):
        st.pose(r, .4, lambda: fn(0)); st.pose(r, 2.6, lambda: fn(1))
    st.pose(x, .4, lambda: s3.xiao_cai(x, 3.1, -4.4, turn=-52)); st.pose(x, 2.6, lambda: s3.xiao_cai(x, 2.9, -4.2, turn=-52))
    s3.candle(1.9, -1.9); s3.mug(-1.9, -2.2, turn=190); s3.mug(1.2, -3.0, turn=20)
    on = (.0, .1, 6.2)
    st.look(0, (.55, 1.55, 5.75), (.15, .2, 5.75), 34, 0)
    P = lambda a, r, z: (s3.CENTER.x + r * math.sin(math.radians(a)), s3.CENTER.y - r * math.cos(math.radians(a)), z)
    st.look(.9, P(150, 7.4, 6.8), (0, -1.0, 6.1), 32, -3, on)
    st.look(1.8, P(104, 8.0, 6.3), (0, -.9, 6.1), 32, -2, on)
    st.look(2.7, P(50, 7.8, 5.7), (0, -.6, 6.2), 34, 0, on)
    st.look(4.0, h + Vector((.1, -4.5, -.2)), h + Vector((.1, 0, .40)), 46, 0, h)
    st.look(7.5, h + Vector((-.25, -4.0, -.25)), h + Vector((.08, 0, .38)), 50, 0, h)


def shot7(st):
    m, x = sb.load()
    cap, lady, youth = s3.cast(m, "cap", "lady", "youth")
    s3.arena()
    F = s3.folk
    st.pose(m, 0, lambda: s3.uncle_da(m, .15, .25, offer=1.0, turn=24))
    grips(st, m, [(0, "open")])
    calm = {cap: lambda: F(cap, -3.05, -1.3, True, lean=13, hand=(1.2, .5), turn=10), lady: lambda: F(lady, -1.9, .75, True, .78, lean=11, hand=(1.1, .55), turn=30),
            youth: lambda: F(youth, 2.2, 1.2, False, .79, lean=12, hand=(1.2, .55), turn=16)}
    wild = {cap: lambda: F(cap, -3.3, -1.3, True, lean=-11, hand=(1.1, 3.5), other=(.1, 3.7), turn=10), lady: lambda: F(lady, -2.1, .75, True, .78, lean=-9, hand=(.75, 2.9), other=(.45, 2.7), turn=30),
            youth: lambda: F(youth, 2.4, 1.2, False, .79, lean=-11, hand=(.9, 3.7), other=(-.2, 3.6), turn=16)}
    for i, r in enumerate(calm):
        st.pose(r, .10 + .07 * i, calm[r]); st.pose(r, .42 + .07 * i, wild[r])
        for k in range(1, 7):
            st.pose(r, .42 + .07 * i + k * .42, (lambda q=r, j=k: (wild[q]() if j % 2 == 0 else (wild[q](), setattr(q, "matrix_world", Matrix.Translation((0, 0, .10)) @ q.matrix_world)))))
        st.talk(r, (.2, 3.0), loud=1.15)
    st.pose(x, 0, lambda: s3.xiao_cai(x, 3.7, -1.9, turn=-14, scale=.78)); st.hold(x, 2.3)
    st.pose(x, 3.0, lambda: s3.xiao_cai(x, 3.75, -1.9, turn=-14, scale=.78, lift=.28)); st.hold(x, 5.5)
    st.talk(x, (3.4, 5.1), loud=.8)
    s3.candle(1.4, -1.2); s3.mug(-1.6, -2.0, TOP + .2, tilt=-88, turn=170); s3.mug(2.2, -2.7, turn=20)
    st.look(0, (-.9, -4.6, 5.9), (-.9, 0, 6.6), 48, 0, on=(-1, 0, 6))
    st.look(.55, (-.3, -12.4, 5.2), (0, 0, 7.0), 36, 2, on=(0, 0, 6))
    st.look(2.1, (.2, -12.0, 5.1), (.35, 0, 6.9), 36, 1, on=(0, 0, 6))
    st.look(3.3, (1.6, -8.4, 5.3), (3.2, -1.6, 6.3), 42, 0, on=(3.7, -1.9, 6))
    st.look(4.9, (1.9, -7.4, 5.4), (3.2, -1.6, 6.35), 43, 0, on=(3.7, -1.9, 6))
    st.look(5.5, (4.6, -.9, 8.3), (5.4, 2.6, 9.0), 46, 0)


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
    st.go = go
    return m, x


def shot8(st):
    m, x = night(st, 5.0, 7.0)
    for o in list(bpy.data.objects):                    # 停下來之後，鏡頭和人之間不能有樹
        if o.name.startswith("scroll_tree"):
            c = sum((o.matrix_world @ Vector(q) for q in o.bound_box), Vector()) / 8
            if -22 < c.x < -4 and c.y < 0:
                bpy.data.objects.remove(o)
    st.extra.append(st.go)
    st.talk(x, (1.7, 3.8), (6.9, 8.0)); st.talk(m, (4.3, 6.4), (8.5, 11.6))
    st.follow = True
    st.look(0, (-3.6, -15.5, 3.0), (.2, 0, 6.2), 40, 1, on=(.7, 0, 5))
    st.look(4.0, (-1.4, -12.5, 3.3), (.5, 0, 5.9), 40, 0, on=(.7, 0, 5))
    st.look(7.2, (-7.2, -8.0, 3.2), (.6, 0, 5.8), 38, -1, on=(.7, 0, 5))
    st.look(12.0, (-8.2, -6.6, 3.6), (.8, 0, 5.8), 40, 0, on=(.7, 0, 5))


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
    st.look(0, (1.4, -10.5, 2.4), (.6, 0, 5.5), 40, 0, on=(.7, 0, 5))
    st.look(7.5, (2.6, -19.0, 4.2), (.2, 0, 8.3), 38, 0, on=(.7, 0, 5))


def main():
    n, a, b, res = (int(q) for q in sys.argv[1:5])
    step = int(sys.argv[5]) if len(sys.argv) > 5 else 1
    sb.POSE = 1
    st = Stage()
    globals()[f"shot{n}"](st)
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1080, 1920, res
    sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.denoiser = 10, True, "OPENIMAGEDENOISE"
    sc.render.use_persistent_data = True
    d = os.path.join(OUT, str(n))
    os.makedirs(d, exist_ok=True)
    for f in range(a, min(b, int(LEN[n] * FPS)), step):
        t = f / FPS
        st.apply(t)
        camera(st.cam, t)
        if getattr(st, "follow", False):
            sc.camera.location.x += st.dx
        sc.render.filepath = os.path.join(d, f"{f:04d}.png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
