"""回家路上：分鏡圖（八格）和動畫（ep1_road_film.py 用同一個場景）。ep1_road.py one 格號… | sheet（拼成 renders/ep1_road_boards.jpg）；PCT=解析度%。
場景照舊版擺（往左走、達叔在前），算完左右翻面：小菜在左、達叔在右、往右走，跟酒館那段同一個方向。硬幣模型先反一次。"""
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = f"{ROOT}/build/road"
NAMES = ["1 回家的路上", "2 小菜問達叔", "3 達叔停下，伸出拳頭", "4 鏡頭往拳頭推近",
         "5 小菜忍不住靠過去", "6 達叔笑了，還是不打開", "7 打開手，硬幣給小菜", "8 月亮下繼續走"]


def render(todo, film=None):
    sys.argv = ["x", "12", "0", "1", "27"]
    import bpy
    from mathutils import Matrix, Vector as V

    import ep1_film as e
    from ep1_film import faces, s3, sb
    rot = Matrix.Rotation
    st = e.Stage()
    m, x = e.night(st, 0, 0)
    sc, cam = bpy.context.scene, bpy.context.scene.camera
    for o in list(bpy.data.objects):                        # 擋在鏡頭和月亮前面的樹
        if o.name.startswith("scroll_tree"):
            c = sum((o.matrix_world @ V(q) for q in o.bound_box), V()) / 8
            if (-22 < c.x < 9 and c.y < 0) or math.hypot(c.x + 5.4, c.y - 11.5) < 6 or (abs(c.x - .7) < 7 and c.y > 0):
                bpy.data.objects.remove(o)
    st.go(0)
    lamp = [(o, o.matrix_world.copy()) for o in st.lamp]
    h0 = m.matrix_world @ m.pose.bones["hand.L"].tail
    base = {m.name: (-.9, 0, 3.72, .86), x.name: (2.35, -.4, 3.08, .70)}
    coin = s3.coin_solid(V((0, 0, 0)))
    face = rot(math.pi, 4, "Z")

    def place(p, mat, glow):
        for o in coin:
            o.matrix_world = Matrix.Translation(p) @ (Matrix.Scale(max(glow, .01), 4) if "glow" in o.name else mat @ Matrix.Diagonal((-1, 1, 1, 1)))

    def figure(r, walk=.5, nod=None, R=None, L=None, turn=0, tilt=0, shift=(0, 0, 0), jaw=0, neck=None):
        """walk 0–1 是腳步；手臂座標相對骨盆，正的是面向的方向；turn=180 是轉身；tilt 正的往前傾。"""
        cx, y, z, k = base[r.name]
        A, B, W = st.legs[r.name]
        for n in A:
            if n != "jaw":
                r.pose.bones[n].matrix_basis = A[n].lerp(B[n], walk)
        r.matrix_world = W.copy()
        bpy.context.view_layer.update()
        at = lambda f, h: s3.px(cx - f * k, y, z + h * k)
        if neck:
            sb.aim(r, "neck", *at(*neck), y)
        if nod is not None:
            sb.aim(r, "head", *at(nod, 3.45), y)
        for sd, q in (("R", R), ("L", L)):
            if q:
                sb.arm(r, sd, *(at(*p) for p in q), y)
        hip = r.matrix_world @ r.data.bones["pelvis"].head_local
        lean = Matrix.Translation(hip) @ rot(math.radians(-tilt), 4, "Y") @ Matrix.Translation(-hip)
        spin = Matrix.Translation(hip) @ rot(math.radians(turn), 4, "Z") @ Matrix.Translation(-hip)
        r.matrix_world = Matrix.Translation(V(shift)) @ spin @ lean @ W
        bpy.context.view_layer.update()
        faces.mouth(r, jaw)
        if r is m:
            for o, w in lamp:
                h1 = (r.matrix_world @ m.pose.bones["hand.L"].tail)
                o.matrix_world = Matrix.Translation(h1) @ spin.to_3x3().to_4x4() @ Matrix.Translation(-h0) @ w
        bpy.context.view_layer.update()

    def fingers(r, side, a, b=None, k=0):
        faces.grip(r, a, side=side, other=b, mix=k)

    def set_hand(r, sd, to, up):
        """整隻手擺正：手背到指節朝 to，手指往 up（1 上、-1 下）的方向彎。側面看才是一個完整的拳頭。"""
        W, pb, to = r.matrix_world, r.pose.bones[f"hand.{sd}"], V(to).normalized()
        F = lambda k, j: W @ r.pose.bones[f"finger{k}_{j}.{sd}"].head
        fingers(r, sd, "fist")
        h = W @ pb.head
        a = (sum((F(k, 0) for k in range(4)), V()) / 4 - h).normalized()
        w = F(3, 0) - F(0, 0)
        w = (w - a * w.dot(a)).normalized()
        curl = sum((F(k, 2) - F(k, 0) for k in range(4)), V())
        side = a.cross(w)
        want = V((0, 0, up)) - to * (to.z * up)
        want.normalize()
        if curl.dot(side) < 0:                              # 手指彎的那一側要朝 want
            want = -want
        A = Matrix((a, w, side)).transposed()
        B = Matrix((to, want.cross(to), want)).transposed()
        Q = (B @ A.inverted()).to_4x4()
        pb.matrix = W.inverted() @ Matrix.Translation(h) @ Q @ Matrix.Translation(-h) @ W @ pb.matrix
        bpy.context.view_layer.update()

    def palm(r, s):
        q = sum((r.matrix_world @ r.pose.bones[f"finger{k}_0.{s}"].head for k in range(4)), V()) / 4
        return (r.matrix_world @ r.pose.bones[f"hand.{s}"].head).lerp(q, .8)

    def fist():
        set_hand(m, "R", (1, 0, .05), -1)
        fingers(m, "R", "fist")
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1080, 1920, int(os.environ.get("PCT", 25))
    sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.denoiser = 16, True, "OPENIMAGEDENOISE"

    def shoot(n, pos, at, focus, lens=40, stop=.5):
        pos, at, focus = V(pos), V(at), V(focus)
        cam.location = pos
        cam.rotation_euler = (at - pos).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        cam.data.dof.focus_distance = (focus - pos).length
        cam.data.dof.aperture_fstop = stop
        sc.render.filepath = f"{OUT}/{n}.png"
        bpy.ops.render.render(write_still=True)
    orbit = lambda a, r, z, c=.7: V((c + r * math.sin(math.radians(a)), -r * math.cos(math.radians(a)), z))
    DOWN, HANG = ((-.45, .75), (-.10, .05), (.05, -.25)), ((.45, .75), (.65, .05), (.68, -.28))
    FIST = ((.45, 1.00), (1.25, 1.03), (1.70, 1.06))
    SIDE = ((-.45, .90), (-.85, .45), (-1.0, .10))         # 停下來以後，提燈垂在身體另一側，不擋拳頭
    os.makedirs(OUT, exist_ok=True)
    if film:
        from types import SimpleNamespace
        return film(todo, SimpleNamespace(**locals()))
    for n in todo:
        place(V((0, 0, -30)), face, 0)
        fingers(x, "L", "relax"), fingers(x, "R", "relax"), fingers(m, "R", "relax")
        if n == 1:
            figure(m, .95, .05, DOWN); figure(x, .1, .35, DOWN, HANG)
            shoot(n, orbit(-30, 13.5, 3.0), (.6, 0, 6.3), (.7, 0, 5), 38)
        elif n == 2:                                        # 小菜快步跟上，攤手問；達叔繼續走
            figure(m, .2, .05, DOWN); figure(x, .9, -.05, ((-.35, .85), (.30, 1.0), (.55, 1.15)), ((.50, .95), (1.05, 1.45), (1.35, 1.75)), tilt=5, jaw=.7)
            h = e.spot(x)
            shoot(n, h + V((-3.6, -7.4, -.5)), h + V((-.75, 0, .05)), h, 46)
        elif n == 3:
            figure(m, .5, .12, FIST, SIDE, turn=180, tilt=3); fist(); figure(x, .5, .05, DOWN, HANG, tilt=-4)
            shoot(n, orbit(-4, 11.2, 3.6), (.72, 0, 5.55), palm(m, "R"), 42)
        elif n == 4:
            figure(m, .5, .20, FIST, SIDE, turn=180, tilt=4); fist(); figure(x, .5, .12, DOWN, HANG, tilt=2)
            f = palm(m, "R")
            shoot(n, f + V((.12, -4.0, -.25)), f + V((.12, 0, .28)), f, 46, .4)
        elif n == 5:                                        # 彎腰、伸長脖子，鼻子快碰到拳頭
            figure(m, .5, .26, FIST, SIDE, turn=180, tilt=4); fist(); figure(x, .5, .22, DOWN, HANG, tilt=15, shift=(-.10, .4, -.02), neck=(.30, 3.0))
            f, h = palm(m, "R"), e.spot(x)
            c = f.lerp(h, .45)
            shoot(n, c + V((0, -5.0, -.3)), c + V((0, 0, .15)), f, 46, .6)
        elif n == 6:                                        # 頭往後仰笑；拳頭還握著
            figure(m, .5, -.12, FIST, SIDE, turn=180, tilt=-4, jaw=1.0); fist(); figure(x, .5, .15, DOWN, HANG, tilt=13, shift=(-.08, .4, -.02), neck=(.30, 3.0), jaw=.3)
            f = palm(m, "R")
            shoot(n, f + V((-.30, -9.0, -.6)), f + V((-.30, 0, .55)), f, 46, .6)
        elif n == 7:                                        # 達叔的手在上面打開，硬幣落在小菜的手心
            figure(x, .5, .60, DOWN, ((.45, .80), (.95, 1.00), (1.45, 1.05)), tilt=8, shift=(-.1, .4, 0)); set_hand(x, "L", (-1, 0, .05), 1); fingers(x, "L", "open", "relax", .5)
            p = palm(x, "L") + V((-.10, 0, .13))
            figure(m, .5, .45, ((.45, 1.10), (1.20, 1.38), (1.75, 1.35)), SIDE, turn=180, tilt=6); set_hand(m, "R", (1, 0, -.15), -1); fingers(m, "R", "relax", "open", .3)
            place(p, rot(math.radians(-55), 4, "X") @ face, .34)
            shoot(n, p + V((-.05, -5.2, .5)), p + V((-.05, 0, .55)), p, 46, .5)
        else:
            figure(m, .1, .02, DOWN); figure(x, .95, .02, DOWN, HANG)
            shoot(n, orbit(2, 24, 4.2), (.7, 0, 8.6), (.7, 0, 5), 40, .8)


def sheet():
    from PIL import Image, ImageOps

    import craft
    from ep1_cut import write
    W, H = 432, 768
    b = Image.new("RGB", (4 * (W + 12) + 12, 2 * (H + 76)), (20, 15, 10))
    for i, name in enumerate(NAMES):
        im = craft.finish(ImageOps.mirror(Image.open(f"{OUT}/{i + 1}.png")), 1., (540, 960)).resize((W, H))
        r, c = divmod(i, 4)
        at = 12 + c * (W + 12), r * (H + 76)
        b.paste(im, at)
        b.paste(write(Image.new("RGB", (W, 66), (20, 15, 10)), name, 30, 32), (at[0], at[1] + H + 4))
    b.save(f"{ROOT}/renders/ep1_road_boards.jpg", quality=90)


if __name__ == "__main__":
    if sys.argv[1] == "one":
        render([int(v) for v in sys.argv[2:]])
    else:
        sheet()
