"""把旁白的停頓縮短（不加速、不改聲音）。trim_voice.py 輸入.wav 輸出.wav"""
import sys
import wave

import numpy as np

with wave.open(sys.argv[1]) as w:
    p = w.getparams()
    a = np.frombuffer(w.readframes(p.nframes), np.int16)
sr, hop = p.framerate, p.framerate // 100
loud = np.array([np.abs(a[i:i + hop].astype(np.int32)).max() for i in range(0, len(a), hop)]) > 32768 * 10 ** (-38 / 20)
for i in range(1, len(loud) - 2):                       # 停頓裡一兩格的雜音不算說話
    if loud[i] and not loud[i - 1] and not loud[i + 2]:
        loud[i] = loud[i + 1] = False
out, i = [], 0
while i < len(loud):
    j = i
    while j < len(loud) and loud[j] == loud[i]:
        j += 1
    s = a[i * hop:j * hop]
    n = (j - i) / 100
    if not loud[i] and n > .25:
        keep = .70 if n > 1.3 else .55 if n > .9 else .35 if n > .5 else min(n, .30)
        h = int(keep * sr / 2)
        s = np.concatenate([s[:h], s[-h:]])             # 從停頓中間剪，頭尾的字不會被切到
    out.append(s)
    i = j
b = np.concatenate(out)
with wave.open(sys.argv[2], "w") as w:
    w.setparams(p)
    w.writeframes(b.tobytes())
print(round(len(a) / sr, 2), "->", round(len(b) / sr, 2))
