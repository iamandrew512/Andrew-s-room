"""酒館那扇窗（使用者選定）：一片梯形玻璃、細框、簡單的尖拱石框。形狀照夜路第 0 格的提燈量的，鏡頭離它 K 個單位正對著時，畫面跟提燈完全一樣。
MO＝玻璃中心，away＝鏡頭看過去的方向。回傳（鏡頭要停的位置, 玻璃亮度的開關）。"""
import math

K = 5.0


def build(s3, sb, craft, MO, away):
    from mathutils import Vector
    right = Vector((away.y, -away.x, 0))
    stone, glass = craft.sheer(.55, "tracery"), sb.emis("coin_window", (1.0, .88, .52))      # coin_ 開頭：不接總開關，亮度自己管
    pane = next(n for n in glass.node_tree.nodes if n.type == "EMISSION").inputs["Strength"]

    def flat(pts, mat, lift):                               # pts：停下來那格的畫面位置（離中心幾度的正切值）
        for back in (0, .015) if mat is stone else (0,):    # 半透明的疊兩層，才跟石框的圓線一樣深
            sb.mesh("window", [MO - away * K + (away + right * u + Vector((0, 0, v))) * (K - lift + back) for u, v in pts], [(0, 1, 2, 3)], mat)
    flat(((-.156, .334), (.156, .334), (.1155, -.318), (-.1155, -.318)), stone, 0)      # 細框，跟石框同一個色調，不要跳出來
    flat(((-.137, .3156), (.137, .3156), (.0985, -.299), (-.0985, -.299)), glass, .04)
    # 周圍的簡單裝飾：尖拱石框（雙線）、小圓花、窗台。都是平貼牆面的線，鏡頭停下來時剛好在畫面外
    P = lambda u, v: MO - away * K + (away + right * u + Vector((0, 0, v))) * (K + .06)
    line = lambda pts, w: s3.limb([P(u, v) for u, v in pts], [w] * len(pts), stone)

    def gothic(w, z0, z1, h):
        """尖拱：兩段弧在上面交會。"""
        up = [(w * (1 - math.sin(math.pi / 2 * k / 14) ** 1.7), z1 + h * math.sin(math.pi / 2 * k / 14) ** .9) for k in range(15)]
        return [(w, z0)] + up + [(-u, v) for u, v in up[::-1][1:]] + [(-w, z0)]
    line(gothic(.232, -.43, .36, .36), .045)
    line(gothic(.268, -.43, .37, .42), .02)
    ring = lambda cx, cz, r: [(cx + r * math.cos(math.tau * k / 24), cz + r * math.sin(math.tau * k / 24)) for k in range(25)]
    line(ring(0, .485, .072), .028)
    for k in range(4):
        line(ring(.031 * math.cos(math.tau * k / 4), .485 + .031 * math.sin(math.tau * k / 4), .031), .016)
    flat(((-.31, -.43), (.31, -.43), (.31, -.455), (-.31, -.455)), stone, 0)
    flat(((-.285, -.455), (.285, -.455), (.268, -.476), (-.268, -.476)), stone, 0)
    return MO - away * K, pane
