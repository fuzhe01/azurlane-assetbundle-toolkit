"""Param28「切换」在 motion 里的取值 —— 它是不是画面切换的真开关？

## 已确认
· Param28 官方名「切换」，ship_l2d_map 零登记（交互层完全不碰）
· 静态绑定：5 格共享 band 285 → binding 686 → owner Param28（keys [0,1]）
· motion_chain.json 出现 3914 次、motion_curve_sets.json 4347 次

## 判据
读 110 个 motion3 里 Param28 曲线的首末值：
· 若某些组把它推到 1 ⇒ 播那些组时 5 格应该亮（若真是开关）
· 若全为 0 ⇒ Param28 从未被推到 1

同时实测：设 Param28=1 后，5 格的 vis/opacity/顶点 有没有任何变化。
"""
import glob
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
L2D = os.path.join(ROOT, 'Output', 'Live2D', 'feiteliekaer_4')
MOT = os.path.join(L2D, 'motion')

print('=== 1. 110 个 motion3 里 Param28 曲线的首末值 ===')
files = sorted(glob.glob(os.path.join(MOT, '*.motion3.json')))
rows = []
for p in files:
    g = os.path.basename(p).replace('.motion3.json', '')
    try:
        j = json.load(io.open(p, encoding='utf-8'))
    except Exception:
        continue
    seg = None
    for cu in (j.get('Curves') or []):
        if cu.get('Target') == 'Parameter' and cu.get('Id') == 'Param28':
            seg = cu.get('Segments')
            break
    if seg is None:
        rows.append((g, None, None))
        continue
    vals = [seg[i] for i in range(0, len(seg), 2) if i < len(seg)]
    rows.append((g, vals[0] if vals else None, vals[-1] if vals else None))

with28 = [(g, a, b) for g, a, b in rows if a is not None]
print(f'  有 Param28 曲线的组: {len(with28)} / {len(rows)}')
print()
print(f'{"组名":22s} 首值 → 末值')
for g, a, b in with28:
    mark = '  ← 推到 1' if (b is not None and abs(b - 1) < 0.01) else ''
    print(f'  {g:22s} {a} → {b}{mark}')

print()
pushed = [g for g, a, b in with28 if b is not None and abs(b) > 0.01]
print(f'  末值非零的组: {len(pushed)}  {pushed[:12]}')

print()
print('=== 2. Param28 在 moc3 里的量程 ===')
rng = (json.load(io.open(os.path.join(ROOT, 'Output', 'gallery_v2',
                                      'moc3_param_ranges.json'),
                         encoding='utf-8')) or {}).get('feiteliekaer_4') or {}
p28 = rng.get('Param28') or {}
print(f'  {p28}')

print()
print('=== 3. 这些组里 Param68（电视雪花）是否同时被推起 ===')
pairs = []
for p in files:
    g = os.path.basename(p).replace('.motion3.json', '')
    try:
        j = json.load(io.open(p, encoding='utf-8'))
    except Exception:
        continue
    d = {}
    for cu in (j.get('Curves') or []):
        if cu.get('Target') == 'Parameter' and cu.get('Id') in ('Param28', 'Param68'):
            seg = cu.get('Segments') or []
            vals = [seg[i] for i in range(0, len(seg), 2) if i < len(seg)]
            d[cu['Id']] = (vals[0], vals[-1]) if vals else None
    if 'Param28' in d:
        pairs.append((g, d.get('Param28'), d.get('Param68')))
print(f'{"组名":22s} {"Param28":16s} {"Param68"}')
for g, a, b in pairs[:16]:
    print(f'  {g:22s} {str(a):16s} {b}')