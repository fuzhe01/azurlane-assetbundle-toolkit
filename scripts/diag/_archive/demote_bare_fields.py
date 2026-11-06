#!/usr/bin/env python3
"""把第 1 层复核确认的「裸字段」映射退回 todo（它们是数据形状，不是机制）。

## 退回依据（每条都能复现）
```
ResetL2dData / resetL2dData → _rvPending
    真源：清空 drag 数据 + 恢复初值（一个过程）
    本页：`_rvPending` 只是「待执行的 revert 组名」这个**变量**，
          它的处理逻辑在别处（revert_idle_index 段）⇒ 映射到变量 ≠ 实现函数

SetVisible → visible
    真源：`model.visible = b`（设置器方法）
    本页：`visible` 是所有 PIXI 对象都有的**字段**，不是本页实现
          ⇒ 无「SetVisible」这个机制（只是恰好能写同名字段）

checkActionExist → definitions
    真源：`return 该模型是否有这条动作组`（布尔查询）
    本页：`definitions` 是 vendor 的**数据对象**，
          「查某组存不存在」的调用散在 play/pickAction 里，未封装
          ⇒ 属「散落调用」而非「实现了该函数」

getParameToTargetFlag → _com
    真源：返回布尔（参数是否要走向目标）
    本页：`_com` 是 STOGS 条目上的**子对象**，不是函数

startDrag → dragDown
    真源：`startDrag(ev)` 建立拖动状态并置 _active
    本页：`dragDown` 是**状态对象**，它的建立写在 onDown 内联
          ⇒ 应映射到 onDown（或标注「内联实现」），不是 dragDown

stopDrag → dragging
    真源：`stopDrag` 做收尾（回弹、saveData、checkResetTriggerTime）
    本页：`dragging` 是**布尔状态**
          ⇒ 同样应映射到 onUp
```
"""
import json
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
NM = ROOT + r'\docs\spec\l2d_name_map.json'

DEMOTE = {
    'ResetL2dData': '_rvPending 是「待执行 revert 组名」变量，不是清空数据的实现（逻辑在 revert_idle_index 段）',
    'resetL2dData': '_rvPending 同上',
    'SetVisible': '`visible` 是所有 PIXI 对象的字段，本页没有 SetVisible 这个机制（只是能写同名字段）',
    'checkActionExist': '`definitions` 是 vendor 数据对象；「查组是否存在」的调用散在 play/pickAction，未封装',
    'getParameToTargetFlag': '`_com` 是 STOGS 条目上的子对象，不是布尔查询函数',
    'startDrag': '`dragDown` 是状态对象；其建立内联在 onDown ⇒ 应映射 onDown 或标「内联」',
    'stopDrag': '`dragging` 是布尔状态；收尾内联在 onUp ⇒ 应映射 onUp 或标「内联」',
}

# 这 2 个改成指向正确的事件入口（内联实现，可算 port）
RETARGET = {
    'startDrag': ('onDown', '内联实现：onDown 里建 dragDown 并置 active（真源同名机制）'),
    'stopDrag': ('onUp', '内联实现：onUp 里清状态、回弹、释放互斥锁（真源同名机制）'),
}

data = json.load(open(NM, encoding='utf-8'))
for k, why in DEMOTE.items():
    if k in data and k not in RETARGET:
        data[k] = {'impl': None, 'why': '**未实现（映射退回）**：' + why,
                   'verified': True, 'kind': 'todo'}
        print(f'  ⊘ 退回 todo: {k}')

for k, (impl, why) in RETARGET.items():
    data[k] = {'impl': impl, 'why': why, 'verified': True, 'hits': 0}
    print(f'  ✅ 改指向: {k} → {impl}（内联实现）')

with open(NM, 'w', encoding='utf-8') as f:
    json.dump(data, f, ensure_ascii=False, indent=1)
print(f'\n映射表总条数: {len(data)}')
