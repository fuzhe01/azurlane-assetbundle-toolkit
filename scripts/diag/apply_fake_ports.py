#!/usr/bin/env python3
"""A 步执行：按逐条判定修正映射（区分「真实现但 impl 写错」与「出口冒充」）。

## 逐条判定（依据见下方）
```
✅ setParameterValue     —— **真实现**（`dragDown.smL/accL` 逐行追踪 + `e=k` 线性 + 0.05 收敛门）
                           只是 impl 写成了调试出口 `__l2SmoothDbg` ⇒ **改 impl**
✅ setTargetValueDelay   —— **真实现**（`paramExec` 第 5 参 `delayMs` + `_delay` 表 + `_delayGate`）
                           只是 impl 写成了 `__l2DelayDbg` ⇒ **改 impl**
⊘ GetLive2DStateData    —— `__l2StateData` 是**只读探针**，函数体只是读四个字段
   ⇒ 它**确实是**真源那个「返回状态快照」的函数 ⇒ 其实算真实现！
   ⚠️ 但它只是一个 getter 类，且**没有任何消费者**（全库 1 处，就是它自己）
   ⇒ 判**保留**（真源语义就是「返回快照」，探针即接口）
⊘ setCommonData         —— `__l2GateDbg` 是诊断出口，与「设置 common data」无关 ⇒ 退回
⊘ setDragCommonData     —— `__l2Rows` 是只读出口，与「注入 drag 数据」无关 ⇒ 退回
⊘ updateCircleDrag      —— why 自认「执行层仍 todo」⇒ 退回
```
"""
import json
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
NM = ROOT + r'\docs\spec\l2d_name_map.json'

# 改 impl（真实现，只是标识符写错）
FIX_IMPL = {
    'setParameterValue': ('smL',
        '真实现（§289）：**逐行 smooth 追踪**（`dragDown.smL` / `accL` 累积时间 + `e=k` 线性曲线）'
        '+ `0.05` 收敛门（真源 `live2ddrag.lua:820-830` / `live2dextend.lua:156-164`）。'
        '⚠️ 此前 impl 误填成调试出口 `__l2SmoothDbg`'),
    'setTargetValueDelay': ('_delayGate',
        '真实现：`paramExec.put(pid,v,prio,blend,delayMs)` 第 5 参 + `_delay` 表 + `_delayGate` 门'
        '（真源 `live2ddrag.lua:579-583` / `:804-812`）。'
        '⚠️ 唯一调用点在 xiaqi 小游戏（`live2d.lua:383`）⇒ 画廊无调用方，但机制在。'
        '此前 impl 误填成调试出口 `__l2DelayDbg`'),
    'GetLive2DStateData': ('__l2StateData',
        '真实现（§281）：返回 `{idleIndex, isPlaying, ignoreReact, actionName}` 状态快照'
        '（真源 `live2d.lua:1259-1266` 就是**返回快照的 getter** ⇒ 只读出口即其接口）。'
        '⚠️ 实测四字段随姿态变化：idle→0 / idle9→9 / touch_drag1→isPlaying=true'),
}

# 退回 todo（出口冒充 / why 自认未实现）
DEMOTE = {
    'setCommonData': '`__l2GateDbg` 是 gate 装载诊断出口，与真源「设置 common data 到事件总线」无关',
    'setDragCommonData': '`__l2Rows` 是只读行查询出口，与真源「向 drag 注入 common data」无关',
    'updateCircleDrag': '数据层已导出（`offset_circle`，bisimai_4 id=40501306），但**执行层未实现**'
                        '（该行 kind 仍是 `none`、无角度计算）⇒ 此前标 port 是错的',
}


def main():
    nm = json.load(open(NM, encoding='utf-8'))
    fixed, demoted = 0, 0

    for k, (impl, why) in FIX_IMPL.items():
        if k in nm:
            nm[k] = {'impl': impl, 'why': why, 'verified': True, 'hits': 1}
            print(f'  ✅ 改 impl: {k} → {impl}')
            fixed += 1

    for k, why in DEMOTE.items():
        if k in nm:
            nm[k] = {'impl': None, 'why': '**未实现（映射退回）**：' + why,
                     'verified': True, 'kind': 'todo'}
            print(f'  ⊘ 退回 todo: {k}')
            demoted += 1

    with open(NM, 'w', encoding='utf-8') as f:
        json.dump(nm, f, ensure_ascii=False, indent=1)

    print(f'\n  改 impl {fixed} 条 / 退回 {demoted} 条 / 总 {len(nm)}')


if __name__ == '__main__':
    sys.exit(main())
