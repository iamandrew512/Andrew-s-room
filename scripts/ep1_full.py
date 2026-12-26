"""全片預覽：開場 → 打翻酒杯、轉硬幣到全黑 → 拿起、驚呆、沮喪、窗戶 → 提燈、夜路 → 切黑。有字幕、沒聲音、每秒 12 格 → renders/ep1_full.mp4。
字幕時間（秒，全片）照錄音量到的長度排；旁白重錄後再照實際長度調。"""
import os
import shutil
import subprocess
from multiprocessing import Pool

import ep1_coin as c
import ep1_open_film as o
import ep1_road_film as r
import ep1_spill_film as s
from ep1_coin import FPS, ROOT, sm

STEP = 2
B = f"{ROOT}/build"
G0, G1 = (-(-round(v * FPS, 3) // STEP) * STEP for v in (c.GLOW, c.STOPPED))
G0, G1 = int(G0), int(G1)
FILM = [("open", n) for n in range(0, o.LAST, STEP)]
SP = len(FILM) * STEP / FPS
FILM += [("spill", n) for n in range(0, int((s.JOIN * FPS + G0)), STEP)]
CO = len(FILM) * STEP / FPS - G0 / FPS
FILM += [("coin", n) for n in range(G0, G1 + 1, STEP)]
RO = len(FILM) * STEP / FPS
FILM += [("road", n) for n in range(0, int(r.SHUT * FPS), STEP)]
FILM += [("black", 0)] * 6
J = SP + s.JOIN
SUBS = [(1.75, 3.6, "小菜把硬幣變不見了，"), (3.9, 5.3, "但卻沒有人看見。"), (5.5, 6.75, "為了讓大家注意，"), (6.75, SP + 2.7, "他又變了一次，動作更大。"),
        (SP + 2.8, SP + 4.2, "結果，他撞翻了酒杯。"), (SP + 4.3, SP + 5.7, "這次，大家都看過來了，"), (SP + 5.75, SP + 6.95, "但看的是那杯酒。"),
        (J + c.AT[0], J + c.AT[0] + 3.5, "達叔壓住那枚硬幣，\n在桌上輕輕一轉。"), (J + c.AT[1], J + c.AT[1] + 1.1, "一個人停下來看。"), (J + c.AT[2], J + c.AT[2] + .7, "又一個。"), (J + c.AT[3], J + c.FALL, "等硬幣倒下，\n整桌都安靜了。"),
        *((CO + c.AT[k], CO + c.AT[k] + d, t) for k, d, t in ((4, 1.7, "他拿起硬幣，握在手裡。"), (5, 1.3, "他慢慢打開手。"), (6, 1.8, "硬幣，竟然不見了！"), (7, 1.3, "全場的人都驚呆了。"))),
        *((RO + a, RO + z, t) for a, z, t in ((.9, 3.0, "回家的路上，小菜問達叔："), (3.1, 5.5, "同一招，為什麼你變，\n大家就看？"), (5.7, 8.2, "達叔沒回答，\n把拳頭伸到他面前。"), (8.35, 10.0, "小菜忍不住，靠了過去。"),
                                              (10.2, 12.9, "達叔笑了：\n你看，你也靠過來了。"), (13.15, 15.15, "觀眾有了期待，"), (15.45, 17.75, "自然就會靠過來。")))]


def raw(p):
    from PIL import Image
    return Image.open(p).convert("L").resize((720, 1280), Image.LANCZOS)


def frame(i):
    import numpy as np
    from PIL import Image, ImageOps

    import craft
    from ep1_cut import write
    kind, n = FILM[i]
    t, now = n / FPS, i * STEP / FPS
    A = lambda p: np.asarray(raw(p), np.float32)
    if kind == "black":
        im = Image.new("RGB", (720, 1280))
    elif kind == "open":
        im = o.picture(n)
    else:
        if kind == "spill":
            if t < s.JOIN + c.clinks()[0]:
                im = ImageOps.mirror(raw(f"{B}/spill_f/{n:04d}.png"))
            else:                                           # 桌面（連影子）閃暗到全滅，硬幣亮度不變
                k = A(f"{B}/spill_f/c/{min(n, s.LAST):04d}.png")
                if t < s.DARK:
                    k = k + np.maximum(A(f"{B}/spill_f/{n:04d}.png") - k, 0) * c.dim(t - s.JOIN)
                im = ImageOps.mirror(Image.fromarray(np.clip(k, 0, 255).astype(np.uint8)))
        elif kind == "coin":
            im = raw(f"{B}/coin3/{n:04d}.png")
            u = sm(t, G1 / FPS - .25, (G1 + STEP) / FPS)    # 推到窗戶，窗框順勢變成提燈的框
            if u:
                im = Image.blend(im, ImageOps.mirror(raw(f"{B}/road_f/0000.png")), u)
        else:
            im = ImageOps.mirror(raw(f"{B}/road_f/{n:04d}.png"))
        im = craft.finish(im, t, (720, 1280))
    for a, z, text in SUBS:
        if a <= now < z and kind != "black":
            im = write(im, text, 45, 1027)
    im.save(f"{B}/full/{i:04d}.png")


if __name__ == "__main__":
    print("open 0", "spill", round(SP, 2), "coin", round(CO + c.GLOW, 2), "road", round(RO, 2), "total", round(len(FILM) * STEP / FPS, 2))
    shutil.rmtree(f"{B}/full", ignore_errors=True)
    os.makedirs(f"{B}/full")
    with Pool(4) as pool:
        pool.map(frame, range(len(FILM)))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS // STEP), "-i", f"{B}/full/%04d.png", "-c:v", "libx264", "-crf", "21", "-pix_fmt", "yuv420p", "-movflags", "+faststart", f"{ROOT}/renders/ep1_full.mp4"], check=True)
