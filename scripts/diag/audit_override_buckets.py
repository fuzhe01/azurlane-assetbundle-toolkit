#!/usr/bin/env python3
"""精确划分：`kind_override` 的 129 行里，哪些**真的该是参数区**。

## 为什么必须先分边界
上一版审计说「129 行有驱动证据」，但**「有驱动件」不等于「它是参数切档区」**：
```
情况 A: action_trigger = ''            → 真源**没有任何动作信息** ⇒ 只能是参数区
情况 B: action_trigger = {action:...}  → 真源**明确要求播动作** ⇒ 动作区
                                        （它的同名参数也会驱动件，那是动作曲线自己写的）
情况 C: action_trigger = {circle:true} → 已在上一轮修复
```
**⇒ 只有情况 A 该按参数区处理。情况 B 强行改成参数区会破坏动作播放。**

## 本审计：按 action_trigger 形态分组
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'

src = json.load(open(os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json'), encoding='utf-8'))
skin = json.load(open(os.path.join(ROOT, 'inputs', 'azdata',
                                   'azdata_ship_skin_template.json'), encoding='utf-8'))
prod = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json'),
                      encoding='utf-8'))
pd_path = os.path.join(ROOT, 'Output', 'gallery_v2', 'param_drawables.json')
pd = json.load(open(pd_path, encoding='utf-8')) if os.path.isfile(pd_path) else {}

id2p = {}
for k, v in skin.items():
    if isinstance(v, dict):
        try:
            id2p[int(k)] = (v.get('painting') or '').lower()
        except (TypeError, ValueError):
            pass

# 建立 (model, draw) → 真源行 索引
idx = {}
for sj in src.values():
    if not isinstance(sj, dict):
        continue
    m = id2p.get(sj.get('ship_skin_id'))
    if not m:
        continue
    idx[(m, str(sj.get('draw_able_name')))] = sj

print('=' * 94)
print('被 override（param_was_action）的行，按 action_trigger 形态分组')
print('=' * 94)

from collections import defaultdict
buckets = defaultdict(list)
for m, rows in prod.items():
    for r in (rows or []):
        if not isinstance(r, dict) or not r.get('param_was_action'):
            continue
        sj = idx.get((m, str(r.get('draw')))
                     )
        if not sj:
            buckets['<真源行找不到>'].append((m, r, None))
            continue
        at = sj.get('action_trigger')
        if at == '' or at is None:
            key = 'A: at 为空（无动作信息）'
        elif isinstance(at, dict) and at.get('action'):
            key = 'B: at 带 action（明确播动作）'
        elif isinstance(at, dict) and at.get('circle'):
            key = 'C: at circle=true'
        elif isinstance(at, dict) and at.get('action_list'):
            key = 'D: at 带 action_list'
        elif isinstance(at, dict):
            key = 'E: at 其它 dict ' + str(sorted(at.keys()))
        else:
            key = 'F: at 其它 ' + repr(at)[:30]
        buckets[key].append((m, r, sj))

for k in sorted(buckets):
    lst = buckets[k]
    print(f'\n【{k}】 {len(lst)} 行 / {len(set(x[0] for x in lst))} 模型')
    for m, r, sj in lst[:6]:
        p = sj.get('parameter') if sj else '?'
        n = len((pd.get(m) or {}).get(p) or []) if p else 0
        print(f'    {m:<20} draw={str(r.get("draw")):<16} param={str(p):<16} 驱动 {n} 件')

print()
print('=' * 94)
print('【结论 —— 该改哪一类】')
print('=' * 94)
nA = len(buckets.get('A: at 为空（无动作信息）', []))
print(f'''  情况 A（at 为空）: **{nA} 行**
     ⇒ 真源没有任何动作信息 ⇒ 只能是参数区 ⇒ **该改回 circle**
  情况 B（at 带 action）: {len(buckets.get('B: at 带 action（明确播动作）', []))} 行
     ⇒ 真源明确要求播动作 ⇒ **保持 action**（强行改会破坏动作播放）
  ⇒ 修复只应覆盖情况 A。
''')
