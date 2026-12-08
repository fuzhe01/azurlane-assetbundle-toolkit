"""针对用户点名的 `ougen_8`（微醺与试探的距离）核实 X / X_n 关系。

## 要回答
1. 两张图尺寸、宽高比
2. `_n` 是不是「原图去掉背景」（同一构图）还是「独立重绘」
3. 能否用简单缩放对齐（丝滑切换的前提）
4. face_slots.json 里的脸槽坐标在两张图上是否同一位置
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
BASE = 'ougen_8'

pa = os.path.join(PV, BASE + '.png')
pb = os.path.join(PV, BASE + '_n.png')
print('=== 1. 尺寸 ===')
ia = Image.open(pa)
ib = Image.open(pb)
print(f'  {BASE}    {ia.size[0]}x{ia.size[1]}  宽高比 {ia.size[0] / ia.size[1]:.4f}')
print(f'  {BASE}_n  {ib.size[0]}x{ib.size[1]}  宽高比 {ib.size[0] / ib.size[1]:.4f}')
ra, rb = ia.size[0] / ia.size[1], ib.size[0] / ib.size[1]
print(f'  宽高比差: {abs(ra - rb) / max(ra, rb) * 100:.2f}%')
print(f'  宽比: {ib.size[0] / ia.size[0]:.4f}   高比: {ib.size[1] / ia.size[1]:.4f}')

print()
print('=== 2. alpha 分布（_n 是否只是抽掉背景）===')
A = np.asarray(ia.convert('RGBA'))
B = np.asarray(ib.convert('RGBA'))
ta, tb = A[:, :, 3] < 128, B[:, :, 3] < 128
print(f'  {BASE}   透明: {ta.mean() * 100:5.1f}%')
print(f'  {BASE}_n 透明: {tb.mean() * 100:5.1f}%')

print()
print('=== 3. 非透明包围盒（人物在画布里的位置）===')
def bbox(arr):
    m = arr[:, :, 3] >= 128
    if not m.any():
        return None
    ys, xs = np.where(m)
    return int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())

ba, bb = bbox(A), bbox(B)
for nm, im, b in ((BASE, ia, ba), (BASE + '_n', ib, bb)):
    if b:
        w, h = im.size
        print(f'  {nm:14s} bbox={b}  '
              f'占画布: x {b[0] / w * 100:.1f}%~{b[2] / w * 100:.1f}%  '
              f'y {b[1] / h * 100:.1f}%~{b[3] / h * 100:.1f}%')

print()
print('=== 4. face_slots.json 里的脸槽 ===')
fs = json.load(io.open(os.path.join(PV, 'face_slots.json'), encoding='utf-8'))
for k in (BASE, BASE + '_n'):
    v = fs.get(k)
    print(f'  {k:14s} {json.dumps(v, ensure_ascii=False) if v else "无记录"}')

print()
print('=== 5. 结论 ===')
if ba and bb:
    # _n 的包围盒在原图坐标系里的相对位置
    rel_x = bb[0] / ib.size[0]
    rel_y = bb[1] / ib.size[1]
    rel_r = bb[2] / ib.size[0]
    rel_b = bb[3] / ib.size[1]
    print(f'  _n 人物占其画布: x {rel_x * 100:.1f}%~{rel_r * 100:.1f}%  '
          f'y {rel_y * 100:.1f}%~{rel_b * 100:.1f}%')
    if ba:
        cx_a = (ba[0] + ba[2]) / 2 / ia.size[0]
        cx_b = (bb[0] + bb[2]) / 2 / ib.size[0]
        cy_a = (ba[1] + ba[3]) / 2 / ia.size[1]
        cy_b = (bb[1] + bb[3]) / 2 / ib.size[1]
        print(f'  人物中心相对位置: 原图 ({cx_a:.3f},{cy_a:.3f})  '
              f'_n ({cx_b:.3f},{cy_b:.3f})')
        print(f'  中心偏移: dx={abs(cx_a - cx_b) * 100:.1f}%  '
              f'dy={abs(cy_a - cy_b) * 100:.1f}%')