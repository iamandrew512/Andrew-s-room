"""第 1 集配音（台灣腔）：用 edge-tts 產生 build/voice/1.mp3 … 9.mp3。

  pip install edge-tts
  python scripts/tts.py && python scripts/animatic.py video build/voice
需要能連到 speech.platform.bing.com（旁白文字會送到微軟的語音服務）。
台詞照定稿劇本，請勿改動。
"""
import asyncio
import os
import subprocess

import edge_tts

from ep1_script import PAUSE, PAUSE_LAST, SHOTS

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "build", "voice")
# 角色: (聲音, 語速, 音高)
VOICE = {
    "旁白": ("zh-TW-HsiaoChenNeural", "+8%", "+0Hz"),
    "小菜": ("zh-TW-YunJheNeural", "+18%", "+12Hz"),      # 又急又快
    "達叔": ("zh-TW-YunJheNeural", "-8%", "-14Hz"),       # 慢、沉
    "朋友": ("zh-TW-HsiaoYuNeural", "+0%", "-2Hz"),
}

async def say(text, who, path):
    voice, rate, pitch = VOICE[who]
    await edge_tts.Communicate(text, voice, rate=rate, pitch=pitch).save(path)


def main():
    os.makedirs(OUT, exist_ok=True)
    for i, lines in enumerate(SHOTS, 1):
        parts = []
        for j, (who, text) in enumerate(lines):
            path = os.path.join(OUT, f"{i}_{j}.mp3")
            asyncio.run(say(text, who, path))
            parts.append(path)
        inputs = [a for p in parts for a in ("-i", p)]
        pause = PAUSE_LAST if i == 9 else PAUSE               # 「建立期待」後停半拍
        chain = "".join(f"[{k}]apad=pad_dur={pause}[p{k}];" for k in range(len(parts)))
        chain += "".join(f"[p{k}]" for k in range(len(parts))) + f"concat=n={len(parts)}:v=0:a=1[a]"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", chain, "-map", "[a]",
                        os.path.join(OUT, f"{i}.mp3")], check=True)
        print("voice", i, flush=True)


if __name__ == "__main__":
    main()
