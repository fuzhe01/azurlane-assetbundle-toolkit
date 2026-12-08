"""量化表情贴片位置偏差（用户第 3 条）。

## 用户原话
> 「表情差分的脸贴图的位置不太对，在应用到原图时有细微差别」

## 已知实现
页面 `layoutPatch` 按 `face_slots.json` 的 `slot_pct` 把贴片绝对定位到主图上：
```
slot_pct = [x_pct, y_pct, w_pct, h_pct]     # 相对主图尺寸的百分比
slot_px  = [x, y, w, h]                      # 相对主图尺寸的像素
```
贴片文件本身是**已裁好的脸槽**（`_faceN.png`），尺寸应等于 `slot_px` 的 w/h。

## 本脚本查三件事
1. **`slot_pct` 与 `slot_px` 是否自洽**（pct × 主图尺寸 == px？）
2. **贴片实际尺寸是否等于 `slot_px` 的 w/h**（不等就说明裁切位置/尺寸有偏差）
3. **偏差分布**：全库有多少个皮肤的贴片尺寸与 slot_px 不匹配、差多少像素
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
SLOTS = os.path.join(PV, 'face_slots.json')

slots = json.load(io.open(SLOTS, encoding='utf-8'))
print(f'face_slots.json: {len(slots)} 条')
print()

# 1) pct 与 px 自洽性
bad_pct = []
for k, v in list(slots.items()):
    if not isinstance(v, dict):
        continue
    out = v.get('out')
    pct = v.get('slot_pct')
    px = v.get('slot_px')
    if not (out and pct and px and len(out) == 2 and len(pct) == 4 and len(px) == 4):
        continue
    W, H = out
    calc = [pct[0] / 100 * W, pct[1] / 100 * H, pct[2] / 100 * W, pct[3] / 100 * H]
    err = [abs(calc[i] - px[i]) for i in range(4)]
    if max(err) > 1.5:
        bad_pct.append((k, out, pct, px, [round(e, 2) for e in err]))

print(f'1) slot_pct × out 与 slot_px 不自洽的: {len(bad_pct)}')
for b in bad_pct[:8]:
    print(f'   {b[0]:24s} out={b[1]} err={b[4]}')
print()

# 2) 贴片实际尺寸 vs slot_px 的 w/h
print('2) 贴片实际尺寸 vs slot_px[2:4]')
mismatch = []
checked = 0
no_face = 0
# ⚠️ 先一次性扫目录建表（原来在循环里 join(os.listdir()) 是 O(n²)，全库要跑很久）
_all = os.listdir(PV)
_face_map = {}
for _f in _all:
    _m = re.match(r'^(.+)_face(\d+)\.png$', _f)
    if _m:
        _face_map.setdefault(_m.group(1), []).append((int(_m.group(2)), _f))
for _k in _face_map:
    _face_map[_k].sort()
print(f'  盘上带贴片的皮肤: {len(_face_map)}')

for k, v in slots.items():
    if not isinstance(v, dict):
        continue
    px = v.get('slot_px')
    if not px or len(px) != 4:
        continue
    lst = _face_map.get(k)
    if not lst:
        no_face += 1
        continue
    f1 = os.path.join(PV, lst[0][1])
    if not os.path.isfile(f1):
        continue
    try:
        im = Image.open(f1)
    except Exception:
        continue
    checked += 1
    dw, dh = im.size[0] - px[2], im.size[1] - px[3]
    if abs(dw) > 0 or abs(dh) > 0:
        mismatch.append((k, px[2], px[3], im.size[0], im.size[1], dw, dh))

print(f'  检查了 {checked} 个皮肤的贴片（{no_face} 个无贴片）')
print(f'  尺寸与 slot_px 不一致的: {len(mismatch)}')
print()
print(f'{"皮肤":26s} {"slot_px w×h":14s} {"贴片 w×h":14s} {"差"}')
print('-' * 74)
for m in mismatch[:20]:
    print(f'{m[0]:26s} {m[1]}×{m[2]:<10} {m[3]}×{m[4]:<10} {m[5]:+d}×{m[6]:+d}')

if mismatch:
    dws = [abs(m[5]) for m in mismatch]
    dhs = [abs(m[6]) for m in mismatch]
    import statistics as st
    print()
    print(f'  宽差 中位 {st.median(dws):.0f}px 最大 {max(dws)}px')
    print(f'  高差 中位 {st.median(dhs):.0f}px 最大 {max(dhs)}px')

out = os.path.join(ROOT, '.diag', 'face_slot_mismatch.json')
io.open(out, 'w', encoding='utf-8', newline='\n').write(
    json.dumps([{'k': m[0], 'slot_wh': [m[1], m[2]], 'face_wh': [m[3], m[4]],
                 'diff': [m[5], m[6]]} for m in mismatch],
               ensure_ascii=False, indent=1))
print(f'\n[WRITE] {out}（{len(mismatch)} 条）')