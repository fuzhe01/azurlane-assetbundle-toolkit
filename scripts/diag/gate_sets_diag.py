#!/usr/bin/env python3
"""诊断 `_gateSets(g)` 为什么找不到数据（enable=null）。

## 候选
| # | 原因 |
|---|---|
| A | 导出的 action 字段名不是 `action`（在 `at.action` 里）|
| B | `KEY2ROWS_CACHE[sk.key]` 为空（缓存未加载）|
| C | 该动作名在导出里确实没有 enable |

## 判据
直接读 ship_l2d_map.json 里 `touch_idle3` 的条目，看 enable 挂在哪个条目上。
"""
import json
import sys

sys.stdout.reconfigure(encoding='utf-8')

d = json.load(open(r'D:\azurlane-assetbundle-toolkit\Output\gallery_v2\ship_l2d_map.json',
                   encoding='utf-8'))

model = sys.argv[1] if len(sys.argv) > 1 else None
if not model:
    # 找第一个 enable 非空且有 touch_idle3 的模型
    for mk, rows in d.items():
        for r in rows or []:
            if not isinstance(r, dict):
                continue
            a = r.get('action') or (r.get('at') or {}).get('action')
            if a == 'touch_idle3' and r.get('enable'):
                model = mk
                break
        if model:
            break

print('=' * 88)
print(f'模型 {model}')
print('=' * 88)

rows = d.get(model) or []
print(f'条目数 {len(rows)}')

print('\n所有 action / at.action 等于 touch_idle3 的条目:')
n = 0
for r in rows:
    if not isinstance(r, dict):
        continue
    a = r.get('action')
    ata = (r.get('at') or {}).get('action')
    if a == 'touch_idle3' or ata == 'touch_idle3':
        n += 1
        print(f'\n  [{n}] 顶层字段: {sorted(r.keys())}')
        print(f'      action={a!r}  at.action={ata!r}')
        print(f'      enable={json.dumps(r.get("enable"), ensure_ascii=False)[:200]}')
        print(f'      ignore={json.dumps(r.get("ignore"), ensure_ascii=False)[:120]}')
        if r.get('at'):
            print(f'      at={json.dumps(r.get("at"), ensure_ascii=False)[:200]}')
        if n >= 3:
            break

if n == 0:
    print('  （无）')

print('\n' + '=' * 88)
print('结论')
print('=' * 88)
print('  ⇒ 前端 `_gateSets` 用 `e.action || (e.at&&e.at.action)` 找行。')
print('     若 enable 挂在「draw 区」条目上而 action 在 at.action 里，逻辑是对的。')
print('     若 enable 挂在别的条目（action 字段为空），就找不到。')
