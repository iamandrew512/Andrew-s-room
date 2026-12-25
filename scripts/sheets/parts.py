# 角色零件圖：同一台正交攝影機逐件拍，去背存檔。 parts.py da|cai|folk
import sys, os, json; sys.path.insert(0, "scripts")
import scene3d as s3, bpy
from mathutils import Vector
sb = s3.sb; sb.POSE = 0; who = sys.argv[1]
OUT = f"/tmp/claude-0/s/317301363201/scratchpad/parts/{who}"; os.makedirs(OUT, exist_ok=True)
m, x = sb.load()
folk = s3.cast(m, "cap", "lady", "youth", "cloak") if who == "folk" else []
s3.clear(); sc = bpy.context.scene
rig = {"da": m, "cai": x}.get(who)
cd = bpy.data.cameras.new("c"); co = bpy.data.objects.new("c", cd); sc.collection.objects.link(co); sc.camera = co
cd.type = "ORTHO"; cd.ortho_scale = 10; co.location = (.4, -30, 5.6); co.rotation_euler = (1.5708, 0, 0)
W = 1200; sc.render.resolution_x = sc.render.resolution_y = W; sc.render.resolution_percentage = 100
sc.render.film_transparent = True; sc.render.image_settings.color_mode = "RGBA"; sc.cycles.samples = 24
def shoot(name, objs):
    objs = set(objs)
    for o in list(bpy.data.objects):
        if o.type not in ("CAMERA", "ARMATURE", "EMPTY"): o.hide_render = o not in objs
    sc.render.filepath = f"{OUT}/{name}.png"; bpy.ops.render.render(write_still=True)
P = lambda v: [W / 2 + (v.x - .4) / 10 * W, W / 2 - (v.z - 5.6) / 10 * W]
if rig:
    kids = [o for o in rig.children if o.type == "MESH"]
    base = lambda o: o.name.split(".0")[0] if o.name.endswith(".001") and rig is x else o.name
    bone = lambda *b: [o for o in kids if o.parent_bone in b]
    pick = lambda *p: [o for o in kids if base(o).startswith(p)]
    hand = lambda s: [o for o in kids if o.parent_bone == f"hand.{s}" or (o.parent_bone.startswith("finger") and o.parent_bone.endswith(s))]
    hat, hair = pick("tophat", "hatband"), pick("hair", "a_hair")
    cape = [o for o in bone("chest") if not base(o).startswith("bow")]
    G = {"full": kids, "head": [o for o in bone("head") if o not in hat + hair], "hair": hair, "neck": bone("neck"),
         "cape": cape, "torso": bone("spine", "pelvis") if rig is x else [o for o in bone("spine", "pelvis") if not o.name.startswith("tail")],
         "upperarm": bone("upperarm.L"), "forearm": bone("forearm.L"), "hand": hand("L"), "hand_down": hand("R"),
         "thigh": bone("thigh.L"), "shin": bone("shin.L"), "foot": bone("foot.L")}
    if hat: G["hat"] = hat; G["tails"] = pick("tail")
    for k, v in G.items(): shoot(k, v)
    B = {b.name: [P(rig.matrix_world @ b.head), P(rig.matrix_world @ b.tail)] for b in rig.pose.bones}
    json.dump(B, open(f"{OUT}/bones.json", "w"))
else:
    for k, r in zip(("cap", "lady", "youth", "cloak"), folk): shoot(k, r.children)
    def prop(name, fn):
        before = set(bpy.data.objects); fn(); new = [o for o in set(bpy.data.objects) - before if o.type == "MESH" and "halo" not in o.name and "glow" not in o.name]
        cd.ortho_scale = 2.2; co.location = (.4, -30, 5.6); shoot(name, new)
        for o in set(bpy.data.objects) - before: o.hide_render = True
    prop("coin", lambda: s3.coin3((.4, 0, 5.6), .5, glow=False)); prop("candle", lambda: s3.candle(.4, 0, 5.0))
    prop("mug", lambda: s3.mug(.4, 0, 5.2, kind="tankard")); prop("goblet", lambda: s3.mug(.4, 0, 5.2, kind="goblet")); prop("lantern", lambda: s3.hanging(.4, 0, 5.4, 6.4))
