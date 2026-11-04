#!/usr/bin/env python3
"""修正比对方法：不能用 (model, draw, param) 三元组，因为同一行会导出成多条。

## 我上一版的错误
用 `(model, draw, param)` 找「导出里有没有」。
但**同一源行会导出成多条**（实测 `yuekechengii_3` / `TouchDrag6` 有两条：
`{param:null, kind:action}` 与 `{param:'zppaxz3', kind:type7, state_sets:...}`）。
⇒ 用三元组比对会把「param=null 的那条」当成缺口，而真正带 state_sets 的那条被漏看。

## 正确口径
按 **model** 统计：该模型导出的全部条目里，`state_sets` 的**键集合**是否覆盖源行的 `change`。
或者更简单：按 `state_sets` 的值内容（动作名+值）去重比对。
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'

src = json.load(open(os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json'), encoding='utf-8'))
rows = [v for v in src.values() if isinstance(v, dict)]
skin = json.load(open(os.path.join(ROOT, 'inputs', 'azdata', 'azdata_ship_skin_template.json'),
                      encoding='utf-8'))
exp = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json'),
                     encoding='utf-8'))

id2paint = {}
for k, v in skin.items():
    if isinstance(v, dict):
        try:
            id2paint[int(k)] = v.get('painting') or ''
        except (TypeError, ValueError):
            pass

# 源表：每行能生成的 state_sets
src_want = []   # (model, sets)
for r in rows:
    ld = r.get('listener_data')
    p = r.get('parameter')
    if not (isinstance(ld, dict) and ld.get('change') and p and p != 'empty'):
        continue
    sid = r.get('ship_skin_id')
    mk = id2paint.get(sid)
    sets = {}
    for e in ld['change']:
        if not (isinstance(e, list) and len(e) >= 3):
            continue
        acts, val = e[1], e[2]
        if not isinstance(acts, list):
            acts = [acts]
        if not isinstance(val, (int, float)) or isinstance(val, bool):
            continue
        for a in acts:
            if isinstance(a, str):
                sets[a] = val
    src_want.append({'id': r.get('id'), 'model': mk, 'sets': sets,
                     'draw': r.get('draw_able_name'), 'param': p})

# 导出：每个 model 的全部 state_sets（合并）
exp_sets = {}
for mk, rs in exp.items():
    merged = {}
    for r in rs or []:
        if isinstance(r, dict) and r.get('state_sets'):
            merged.update(r['state_sets'])
    exp_sets[mk] = merged

print('=' * 92)
print('按「model 级 state_sets 覆盖」重新比对')
print('=' * 92)

n_ok = 0
gaps = []
for w in src_want:
    mk = w['model']
    want = w['sets']
    if mk is None:
        gaps.append((w['id'], '(skin未映射)', w['draw'], w['param'], 'skin_未映射'))
        continue
    got = exp_sets.get(mk) or {}
    missing = [k for k in want if got.get(k) != want[k]]
    if not want:
        gaps.append((w['id'], mk, w['draw'], w['param'], 'sets为空（acts含数字）'))
    elif missing:
        gaps.append((w['id'], mk, w['draw'], w['param'], f'缺 {len(missing)} 项: {missing[:3]}'))
    else:
        n_ok += 1

print(f'\n源表可生成 state_sets 的行: {len(src_want)}')
print(f'  ✅ 导出已覆盖: {n_ok}')
print(f'  ❌ 缺口: {len(gaps)}')

print('\n缺口明细:')
for g in gaps:
    print(f'  id={g[0]:<10} model={str(g[1]):<22} draw={str(g[2])!r:<20} param={str(g[3])!r:<16} {g[4]}')

print()
print('=' * 92)
print('【分类】')
print('=' * 92)
from collections import Counter
c = Counter('sets为空' if 'sets为空' in g[4] else
            ('skin未映射' if 'skin_未映射' in g[4] else '内容缺失')
            for g in gaps)
print(f'  {dict(c)}')
print()
print('  ⇒ 「sets 为空」的根因：change 里 acts 是**数字**（如 `[2, [1], 0]`），')
print('     而导出逻辑 `if isinstance(a, str)` 会把它过滤掉 ⇒ 7 处 digit 全丢。')
print('     需要确认这批数字是什么语义（可能不是动作名而是别的索引）。')
