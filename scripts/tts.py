"""第 1 集配音（台灣腔）：用 edge-tts 產生 build/voice/1.mp3 … 6.mp3（沒有旁白的段落略過）。

  pip install edge-tts
  python scripts/tts.py && python scripts/animatic.py video build/voice
需要能連到 speech.platform.bing.com（旁白文字會送到微軟的語音服務）。
台詞照定稿劇本，請勿改動。
"""
import asyncio
import os
import subprocess
import sys

import edge_tts

from ep1_script import PAUSE, PAUSE_LAST, SHOTS

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "build", "voice")
# 旁白：沉穩的女聲（使用者指定）。兩個台灣腔女聲：(聲音, 語速, 音高)
VOICES = {
    "A": ("zh-TW-HsiaoChenNeural", "-14%", "-10Hz"),
    "B": ("zh-TW-HsiaoYuNeural", "-12%", "-12Hz"),
}
VOICE = {"旁白": VOICES["A"]}


async def say(text, who, path):
    voice, rate, pitch = VOICE[who]
    await edge_tts.Communicate(text, voice, rate=rate, pitch=pitch, proxy=os.environ.get("HTTPS_PROXY")).save(path)


def main():
    os.makedirs(OUT, exist_ok=True)
    if sys.argv[1:] == ["sample"]:                            # 試聽：兩個聲音各唸開頭幾句
        text = "".join(t for shot in SHOTS[:3] for _, t in shot)
        for k, v in VOICES.items():
            VOICE["旁白"] = v
            asyncio.run(say(text, "旁白", os.path.join(OUT, f"sample_{k}.mp3")))
        return
    for i, lines in enumerate(SHOTS, 1):
        if not lines:                                         # 沒有旁白的段落
            continue
        parts = []
        for j, (who, text) in enumerate(lines):
            path = os.path.join(OUT, f"{i}_{j}.mp3")
            asyncio.run(say(text, who, path))
            parts.append(path)
        inputs = [a for p in parts for a in ("-i", p)]
        pause = PAUSE_LAST if i == 6 else PAUSE               # 夜路講慢一點
        chain = "".join(f"[{k}]apad=pad_dur={pause}[p{k}];" for k in range(len(parts)))
        chain += "".join(f"[p{k}]" for k in range(len(parts))) + f"concat=n={len(parts)}:v=0:a=1[a]"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", chain, "-map", "[a]",
                        os.path.join(OUT, f"{i}.mp3")], check=True)
        print("voice", i, flush=True)


if __name__ == "__main__":
    main()
