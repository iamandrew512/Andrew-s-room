"""回家路上：動畫，一鏡到底。ep1_road_film.py info | one 格… | cut。每秒 24 格；STEP=2 是半格預覽；PCT=解析度%；OUTT=1 試算。
0 秒＝鏡頭貼著達叔的提燈（酒館那扇窗的形狀就是這一格的提燈，見 ep1_coin.py 的 LANTERN）。場景左右相反擺，剪接時翻面。"""
import math
import os
import subprocess
import sys

import ep1_road as r_
from ep1_coin import FPS, N, ROOT, glide, sm

OUT = f"{ROOT}/build/road_f" + ("/t" if os.environ.get("OUTT") else "/w" if os.environ.get("WARP") else "")
STEP = int(os.environ.get("STEP", 2))
HALT = 5.7                               # 停下腳步
FISTED = 7.5                             # 拳頭伸到小菜面前
LEAN = 9.9                               # 小菜靠到最近
LAUGH = 11.0
OPEN = 14.0                              # 「觀眾有了期待，」邊說邊慢慢打開，硬幣躺在手裡
OFFER = 15.5                             # 小菜伸出手心，達叔把手移到上方
FLIP, TURN = 16.45, .95                  # 「自然就會靠過來。」手慢慢放低、慢慢翻，硬幣滑下去
SHUT = 17.75                             # 話講完，小菜接住、手一握，下一格直接切黑（不是淡出，不停留）
END = SHUT + 1.2
W0, W1, MORE = 6.25, 9.5, 1.0            # 使用者：伸拳頭放慢、伸到了停一下。影片的 6.25–9.5 秒演原本 6.25–8.5 秒的動作，之後整段晚 1 秒
HAZE = .50, 1.55                         # 鏡頭退出提燈的光暈球之後，前面那層光暈花多久加滿
SPEED, STRIDE = 1.45, 1.15               # 走路，跟舊版夜路一樣


def acted(u):
    """影片第 u 秒 → 動作的第幾秒（慢下來、恢復都是漸進的）。"""
    def ramp(q):                                            # smoothstep 的積分，0.5 秒
        q = min(max(q / .5, 0), 1)
        return .5 * (q ** 3 - q ** 4 / 2)
    lost = lambda q: ramp(q - W0) + min(max(q - W0 - .5, 0), W1 - W0 - 1) + (.25 - (ramp(.5 - (q - W1 + .5)) if q < W1 else 0) if q > W1 - .5 else 0)
    return u - MORE * lost(u) / (W1 - W0 - .5)


def still(u):
    """影片第 u 格（24 格制）用哪張圖；放慢的那段在 road_f/w。"""
    if W0 * FPS < u < W1 * FPS:
        return f"w/{u:04d}"
    return f"{u - (N(MORE) if u >= W1 * FPS else 0):04d}"


def path(keys, t, width=.22):
    """keys：[(秒, 一串數字)]，每個數字各自平滑。"""
    return [glide([(k, v[i]) for k, v in keys], t, width) for i in range(len(keys[0][1]))]


def tri(keys, t, width=.22):
    v = path([(k, sum(map(tuple, q), ())) for k, q in keys], t, width)
    return tuple((v[i], v[i + 1]) for i in range(0, 6, 2))


def run(todo, S):
    import bmesh
    import bpy
    from mathutils import Matrix, Vector as V
    m, x, sc, cam, faces, s3, sb, e, coin = S.m, S.x, S.sc, S.cam, S.faces, S.s3, S.sb, S.e, S.coin
    rot = Matrix.Rotation
    # 真的握緊：手指收到底，拇指壓在外面；拳頭中間補一塊實心，指縫才不會透光
    faces.GRIP["tight"] = ((84, 104, 74), (86, 106, 74), (86, 106, 74), (82, 104, 74), (30, 74, 74))
    import craft
    pads = {}
    for rig, sd in ((m, "R"),):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, radius=1)
        o = bpy.context.object
        o.data.materials.append(rig.children[0].data.materials[0] if rig.children and rig.children[0].type == "MESH" and rig.children[0].data.materials else sb.M_("ink"))
        pads[rig.name] = (o, sd)

    def mix(rig, sd, keys, t):
        """手勢在幾個名字之間慢慢換。"""
        i = next((j for j, q in enumerate(keys) if q[0] >= t), None)
        if i in (0, None):
            return faces.grip(rig, keys[0 if i == 0 else -1][1], side=sd)
        a, b = keys[i - 1], keys[i]
        faces.grip(rig, a[1], side=sd, other=b[1], mix=sm(t, a[0], b[0]))

    def orient(rig, sd, to, up, k):
        """手擺正，k＝擺正到幾成（跟原本手臂帶著的角度混合）。"""
        pb = rig.pose.bones[f"hand.{sd}"]
        a = pb.matrix_basis.copy()
        S.set_hand(rig, sd, to, up)
        pb.matrix_basis = a.lerp(pb.matrix_basis.copy(), k)
        bpy.context.view_layer.update()

    def pad(rig, full):
        """握拳時拳心那塊實心。"""
        o, sd = pads[rig.name]
        W, B = rig.matrix_world, rig.pose.bones
        o.hide_render = full < .25
        ks = [W @ B[f"finger{f}_{j}.{sd}"].head for f in range(5) for j in (0, 1, 2)] + [W @ B[f"finger{f}_2.{sd}"].tail for f in range(5)]
        c = sum(ks, V()) / len(ks)
        bm = bmesh.new()                                    # 照手指關節的外形包起來，剛好填滿指縫，不會凸出去
        for q in ks:
            bm.verts.new(c.lerp(q, .97))
        bmesh.ops.convex_hull(bm, input=bm.verts)
        bm.to_mesh(o.data)
        bm.free()
        o.matrix_world = Matrix.Identity(4)

    WAY = 1
    wrist = lambda t: 180 * (sm(t, OPEN - .90, OPEN + .10) - sm(t, FLIP, FLIP + TURN))
    slow = lambda t: min(t, HALT) - (.5 * max(0, min(t, HALT) - (HALT - .9)) ** 2 / .9)
    total = slow(HALT)
    DOWN, HANG = S.DOWN, S.HANG
    LAMP0 = ((1.0, .85), (1.65, .90), (1.90, .85))         # 走路時提燈的手
    ASK_R, ASK_L = ((-.35, .85), (.30, 1.0), (.55, 1.15)), ((.50, .95), (1.05, 1.45), (1.35, 1.75))
    GIVE = ((.45, 1.10), (1.20, 1.38), (1.75, 1.35))
    LOW = ((.50, .95), (1.30, 1.02), (2.05, .86))         # 慢慢放低到小菜手心上面一點
    TAKE = ((.55, .80), (1.20, .95), (1.85, 1.00))
    turn_keys = ((0, 0), (5.35, 0), (6.75, 180), (99, 180))

    def act(t):
        s = slow(t)
        dx = SPEED * (total - s)
        w0 = 1 - sm(t, HALT - .5, HALT + .3)
        walk = .5 + (.5 - .5 * math.cos(math.pi * s / STRIDE) - .5) * w0
        bob = .05 * math.sin(math.tau * s / STRIDE) * w0
        # ---- 達叔：走 → 頭先回、身體跟著轉 → 伸拳頭 → 仰頭笑 → 手移到小菜手心上方，打開
        th = glide(turn_keys, t, .20)
        step = sm(t, 5.3, 5.6) * (1 - sm(t, 6.5, 6.9))
        mw = walk + .40 * step * math.sin(math.tau * (t - 5.3) / .95)
        ha = sm(t, LAUGH - .1, LAUGH + .5) * (1 - sm(t, LAUGH + 1.5, LAUGH + 2.1))
        shake = ha * math.sin(math.tau * 3.1 * (t - LAUGH))
        shrug = ha * abs(math.sin(math.pi * 3.1 * (t - LAUGH)))      # 哈、哈、哈：身體一抖一抖，嘴巴跟著開合
        nod, tilt, jaw = path(((0, (.05, 0, 0)), (5.0, (.05, 0, 0)), (6.6, (.12, 0, 0)), (FISTED, (.16, 3, 0)), (LAUGH - .3, (.24, 4, 0)), (LAUGH + .35, (-.16, -5, 1)),
                               (LAUGH + 1.3, (-.10, -5, 1)), (LAUGH + 2.05, (.20, 3, .25)), (OFFER, (.45, 6, .1)), (99, (.45, 6, .1))), t, .16)
        R = tri(((0, DOWN), (6.2, DOWN), (FISTED, S.FIST), (OPEN + .55, S.FIST), (OFFER + .45, GIVE), (OFFER + .6, GIVE), (FLIP + .65, LOW), (99, LOW)), t)
        L = tri(((0, LAMP0), (5.5, LAMP0), (7.0, S.SIDE), (99, S.SIDE)), t)
        S.figure(m, mw, nod, R, L, turn=th, tilt=tilt + 2.6 * shake, shift=(dx, 0, bob + .06 * shrug + .03 * step * math.sin(math.tau * (t - 5.3) / .95) ** 2), jaw=jaw * (1 - .65 * ha * (1 - shrug)))
        k = sm(t, 6.5, FISTED)
        if k > 0:
            to = V((1, 0, .05 - .15 * sm(t, FLIP, FLIP + TURN)))
            orient(m, "R", to, -1, k)
            pb = m.pose.bones["hand.R"]                     # 手腕轉動：手心朝下 0 度，朝上 180 度，轉的時候手心經過鏡頭這一側
            G = m.matrix_world @ pb.matrix
            c = m.matrix_world @ pb.head
            pb.matrix = m.matrix_world.inverted() @ Matrix.Translation(c) @ rot(math.radians(WAY * wrist(t)), 4, to.normalized()) @ Matrix.Translation(-c) @ G
            bpy.context.view_layer.update()
        mix(m, "R", ((6.0, "relax"), (7.0, "tight"), (OPEN, "tight"), (OPEN + 1.1, "cup"), (FLIP, "cup"), (FLIP + TURN, "open")), t)
        pad(m, sm(t, 6.7, 7.0) * (1 - sm(t, OPEN, OPEN + .2)))
        # 頭比身體先轉過來
        lead = min(max(glide(((0, 0), (5.0, 0), (6.1, 180), (99, 180)), t, .2) - th, 0), 60)
        if lead > .5:
            pb = m.pose.bones["head"]
            G = m.matrix_world @ pb.matrix
            c = G.translation.copy()
            pb.matrix = m.matrix_world.inverted() @ Matrix.Translation(c) @ rot(math.radians(lead), 4, "Z") @ Matrix.Translation(-c) @ G
        # 提燈：走路輕輕晃，轉身後多晃幾下才停
        h = m.matrix_world @ m.pose.bones["hand.L"].tail
        sw = 3.5 * math.sin(math.tau * s / STRIDE + .6) * w0 + 11 * sm(t, 6.0, 6.8) * math.exp(-max(t - 6.6, 0) * .9) * math.sin((t - 6.0) * 4.6)
        P = Matrix.Translation(h) @ rot(math.radians(sw * sm(t, 0, .8)), 4, "Y") @ Matrix.Translation(-h)
        for o, _ in S.lamp:
            o.matrix_world = P @ o.matrix_world
        # ---- 小菜：快步跟上、攤手問 → 停下 → 盯著拳頭，越靠越近 → 回正、伸出手心 → 握起來
        nx, tx, sx, sy, neck, jx = path(((0, (.30, 0, 0, 0, 0, 0)), (2.2, (.25, 0, 0, 0, 0, 0)), (3.0, (-.02, 5, 0, 0, 0, .35)), (4.7, (-.02, 5, 0, 0, 0, .35)), (5.6, (.02, 0, 0, 0, 0, 0)),
                                         (7.0, (.02, -3, 0, 0, 0, 0)), (8.3, (.12, 2, 0, 0, .15, 0)), (LEAN, (.22, 15, -.10, .4, 1, 0)), (LAUGH + .3, (.22, 15, -.10, .4, 1, .3)),
                                         (LAUGH + 1.5, (.05, 7, .15, .4, .5, .2)), (OPEN - .2, (.10, 3, .42, .4, .1, 0)), (OFFER - .3, (.20, 3, .45, .4, 0, 0)), (OFFER + .3, (.45, 3, .45, .4, 0, 0)), (99, (.60, 4, .45, .4, 0, 0))), t)
        xR = tri(((0, DOWN), (2.3, DOWN), (3.1, ASK_R), (4.6, ASK_R), (5.6, DOWN), (99, DOWN)), t)
        xL = tri(((0, HANG), (2.3, HANG), (3.1, ASK_L), (4.6, ASK_L), (5.6, HANG), (OFFER - .7, HANG), (OFFER + .35, TAKE), (99, TAKE)), t)
        S.figure(x, walk, nx, xR, xL, tilt=tx, shift=(dx + sx, sy, bob), jaw=jx)
        if neck > .01:
            pb = x.pose.bones["neck"]
            a = pb.matrix_basis.copy()
            hd = x.pose.bones["head"].matrix_basis.copy()
            S.figure(x, walk, nx, xR, xL, tilt=tx, shift=(dx + sx, sy, bob), jaw=jx, neck=(.30, 3.0))
            pb.matrix_basis = a.lerp(pb.matrix_basis.copy(), neck)
            x.pose.bones["head"].matrix_basis = hd.lerp(x.pose.bones["head"].matrix_basis.copy(), neck)
            bpy.context.view_layer.update()
        k = sm(t, OFFER - .5, OFFER + .3)
        if k > 0:
            dip = .05 * sm(t, land, land + .06) * (1 - sm(t, land + .06, land + .35))          # 硬幣落下，手輕輕一沉
            orient(x, "L", (-1, 0, .05 - dip), 1, k)
        mix(x, "L", ((OFFER - .5, "relax"), (OFFER + .2, "cup"), (land + .04, "cup"), (SHUT, "tight")), t)
        bpy.context.view_layer.update()
        return dx

    faces.GRIP["cup"] = tuple(tuple(a + (b - a) * .55 for a, b in zip(p, q)) for p, q in zip(faces.GRIP["open"], faces.GRIP["relax"]))
    # ---- 硬幣：從達叔手裡掉下來，自由落體，在手心彈一小下
    land = 99
    def held(t):
        """硬幣躺在達叔手心；手腕一斜就跟著斜。"""
        u = math.radians(WAY * wrist(t))
        return S.palm(m, "R") + V((.10, 0, 0)) + V((0, math.sin(u), -math.cos(u))) * .11
    go = next(FLIP + i / 200 for i in range(200) if wrist(FLIP + i / 200) < 128)      # 斜到這裡硬幣就滑出去
    act(go)
    a0 = held(go)
    act(OFFER + 1.0)
    rest = S.palm(x, "L") + V((-.10, 0, .10))
    G = 38.0                                                # 人約 7 個單位高，換算的重力
    fall = math.sqrt(2 * max(a0.z - rest.z, .05) / G)
    land = go + fall
    print("COIN", [round(v, 2) for v in (*a0, *rest)], "fall", round(fall, 2), "land", round(land, 2), flush=True)

    def coin_at(t):
        if t < go:
            return held(t), 0
        if t < land:
            q = (t - go) / fall
            return a0.lerp(rest, q) * 1 + V((0, 0, a0.z - (a0.z - rest.z) * q * q - (a0.z + (rest.z - a0.z) * q))), q
        k = t - land
        hop = max(0, 1.9 * k - .5 * G * k * k)
        return rest + V((0, 0, hop)), 1

    # ---- 鏡頭：都相對於走路的位置，停下來以後就是原本的場景座標
    act(HALT + 20 - 20)
    LA = lambda: sum((o.matrix_world @ V(q) for o, _ in S.lamp if o.name.split(".")[0] == "lamp" for q in o.bound_box), V()) / 8
    dx = act(3.4)
    ask = e.spot(x) - V((dx, 0, 0))
    act(FISTED + .6)
    f = S.palm(m, "R")
    act(LEAN + .2)
    f2, hx = S.palm(m, "R"), e.spot(x)
    print("GAP fist-head", round(hx.x - f2.x, 2), "z", round(hx.z - f2.z, 2), flush=True)
    mid = f2.lerp(hx, .45)
    act(LAUGH + 1)
    f3 = S.palm(m, "R")
    O = S.orbit
    KEYS = [(0.0, V((-2.7, -3.2, 4.4)), V((-2.4, 0, 4.5)), 46, V((-2.5, 0, 4.4))),
            (.55, V((-3.2, -4.2, 4.3)), V((-2.0, 0, 5.0)), 44, V((-2.5, 0, 4.4))),
            (2.0, O(-30, 13.5, 3.0), V((.6, 0, 6.2)), 38, V((.7, 0, 5))),
            (3.5, ask + V((-3.4, -8.0, -.5)), ask + V((-1.35, 0, .05)), 43, ask),
            (4.7, ask + V((-3.0, -8.2, -.5)), ask + V((-1.45, 0, .05)), 43, ask),
            (7.1, O(-4, 11.4, 3.6), V((.72, 0, 5.55)), 42, f),
            (9.0, f + V((.12, -4.0, -.25)), f + V((.12, 0, .28)), 46, f),
            (LEAN + .1, mid + V((0, -4.9, -.3)), mid + V((0, 0, .15)), 46, f2),
            (LAUGH - .45, mid + V((0, -4.9, -.3)), mid + V((0, 0, .15)), 46, f2),
            (LAUGH + .75, f3 + V((-.62, -9.8, -.6)), f3 + V((-.62, 0, .60)), 45, f3),
            (OPEN - .75, f3 + V((-.25, -9.4, -.5)), f3 + V((-.25, 0, .50)), 45, f3),
            (OPEN + .60, f3 + V((.62, -7.0, .35)), f3 + V((.62, 0, .30)), 46, f3),
            (FLIP, rest + V((.12, -5.7, .7)), rest + V((.12, 0, .72)), 46, a0),
            (land + .10, rest + V((.05, -3.1, .85)), rest + V((.05, 0, .20)), 47, rest),
            (SHUT, rest + V((0, -1.3, .75)), rest + V((0, 0, .03)), 50, rest), (99, rest + V((0, -1.3, .75)), rest + V((0, 0, .03)), 50, rest)]
    KEYS = [(t, (*p, *a, l, *q)) for t, p, a, l, q in KEYS]

    # 提燈正面以外的玻璃：剛接過來時跟酒館的牆一樣暗，再慢慢亮起來（窗戶只有中間一片梯形）
    side = sb.emis("lamp_side", (1.0, .88, .52))
    side_v = next(n for n in side.node_tree.nodes if n.type == "EMISSION").inputs["Strength"]
    act(0)
    for o, _ in S.lamp:
        if o.name.split(".")[0] == "lamp":
            o.data.materials.append(side)
            ys = [(o.matrix_world @ q.center).y for q in o.data.polygons]
            for q, y in zip(o.data.polygons, ys):
                q.material_index = int(y > min(ys) + .02)

    # 提燈的光暈是一顆球：鏡頭在球裡看不到靠近鏡頭的那層，一退出來會整層突然出現。讓那層慢慢加上來，HAZE 之後跟原本一樣
    hz = bpy.data.materials["glow_0.45"].node_tree
    fac = next(q for q in hz.nodes if q.type == "MIX_SHADER").inputs["Fac"]
    geo, amt, mul = (hz.nodes.new(q) for q in ("ShaderNodeNewGeometry", "ShaderNodeMapRange", "ShaderNodeMath"))
    mul.operation = "MULTIPLY"
    hz.links.new(geo.outputs["Backfacing"], amt.inputs["Value"])       # 背面（遠的那層）永遠是 1，正面（近的）從 0 到 1
    hz.links.new(fac.links[0].from_socket, mul.inputs[0])
    hz.links.new(amt.outputs[0], mul.inputs[1])
    hz.links.new(mul.outputs[0], fac)

    for n in todo:
        t = acted(n / FPS) if os.environ.get("WARP") else n / FPS
        file = f"{OUT}/{n:04d}.png"
        if os.path.exists(file) and not os.environ.get("OUTT"):
            continue
        dx = act(t)
        v = path(KEYS, t, .34)
        D = V((dx, 0, 0))
        pos, at, lens, foc = V(v[0:3]) + D, V(v[3:6]) + D, v[6], V(v[7:10]) + D
        near = 1 - sm(t, 0, 1.25)                           # 一開始貼著提燈（跟窗外那盞一樣大），再退出來
        if near > 0:
            q = LA()
            pos, at, foc, lens = pos.lerp(q + V((0, -1.0, 0)), near), at.lerp(q, near), foc.lerp(q, near), lens + (46 - lens) * near
        amt.inputs["To Min"].default_value = sm(t, *HAZE)
        side_v.default_value = .45 + .55 * sm(t, .05, .7)
        p, q = coin_at(t)
        face = rot(math.radians(-62), 4, "X")                 # 躺在手心，稍微朝鏡頭
        u = WAY * (wrist(t if t < go else go) - 180)
        spin = rot(math.radians(u * (1 - q)), 4, "X")
        gone = t > SHUT - .17                                 # 手指蓋上來，硬幣就直接不見（使用者決定，才不會穿出來）
        S.place(p if t > OPEN + .16 and not gone else V((0, 0, -30)), spin @ face @ S.face, .30 * sm(t, OPEN + .16, OPEN + .5) * (1 - sm(t, SHUT - .30, SHUT - .16)))
        cam.location = pos
        cam.rotation_euler = (at - pos).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        cam.data.dof.focus_distance = (foc - pos).length
        cam.data.dof.aperture_fstop = .5 + .4 * sm(t, FLIP, SHUT) + 5 * near ** 2
        sc.render.filepath = file
        bpy.ops.render.render(write_still=True)


def grade(job):
    from PIL import Image, ImageOps

    import craft
    for i, n in list(enumerate(range(0, N(END), STEP)))[job[0]::job[1]]:
        if n / FPS >= SHUT:
            im = Image.new("RGB", (720, 1280))              # 握起來那一下就全黑
        else:
            im = craft.finish(ImageOps.mirror(Image.open(f"{OUT}/{n:04d}.png").convert("L").resize((720, 1280), Image.LANCZOS)), n / FPS, (720, 1280))
        im.save(f"{OUT}/o/{i:04d}.png")


def cut():
    """無聲、不上字幕；前面接酒館最後那段（build/coin3，從 LEAD 格開始）。"""
    from multiprocessing import Pool

    from PIL import Image, ImageOps

    import craft
    os.makedirs(f"{OUT}/o", exist_ok=True)
    with Pool(4) as pool:
        pool.map(grade, [(k, 4) for k in range(4)])
    lead = sorted(int(q[:4]) for q in os.listdir(f"{ROOT}/build/coin3") if q.endswith(".png"))
    os.makedirs(f"{OUT}/all", exist_ok=True)
    for q in os.listdir(f"{OUT}/all"):
        os.remove(f"{OUT}/all/{q}")
    k = 0
    first = ImageOps.mirror(Image.open(f"{OUT}/0000.png").convert("L").resize((720, 1280), Image.LANCZOS))
    for n in lead:
        im = Image.open(f"{ROOT}/build/coin3/{n:04d}.png").convert("L").resize((720, 1280), Image.LANCZOS)
        im = Image.blend(im, first, sm(n / FPS, lead[-1] / FPS - .55, (lead[-1] + STEP) / FPS))      # 鏡頭停住、玻璃對齊，只有窗框慢慢長成提燈的框
        craft.finish(im, n / FPS, (720, 1280)).save(f"{OUT}/all/{k:04d}.png")
        k += 1
    for i in range(len(range(0, N(END), STEP))):
        os.link(f"{OUT}/o/{i:04d}.png", f"{OUT}/all/{k:04d}.png")
        k += 1
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS // STEP), "-i", f"{OUT}/all/%04d.png", "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", f"{ROOT}/renders/ep1_road.mp4"], check=True)
    print("lead", len(lead), "total", k, round(k * STEP / FPS, 1))


if __name__ == "__main__":
    if sys.argv[1] == "one":
        todo = [int(v) for v in sys.argv[2:]]
        os.makedirs(OUT, exist_ok=True)
        r_.render(todo, run)
    elif sys.argv[1] == "cut":
        cut()
    else:
        print("frames", *range(0, math.ceil(SHUT * FPS), STEP))
