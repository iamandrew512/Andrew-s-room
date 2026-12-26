"""開場：小菜把硬幣變不見，沒有人看見。分鏡圖八格，最後一格＝打翻酒杯那段的第 1 格。ep1_open.py one 格… | sheet；PCT=解析度%。
場景跟 ep1_spill.py 同一個（小菜在右，拼圖時翻面變成在左）。"""
import math
import os
import sys

import ep1_spill as sp

ROOT = sp.ROOT
OUT = f"{ROOT}/build/open"
NAMES = ["1 黑暗中，硬幣翻轉落下", "2 掉進小菜手心", "3 握起來", "4 打開，不見了", "5 他抬頭，等大家驚呼", "6 鏡頭移過去：都在聊天", "7 沒有人看見", "8 不甘心，再拿一枚"]


def run(todo, S):
    import bpy
    from mathutils import Matrix, Vector as V
    x, m, B, faces, s3, cam, sc, W, rot = S.x, S.m, S.B, S.faces, S.s3, S.cam, S.sc, S.W, S.rot
    os.makedirs(OUT, exist_ok=True)

    def shoot(n, pos, at, focus, lens=50, stop=.4):
        pos, at, focus = V(pos), V(at), V(focus)
        cam.location = pos
        cam.rotation_euler = (at - pos).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        cam.data.dof.focus_distance = (focus - pos).length
        cam.data.dof.aperture_fstop = stop
        s3.follow(S.e.behind(pos, at))
        sc.render.filepath = f"{OUT}/{n}.png"
        bpy.ops.render.render(write_still=True)
    s3.gone(m)
    SHOW = ((-.75, 1.15), (-1.45, 1.40), (-2.0, 1.45))      # 手往朋友那邊遞出去
    for n in todo:
        S.clear()
        S.place(V((0, 0, -9)), S.face, 0)
        S.cup(S.CUP, 0)
        s3.mug(-1.35, -1.6, turn=30)
        S.chat()
        s3.folk(S.lady, -3.45, 1.7, True, .78, lean=4, hand=(1.15, .9), turn=14)      # 跟另一位拉開，頭才不會疊在一起
        faces.mouth(S.lady, .45)
        S.cai(S.FRONT, S.REST, lean=3, roll=S.UPR, lgrip=("open", "relax", .35))
        h = S.palm()
        if n == 1:                                          # 只有硬幣亮著
            hidden = [o for o in sc.objects if o.type not in ("CAMERA", "LIGHT") and o not in S.coin and not o.hide_render]
            for o in hidden:
                o.hide_render = True
            p = h + V((0, 0, 1.6))
            S.place(p, rot(math.radians(18), 4, "Z") @ rot(math.radians(-28), 4, "X") @ S.face, .34)
            shoot(n, p + V((0, -1.15, .05)), p + V((0, 0, -.06)), p)
            for o in hidden:
                o.hide_render = False
        elif n == 2:
            p = h + V((-.03, -.04, .12))
            S.place(p, rot(math.radians(-58), 4, "X") @ S.face, .45)
            shoot(n, h + V((.10, -2.9, .75)), h + V((.05, 0, .22)), p)
        elif n == 3:
            S.cai(S.FRONT, S.REST, lean=4, roll=S.UPR, lgrip=("fist", None, 0))
            h = S.palm()
            shoot(n, h + V((.12, -3.1, .55)), h + V((.06, 0, .20)), h)
        elif n == 4:
            S.cai(S.FRONT, S.REST, lean=5, roll=S.UPR, lgrip=("open", None, 0))
            h = S.palm()
            shoot(n, h + V((.15, -3.4, .55)), h + V((.10, 0, .28)), h)
        elif n == 5:                                        # 手還攤著，得意地抬頭
            S.cai(SHOW, S.REST, lean=3, roll=S.UPR, head=(-.75, 3.75), lgrip=("open", None, 0))
            faces.mouth(x, .55)
            h = S.palm()
            shoot(n, h + V((.75, -5.6, .35)), h + V((.55, 0, .75)), S.e.spot(x), 46)
        elif n == 6:
            S.cai(SHOW, S.REST, lean=5, roll=S.UPR, head=(-.75, 3.55), lgrip=("open", None, 0))
            shoot(n, (-1.75, -7.4, 5.7), (-1.95, 0, 5.75), (-2.2, 1.4, 6), 44, .6)
        elif n == 7:                                        # 拉開：一邊熱鬧，一邊只有他攤著空手
            S.cai(SHOW, S.REST, lean=1, roll=S.UPR, head=(-.85, 3.30), lgrip=("open", "relax", .5))
            shoot(n, (-.05, -12.0, 5.5), (-.10, 0, 5.75), S.e.spot(x), 37, 1.2)
        else:                                               # 頭低一點，另一隻手捏著第二枚硬幣
            S.cai(S.FRONT, ((-.15, 1.25), (-1.05, 1.95), (-1.45, 1.80)), lean=4, roll=S.UPR, rgrip=("pinch", None, 0))
            q = sum((W() @ B[f"finger{a}_2.R"].tail for a in (2, 3, 4)), V()) / 3
            q.y = min((W() @ B[f"finger{a}_{b}.R"].tail).y for a in range(5) for b in range(3)) - .03
            S.place(q, S.face, .30)
            h = S.palm()
            shoot(n, h + V((.25, -4.3, .55)), h + V((.12, 0, .45)), q, stop=.35)


def sheet():
    from PIL import Image, ImageOps

    import craft
    from ep1_cut import write
    Wd, H = 432, 768
    b = Image.new("RGB", (4 * (Wd + 12) + 12, 2 * (H + 76)), (20, 15, 10))
    for i, name in enumerate(NAMES):
        im = craft.finish(ImageOps.mirror(Image.open(f"{OUT}/{i + 1}.png")), 1., (540, 960)).resize((Wd, H))
        r, c = divmod(i, 4)
        at = 12 + c * (Wd + 12), r * (H + 76)
        b.paste(im, at)
        b.paste(write(Image.new("RGB", (Wd, 66), (20, 15, 10)), name, 28, 32), (at[0], at[1] + H + 4))
    b.save(f"{ROOT}/renders/ep1_open_boards.jpg", quality=90)


if __name__ == "__main__":
    if sys.argv[1] == "one":
        sp.render([int(v) for v in sys.argv[2:]], run)
    else:
        sheet()
