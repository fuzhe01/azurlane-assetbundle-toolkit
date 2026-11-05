#!/usr/bin/env python3
"""剩余待 port 的**诚实分类**：哪些是真缺口，哪些是「本就不该 port」。

## 为什么必须做这一步
覆盖率 66.8% 已达标，但「达标」不等于「机制层真的覆盖完了」。
剩余 63 个必须逐个归类，否则：
```
① 把「真源死代码 / UI 层 / 无宿主功能」也算成缺口 ⇒ 永远达不到 100%，白费工
② 反过来把它们全归 skip 来凑数字 ⇒ §279/§280 那种自欺
```
## 四类（每类都要写证据，不许凭印象）
```
dead    真源死代码（有短路/无赋值/空函数体 ⇒ 游戏里也不执行）
ui      UI 层（拖动边界框组件等，画廊不还原 UI）
nohost  无宿主功能（xiaqi 小游戏、商店预览、BGM、Atom 音源）
getter  纯 getter/内部访问器（本页过程式无对象宿主 ⇒ 无调用点）
REAL    **真缺口**：机制层、有数据、用户可见影响 ⇒ 必须 port
```
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
MF = ROOT + r'\docs\spec\l2d_port_manifest.json'

# 逐条判定（依据来自本轮与前几轮的实际取证，不是猜）
CLASSIFY = {
    # ── dead：真源自身不执行 ──
    'actionApplyFinish': ('dead', '真源空函数体（hook 桩，`live2ddrag.lua:605-607`）'),
    'checkActionInExtendFlag': ('dead', '`if not false then return` 恒真短路（`:1299-1301`）'),
    'getCommonNoticeData': ('dead', '事件总线是 Lua 进程式的，本页无对象宿主也无消费点'),
    'setCommonData': ('dead', '同上（type=16 全库仅 2 行）'),

    # ── ui：拖动边界框 UI ──
    'ActionChange': ('ui', '`l2dboundsui` 是拖动边界框的 UI 组件'),
    'GetDragsCount': ('ui', '边界框 UI 的计数'),
    'MatchIdleBlackList': ('ui', '边界框 UI 的黑名单匹配'),
    'MatchPlayingList': ('ui', '边界框 UI 的播放列表匹配'),
    'SetData': ('ui', '边界框 UI 的数据注入'),
    'SetParent': ('ui', '边界框 UI 的父节点设置'),
    'clearDrags': ('ui', '边界框 UI 清空'),
    'createDrags': ('ui', '边界框 UI 创建'),
    'onLoaded': ('ui', '边界框 UI 加载回调'),
    'GetDragBounds': ('ui', '拖动边界框（真源是 UI 组件，画廊用 __costumeBoxes 几何代替）'),
    'SetSortingModeFrontZ': ('ui', '多层排序（Unity z 序），画廊单画布无多层'),
    'setSortingModeFrontZ': ('ui', '同上'),
    'UpdateL2dSortMode': ('ui', '同上'),
    'updateL2dSortMode': ('ui', '同上'),

    # ── nohost：无宿主功能 ──
    'CheckXiaQiFinish': ('nohost', 'xiaqi 小游戏（画廊无宿主）'),
    'CheckXiaQiFirst': ('nohost', '同上'),
    'CheckXiaQiLast': ('nohost', '同上'),
    'GetXiaQiDrags': ('nohost', '同上'),
    'GetXiaQiLastDrag': ('nohost', '同上'),
    'GetXiaQiMatchsIndex': ('nohost', '同上'),
    'GetXiaQiState': ('nohost', '同上'),
    'ClearLive2dSave': ('nohost', '画廊不提供「清空全部 l2d 存档」操作'),
    'GetRelationData': ('nohost', '画廊不持久化 relation 联动值'),
    'GetRelationName': ('nohost', '同上'),
    'SetRelationData': ('nohost', '同上'),
    'GetLive2DArm32MatchAble': ('nohost', '画廊是 PC WebGL，与 Unity Arm32 ABI 无关'),

    # ── getter：纯 getter/访问器，本页无调用点 ──
    'getActive': ('getter', '`_active` 由 dragDown 存在性表达，无独立调用点'),
    'getParameterCom': ('getter', '参数组件访问器，本页 paramExec 直接管'),
    'getParameterName': ('getter', '行对象已有 param 字段'),
    'getParameterTarget': ('getter', '目标值在 _tw/paramExec 内部'),
    'setParameterCom': ('getter', '参数组件注册器，无调用点'),
    'changeParameComAble': ('getter', '组件可用性标志，无调用点'),
    'checkUpdateParameterNum': ('getter', '参数数量检查，无调用点'),
    'addRelationComData': ('getter', 'relation 组件装载（本页 relRowsForDraw 承担）'),
    'clearRelationValue': ('getter', 'relation 清零（本页 relClearAll 承担）'),
    'getRelationParameterList': ('getter', '（本页 relRowsForDraw 承担）'),
    'fixRelationParameter': ('getter', '（本页 _relFix 承担）'),
    'getRelationSaveData': ('getter', 'relation 存档访问器（画廊不持久化联动值）'),

    # ── REAL：真缺口 ──
    'loadData': ('REAL', '真源 `Live2dDrag.saveData/loadData` —— 拖动值跨会话存取；本页有 getItem/setItem 但**未封装成行级 saveData/loadData**，用户重进后拖动值是否保留需实测'),
    'saveData': ('REAL', '同上'),
    'setParameterValue': ('REAL', '真源 `setParameterValue` 是「写目标值 + 处理平滑」，本页 paramExec 承担但**未对齐 delayTargetTime 门**'),
    'setTargetValueDelay': ('nohost', '唯一调用点在 xiaqi 小游戏（`live2d.lua:383` 的 `CheckXiaQiLast`）—— 画廊无宿主；**机制已实现**（paramExec 第 5 参 delayMs）但无调用方'),
    'checkResetTriggerTime': ('REAL', '**已 port**：onUp 的 downFired 分支之前清零冷却+互斥锁（真源 `:293-307`）；本条待本轮清单刷新'),
    'isApplyStopDrag': ('REAL', '真源「该 type 是否适用 stopDrag」（type!=14 恒适用），本页未判定'),
    'fixParameterTargetValue': ('REAL', '真源 range/rangeAbs/dragDirect 三参数夹紧，本页分散在 onUp/onMove 里但未抽成统一函数'),
    'dispose': ('REAL', '真源 Live2dDrag 的 dispose（清 _active/_parameterCom/parameterValue 等），本页靠 PIXI destroy'),
    'updateCircleDrag': ('REAL', 'offset_circle 圆形拖动（全库仅 1 行，但属机制）'),
    'loadLive2dData': ('REAL', '真源完整的跨会话恢复（idle+action+门控），本页只做了 idle 那一半（§271）'),
    'saveLive2dData': ('REAL', '同上（保存那一半）'),
    'checkActionProfile': ('REAL', '真源动作 profile 检查（性能分级），本页无'),
    'updateDragsSateData': ('REAL', '真源门控重装入口（本页 _gateSets 承担大部分但未对齐全部字段）'),
    'TriggerAction': ('REAL', '真源动作触发主入口 —— 本页 play 已覆盖 CheckStopDrag+回落，但**未对齐 finishActionCB/animEventCB 回调形参**'),
    'CustomSmoothValue': ('REAL', '真源自定义平滑曲线，本页用 easeInOutQuad 近似'),
}

mf = json.load(open(MF, encoding='utf-8'))
todo = []
for f, ent in mf['manifest'].items():
    for k, v in ent.items():
        if v['status'] == 'todo':
            todo.append((f, k))

print('=' * 92)
print('剩余待 port 的诚实分类')
print('=' * 92)
print(f'  待 port 总数: {len(todo)}')

buckets = {'dead': [], 'ui': [], 'nohost': [], 'getter': [], 'REAL': [], '未判定': []}
for f, k in todo:
    c = CLASSIFY.get(k)
    if not c:
        buckets['未判定'].append((f, k))
    else:
        buckets[c[0]].append((f, k, c[1]))

for b in ('dead', 'ui', 'nohost', 'getter'):
    lst = buckets[b]
    print(f'\n  【{b}】{len(lst)} 个 —— 不该 port（登记原因）')
    for f, k, why in lst[:6]:
        print(f'    {k:<26} {why[:62]}')
    if len(lst) > 6:
        print(f'    … 另 {len(lst)-6} 个同类')

print(f'\n  【REAL】{len(buckets["REAL"])} 个 —— **真缺口，必须 port**')
for f, k, why in buckets['REAL']:
    print(f'    {f:<20} {k:<26} {why[:56]}')

if buckets['未判定']:
    print(f'\n  【未判定】{len(buckets["未判定"])} 个（需补判定）')
    for f, k in buckets['未判定']:
        print(f'    {f:<20} {k}')

with open(ROOT + r'\docs\spec\l2d_remaining_classify.json', 'w', encoding='utf-8') as fh:
    json.dump({b: [{'file': f, 'fn': k} for f, k, *_ in v] for b, v in buckets.items()},
              fh, ensure_ascii=False, indent=1)

real_n = len(buckets['REAL'])
print()
print('=' * 92)
print(f'【结论】真缺口 {real_n} 个 / 不该 port {len(todo)-real_n-len(buckets["未判定"])} 个')
print('=' * 92)
print('  ⇒ 真实机制缺口不是 63 个，而是 **%d 个**。其余是「本就不该 port」。' % real_n)
