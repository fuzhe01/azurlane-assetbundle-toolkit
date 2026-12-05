"""批量定位 ❓ 函数在代码里的实现痕迹（一次性给出候选行号，供人工判定）。

## 为什么需要
对账表里 12 个 `❓ 待查` 全是「有实现嫌疑但未验证」。
人工逐个 grep 太慢，且容易漏（一个机制可能有多处痕迹）。

## 做法
每个函数给一组「特征模式」（真源里的独有语义 + 常见实现写法），
命中即列出文件:行号 + 上下文片段，供后续逐个核实。
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
IDX = os.path.join(ROOT, 'gallery_src', 'index.html')
src = io.open(IDX, encoding='utf-8').read()
code = re.sub(r'/\*.*?\*/', '', src, flags=re.S)
code_nc = code            # 保留行结构，注释已剥
lines = code_nc.split('\n')

# 每个函数：一组正则（任一命中即记录）
FEATURES = {
    'stepParameter': [
        (r'clickTriggerTime', '点击确认窗字段'),
        (r'CLICK_CONFIRM', '确认窗常量'),
        (r'isTriggerAtion', '单触发标志'),
    ],
    'updateParameterValue': [
        (r'prepareTargetValue|prepareTarget|_prepTarget', 'prepareTargetValue 暂存目标'),
        (r'VALUE_EPS|<\s*0\.05', '0.05 吸附死区'),
        (r'_smCalc|CustomSmoothValue|smoothDamp', '平滑'),
        (r'delayTargetTime|_delay\[', 'delay 冻结'),
    ],
    'checkClickAction': [
        (r'clickTriggerTime', '确认窗'),
        (r'clickArmed', '点击武装'),
        (r'firstStop|firstActive', '三段式状态'),
    ],
    'isActionTriggerAble': [
        (r'nextTriggerTime', '冷却字段'),
        (r'isTriggerAtion', '单触发'),
    ],
    'updateStateData': [
        (r'revert_idle_index|revertIdleIndex', 'idle 复位'),
        (r'revert_action_index|revertActionIndex', 'action 下标复位'),
        (r'reset_index_action|resetIndexAction', '下标重置'),
        (r'lastActionIndex', '上次下标'),
    ],
    'checkReset': [
        (r'parameterToStart|_rvPending|l2dRevertStart', '回弹倒计时'),
    ],
    'saveData': [
        (r'saveParameterFlag|save_parameter_flag', '存参数开关'),
        (r'saveDragState|__l2SaveDragTargets|saveValue', '存档'),
    ],
    'loadData': [
        (r'loadDragState|__l2PendingTargets|__l2DragLoad', '读档'),
    ],
    'onListenerTrigger': [
        (r'click_cd|clickCd|clickCdState', 'click_cd 冷却'),
    ],
    'getIgnoreReact': [
        (r'ignore_react|ignoreReact', 'ignore_react'),
    ],
    'fixRelationParameter': [
        (r'fixRelation|_relFix\s*\(\s*v\s*,\s*rel|relation.*range', 'relation 级覆盖'),
    ],
    'updateDrag': [
        (r'offsetDragX|offsetDragY', '拖动量'),
        (r'dragDown\.', '拖拽基准'),
    ],
    'updateGyro': [
        (r'gyro_x|gyroX|gyro', '陀螺'),
    ],
    'updateReactValue': [
        (r'react_pos|reactX|reactY', 'react 跟随'),
    ],
}

print('== ❓ 函数实现痕迹定位 ==')
for name, pats in FEATURES.items():
    print('\n├─ %s' % name)
    seen = set()
    for pat, why in pats:
        hits = []
        for m in re.finditer(pat, code_nc):
            ln = code_nc.count('\n', 0, m.start()) + 1
            if ln in seen:
                continue
            seen.add(ln)
            txt = lines[ln - 1].strip()[:100] if ln - 1 < len(lines) else ''
            hits.append((ln, txt))
        if hits:
            print('│   [%s] %d 处' % (why, len(hits)))
            for ln, txt in hits[:4]:
                print('│      L%-6d %s' % (ln, txt))
        else:
            print('│   [%s] ❌ 零命中' % why)

print('\n== 零命中汇总（= 可能完全未实现）==')
zero = []
for name, pats in FEATURES.items():
    for pat, why in pats:
        if not re.search(pat, code_nc):
            zero.append((name, why, pat))
for name, why, pat in zero:
    print('  %-24s %-22s %s' % (name, why, pat))
if not zero:
    print('  (无)')
