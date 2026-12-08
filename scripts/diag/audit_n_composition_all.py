"""确认 X 与 X_n 的关系类型：是「同构图抽背景」还是「独立排版」。

## 三种可能
A. 同构图抽背景  ⇒ `_n` 的剪影在原图里能找到高相关匹配
B. 独立重绘      ⇒ 剪影形状不同，任何变换都匹配不上
C. 同一张图不同裁剪 ⇒ 剪影是原图的子区域（按比例缩小时能重合）

## 判据：**宽高比一致性**
若同构图，两张图的「人物区域」宽高比应接近。
本脚本量：`_n` 的剪影 bbox 宽高比 vs 原图对应区域（用 `_n` 尺寸比例估）的宽高比。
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


def bbox_of_alpha(a, thr=128):
    m = a >= thr
    if not m.any():
        return None
    ys, xs = np.where(m)
    return int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())


print(f'{"base":22s} {"原图":16s} {"无背景":16s} {"构图比":>8s} {"判定"}')
print('-' * 82)
rows = []
for f in sorted(os.listdir(PV)):
    if not f.endswith('_n.png'):
        continue
    base = f[:-6]
    pa = os.path.join(PV, base + '.png')
    pb = os.path.join(PV, f)
    if not os.path.isfile(pa):
        continue
    try:
        ia = Image.open(pa)
        ib = Image.open(pb)
    except Exception:
        continue
    # 缩小后算 bbox（快）
    A = np.asarray(ia.convert('RGBA').resize(
        (max(1, ia.size[0] // 8), max(1, ia.size[1] // 8)), Image.BILINEAR))
    B = np.asarray(ib.convert('RGBA').resize(
        (max(1, ib.size[0] // 8), max(1, ib.size[1] // 8)), Image.BILINEAR))
    ba = bbox_of_alpha(A[:, :, 3])
    bb = bbox_of_alpha(B[:, :, 3])
    if not ba or not bb:
        continue
    Ar = (ba[2] - ba[0]) / max(1, ba[3] - ba[1])     # 原图人物区宽高比
    Br = (bb[2] - bb[0]) / max(1, bb[3] - bb[1])     # _n 人物区宽高比
    ratio = min(Ar, Br) / max(Ar, Br)
    rows.append((base, ia.size, ib.size, Ar, Br, ratio))
    if len(rows) <= 20:
        print(f'{base:22s} {ia.size[0]}x{ia.size[1]:<10} {ib.size[0]}x{ib.size[1]:<10} '
              f'{ratio:8.3f} {"✅ 构图一致" if ratio > 0.9 else ("⚠️ 接近" if ratio > 0.8 else "❌ 不同构图")}')

print()
n = len(rows)
if n:
    import statistics as st
    rs = [r[5] for r in rows]
    print(f'=== 全库 {n} 对统计 ===')
    print(f'  构图比 > 0.95: {sum(1 for x in rs if x > 0.95)} ({sum(1 for x in rs if x > 0.95) / n * 100:.1f}%)')
    print(f'  构图比 > 0.90: {sum(1 for x in rs if x > 0.90)} ({sum(1 for x in rs if x > 0.90) / n * 100:.1f}%)')
    print(f'  构图比 > 0.80: {sum(1 for x in rs if x > 0.80)} ({sum(1 for x in rs if x > 0.80) / n * 100:.1f}%)')
    print(f'  中位: {st.median(rs):.3f}   最小: {min(rs):.3f}')

out = os.path.join(ROOT, '.diag', 'n_composition.json')
io.open(out, 'w', encoding='utf-8', newline='\n').write(json.dumps(
    [{'base': r[0], 'a': list(r[1]), 'b': list(r[2]),
      'ar_a': round(r[3], 4), 'ar_b': round(r[4], 4), 'ratio': round(r[5], 4)}
     for r in rows], ensure_ascii=False, indent=1))
print(f'\n[WRITE] {out}（{n} 对）')