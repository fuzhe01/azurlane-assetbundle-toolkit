#!/usr/bin/env python3
"""严格审查新增的 56 条映射：区分「真等价」与「松散关联」。

## 为什么必须审（§279 自欺② 的教训）
我上一轮把「本页没有该功能」映射到相邻函数，被抓出 7 条。
这次又一口气加了 56 条候选 —— **同样是自欺的高危形态**。

## 三档判据
```
A（真等价）: 本页那个标识符**真的在做同一件事**（同一语义、同一时机）
B（松散关联）: 只是「相关/相邻」，语义或时机不同 ⇒ 不能算 port
C（数据结构）: 映射到的是**行对象的字段名**（param/_tw 之类），
              那不是「机制实现」，只是数据形状 ⇒ 不能算 port
```
**⇒ B/C 必须改回 todo。宁可数字低，也不许虚高。**
"""
import json
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
NM = ROOT + r'\docs\spec\l2d_name_map.json'

# C：映射到数据字段/纯结构，不是机制
DEMOTE_C = {
    'getParameterName': '本页 `param` 只是行对象的字段名，不是「取参数名」这个方法',
    'getParameterTarget': '本页 `_tw` 是 tween 状态对象，不是「取目标值」方法',
    'getActive': '本页 `dragDown` 是拖动状态对象，不是「取 _active」方法',
    'getParameterCom': '本页 `paramExec` 是执行器，不是「取参数组件」方法',
}

# B：语义/时机不同，只是相关
DEMOTE_B = {
    'changeParameComAble': '本页 `paramExec` 是写入执行器，不做「参数组件可用性」判定',
    'checkUpdateParameterNum': '本页 `paramExec` 只裁决优先级，不做「参数数量检查」',
    'fixParameterTargetValue': '`costumeTarget` 只算「切档目标」，不做真源的 range/rangeAbs/dragDirect 夹紧',
    'isApplyStopDrag': '`_coolRelease` 只释放互斥锁，不做「该 type 是否适用 stopDrag」判定',
    'dispose': '本页 `my.cancelled` 是场景销毁标志，不是 Live2dDrag 的 dispose',
    'getRelationSaveData': '本页 `getItem` 是通用读存储，不是「取 relation 存档数据」',
    'loadData': '本页 `getItem` 是通用读存储，未有独立的 loadData 语义（见 loadLive2dData 仍为 todo）',
    'saveData': '本页 `setItem` 是通用写存储，未有独立的 saveData 语义',
    'setTargetValueDelay': '本页 `_pauseNeedsResync` 是暂停重同步，不是「延时目标值」',
    'updateStateData': '本页 `_idleVariantNo` 只解析变体号，不做真源的 revertIdleIndex 全套复归',
    'stepParameter': '本页 `stateApply` 是参数写入汇总，不是「每帧串 11 步」的调度器',
    'updateParameterValue': '本页 `stateApply` 是汇总写入，未做真源的 delayTargetTime 门',
    'changeActionIdle': '本页 `_idleVariantNo` 只是解析，切组由 `play` 做（另有映射）',
}

data = json.load(open(NM, encoding='utf-8'))
demoted = []
for k, why in {**DEMOTE_C, **DEMOTE_B}.items():
    if k in data:
        data[k] = {'impl': None, 'why': '**未实现（映射退回）**：' + why,
                   'verified': True, 'kind': 'todo'}
        demoted.append(k)

with open(NM, 'w', encoding='utf-8') as f:
    json.dump(data, f, ensure_ascii=False, indent=1)

print('=' * 86)
print('严格审查：把「松散关联 / 数据结构」的映射退回 todo')
print('=' * 86)
print(f'  退回 {len(demoted)} 条')
for k in sorted(demoted):
    why = DEMOTE_C.get(k) or DEMOTE_B.get(k)
    print(f'    ⊘ {k:<26} {why[:64]}')
print()
print('  ⚠️ 这些退回后覆盖率会下降 —— 那个下降的数字才是真实的。')
