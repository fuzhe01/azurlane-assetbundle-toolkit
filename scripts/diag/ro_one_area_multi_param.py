#!/usr/bin/env python3
"""#1 只读调查：真源「一个区 → 多个参数」的完整结构（我此前只取了第一条）。

## 我遗漏了什么
`ensureStateToggles` 里（据 `ship_l2d_map.json` 的 `circle` 条目）每个区只取**一个** `r.param`。
但真源 `ship_l2d.json` 里 `TouchDrag17` 有 **4 条**映射：
```
ShoseOff        mode=1
b1              ?
touch_drag17    ?   ← 名字像动作组
touch_drag30    ?
```
**⇒ 「点一下控两只鞋」很可能就在这里：同一次点击命中 `TouchDrag17`，
   真源会按顺序处理**多条**映射（其中某条写 `Param352` 或别的内部参数）。**

## 本脚本只读
把 `ougen_8` 的 `TouchDrag17` 那 4 条**逐字段**打全，看它们各自做什么。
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

rows = [r for r in src.values() if isinstance(r, dict)
        and id2p.get(r.get('ship_skin_id')) == 'ougen_8']

print('=' * 96)
print('ougen_8：TouchDrag15 / 16 / 17 / 18 的**全部**映射行')
print('=' * 96)

TARGETS = ('TouchDrag15', 'TouchDrag16', 'TouchDrag17', 'TouchDrag18')
for t in TARGETS:
    hit = [r for r in rows if str(r.get('draw_able_name')) == t]
    print(f'\n【{t}】共 {len(hit)} 条')
    for r in hit:
        at = r.get('action_trigger')
        print(f'  id={r.get("id")} parameter={r.get("parameter")!r} mode={r.get("mode")} '
              f'range={r.get("range")}')
        if isinstance(at, dict):
            print(f'     action_trigger={json.dumps(at, ensure_ascii=False)}')
        else:
            print(f'     action_trigger={at!r}')

print()
print('=' * 96)
print('全部 47 行按 draw 分组（完整字段）')
print('=' * 96)
from collections import defaultdict
by = defaultdict(list)
for r in rows:
    by[str(r.get('draw_able_name'))].append(r)

for d in sorted(by):
    vs = by[d]
    params = [str(x.get('parameter')) for x in vs]
    print(f'  {d!r:<16} {len(vs)} 条 → {params}')

print()
print('=' * 96)
print('【判读】')
print('=' * 96)
print('''  · 若 `TouchDrag17` 只有 1 条（ShoseOff）⇒ 「一区多参数」不适用于它
  · 若有多条且其中含 `b1` / `touch_drag17` 之类 ⇒ 那些就是**我漏掉的东西**
  · `parameter` 为 `empty` 的是**动作区**（`action_trigger.action` 才是内容）
  · `parameter` 为真名（如 `b1`）的是**参数区** —— 需要看它在 moc3 里是否存在
''')
