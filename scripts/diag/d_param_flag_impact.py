#!/usr/bin/env python3
"""D 阶段核心：`_parameterUpdateFlag` 的白名单 type 有哪些？影响多少行？

## 真源（live2ddrag.lua:631-665）
```lua
updateParameterUpdateFlag:
  DRAG_CLICK_ACTION(2)         → true
  DRAG_RELATION_IDLE(5)        → 条件逻辑（remove_com_list）
  DRAG_LISTENER_EVENT(7)       → true
  DRAG_DOWN_TOUCH(8)           → true
  DRAG_ANIMATION_PLAY(10)      → true
  DRAG_WITH_PARAMETER_MOVE(13) → true
  DRAG_MOVE_DOWN_UP(14)        → true
  DRAG_GAME_XIAQI(15)          → true
  else                         → **false**
```
⇒ 只有这些 type 才推进参数；其余一律不写。
"""
import json
import sys
import collections

sys.stdout.reconfigure(encoding='utf-8')

WHITE = {2, 5, 7, 8, 10, 13, 14, 15}
TYPE_NAMES = {
    1: 'DRAG_TIME_ACTION', 2: 'DRAG_CLICK_ACTION', 3: 'DRAG_DOWN_ACTION',
    4: 'DRAG_RELATION_XY', 5: 'DRAG_RELATION_IDLE', 6: 'DRAG_CLICK_MANY',
    7: 'DRAG_LISTENER_EVENT', 8: 'DRAG_DOWN_TOUCH', 9: 'DRAG_CLICK_PARAMETER',
    10: 'DRAG_ANIMATION_PLAY', 11: 'DRAG_CLICK_RANGE', 12: 'DRAG_EXTEND_ACTION_RULE',
    13: 'DRAG_WITH_PARAMETER_MOVE', 14: 'DRAG_MOVE_DOWN_UP',
    15: 'DRAG_GAME_XIAQI', 16: 'DRAG_GAME_XIAQI_RESULT',
}

with open(r'D:\azurlane-assetbundle-toolkit\inputs\azdata\ship_l2d.json',
          encoding='utf-8') as f:
    d = json.load(f)
rows = [v for v in d.values() if isinstance(v, dict)]

print('=' * 88)
print('D 阶段：`_parameterUpdateFlag` 白名单 type 影响面')
print('=' * 88)
print(f'ship_l2d 总行数 {len(rows)}')
print()

c = collections.Counter()
for r in rows:
    at = r.get('action_trigger')
    t = at.get('type') if isinstance(at, dict) else None
    c[t] += 1

print(f'{"type":>5}  {"名称":<26}{"行数":>7}  推进参数')
print('-' * 70)
white_n = nonwhite_n = 0
for t, n in sorted(c.items(), key=lambda x: (x[0] is None, x[0] or 0)):
    if t is None:
        print(f'{"-":>5}  {"(无 action_trigger)":<26}{n:>7}  否')
        nonwhite_n += n
        continue
    name = TYPE_NAMES.get(t, '?')
    flag = '是' if t in WHITE else '**否**'
    print(f'{t:>5}  {name:<26}{n:>7}  {flag}')
    if t in WHITE:
        white_n += n
    else:
        nonwhite_n += n

print()
print(f'  白名单（推进参数）: {white_n} 行')
print(f'  非白名单（不推进）: {nonwhite_n} 行')

has_param = 0
for r in rows:
    at = r.get('action_trigger')
    t = at.get('type') if isinstance(at, dict) else None
    if t in WHITE or t is None:
        continue
    p = r.get('parameter')
    if p not in (None, '', 'empty'):
        has_param += 1

print()
print('【关键】非白名单行中带 `parameter` 字段的:', has_param)
print()
print('【结论】')
if nonwhite_n > 0:
    pct = nonwhite_n / len(rows) * 100
    print(f'  按真源实现，会有 {nonwhite_n} 行（{pct:.1f}%）不再推进参数')
    print(f'  其中 {has_param} 行本身带 parameter')
    print()
    print('  ⚠️ 这是**行为改变**：我们现在对这些行也写参数')
    print('  ⇒ 需抽查这些行的参数推进是否真不该发生')
    print('  ⇒ 若我们的实现已被用户验收，贸然收紧会破坏已验收行为')
else:
    print('  全部在白名单内，无影响')
