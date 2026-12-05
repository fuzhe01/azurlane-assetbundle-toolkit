"""补齐核心表里缺失的 8 行（update_parity_status.py 当时只改了 6 行）。

## 缺失原因
update_parity_status.py 用 `' | '.join(cols)` 重建行，但原行的备注里含 `|`
（如 `|target-cur|`），split 后列数不对（>7），`len(cols)>=7` 虽然成立，
但 `cols[-2]`/`cols[-1]` 取到的不是状态列与备注列 ⇒ 那 8 行被跳过。

## 本步做法
用**精确的整行替换**（不靠列索引），把 8 行补进核心表，
并确保新增备注里不含裸 `|`。
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

P = r'D:\azurlane-assetbundle-toolkit\docs\MECHANISM_PARITY.md'
s = io.open(P, encoding='utf-8').read()

# 目标：把 8 行插入「核心机制（已查证）」表的末尾（updateTrigger 之后）
NEW_ROWS = [
    ('L903-906', 'fixRelationParameter',
     '_relFix 的 relation 变体（relation 自带 range 优先）',
     '读真源 L903-906 + 读 `_relFix` 调用点',
     '⚠️',
     '真源：relation 自带 range/rangeAbs/dragDirect 优先，缺省回落机器配置。'
     '我们 `_relFix(v, r)` 只接受**机器行** `r`；relation 级覆盖是否有调用点未验证'),
    ('L365-368', 'getIgnoreReact',
     '`_ignoreReact`（L3347）+ 多处消费（L3248/3251/3256）',
     '语义特征法定位 + 读实现',
     '✅',
     '`ignore_react` 字段已从 map 读入并参与 react 门控'),
    ('L1468-1493', 'loadData',
     '`__l2PendingTargets` + `__l2DragLoadedCount` + `loadDragState`',
     '读实现',
     '⚠️',
     '读档存在；真源「只写一次 + 读回顺序」是否一致未逐例验证'),
    ('L205-214', 'onListenerTrigger',
     '`_clickCdApply`（L5891）+ `_clickCdUntil`（L5886）',
     '读实现 + 真源 L205-214 对照',
     '✅',
     'DRAG_CLICK 时 `click_cd` 名单含被点分区者自封 limitTime，语义一致'),
    ('L1442-1459', 'saveData',
     '`_saveDragTargets`（L12279）',
     '读实现 + 存档名格式对照 `live2dconst.lua`',
     '⚠️',
     '三项中两项齐（revert=-1 存 targetValue、type6 存 listIndex、relation.xy 存状态对象）；'
     '**缺 `getRelationSaveData` 要求的 `drag_x`/`drag_y` 两个键**（见下表 ❌ 行）'),
    ('L688-713', 'updateDrag',
     '`onMove` 拖动落 target（`dragDown.startX` / pins 体系）',
     '读实现',
     '⚠️',
     '拖动落 target 已实现；真源「Y 优先（原文 offsetX 后被 offsetY 覆盖）」这条'
     '优先级是否一致未验证'),
    ('L737-777', 'updateGyro',
     '`gyroTable`（L3981）+ `_gyroVals`（L3960）',
     '语义特征法定位',
     '✅',
     '`gyro_x/y/z` 字段已消费'),
    ('L778-802', 'updateReactValue',
     '`react_pos` 连续跟随（L8852-9461 区段）',
     '语义特征法定位',
     '⚠️',
     '`react_pos_x/y` 已消费；真源「`l2dIgnoreReact` 时 target 不变」这条分支是否一致未验证'),
]

# 找核心表末尾（updateTrigger 那行）之后插入
anchor = None
lines = s.split('\n')
for i, ln in enumerate(lines):
    if ln.startswith('| `L983-1268`') and 'updateTrigger' in ln:
        anchor = i
        break

if anchor is None:
    print('找不到 updateTrigger 行')
    sys.exit(1)

# 检查这 8 个是否已存在
existing = s
to_add = []
for r in NEW_ROWS:
    if ('`%s`' % r[1]) not in existing:
        to_add.append(r)

print('需补 %d 行' % len(to_add))

new_lines = []
for r in to_add:
    loc, name, impl, ev, st, note = r
    new_lines.append('| `%s` | `%s` | — | %s | %s | `%s` | %s |'
                     % (loc, name, impl, ev, st, note))

lines = lines[:anchor + 1] + new_lines + lines[anchor + 1:]
io.open(P, 'w', encoding='utf-8', newline='\n').write('\n'.join(lines))
print('已插入 %d 行' % len(new_lines))
