import sys, os; sys.path.insert(0, "scripts")
import animatic as an, scene3d as s3, craft, bpy
from PIL import Image
w, g, res = sys.argv[1], sys.argv[2], int(sys.argv[3])
s3.SHOTS[0] = lambda: s3.handshot(w == "da", g); path = an.build(0, 1); sc = bpy.context.scene
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1080, 1920, res
sc.cycles.samples = 20; sc.cycles.use_denoising = True; sc.cycles.denoiser = "OPENIMAGEDENOISE"
an.place_camera(path, 0, 0, (0, 0)); f = f"/tmp/claude-0/s/317301363201/scratchpad/hand/s_{w}_{g}"
sc.render.filepath = f + "_raw.png"; bpy.ops.render.render(write_still=True); craft.finish(Image.open(sc.render.filepath), 3.0).save(f + ".png")
