"""小菜打翻酒杯：分鏡圖。場景照「小菜在右」擺，算完整張左右翻面，變成小菜在左、往右甩（使用者決定，才接得上硬幣由左滾到右）；硬幣的模型先反一次，月亮翻完才是正的。ep1_spill.py one 格號…（輸出 build/spill）| sheet（拼成 renders/ep1_spill_boards.jpg）；PCT=解析度%。"""
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = f"{ROOT}/build/spill"
NAMES = ["1 另一隻手拿出硬幣", "2 放進手心，握住", "3 沒人看，他氣了", "4 握著拳用力一甩",
         "5 撞翻酒杯", "6 杯子倒下，鏡頭停住", "7 不動：大家低頭看酒", "8 還是不動：硬幣滾進來", "9 鏡頭跟著硬幣往右", "10 滾到達叔面前"]


def render(todo, film=False):
    sys.argv = ["x", "11", "0", "1", "27"]
    import bpy
    from mathutils import Matrix, Vector

    import craft
    import ep1_film as e
    from ep1_film import faces, s3, sb
    TOP, FLOOR, rot = s3.TOP, s3.FLOOR, Matrix.Rotation
    sb.POSE = 1
    m, x = sb.load()
    cap, lady, youth = s3.cast(m, "cap", "lady", "youth")
    if not film:
        s3.gone(m)
    s3.arena(.92, ((238, .8),), ((6.0, -7.0, 8.7), (-5.6, -6.8, 9.2)))
    import ep1_window
    ep1_window.build(s3, sb, craft, Vector((.85, 6.0, 6.5)), Vector((0, 1, 0)))[1].default_value = .4      # 整集同一扇窗，在小菜旁邊
    LEFT = -3.08
    if film:                                                # 桌子加長，讓硬幣一路滾到達叔面前
        LEFT = -7.6
        for o in [o for o in bpy.data.objects if o.name.startswith(("table", "cloth", "rim"))]:
            for v in o.data.vertices:
                w = o.matrix_world @ v.co
                if w.x < -1:
                    w.x -= 4.52
                    v.co = o.matrix_world.inverted() @ w
    RIGHT = 1.84                                            # 桌子的短邊停在小菜身體前面：他站在桌子的一頭，身體不能插進桌子
    for o in [o for o in bpy.data.objects if o.name.startswith(("table", "cloth", "rim", "lace"))]:
        xs = [(o.matrix_world @ v.co).x for v in o.data.vertices]
        if o.name.startswith("lace"):
            if max(xs) > RIGHT - .04:
                bpy.data.objects.remove(o)
            else:
                o.matrix_world = Matrix.Translation((0, -1.0, 0)) @ o.matrix_world
            continue
        for v in o.data.vertices:
            w = o.matrix_world @ v.co
            if w.x > 1:
                w.x = RIGHT
            if w.y < -3:                                    # 桌子往鏡頭這邊加深，俯看硬幣時才不會露出桌邊
                w.y -= 1.0
            v.co = o.matrix_world.inverted() @ w
    sc, cam = bpy.context.scene, bpy.context.scene.camera
    B, W = x.pose.bones, lambda: x.matrix_world
    clean = {s: B[f"hand.{s}"].matrix_basis.copy() for s in "LR"}

    # ---- 桌面、酒、硬幣
    wood = s3.lit("board_wood", (.60, .42, .20), .55, .9, (.25, 3.0, 1), .30)

    def shiny(mat, rough, tone):
        nt = mat.node_tree
        g, add = nt.nodes.new("ShaderNodeBsdfAnisotropic"), nt.nodes.new("ShaderNodeAddShader")
        g.inputs["Color"].default_value, g.inputs["Roughness"].default_value = (*tone, 1), rough
        plug = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL").inputs["Surface"]
        nt.links.new(plug.links[0].from_socket, add.inputs[0])
        nt.links.new(g.outputs[0], add.inputs[1])
        nt.links.new(add.outputs[0], plug)
    shiny(wood, .22, (.30, .27, .22))
    for n in wood.node_tree.nodes:
        if n.type == "EMISSION" and not n.inputs["Strength"].links:
            n.inputs["Strength"].default_value *= .22
    sb.mesh("board", [Vector((u, v, TOP + .004)) for u, v in ((LEFT, -4.55), (RIGHT - .02, -4.55), (RIGHT - .02, -.62), (LEFT, -.62))], [(0, 1, 2, 3)], wood)
    wine = sb.emis("wine", (.035, .012, .004))
    shiny(wine, .06, (.75, .55, .32))
    coin = s3.coin_solid(Vector((0, 0, 0)))

    def place(p, mat, glow):
        for o in coin:
            o.hide_render = "glow" in o.name and glow <= 0
            o.matrix_world = Matrix.Translation(p) @ (Matrix.Scale(max(glow, .01), 4) if "glow" in o.name else mat @ Matrix.Diagonal((-1, 1, 1, 1)))

    def cup(p, tilt, turn=0):
        """高腳杯；tilt 是往左倒幾度，p 是杯腳著地的那一點。"""
        s3.mug(0, 0, 0, kind="goblet")
        c = next(o for o in reversed(sc.collection.objects[:]) if o.type == "EMPTY" and o.name.startswith("mug"))
        bpy.context.view_layer.update()
        M = rot(math.radians(turn), 4, "Z") @ rot(math.radians(-tilt), 4, "Y") @ Matrix.Scale(.62, 4)
        low = min((M @ c.matrix_world.inverted() @ k.matrix_world @ v.co).z for k in c.children for v in k.data.vertices)
        c.matrix_world = Matrix.Translation(Vector(p) - Vector((0, 0, low))) @ M
        bpy.context.view_layer.update()
        vs = [k.matrix_world @ v.co for k in c.children for v in k.data.vertices]
        far = max(vs, key=lambda v: (v - c.matrix_world.translation).length)
        return c, far

    def puddle(p, a, b, seed=1, drip=0):
        """桌上一灘酒，邊緣不規則。"""
        n, pts = 72, []
        for i in range(n):
            q = math.tau * i / n
            r = 1 + .13 * math.sin(3 * q + seed) + .09 * math.sin(5 * q + 2 * seed) + .05 * math.sin(9 * q + seed)
            r += drip * max(0, math.cos(q - 3.6)) ** 14
            pts.append(Vector((p[0] + a * r * math.cos(q), p[1] + b * r * math.sin(q), TOP + .010)))
        sb.mesh("wine_pool", pts, [tuple(range(n))], wine)

    def splash(p, way, seed=3):
        """潑出來的酒：幾條帶尾巴的弧線和水珠。"""
        import random
        g = random.Random(seed)
        def arc(v, L, r0, r1):
            pts = [Vector(p) + v * u * L + Vector((0, 0, -1.1 * (u * L) ** 2)) for u in [i / 11 for i in range(12)]]
            s3.limb(pts, [r0 + (r1 - r0) * (i / 11) ** .8 + .012 * math.sin(i * 1.9 + r0 * 90) for i in range(12)], wine, "wine_arc")
            return pts
        body = Vector((way * .75, -.05, 1.15))              # 主要的一大股，旁邊帶幾條細的
        for d, L, r0, r1 in ((0, .62, .15, .075), (.10, .55, .13, .05), (-.12, .58, .12, .05), (.30, .66, .07, .018), (-.34, .60, .07, .016), (.02, .84, .08, .014)):
            pts = arc(body + Vector((d * .8, d * .3, d)), L, r0, r1)
            for _ in range(5):
                q = pts[-1] + Vector((way * g.uniform(-.05, .32), g.uniform(-.12, .12), g.uniform(-.16, .20)))
                s3.ball(q.x, q.y, q.z, g.uniform(.010, .042), wine)

    # ---- 人
    X, Y, K = 2.3, -1.3, .84

    def cai(L, R, lean=0, neck=None, head=None, turn=20, lgrip=("open", None, 0), rgrip=("relax", None, 0), roll=0, rroll=0):
        """手臂座標相對骨盆；負的是往前（朋友那邊）。"""
        at = s3.put(x, X, Y, FLOOR + 4.1 * K, K, lean)
        for s in "LR":
            B[f"hand.{s}"].matrix_basis = clean[s]
        bpy.context.view_layer.update()
        if neck:
            sb.aim(x, "neck", *at(*neck), Y)
        if head:
            sb.aim(x, "head", *at(*head), Y)
        for s, a, r in (("L", L, roll), ("R", R, rroll)):
            sb.arm(x, s, *(at(*q) for q in a), Y)
            B[f"hand.{s}"].matrix_basis = B[f"hand.{s}"].matrix_basis @ rot(math.radians(r), 4, "Y")
        s3.spin(x, turn)
        faces.mouth(x, 0)
        for s, g in (("L", lgrip), ("R", rgrip)):
            faces.grip(x, g[0], side=s, other=g[1], mix=g[2])
        bpy.context.view_layer.update()

    def palm(s="L"):
        h = B[f"hand.{s}"]
        base = sum((W() @ B[f"finger{k}_0.{s}"].head for k in range(4)), Vector()) / 4
        return (W() @ h.head).lerp(base, .95)

    def palm_n():
        """掌心朝向。"""
        g = lambda: sum((W() @ B[f"finger{k}_2.L"].tail for k in range(4)), Vector()) / 4
        faces.grip(x, "open"); a = g()
        faces.grip(x, "relax"); b = g()
        faces.grip(x, "open")
        return (b - a).normalized()

    def nod(rig, deg, side=1):
        pb, M = rig.pose.bones["head"], rig.matrix_world
        h = M @ pb.head
        pb.matrix = M.inverted() @ Matrix.Translation(h) @ rot(math.radians(side * deg), 4, "Y") @ Matrix.Translation(-h) @ M @ pb.matrix
        bpy.context.view_layer.update()

    def chat():
        """朋友喝酒聊天，沒人看這邊。"""
        s3.folk(cap, -1.55, 1.3, False, .80, lean=2, hand=(1.35, 1.0), turn=20)
        s3.folk(lady, -2.75, 1.9, True, .78, lean=3, hand=(1.1, .6), turn=14)
        s3.folk(youth, .55, 3.4, False, .76, lean=-3, hand=(1.1, .7), turn=10)
        for r, v in ((cap, .6), (lady, 0), (youth, .3)):
            faces.mouth(r, v)

    def stare(q, k=1):
        """全桌轉過來，低頭看酒杯；k 是低頭多少，剛轉過來時還沒低頭。"""
        s3.folk(cap, q.x - 1.75, 1.0, True, .80, lean=12 * k, hand=(1.0, .5), turn=24); nod(cap, 26 * k)
        s3.folk(lady, q.x - .55, 2.3, True, .78, lean=10 * k, hand=(.9, .5), turn=40); nod(lady, 24 * k)
        s3.folk(youth, q.x + 1.35, 1.7, False, .79, lean=12 * k, hand=(1.0, .5), turn=26); nod(youth, 26 * k, -1)
        for r, v in ((cap, .35), (lady, .5), (youth, .25)):
            faces.mouth(r, v)

    # 伸在前面的左手：找掌心朝上的轉法
    FRONT = ((-.75, 1.05), (-1.45, 1.25), (-2.0, 1.30))
    REST = ((.55, .9), (-.1, .55), (-.4, .55))
    best = None
    for r in range(-180, 180, 15):
        cai(FRONT, REST, roll=r)
        s = palm_n().dot(Vector((0, -.35, .94)))
        if best is None or s > best[0]:
            best = (s, r)
    UPR = best[1]
    print("PALM", best)
    # 甩出去的那隻手，順便決定酒杯放哪
    HIT = ((-1.05, 1.15), (-1.95, .72), (-2.5, .62))
    cai(HIT, REST, lean=16, lgrip=("fist", None, 0), roll=UPR + 90)
    k = palm()
    CUP = Vector((k.x - .42, k.y - .02, TOP + .005))
    print("CUP", [round(v, 2) for v in CUP], "fist", [round(v, 2) for v in k])

    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1080, 1920, int(os.environ.get("PCT", 27))
    sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.denoiser = 16, True, "OPENIMAGEDENOISE"

    def clear():
        for o in list(bpy.data.objects):
            if o.name.startswith(("mug", "cup", "wine")) or o.name.startswith("ball") and o.data.materials and o.data.materials[0] == wine:
                bpy.data.objects.remove(o)

    def shoot(n, pos, at, focus, lens=50, stop=.35):
        pos, at, focus = Vector(pos), Vector(at), Vector(focus)
        cam.location = pos
        cam.rotation_euler = (at - pos).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        cam.data.dof.focus_distance = (focus - pos).length
        cam.data.dof.aperture_fstop = stop
        s3.follow(e.behind(pos, at))
        sc.render.filepath = f"{OUT}/{n}.png"
        bpy.ops.render.render(write_still=True)

    face = rot(math.pi, 4, "Z")
    if film:
        from types import SimpleNamespace

        if callable(film):                                  # 開場（ep1_open.py）用同一個場景
            return film(todo, SimpleNamespace(**{k: v for k, v in locals().items() if k != "film"}))
        import ep1_spill_film
        return ep1_spill_film.run(todo, SimpleNamespace(**{k: v for k, v in locals().items() if k != "film"}))
    V = Vector
    os.makedirs(OUT, exist_ok=True)
    for n in todo:
        clear()
        place(V((0, 0, -9)), face, 0)
        if n < 5:
            cup(CUP, 0)
        if n < 6:
            chat()
        if n == 1:                                          # 另一隻手捏著硬幣，移到掌心上方
            cai(FRONT, ((-.15, 1.25), (-1.05, 1.95), (-1.45, 1.80)), lean=4, roll=UPR, rgrip=("pinch", None, 0))
            q = sum((W() @ B[f"finger{a}_2.R"].tail for a in (2, 3, 4)), V()) / 3
            q.y = min((W() @ B[f"finger{a}_{b}.R"].tail).y for a in range(5) for b in range(3)) - .03
            place(q, face, .30)
            h = palm()
            shoot(n, h + V((.25, -4.3, .55)), h + V((.12, 0, .45)), q)
        elif n == 2:                                        # 放進手心，手指正在收
            cai(FRONT, ((.1, 1.1), (-.55, 1.45), (-.95, 1.35)), lean=5, roll=UPR, lgrip=("open", "fist", .45))
            q = palm() + V((-.02, -.05, .10))
            place(q, rot(math.radians(-62), 4, "X") @ face, .30)
            h = palm()
            shoot(n, h + V((.10, -3.3, .55)), h + V((.05, 0, .22)), q)
        elif n == 3:                                        # 拳頭握緊，臉朝著不理他的朋友
            cai(((-.95, .95), (-1.45, 1.55), (-1.55, 2.1)), ((.75, 1.2), (.35, .85), (.05, 1.0)), lean=9, head=(-.95, 3.2), lgrip=("fist", None, 0), rgrip=("fist", None, 0), roll=UPR)
            h = palm()
            shoot(n, h + V((.0, -5.6, .5)), h + V((-.02, 0, .22)), h)
        elif n == 4:                                        # 甩到一半
            a = dict(rgrip=("fist", None, 0), lgrip=("fist", None, 0), roll=UPR + 90)
            cai(((-.9, 1.4), (-1.55, 1.15), (-2.05, .95)), REST, lean=14, head=(-1.0, 3.1), **a)
            h = palm()
            bones = [b for b in B]
            x.rotation_mode = "QUATERNION"
            for o in bones:
                o.rotation_mode = "QUATERNION"
            poses = []                                      # 先把兩個姿勢都擺好記下來，再打關鍵格
            for L, l in ((((-.85, 1.15), (-1.45, 1.75), (-1.75, 2.0)), 11), (((-1.05, 1.15), (-1.95, 1.25), (-2.45, 1.15)), 15)):
                cai(L, REST, lean=l, head=(-1.0, 3.1), **a)
                poses.append([x.matrix_world.decompose(), *(b.matrix_basis.decompose() for b in bones)])
            h = palm()
            for fr, q in zip((0, 2), poses):
                for k_, (o, (loc, qt, s_)) in enumerate(zip((x, *bones), q)):
                    if fr:
                        qt.make_compatible(poses[0][k_][1])
                    o.location, o.rotation_quaternion, o.scale = loc, qt, s_
                    for ch in ("location", "rotation_quaternion", "scale"):
                        o.keyframe_insert(ch, frame=fr)
            sc.frame_set(1)
            sc.render.use_motion_blur, sc.render.motion_blur_shutter = True, .28
            shoot(n, h + V((.12, -5.0, .1)), h + V((.12, 0, .12)), h, stop=.6)
            sc.render.use_motion_blur = False
            x.animation_data_clear()
        elif n == 5:                                        # 打到杯子
            cai(HIT, REST, lean=16, head=(-1.1, 3.0), lgrip=("fist", None, 0), rgrip=("fist", None, 0), roll=UPR + 90)
            _, lip = cup(CUP + V((-.08, 0, .03)), 38)
            splash(lip, -1)
            h = palm()
            shoot(n, CUP + V((-.10, -4.3, .75)), CUP + V((-.28, 0, .80)), CUP + V((0, 0, .3)), stop=.5)
        else:
            C = V((-.35, -1.75, TOP + .005))
            stare(C, .05 if n == 6 else 1)
            _, lip = cup(C, 90, 24 if n == 7 else 16)
            puddle((lip.x - .25, lip.y - .22), .80, .55, drip=.9)
            s3.put(x, 9, 9, FLOOR + 4, K)
            if n < 9:
                cai(((-.5, .9), (-.9, .6), (-1.3, .55)), REST, lean=-4, turn=20, lgrip=("relax", None, 0))
                if n == 8:                                  # 同一個畫面，硬幣從小菜那邊滾進來
                    place(C + V((.34, -.62, .083)), rot(math.radians(14), 4, "Z") @ rot(math.radians(35), 4, "Y") @ face, 0)
                shoot(n, C + V((-.1, -3.6, .42)), C + V((-.12, 0, .78)), C + V((-.1, -.35, .1)), stop=.6)
            else:                                           # 輾過酒，鏡頭跟著走，酒杯留在後面
                q = C + V((-1.25, -.66, .083))
                place(q, rot(math.radians(10), 4, "Z") @ rot(math.radians(-50), 4, "Y") @ face, 0)
                a, b = V((lip.x - .55, q.y + .04, TOP + .012)), V((q.x, q.y, TOP + .012))
                P = [a.lerp(b, i / 16) for i in range(17)]
                w = [.026 * (1 - .75 * i / 16) for i in range(17)]
                sb.mesh("wine_trail", [v + V((0, k_ * s_, 0)) for v, k_ in zip(P, w) for s_ in (-1, 1)], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(16)], wine)
                shoot(n, q + V((-.10, -2.3, .24)), q + V((.16, 0, .26)), q, stop=.6)


def sheet():
    from PIL import Image, ImageOps

    import craft
    from ep1_cut import write
    W, H = 432, 768
    b = Image.new("RGB", (5 * (W + 12) + 12, 2 * (H + 76)), (20, 15, 10))
    for i, name in enumerate(NAMES):
        im = ImageOps.mirror(Image.open(f"{OUT}/{i + 1}.png")) if i < 9 else Image.open(f"{ROOT}/build/coin2/0048.png")      # 第 10 格是做好的達叔那段
        im = craft.finish(im, 1., (540, 960)).resize((W, H))
        r, c = divmod(i, 5)
        at = 12 + c * (W + 12), r * (H + 76)
        b.paste(im, at)
        b.paste(write(Image.new("RGB", (W, 66), (20, 15, 10)), name, 30, 32), (at[0], at[1] + H + 4))
    b.save(f"{ROOT}/renders/ep1_spill_boards.jpg", quality=90)


if __name__ == "__main__":
    if sys.argv[1] == "one":
        render([int(v) for v in sys.argv[2:]])
    else:
        sheet()
