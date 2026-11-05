#!/usr/bin/env python3
"""查真源 `ship_l2d.json` 里 `ougen_8` 的 ShoseOff / Param352 / Param233 行。

## 为什么查
`COSTUME_LINK = { 'ougen_8': { ShoseOff: ['Param352'] } }` 这条联动的**来源**必须核实：
- 真源 `live2d.lua:81-84` 只有 4 种 `relation_type`（101/102/103/104 = drag_x/drag_y/action_index/idle），
  **没有「左右脚跟随」语义**
- 所以 `ShoseOff → Param352` 这个映射要么来自真源某行，要么是自造

## 判据
若真源里 `Param352` / `Param233` **根本没有行**，那它们就不是玩家可交互参数
⇒ `COSTUME_LINK` 是自造的 ⇒ 应删除，而不是给它们补映射。
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'

src = json.load(open(os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json'), encoding='utf-8'))
skin = json.load(open(os.path.join(ROOT, 'inputs', 'azdata',
                                   'azdata_ship_skin_template.json'), encoding='utf-8'))

id2p = {}
for k, v in skin.items():
    if isinstance(v, dict):
        try:
            id2p[int(k)] = (v.get('painting') or '').lower()
        except (TypeError, ValueError):
            pass

TARGETS = ('ShoseOff', 'Param352', 'Param233', 'Stock1', 'Stock2')

print('=' * 90)
print('真源 ship_l2d.json 里 ougen_8 的相关行')
print('=' * 90)

rows = [r for r in src.values() if isinstance(r, dict)]
found = 0
for r in rows:
    if id2p.get(r.get('ship_skin_id')) != 'ougen_8':
        continue
    p = str(r.get('parameter'))
    if p not in TARGETS:
        continue
    found += 1
    at = json.dumps(r.get('action_trigger'), ensure_ascii=False)
    print(f"  param={p:<10} draw={str(r.get('draw_able_name')):<14} "
          f"mode={r.get('mode')} range={r.get('range')}")
    print(f"           at={at[:110]}")

print(f'\n  命中 {found} 行')

print()
print('=' * 90)
print('【关键判定】')
print('=' * 90)
present = set()
for r in rows:
    if id2p.get(r.get('ship_skin_id')) != 'ougen_8':
        continue
    present.add(str(r.get('parameter')))

for t in ('Param352', 'Param233'):
    print(f'  {t} 在 ougen_8 的真源行里: ' + ('✅ 有' if t in present else '❌ **没有**'))
