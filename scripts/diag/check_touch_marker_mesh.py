#!/usr/bin/env python3
"""核实：`Touch*` 标记件是否在 moc3 里是**独立的 art mesh**（真源热区几何）。

## 为什么这条决定一切
真源命中几何 = `CubismRaycastable` 组件的 GameObject 上的 `CubismRenderer`
⇒ 每个热区是一个**专门放置的四边形标记**（名字如 `TouchDrag17`），几何就是那个四边形。
而我们的实现是「参数 → 它驱动的可见部件多边形」的**聚合体**。
⇒ 两者几何完全不同 ⇒ 即使优先级对，点到的区域也不一样。

## 判据
1. moc3 的 `art_mesh_ids` 里有没有 `TouchDrag17` / `TouchDrag15` / `TouchDrag16`
2. 若有 ⇒ 它们就是真源热区几何，我们应该**直接用它们**，而不是用参数驱动件
"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
L2D = os.path.join(ROOT, 'Output', 'Live2D')

import moc3

for model in ('ougen_8', 'qiershazhi_2'):
    p = os.path.join(L2D, model, '%s.moc3' % model)
    if not os.path.isfile(p):
        print(f'{model}: moc3 不存在')
        continue
    m = moc3.Moc3.from_file(p)
    ids = list(m.art_mesh_ids)
    print('=' * 80)
    print(f'{model}: art_mesh {len(ids)} 个')
    print('=' * 80)

    touch = [x for x in ids if str(x).lower().startswith('touch')]
    print(f'  以 Touch 开头的 art mesh: {len(touch)} 个')
    for t in touch[:16]:
        print(f'    {t}')

    print()
    for nm in ('TouchDrag17', 'TouchDrag15', 'TouchDrag16', 'TouchHead'):
        print(f'  {nm}: ' + ('✅ 在 art_mesh_ids 里' if nm in ids else '❌ 不在'))
    print()
