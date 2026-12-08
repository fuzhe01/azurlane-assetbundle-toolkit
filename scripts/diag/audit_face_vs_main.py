"""查 ougen_8 色彩差 17.69 的原因（其他皮肤只有 1-4）。

## 假设
`ougen_8` 的 `_face1.png` 与主图的同区域画的是**不同表情**。
主图默认表情 vs face1，本来就是不同的脸 ⇒ 色彩差大是**正常的**。

## 判据
比较「主图默认脸」与「每个贴片」的差，看 face1 是不是最小。
若是 ⇒ face1 ≈ 主图，差 17.69 是因为细节微调，不是缺陷。
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
ROOT = r'D:\azurlane-assetbundle-toolkit'
PV = os.path.join(ROOT, 'Output', 'Paintings_v2')
slots = json.load(io.open(os.path.join(PV, 'face_slots.json'), encoding='utf-8'))

for ck in ('ougen_8', 'feiteliekaer_3'):
    bp = os.path.join(PV, ck + '.png')
    sl = slots.get(ck) or {}
    px = sl.get('slot_px')
    if not (os.path.isfile(bp) and px):
        continue
    x, y, w, h = px
    B = np.asarray(Image.open(bp).convert('RGBA'))
    sub = B[y:y + h, x:x + w]
    faces = sorted([f for f in os.listdir(PV)
                    if re.match(rf'^{re.escape(ck)}_face\d+\.png$', f)],
                   key=lambda s: int(re.search(r'_face(\d+)', s).group(1)))
    print(f'\n=== {ck}  主图默认脸 vs 各贴片 ===')
    print(f'{"贴片":12s} {"尺寸":12s} {"平均通道差":>12s} {"最大差":>8s}')
    rows = []
    for f in faces:
        P = np.asarray(Image.open(os.path.join(PV, f)).convert('RGBA')
                       .resize((w, h), Image.LANCZOS))
        m = (sub[:, :, 3] >= 250) & (P[:, :, 3] >= 250)
        if m.sum() < 100:
            continue
        d = np.abs(sub[:, :, :3].astype(np.int16) - P[:, :, :3].astype(np.int16))[m]
        rows.append((f, d.mean(), d.max()))
        print(f'{f:12s} {w}x{h:<8} {d.mean():12.2f} {d.max():8d}')
    if rows:
        rows.sort(key=lambda t: t[1])
        print(f'  ⇒ 最接近主图的贴片: {rows[0][0]}（差 {rows[0][1]:.2f}）')
        print(f'    这与「表情1 一般就是原图对应表情」的说法'
              f'{"一致" if rows[0][0].endswith("face1.png") else "**不一致**"}')