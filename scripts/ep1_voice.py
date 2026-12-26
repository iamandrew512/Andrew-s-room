"""第二版旁白對畫面：切掉多餘停頓、統一加速，每一句放到畫面該講的那一刻 → renders/voice/旁白_第二版_對畫面.wav；LINES 也給字幕用。
SEG 的起訖秒是用 silencedetect 量的（中間零碎的換氣聲不收）。"""
import subprocess

import ep1_coin as c
from ep1_coin import ROOT

SRC, OUT = f"{ROOT}/renders/voice/旁白_第二版.wav", f"{ROOT}/renders/voice/旁白_第二版_對畫面.wav"
TEMPO, SLOW = 1.2, .95                   # 整條加速；最後一句照使用者的意思慢慢講
SR = 48000


def plan(SP, J, CO, RO, land):
    """[(開始秒, 字幕, [(錄音起, 訖, 後面停幾秒)], 速度)]"""
    T = TEMPO
    return [(1.75, "小菜把硬幣變不見了，", [(0, 1.95, 0)], T), (3.85, "但卻沒有人看見。", [(2.77, 4.20, 0)], T),
            (6.55, "他又變了一次，動作更大，", [(5.22, 6.20, .22), (7.04, 7.92, 0)], T), (SP + 2.72, "結果撞翻了酒杯。", [(8.48, 9.87, 0)], T),
            (SP + 4.3, "這次，大家都看過來了，", [(10.95, 11.79, .15), (12.10, 13.36, 0)], T), (SP + 6.4, "但看的是那杯酒。", [(14.02, 15.35, 0)], T),
            (J + 1.6, "達叔壓住那枚硬幣，\n在桌上輕輕一轉。", [(16.34, 17.94, .25), (18.37, 20.0, 0)], T), (J + c.AT[1], "一個人停下來看。", [(20.87, 21.88, 0)], T),
            (J + c.AT[2], "又一個。", [(22.65, 23.58, 0)], T), (J + c.AT[3] + .3, "等硬幣倒下，", [(23.99, 25.11, 0)], T), (J + c.FALL + .12, "整桌都安靜了。", [(25.78, 27.32, 0)], T),
            (CO + c.AT[4] + .3, "他拿起硬幣，握在手裡。", [(28.34, 29.23, .3), (29.68, 30.37, 0)], T), (CO + c.AT[5], "他慢慢打開手。", [(31.10, 32.62, 0)], T),
            (CO + c.AT[6], "硬幣，竟然不見了！", [(33.61, 33.98, .4), (34.83, 35.76, 0)], T), (CO + c.AT[7], "全場的人都驚呆了。", [(36.85, 38.48, 0)], T),
            (RO + .9, "回家的路上，小菜問達叔：", [(40.04, 41.11, .15), (41.34, 42.60, 0)], T), (RO + 3.2, "同一招，為什麼你變，\n大家就看？", [(43.17, 43.81, .2), (44.34, 45.28, .15), (45.62, 46.38, 0)], T),
            (RO + 5.75, "達叔沒回答，\n把拳頭伸到他面前。", [(47.46, 48.24, .22), (48.74, 50.32, 0)], T), (RO + 8.4, "小菜忍不住，靠了過去。", [(51.14, 51.83, .2), (52.15, 52.86, 0)], T),
            (RO + 10.25, "達叔笑了：\n你看，你也靠過來了。", [(53.85, 54.54, .3), (55.19, 55.45, .22), (55.97, 57.25, 0)], T),
            (RO + 13.15, "觀眾有了期待，", [(57.97, 59.37, 0)], SLOW), (land - 1.32, "自然就會靠過來。", [(60.06, 61.39, 0)], SLOW)]


def times(lines):
    """每句的（開始, 結束, 字幕）。"""
    return [(a, a + sum((z - b) / v + g for b, z, g in seg), t) for a, t, seg, v in lines]


def build(lines, total):
    import numpy as np
    mix = np.zeros(int(total * SR), np.float32)
    tape = {v: np.frombuffer(subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", SRC, "-af", f"atempo={v}", "-ar", str(SR), "-ac", "1", "-f", "f32le", "-"], capture_output=True, check=True).stdout, np.float32)
            for v in {q[3] for q in lines}}                 # 整條先變速，再照量到的位置剪
    for a, _, seg, v in lines:
        for b, z, g in seg:
            p0 = min(b, .04)                                # 頭尾多留一點點，字才不會被切到
            x = tape[v][int((b - p0) / v * SR):int((z + .06) / v * SR)].copy()
            n = int(.012 * SR)
            x[:n] *= np.linspace(0, 1, n); x[-n:] *= np.linspace(1, 0, n)
            i = int((a - p0 / v) * SR)
            mix[i:i + len(x)] += x[:len(mix) - i]
            a += (z - b) / v + g
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-af", "volume=2dB,alimiter=limit=0.89:level=0", "-c:a", "pcm_s16le", OUT], input=mix.tobytes(), check=True)
