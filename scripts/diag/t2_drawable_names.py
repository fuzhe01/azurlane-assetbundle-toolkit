#!/usr/bin/env python3
"""查 ougen_8 的真实 drawable 名：612 附近、以及鞋相关的那些。

## 已知
`getDrawableIndex('ArtMesh612')` 返回 711（不是 -1），但四格测 op 全是 0。
⇒ 名字对上了，但**这些件在冻结姿态下本来就不显示**（op=0 是正常值，非 bug）。

**⇒ 这推翻了「612 是第二只鞋」的假设**，或说明 612 在 idle 态不参与。
"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
p = os.path.join(ROOT, 'Output', 'Live2D', 'ougen_8', 'ougen_8.moc3')

import moc3

m = moc3.Moc3.from_file(p)
ids = list(m.art_mesh_ids)
print('=' * 80)
print(f'ougen_8 art_mesh {len(ids)} 个')
print('=' * 80)

print('\n【600~620 区间的名字】')
for i in range(600, min(620, len(ids))):
    print(f'  [{i}] {ids[i]}')

print('\n【前 20 个名字】')
for i in range(min(20, len(ids))):
    print(f'  [{i}] {ids[i]}')

print('\n【名字里含 ArtMesh 的数量】')
am = [i for i, x in enumerate(ids) if str(x).startswith('ArtMesh')]
print(f'  {len(am)} 个；前 5: {[(i, ids[i]) for i in am[:5]]}')

print('\n【索引 711 的真实名字】')
if 711 < len(ids):
    print(f'  [711] = {ids[711]}')
