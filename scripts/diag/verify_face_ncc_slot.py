"""关键判据：贴片贴到 slot_pct 位置后，是否与主图那块区域匹配。

## 逻辑
- 若槽位正确 ⇒ 贴片 ≈ 主图在该槽位区域的内容（NCC 高）
- 若槽位错误 ⇒ 贴片 ≠ 主图在该区域的内容（NCC 低）
这是「贴合与否」的直接判据，不依赖尺寸/alpha 等间接特征。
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


def ncc(x, y):
    x = x.astype(np.float32).ravel()
    y = y.astype(np.float32).ravel()
    x = x - x.mean()
    y = y - y.mean()
    d = np.linalg.norm(x) * np.linalg.norm(y)
    return float((x @ y) / d) if d > 1e-6 else 0.0


def measure(key, rec, size=64):
    mp = os.path.join(PV, key + '.png')
    fp = os.path.join(PV, key + '_face1.png')
    if not (os.path.isfile(mp) and os.path.isfile(fp)):
        return None
    mi = Image.open(mp).convert('RGB')
    fi = Image.open(fp).convert('RGBA')
    W, H = mi.size
    p = rec['slot_pct']
    x0 = int(W * p[0] / 100)
    y0 = int(H * p[1] / 100)
    bw = max(1, int(W * p[2] / 100))
    bh = max(1, int(H * p[3] / 100))
    x0 = max(0, min(x0, W - 1))
    y0 = max(0, min(y0, H - 1))
    bw = min(bw, W - x0)
    bh = min(bh, H - y0)
    if bw < 8 or bh < 8:
        return None
    crop = mi.crop((x0, y0, x0 + bw, y0 + bh)).resize((size, size), Image.LANCZOS)
    patch = fi.convert('RGB').resize((size, size), Image.LANCZOS)
    return ncc(np.asarray(patch), np.asarray(crop))


# 全量统计，建立基线
allv = []
for k, r in slots.items():
    if not isinstance(r, dict) or 'slot_pct' not in r:
        continue
    v = measure(k, r)
    if v is not None:
        allv.append((k, v, float(r['slot_pct'][2]), float(r['slot_pct'][3])))

vals = [v for _, v, _, _ in allv]
print(f'全量样本: {len(vals)}')
print('贴片 vs 主图槽位区域 NCC 分布:')
print(f'  中位={np.median(vals):.3f}  p10={np.percentile(vals,10):.3f}  '
      f'p25={np.percentile(vals,25):.3f}  p90={np.percentile(vals,90):.3f}')
print(f'  NCC < 0.5 的: {sum(1 for v in vals if v<0.5)} 个')
print(f'  NCC < 0.3 的: {sum(1 for v in vals if v<0.3)} 个')
print(f'  NCC < 0.1 的: {sum(1 for v in vals if v<0.1)} 个')
print()
print('=== NCC 最低的 25 个（这些才是真正"没贴合"的）===')
for k, v, w, h in sorted(allv, key=lambda x: x[1])[:25]:
    print(f'  {k:24s} NCC={v:+.3f}  slot={w:5.1f}%x{h:5.1f}%')
print()
print('=== 之前 13 个异常的实际 NCC ===')
bad13 = ['dewenjun_2', 'miaofeng_2', 'longxiang_3', 'botelan_2', 'z52', 'beiqi',
         'yunlong_3', 'haman_4', 'z13_2', 'sizhannvshen', 'pinghai_8',
         'lingyangzhe21_1', 'ninghai_8']
for k, v, w, h in allv:
    if k in bad13:
        flag = '❌ 没贴合' if v < 0.3 else ('⚠️ 一般' if v < 0.5 else '✅ 贴合')
        print(f'  {k:24s} NCC={v:+.3f}  slot={w:5.1f}%x{h:5.1f}%  {flag}')
