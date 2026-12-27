"""第 1 集正式版：照定稿的時間表，每一格都用它真正的秒數重新算圖（不是拿 12 格的圖補）。
ep1_final.py list | render 分鐘 | pack | cut [起秒 訖秒]
render 可以隨時停、再跑會接著算；pack 把算好的格壓成備份影片放 renders/final/parts（推上 GitHub 用），unpack 還原。"""
import glob
import json
import os
import subprocess
import sys
import time
from multiprocessing import Pool

import ep1_coin as c
import ep1_full as f
import ep1_open_film as o
import ep1_road_film as r
import ep1_spill_film as s
from ep1_coin import ROOT, sm

PLAN = os.environ.get("PLAN", f"{ROOT}/renders/final/plan30.json")
B, PARTS = os.environ.get("WORK", f"{ROOT}/build/final"), f"{ROOT}/renders/final/parts"
W, H = 1080, 1920
FIRST = s.JOIN + c.clinks()[0]
plan = json.load(open(PLAN))
JOBS = ("open", "open/c", "spill", "spill/c", "coin", "road")


class F(float):
    """小數的格數，存檔時用自己的名字。"""
    def __new__(cls, t, name):
        v = super().__new__(cls, t * 24)
        v.name = name
        return v

    def __format__(self, spec):
        return self.name


def where(x):
    """原片第 x 秒 → (哪一段, 那一段的第幾秒)。"""
    if x >= f.RO + r.SHUT + r.MORE - 1e-6:
        return "black", 0
    if x >= f.RO:
        return "road", x - f.RO
    if x >= f.CO + c.GLOW:
        return "coin", x - f.CO
    if x >= f.SP:
        return "spill", x - f.SP
    return "open", x


def need():
    """{段落/層: [(名字, 秒)]}"""
    q = {k: {} for k in JOBS}
    q["road"]["zero"] = 0.
    for i, x in enumerate(plan["src"]):
        kind, t = where(x)
        n = f"{i:04d}"
        if kind == "open":
            k = sm(t, *o.LIT)
            if k < 1:
                q["open/c"][n] = t
            if k > 0:
                q["open"][n] = t
        elif kind == "spill":
            if t < FIRST or t < s.DARK:
                q["spill"][n] = t
            if t >= FIRST:
                q["spill/c"]["still" if t >= s.LAST / 24 else n] = min(t, s.LAST / 24)
        elif kind != "black":
            q[kind][n] = r.acted(t) if kind == "road" else t
    return q


def left(job):
    return [(n, t) for n, t in need()[job].items() if not os.path.exists(f"{B}/{job}/{n}.png")]


def worker(job, end):
    """跟其他三個一起分這一段；一格一格搶，時間到就停。"""
    def todo():
        for n, t in left(job):
            if time.time() > end:
                return
            try:
                os.close(os.open(f"{B}/claim/{job.replace('/', '_')}_{n}", os.O_CREAT | os.O_EXCL))
            except FileExistsError:
                continue
            yield F(t, n)
    kind = job.split("/")[0]
    out = f"{B}/{kind}"
    os.makedirs(f"{B}/{job}", exist_ok=True)
    if kind == "open":
        import ep1_spill
        o.OUT, o.ONLY = out, job != kind
        ep1_spill.render(todo(), o.run)
    elif kind == "spill":
        import ep1_spill
        s.OUT, s.ONLY = out, job != kind
        ep1_spill.render(todo(), True)
    elif kind == "road":
        import ep1_road
        r.OUT = out
        ep1_road.render(todo(), r.run)
    else:
        c.render(todo(), out)


def render(minutes):
    end = time.time() + minutes * 60
    subprocess.run(["rm", "-rf", f"{B}/claim"], check=True)
    os.makedirs(f"{B}/claim")
    env = dict(os.environ, PCT=os.environ.get("PCT", "67"), LANTERN="1", PYTHONPATH=f"{ROOT}/scripts")
    for k in ("COIN", "OUTT", "WARP"):
        env.pop(k, None)
    for job in JOBS:
        k = len(left(job))
        if not k or time.time() > end:
            continue
        a = time.time()
        ps = [subprocess.Popen([sys.executable, __file__, "worker", job, str(end)], env=env, stdout=open(f"{B}/log_{job.replace('/', '_')}_{i}", "w"), stderr=subprocess.STDOUT) for i in range(min(4, k))]
        bad = [p.wait() for p in ps]
        d = k - len(left(job))
        print(job, "done", d, "left", k - d, "sec/frame", round((time.time() - a) / max(d, 1), 1), "exit", bad, flush=True)
        if any(bad):
            sys.exit(1)


def names(job):
    return [n for n in need()[job] if os.path.exists(f"{B}/{job}/{n}.png")]


def pack():
    """每 100 格一包，灰階、幾乎不失真；檔名寫著有哪些格。"""
    os.makedirs(PARTS, exist_ok=True)
    done = set(sum((json.load(open(p))["names"] for p in glob.glob(f"{PARTS}/*.json")), []))
    for job in JOBS:
        q = [n for n in names(job) if f"{job}/{n}" not in done]
        for a in range(0, len(q), 100):
            g = q[a:a + 100]
            tag = f"{job.replace('/', '_')}_{int(time.time())}_{a // 100}"
            open(f"{B}/list", "w").write("".join(f"file '{B}/{job}/{n}.png'\nduration 0.04\n" for n in g))
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", f"{B}/list", "-fps_mode", "passthrough", "-vf", "pad=724:1286,format=gray", "-c:v", "libx264", "-crf", "6", "-preset", "medium", f"{PARTS}/{tag}.mkv"], check=True)
            k = int(subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", f"{PARTS}/{tag}.mkv"], capture_output=True, text=True).stdout.strip().strip(","))
            assert k == len(g), (tag, k, len(g))
            json.dump(dict(names=[f"{job}/{n}" for n in g]), open(f"{PARTS}/{tag}.json", "w"))


def unpack():
    for p in glob.glob(f"{PARTS}/*.json"):
        g = json.load(open(p))["names"]
        os.makedirs(f"{B}/un", exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", p[:-4] + "mkv", "-vf", "crop=723:1286:0:0", "-fps_mode", "passthrough", f"{B}/un/%04d.png"], check=True)
        for i, n in enumerate(g):
            os.makedirs(os.path.dirname(f"{B}/{n}"), exist_ok=True)
            if not os.path.exists(f"{B}/{n}.png"):
                os.replace(f"{B}/un/{i + 1:04d}.png", f"{B}/{n}.png")


def frame(i):
    """合成跟 ep1_full.frame 一樣，只是尺寸大、時間是小數。"""
    import numpy as np
    from PIL import Image, ImageOps

    import craft
    from ep1_cut import write
    kind, t = where(plan["src"][i])
    n = f"{i:04d}"
    raw = lambda p: Image.open(f"{B}/{p}.png").convert("L").resize((W, H), Image.LANCZOS)
    A = lambda p: np.asarray(raw(p), np.float32)
    lit = lambda low, high, k: low + np.maximum(high - low, 0) * k
    img = lambda a: Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    if kind == "black":
        im = Image.new("RGB", (W, H))
    else:
        if kind == "open":
            k = sm(t, *o.LIT)
            im = raw(f"open/{n}") if k >= 1 else img(lit(A(f"open/c/{n}"), A(f"open/{n}"), k)) if k > 0 else raw(f"open/c/{n}")
            im = ImageOps.mirror(im)
        elif kind == "spill":
            if t < FIRST:
                im = ImageOps.mirror(raw(f"spill/{n}"))
            else:
                a = A("spill/c/" + ("still" if t >= s.LAST / 24 else n))
                im = ImageOps.mirror(img(lit(a, A(f"spill/{n}"), c.dim(t - s.JOIN)) if t < s.DARK else a))
        elif kind == "coin":
            im = raw(f"coin/{n}")
            u = sm(t, f.G1 / 24 - .25, (f.G1 + f.STEP) / 24)
            if u:
                im = Image.blend(im, ImageOps.mirror(raw("road/zero")), u)
        else:
            im = ImageOps.mirror(raw(f"road/{n}"))
        im = craft.finish(im, t, (W, H), 720)
        if kind == "open":
            u = min((t + .06) / f.RISE, 1)
            if u < 1:
                q = np.asarray(im, np.float32) / 255
                im = Image.fromarray((255 * u * q ** (1 + 1.6 * (1 - u))).astype(np.uint8))
    now = i / plan["fps"]
    text = next((q["text"] for q in plan["subs"] if q["a"] <= now < q["b"]), "")
    if text and kind != "black":
        im = write(im, text, 45 * W / 720, 1027 * W / 720, soft=5 * W / 720)
    im.save(f"{B}/o/{i:04d}.png", compress_level=1)


def cut(dst, a=0, b=1e9):
    import ep1_export
    fps = plan["fps"]
    todo = [i for i in range(len(plan["src"])) if a <= i / fps < b]
    os.makedirs(f"{B}/o", exist_ok=True)
    with Pool(4) as p:
        p.map(frame, todo, chunksize=8)
    y = ep1_export.mix(plan)[int(todo[0] / fps * 48000):int(round((todo[-1] + 1) / fps * 48000))]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(fps), "-start_number", str(todo[0]), "-i", f"{B}/o/%04d.png", "-f", "f32le", "-ar", "48000", "-ac", "1", "-i", "-", "-frames:v", str(len(todo)), "-af", "alimiter=limit=0.89:level=0:latency=1",
                    "-c:a", "aac", "-b:a", "192k", "-c:v", "libx264", "-crf", "17", "-preset", "slow", "-pix_fmt", "yuv420p", "-movflags", "+faststart", dst], input=y.tobytes(), check=True)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "list":
        print({k: (len(v), len(left(k))) for k, v in need().items()})
    elif cmd == "worker":
        worker(sys.argv[2], float(sys.argv[3]))
    elif cmd == "render":
        render(float(sys.argv[2]))
    elif cmd == "cut":
        cut(sys.argv[2], *map(float, sys.argv[3:5]))
    else:
        dict(pack=pack, unpack=unpack)[cmd]()
