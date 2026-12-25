import sys, os; sys.path.insert(0, "scripts")
import animatic as an, scene3d as s3, craft, bpy
from PIL import Image
sb = s3.sb; k = sys.argv[1]
def one(p, l, f): return [(0, p, l, f, 0), (1, p, l, f, 0)]
def empty(fn, c):
    def g():
        m, x = sb.load(); s3.gone(m, x); fn(); return c
    return g
def table_set():
    s3.arena(); s3.candle(-1.4, -2.4); s3.mug(-.2, -2.0); s3.mug(1.1, -2.6, kind="goblet")
def hand(master):
    def g():
        s3.closeup(master); return one((0, -10.4, 5.4), (.1, -1.8, 5.85), 52)
    return g
J = {"front": (1, empty(table_set, one((0, -13, 5.8), (0, 0, 6.9), 34))), "back": (1, empty(table_set, one((5.5, 6.5, 5.6), (-.5, -2, 6.9), 32))),
     "hearth": (1, empty(lambda: s3.room(glow=(.8, 6.4), lamp=1.5, hearth=True), one((-3, -14, 5.4), (-2.4, 0, 6.2), 34))),
     "forest": (1, empty(lambda: s3.forest(near=False), one((0, -20, 3.6), (.5, 0, 8.6), 36))),
     "fist": (0, hand(True)), "open": (1, hand(False))}
pose, fn = J[k]; s3.SHOTS[0] = fn; path = an.build(0, pose); sc = bpy.context.scene
if k == "open":
    for o in list(bpy.data.objects):
        if o.name.startswith("coin"): o.hide_render = True
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1080, 1920, 40
sc.cycles.samples = 20; sc.cycles.use_denoising = True; sc.cycles.denoiser = "OPENIMAGEDENOISE"
an.place_camera(path, 0, 0, (0, 0)); sc.render.filepath = f"/tmp/claude-0/s/317301363201/scratchpad/sets/{k}_raw.png"
bpy.ops.render.render(write_still=True); craft.finish(Image.open(sc.render.filepath), 3.0).save(sc.render.filepath.replace("_raw", ""))
