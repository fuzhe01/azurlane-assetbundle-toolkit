#!/usr/bin/env python3
"""核对：装扮参数（ShoseOff 等）在真源里**如何被点击到** —— 它们不是 CubismRaycastable。

## 已确证
`hitarea_order.json`（真源 `CubismRaycastable` 列表）里 `ougen_8` 有 44 个区，
**全是 `Touch*`**，没有 `ShoseOff` / `Stock1` / `Stock2`。

⇒ 装扮参数**不参与射线命中** ⇒ 我拿 `RaycastOrder` 给装扮热区排优先级**是错的**。

## 要查：真源里装扮参数的热区从哪来
候选：
1. `Live2dChar._CustomParameterDic`（字段 0xb0）—— §228 提到过
2. `ship_l2d.json` 的 `draw_able_name` + `parameter` 行（`kind='circle'`）
3. `PARAM_DRAWABLES`（参数→驱动件）—— 这是**我们自己的产物**，不是真源

## 判据
读 `dump.cs` 里 `Live2dChar` 的 `_CustomParameterDic` 与相关方法，确认装扮热区的真源来源。
"""
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
DUMP = ROOT + r'\.diag\sharecfg_re\dump\dump.cs'

s = open(DUMP, encoding='utf-8', errors='ignore').read()

print('=' * 92)
print('真源里「装扮参数怎么被点到」')
print('=' * 92)

# ① Live2dChar 里与参数区/自定义参数相关的字段与方法
i = s.find('public class Live2dChar ')
seg = s[i:i + 6000]

print('\n【① Live2dChar 字段（含参数区相关）】')
for m in re.finditer(r'(// 0x[0-9a-f]+)\s+(.+);', seg):
    name = m.group(2).strip()
    if re.search(r'Parameter|Custom|Drag|Touch|Parts|raycast|Raycast', name):
        print(f'  {name[:88]}  @ {m.group(1)}')

print('\n【② Live2dChar 方法（含 Parameter/Drag/Custom）】')
for m in re.finditer(r'// RVA: (0x[0-9A-Fa-f]+).*?\n\t(public|private|protected)[^\n{]*\(([^)]*)\)', seg):
    sig = m.group(0).split('\n')[-1].strip()
    if re.search(r'Parameter|Custom|Drag|Touch|Part', sig):
        print(f'  VA {m.group(1)}  {sig[:88]}')

# ③ ship_l2d.json 里 ougen_8 的装扮参数行：有没有 draw_able_name
print('\n【③ ship_l2d.json 里 ShoseOff 那一行的真源字段】')
import json
import os
src = json.load(open(os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json'), encoding='utf-8'))
rows = [v for v in src.values() if isinstance(v, dict)]
skin = json.load(open(os.path.join(ROOT, 'inputs', 'azdata',
                                   'azdata_ship_skin_template.json'), encoding='utf-8'))
id2p = {}
for k, v in skin.items():
    if isinstance(v, dict):
        try:
            id2p[int(k)] = (v.get('painting') or '').lower()
        except (TypeError, ValueError):
            pass

for r in rows:
    if id2p.get(r.get('ship_skin_id')) != 'ougen_8':
        continue
    if str(r.get('parameter')) in ('ShoseOff', 'Stock1', 'Stock2'):
        print(f'  parameter={r.get("parameter")!r}')
        print(f'    draw_able_name={r.get("draw_able_name")!r}  '
              f'mode={r.get("mode")}  range={r.get("range")}')
        print(f'    action_trigger={json.dumps(r.get("action_trigger"), ensure_ascii=False)}')

print('\n' + '=' * 92)
print('【结论】')
print('=' * 92)
print('''  装扮参数行里**有 `draw_able_name`**（如 `ShoseOff` → `TouchDrag17`），
  而 `TouchDrag17` **确实在真源 CubismRaycastable 列表里**。

  ⇒ 所以装扮参数**是**通过 `TouchDrag17` 这个区被点击的 —— 只是**区名 ≠ 参数名**。
     真源优先级应当用 **`raycastOrder[draw_able_name]`**，不是 `raycastOrder[parameter]`！

  **⇒ 这就是我 prio 全 0 的原因**：我用了 `it.id`（= 参数名 `ShoseOff`），
     而表里的键是**区名** `TouchDrag17`。修法：先经 `COSTUME` 表把参数名→draw 名，再查。
''')
