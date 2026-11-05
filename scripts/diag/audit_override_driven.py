#!/usr/bin/env python3
"""量化：`kind_override`（parameter 撞动作组名）里，有多少行**其实驱动了可见件**。

## 背景
`build_ship_l2d_map.py:116-123`（旧判据）：
```python
if pname0 in grp: extra['_kind_override'] = 'action'   # 判成动作区
```
本轮已加「`circle==true` 时不 override」，修了 28 行 / 11 模型。

## 但还有一批
真源里 `action_trigger` 是**空字符串**（`''`）的行，`circle` 标记不存在
⇒ 走 `pname0 in grp` ⇒ 被判成 action。
**这批里有多少「其实驱动可见件」？** 用 `param_drawables` 判。

## 判据
```
① 该行被 override（param_was_action=true，产物 kind=action）
② 该模型有 param_drawables，且该 param 在表里非空 ⇒ **它驱动可见件**
   ⇒ 把它当「纯动作区」是错的（用户点了它本该切参数）
```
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

print('=' * 94)
print('① 产物里 param_was_action=true 的行（= 被 override 成动作区）')
print('=' * 94)

over = []
for m, rows in prod.items():
    for r in (rows or []):
        if isinstance(r, dict) and r.get('param_was_action'):
            over.append((m, r))
print(f'  共 {len(over)} 行 / {len(set(x[0] for x in over))} 个模型')

print()
print('=' * 94)
print('② 其中「其实驱动可见件」的（param_drawables 有非空映射）')
print('=' * 94)

driven = []
nod = []
for m, r in over:
    p = r.get('draw')          # override 后 param 被清空，用 draw 反查
    pm = pd.get(m)
    if pm is None:
        nod.append((m, r))
        continue
    # 原参数名：override 时 extra['action']=pname0，产物 param 被置 None
    # 只能从真源反查该 draw 对应的 parameter
    pname = None
    for sj in src.values():
        if not isinstance(sj, dict):
            continue
        if id2p.get(sj.get('ship_skin_id')) != m:
            continue
        if str(sj.get('draw_able_name')) == str(r.get('draw')):
            pname = sj.get('parameter')
            break
    if pname and (pm.get(pname) or []):
        driven.append((m, r.get('draw'), pname, len(pm.get(pname) or [])))

print(f'  有驱动证据但被判成动作区: **{len(driven)} 行 / {len(set(x[0] for x in driven))} 个模型**')
print(f'  （无 param_drawables 表、无法判定: {len(nod)} 行）')
print()
for x in driven[:20]:
    print(f'  {x[0]:<20} draw={str(x[1]):<16} param={str(x[2]):<16} 驱动 {x[3]} 件')

print()
print('=' * 94)
print('③ 影响模型清单')
print('=' * 94)
mods = sorted(set(x[0] for x in driven))
print(f'  {mods}')

print()
print('=' * 94)
print('【结论】')
print('=' * 94)
print(f'''  · {len(driven)} 行有驱动证据却被判成纯动作区 ⇒ 用户点它们本该**切参数**，实际只播动作
  · 修法：override 前再查一次驱动证据 —— `param_drawables` 里该参数非空 ⇒ 不 override
    （这比 `action_trigger` 字符串判据更硬：驱动件是几何事实）
  · ⚠️ 只在**该模型有 param_drawables 表**时才用这条；无表时保持旧行为（不扩大风险）
''')
