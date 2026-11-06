#!/usr/bin/env python3
"""为 `live2ddrag.lua` 的待 port 函数寻找本页真实等价标识符（只读候选探测）。

⚠️ 本脚本只做**候选发现**，命中不等于等价 —— 结果必须人工逐条判定后，
   才允许写进 `l2d_name_map.json`（否则就是 §279 自欺② 的重演）。
"""
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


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


code = strip_comments(open(P, encoding='utf-8').read())

CANDS = {
    'startDrag': ('dragDown', '按下时建 dragDown（onDown）'),
    'stopDrag': ('dragging', '松开时清状态（onUp）'),
    'onDrag': ('onMove', '拖动推进'),
    'updateDrag': ('dragMove', '拖动位移写入'),
    'updateRelationValue': ('relMove', 'relation 每帧推进'),
    'checkReset': ('l2dRevertStart', '回弹延迟+目标复位'),
    'setParameterRevert': ('l2dRevertStart', '同上'),
    'triggerAction': ('_coolMark', '触发标记'),
    'isActionTriggerAble': ('_coolBlocked', '冷却+互斥'),
    'setTriggerActionFlag': ('_trigLock', 'isTriggerAtion 锁'),
    'updateTrigger': ('fireTrigger', '每帧/点击触发判定'),
    'updateParameterValue': ('stateApply', '参数每帧裁决'),
    'updateParameterUpdateFlag': ('_flagOn', '_parameterUpdateFlag 语义'),
    'fixParameterTargetValue': ('costumeTarget', '值域夹紧/目标档'),
    'updateReactValue': ('_reactPosRows', 'react_pos 每帧跟随'),
    'getIgnoreReact': ('_ignoreReact', 'ignore_react 判定'),
    'loadData': ('getItem', '跨会话读回'),
    'saveData': ('setItem', '跨会话写入'),
    'stepParameter': ('stateApply', '每帧单入口'),
    'fillterAction': ('pickAction', '数组随机取一格'),
    'checkClickAction': ('clickArmed', '四态机'),
    'updateStateData': ('_idleVariantNo', '待机状态推进'),
    'IsTouchAble': ('_gateBlocked', '能否触发'),
    'changeParameComAble': ('paramExec', '参数组件可用性'),
    'checkUpdateParameterNum': ('paramExec', '参数数量检查'),
    'clearData': ('relClearAll', '清空状态'),
    'getActive': ('dragDown', '_active 等价'),
    'getParameToTargetFlag': ('_com', '参数→目标标记'),
    'getParameterCom': ('paramExec', '参数组件'),
    'getParameterName': ('param', '参数名'),
    'getParameterTarget': ('_tw', '目标值'),
    'getParameterUpdateFlag': ('_flagOn', '更新标志'),
    'getReactCondition': ('_reactBlocked', '反应条件'),
    'getRelationParameterList': ('relRowsForDraw', 'relation 列表'),
    'getRelationSaveData': ('getItem', 'relation 存档'),
    'isApplyStopDrag': ('_coolRelease', 'stopDrag 适用性'),
    'loadL2dFinal': ('loadPose', '装载最终值'),
    'resetNextTriggerTime': ('_coolTick', 'nextTriggerTime 递减'),
    'setAbleWithFlag': ('_trigLock', 'ableFlag'),
    'setParameterCom': ('paramExec', '参数组件注册'),
    'setTargetValue': ('paramExec', '目标值写入'),
    'setTargetValueDelay': ('_pauseNeedsResync', '延时目标'),
    'updateActiveState': ('clickArmed', 'active 边沿'),
    'updateGyro': ('gyroTable', '陀螺仪'),
    'updateStepData': ('_timingOf', 'normalTime 采样'),
    'onEventCallback': ('fireTrigger', '事件回调'),
    'onEventNotice': ('fireTrigger', '事件通知'),
    'onListenerEvent': ('_truthStateFor', 'listener 事件'),
    'setEventCallback': ('_zoneStateFor', '事件回调注册'),
    'getCommonNoticeData': ('_l2GateDbg', 'common data'),
    'setCommonData': ('_l2GateDbg', 'common data'),
    'getActionTriggerType': ('actionFor', '按 type 分派'),
    'getChangeCheckName': ('_truthStateFor', '触发键'),
    'actionApplyFinish': (None, '真源空函数体（hook 桩）'),
    'checkActionInExtendFlag': (None, '真源自身死代码（恒真短路）'),
    'dispose': ('my.cancelled', '销毁（PIXI destroy）'),
    'updateCircleDrag': (None, 'offset_circle 全库仅 1 行'),
}

bad = []
print('=' * 84)
print('live2ddrag 待 port → 本页候选（**命中≠等价，需人工判定**）')
print('=' * 84)
for k, (impl, why) in sorted(CANDS.items()):
    if impl is None:
        print('  ⊘ %-26s %s' % (k, why))
        continue
    n = len(re.findall(r'(?<![A-Za-z0-9_])' + re.escape(impl) + r'(?![A-Za-z0-9_])', code))
    mark = '✅' if n > 0 else '✗'
    if n == 0:
        bad.append((k, impl))
    print('  %s %-26s → %-22s hits=%-3d %s' % (mark, k, impl, n, why))
print()
if bad:
    print('✗ 候选标识符在代码里不存在（映射写错）:', bad)
