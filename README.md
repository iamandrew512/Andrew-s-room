# 《強化魔術》短影音系列

企劃與腳本見 `docs/strong-magic-handoff.md`。

![第 1 集主視覺](renders/ep1_still.png)

## 風格（取代交接文件中的寫實 3D 方向）

2.5D（已確認 B 版）：3D 骨架，人物近黑、一階淡陰影加細邊光、不用木紋，嘴巴閉上；背景維持平面。
薄紗半透明，背景是舊紙畫天空、大淡月、分層樹林。`--form` 可調立體程度（預設 1.0）。

## 重新出圖

```bash
# Mac（路徑依 Blender 安裝位置）
BL=/Applications/Blender.app/Contents/MacOS/Blender
$BL -b -P scripts/build_scene.py -- --blend blend/ep1_magician.blend --render raw.png --samples 16
# 後製與標題（需要 pillow、numpy；--font 指到思源宋體 Bold）
python3 scripts/postprocess.py raw.png renders/ep1_still.png --font /path/to/SourceHanSerifTC-Bold.otf
```

`--raise 30` 可把左手舉起，用來檢查骨架。目前只在 Linux 上的 bpy 5.3.1（CPU）實際跑過。
