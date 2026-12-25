"""木偶的頭：沒有眼睛，只看輪廓。下巴是真的骨頭，會開合；情緒靠嘴巴、頭的角度和肢體。"""
import math
import bpy
from mathutils import Matrix, Vector


def build(rig, young=False):
    import storyboard as sb
    ctx = bpy.context
    ctx.view_layer.update()
    if rig.data.users > 1:
        rig.data = rig.data.copy()
    H = rig.matrix_world @ rig.pose.bones["head"].head
    s = 1.1 if young else 1.0
    hinge = H + Vector((.04, 0, -.10)) * s
    olds = [o for o in rig.children if o.parent_bone == "head" and o.name.startswith(("head_m", "a_headbase", "muzzle", "chin", "a_chin", "goatee"))]
    verts = [hinge + Vector((x, y, z)) * s for y in (-1, 1) for x, z in ((-1.2, -.36), (.0, .0), (-.02, -1.2), (-1.2, -1.2))]
    cutter = sb.mesh("mouth_cutter", verts, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], sb.M_("ink_deep"))
    jaw, skull = [], []
    for o in olds:
        me = o.data.copy()
        me.transform(o.matrix_world)
        name = o.name.split(".")[0]
        n = bpy.data.objects.new(name, me)
        ctx.scene.collection.objects.link(n)
        if name in ("goatee", "chin", "a_chin"):
            jaw.append(n)
            continue
        for op, group in (("INTERSECT", jaw), ("DIFFERENCE", skull)):
            mod = n.modifiers.new("cut", "BOOLEAN")
            mod.object, mod.operation, mod.solver, mod.material_mode = cutter, op, "EXACT", "TRANSFER"
            ctx.view_layer.update()
            me = bpy.data.meshes.new_from_object(n.evaluated_get(ctx.evaluated_depsgraph_get()))
            n.modifiers.remove(mod)
            if len(me.vertices):
                q = bpy.data.objects.new(("jaw_" if op == "INTERSECT" else "skull_") + name, me)
                ctx.scene.collection.objects.link(q)
                group.append(q)
        bpy.data.objects.remove(n)
    bpy.data.objects.remove(cutter)
    sb.remove(olds)

    pb = rig.pose.bones["head"]
    K = rig.data.bones["head"].matrix_local @ pb.matrix.inverted() @ rig.matrix_world.inverted()
    ctx.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    b = rig.data.edit_bones.new("jaw")
    b.head, b.tail, b.parent = K @ hinge, K @ (hinge + Vector((-.4, 0, -.1))), rig.data.edit_bones["head"]
    bpy.ops.object.mode_set(mode="OBJECT")
    ctx.view_layer.update()
    rig.data.bones["jaw"]["axis"] = tuple(K.to_3x3() @ Vector((0, 1, 0)))
    rig.data.bones["jaw"]["drop"] = tuple(K.to_3x3() @ Vector((-.05, 0, -.10)) * s)
    for o in skull:
        sb.attach(o, rig, "head")
    for o in jaw:
        sb.attach(o, rig, "jaw")
    if young:                                                        # 後腦的頭髮貼回頭皮
        for o in [o for o in rig.children if o.name.startswith("a_hair")]:
            M = o.matrix_world
            d = sum((M @ v.co for v in list(o.data.vertices)[:12]), Vector()) / 12 - H
            if d.x < -.15 and d.z < .14:
                bpy.data.objects.remove(o)
                continue
            if d.x > 0:
                o.data = o.data.copy()
                o.data.transform(M.inverted() @ Matrix.Translation(-d.normalized() * .09) @ M)
    return rig


def mouth(rig, amount):
    """0=閉嘴，0.3–0.7=說話，1=嚇到張大。"""
    b = rig.data.bones["jaw"]
    L = b.matrix_local.to_3x3().to_4x4()
    M = Matrix.Translation(Vector(b["drop"]) * amount) @ Matrix.Rotation(math.radians(-34 * amount), 4, Vector(b["axis"]))
    rig.pose.bones["jaw"].matrix_basis = L.inverted() @ M @ L
    bpy.context.view_layer.update()


# 肢體：左臂(上臂,前臂,手)、右臂(同)、上身前傾、脖子、頭、嘴。角度 0=往前、90=往上、-90=往下
ACT = {
    "calm":    ((-62, -12, 0), (-95, -85, -90), 0, 80, 86, 0),
    "look":    ((12, 48, 60), (-70, -35, -20), 10, 72, 84, .9),
    "frozen":  ((-70, -35, -10), (-105, -75, -70), -7, 96, 106, .55),
    "sad":     ((-86, -78, -88), (-94, -84, -90), 9, 42, 24, 0),
    "puzzled": ((-58, 78, 70), (-92, -80, -88), 3, 70, 62, .15),
    "speak":   ((-22, 32, 18), (-78, -22, 0), 4, 76, 84, .6),
    "offer":   ((14, 58, 66), (-80, -30, -10), 3, 74, 76, 0),
    "teach":   ((-42, 68, 84), (-108, -70, -80), 2, 78, 88, .4),
    "brush":   ((-52, 12, -30), (-92, -80, -85), -8, 92, 104, .25),
    "chat":    ((-36, 28, 8), (-72, -8, 10), 0, 80, 90, .6),
    "lean":    ((-55, -14, -5), (-60, -20, -5), 24, 55, 62, .1),
    "shock":   ((58, 82, 92), (118, 86, 88), -12, 98, 112, 1),
}


def act(rig, name, px=540, py=900, scale=.8, right=False, depth=0.0):
    import storyboard as sb
    L, R, lean, neck, head, jaw = ACT[name]
    sb.stand(rig, px, py, scale, depth, face_right=right, lean=-lean if right else lean)
    sg = 1 if right else -1

    def to(bone, deg):
        x, y = sb.screen(rig, bone)
        sb.aim(rig, bone, x + sg * 400 * math.cos(math.radians(deg)), y - 400 * math.sin(math.radians(deg)), 0)

    to("neck", neck)
    to("head", head)
    for side, a in (("L", L), ("R", R)):
        for bone, deg in zip(("upperarm", "forearm", "hand"), a):
            to(f"{bone}.{side}", deg)
    mouth(rig, jaw)


# ---------------------------------------------------------------- 配件貼身（轉一圈都不能懸空）
def _surface(objs):
    from mathutils.bvhtree import BVHTree
    v, f = [], []
    dg = bpy.context.evaluated_depsgraph_get()
    for o in objs:
        e = o.evaluated_get(dg)                                      # 要用加厚、細分之後的真正表面
        me, k = e.to_mesh(), len(v)
        v += [o.matrix_world @ p.co for p in me.vertices]
        f += [[k + i for i in p.vertices] for p in me.polygons]
        e.to_mesh_clear()
    return BVHTree.FromPolygons(v, f)


def snug(rig, buttons=4):
    """鈕扣沿著正面中線、菱形洞繞披風一圈，都用射線打到表面再貼上；肩、髖補上橫桿，圍巾繞滿一圈。"""
    import storyboard as sb
    bpy.context.view_layer.update()
    W, B = rig.matrix_world, rig.pose.bones
    kids = lambda *p: [o for o in rig.children if o.name.startswith(p)]
    cuts = bool(kids("cut"))
    sb.remove(kids("button", "lapel", "bow", "cut", "yoke"))
    deep, ink, cloth = sb.M_("ink_deep"), sb.M_("ink"), sb.M_("cloth")
    chest, spine, pelvis = (W @ B[b].head for b in ("chest", "spine", "pelvis"))
    # 肩與髖的橫桿
    for bone, a, b, r in (("chest", "upperarm.L", "upperarm.R", (.10, .15, .10)), ("pelvis", "thigh.L", "thigh.R", (.10, .13, .10))):
        p, q = W @ B[a].head, W @ B[b].head
        sb.attach(sb.tube("yoke", [p, p.lerp(q, .5), q], r, cloth), rig, bone)
    # 圍巾繞脖子一圈
    old = [o for o in rig.children if o.name.startswith("a_scarf") and "tail" not in o.name]
    if old:
        sb.remove(old)
        c = W @ B["neck"].head + Vector((0, 0, .02))
        n = 20
        ring = [c + Vector((.25 * math.cos(math.tau * i / n), .24 * math.sin(math.tau * i / n), .035 * math.sin(2 * math.tau * i / n) + .05 * math.cos(math.tau * i / n))) for i in range(n + 1)]
        sb.attach(sb.tube("a_scarf", ring, [.115 + .015 * math.sin(3 * math.tau * i / n) for i in range(n + 1)], cloth), rig, "chest")
    bpy.context.view_layer.update()
    # 頭髮：髮根離開頭皮的，推回去
    skull = _surface(kids("skull_"))
    for o in kids("v_part", "a_hair", "hair"):
        if o.parent_bone != "head" or len(o.data.vertices) not in (18, 36):
            continue
        M, n = o.matrix_world.copy(), len(o.data.vertices) // 3
        root = sum((M @ v.co for v in list(o.data.vertices)[:n]), Vector()) / n
        loc, nrm, _, dist = skull.find_nearest(root)
        if loc and dist > .01 and (root - loc).dot(nrm) > 0:
            o.data = o.data.copy()
            o.data.transform(M.inverted() @ Matrix.Translation(loc - nrm * .03 - root) @ M)
    # 鈕扣：從正前方打到衣服
    body = _surface([o for o in rig.children if o.type == "MESH" and o.parent_bone in ("spine", "pelvis", "chest") and not o.name.startswith(("cape", "tail", "a_scarf", "collar"))])
    for i in range(buttons):
        t = .12 + .72 * i / max(buttons - 1, 1)
        c = spine.lerp(chest, t)
        hit, nrm, _, _ = body.ray_cast(Vector((c.x - 5, c.y, c.z)), Vector((1, 0, 0)))
        if hit:
            sb.attach(_ball("button", hit, .042, deep), rig, "spine")
    # 披風的菱形洞：兩排，繞一整圈，跟著布面傾斜
    cape = kids("cape")
    if cuts and cape:
        tree, mat = _surface(cape), sb.M_("cutwork")
        axis = sum((o.matrix_world @ Vector(q) for o in cape for q in o.bound_box), Vector()) / (8 * len(cape))
        for row, (dz, size, n) in enumerate(((-.18, 1.0, 22), (.06, .62, 22))):
            for i in range(n):
                a = math.tau * (i + .5 * row) / n
                d = Vector((math.cos(a), math.sin(a), 0))
                hit, nrm, _, _ = tree.ray_cast(Vector((axis.x, axis.y, axis.z + dz)) + d * 4, -d)
                if not hit or (hit - axis).dot(d) < 0:
                    continue
                if nrm.dot(d) < 0:
                    nrm = -nrm
                nrm = (nrm + d).normalized()                          # 皺摺太陡時別讓洞翻過去
                up = (Vector((0, 0, 1)) - nrm * nrm.z).normalized()
                tan = up.cross(nrm)
                c = hit + nrm * .02
                pts = [c + up * .062 * size, c + tan * .036 * size, c - up * .062 * size, c - tan * .036 * size]
                sb.attach(sb.mesh("cut", pts, [(0, 1, 2, 3)], mat), rig, "chest")


def _ball(name, c, r, mat):
    import storyboard as sb
    n, m = 14, 8
    v = [c + r * Vector((math.sin(math.pi * j / m) * math.cos(math.tau * i / n), math.sin(math.pi * j / m) * math.sin(math.tau * i / n), math.cos(math.pi * j / m)))
         for j in range(m + 1) for i in range(n)]
    return sb.mesh(name, v, [(j * n + i, (j + 1) * n + i, (j + 1) * n + (i + 1) % n, j * n + (i + 1) % n) for j in range(m) for i in range(n)], mat)


# ---------------------------------------------------------------- 手：每根手指三節都能彎
# 順序：小指、無名指、中指、食指、拇指；每根三節的彎曲角度
GRIP = {
    "open":  ((0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0)),
    "relax": ((22, 26, 18), (18, 22, 16), (14, 18, 14), (10, 14, 10), (8, 8, 6)),
    "pinch": ((8, 14, 10), (14, 20, 14), (24, 30, 20), (44, 46, 22), (22, 20, 10)),
    "fist":  ((78, 92, 62), (80, 94, 62), (80, 94, 62), (76, 92, 62), (22, 72, 74)),
}


def grip(rig, name, side="L", other=None, mix=0.0):
    """手勢；給 other 和 mix 可以停在兩個手勢之間（張開到一半）。"""
    a, b = GRIP[name], GRIP[other or name]
    for f in range(5):
        for k in range(3):
            n = f"finger{f}_{k}.{side}"
            d, pb = rig.data.bones[n], rig.pose.bones[n]
            if "rest" not in pb:
                pb["rest"] = [c for row in pb.matrix_basis for c in row]
            r = list(pb["rest"])
            base = Matrix([r[i * 4:i * 4 + 4] for i in range(4)])
            deg = a[f][k] + (b[f][k] - a[f][k]) * mix
            L = d.matrix_local.to_3x3().to_4x4()
            sg = -1 if f == 4 else 1
            pb.matrix_basis = L.inverted() @ Matrix.Rotation(math.radians(sg * deg), 4, "Y") @ L @ base
    bpy.context.view_layer.update()
