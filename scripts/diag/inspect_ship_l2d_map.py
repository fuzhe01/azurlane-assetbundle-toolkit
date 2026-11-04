#!/usr/bin/env python3
"""看 ship_l2d_map.json 的结构，确认 mode 能否在 put 调用处取到。"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
p = os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json')
d = json.load(open(p, encoding='utf-8'))

print('=' * 90)
print('ship_l2d_map.json 结构')
print('=' * 90)
print(f'顶层键数: {len(d)}')
k0 = list(d.keys())[0]
print(f'样例键: {k0!r}')
v0 = d[k0]
print(f'值类型: {type(v0).__name__}')
if isinstance(v0, dict):
    print(f'子键数: {len(v0)}')
    k1 = list(v0.keys())[0]
    print(f'  子键样例: {k1!r}')
    print(f'  子值: {json.dumps(v0[k1], ensure_ascii=False)[:200]}')
elif isinstance(v0, list):
    print(f'元素数: {len(v0)}')
    print(f'  元素样例: {json.dumps(v0[0], ensure_ascii=False)[:220]}')

# 找含 mode 的条目
print('\n' + '=' * 90)
print('含 mode 的条目')
print('=' * 90)
n = 0
for mk, mv in d.items():
    if isinstance(mv, dict):
        for k, r in mv.items():
            if isinstance(r, dict) and 'mode' in r:
                print(f'  {mk} / {k}: {json.dumps(r, ensure_ascii=False)[:160]}')
                n += 1
                if n >= 5:
                    break
    elif isinstance(mv, list):
        for r in mv:
            if isinstance(r, dict) and 'mode' in r:
                print(f'  {mk}: {json.dumps(r, ensure_ascii=False)[:160]}')
                n += 1
                if n >= 5:
                    break
    if n >= 5:
        break
print(f'(共展示 {n} 条)')
