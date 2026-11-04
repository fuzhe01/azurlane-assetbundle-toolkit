#!/usr/bin/env python3
"""确认 relation.delayed 已导出，并列出全部条目。"""
import json
import sys

sys.stdout.reconfigure(encoding='utf-8')

d = json.load(open(r'D:\azurlane-assetbundle-toolkit\Output\gallery_v2\ship_l2d_map.json',
                   encoding='utf-8'))

n = 0
rows_with = []
for mk, rows in d.items():
    for r in rows or []:
        if not isinstance(r, dict):
            continue
        rel = r.get('relation')
        if isinstance(rel, dict) and rel.get('delayed'):
            n += 1
            rows_with.append((mk, r.get('draw'), r.get('param'), rel['delayed']))

print('=' * 88)
print(f'relation.delayed 已导出：{n} 条')
print('=' * 88)
for mk, draw, param, dl in rows_with[:6]:
    print(f'\n{mk}  draw={draw!r}  param={param!r}')
    for it in dl:
        print(f'  idle={it.get("idle")} target={it.get("target")} '
              f'name={it.get("name")!r} time={it.get("time")} mode={it.get("mode")}')

# 统计 idle 值分布与 target 值
import collections
c_idle = collections.Counter()
c_name = collections.Counter()
for mk, draw, param, dl in rows_with:
    for it in dl:
        c_idle[it.get('idle')] += 1
        c_name[it.get('name')] += 1

print('\n' + '=' * 88)
print('统计')
print('=' * 88)
print(f'  idle 值分布: {dict(c_idle)}')
print(f'  目标参数名: {dict(c_name)}')
