"""共用編輯網頁的方塊初始位置 → editor/clips.json。時間是畫面算出來的；旁白的 seg 是錄音檔裡的秒數，句子中間的停頓照原本錄的。"""
import json

import ep1_full as f
import ep1_coin as c
import ep1_voice
import ep1_spill_film as s

TEMPO = 1.2
AT = {2: 6.10, 3: 8.65, 4: 10.15, 5: 12.30, 6: 14.10, 15: 39.65, 16: 41.95, 17: 44.80, 18: 47.40, 19: 49.05, 20: 52.10, 21: 54.40}


def lines():
    n, out = 0, []
    for i, (a, t, seg, _) in enumerate(f.VOICE):
        n += 1
        out.append(dict(id=f"v{n:02d}", kind="voice", name=t.replace("\n", ""), sub=t, t=round(AT.get(i, a), 2), vol=1, on=True, gap=1, seg=[[b, z] for b, z, _ in seg]))
    return out


SFX = [("flip", "翻硬幣", .51, .5, .75, "硬幣在空中，到落進手心"), ("cup", "酒杯翻倒", 9.90, .8, .95, "杯子碰到桌面"),
       ("roll", "硬幣滾動", round(f.SP + s.ENTER, 2), .45, round(f.J + c.STOP - f.SP - s.ENTER, 2), "硬幣開始滾，到手指壓住"),
       ("spin", "硬幣旋轉", round(f.J + c.FLICK, 2), .4, 7.6, "撥下去，到倒下全黑"), ("ding", "叮", round(f.LAND, 2), .6, .95, "硬幣落進小菜手心")]

if __name__ == "__main__":
    V = lines()
    end = lambda v: v["t"] + (v["seg"][-1][1] - v["seg"][0][0]) / TEMPO
    for a, b in zip(V, V[1:] + [None]):
        print(a["id"], a["t"], round(end(a), 2), "空", b and round(b["t"] - end(a), 2), a["name"])
        assert not b or b["t"] > end(a) + .05
    S = [dict(id=i, kind="sfx", name=n, t=t, vol=v, on=True, len=l, tip=tip) for i, n, t, v, l, tip in SFX]
    json.dump(dict(fps=f.FPS // f.STEP, frames=len(f.FILM), cols=4, rows=6, fw=360, fh=640, tempo=TEMPO, clips=V + S), open(f"{f.ROOT}/editor/clips.json", "w"), ensure_ascii=False, indent=1)
