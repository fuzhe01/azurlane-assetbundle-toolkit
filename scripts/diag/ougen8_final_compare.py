# -*- coding: utf-8 -*-
"""最终裁决：把 PoC 的 MoveCamera 组 与 页面的 Param373 组 按「视觉效果」并排。

用户提供的对比图：
  上排 MoveCamera -1/0/+1 —— 用户说这是"应该生效的"
  下排 Param373 0/10/20   —— 用户说这是"现在生效的"

但页面 Param373 全值域扫描（ougen8_param_sweep）证明：
  Param373=4/8/12 时**画面就是斜线分两块**，与用户上排的 MoveCamera 效果同构。

本脚本把两组图对齐到「同一视觉状态」并排，让用户确认：
  上排 MoveCamera=-1/0/+1（PoC 官方 framework）
  下排 Param373=4/8/12（页面 pixi，当前运行时）
若视觉一致 ⇒ 页面参数没错，只是用户对比图选的档位不对。
"""
import os
import sys
from PIL import Image, ImageDraw

ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.stdout.reconfigure(encoding="utf-8")

# 上排：PoC MoveCamera（用户说"应该生效"的）
TOP = [
    (r".diag/cubism_fw/ougen8/MoveCamera_neg1.png", "MoveCamera=-1 (PoC)"),
    (r".diag/cubism_fw/ougen8/MoveCamera_0.png",    "MoveCamera=0 (PoC)"),
    (r".diag/cubism_fw/ougen8/MoveCamera_1.png",    "MoveCamera=+1 (PoC)"),
]
# 下排：页面 Param373 中 3 档（真正产生分屏的档位）
BOTTOM = [
    (r".diag/ougen8_param_sweep/p4.png",  "Param373=4 (页面当前运行时)"),
    (r".diag/ougen8_param_sweep/p8.png",  "Param373=8 (页面当前运行时)"),
    (r".diag/ougen8_param_sweep/p12.png", "Param373=12 (页面当前运行时)"),
]

TW, TH = 400, 280
PAD, LBL = 8, 26
sheet = Image.new("RGB", (3*(TW+PAD)+PAD, 2*(TH+LBL+PAD)+PAD), (24,26,32))
d = ImageDraw.Draw(sheet)
for row, group in enumerate((TOP, BOTTOM)):
    for col, (path, label) in enumerate(group):
        full = os.path.join(ROOT, path)
        if not os.path.exists(full):
            print("MISS", path)
            continue
        im = Image.open(full).convert("RGB")
        w, h = im.size
        k = min(TW/w, TH/h)
        im = im.resize((int(w*k), int(h*k)), Image.LANCZOS)
        x = PAD + col*(TW+PAD)
        y = PAD + row*(TH+LBL+PAD)
        sheet.paste(im, (x + (TW-im.width)//2, y))
        d.text((x+4, y+TH+5), label, fill=(230,230,235))

out = os.path.join(ROOT, ".diag", "ougen8_final_compare.jpg")
q = 92
while True:
    sheet.save(out, "JPEG", quality=q)
    if os.path.getsize(out) <= 200*1024 or q <= 45:
        break
    q -= 8
print("written:", out, sheet.size, round(os.path.getsize(out)/1024), "KB")
