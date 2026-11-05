#!/usr/bin/env python3
"""读 moc3 里 `ShoseOff` / `Param352` 的真实值域（按 py-moc3 的 SECTION_LAYOUT 索引 48/49/50/51）。

## 此前已验证
`moc3_param_truth.py` 记录：参数段是 index **48 ids / 49 max / 50 min / 51 default**
（`max` 在 `min` 之前 —— 这点曾用官方 order 确证）。
"""
import os
import struct
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
P = os.path.join(ROOT, 'Output', 'Live2D', 'ougen_8', 'ougen_8.moc3')

import moc3

m = moc3.Moc3.from_file(P)
ids = list(m.get('parameter.ids'))
mx = list(m.get('parameter.max_values'))
mn = list(m.get('parameter.min_values'))
df = list(m.get('parameter.default_values'))

print('=' * 80)
print(f'ougen_8.moc3  {len(open(P, "rb").read())} 字节  {m.summary()}')
print('=' * 80)

print(f'\n  参数数 n={len(ids)}')

print('\n【目标参数值域（moc3 真值）】')
for k in ('ShoseOff', 'Param352', 'Param233', 'Stock1', 'Stock2'):
    if k in ids:
        i = ids.index(k)
        print(f'  {k:<10} idx={i:<4} min={mn[i]:>7.3f} max={mx[i]:>7.3f} def={df[i]:>7.3f}')
    else:
        print(f'  {k:<10} ❌ 不在 moc3')

print('\n【对照：真源 ship_l2d.json 声明的 range】')
print('  ShoseOff  range=[0, 1]   ← 真源业务层')
print('  Stock1    range=[0, 1]')
print('  Stock2    range=[0, 1]')
print('  Param352  真源**无行**（不是玩家可交互参数）')

