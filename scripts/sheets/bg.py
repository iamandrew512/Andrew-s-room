import sys, os, math; sys.path.insert(0, "scripts")
import animatic as an, scene3d as s3, craft, bpy
from mathutils import Vector
from PIL import Image
sb = s3.sb; S = "/tmp/claude-0/s/317301363201/scratchpad/bg"; k = sys.argv[1]; res = int(sys.argv[2])
def scene():
    m, x = sb.load(); s3.gone(m, x)
    if k == "inn":
        s3.arena(); s3.candle(-1.4, -2.4); s3.mug(-.2, -2.0); s3.mug(1.1, -2.6, kind="goblet")
    else: s3.grove()
    return []
s3.SHOTS[0] = scene; an.build(0, 1); sc = bpy.context.scene
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1080, 1920, res
sc.cycles.samples = 16; sc.cycles.use_denoising = True; sc.cycles.denoiser = "OPENIMAGEDENOISE"
for v in sys.argv[3:]:
    if k == "inn":
        c = s3.CENTER; a, r, z, lz, f = {"low": (20, 9, 4.3, 8.2, 28), "high": (-35, 10.5, 9.8, 4.6, 30)}.get(v) or (float(v), 9, 5.8, 6.9, 30)
    else:
        c = Vector((.7, 0, 0)); a, r, z, lz, f = {"low": (-20, 12, 1.0, 9.5, 28), "high": (150, 15, 10.5, 4.2, 30)}.get(v) or (float(v), 14, 3.2, 7.4, 30)
    t = math.radians(a); p = (c.x + r * math.sin(t), c.y - r * math.cos(t), z)
    an.place_camera([(0, p, (c.x, c.y, lz), f, 0, 1), (1, p, (c.x, c.y, lz), f, 0, 1)], 0, 0, (0, 0))
    sc.render.filepath = f"{S}/{k}_{v}_raw.png"; bpy.ops.render.render(write_still=True)
    craft.finish(Image.open(sc.render.filepath), 3.0).save(f"{S}/{k}_{v}.png")
