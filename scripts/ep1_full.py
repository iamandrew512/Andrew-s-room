"""全片預覽：開場 → 打翻酒杯、轉硬幣到全黑 → 拿起、驚呆、沮喪、窗戶 → 提燈、夜路 → 切黑。有字幕和旁白、還沒有音效，每秒 12 格 → renders/ep1_full.mp4。
旁白和字幕的時間在 ep1_voice.py（第二版，舊的）；第三版以剪接台存的位置為準，見 ep1_editor_clips.py。"""
import os
import shutil
import subprocess
from multiprocessing import Pool

import ep1_coin as c
import ep1_open_film as o
import ep1_road_film as r
import ep1_spill_film as s
import ep1_voice
from ep1_coin import FPS, ROOT, sm

STEP = 2
B = f"{ROOT}/build"
B_OUT = f"{B}/full"
G0, G1 = (-(-round(v * FPS, 3) // STEP) * STEP for v in (c.GLOW, c.STOPPED))
G0, G1 = int(G0), int(G1)
FILM = [("open", n) for n in range(0, o.LAST, STEP)]
SP = len(FILM) * STEP / FPS
FILM += [("spill", n) for n in range(0, int((s.JOIN * FPS + G0)), STEP)]
CO = len(FILM) * STEP / FPS - G0 / FPS
FILM += [("coin", n) for n in range(G0, G1 + 1, STEP)]
RO = len(FILM) * STEP / FPS
FILM += [("road", n) for n in range(0, int((r.SHUT + r.MORE) * FPS), STEP)]
FILM += [("black", 0)] * 6
J = SP + s.JOIN
RISE = .42                                        # 開頭亮起來用的秒數（原片時間）
LAND = RO + 17.01 + r.MORE                        # 硬幣落到小菜手心（ep1_road_film 算出來印的 land）
VOICE = ep1_voice.plan(SP, J, CO, RO, LAND)
SUBS = [(a, z + .12, t) for a, z, t in ep1_voice.times(VOICE)]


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
        u = min((t + .06) / RISE, 1)                        # 從全黑亮起來，循環播放時接得上結尾的黑；硬幣先亮、光暈後亮
        if u < 1:
            q = np.asarray(im, np.float32) / 255
            im = Image.fromarray((255 * u * q ** (1 + 1.6 * (1 - u))).astype(np.uint8))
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
            im = ImageOps.mirror(raw(f"{B}/road_f/{r.still(n)}.png"))
        im = craft.finish(im, t, (720, 1280))
    for a, z, text in SUBS:
        if a <= now < z and kind != "black":
            im = write(im, text, 45, 1027)
    im.save(f"{B_OUT}/{i:04d}.png")


if __name__ == "__main__":
    print("open 0", "spill", round(SP, 2), "coin", round(CO + c.GLOW, 2), "road", round(RO, 2), "total", round(len(FILM) * STEP / FPS, 2))
    shutil.rmtree(f"{B}/full", ignore_errors=True)
    os.makedirs(f"{B}/full")
    with Pool(4) as pool:
        pool.map(frame, range(len(FILM)))
    ep1_voice.build(VOICE, len(FILM) * STEP / FPS)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS // STEP), "-i", f"{B}/full/%04d.png", "-i", ep1_voice.OUT, "-c:a", "aac", "-b:a", "160k", "-c:v", "libx264", "-crf", "21", "-pix_fmt", "yuv420p", "-movflags", "+faststart", f"{ROOT}/renders/ep1_full.mp4"], check=True)
