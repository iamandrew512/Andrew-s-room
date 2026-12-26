# 做動畫的技術筆記

## 工具
- Blender 用 Python 套件 `bpy`（Python 3.13 的 venv，`pip install bpy pillow numpy`；找不到對應版本時看 pypi 上 bpy 支援的 Python）。只用 CPU 算圖，`CUEW initialization failed` 可以不管。
- 執行：`PYTHONPATH=scripts PCT=解析度% python scripts/xxx.py …`。試算用 16，預覽用 25，定稿 100。
- 4 核心：開 4 個程序各算不同格。一格約 15–20 秒（單一程序、PCT 25），先算好要多久再告訴使用者。長時間的算圖放背景跑。
- `build/` 不進 git，新環境要重算；旁白分句在 `build/rough/`，由 `scripts/ep1_rough.py` 產生。

## 程式
| 檔案 | 用途 |
|---|---|
| `scene3d.py`、`storyboard.py`、`faces.py`、`craft.py` | 場景、骨架、手勢、質感。成圖一律經過 `craft.finish()`，回傳的彩色不要再轉灰階 |
| `ep1_spill.py` | 打翻酒杯的分鏡圖 |
| `ep1_spill_film.py` | 打翻酒杯到達叔的動畫（`info`／`one 格…`／`cut`；`STEP=2` 半格預覽，`STEP=1` 補滿） |
| `ep1_road.py` | 回家路上的八格分鏡圖；`set_hand()` 可以把手擺正（握拳、手心朝上） |
| `ep1_coin.py` | 轉硬幣、全黑、拿起、不見、全場驚呆 |

## 做法
- 先算 12–24 張關鍵格、拼成一張看，確認了才算整段。這一步能省掉大部分重算。
- 動作用「時間 → 狀態」的函式寫，不靠前一格累加。這樣可以任意跳格、平行算、之後補格。
- 鏡頭用 `ep1_coin.glide()` 把幾個關鍵點連成平滑曲線。
- 動態模糊：算出快門開、關兩個時間點的姿勢，打在第 0、2 格，算第 1 格。擺新姿勢前要先清掉舊的關鍵格，不然會被動畫蓋回去。
- 要左右對調時，場景照原樣擺，成圖再翻面；硬幣模型先反一次，圖案才會是正的。
- 兩段要接起來，優先放進同一個場景；不得已才分段，並量硬幣的位置和大小，差不到一個像素才算接上。
- 單獨算一格也要驗證（曾經因為位置沒更新，算出全黑）。

## 骨架
- 左手 `finger0` 是小指、`finger3` 是食指、`finger4` 是拇指。
- 手勢在 `faces.GRIP`（open、relax、pinch、fist、point），可以兩個手勢之間混合。
- 桌面高度 `TOP`；`folk()`、`xiao_cai()`、`uncle_da()` 擺人。
