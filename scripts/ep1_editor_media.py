"""給共用編輯網頁（editor/）的素材：沒有字幕的畫面拼成大圖、旁白三種語速、五個剪好的音效。"""
import os
import subprocess
import sys

import numpy as np

import ep1_full as f
from ep1_coin import ROOT

OUT, SR, FW, FH, COLS, ROWS = f"{ROOT}/editor", 44100, 360, 640, 4, 6


def sheet(k):
    from PIL import Image
    f.SUBS = []
    b = Image.new("RGB", (FW * COLS, FH * ROWS))
    for j in range(COLS * ROWS):
        i = k * COLS * ROWS + j
        if i < len(f.FILM):
            f.frame(i)
            b.paste(Image.open(f"{f.B}/full/{i:04d}.png").resize((FW, FH), Image.LANCZOS), (j % COLS * FW, j // COLS * FH))
    b.save(f"{OUT}/img/s{k:02d}.jpg", quality=72, optimize=True)


def load(path, af="anull"):
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", path, "-af", af, "-ar", str(SR), "-ac", "1", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()


def save(name, x):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-c:a", "pcm_s16le", "-ar", "32000" if name.startswith("voice") else str(SR), f"{OUT}/snd/{name}.wav"], input=x.astype(np.float32).tobytes(), check=True)


def cut(x, a, b, fi=.004, fo=.02):
    x = x[int(a * SR):int(b * SR)].copy()
    n, m = max(int(fi * SR), 1), max(int(fo * SR), 1)
    x[:n] *= np.linspace(0, 1, n) ** 1.5
    x[-m:] *= np.linspace(1, 0, m)
    return x


def join(parts, fade):
    """幾段首尾相疊接起來（等功率交叉）。"""
    n = int(fade * SR)
    out = parts[0]
    for p in parts[1:]:
        u = np.linspace(0, math_pi / 2, n)
        out = np.concatenate([out[:-n], out[-n:] * np.cos(u) + p[:n] * np.sin(u), p[n:]])
    return out


math_pi = np.pi


def level(x, db=-18):
    """最大聲的 0.1 秒調到同一個音量，之後的大小聲在網頁上調。"""
    n = SR // 10
    r = max(np.sqrt((x[i:i + n] ** 2).mean()) for i in range(0, max(len(x) - n, 1), n // 2))
    x = x * 10 ** (db / 20) / r
    return np.tanh(x * 1.05) / 1.05


def sounds():
    A = f"{ROOT}/assets/sfx/"
    save("flip", level(cut(load(A + "coin_flip_1.mp3"), .20, .95, .35)))                    # 剪掉「彈」；接住在 0.49 秒
    x = load(A + "cup_fall_1.mp3")
    hit = cut(x, .715, 1.33)
    y = np.zeros(int(.95 * SR), np.float32)
    y[:len(hit)] += hit
    k = int(.24 * SR)
    y[k:k + len(hit)] += .22 * hit[:len(y) - k]             # 杯子彈一下
    save("cup", level(y))
    x = load(A + "coin_roll_1.mp3", "highpass=f=120")
    save("roll", level(cut(join([x[int(1.0 * SR):int(6.1 * SR)], x[int(1.3 * SR):int(6.1 * SR)]], .4), 0, 9.4, .15, .03)))
    x = load(A + "coin_spin_1.mp3")
    on, off, want = .78, 5.80, 7.32
    a, b, fade = 1.5, 2.75, .25
    need, parts = want - (off - on), [x[int(on * SR):int(b * SR)]]
    parts += [x[int(a * SR):int(b * SR)], x[int((b - fade - (need - (b - a - fade)) - 0) * SR):]]
    y = join(parts, fade)
    save("spin", level(cut(y, 0, want + .35, .004, .3)))
    save("ding", level(cut(load(A + "coin_ding_1.mp3"), .035, 1.0, .002, .2)))
    for v in (1.1, 1.2, 1.3):
        save(f"voice{round(v * 100)}", load(f"{ROOT}/renders/voice/旁白_第二版.wav", f"atempo={v},volume=4.5dB,alimiter=limit=0.89:level=0"))


if __name__ == "__main__":
    if sys.argv[1] == "sounds":
        sounds()
    else:
        from multiprocessing import Pool
        os.makedirs(f"{f.B}/full", exist_ok=True)
        with Pool(4) as p:
            p.map(sheet, range(-(-len(f.FILM) // (COLS * ROWS))), chunksize=1)
