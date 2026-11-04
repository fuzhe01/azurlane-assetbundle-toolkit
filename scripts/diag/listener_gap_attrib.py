#!/usr/bin/env python3
"""追查那 10 条 listener_data 缺口的真实原因。

## 已知
```
源表满足导出条件 59 条
导出含 state_sets 52 条（模型级统计）
按 (model, draw, param) 精确比对，缺 10 条
未映射 skin_id 仅 2 个: [306072, 1031651]
```
⇒ 10 条缺口 vs 2 个未映射，**对不上**。

## 要查
1. 那 10 条的 skin_id 各自映射到哪个模型（是否与别的行「撞在同一个 (model, draw, param)」）
2. 是不是因为**同 (model, draw, param) 多条**，导出时后者覆盖前者
"""
import collections
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'

src = json.load(open(os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json'), encoding='utf-8'))
rows = [v for v in src.values() if isinstance(v, dict)]
skin = json.load(open(os.path.join(ROOT, 'inputs', 'azdata', 'azdata_ship_skin_template.json'),
                      encoding='utf-8'))

id2paint = {}
for k, v in skin.items():
    if not isinstance(v, dict):
        continue
    try:
        id2paint[int(k)] = v.get('painting') or ''
    except (TypeError, ValueError):
        pass

exp = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json'),
                     encoding='utf-8'))

# 建立导出索引
have = set()
for mk, rs in exp.items():
    for r in rs or []:
        if not isinstance(r, dict):
            continue
        if r.get('state_sets'):
            have.add((mk, str(r.get('draw') or '').lower(), str(r.get('param') or '').lower()))

print('=' * 90)
print('10 条缺口的归因')
print('=' * 90)

miss = []
for r in rows:
    ld = r.get('listener_data')
    p = r.get('parameter')
    if not (isinstance(ld, dict) and ld.get('change') and p and p != 'empty'):
        continue
    sid = r.get('ship_skin_id')
    mk = id2paint.get(sid)
    dname = str(r.get('draw_able_name') or '').lower()
    pn = str(p).lower()
    if mk is None:
        miss.append((r.get('id'), sid, '(未映射)', dname, pn, 'skin 未映射'))
        continue
    if not any(mk_ == mk and d_ == dname and p_ == pn for mk_, d_, p_ in have):
        # 检查是否有同 (model, draw, param) 的其他行带 state_sets
        dup = [(k, d, pp) for k, d, pp in have if k == mk and d == dname and pp == pn]
        miss.append((r.get('id'), sid, mk, dname, pn,
                     '同键存在' if dup else '导出时被丢'))

print(f'\n缺 {len(miss)} 条:')
for m in miss:
    print(f'  id={m[0]:<10} skin={m[1]:<8} model={m[2]:<14} draw={m[3]!r:<20} param={m[4]!r:<16} → {m[5]}')

# 统计归因
c = collections.Counter(m[5] for m in miss)
print(f'\n归因分布: {dict(c)}')

print()
print('=' * 90)
print('补充：源表里同一 (skin_id, draw, param) 是否重复')
print('=' * 90)
key = collections.defaultdict(list)
for r in rows:
    ld = r.get('listener_data')
    p = r.get('parameter')
    if not (isinstance(ld, dict) and ld.get('change') and p and p != 'empty'):
        continue
    sid = r.get('ship_skin_id')
    mk = id2paint.get(sid)
    dname = str(r.get('draw_able_name') or '').lower()
    pn = str(p).lower()
    key[(mk, dname, pn)].append(r.get('id'))

dups = {k: v for k, v in key.items() if len(v) > 1}
print(f'  重复键: {len(dups)}')
for k, v in list(dups.items())[:6]:
    print(f'    {k} → ids {v}')
