#!/usr/bin/env python3
"""深查：非白名单的 523 行，参数推进到底该不该发生？

## 为什么不能直接按 type 收紧
`_parameterUpdateFlag` 是 `Live2dDrag` 对象**内部**的字段（一个 drag 区 = 一个对象）。
而 `action_trigger` 为空的行，可能**根本没有 Live2dDrag 对象** ⇒ 也就无所谓推进参数。

⇒ 必须先分清：
  · 该行**有没有被实例化成 Live2dDrag**（`getDragEnable` 通过 + 有 drawAbleName）
  · 若有对象，它的 type 是什么
  · 若没有对象，参数推进由谁做（可能是 `smooth`/`revert` 的另一条路径）

## 判据（按 live2d.lua:496-527 的实例化条件）
```lua
for slot5, slot6 in ipairs(shipL2dId) do
    if pg.ship_l2d[slot6] and getDragEnable(row) then
        slot9 = Live2dDrag.New(row, ...)      ← 实例化
        ...
        if drawAbleName ~= "" then
            table.insert(dragParts, drawAbleName)   ← 注册为判定区
        end
    end
end
```
⇒ **判定区注册的条件是 `drawAbleName ~= ""`**，而 Live2dDrag 对象**只要该行存在就创建**。

⇒ 所以「无 action_trigger」的行**也有 Live2dDrag 对象**，其 `updateParameterUpdateFlag`
   会走 `else` 分支 ⇒ `_parameterUpdateFlag = false` ⇒ **不推进参数**。

## 但还有个关键点
`updateParameterValue` 的第 ③ 条是 `if _parameterUpdateFlag and value ~= target`。
若 flag=false ⇒ 永不推进 ⇒ 那些行的 `smooth`/`revert` **全部失效**。

这看起来不合理（配置了 smooth 却不生效）。所以要查：
这些行的 `smooth` / `revert` / `parameter` 是否有值 —— 有值说明游戏期望它们生效。

用法:
  py -3 scripts/diag/d_param_flag_deep.py
"""
import json
import sys
import collections

sys.stdout.reconfigure(encoding='utf-8')

WHITE = {2, 5, 7, 8, 10, 13, 14, 15}

with open(r'D:\azurlane-assetbundle-toolkit\inputs\azdata\ship_l2d.json',
          encoding='utf-8') as f:
    d = json.load(f)
rows = [v for v in d.values() if isinstance(v, dict)]

print('=' * 88)
print('D 阶段深查：非白名单行的配置情况')
print('=' * 88)

groups = collections.defaultdict(list)
for r in rows:
    at = r.get('action_trigger')
    t = at.get('type') if isinstance(at, dict) else None
    if t in WHITE:
        continue
    groups[t].append(r)

print(f'\n{"type":>5} {"行数":>6} {"有draw":>7} {"有param":>7} {"有smooth":>9} {"有revert":>9}')
print('-' * 62)
for t in sorted(groups, key=lambda x: (x is None, x or 0)):
    rs = groups[t]
    n_draw = sum(1 for r in rs if (r.get('draw_able_name') or '').strip())
    n_param = sum(1 for r in rs
                  if r.get('parameter') not in (None, '', 'empty'))
    n_smooth = sum(1 for r in rs if r.get('smooth') not in (None, '', 0))
    n_revert = sum(1 for r in rs if r.get('revert') not in (None, '', 0))
    label = f'type={t}' if t is not None else '(无 at)'
    print(f'{label:>10} {len(rs):>6} {n_draw:>7} {n_param:>7} {n_smooth:>9} {n_revert:>9}')

print('\n' + '=' * 88)
print('【关键判断】')
print('  若「无 action_trigger」的 358 行里，有 draw_able_name + parameter + smooth 的，')
print('  说明它们**会被实例化成 Live2dDrag 且配置了平滑**，但按真源 flag=false 不推进。')
print('  ⇒ 这在游戏里等于「配了但不用」。')
print()

none_rows = groups.get(None, [])
both = [r for r in none_rows
        if (r.get('draw_able_name') or '').strip()
        and r.get('parameter') not in (None, '', 'empty')
        and r.get('smooth') not in (None, '', 0)]
print(f'  「无 action_trigger」共 {len(none_rows)} 行')
print(f'    有 draw+param+smooth 的: {len(both)}')
if both:
    print(f'    样例:')
    for r in both[:5]:
        print(f'      id={r.get("id")} draw={r.get("draw_able_name")!r} '
              f'param={r.get("parameter")!r} smooth={r.get("smooth")} '
              f'revert={r.get("revert")}')

# 另一个角度：这些行的 mode
print()
modes = collections.Counter(r.get('mode') for r in none_rows)
print(f'  「无 action_trigger」的 mode 分布: {dict(modes)}')

print('\n' + '=' * 88)
print('【结论】')
print('  ⇒ 如果 both 数量大，说明「按 type 收紧」会破坏大量已配置的平滑参数。')
print('  ⇒ 如果 both 少，说明这些行本来就不打算写参数，收紧是安全的。')
