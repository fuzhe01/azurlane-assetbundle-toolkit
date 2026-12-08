"""深入验证：`_n` 与 X 是不是同一构图（只是去掉背景）？

## 观察到的异常
```
_n 的高度几乎都是 2047（统一画布高）
w_ratio 低到 0.136（宽度只有原图的 1/7）
宽高比差中位 16.74%
```
若只是「去掉背景」，画布尺寸应基本不变（或等比裁切），不会变成 1/7 宽。

## 判据
1. `_n` 的高度是否真的集中在 2046-2048（统一画布）
2. `_n` 的宽高比分布（是否都是竖构图？）
3. 人像占比：`_n` 的 alpha 非透明区占多少（若接近满幅，说明它被裁到只剩人物）
"""
import io
import json
import os
import re
import sys
from collections import Counter

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from PIL import Image

ROOT = r'D:\azurlane-assetbundle-toolkit'
rows = json.load(io.open(os.path.join(ROOT, '.diag', 'n_pairs.json'),
                         encoding='utf-8'))
print(f'配对 {len(rows)} 对')

hs = Counter(r['b'][1] for r in rows)
print()
print('=== _n 的高度分布（前 8）===')
for h, c in hs.most_common(8):
    print(f'  h={h:6d}  {c:5d} 对  ({c / len(rows) * 100:.1f}%)')

print()
print('=== 原图高度分布（前 8）===')
ha = Counter(r['a'][1] for r in rows)
for h, c in ha.most_common(8):
    print(f'  h={h:6d}  {c:5d} 对  ({c / len(rows) * 100:.1f}%)')

print()
print('=== 宽高比对比 ===')
b_ar = [r['b'][0] / r['b'][1] for r in rows]
a_ar = [r['a'][0] / r['a'][1] for r in rows]
import statistics as st
print(f'  原图  宽高比 中位 {st.median(a_ar):.3f}  范围 {min(a_ar):.3f}~{max(a_ar):.3f}')
print(f'  _n    宽高比 中位 {st.median(b_ar):.3f}  范围 {min(b_ar):.3f}~{max(b_ar):.3f}')
print(f'  _n 里竖构图（宽<高）: {sum(1 for x in b_ar if x < 1)} / {len(rows)}')
print(f'  原图里竖构图（宽<高）: {sum(1 for x in a_ar if x < 1)} / {len(rows)}')

print()
print('=== 抽 5 对看 _n 的不透明占比（是否裁到只剩人物）===')
import numpy as np
PV = os.path.join(ROOT, 'Output', 'Paintings_v2')
Image.MAX_IMAGE_PIXELS = None
for r in rows[:5]:
    p = os.path.join(PV, r['base'] + '_n.png')
    if not os.path.isfile(p):
        continue
    try:
        im = Image.open(p).convert('RGBA')
        a = np.asarray(im)[:, :, 3]
        print(f'  {r["base"]:24s} {im.size[0]}x{im.size[1]}  '
              f'不透明={ (a >= 128).mean() * 100:5.1f}%')
    except Exception as e:
        print(f'  {r["base"]:24s} 读失败 {e}')

print()
print('=== 结论 ===')
print('若 _n 高度集中在 2047 且竖构图为主 ⇒ `_n` 是**独立重绘的竖版立绘**，')
print('  不是「原图去掉背景」，两者构图完全不同，无法用简单缩放对齐。')