"""抓出「贴片被拉伸变形」的真凶。

## 用户提供的证据
第一张图是**一条竖向模糊条带**（白底、蓝色头发、橙色局部），
第二张是完整立绘（白发、蓝色服装）。
⇒ 贴片被**纵向拉长**（或横向压扁）了，不是位置偏几像素。

## 假设
`slot_pct` 是按「成品尺寸 `out`」算的百分比：
```
x% = (face_px.x - crop_off.x) / out_w * 100
y% = (face_px.y - crop_off.y) / out_h * 100
w% = face_px.w / out_w * 100
h% = face_px.h / out_h * 100
```
但**贴片本身是按 `face_px` 裁的**（画布坐标），而 `out` 是**裁切后的成品尺寸**。
若 `canvas.getbbox()` 的裁切量与贴片裁切所用的坐标系不一致，
⇒ 贴片的宽高比与 `slot_pct` 推出的宽高比不一致 ⇒ 被拉伸。

## 判据：逐个皮肤比较
```
贴片真实宽高比  = 贴片PNG.size 的 w/h
期望宽高比      = slot_pct[2] / slot_pct[3] × (out_w / out_h)
两者差 > 1%     ⇒ 会被拉伸
```
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
ROOT = r'D:\azurlane-assetbundle-toolkit'
PV = os.path.join(ROOT, 'Output', 'Paintings_v2')
slots = json.load(io.open(os.path.join(PV, 'face_slots.json'), encoding='utf-8'))

# 建贴片索引
faces = {}
for f in os.listdir(PV):
    m = re.match(r'^(.+)_face(\d+)\.png$', f)
    if m:
        faces.setdefault(m.group(1), []).append((int(m.group(2)), f))
for k in faces:
    faces[k].sort()

print(f'{"皮肤":22s} {"贴片":12s} {"贴片AR":>8s} {"期望AR":>8s} {"误差":>8s}  判定')
print('-' * 84)
bad = []
n = 0
for k, v in slots.items():
    if not isinstance(v, dict):
        continue
    pct = v.get('slot_pct')
    out = v.get('out')
    if not pct or not out or len(pct) != 4 or len(out) != 2:
        continue
    lst = faces.get(k)
    if not lst:
        continue
    fp = os.path.join(PV, lst[0][1])
    try:
        im = Image.open(fp)
    except Exception:
        continue
    n += 1
    ar_face = im.size[0] / max(1, im.size[1])
    ar_exp = (pct[2] / 100 * out[0]) / max(1e-6, pct[3] / 100 * out[1])
    err = abs(ar_face - ar_exp) / max(ar_face, ar_exp)
    if err > 0.01:
        bad.append((k, im.size, out, pct, ar_face, ar_exp, err))
    if len(bad) <= 15 and err > 0.01:
        print(f'{k:22s} {im.size[0]}x{im.size[1]:<8} {ar_face:8.4f} {ar_exp:8.4f} '
              f'{err * 100:7.2f}%  ❌ 会拉伸')

print()
print(f'检查 {n} 个皮肤，宽高比不一致（>1%）的: {len(bad)} '
      f'({len(bad) / max(1, n) * 100:.1f}%)')
print()
print('=== 前 5 个不一致的完整数据 ===')
for k, sz, out, pct, arf, are, err in bad[:5]:
    print(f'  {k}:')
    print(f'    贴片尺寸 {sz[0]}x{sz[1]}  AR={arf:.4f}')
    print(f'    out={out}  slot_pct={pct}')
    print(f'    期望AR={are:.4f}  误差={err * 100:.2f}%')
    px = v.get('slot_px') if isinstance(v, dict) else None
    print(f'    slot_px={px}')

out_p = os.path.join(ROOT, '.diag', 'face_ar_mismatch.json')
io.open(out_p, 'w', encoding='utf-8', newline='\n').write(json.dumps(
    [{'k': b[0], 'face': list(b[1]), 'out': b[2], 'pct': b[3],
      'ar_face': round(b[4], 4), 'ar_exp': round(b[5], 4),
      'err': round(b[6], 4)} for b in bad], ensure_ascii=False, indent=1))
print(f'\n[WRITE] {out_p}')