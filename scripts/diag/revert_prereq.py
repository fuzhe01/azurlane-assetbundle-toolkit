#!/usr/bin/env python3
"""接 revert_* 前的前提核查：重置目标值（startValue）在前端是否可用。

## 真源（`live2ddrag.lua:1354-1381`）
```lua
updateStateData:
  if 待机号变化 then
      if revertIdleIndex == true then           → setTargetValue(startValue)
      elseif revertIdleIndex 是表且含当前 idle  → setTargetValue(startValue)
  if revertActionIndex and 上次下标≠当前下标    → setTargetValue(startValue)
```

## 前提
| 前提 | 真源来源 | 前端状态 |
|---|---|---|
| `startValue` | `slot1.start_value or 0`（`:23`）| ❓ |
| `actionListIndex` | 连点拨动（`DRAG_CLICK_MANY`）| ❓ |
| 待机号变化检测 | `l2dIdleIndex != slot1.idleIndex` | ✅ 有 `_lastCurr` |

## 关键问题
`start_value` 在源表里**非零仅 4 条**（2501 条是 0），
且导出时 `0` 被瘦身省略 ⇒ 前端读 `undefined`。
**⇒ 「重置到 startValue」在 99.8% 的情况下 = 「重置到 0」。**

⇒ 这决定了实现方式：不需要读 `start_value` 字段，**默认重置到 0 即可**，
   只有那 4 条非零的需要特殊处理。
"""
import json
import sys

sys.stdout.reconfigure(encoding='utf-8')

d = json.load(open(r'D:\azurlane-assetbundle-toolkit\Output\gallery_v2\ship_l2d_map.json',
                   encoding='utf-8'))

print('=' * 88)
print('① 导出里 start_value 的分布')
print('=' * 88)
n = tot = 0
items = []
for mk, rs in d.items():
    for r in rs or []:
        if not isinstance(r, dict):
            continue
        tot += 1
        if 'start_value' in r:
            n += 1
            items.append((mk, r.get('draw'), r.get('param'), r['start_value'],
                          r.get('revert_idle_index'), r.get('revert_action_index')))
print(f'  含 start_value: {n} / {tot}')
for it in items[:8]:
    print(f'    {it[0]} draw={it[1]!r} param={it[2]!r} start={it[3]} '
          f'revert_idle={it[4]} revert_action={it[5]}')

print()
print('=' * 88)
print('② revert_idle_index / revert_action_index 在导出里的分布')
print('=' * 88)
for f in ('revert_idle_index', 'revert_action_index'):
    n2 = 0
    vals = {}
    for mk, rs in d.items():
        for r in rs or []:
            if isinstance(r, dict) and f in r:
                n2 += 1
                vals[str(r[f])] = vals.get(str(r[f]), 0) + 1
    print(f'  {f}: {n2} 条  取值 {vals}')

print()
print('=' * 88)
print('③ 同时有 revert_* 与 start_value 的（真正需要特殊处理的）')
print('=' * 88)
both = [it for it in items if it[4] not in (None, 0) or it[5] == 1]
print(f'  {len(both)} 条')
for it in both[:8]:
    print(f'    {it[0]} draw={it[1]!r} param={it[2]!r} start={it[3]} '
          f'revert_idle={it[4]} revert_action={it[5]}')

print()
print('=' * 88)
print('④ 结论')
print('=' * 88)
print('''  ⇒ `start_value` 绝大多数是 0（导出时被省略）
  ⇒ **「重置到 startValue」等价于「重置到 0」**（99.8% 的情况）
  ⇒ 实现时不需要读 start_value 字段，默认 0 即可；
     只有那几条非零的要用导出值。
''')
