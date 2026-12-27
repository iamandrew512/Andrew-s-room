"""照剪接台送出的時間表做成影片：ep1_export.py 時間表.json 輸出.mp4 [起秒 訖秒]
時間表＝剪接台資料庫 p/ep1/exports/latest 的 plan（整份文件或只有 plan 都可以）。每一格演原片第幾秒、每段聲音放哪裡、音量曲線、
字幕起訖都是網頁算好的，這裡不再重算，所以跟預覽一致。加進來的聲音：p/ep1/media 的文件存成 build/media/<src>_<i>.json 就會接起來。"""
import base64
import glob
import json
import os
import subprocess
import sys
from multiprocessing import Pool

import numpy as np

import ep1_full as f
from ep1_coin import ROOT

SR, CLEAN, OUT = 48000, f"{ROOT}/build/clean", f"{ROOT}/build/export"


def clean(i):
    """沒有字幕的原片第 i 格（算過就留著）。"""
    if not os.path.exists(f"{CLEAN}/{i:04d}.png"):
        f.SUBS, f.B_OUT = [], CLEAN
        f.frame(i)


def one(job):
    from PIL import Image

    from ep1_cut import write
    k, i, text = job
    im = Image.open(f"{CLEAN}/{i:04d}.png")
    (write(im, text, 45, 1027) if text else im).save(f"{OUT}/{k:04d}.png", compress_level=1)


def source(src):
    if src in MEDIA:
        return f"{ROOT}/editor/snd/{MEDIA[src]}"
    p = f"{ROOT}/build/media/{src}"
    if not os.path.exists(p):
        q = sorted((json.load(open(x)) for x in glob.glob(p + "_*.json")), key=lambda d: d["i"])
        assert q and len(q) == q[0]["n"], f"少了加進來的聲音 {src}"
        open(p, "wb").write(b"".join(base64.b64decode(d["b64"]) for d in q))
    return p


def mix(plan):
    raw = lambda args, inp=None: np.frombuffer(subprocess.run(["ffmpeg", "-nostdin" if inp is None else "-hide_banner", "-v", "error", *args, "-f", "f32le", "-"], input=inp, capture_output=True, check=True).stdout, np.float32)
    tape, y = {}, np.zeros(int(round(plan["total"] * SR)), np.float32)
    for c in plan["clips"]:
        if c["src"] not in tape:
            q = raw(["-i", source(c["src"]), "-ar", str(SR)] + ["-c:a", "pcm_f32le"])
            ch = int(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=channels", "-of", "csv=p=0", source(c["src"])], capture_output=True, text=True).stdout.split()[0])
            tape[c["src"]] = q.reshape(-1, ch).mean(1)
        a, n = int(round(c["from"] * SR)), int(round(c["len"] * SR))
        x = np.zeros(n, np.float32)
        s = tape[c["src"]][max(a, 0):max(a + n, 0)]
        x[max(-a, 0):max(-a, 0) + len(s)] = s[:n - max(-a, 0)]
        if abs(c["v"] - 1) > 1e-6:
            r = subprocess.run(["node", f"{ROOT}/editor/stretch.js", str(c["v"]), str(SR)], input=x.tobytes(), capture_output=True, check=True)
            x = np.frombuffer(r.stdout, np.float32)      # 跟預覽同一個變速；ffmpeg 的 atempo 會吃掉很短的聲音
        i = int(round(c["t"] * SR))
        x = x[:max(min(int(round((c["e"] - c["t"]) * SR)), len(y) - i), 0)]
        t = c["t"] + np.arange(len(x)) / SR
        y[i:i + len(x)] += x * np.interp(t, *zip(*c["env"]))
    return y


MEDIA = json.load(open(f"{ROOT}/editor/project.json"))["media"]
if __name__ == "__main__":
    plan = json.load(open(sys.argv[1]))
    plan = plan.get("data", plan)
    plan = plan.get("plan", plan)
    fps, dst = plan["fps"], sys.argv[2]
    a, b = (float(v) for v in sys.argv[3:5]) if len(sys.argv) > 4 else (0, plan["total"])
    jobs = []
    for k, s in enumerate(plan["src"]):
        t = k / fps
        if a <= t < b:
            text = next((q["text"] for q in plan["subs"] if q["a"] <= t < q["b"]), "")
            jobs.append((len(jobs), min(int(s * fps + 1e-2), len(f.FILM) - 1), text))
    os.makedirs(CLEAN, exist_ok=True)
    subprocess.run(["rm", "-rf", OUT], check=True)
    os.makedirs(OUT)
    with Pool(4) as p:
        p.map(clean, sorted({j[1] for j in jobs}))
        p.map(one, jobs)
    y = mix(plan)[int(a * SR):int(b * SR)]
    print("frames", len(jobs), "peak", round(float(abs(y).max()), 3))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(fps), "-i", f"{OUT}/%04d.png", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-af", "alimiter=limit=0.89:level=0:latency=1", "-c:a", "aac", "-b:a", "160k",
                    "-c:v", "libx264", "-crf", "21", "-pix_fmt", "yuv420p", "-movflags", "+faststart", dst], input=y.tobytes(), check=True)
