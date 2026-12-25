import sys, os, math; sys.path.insert(0, "scripts")
import animatic as an, scene3d as s3, craft, bpy
from mathutils import Vector, Matrix
from PIL import Image
sb, TOP = s3.sb, s3.TOP
S = "build/boards"; os.makedirs(S, exist_ok=True)

def cam(pos, look, lens, roll=0, on=None):
    f = (Vector(on) - Vector(pos)).length / (Vector(look) - Vector(pos)).length if on else 1.0
    return [(0, pos, look, lens, roll, f), (1, pos, look, lens, roll, f)]

def coin(c, pos, r=.15):
    """硬幣轉向鏡頭。"""
    c = Vector(c); d = Vector(pos) - c
    R = Matrix.Translation(c) @ Matrix.Rotation(math.atan2(d.y, d.x) + math.pi / 2, 4, "Z") @ Matrix.Translation(-c)
    for o in s3.coin3(c, r): o.matrix_world = R @ o.matrix_world

def A():   # 開場：小菜肩後看進去
    m, x = sb.load(); cap, lady, youth = s3.cast(m, "cap", "lady", "youth"); s3.gone(m); s3.arena()
    s3.folk(cap, -3.2, -1.2, True, lean=-4, hand=(1.3, 1.5), turn=6); s3.mug(-1.75, -1.3, TOP + .85, tilt=-14, turn=170)
    s3.folk(lady, -1.3, .5, True, .78, lean=6, hand=(1.2, .7), turn=12)
    s3.folk(youth, 1.3, .5, False, .79, lean=5, hand=(1.4, 1.2), turn=12)
    s3.xiao_cai(x, 2.3, -5.6, turn=-50, scale=.8); s3.candle(-.2, -2.2); s3.mug(1.2, -1.8)
    return cam((3.0, -10.4, 5.1), (.25, -1.2, 6.5), 36, -1, on=(.6, -1.8, 6))

def B():   # 小菜亮硬幣：從朋友背後看他
    m, x = sb.load(); cap, lady = s3.cast(m, "cap", "lady"); s3.gone(m); s3.arena()
    s3.xiao_cai(x, 2.4, -1.2, turn=30, lift=.55, scale=.8)
    s3.gone(cap, lady)
    p = (-3.7, -7.2, 5.3); coin(s3.hand_at(x) + Vector((0, -.05, .14)), p, .17); s3.candle(1.9, -3.2); s3.mug(-.9, -2.4)
    return cam(p, (.55, -1.6, 6.25), 50, 1, on=(1.6, -1.6, 6))

def C():   # 小菜落單：從他身後，朋友在遠處
    m, x = sb.load(); cap, cloak = s3.cast(m, "cap", "cloak"); s3.gone(m); s3.arena()
    s3.xiao_cai(x, 3.0, .6, turn=8, droop=.5, scale=.8)
    s3.folk(cap, -3.4, -2.4, True, lean=4, hand=(1.2, .8), turn=-40)
    s3.folk(cloak, -1.5, -4.7, True, .84, hand=(1.1, .8), turn=150); s3.candle(-2.0, -2.9); s3.mug(1.5, -.2)
    return cam((5.0, 7.4, 5.7), (.9, -1.0, 6.5), 40, 0, on=(3.0, .6, 6))

def D():   # 達叔開口：貼著桌面往上看
    m, x = sb.load(); cap, = s3.cast(m, "cap"); s3.gone(x); s3.arena()
    s3.uncle_da(m, .5, .2, offer=.75); s3.folk(cap, -3.0, -1.3, True, lean=6, turn=8)
    s3.mug(-1.0, -3.0, turn=30, kind="goblet"); s3.candle(2.2, -1.6)
    return cam((-1.2, -8.4, 4.4), (-.45, 0, 6.75), 40, 2, on=(.4, 0, 6.5))

def E():   # 硬幣前、一圈臉在後
    m, x = sb.load(); cap, lady, cloak = s3.cast(m, "cap", "lady", "cloak"); s3.arena()
    s3.uncle_da(m, .9, .6, offer=1.0, turn=50)
    s3.folk(cap, -3.3, -1.6, True, lean=9, hand=(1.1, .5), turn=10); s3.folk(cloak, -1.7, -4.6, True, .84, lean=8, hand=(1.0, .5), turn=70)
    s3.folk(lady, 3.2, -3.3, False, .78, lean=8, hand=(1.0, .5), turn=-30); s3.xiao_cai(x, .6, -5.0, turn=-75, scale=.74)
    p = (-.9, 5.6, 5.9); coin(s3.hand_at(m) + Vector((0, -.05, .14)), p, .17); s3.candle(1.6, -2.8)
    return cam(p, (.0, -1.6, 6.3), 36, -2, on=(-.8, -.6, 6))

def F():   # 回家路上：從身後目送他們走向月亮
    m, x = sb.load(); s3.forest(moon=(-46, 25), near=False); s3.walkers(m, x)
    at = lambda dx, dz: s3.px(2.35 + dx * .7, -.4, 3.08 + dz * .7)
    sb.arm(x, "L", at(-.55, .7), at(-.95, 0), at(-1.0, -.3), -.4)
    p = Vector((10.5, -11.0, 3.0)); o = bpy.data.objects["moon"]; c = Vector((-46, 58, 25))
    o.matrix_world = Matrix.Translation(c) @ (p - c).to_track_quat("Z", "Y").to_matrix().to_4x4() @ Matrix.Scale(.5, 4)
    for n in bpy.context.scene.world.node_tree.nodes:
        if n.type == "VECT_MATH": n.inputs[1].default_value = (c - p).normalized()
        if n.type == "MAP_RANGE": n.inputs["From Min"].default_value, n.inputs["From Max"].default_value = .9974, .9979
    return cam(tuple(p), (-.6, .6, 6.6), 40, 0, on=(.5, 0, 4))

k = sys.argv[1]; i = "ABCDEF".index(k)
s3.SHOTS[i] = globals()[k]
if hasattr(an, "SHOTS") and isinstance(an.SHOTS, list) and callable(an.SHOTS[0]): an.SHOTS[i] = globals()[k]
path = an.build(i, 1); sc = bpy.context.scene
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1080, 1920, int(sys.argv[2])
sc.cycles.samples = 20; sc.cycles.use_denoising = True; sc.cycles.denoiser = "OPENIMAGEDENOISE"
an.place_camera(path, 0, 0, (0, 0)); sc.render.filepath = f"{S}/board_{k}_raw.png"
bpy.ops.render.render(write_still=True)
craft.finish(Image.open(sc.render.filepath), 3.0).save(f"{S}/board_{k}.png")
