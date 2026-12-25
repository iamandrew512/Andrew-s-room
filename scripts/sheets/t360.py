# t360.py heads | bodies A-B | parts | acts
import sys, os, math; sys.path.insert(0, "scripts")
import scene3d as s3, faces, bpy
from mathutils import Vector
sb = s3.sb; sb.POSE = 0; OUT = "/tmp/claude-0/s/317301363201/scratchpad/t360"
m, x = sb.load(); R = dict(zip(("cap", "lady", "youth", "cloak"), s3.cast(m, "cap", "lady", "youth", "cloak"))); R["da"], R["cai"] = m, x
s3.clear(); sc = bpy.context.scene
cd = bpy.data.cameras.new("c"); co = bpy.data.objects.new("c", cd); sc.collection.objects.link(co); sc.camera = co; cd.type = "ORTHO"
sc.render.resolution_percentage = 100; sc.cycles.samples = 12; sc.render.film_transparent = True; sc.render.image_settings.color_mode = "RGBA"
def only(objs):
    objs = set(objs)
    for o in list(bpy.data.objects):
        if o.type != "ARMATURE": o.hide_render = o not in objs
def shoot(name, c, a, w, h, size):
    t = math.radians(a); co.location = c + Vector((20 * math.sin(t), -20 * math.cos(t), 0)); co.rotation_euler = (math.pi / 2, 0, t)
    cd.ortho_scale = size; sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.filepath = f"{OUT}/{name}.png"; bpy.ops.render.render(write_still=True)
k = sys.argv[1]; A = range(0, 360, 45)
def bone(r, *b): return [o for o in r.children if o.parent_bone in b]
if k == "heads":
    for w in sys.argv[2:]:
        r = R[w]; only(bone(r, "head", "jaw", "neck")); H = r.matrix_world @ r.pose.bones["head"].head
        for j in (0, 1):
            faces.mouth(r, j)
            for a in A: shoot(f"head_{w}_{j}_{a}", H + Vector((.05, 0, .28 if w in ("da", "cloak") else .0)), a, 340, 400, 2.7)
if k == "bodies":
    for w in sys.argv[2:]:
        r = R[w]; only(r.children); c = r.matrix_world @ r.pose.bones["pelvis"].head
        for a in A: shoot(f"body_{w}_{a}", Vector((c.x, c.y, 5.6)), a, 400, 800, 9.4)
if k == "parts":
    r = m; hand = [o for o in r.children if o.parent_bone == "hand.L" or (o.parent_bone.startswith("finger") and o.parent_bone.endswith("L"))]
    J = {"hat": [o for o in r.children if o.name.startswith(("tophat", "hatband"))], "jaw": bone(r, "jaw"), "cape": [o for o in bone(r, "chest") if not o.name.startswith("bow")],
         "tails": [o for o in r.children if o.name.startswith("tail")], "hand": hand, "torso": [o for o in bone(r, "spine", "pelvis") if not o.name.startswith("tail")], "foot": bone(r, "foot.L")}
    J["scarf"] = [o for o in x.children if o.name.startswith("a_scarf")]; J["hair"] = [o for o in x.children if o.name.startswith("a_hair")]
    for n, objs in J.items():
        only(objs); v = [o.matrix_world @ Vector(q) for o in objs for q in o.bound_box]
        lo, hi = Vector([min(q[i] for q in v) for i in range(3)]), Vector([max(q[i] for q in v) for i in range(3)])
        for a in A: shoot(f"part_{n}_{a}", (lo + hi) / 2, a, 300, 300, max(math.hypot(hi.x - lo.x, hi.y - lo.y), hi.z - lo.z) * 1.04)
if k == "acts":
    for w, names in (("cai", ("look", "frozen", "sad", "puzzled")), ("da", ("calm", "speak", "offer", "teach")), ("cap", ("brush",)), ("lady", ("chat",)), ("youth", ("lean",)), ("cloak", ("shock",))):
        for n in names:
            r = R[w]; faces.act(r, n); only(r.children); c = r.matrix_world @ r.pose.bones["pelvis"].head
            coin = []
            if n == "offer":
                coin = s3.coin3(s3.hand_at(r) + Vector((0, -.05, .14)), glow=False)
                for o in coin: o.hide_render = False
            shoot(f"act_{w}_{n}", Vector((c.x - .5, c.y, c.z + 1.15)), 0, 520, 620, 5.4)
            for o in coin: bpy.data.objects.remove(o)

if k == "talk":
    w, n, i0, i1 = sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]); r = R[w]; faces.act(r, n); only(r.children)
    c = r.matrix_world @ r.pose.bones["chest"].head; N = 84
    say = [0, .5, .9, .4, .1, .7, .3, .8, .2, 0, 0, .6]
    for i in range(i0, i1):
        faces.mouth(r, say[(i * 7 // 12 + i) % 12] if i % 28 < 21 else 0)
        shoot(f"v/{w}_{i:03d}", Vector((c.x, c.y, c.z + .35)), i * 360 / N, 540, 800, 8.2)
