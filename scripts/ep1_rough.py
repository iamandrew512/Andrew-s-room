"""照旁白量到的時間剪粗剪版：切句 → 量長度 → 排時間軸 → 畫面、字幕對齊。畫面暫用版本一的格。"""
import glob
import os
import re
import subprocess
from concurrent.futures import ProcessPoolExecutor

import craft
from ep1_cut import H, ROOT, W, raw, write
from ep1_script import SHOTS

# 錄音裡還有、但定稿已刪的句子（切句時要照實際錄的內容算）
DROP = ["他又變了一次，更大聲。", "還是沒有人看見。"]
SKIP = "第三次，"                                   # 這幾個字從停頓處剪掉

SRC = f"{ROOT}/renders/voice/旁白_原版.wav"
D, OUT = f"{ROOT}/build/rough", f"{ROOT}/renders"
TEMPO, GAP, TAIL, FPS = 1.375, .5, 2.0, 24
LINES = [t for s in SHOTS for _, t in s]
RECORDED = LINES[:2] + DROP + [SKIP + LINES[2]] + LINES[3:]
# 每句配的畫面：(鏡, 起秒, 迄秒, 是否只是暫代)
PIC = [(10, .6, 3.0, 0), (10, 3.0, 4.2, 0), (10, 3.9, 5.6, 1), (10, 5.6, 7.0, 1), (10, 6.6, 7.6, 1),
       (11, 1.0, 3.6, 1), (11, 4.8, 6.6, 1), (11, 6.8, 7.8, 1), (11, 8.5, 11.2, 1), (11, 11.4, 14.4, 0), (11, 14.3, 15.3, 0), (11, 15.2, 16.4, 0), (11, 16.5, 18.8, 0),
       (12, .2, 2.4, 0), (12, 2.0, 4.6, 0), (12, 5.0, 7.6, 1), (12, 15.0, 17.4, 1), (12, 8.6, 11.0, 1), (12, 14.0, 18.2, 0)]
assert len(PIC) == len(LINES)


def run(*a):
    return subprocess.run(a, check=True, capture_output=True, text=True)


def length(path):
    return float(run("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path).stdout)


def silences(path, d):
    log = run("ffmpeg", "-i", path, "-af", f"silencedetect=noise=-38dB:d={d}", "-f", "null", "-").stderr
    s = [float(v) for v in re.findall(r"silence_start: ([\d.-]+)", log)]
    e = [float(v) for v in re.findall(r"silence_end: ([\d.-]+)", log)]
    return list(zip(s, e + [length(path)] * (len(s) - len(e))))


def split():
    """從量到的停頓裡挑出句子的分界：每句的說話時間要和字數相稱，越長的停頓越像句尾。"""
    total = length(SRC)
    gaps = []
    for a, b in silences(SRC, .2):                                      # 中間夾極短雜音的停頓併起來
        if gaps and a - gaps[-1][1] < .06:
            gaps[-1][1] = b
        else:
            gaps.append([max(a, 0), b])
    head = gaps.pop(0)[1] if gaps and gaps[0][0] < .05 else 0
    tail = gaps.pop()[0] if gaps and gaps[-1][1] > total - .05 else total
    chars = [len(re.sub(r"[，。：！]", "", t)) for t in RECORDED]
    spoken = tail - head - sum(b - a for a, b in gaps)
    rate = spoken / sum(chars)
    n, m = len(RECORDED), len(gaps)
    ends = [(head, head)] + [tuple(g) for g in gaps] + [(tail, tail)]
    before = [0.0]
    for a, b in ends[1:]:
        before.append(before[-1] + b - a)

    def cost(i, j, k):                                                  # 第 k 句從分界 i 到分界 j
        dur = ends[j][0] - ends[i][1] - (before[j - 1] - before[i])
        pause = min(ends[j][1] - ends[j][0], 1.4) if j <= m else 1.4
        return ((dur - rate * chars[k]) / (.25 + .06 * chars[k])) ** 2 - 2.5 * pause

    best = {(0, 0): (0, None)}
    for k in range(n):
        for (kk, i), (c, _) in list(best.items()):
            if kk != k:
                continue
            for j in range(i + 1, m + 2):
                if (k == n - 1) != (j == m + 1):
                    continue
                q = c + cost(i, j, k)
                if q < best.get((k + 1, j), (1e18, None))[0]:
                    best[k + 1, j] = (q, i)
    j, cuts = m + 1, []
    for k in range(n, 0, -1):
        i = best[k, j][1]
        cuts.append((ends[i][1], ends[j][0]))
        j = i
    return cuts[::-1]


def voice():
    os.makedirs(D, exist_ok=True)
    cuts, clips, t, rows = [], [], 0.0, []
    for text, (a, b) in zip(RECORDED, split()):
        if text in DROP:
            continue
        if text.startswith(SKIP):                                       # 從「第三次」後面的停頓開始
            inner = [e for s, e in silences(SRC, .2) if a + .2 < s < a + 1.2]
            assert inner, "找不到可以剪的停頓"
            a = inner[0]
        cuts.append((a, b))
    for k, (a, b) in enumerate(cuts):
        p = f"{D}/s{k:02d}.wav"
        run("ffmpeg", "-v", "error", "-y", "-i", SRC, "-af", f"atrim={max(a - .04, 0)}:{b + .08},asetpts=PTS-STARTPTS,atempo={TEMPO}", p)
        d = length(p)
        rows.append((t, t + d, d, a, b, LINES[k]))
        clips.append(p)
        t += d + GAP
    args = [x for p in clips for x in ("-i", p)]
    chain = "".join(f"[{k}]apad=pad_dur={GAP if k < len(clips) - 1 else TAIL}[p{k}];" for k in range(len(clips)))
    chain += "".join(f"[p{k}]" for k in range(len(clips))) + f"concat=n={len(clips)}:v=0:a=1[a]"
    run("ffmpeg", "-v", "error", "-y", *args, "-filter_complex", chain, "-map", "[a]", f"{D}/voice.wav")
    return rows


def frame(job):
    i, n, src, text, temp = job
    im = craft.finish(raw(n, int(src * FPS)), i / FPS, (W, H))
    if text:
        im = write(im, text, 34, 770)
    if temp:
        im = write(im, "暫代畫面", 20, 40, (170, 150, 110))
    im.save(f"{D}/f{i:04d}.png")


def wrap(t):
    if len(t) <= 14:
        return t
    cut = min((m.end() for m in re.finditer("[，：]", t)), key=lambda q: abs(q - len(t) / 2), default=len(t))
    return (t[:cut] + "\n" + t[cut:]).strip()


def main():
    rows = voice()
    total = length(f"{D}/voice.wav")
    jobs = []
    for i in range(int(total * FPS)):
        t = i / FPS
        k = max(j for j, r in enumerate(rows) if r[0] <= t + 1e-6)
        s, e = rows[k][0], rows[k + 1][0] if k + 1 < len(rows) else total
        n, a, b, temp = PIC[k]
        u = (t - s) / (e - s)
        if k == len(rows) - 1:                                          # 最後一句講完，接收尾畫面
            u = (t - s) / (rows[k][2])
            src = a + (b - a) * u if u <= 1 else 19.6 + (t - rows[k][1])
        else:
            src = a + (b - a) * u
        jobs.append((i, n, src, wrap(rows[k][5]) if t <= rows[k][1] else "", temp))
    for q in glob.glob(f"{D}/f*.png"):
        os.remove(q)
    with ProcessPoolExecutor(4) as ex:
        list(ex.map(frame, jobs, chunksize=12))
    run("ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", f"{D}/f%04d.png", "-i", f"{D}/voice.wav", "-vf", "scale=720:1280:flags=lanczos",
        "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", f"{OUT}/ep1_rough.mp4")
    md = ["# 第 1 集時間表（量出來的）", "", "| 句 | 成片開始 | 結束 | 長度 | 原錄音位置 | 旁白 | 畫面 |", "|---|---|---|---|---|---|---|"]
    md += [f"| {k + 1} | {s:.2f} | {e:.2f} | {d:.2f} | {a:.2f}–{b:.2f} | {x} | {'暫代' if PIC[k][3] else '沿用'} |" for k, (s, e, d, a, b, x) in enumerate(rows)]
    open(f"{OUT}/ep1_timing.md", "w").write("\n".join(md) + f"\n\n全長 {total:.2f} 秒；句間空白 {GAP} 秒；語速 {TEMPO} 倍。\n")
    print("\n".join(md[4:]), "\n全長", round(total, 2))
    # 檢查：成片聲音裡每個句子的開頭，要和時間表一致
    got = [0.0] + [b for a, b in silences(f"{OUT}/ep1_rough.mp4", .45) if b < total - .1]
    off = [min(abs(g - r[0]) for g in got) for r in rows]
    print("成片句首誤差最大", round(max(off), 3), "秒")


if __name__ == "__main__":
    main()
