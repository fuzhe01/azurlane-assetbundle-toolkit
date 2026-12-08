"""确认「古风 vs 谷风」哪个是未和谐名（用户第 4 问）。

## 判据（三条独立证据）
1. `name_code.json` 的 `name` 字段 —— 游戏官方中文名
2. `name_code.json` 的 `code` 字段 —— 和谐字形（如 `栭` 是 `谷` 的和谐替代）
3. `ship_name_map.py` 的来源注释 —— 它抄的是社区表还是游戏表

## 结论标准
若 `name_code[X].name` = 谷风 而 `ship_name_map[gufeng]` = 古风 ⇒
**谷风是未和谐名**（游戏表权威），古风是社区/和谐名。
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
NC = os.path.join(ROOT, 'inputs', 'gamecfg', 'name_code.json')
SM = os.path.join(ROOT, 'scripts', 'ship_name_map.py')

nc = json.load(io.open(NC, encoding='utf-8'))
print(f'name_code.json: {len(nc)} 条')
print()

# 找出所有「code 字形 != name」的（这些极可能是和谐对）
print('=== 「code 字形 ≠ name」的条目（和谐替代的典型特征）===')
odd = []
for k, v in nc.items():
    if not isinstance(v, dict):
        continue
    code = str(v.get('code') or '').strip()
    name = str(v.get('name') or '').strip()
    if code and name and code != name and len(code) == len(name):
        odd.append((k, code, name))
print(f'  共 {len(odd)} 条')
for k, c, n in odd[:20]:
    print(f'    code {k:>5s}  字形={c!r:8s} 名={n!r}')

print()
print('=== 用户点名的 gufeng ===')
for k, v in nc.items():
    if isinstance(v, dict) and str(v.get('name') or '') in ('谷风', '古风'):
        print(f'  code {k}: {json.dumps(v, ensure_ascii=False)}')

print()
print('=== ship_name_map.py 的来源注释（头部）===')
src = io.open(SM, encoding='utf-8').read()
head = src[:1600]
for ln in head.splitlines()[:28]:
    print('  ' + ln[:110])

print()
print('=== 结论 ===')
gf = None
for k, v in nc.items():
    if isinstance(v, dict) and str(v.get('name') or '') == '谷风':
        gf = (k, v)
        break
if gf:
    print(f'  name_code 表：code={gf[0]} 字形={gf[1].get("code")!r} 名={gf[1].get("name")!r}')
    print(f'  ship_name_map：gufeng → "古风"')
    print()
    print('  ⇒ **「谷风」是游戏官方未和谐名**（name_code 表权威）')
    print('    「古风」是社区/和谐名（ship_name_map 抄的表）')
    print('  ⇒ 应当采用 **谷风**')
else:
    print('  未找到')