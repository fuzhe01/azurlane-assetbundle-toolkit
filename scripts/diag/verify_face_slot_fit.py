"""抽样验证脸贴片位置：贴片贴到主图上后是否与脸部重合。

## 用户报告
「脸贴图的位置未完全贴合原图，有的比较贴合，有的则根本没有覆盖原图的对应正确位置」

## 方法
对 N 个皮肤，把 face 贴片按 slot_pct 贴到主图上，比较贴片区域与主图原脸部区域的差异。
若贴合，贴片边缘应与主图融合（差异小）；若错位，贴片会盖到不该盖的地方（差异大）。
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
ROOT = r'D:\azurlane-assetbundle-toolkit'
PV = os.path.join(ROOT, 'Output', 'Paintings_v2')
slots = json.load(io.open(os.path.join(PV, 'face_slots.json'), encoding='utf-8'))

# 抽样：找同时有主图和 face 贴片的皮肤
cands = []
for key, rec in slots.items():
    if not isinstance(rec, dict) or 'slot_pct' not in rec:
        continue
    main = os.path.join(PV, key + '.png')
    face = os.path.join(PV, key + '_face1.png')
    if os.path.isfile(main) and os.path.isfile(face):
        cands.append((key, main, face, rec))
    if len(cands) >= 8:
        break

print(f'抽样 {len(cands)} 个皮肤\n')
print(f'{"皮肤":20s} {"主图":14s} {"贴片":12s} {"slot_pct":30s} {"贴片覆盖区平均色差":>10s}')
print('-' * 110)

for key, main, face, rec in cands:
    mi = Image.open(main).convert('RGB')
    fi = Image.open(face).convert('RGBA')
    W, H = mi.size
    pct = rec['slot_pct']
    # slot_pct = [left%, top%, w%, h%]
    x0 = int(W * pct[0] / 100)
    y0 = int(H * pct[1] / 100)
    w = int(W * pct[2] / 100)
    h = int(H * pct[3] / 100)
    # 贴片缩放到槽位尺寸
    fr = fi.resize((max(1, w), max(1, h)), Image.LANCZOS)
    fa = np.asarray(fr).astype(np.float32)
    # 贴片 alpha > 128 的区域才参与比较
    mask = fa[:, :, 3] > 128
    if mask.sum() < 100:
        print(f'{key:20s} 贴片几乎全透明，跳过')
        continue
    # 主图对应区域
    crop = mi.crop((x0, y0, x0 + w, y0 + h))
    ca = np.asarray(crop).astype(np.float32)
    # 只比贴片不透明区
    m3 = np.repeat(mask[:, :, None], 3, axis=2)
    if m3.sum() == 0:
        continue
    diff = np.abs(fa[:, :, :3] - ca)
    mad = float(diff[m3].mean())
    print(f'{key:20s} {W}x{H:<8} {fi.size[0]}x{fi.size[1]:<6} '
          f'{str([round(x,1) for x in pct]):30s} {mad:10.2f}')

print()
print('判据：平均色差 < 25 视为贴合良好；> 40 视为明显错位')
