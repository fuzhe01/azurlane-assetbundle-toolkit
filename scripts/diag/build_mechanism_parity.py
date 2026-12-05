"""生成 docs/MECHANISM_PARITY.md 的初始版本。

## 严格规则（写进文档头部）
1. 每行必须有「真源文件:行号」
2. 没有真源行号的禁止标 ✅（只能标 ❓待查 或 UNKNOWN）
3. `⚠️` 必须写清差异是什么
4. `UNKNOWN` 必须写清「为什么不可知」+ 查证过哪些路

## 状态枚举
  ✅ 等价       已用可复现判据验证
  ⚠️ 有差异     能实现但有明确偏离，写清偏离点
  ❌ 未实现     真源有、我们没有
  ❓ 待查       有实现嫌疑但未验证
  UNKNOWN       真源本身不可知（反编译丢变量等）
  N/A           真源该分支无数据/死路径，不需实现
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
IDX = os.path.join(ROOT, '.diag', 'lua_func_index.json')
OUT = os.path.join(ROOT, 'docs', 'MECHANISM_PARITY.md')

if not os.path.isfile(IDX):
    print('先跑 build_lua_func_index.py')
    sys.exit(1)

idx = json.load(open(IDX, encoding='utf-8'))
funcs = idx['funcs']

# 这一轮已查证的结果（键=函数名）
# 格式：(我们的实现位置, 验证方式/证据, 状态, 备注)
KNOWN = {
    'onListenerEvent': (
        '_listenerApplyFor L4137；广播点 L6843/L9768/L9865',
        'kind1/kind2 用例 + 真源 L144-164 逐行比',
        '✅',
        'kind1 = parameterTargetValue + Δ（基准已改为持久目标值，见 §649）；'
        'kind2 = 绝对赋值；第4元缺省 1 复位 actionListIndex；change_focus=false 暂存分支配置零使用、未移植'),
    'getChangeCheckName': (
        '_listenerApplyFor 内按事件类型取 matchName',
        '真源 L215-233 语义枚举；listener_data.type 实测取值域 {1:42, 2:11, 3:7}',
        '✅',
        'type1⇒action / type2⇒draw_able_name / type3⇒idle / 其它⇒nil。'
        'ON_ACTION 4/5/6/7 在数据里出现 0 次，不需实现'),
    'isApplyStopDrag': (
        'isApplyStopDrag（L6189 附近 port）',
        '真源 L543-549：type != 14 ⇒ true',
        '✅',
        '唯一例外 DRAG_MOVE_DOWN_UP(14)，实测该 type 行数 0'),
    'fillterAction': (
        'filterAction / pickAction',
        '真源 L551-557：table ⇒ 随机取一；非 table ⇒ 原样',
        '✅',
        '随机性使逐值比对无意义；判据应为「返回值必属于原数组」'),
    'onEventNotice': (
        '广播载荷 {draw, actionName, idle, param}',
        '真源 L559-571 getCommonNoticeData 三字段',
        '⚠️',
        '真源载荷是 {draw_able_name, parameter_name, parameter_target}；'
        '我们的载荷用 draw/actionName/idle/param，字段名不同但语义覆盖；'
        '**parameter_target 未传**（真源载荷里有，我们没带）'),
    'getCommonNoticeData': (
        '同上',
        '同上',
        '⚠️',
        '缺 parameter_target 字段（真源 L569 有）。当前无消费方引用该字段，'
        '但若将来有 listener 需要它就会缺失'),
    'setTargetValue': (
        'paramExec.put(pid, v, P_STATE/P_REL) + __l2DragTarget',
        '真源 L573-577：smooth=0 / startValue=旧target / targetValue=新值',
        '⚠️',
        '真源是**三字段联动**；我们拆成 paramExec（当前值裁决）+ __l2DragTarget（目标值），'
        '没有 parameterStartValue 概念 ⇒ 平滑起点不可控。'
        '**这是架构差异，见「结构性解法 ②」**'),
    'setTargetValueDelay': (
        'paramExec 的 _delay 表（每参数独立裁决）',
        '真源 L579-584：setTargetValue 后冻结 delay 秒',
        '⚠️',
        '真源是**对象级整段 return**（updateParameterValue:804-812 直接 return）；'
        '我们是每参数独立跳过。单参数场景等价，多参数场景我们更细'),
    'stepParameter': (
        'stateApply 每帧主循环',
        '真源 L608-623：isTriggerAtion 清理 + triggerAble + 点击确认窗 + 触发分派',
        '❓',
        '点击确认窗（CLICK_CONFIRM=0.1s）我们**是否有**未验证。'
        '真源 L12-23 是「到期且窗口内 ⇒ applyClickTrigger，过窗作废」'),
    'updateParameterValue': (
        'paramExec.commit + P_SMOOTH 平滑层',
        '真源 L803-832：delay 冻结 → prepareTargetValue → 0.05 吸附 → CustomSmoothValue',
        '⚠️',
        '平滑层 `_smCalc` 逐字移植（S716）；但 **prepareTargetValue（暂存目标，等动作播完才落账）'
        '我们是否有**未验证'),
    'fixParameterTargetValue': (
        '_relFix L13672-13697 / 出口 __l2RelFix',
        '**纯函数级穷举 270 组**（5 range × abs{0,1} × dd{0,1,2} × 9 值）',
        '✅',
        '逐字等价。三层：方向门控 → abs → range 钳制。'
        '⚠️ 曾错误叠加 moc3 钳制，已撤回（见 §649）'),
    'checkUpdateParameterNum': (
        '❌ 未定位',
        '真源 L833-840：仅 offsetCirclePos 行，|target-cur| >= rangeOffset/2 时按方向补 rangeOffset',
        'N/A',
        '只对 offsetCirclePos 生效；全库仅 1 行（bisimai_4/TouchDrag6），'
        '且该 skin 的纹理包游戏未下发（§647 已定性）⇒ 实际影响 0'),
    'updatePartsParameter': (
        'updatePartsParameter L15780+ / 出口 __updatePartsParameter',
        '真源 L309-364；判据见 verify_part_snap.py（缺省吸附/显式 type 不吸附）',
        '⚠️',
        '缺省 type ⇒ nearest ✅ 已验证；**显式 type 的 uv0/uv1/uv2 数值 UNKNOWN**'
        '（反编译丢变量，三路查证全空）；已按真源第 3 条硬事实改为「显式 type 不吸附」。'
        '另有偏离：吸附半径 0.05（真源 0.05 只是日志门限）'),
    'updateCircleDrag': (
        'L16965-17010（offset_circle 分支）',
        '真源 L714-736：atan2 角度映射到 range[1]',
        '✅',
        '全库仅 1 行有 offset_circle（bisimai_4/TouchDrag6）'),
    'checkClickAction': (
        'clickArmed L17680-17702',
        '真源 L1401-1441 三段式（firstActive/firstStop/0.1s 后）',
        '❓',
        '真源是**三段式状态机**：按下 → 抬起只记 clickTriggerTime=now+0.1 → 0.1s 后才 fireTrigger。'
        '我们是同步立即触发。**0.1s 确认窗是否有未验证**；若无，连点行为会与真源不同'),
    'isActionTriggerAble': (
        'triggerAble 等价逻辑（nextTriggerTime / isTriggerAtion）',
        '真源 L1332-1353',
        '❓',
        '字段存在且被读写，但「nextTriggerTime - deltaTime >= 0 才递减并 return false」这个'
        '**先减后判**的顺序是否一致未验证'),
    'updateStateData': (
        'restTick + stateParams（L3714-3805）',
        '真源 L1354-1400：revertIdleIndex / reset_index_action / revertActionIndex',
        '⚠️',
        'revert_idle_index 与 revert_action_index 均已实现（文档记录）；'
        '但 **reset_index_action 的「命中即 actionListIndex=1」**是否一致未验证'),
    'checkReset': (
        'l2dRevertStart L12377 + stateApply 到期检查',
        '真源 L927-956：parameterToStart 递减，归零回 startValue 并复位拖拽基准',
        '❓',
        '已有实现但「回弹期间 _active 时必须不动作」这条守卫是否一致未验证'),
    'triggerAction': (
        'nextTriggerTime = limitTime；isTriggerAtion = true',
        '真源 L1326-1331',
        '✅',
        '两行完全一致'),
    'saveData': (
        '存档层（saveDragState / __l2SaveDragTargets）',
        '真源 L1442-1459：revert=-1 且 saveParameterFlag 时存 targetValue；type6 另存 listIndex',
        '❓',
        'saveParameterFlag 字段我们是否有未验证'),
    'loadData': (
        'loadDragState + __l2PendingTargets',
        '真源 L1468-1493',
        '❓',
        '读回顺序与「只写一次」语义是否一致未验证'),
    'IsTouchAble': (
        'hitAll 的可见性判据',
        '真源 L1269-1272：**恒 return true**',
        '⚠️',
        '真源恒 true（不做任何过滤）。我们的 hitAll 有「退化框挡掉」+「Param352 闸门」等额外判据，'
        '属于**有意加固**，但严格说与真源不等价'),
    'onListenerTrigger': (
        '_listenerApplyFor 的冷却副作用段',
        '真源 L205-214：DRAG_CLICK 时 click_cd 名单含被点分区者自封 limitTime',
        '❓',
        'click_cd 字段我们是否有实现未验证（全库 2 行有这个字段）'),
    'getIgnoreReact': (
        'ignore_react 读取',
        '真源 L365-368',
        '❓',
        '字段在产物里存在（row.ignore_react），消费点未逐一定位'),
    'updateRelationValue': (
        '_relStates 联动层 L13624+',
        '真源 L841-902：type 101/102 跟随拖动量、103 跟 actionListIndex、其余跟随 targetValue',
        '⚠️',
        '101/102/103 已实现（SIREN 同款）；**104（idle 加计时联动）**真源文档提到但 Lua 里未定位'),
    'fixRelationParameter': (
        '_relFix 的 relation 变体',
        '真源 L903-906：relation 自带 range/rangeAbs/dragDirect 优先，缺省回落机器',
        '❓',
        '是否有 relation 级覆盖未验证'),
    'updateDrag': (
        'onMove 拖动落 target',
        '真源 L688-713：按住期间每 tick 用当前拖动量重设目标',
        '❓',
        'Y 优先（原文 slot1 先后被 offsetX/Y 赋值，后者胜）是否一致未验证'),
    'updateTrigger': (
        'fireTrigger + onUp 的各 type 分支',
        '真源 L983-1268（286 行，16 个 type 分支）',
        '⚠️',
        '已实现 type 1/2/3/6/8/9/10/11/13/15（常量对照 13 个全对）；'
        'type 7 是死路径（真源 _listenerTrigger 只读不写）；'
        'type 4/5/12/14/16 数据 0 行或走字段路径'),
    'updateGyro': (
        'L13229-13266 色轴/陀螺层',
        '真源 L737-777',
        '❓',
        'gyro_x/y/z 字段消费点未逐一验证'),
    'updateReactValue': (
        'react_pos 跟随层 L8852-9461',
        '真源 L778-802：reactPos × reactX/Y，经 fix',
        '❓',
        'ignoreReact 时 targetValue 不变这条分支是否一致未验证'),
}


def esc(s):
    return str(s).replace('|', '\\|').replace('\n', ' ')


W = io.StringIO()
W.write('# 机制对账表 · `live2ddrag.lua`\n\n')
W.write('> **本表是本项目唯一的「真源 → 实现」权威映射。**\n')
W.write('> 任何声称「已等价」的地方，都必须在本表里有一行，且该行必须有真源行号。\n\n')
W.write('## 填写规则（硬约束）\n\n')
W.write('1. **每行必须有真源行号**。没有行号的禁止标 `✅`。\n')
W.write('2. `⚠️` 必须在「差异 / 备注」列写清**偏离点是什么**，不许只写「有差异」。\n')
W.write('3. `UNKNOWN` 必须写清「为什么不可知」+「查证过哪些路」。\n')
W.write('4. 验证方式必须是**可复现的**（脚本名 / 穷举范围 / 阴性对照）。\n')
W.write('5. 改了实现就同步改本表；本表与代码不一致时**以本表为准去核查**。\n\n')
W.write('## 状态枚举\n\n')
W.write('| 状态 | 含义 |\n|---|---|\n')
W.write('| `✅` | 等价，已用可复现判据验证 |\n')
W.write('| `⚠️` | 有明确偏离，能跑但与真源不同（必须写清偏离点） |\n')
W.write('| `❌` | 真源有、我们没实现 |\n')
W.write('| `❓` | 有实现嫌疑但未验证 |\n')
W.write('| `UNKNOWN` | 真源本身不可知（反编译丢变量等） |\n')
W.write('| `N/A` | 真源该分支无数据/死路径，不需实现 |\n\n')
W.write('## 统计\n\n')

from collections import Counter
cnt = Counter(v[2] for v in KNOWN.values())
total = len(funcs)
W.write('| 指标 | 数值 |\n|---|---|\n')
W.write('| 真源函数总数 | %d |\n' % total)
W.write('| 本表已填 | %d |\n' % len(KNOWN))
W.write('| 未填（待查） | %d |\n' % (total - len(KNOWN)))
for st in ('✅', '⚠️', '❓', 'UNKNOWN', 'N/A', '❌'):
    if cnt.get(st):
        W.write('| 状态 %s | %d |\n' % (st, cnt[st]))
W.write('\n')

W.write('## 核心机制（已查证）\n\n')
W.write('| 真源位置 | 函数 | 语义 | 我们的实现 | 验证方式 | 状态 | 差异 / 备注 |\n')
W.write('|---|---|---|---|---|---|---|\n')
order = ['fixParameterTargetValue', 'onListenerEvent', 'getChangeCheckName',
         'isApplyStopDrag', 'fillterAction', 'triggerAction', 'setTargetValue',
         'setTargetValueDelay', 'onEventNotice', 'getCommonNoticeData',
         'updatePartsParameter', 'updateCircleDrag', 'checkClickAction',
         'isActionTriggerAble', 'stepParameter', 'updateParameterValue',
         'updateStateData', 'checkReset', 'IsTouchAble', 'updateRelationValue',
         'updateTrigger', 'checkUpdateParameterNum']
for name in order:
    if name not in KNOWN:
        continue
    f = next((x for x in funcs if x['name'] == name), None)
    loc = 'L%d-%d' % (f['start'], f['end']) if f else '?'
    impl, ev, st, note = KNOWN[name]
    W.write('| `%s` | `%s` | — | %s | %s | `%s` | %s |\n'
            % (loc, name, esc(impl), esc(ev), st, esc(note)))

W.write('\n## 其余真源函数（待查）\n\n')
W.write('> 这些函数本表还没填验证结果。**它们的实现状态未知，不得假定已实现。**\n\n')
W.write('| 真源位置 | 函数 | 行数 | 状态 |\n|---|---|---|---|\n')
for f in funcs:
    if f['name'] in KNOWN:
        continue
    W.write('| `L%d-%d` | `%s` | %d | `❓ 待查` |\n'
            % (f['start'], f['end'], f['name'], f['lines']))

W.write('\n---\n\n')
W.write('## 相关文档\n\n')
W.write('- `docs/TROUBLESHOOTING.md` §647-§650：本轮查证过程与踩坑\n')
W.write('- `docs/audit_siren_vs_ours_20261130.md`：**已被本表取代**（该表只写 SIREN 行号、'
        '无我们的实现行号，属假绿）\n')
W.write('- `scripts/diag/audit_pure_functions.py`：纯函数全参数空间穷举（`fixParameterTargetValue` 270 组）\n')
W.write('- `scripts/diag/audit_lua_constants.py`：23 个权威常量自动读表对照\n')
W.write('- `scripts/diag/verify_part_snap.py`：档位吸附行为验证\n')
W.write('- `scripts/diag/build_lua_func_index.py`：本表索引生成器\n')

os.makedirs(os.path.dirname(OUT), exist_ok=True)
io.open(OUT, 'w', encoding='utf-8', newline='\n').write(W.getvalue())
text = W.getvalue()
print('已写 %s' % OUT)
print('  总行数: %d   字节: %d' % (text.count('\n') + 1, len(text.encode('utf-8'))))
print('  已填 %d / %d 个函数' % (len(KNOWN), total))
print('  状态分布: %s' % dict(cnt))
