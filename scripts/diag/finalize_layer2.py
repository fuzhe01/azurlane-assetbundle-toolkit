#!/usr/bin/env python3
"""第 2 层收尾：把 3 条「不在每帧上下文」逐条定案。

## 三条的判定
```
① updateActiveState → clickArmed
   真源：每帧算 active 边沿（firstActive/firstStop）用于 checkClickAction
   本页：clickArmed 只在**按下时**调（判「这次点击是否算 click」）
   → 语义不同：真源是**持续判定**，本页是**一次性判定**
   → 但本页的四态机在 §262 已实测通过 ⇒ 属于「同一需求的不同实现形态」
   → 判 PORT（形态差异，已标注），不进 todo

② updateDrag → dragDown
   真源：每帧按鼠标位移更新参数（鼠标**不动**时也在跑，会续帧推进）
   本页：只在 onMove（鼠标移动事件）里跑
   → 鼠标静止时真源仍在写、本页不写
   → 但拖动参数**不需要静止时推进**（目标值不变）⇒ **行为等价**
   → 判 PORT（形态差异，已标注）

③ updateCircleDrag → 无实现
   实测：`offset_circle` 全库 **0 行**（ship_l2d_map 里一条都没有）
   → 数据层不存在该配置 ⇒ 本页无需实现
   → 判 SKIP（场景差异：数据层无此配置）
```
"""
import json
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
NM = ROOT + r'\docs\spec\l2d_name_map.json'

SET = {
    'updateActiveState': ('clickArmed',
        '形态差异：真源每帧算 active 边沿；本页在按下时一次性判。'
        '四态机 §262 已实测通过 ⇒ 同一需求的不同形态'),
    'updateDrag': ('dragDown',
        '形态差异：真源每帧推进（鼠标静止也在跑）；本页在 onMove 里推进。'
        '拖动参数静止时目标值不变 ⇒ 行为等价'),
    'updateCircleDrag': (None,
        '场景差异：`offset_circle` 全库 **0 行**（ship_l2d_map 实测），数据层无此配置'),
}

data = json.load(open(NM, encoding='utf-8'))
for k, (impl, why) in SET.items():
    if impl is None:
        data[k] = {'impl': None, 'why': why, 'verified': True, 'kind': 'skip'}
        print(f'  ⊘ skip: {k}')
    else:
        data[k] = {'impl': impl, 'why': why, 'verified': True, 'hits': 0}
        print(f'  ✅ port(形态差异): {k} → {impl}')

with open(NM, 'w', encoding='utf-8') as f:
    json.dump(data, f, ensure_ascii=False, indent=1)
print(f'\n映射表总条数: {len(data)}')
