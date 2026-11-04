#!/usr/bin/env python3
"""查真源 mode 有没有导出到前端数据，以及前端 ACTION_MAP 读了哪些字段。

## 为什么要查
`paramExec` 现在支持 blend，但**调用方还没有传 mode** ⇒ 新代码永不生效。
必须先确认 mode 数据是否已在前端可用。

## 判据
- 若 `Output/gallery_v2/*.json` 里有 mode 字段 ⇒ 直接接
- 若没有 ⇒ 需先改导出脚本 `build_*` 把 mode 带出来
"""
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, 'Output', 'gallery_v2')
HTML = os.path.join(ROOT, 'gallery_src', 'index.html')

print('=' * 90)
print('① 前端数据文件里有没有 mode')
print('=' * 90)
if os.path.isdir(OUT):
    for fn in sorted(os.listdir(OUT)):
        if not fn.endswith('.json'):
            continue
        p = os.path.join(OUT, fn)
        try:
            d = json.load(open(p, encoding='utf-8'))
        except Exception:
            continue
        txt = json.dumps(d)
        has = '"mode"' in txt
        print(f'  {fn:<34}{"✅ 有 mode" if has else "—"}   {len(txt)//1024} KB')

print()
print('=' * 90)
print('② 源数据 ship_l2d 的 mode（确认真源存在）')
print('=' * 90)
src = os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json')
if os.path.isfile(src):
    d = json.load(open(src, encoding='utf-8'))
    rows = [v for v in d.values() if isinstance(v, dict)]
    import collections
    c = collections.Counter(r.get('mode') for r in rows)
    print(f'  ship_l2d.json mode 分布: {dict(c)}')

print()
print('=' * 90)
print('③ 前端哪些函数构建「参数互动区」表（需要传 mode 的地方）')
print('=' * 90)
s = open(HTML, encoding='utf-8').read()
lines = s.split('\n')
# 找 STOGS / ACTION_MAP / STATE_TOGGLES 的构建
for name in ('STOGS=', 'STOGS =', 'const ACTION_MAP', 'ACTION_MAP=', 'STATE_TOGGLES'):
    for i, l in enumerate(lines):
        if name in l and ('=' in l):
            print(f'  {i+1:5d}| {l.strip()[:118]}')
            break

print()
print('=' * 90)
print('④ paramExec.put 的调用点（需要加 blend 参数）')
print('=' * 90)
n = 0
for i, l in enumerate(lines):
    if 'paramExec.put(' in l:
        n += 1
        print(f'  {i+1:5d}| {l.strip()[:110]}')
print(f'  合计 {n} 处')
