# 畫風鎖定：《強化魔術》全系列

使用者已確認的畫風。8 集都照這份做，每次出圖、出片前先讀。只有使用者明確說要改，才能更動。

參考圖：`renders/ep1_boards_v2.jpg`（光線和構圖）、`renders/assets/body_360.jpg`（角色）、`renders/assets/inn_360.jpg` 和 `road_360.jpg`（場景）。

## 一句話
舊羊皮紙的暖光前，一群有稜有角的黑色木偶，靠剪影和肢體說故事。

## 主提示詞（英文，可直接貼給生圖工具）
```
Cinematic gothic shadow-puppet theatre, handcrafted and timeless. Tall, thin,
articulated puppets in near-black warm charcoal, with angular faceted shapes,
elongated limbs, visible ball joints and long skeletal fingers. Faces have NO
eyes: only a readable outline of nose, chin and hair, with a hinged jaw that
opens to speak. Emotion comes from posture, head angle, hands and the jaw.

Depth sits between flat paper silhouette and full 3D: solid enough to turn
around, lit so it still reads as a silhouette, with only a faint amber rim.

One soft golden backlight glows through an aged parchment wall behind the
subject and falls off into deep brown darkness at the edges. Sepia, parchment,
smoky brown, charcoal and faded amber only. Subtle paper fibre, water stains,
film grain, gentle halation, dark vignette, a few drifting dust motes.

Hollywood composition for a vertical 9:16 frame: subject on a third, half-body
framing, blurred foreground and background layers, generous elegant negative
space above. Clean background with few, finely drawn details. People and the
magic are the focus; the coin is the brightest object; props stay small.
```

## 不要出現（負面提示詞）
```
eyes, eyelids, eyebrows, realistic faces, uncanny valley, smooth sculpted
clay figures, chess-pawn figures, wood-coloured puppets, glossy 3D, plastic,
flat vector art, modern cartoon, neon or saturated colour, giant ghostly
shadows, illogical shapes, cluttered background, oversized candlesticks or
mugs, unfinished video-game look, phones or modern objects, text in image
```
也不可以照抄參考影片的角色、道具或構圖。

## 顏色
| 用途 | 色碼 |
|---|---|
| 背光 | `#E6B366` |
| 羊皮紙 | `#D7BE8C` |
| 硬幣亮面 | `#FFE699` |
| 燭火 | `#FFF2BD` |
| 月亮 | `#F7E6AD` |
| 夜空（最亮處） | `#3B2A14` |
| 近處山影 | `#2B2011` |
| 人物 | 帶暖色的近黑，不用純黑 |

色碼是場景裡設定的顏色，成片經過 `craft.finish()` 調色後會略有不同。

## 角色
- **達叔**：高帽、長鼻、細山羊鬍、破邊披風，披風有兩排菱形洞。動作慢、從容。
- **小菜**：往後翹的刺蝟頭、圍巾、一排鈕扣。動作急、重心不穩。
- **觀眾**：跟主角同一套骨架，只換帽子、髮型和衣服。
- 鈕扣、菱形洞、圍巾、頭髮都要貼在身上，轉到任何角度都不懸空。
- 肢體動作用 `scripts/faces.py` 的 `ACT`，說話用 `mouth()`。

## 場景
- **酒館**：方桌，牆面繞一圈，有花窗、酒架、壁爐、拱門、吊燈，彼此之間留白。
- **回家的路**：一顆大月亮、枯樹、遠山、矮籬笆，遠處有亮著燈的酒館。

## 鏡頭和動作
- 要有運鏡：環繞、推近、從肩後滑過、焦點轉換。不要定點拍，也不要都拍同一側。
- 大幅環繞留給重要時刻，不是每鏡都繞。
- 背光跟著鏡頭走，人物永遠是清楚的剪影。
- 木偶一拍二（每秒 12 個動作），鏡頭每秒 24 格保持順暢。
- 前景、人物、背景至少三層，鏡頭一動就看得出遠近。

## 字幕
- 思源宋體粗體、米白色，避開上下的介面區。
- 影片裡不放片尾小字；出處「觀念取自 Darwin Ortiz《Strong Magic》」寫在貼文文字裡（使用者決定）。
