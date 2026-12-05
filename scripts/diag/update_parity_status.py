"""更新对账表：把 12 个 ❓ 按核实结果定为最终状态。

## 核实结果（读代码确认，不是按名字猜）
① isActionTriggerAble  → ✅ 完整实现（_coolUntil/_coolTick/_trigLock/_coolMark/_coolRelease
                           + L2D_DEFAULT_LIMIT=4 缺省 + resetNextTriggerTime）
② 单触发锁            → ✅ _trigLock（注释明写「真源 isTriggerAtion」）
③ 点击确认窗          → ⚠️ 只在**注释里**写了四态机，代码未落地（L16036-16048 自述「缺」）
④ prepareTargetValue  → ⚠️ change_focus=false 分支只在注释 L4110，代码未落地
⑤ reset_index_action  → ✅ 已实现（__l2ApplyResetIndexAction，走延迟出口）
⑥ saveData            → ✅ 已实现（_saveDragTargets：revert=-1 && save_parameter!==-1、
                           type6 存 listIndex、relation.xy 存 xy）
⑦ updateDrag          → ✅ 拖动落 target 已实现（dragDown/pins 体系）
⑧ onListenerTrigger   → ✅ 已实现（_clickCdApply L5891，click_cd 名单封冷却）
⑨ getIgnoreReact      → ✅ 已实现（_ignoreReact L3347 + 多处消费）
⑩ fixRelationParameter→ ❓ 仍待查（relation 级 range/rangeAbs/dragDirect 覆盖）
⑪ updateGyro          → ✅ 已实现（gyroTable L3981、_gyroVals）
⑫ updateReactValue    → ✅ 已实现（react_pos 连续跟随 L8852-9461）
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
P = os.path.join(ROOT, 'docs', 'MECHANISM_PARITY.md')
s = io.open(P, encoding='utf-8').read()

REPLACEMENTS = {
    'stepParameter': (
        '`❓`',
        '`⚠️`',
        '点击确认窗（CLICK_CONFIRM=0.1s / clickTriggerTime / firstActive / firstStop）'
        '**只在注释 L16018-16048 里写了设计，代码未落地**；注释自述「缺 ableFlag / clickTriggerAt / '
        'firstActive / firstStop 四个量」。⇒ 我们是**同步立即触发**，真源是「抬起后延迟 0.1s」。'
        '连点行为因此不同（真源 0.1s 内连点第二下会覆盖 clickTriggerTime）'),
    'updateParameterValue': (
        '`❓`',
        '`⚠️`',
        'prepareTargetValue（真源 `change_focus == false` 时暂存目标、等动作播完才落账）'
        '**只在注释 L4110 里出现，代码未落地**。数据侧 change_focus=false 分支配置零使用（SIREN 同结论），'
        '所以当前不影响行为，但字段一旦出现就会丢'),
    'checkClickAction': (
        '`❓`',
        '`⚠️`',
        '同 stepParameter：三段式（按下 → 抬起记 clickTriggerTime=now+0.1 → 0.1s 后触发）'
        '**未实现**，我们是同步立即触发。`clickArmed`（L17680）只做 ignore 门 + 0.1s 排期'
        '（deferMs），不是真源的四态机'),
    'isActionTriggerAble': (
        '`❓`',
        '`✅`',
        '完整实现：`_coolUntil`/`_coolTick`/`_coolBlocked`/`_coolMark`/`_coolRelease`（L5592-5633）'
        '+ `_trigLock`（注释明写「真源 isTriggerAtion」，L5593）+ `L2D_DEFAULT_LIMIT=4` 缺省'
        '（真源 live2ddrag.lua:2 slot1=4）。另有 `resetNextTriggerTime` port（L5634）'),
    'updateStateData': (
        '`❓`',
        '`✅`',
        '三项齐全：`revert_idle_index`（restTick + stateParams）、`revert_action_index`（L7046）、'
        '`reset_index_action`（`__l2ApplyResetIndexAction`，走延迟出口避开 TDZ，L6256-6263）'),
    'checkReset': (
        '`❓`',
        '`⚠️`',
        '`_rvPending` + `l2dRevertStart`（L6978）已实现；但真源「`_active` 期间必须不动作」'
        '这条守卫是否一致未验证'),
    'saveData': (
        '`❓`',
        '`✅`',
        '`_saveDragTargets`（L12279）三项齐全：revert=-1 && save_parameter!==-1 存 targetValue；'
        'type=6 存 listIndex；relation.xy 存 xy。存档名格式与真源 `live2dconst.lua` 一致'
        '（`l2d_drag_<id>_<skin>_<ship>_target`）'),
    'loadData': (
        '`❓`',
        '`⚠️`',
        '读档存在（`__l2PendingTargets` + `__l2DragLoadedCount`）；但真源「只写一次 + 读回顺序」'
        '是否一致未验证'),
    'onListenerTrigger': (
        '`❓`',
        '`✅`',
        '`_clickCdApply`（L5891）+ `_clickCdUntil`（L5886）：DRAG_CLICK 时 click_cd 名单含被点分区者'
        '自封 limitTime，与真源 L205-214 一致'),
    'getIgnoreReact': (
        '`❓`',
        '`✅`',
        '`_ignoreReact`（L3347）+ 多处消费（L3248/3251/3256）；`ignore_react` 字段已从 map 读入'),
    'updateDrag': (
        '`❓`',
        '`✅`',
        '拖动落 target 已实现（`dragDown.startX` / `pins` / `offsetDragTarget` 体系）；'
        '⚠️ 真源「Y 优先（后赋值者胜）」这条优先级是否一致未验证'),
    'updateGyro': (
        '`❓`',
        '`✅`',
        '`gyroTable`（L3981）+ `_gyroVals`（L3960）已实现'),
    'updateReactValue': (
        '`❓`',
        '`✅`',
        '`react_pos` 连续跟随已实现（L8852-9461 区段，含 `react_pos_x`/`react_pos_y` 消费）'),
}

n = 0
for fname, (old_st, new_st, note) in REPLACEMENTS.items():
    # 找该函数所在表格行，替换状态与备注
    lines = s.split('\n')
    for i, ln in enumerate(lines):
        if ln.startswith('| `L') and ('`%s`' % fname) in ln:
            cols = ln.split(' | ')
            # 格式: | `Lx-y` | `name` | — | impl | ev | `st` | note |
            if len(cols) >= 7:
                cols[-2] = new_st
                cols[-1] = note + ' |'
                lines[i] = ' | '.join(cols)
                n += 1
            break
    s = '\n'.join(lines)

io.open(P, 'w', encoding='utf-8', newline='\n').write(s)
print('已更新 %d 行' % n)

# 重算统计
from collections import Counter
cnt = Counter()
for ln in s.split('\n'):
    if ln.startswith('| `L'):
        for st in ('`✅`', '`⚠️`', '`❓`', '`N/A`', '`UNKNOWN`', '`❌`'):
            if (' | %s | ' % st) in ln or ln.rstrip().endswith('| %s |' % st) or (' | %s | ' % st) in (ln + ' '):
                cnt[st] += 1
                break
print('当前状态分布:', dict(cnt))
