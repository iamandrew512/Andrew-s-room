"""轉硬幣到拿起的五張草圖。ep1_coin_boards.py 張號(1-4)"""
import math
import os
import sys

N = int(sys.argv[1])
sys.argv = ["x", "11", "0", "1", "30"]
import bpy
from mathutils import Matrix, Quaternion, Vector

import ep1_film as e
from ep1_film import faces, s3, sb

TOP = s3.TOP
sb.POSE = 1
m, x = sb.load()
cap, lady, youth = s3.cast(m, "cap", "lady", "youth")
s3.arena(.92)
F = s3.folk
low = N == 3
s3.uncle_da(m, .15, .25, offer=.25 if low else 1.0, lean=14 if low else 4, turn=24)
e.raise_wrist(m) if not low else None
F(cap, -3.05, -1.3, True, lean=13 if low else 6, hand=(1.2, .5), turn=10, nod=.5 if low else 0)
F(lady, -2.75, .95, True, .78, lean=11 if low else 4, hand=(1.1, .55), turn=30, nod=.5 if low else 0)
F(youth, 2.3, 1.2, False, .79, lean=12 if low else 5, hand=(1.2, .55), turn=16, nod=.5 if low else 0)
s3.xiao_cai(x, 3.3, -1.9, turn=-14, scale=.78)
faces.grip(m, "pinch")
bpy.context.view_layer.update()
sc = bpy.context.scene

if N in (1, 2, 5):                                                  # 俯視：只有桌面和硬幣
    for o in sc.objects:
        if o.type == "MESH":
            o.hide_render = True
    c = Vector((0, -2.1, TOP + .08))
    if N == 1:
        wood = s3.lit("board_wood", (.60, .42, .20), .55, .9, (.25, 3.0, 1), .30)
        sb.mesh("tabletop", [c + Vector((u, v, -.08)) for u, v in ((-4, -5), (4, -5), (4, 5), (-4, 5))], [(0, 1, 2, 3)], wood)
    parts = s3.coin_solid(c)
    tilt = Matrix.Rotation(math.radians(38 if N == 1 else 90), 4, "X")          # 正面朝 -y：轉 90 度就躺平朝上
    for o in parts:
        o.matrix_world = Matrix.Translation(c) @ (Matrix.Scale(.55 if N == 1 else .75, 4) if "glow" in o.name else tilt) @ Matrix.Translation(-c)
    pos, at, lens = c + Vector((0, -.001, 1.9)), c, 50
else:
    tipw = e.tip(m)
    parts = s3.coin_solid(tipw)
    for o in parts:
        if "glow" in o.name:
            o.matrix_world = Matrix.Translation(tipw) @ Matrix.Scale(.45, 4) @ Matrix.Translation(-tipw)
    head = e.spot(m)
    mid = tipw.lerp(head, .45)
    if N == 3:                                              # 剛拿起：硬幣和半張臉
        pos, at, lens = mid + Vector((-.5, -4.3, .1)), mid + Vector((-.15, 0, -.05)), 52
    else:                                                   # 舉起來，大家跟著抬頭
        pos, at, lens = mid + Vector((-.3, -8.2, -.2)), mid + Vector((-.35, 0, -.1)), 44

cam = sc.camera
cam.location = pos
cam.rotation_euler = (at - pos).to_track_quat("-Z", "Y").to_euler()
cam.data.lens = lens
cam.data.dof.focus_distance = (at - pos).length
cam.data.dof.aperture_fstop = .4
s3.follow(e.behind(pos, at) if N > 2 else pos)
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1080, 1920, 33
sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.denoiser = 10, True, "OPENIMAGEDENOISE"
if N == 5:                                                   # 倒下後：不發光，只有硬幣
    for o in parts:
        o.hide_render = "glow" in o.name
sc.render.filepath = f"{sb.ROOT}/build/boards/{N}.png"
bpy.ops.render.render(write_still=True)
