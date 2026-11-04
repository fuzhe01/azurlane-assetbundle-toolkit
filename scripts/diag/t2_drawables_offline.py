#!/usr/bin/env python3
"""查 `param_drawables.json` 里为什么没有装扮参数（离线）。

## 已确认
`PARAM_DRAWABLES['ougen_8']` 350 个键，**0 个装扮参数**（ShoseOff/Stock1/Stock2/... 全缺）。
⇒ 前端 `buildCosGeo()` 因此建不出任何热区 ⇒ 画面点击永远点不到装扮区。
⇒ **T2 的真根因。**

## 要查
1. 产物 `param_drawables.json` 里是否也缺（若缺 ⇒ 生成侧的问题）
2. `build_param_drawables.py` 的筛选判据是什么（它按什么决定「哪些参数要有映射」）
"""
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'

d = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2', 'param_drawables.json'),
                   encoding='utf-8'))
mp = d.get('ougen_8') or {}
print('=' * 88)
print(f'param_drawables.json: {len(d)} 模型')
print(f'ougen_8: {len(mp)} 个参数有映射')
print('=' * 88)

print('\n【装扮参数是否在产物里】')
for k in ('ShoseOff', 'Stock1', 'Stock2', 'Cloth1', 'Cloth2', 'Cloth3',
          'BondEyes', 'BondMouth', 'ChestMoney', 'NeckMoney', 'MoveCamera',
          'ShowStar', 'L2dPlusShowStar', 'Param352', 'Param233'):
    ok = k in mp
    print(f'  {k:<18} {"✅ 在" if ok else "❌ 不在"}')

print(f'\n【产物里所有含 shoe/stock/cloth 的键】')
hits = [k for k in mp if re.search(r'shoe|stock|cloth|bond|money|star', k, re.I)]
print(f'  {hits if hits else "（无）"}')

# 生成脚本的筛选判据
P = os.path.join(ROOT, 'scripts', 'build_param_drawables.py')
print(f'\n【build_param_drawables.py 的筛选判据】')
if os.path.isfile(P):
    s = open(P, encoding='utf-8').read()
    lines = s.split('\n')
    for i, l in enumerate(lines):
        if re.search(r'COSTUME|costume|skip|continue|if.*not in|filter', l):
            print(f'  {i+1:>4}| {l.strip()[:110]}')
else:
    print('  ✗ 脚本不存在')
