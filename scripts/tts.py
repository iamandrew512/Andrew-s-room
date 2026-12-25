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

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "build", "voice")
# 角色: (聲音, 語速, 音高)
VOICE = {
    "旁白": ("zh-TW-HsiaoChenNeural", "+8%", "+0Hz"),
    "小菜": ("zh-TW-YunJheNeural", "+18%", "+12Hz"),      # 又急又快
    "老達": ("zh-TW-YunJheNeural", "-8%", "-14Hz"),       # 慢、沉
    "朋友": ("zh-TW-HsiaoYuNeural", "+0%", "-2Hz"),
}
SHOTS = [
    [("旁白", "酒館裡，一桌朋友聊得正開心。")],
    [("旁白", "小菜突然插一句："), ("小菜", "欸，你看！"), ("旁白", "大家才剛轉頭，硬幣就不見了。")],
    [("朋友", "喔，還不錯啊。"), ("旁白", "大家繼續聊。"), ("小菜", "我明明沒有失誤啊……")],
    [("旁白", "過幾天，小菜跟老達去聚會。老達不急，等大家聊完才開口："), ("老達", "欸，我有一招練超久的，你們幫我看一下。")],
    [("旁白", "酒杯放下，椅子拉近。")],
    [("旁白", "硬幣握進手裡。打開，不見了。")],
    [("朋友", "哇！怎麼可能！！"), ("旁白", "小菜愣住："), ("小菜", "咦？這招我不是也變過嗎？")],
    [("旁白", "回家路上，小菜問："), ("小菜", "同一招，為什麼差這麼多？"), ("老達", "你開始的時候，他們知道嗎？"),
     ("小菜", "……他們在聊天。"), ("老達", "對啊，他們都還沒準備好，你就變完了。")],
    [("老達", "要先在他們心裡建立期待，"), ("老達", "觀眾有了期待，自然就會靠過來。")],
]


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
        pause = 0.45 if i == 9 else 0.22               # 「建立期待」後停半拍
        chain = "".join(f"[{k}]apad=pad_dur={pause}[p{k}];" for k in range(len(parts)))
        chain += "".join(f"[p{k}]" for k in range(len(parts))) + f"concat=n={len(parts)}:v=0:a=1[a]"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", chain, "-map", "[a]",
                        os.path.join(OUT, f"{i}.mp3")], check=True)
        print("voice", i, flush=True)


if __name__ == "__main__":
    main()
