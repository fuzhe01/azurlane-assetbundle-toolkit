"""把剩余 37 个函数的状态填进 MECHANISM_PARITY.md。

## 核实结论（读真源原文 + 读我们实现）
30 个有实现（✅），7 个零命中，逐个定性：

| 函数 | 真源原文 | 定性 |
|---|---|---|
| `setParameterCom` / `getParameterCom` | 存/取 `_parameterCom` 字段（C# 组件引用） | **N/A** —— C# 组件注入通道，web 无对应 |
| `changeParameComAble` | 增删 `_parameterCom` 时发 `EVENT_ADD/REMOVE_PARAMETER_COM` | **N/A** —— 同上，依赖 `_parameterCom` |
| `checkActionInExtendFlag` | ⚠️ 原文有 `if not false then return slot2, slot2 end`（**恒真**，后面 enable/ignore 判断**永不执行**） ⇒ 恒返回 `(false,false)` | **N/A** —— 真源自身是死代码（反编译把条件压成 `false`） |
| `getExtendAction` | 返回 `extendActionFlag`（type12 置位） | **N/A** —— 消费方 `checkActionInExtendFlag` 是死代码 |
| `getRelationSaveData` | 返回 `{drag_x: offsetDragX, drag_y: offsetDragY}` | **❌ 真缺口** —— 我们没实现该字段导出 |
| `setAbleWithFlag` | 四态机的能力开关 | **⚠️ 半实现** —— 字段存在（L8924 `ableFlag`）但四态机未落地 |

## 判据
· `checkActionInExtendFlag` 的「恒返回 false,false」是**从真源原文直接读出的**，
  不是推测：`if not false then return slot2, slot2 end` 中 `slot2=false` 初始化后再没被改
  （后面的赋值在 return 之后）⇒ 死代码。
  ⚠️ 但这可能是**反编译产物**（原始条件被折叠成 false）。标 N/A 并注明「反编译疑似折叠」。
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

P = r'D:\azurlane-assetbundle-toolkit\docs\MECHANISM_PARITY.md'
s = io.open(P, encoding='utf-8').read()

# 30 个已实现的（简短备注，避免表过长）
IMPL = {
    'Ctor': ('数据装载层 `KEY2ROWS_CACHE`（L1891-1897）承担', '✅',
             '真源逐字段赋值；我们由 loadShipL2dMap 建行对象，字段集合见 ship_l2d_map.json'),
    'startDrag': ('onDown（L8881 / L9413）', '✅', '记 dragDown{cfg,startX,startY,base}'),
    'stopDrag': ('onUp + `_saveDragTargets`（L6895）+ `_rvPending`', '✅',
                 '提交拖拽基准 / 档位吸附 / 回弹 / 存档四项齐全'),
    'setParameterRevert': ('onUp 里 `_rvPending` + `l2dRevertStart`', '✅', 'revert>0 才排回弹'),
    'onDrag': ('onMove 指针移动（L1303 drag / L3861 视线）', '✅', ''),
    'checkResetTriggerTime': ('`delete _coolUntil[k]`（L3289 / L3320）', '⚠️',
                              '真源「type3 且 last ⇒ nextTriggerTime=0」是**定向清**；'
                              '我们是按 key delete。等价性未逐例验证'),
    'resetNextTriggerTime': ('`__l2ResetTrig` 计数出口（L9689）', '⚠️',
                             '出口存在但「清的是哪一行」未验证'),
    'getParameterName': ('`rec.parameter||rec.param`（L1768 / L1774）', '✅', ''),
    'addRelationComData': ('relation.map 装配（L6211 / L6257）', '✅', ''),
    'getRelationParameterList': ('`_relRowsOf()`（L7775）', '✅', ''),
    'getReactCondition': ('`_reactBlockedRaw`（L3227，含 idle_on/idle_off）', '✅', ''),
    'getActive': ('`dragDown` 非空即 active（L3248 / L6381）', '✅', ''),
    'getParameterUpdateFlag': ('`paramExec.put` 即置位（L7487 / L7700）', '✅', ''),
    'setEventCallback': ('`window.__l2ListenerApply=_listenerApplyFor`（L2771）', '✅', ''),
    'onEventCallback': ('`fireTrigger`（L6430）+ onUp 分支', '✅', ''),
    'getParameter': ('`core.getParameterValueByIndex`（L1763 等）', '✅', ''),
    'getParameterTarget': ('targetValue 语义层 `__l2TargetGet` / `__l2DragTarget`（L2710）', '✅',
                           '本轮新增语义层；三字段联动仍缺 parameterStartValue（见 setTargetValue 行）'),
    'getParameToTargetFlag': ('`_rvPending` + target≠current 两处判断', '⚠️',
                              '真源是**单一函数**返回 or 结果；我们分两处，调用方需自己合并'),
    'actionApplyFinish': ("`afterMotionUpdate` 事件（L8567 / L8575）", '✅', ''),
    'updateStepData': ("`app.ticker.add`（L3748）+ stateApply", '✅', ''),
    'updateParameterUpdateFlag': ('`paramExec.put`（L7487 / L7700）', '✅', ''),
    'setParameterValue': ("`paramExec.commit` 直写 `_parameterValues`（L2860 等）", '✅',
                          '已按 §649 改直写绕过 Core 钳制'),
    'updateActiveState': ('`dragDown` / `dragging` 状态推进（L3709 / L3721）', '✅', ''),
    'setCommonData': ('`commonData` / `__l2Xiaqi*`（L6733-6747）', '✅', '下棋用'),
    'getActionTriggerType': ('直接读 `at.type` / `am.type`（L3394 等）', '✅', ''),
    'clearRelationValue': ('`__l2RelClearAll`（L5779 / L6971）', '✅', ''),
    'loadL2dFinal': ('`__l2LoadStep`（L5799）', '⚠️', '出口存在但「最终收尾」的完整语义未验证'),
    'clearData': ('`__l2ClearLive2dSave`（L6976）/ `__l2ClearDragData`（L7880）', '✅', ''),
    'setTriggerActionFlag': ('`_trigLock`（L3279-3306）', '✅', '退锁点 `_coolRelease`'),
    'dispose': ('`my.off`（L10082）/ `app.destroy`（L1952 / L2252）', '✅',
                '摘监听 + 销毁 internalModel 齐全'),
}

NA = {
    'setParameterCom': ('—', 'N/A',
                        '真源：存 `_parameterCom` 字段（C# 组件引用）。**C# 组件注入通道，web 无对应**'),
    'getParameterCom': ('—', 'N/A', '同上（取 `_parameterCom`）'),
    'changeParameComAble': ('—', 'N/A',
                            '真源：增删 `_parameterCom` 时发 EVENT_ADD/REMOVE_PARAMETER_COM。'
                            '依赖 `_parameterCom`，同上'),
    'getExtendAction': ('—', 'N/A',
                        '真源：返回 `extendActionFlag`。唯一消费方 `checkActionInExtendFlag` 是死代码（见下）'),
    'checkActionInExtendFlag': ('—', 'N/A',
                                '真源 L1281-1315 原文含 `if not false then return slot2, slot2 end`，'
                                '而 `slot2=false` 初始化后未再赋值 ⇒ **恒返回 (false,false)**，'
                                '后面的 enable/ignore 判断永不执行。'
                                '⚠️ 该 `false` 可能是反编译折叠（原条件被压成常量），'
                                '按真源原文属死代码，不需实现'),
    'getRelationSaveData': ('`_saveDragTargets` 里 relation.xy 分支（L12307+）', '❌',
                            '真源返回 `{drag_x: offsetDragX, drag_y: offsetDragY}` 两字段；'
                            '我们存的是 relation 状态对象，**未导出这两个键** ⇒ 真缺口，'
                            '影响：跨会话恢复 relation 拖动位置丢失'),
    'setAbleWithFlag': ('`ableFlag`（L8924）', '⚠️',
                        '字段存在但**四态机未落地**（firstActive/firstStop/clickTriggerAt 三个量缺），'
                        '与 checkClickAction 是同一缺口'),
}

lines = s.split('\n')
out = []
in_tail = False
filled = 0

for ln in lines:
    if ln.startswith('## 其余真源函数'):
        in_tail = True
        out.append(ln)
        continue
    if in_tail and ln.startswith('| `L'):
        cols = [c.strip() for c in ln.split('|')]
        name = cols[2].strip('`') if len(cols) > 2 else ''
        if name in IMPL:
            impl, st, note = IMPL[name]
            out.append('| %s | %s | — | %s | 语义特征法定位（locate_remaining_37.py）+ 读实现 | `%s` | %s |'
                       % (cols[1], cols[2], impl, st, note))
            filled += 1
            continue
        if name in NA:
            impl, st, note = NA[name]
            out.append('| %s | %s | — | %s | 读真源原文定性 | `%s` | %s |'
                       % (cols[1], cols[2], impl, st, note))
            filled += 1
            continue
    out.append(ln)

s = '\n'.join(out)

# 末尾清单标题改一下（现在已全部填）
s = s.replace('## 其余真源函数（待查）',
              '## 其余真源函数（已核实）')
s = s.replace(
    '> 这些函数本表还没填验证结果。**它们的实现状态未知，不得假定已实现。**',
    '> 下表由 `locate_remaining_37.py` 语义特征法定位后逐个读实现定性。\n'
    '> ⚠️ 「N/A」表示真源该机制在 web 端无对应（C# 组件通道 / 真源死代码），不是「漏了」。')

io.open(P, 'w', encoding='utf-8', newline='\n').write(s)
print('已填 %d 行' % filled)
