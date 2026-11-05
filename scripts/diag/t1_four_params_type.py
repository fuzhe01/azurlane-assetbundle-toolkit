#!/usr/bin/env python3
"""查四个装扮参数的 actionTrigger.type —— 为什么 Stock1 掉回默认。"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
d = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json'),
                   encoding='utf-8'))
rows = [r for r in (d.get('ougen_8') or []) if isinstance(r, dict)]

print('=' * 82)
print('ougen_8 四个装扮参数的 actionTrigger')
print('=' * 82)

for r in rows:
    p = str(r.get('param'))
    if p in ('Stock1', 'Stock2', 'ShoseOff', 'Cloth1', 'BondEyes'):
        at = r.get('at') or {}
        dr = str(r.get('draw'))
        print(f"  {p:<10} draw={dr:<14} "
              f"type={at.get('type')} kind={r.get('kind')} mode={r.get('mode')}")

print()
print('=' * 82)
print('全部 kind=circle 的 type')
print('=' * 82)
for r in rows:
    if r.get('kind') == 'circle':
        at = r.get('at') or {}
        dr = str(r.get('draw'))
        pr = str(r.get('param'))
        print(f"  {dr:<14} -> {pr:<16} type={at.get('type')}")
