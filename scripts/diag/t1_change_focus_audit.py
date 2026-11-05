#!/usr/bin/env python3
"""任务2：真源里 `change_focus` 的分布 —— 「上一个动作的参数影响下一个动作」机制。

## 真源（`live2ddrag.lua:157-164`）
```lua
if slot0.actionTrigger.change_focus == false then
    slot0.prepareTargetValue = slot20            -- 存起来，等动作播完才应用
    print(... "等待动作结束后的target赋值" ...)
else
    slot0:setTargetValue(slot20)                 -- 立即应用
    print(... "监听 数值变更为" ...)
end
```
消费端（`:814`）：
```lua
if slot0.prepareTargetValue and not slot0.l2dIsPlaying then
    slot0:setTargetValue(slot0.prepareTargetValue)
    slot0.prepareTargetValue = nil
end
```
**⇒ `change_focus==false` 时，参数值被「推迟到动作播完」——**
**   这就是「动作因上一个动作的输入参数不同而有差异」的真源机制。**

## 本脚本
统计全库 `change_focus` 分布 + 列出 ougen_8 的相关行。
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'

src = json.load(open(os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json'), encoding='utf-8'))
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
print('全库 change_focus 分布')
print('=' * 90)

from collections import Counter
cnt = Counter()
for r in rows:
    at = r.get('action_trigger')
    if isinstance(at, dict):
        cnt[str(at.get('change_focus'))] += 1
    else:
        cnt['<no action_trigger>'] += 1

for k, v in cnt.most_common():
    print(f'  change_focus={k:<8} {v:>6} 行')

print()
print('=' * 90)
print('ougen_8 里带 change_focus 的行')
print('=' * 90)

n = 0
for r in rows:
    if id2p.get(r.get('ship_skin_id')) != 'ougen_8':
        continue
    at = r.get('action_trigger')
    if isinstance(at, dict) and 'change_focus' in at:
        n += 1
        print(f"  draw={str(r.get('draw_able_name')):<14} "
              f"param={str(r.get('parameter')):<16} type={at.get('type')} "
              f"change_focus={at.get('change_focus')}")

print(f'\n  共 {n} 行')

print()
print('=' * 90)
print('ougen_8 全部 47 行的循环相关字段')
print('=' * 90)
FIELDS = ('change_focus', 'loop', 'remove_com_list', 'reset_index_action', 'focus', 'down')
for r in rows:
    if id2p.get(r.get('ship_skin_id')) != 'ougen_8':
        continue
    at = r.get('action_trigger')
    if not isinstance(at, dict):
        continue
    present = {k: at[k] for k in FIELDS if k in at}
    if present:
        print(f"  {str(r.get('draw_able_name')):<14} "
              f"{str(r.get('parameter')):<16} {json.dumps(present, ensure_ascii=False)}")
