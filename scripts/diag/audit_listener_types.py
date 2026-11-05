#!/usr/bin/env python3
"""全库审计：`listener_data` 的四种触发键（真源 `live2d.lua:47-53`）覆盖面。

## 真源枚举（`live2d.lua:47-53`）
```
ON_ACTION_PLAY        = 1   getChangeCheckName 返回 slot2.action      （**动作名**）
ON_ACTION_DRAG_CLICK  = 2   getChangeCheckName 返回 slot2.draw_able_name（**区名**）
ON_ACTION_CHANGE_IDLE = 3   getChangeCheckName 返回 slot2.idle        （**idle 号，数字**）
ON_ACTION_PARAMETER   = 4   nil
ON_ACTION_DOWN        = 5   nil
ON_ACTION_XY_TRIGGER  = 6   nil
ON_ACTION_DRAG_TRIGGER= 7   nil   ← **注意：type=7 返回 nil ⇒ change 永不触发**
```
⚠️ 这里有两个完全不同的 `type`，**必须分清**：
```
action_trigger.type  = 7  (= DRAG_LISTENER_EVENT)  ← 「这个 drag 对象是事件监听型」
listener_data.type   = 1  (= ON_ACTION_PLAY)      ← 「它监听哪种事件」
```
`KissShow` 是 `action_trigger.type=7` + `listener_data.type=1` ⇒ 按**动作名**触发。
**⇒ 本轮实现的判据（按动作名）方向是对的。**

## 本审计要回答：`type=3`（按 idle 号）是否被漏掉
产物生成脚本（`build_ship_l2d_map.py:207-209`）的导出条件：
```python
for a in acts:
    if isinstance(a, str): sets[a] = val      # ← 只收**字符串**
```
`type=3` 的触发键是 **int**（如 `[2,[1],0]` 里的 `1`）⇒ **被这个条件过滤掉** ⇒ 未导出。
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'

src = json.load(open(os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json'), encoding='utf-8'))
prod = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json'),
                      encoding='utf-8'))
skin = json.load(open(os.path.join(ROOT, 'inputs', 'azdata',
                                   'azdata_ship_skin_template.json'), encoding='utf-8'))

id2p = {}
for k, v in skin.items():
    if isinstance(v, dict):
        try:
            id2p[int(k)] = (v.get('painting') or '').lower()
        except (TypeError, ValueError):
            pass

rows = [r for r in src.values() if isinstance(r, dict)]

print('=' * 90)
print('全库 listener_data：按触发类型分类')
print('=' * 90)

from collections import defaultdict
by_type = defaultdict(list)
for r in rows:
    ld = r.get('listener_data')
    if not isinstance(ld, dict):
        continue
    t = ld.get('type')
    by_type[t].append(r)

for t in sorted(by_type, key=lambda x: (x is None, x)):
    lst = by_type[t]
    name = {1: 'ON_ACTION_PLAY(动作名)', 2: 'ON_ACTION_DRAG_CLICK(区名)',
            3: 'ON_ACTION_CHANGE_IDLE(idle号)', 4: 'PARAMETER',
            5: 'DOWN', 6: 'XY_TRIGGER', 7: 'DRAG_TRIGGER'}.get(t, str(t))
    models = {id2p.get(r.get('ship_skin_id'), '?') for r in lst}
    print(f'  type={t}  {name}')
    print(f'    行数 {len(lst)}   模型数 {len(models)}')

print()
print('=' * 90)
print('type=3（按 idle 号触发）的完整内容 —— 这些**从未导出**')
print('=' * 90)

for r in by_type.get(3, []):
    ld = r['listener_data']
    m = id2p.get(r.get('ship_skin_id'), '?')
    print(f'  model={m:<18} param={str(r.get("parameter")):<16} '
          f'change={json.dumps(ld.get("change"), ensure_ascii=False)}')

print()
print('=' * 90)
print('产物里 state_sets 的键类型统计（是否混入数字键）')
print('=' * 90)
str_keys = 0
int_keys = 0
for k, rs in prod.items():
    if not isinstance(rs, list):
        continue
    for r in rs:
        if not isinstance(r, dict):
            continue
        ss = r.get('state_sets')
        if not ss:
            continue
        for kk in ss:
            if kk.isdigit():
                int_keys += 1
            else:
                str_keys += 1
print(f'  字符串键 {str_keys}   纯数字键 {int_keys}')

print()
print('=' * 90)
print('【结论】')
print('=' * 90)
n1 = len(by_type.get(1, []))
n3 = len(by_type.get(3, []))
print(f'''  · type=1（动作名）{n1} 行 ⇒ **已实现**（本轮修的唇印就在这一类）
  · type=3（idle 号）{n3} 行 ⇒ **未实现**（导出条件只收字符串键，把 int 键过滤掉了）
     ⇒ 这是「切换到某个待机变体时把参数设为某值」的机制，**全库 {n3} 行缺失**
  · type=2/4/5/6/7 ⇒ 真源 `getChangeCheckName` 要么返回区名（2）、要么返回 nil（4-7）
     ⇒ type=7 的 change **永不触发**（真源自己就是死代码）
''')
