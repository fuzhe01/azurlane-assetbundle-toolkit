"""批量核实剩余 37 个真源函数的实现痕迹（语义特征法，不按字段名）。

## 方法（判据三原则之「隔离框架」延伸）
按真源函数**做了什么**（语义）而不是**用了什么字段名**来定位：
  · 纯 getter/setter → 看属性访问与赋值
  · 生命周期函数（Ctor/dispose/clearData）→ 看初始化与清理
  · 事件函数（onEventCallback/setEventCallback）→ 看 callback 注册与调用
  · 工具函数（getXxx）→ 看返回值的使用点

## 输出
每个函数一行：状态建议 + 证据位置 + 判据
状态建议只给 ✅/⚠️/❓/N/A，最终由我复核后写进对账表。
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
IDX = os.path.join(ROOT, 'gallery_src', 'index.html')
src = io.open(IDX, encoding='utf-8').read()
code = re.sub(r'/\*.*?\*/', '', src, flags=re.S)
lines = code.split('\n')


def find_all(pats, limit=3):
    out = []
    for pat in pats:
        for m in re.finditer(pat, code):
            ln = code.count('\n', 0, m.start()) + 1
            if ln not in [x[0] for x in out]:
                out.append((ln, lines[ln - 1].strip()[:100]))
            if len(out) >= limit:
                return out
    return out


# 每个函数：(语义说明, 特征模式组, 判据说明)
SPECS = {
    'Ctor': ('构造：从 ship_l2d 行读全部字段建运行时对象',
             [r'KEY2ROWS_CACHE|rows\.forEach|for\s*\(const\s+r\s+of\s+rows',
              r'COSTUME\s*\[|ship_l2d'],
             '数据装载层（loadShipL2dMap）承担'),
    'startDrag': ('按下：记基准坐标/时间，isTriggerAtion 复位',
                  [r'dragDown\s*=\s*\{', r'startX', r'dragging\s*=\s*true'],
                  'onDown 承担'),
    'stopDrag': ('松手：提交拖拽基准、档位吸附、启动回弹、存档',
                 [r'_saveDragTargets|partSnap|_rvPending', r'dragging\s*=\s*false'],
                 'onUp 承担'),
    'setParameterRevert': ('启动回弹计时（revert>0 才排）',
                           [r'_rvPending', r'revert\s*>\s*0'],
                           'onUp + l2dRevertStart 承担'),
    'onDrag': ('拖动中：调各 drag 的 onDrag',
               [r'onMove|dragging&&|pointermove'],
               'onMove 承担'),
    'checkResetTriggerTime': ('type3+last 清冷却',
                              [r'resetNextTriggerTime|_coolUntil\[.*\]\s*=\s*null|delete\s+_coolUntil'],
                              '可能合并进 resetNextTriggerTime'),
    'resetNextTriggerTime': ('nextTriggerTime = 0 立刻解冷却',
                             [r'__l2ResetTrig|resetNextTriggerTime'],
                             '已有 port（L5634 注释）'),
    'setParameterCom': ('存外部回调/组件引用',
                        [r'setParameterCom|parameterCom'],
                        '可能是纯 Lua 组件注入，web 无对应'),
    'getParameterCom': ('取组件引用', [r'getParameterCom'], '同上'),
    'getParameterName': ('返回 parameterName', [r'\.param\b|parameterName'], '数据层字段'),
    'addRelationComData': ('登记 relation 组件数据',
                           [r'relation.*map|_relRowsOf'], '_relRowsOf 承担'),
    'getRelationParameterList': ('返回 relation 列表', [r'_relRowsOf'], '同上'),
    'getReactCondition': ('react_condition 查询',
                          [r'react_condition|_reactBlocked|idle_on|idle_off'],
                          '_reactBlocked 承担'),
    'getActive': ('返回 _active',
                  [r'dragDown|_active'], 'dragDown 承担'),
    'getParameterUpdateFlag': ('返回 _parameterUpdateFlag',
                               [r'paramExec\.put|_parameterUpdateFlag'], 'paramExec 承担'),
    'setEventCallback': ('注册事件回调',
                         [r'__l2ListenerApply|setEventCallback|onEventCallback'],
                         '多个出口承担'),
    'onEventCallback': ('事件分发（EVENT_ACTION_APPLY 等）',
                        [r'fireTrigger', r'_listenerApplyFor', r'toggleState'],
                        'fireTrigger + onUp 承担'),
    'getParameter': ('返回 parameterValue（当前值）',
                     [r'getParameterValueByIndex'], '直读 core'),
    'getParameterTarget': ('返回 parameterTargetValue（目标值）',
                           [r'__l2TargetGet|__l2DragTarget\['], '本轮新增语义层承担'),
    'getParameToTargetFlag': ('当前值≠目标值 或 回弹中 ⇒ true',
                              [r'parameterToStart|_rvPending'], '分两处判断'),
    'actionApplyFinish': ('动作应用完成回调',
                          [r'finishCall|actionApplyFinish|afterMotionUpdate'],
                          'afterMotionUpdate 承担'),
    'updateStepData': ('每帧数据更新（stepParameter 内）',
                       [r'stateApply\s*=|ticker'], 'stateApply 承担'),
    'updateParameterUpdateFlag': ('_parameterUpdateFlag 置位',
                                  [r'paramExec\.put'], 'paramExec 承担'),
    'changeParameComAble': ('改参数组件可用性',
                            [r'changeParameComAble'], '可能无对应'),
    'setParameterValue': ('写当前值（不走目标）',
                          [r'setParameterValueByIndex'], 'paramExec.commit 承担'),
    'updateActiveState': ('_active 状态推进',
                          [r'dragging|dragDown'], 'onDown/onUp 承担'),
    'setCommonData': ('存公共数据',
                      [r'commonData|__l2Xiaqi'], '下棋用 commonData'),
    'getExtendAction': ('取扩展动作',
                        [r'extendAction|extendActionFlag|_extend'],
                        'type12 相关'),
    'checkActionInExtendFlag': ('type12 扩展门裁决',
                                [r'extendActionFlag|type===12'], 'type12 相关'),
    'setAbleWithFlag': ('设置 ableFlag（四态机能力开关）',
                        [r'ableFlag|setAbleWithFlag'], '❓ 属于未实现的四态机'),
    'getActionTriggerType': ('返回 at.type',
                             [r'at\.type|am\.type'], '数据层字段'),
    'getRelationSaveData': ('取 relation 存档',
                            [r'relSave|relation.*save|_relSaveData'],
                            '存档层'),
    'clearRelationValue': ('清 relation 值',
                           [r'clearRelation|relClear|__l2RelClearAll'],
                           '有出口 __l2RelClearAll'),
    'loadL2dFinal': ('模型加载收尾',
                     [r'loadL2dFinal|loadFinal|__l2LoadStep'], '加载流程'),
    'clearData': ('清交互状态（重置）',
                  [r'__l2ClearDragData|__l2ClearLive2dSave|resetCount'],
                  '有出口'),
    'setTriggerActionFlag': ('isTriggerAtion 置位/清位',
                             [r'_trigLock|_coolRelease|setTriggerActionFlag'],
                             '_trigLock 承担'),
    'dispose': ('销毁：摘监听、销毁 internalModel',
                [r'my\.off|destroy\(|dispose'], '有 my.off / destroy'),
}

print('== 剩余 37 个真源函数的实现痕迹核实 ==')
print()
for name, (sem, pats, note) in SPECS.items():
    hits = find_all(pats)
    tag = '✅ 有实现' if hits else '❌ 零命中'
    print('├─ %-26s %s' % (name, tag))
    print('│   语义: %s' % sem)
    print('│   判据: %s' % note)
    for ln, txt in hits:
        print('│   L%-6d %s' % (ln, txt))
    if not hits:
        print('│   （无痕迹，需人工确认是否真不需要）')
    print('│')
