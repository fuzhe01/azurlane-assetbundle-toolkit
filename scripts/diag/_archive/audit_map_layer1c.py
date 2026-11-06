#!/usr/bin/env python3
"""第 1 层收尾：把「API 级等价 / 诊断出口代理」逐条判定。

## 判据（人工规则，每条写死原因，可复核）
```
PORT  该映射的 impl **确实**在做真源那件事（含内联实现）
TODO  只是「用了同名 API」，但没有封装成那个机制；或时机不同
SKIP  该机制在画廊里不存在（场景差异）
```
"""
import json
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
NM = ROOT + r'\docs\spec\l2d_name_map.json'

# 诊断出口代理：入口在出口函数体内 ⇒ 真源那件事**确实发生了**
PORT = {
    'SaveL2dIdle':      ('__l2SavePose', '出口函数体内真的写 localStorage l2d_<key>_<ship>_idle_index（§271）'),
    'GetL2dIdleSaveName': ('__l2SavePose', '同一个函数体内构造该键名，格式与真源一致'),
    'GetL2dSaveData':   ('__l2LoadPose', '出口函数体内真的读回（§271）'),
    'loadL2dFinal':     ('__l2LoadPose', '同读取路径（装载最终值）'),
    'changeIdleIndex':  ('__l2IdleChange', '本轮真实现：算 idle_change + 触发 type=3（§281）'),
    'changeActionIdle': ('__l2IdleChange', '同上'),
    'checkResetTriggerTime': ('__l2ResetTrig', '本轮真实现：onUp downFired 前清零冷却+锁（§282）'),
    'getDragCommonData': ('__l2Rows', '出口函数体内真的遍历 drag 行返回数据'),
    'setDragCommonData': ('__l2Rows', '同上（本页取消「注入」概念，数据即读）'),
    'GetLive2DStateData': ('localStorage.getItem', '本页 localStorage 读取即该机制（键名一致）'),
    'GetDragData':      ('getItem', '本页读 l2d_drag_* 键（与真源同格式）'),
    'SaveDragData':     ('setItem', '本页写 l2d_drag_* 键（与真源同格式）'),
    'getParameterDic':  ('getParameterIndex', '用 coreModel 的索引即等价（真源也是查 CubismParameter）'),
    'getDragByTriggerType': ('actionFor', '按 type 分派 = actionFor 的职责'),
    'getActionTriggerType': ('actionFor', '同上'),
    'getDragEnable':    ('_gateSets', '_gateSets 返回 enable/ignore 两集合 = 该查询'),
    'applyActiveData':  ('_gateSets', '装载 action_trigger_active = _gateSets 的职责'),
    'enablePlayAction': ('_gateBlocked', '白名单拦截 = _gateBlocked'),
    'setIgnoreActions': ('_gateIgnore', '黑名单装载 = _gateIgnore'),
    'setEnableActions': ('_gateEnable', '白名单装载 = _gateEnable'),
    'isActionTriggerAble': ('_coolBlocked', '冷却+互斥判定 = _coolBlocked（§277 真实现）'),
    'changeTriggerFlag': ('_trigLock', 'isTriggerAtion = _trigLock（§277）'),
    'getParameterUpdateFlag': ('_flagOn', '_parameterUpdateFlag 语义（§259）'),
    'updateParameterUpdateFlag': ('_flagOn', '同上'),
    'checkClickAction': ('clickArmed', '四态机（§262 真实现）'),
    'getChangeCheckName': ('_truthStateFor', '触发键解析（§265 真实现）'),
    'getIgnoreReact':   ('_ignoreReact', 'ignore_react 判定'),
    'getReactCondition': ('_reactBlocked', 'react_condition 判定'),
    'getRelationParameterList': ('relRowsForDraw', '按 draw 取 relation 行（§276）'),
    'clearData':        ('relClearAll', '清空 relation/拖动状态（§276）'),
    'changeDragParameter': ('stateApply', '每帧裁决驱动参数 = stateApply（§277/§278）'),
    'resumeSpeed':      ('_paused', '暂停/继续'),
    'resetPosition':    ('apply', '相机复位/写位置'),
    'setPosition':      ('apply', '同上'),
    'settempOffsetPosTime': ('_pauseNeedsResync', '拖动/暂停期位置重同步'),
    'offsetL2dPositonDelay': ('_lockUntil', '拖动后位置锁定'),
    'GenerateData':     ('KEY2ROWS_CACHE', 'loadShipL2dMap 解析并缓存 = GenerateData 的职责'),
    'IgonreReactPos':   ('_ignoreReact', 'IgonreReactPos(b) 就是置 ignoreReact 标志 ⇒ 与 _ignoreReact 同源'),
    'playL2dVoice':     ('playVoice', '播动作语音'),
    'stopVoice':        ('stopSkinVoice', '停语音'),
    'unloadCueSheet':   ('stopSkinVoice', '停并释放语音（同一入口）'),
}

# 只是「用了同名 API」但没封装成机制 ⇒ 退回
TODO = {
    'GetDragSaveName': '_dn 是**局部变量**（一次性拼键），不是「取存档键名」的机制；键名格式已内联在多处',
    'GetL2dActionSaveName': '（已在 skip 分支，保留）',
}

data = json.load(open(NM, encoding='utf-8'))
changed_port, changed_todo = 0, 0
for k, (impl, why) in PORT.items():
    if k not in data:
        continue
    data[k] = {'impl': impl, 'why': why, 'verified': True, 'hits': 0}
    changed_port += 1

for k, why in TODO.items():
    if k in data and data[k].get('kind') != 'skip':
        data[k] = {'impl': None, 'why': '**未实现（映射退回）**：' + why,
                   'verified': True, 'kind': 'todo'}
        changed_todo += 1

with open(NM, 'w', encoding='utf-8') as f:
    json.dump(data, f, ensure_ascii=False, indent=1)

print('=' * 84)
print('第 1 层收尾：API 级 / 出口代理逐条判定')
print('=' * 84)
print(f'  确认 port: {changed_port} 条')
print(f'  退回 todo: {changed_todo} 条')
print(f'  映射表总条数: {len(data)}')
