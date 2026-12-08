"""既然 layoutPatch 数学正确（偏差 <1px），那"细微差别"来自哪里？

## 三个嫌疑
A. **贴片自身的裁切区域**与 `slot_px` 不完全对应：
   `_faceN.png` 是裁好的图，但裁切时用的是 **原图坐标系**，
   而页面贴片时用 `slot_pct × 主图显示尺寸`。若原图 → 显示 的缩放不是纯等比
   （如主图被 `object-fit` 或 CSS 影响），就会有比例误差。
B. **贴片里有透明边**：`slot_px` 是「脸槽」的框，而贴片 PNG 的实际有效像素
   可能比框小（边上透明），视觉上像"位置偏了"。
C. **主图与贴片的分辨率不同**：贴片 336×350，主图 2674×1545。
   缩放贴片到 131×137 时用的插值算法与主图不同，边缘会有一点点视觉差。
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

print('=== A. 贴片是否纯等比（宽高比 vs slot_px）===')
bad_ar = []
n = 0
for k, v in list(slots.items())[:400]:
    if not isinstance(v, dict):
        continue
    px = v.get('slot_px')
    if not px or len(px) != 4:
        continue
    f = os.path.join(PV, f'{k}_face1.png')
    if not os.path.isfile(f):
        continue
    try:
        im = Image.open(f)
    except Exception:
        continue
    n += 1
    ar_slot = px[2] / max(1, px[3])
    ar_face = im.size[0] / max(1, im.size[1])
    if abs(ar_slot - ar_face) / max(ar_slot, ar_face) > 0.01:
        bad_ar.append((k, px[2], px[3], im.size[0], im.size[1],
                       round(ar_slot, 4), round(ar_face, 4)))
print(f'  检查 {n} 个，宽高比差 >1% 的: {len(bad_ar)}')
for b in bad_ar[:10]:
    print(f'    {b[0]:24s} slot {b[1]}x{b[2]}  face {b[3]}x{b[4]}  '
          f'ar {b[5]} vs {b[6]}')

print()
print('=== B. 贴片里的透明边（有效像素 vs 画布）===')
print(f'{"皮肤":24s} {"贴片尺寸":12s} {"有效bbox":20s} 透明边(左,上,右,下)')
print('-' * 84)
n_edge = 0
samples = 0
for k, v in list(slots.items()):
    if samples >= 15:
        break
    if not isinstance(v, dict):
        continue
    f = os.path.join(PV, f'{k}_face1.png')
    if not os.path.isfile(f):
        continue
    try:
        im = Image.open(f).convert('RGBA')
    except Exception:
        continue
    a = np.asarray(im)[:, :, 3]
    m = a >= 8
    if not m.any():
        continue
    ys, xs = np.where(m)
    x0, y0, x1, y1 = int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())
    W, H = im.size
    edges = (x0, y0, W - 1 - x1, H - 1 - y1)
    samples += 1
    if max(edges) > 2:
        n_edge += 1
    print(f'{k:24s} {W}x{H:<8} [{x0},{y0},{x1},{y1}]{edges}')

print()
print(f'=== 结论 ===')
print(f'A. 宽高比不一致的 {len(bad_ar)} 个 ⇒ {"需要按贴片实际比例摆" if bad_ar else "纯等比，不是问题"}')
print(f'B. 有透明边（>2px）的 {n_edge}/{samples} 个 ⇒ '
      f'{"贴片含透明边，视觉上像偏移" if n_edge > samples * 0.5 else "基本无透明边"}')