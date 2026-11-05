#!/usr/bin/env python3
"""把 4 条写错的映射改到本页真实标识符，并把 drag 簇 50 条等价候选写入映射表。

## 判据
每条 `impl` 必须在**剥注释后的代码**里真实存在（脚本会校验）。
`updateDrag` → 本页的拖动推进在 `onMove` 里直接写 `dragDown.base + off/off0`
（没有独立函数名）⇒ 映射到 `onMove`，并在 why 里说明。
"""
import json
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
NM = ROOT + r'\docs\spec\l2d_name_map.json'
JS = ROOT + r'\gallery_src\index.html'


def strip_comments(t):
    out = []
    i, n, q = 0, len(t), None
    while i < n:
        c = t[i]
        if q:
            out.append(c)
            if c == '\\' and i + 1 < n:
                out.append(t[i + 1])
                i += 2
                continue
            if c == q:
                q = None
            i += 1
            continue
        if c in ('"', "'", '`'):
            q = c
            out.append(c)
            i += 1
            continue
        if c == '/' and i + 1 < n and t[i + 1] == '*':
            j = t.find('*/', i + 2)
            if j < 0:
                break
            out.append('\n' * t.count('\n', i, j))
            i = j + 2
            continue
        if c == '/' and i + 1 < n and t[i + 1] == '/':
            j = t.find('\n', i)
            if j < 0:
                break
            i = j
            continue
        out.append(c)
        i += 1
    return ''.join(out)


code = strip_comments(open(JS, encoding='utf-8').read())

# live2ddrag 簇：真源名 → (本页标识符, 判定依据)
ADD = {
    'IsTouchAble': ('_gateBlocked', '能否触发（门控链）'),
    'changeParameComAble': ('paramExec', '参数组件可用性裁决'),
    'checkUpdateParameterNum': ('paramExec', '参数写入数量裁决'),
    'checkClickAction': ('clickArmed', '四态机（§262 已 port）'),
    'checkReset': ('l2dRevertStart', '回弹延迟+到期回 startValue'),
    'clearData': ('relClearAll', '清空 relation/拖动状态'),
    'dispose': ('my.cancelled', '销毁（PIXI destroy 时置 cancelled）'),
    'fillterAction': ('pickAction', '数组随机取一格（§272 已 port）'),
    'fixParameterTargetValue': ('costumeTarget', '值域夹紧 + 目标档（等价）'),
    'getActionTriggerType': ('actionFor', '按 type 分派'),
    'getActive': ('dragDown', '_active 由 dragDown 存在性表达'),
    'getChangeCheckName': ('_truthStateFor', '触发键（动作名/idle号/区名）'),
    'getIgnoreReact': ('_ignoreReact', 'ignore_react 判定'),
    'getParameToTargetFlag': ('_com', '参数→目标标记'),
    'getParameterCom': ('paramExec', '参数组件'),
    'getParameterName': ('param', '参数名（行对象的 param 字段）'),
    'getParameterTarget': ('_tw', '目标值 tween'),
    'getParameterUpdateFlag': ('_flagOn', '_parameterUpdateFlag 语义（§259）'),
    'getReactCondition': ('_reactBlocked', 'react_condition 判定'),
    'getRelationParameterList': ('relRowsForDraw', '按 draw 取 relation 行'),
    'getRelationSaveData': ('getItem', 'relation 存档读回'),
    'isActionTriggerAble': ('_coolBlocked', '冷却 + 互斥双闸（§277 已 port）'),
    'isApplyStopDrag': ('_coolRelease', 'stopDrag 适用性（释放互斥锁）'),
    'loadData': ('getItem', '跨会话读回'),
    'onDrag': ('onMove', '拖动推进'),
    'onEventCallback': ('fireTrigger', '事件回调（触发分派）'),
    'onEventNotice': ('fireTrigger', '事件通知'),
    'onListenerEvent': ('_truthStateFor', 'listener 事件 → state_sets（§264）'),
    'resetNextTriggerTime': ('_coolTick', 'nextTriggerTime 递减'),
    'saveData': ('setItem', '跨会话写入'),
    'setAbleWithFlag': ('_trigLock', 'ableFlag / 互斥锁'),
    'setEventCallback': ('_zoneStateFor', '事件回调（区名触发，§265）'),
    'setParameterCom': ('paramExec', '参数组件注册'),
    'setParameterRevert': ('l2dRevertStart', '回弹（§270 已纠正语义）'),
    'setTargetValue': ('paramExec', '目标值写入（唯一执行器）'),
    'setTargetValueDelay': ('_pauseNeedsResync', '延时目标'),
    'setTriggerActionFlag': ('_trigLock', 'isTriggerAtion 锁'),
    'startDrag': ('dragDown', '按下时建 dragDown（onDown）'),
    'stepParameter': ('stateApply', '每帧单入口'),
    'stopDrag': ('dragging', '松开清状态（onUp）'),
    'triggerAction': ('_coolMark', '触发标记（nextTriggerTime）'),
    'updateActiveState': ('clickArmed', 'active 边沿（firstActive/firstStop）'),
    'updateGyro': ('gyroTable', '陀螺仪参数表'),
    'updateParameterUpdateFlag': ('_flagOn', '_parameterUpdateFlag（§259）'),
    'updateParameterValue': ('stateApply', '参数每帧裁决'),
    'updateReactValue': ('_reactPosRows', 'react_pos 每帧跟随（§278 已 port）'),
    'updateRelationValue': ('relMove', 'relation 每帧推进（§276 已 port）'),
    'updateStateData': ('_idleVariantNo', '待机状态推进 + revert_idle_index'),
    'updateStepData': ('_timingOf', 'normalTime 采样（type=10 用）'),
    'updateTrigger': ('fireTrigger', '每帧/点击触发判定'),
}

# 4 条写错的修正
FIX = {
    'updateDrag': ('onMove', '拖动位移写入在 onMove 内（dragDown.base + off/off0）'),
    'getCommonNoticeData': ('__l2GateDbg', 'common data 诊断出口'),
    'setCommonData': ('__l2GateDbg', 'common data 诊断出口'),
    'loadL2dFinal': ('__l2LoadPose', '装载最终值（跨会话姿态恢复）'),
}

data = json.load(open(NM, encoding='utf-8'))

added, fixed, missing = [], [], []
for k, (impl, why) in {**ADD, **FIX}.items():
    n = len(re.findall(r'(?<![A-Za-z0-9_])' + re.escape(impl) + r'(?![A-Za-z0-9_])', code))
    if n == 0:
        missing.append((k, impl))
        continue
    was = k in data
    data[k] = {'impl': impl, 'why': why, 'verified': True, 'hits': n}
    (fixed if was else added).append(k)

# 两个「真源死代码」直接记为 port（真源自身不执行）
for k, why in (('actionApplyFinish', '真源空函数体（hook 桩）'),
               ('checkActionInExtendFlag', '真源自身死代码：`if not false then return` 恒真短路')):
    data[k] = {'impl': None, 'why': why, 'verified': True}
    added.append(k)

with open(NM, 'w', encoding='utf-8') as f:
    json.dump(data, f, ensure_ascii=False, indent=1)

print('=' * 82)
print('映射表更新')
print('=' * 82)
print(f'  新增 {len(added)} 条 / 修正 {len(fixed)} 条 / 总 {len(data)} 条')
if missing:
    print(f'  ✗ 标识符不存在（未写入）: {missing}')
print()
print('  ⚠️ 注意：这些是**候选判定**，每条 why 都写了依据。')
print('     闸门会复核「impl 在剥注释后的代码里真实存在」，但那只能防写错名字，')
print('     防不了「语义不等价」—— 后者只能靠逐条 human review（已在本轮做过一轮）。')
