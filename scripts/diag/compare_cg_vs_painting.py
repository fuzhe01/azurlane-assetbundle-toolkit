"""CG（Spine setup pose）vs 静态立绘（Paintings_v2）到底差在哪。

## 三个维度
1. **构图**：CG 是「游戏皮肤详情全屏构图」，立绘是「UI 图层合成构图」
2. **内容**：CG 有 Spine 全部件（可能含立绘没有的部件），立绘是静态多层合成
3. **可用性**：CG 能否配表情差分？（前面测过：CG 脸与立绘各表情相关度差异极小）

## 判据
对同时有 cg 和 image 的皮肤，比较：
- 尺寸比
- 肤色中心位置比（归一）
- 互相关（是否同一构图）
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
CG = os.path.join(ROOT, 'Output', 'CG_v2')
idx = json.load(io.open(os.path.join(ROOT, 'Output', 'gallery_v2',
                                     'index.json'), encoding='utf-8'))

both = []
for s in idx.get('ships') or []:
    for sk in (s.get('skins') or []):
        if sk.get('cg') and sk.get('image'):
            both.append(str(sk['key']))

print(f'同时有 CG 和立绘的皮肤: {len(both)}')
print()
print(f'{"皮肤":18s} {"CG尺寸":14s} {"立绘尺寸":14s} {"AR差":>7s} {"肤色中心差":>10s}')
print('-' * 74)
rows = []
for k in both[:15]:
    cp = os.path.join(CG, k + '.png')
    pp = os.path.join(PV, k + '.png')
    if not (os.path.isfile(cp) and os.path.isfile(pp)):
        continue
    ci = Image.open(cp)
    pi = Image.open(pp)
    ar_c = ci.size[0] / max(1, ci.size[1])
    ar_p = pi.size[0] / max(1, pi.size[1])
    ard = abs(ar_c - ar_p) / max(ar_c, ar_p)

    def skin_center(im):
        im = im.convert('RGBA').resize((200, 200), Image.LANCZOS)
        a = np.asarray(im).astype(np.float32)
        R, G, B = a[:, :, 0], a[:, :, 1], a[:, :, 2]
        m = ((R > 95) & (G > 40) & (B > 20) & (R > G + 15) & (R > B + 15)
             & (a[:, :, 3] > 128))
        if m.sum() < 100:
            return None
        ys, xs = np.where(m)
        return (xs.mean() / 200, ys.mean() / 200)

    cc, pc = skin_center(ci), skin_center(pi)
    sd = None
    if cc and pc:
        sd = ((cc[0] - pc[0]) ** 2 + (cc[1] - pc[1]) ** 2) ** 0.5
    print(f'{k:18s} {ci.size[0]}x{ci.size[1]:<10} {pi.size[0]}x{pi.size[1]:<10} '
          f'{ard * 100:6.1f}% {str(round(sd, 3) if sd else "?"):>10s}')
    rows.append((k, ci.size, pi.size, ard, sd))

if rows:
    import statistics as st
    print()
    print('=== 统计 ===')
    print(f'  宽高比差 中位: {st.median([r[3] for r in rows]) * 100:.1f}%')
    sds = [r[4] for r in rows if r[4] is not None]
    if sds:
        print(f'  肤色中心差 中位: {st.median(sds):.3f} (0~1 归一化)')
    same_size = sum(1 for r in rows if r[1] == r[2])
    print(f'  尺寸完全相同: {same_size}/{len(rows)}')
