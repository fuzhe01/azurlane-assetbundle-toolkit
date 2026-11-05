#!/usr/bin/env python3
"""第 4 层定案：对 44 条「仅静态通过」逐条给判定。

## 判定依据（都来自 `.diag/layer4_full.txt` 的并排对比，可复跑 `audit_map_layer4.py`）
三档：
```
PORT  本页做的确实是同一件事
FORM  同一需求、不同实现形态（可接受，标注）
TODO  只是「相关」⇒ 退回
SKIP  真源本身空实现 / 数据层无该配置
```

## 已确认的误报（并排对比直接看出）
```
GetL2dIdleSaveName → __l2SavePose
    真源：**纯字符串拼接**（`return "l2d_"..a.."_"..b.."_idle_index"`）
    本页：`__l2SavePose` 是「写 localStorage」的函数，键名在其中内联
    ⇒ 两者都做键名，但真源是**独立可取用的函数**，本页没有独立函数
    ⇒ FORM（形态差异：本页内联，无独立键名函数）—— 可接受，因键格式已一致

GetLive2DStateData → localStorage.getItem
    真源：`return {idleIndex, isPlaying, ignoreReact, actionName}` ← **状态快照对象**
    本页：localStorage.getItem 是**读存储**，完全不是这件事
    ⇒ **TODO（映射错）** —— 真源这个函数在画廊里没有对应物

IgonreReactPos → _ignoreReact
    真源：`setReactPos(slot1)` ← 把「是否忽略反应」传给渲染层
    本页：`_ignoreReact(rec)` 是**判定**该记录是否忽略反应
    ⇒ 方向相反（真源是设置、本页是查询）
    ⇒ FORM（同一概念的两端；本页用「查询时判」代替「设置标志」）

getCommonNoticeData → __l2GateDbg
    真源：`return {draw_able_name, parameter_name, parameter_target}`
    本页：`__l2GateDbg` 返回 gate 装载诊断
    ⇒ **TODO（映射错）**

getDragByTriggerType → actionFor
    真源：遍历 drags 找「triggerType == 参数」的那一个
    本页：`actionFor` 按区名查动作
    ⇒ **TODO（映射错）**：真源是「按 type 反查 drag」，本页是「按区名查动作」

getDragCommonData → __l2Rows
    真源：**空函数体**（`function(slot0, slot1) end`）
    ⇒ **SKIP（真源空实现）**

getParameterDic → getParameterIndex
    真源：遍历 drags 构 {参数名 → CubismParameter}
    本页：`getParameterIndex` 是 cubism 的单条查询
    ⇒ FORM（本页无「字典」概念，等价于按名查索引）

getParameterUpdateFlag → _flagOn
    真源：`return _parameterUpdateFlag` ← 读一个布尔
    本页：`_flagOn` 是**计算**该布尔（按 actionTrigger.type 判）
    ⇒ PORT（本页算出来的就是真源那个值）

getReactCondition → _reactBlocked
    真源：`return reactConditionFlag`
    本页：`_reactBlocked(rec)` 按 idle_on/idle_off 判 ⇒ 比真源更完整
    ⇒ PORT

live2dActionChange → play
    真源：`isPlaying = b; updateDragsSateData(); callback(b)`
    本页：`play(g)` 做切组 + 门控重装 + 回调
    ⇒ PORT（超集）

loadL2dFinal → __l2LoadPose
    真源：`_loadL2dStep = true` ← **单行置标志**
    本页：`__l2LoadPose` 读 localStorage 恢复姿态
    ⇒ FORM（本页没有 _loadL2dStep 这个中间标志，直接做最终动作）

changeDragParameter → stateApply
    真源：按参数名找 drag → setTargetValue
    本页：stateApply 是每帧汇总裁决
    ⇒ FORM（本页无「按参数名找 drag」这一步，因为 paramExec 按参数名索引）

clearData → relClearAll
    真源：`revert==-1` 时复位 actionListIndex/delayTargetTime/参数值/relation
    本页：`relClearAll` 只清 relation
    ⇒ **TODO**：真源还复参数值与 delay，本页只做 relation 那部分
```
"""
import json
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
NM = ROOT + r'\docs\spec\l2d_name_map.json'

V = {
    # ── TODO（映射错，退回）──
    'GetLive2DStateData': ('TODO', '真源返回 {idleIndex,isPlaying,ignoreReact,actionName} 状态快照对象；本页 localStorage.getItem 是读存储，完全不是这件事'),
    'getCommonNoticeData': ('TODO', '真源返回 {draw_able_name,parameter_name,parameter_target}；本页 __l2GateDbg 是 gate 诊断，不是同一件事'),
    'getDragByTriggerType': ('TODO', '真源是「遍历 drags 按 triggerType 反查那一条」；本页 actionFor 是「按区名查动作」，方向不同'),
    'clearData': ('TODO', '真源复位 actionListIndex/delayTargetTime/参数值/relation 四样；本页 relClearAll 只清 relation'),

    # ── SKIP（真源空实现）──
    'getDragCommonData': ('SKIP', '真源函数体是空的（`function(slot0,slot1) end`）'),

    # ── FORM（形态差异，可接受，标注）──
    'GetL2dIdleSaveName': ('FORM', '真源是独立键名函数；本页内联在 __l2SavePose 里。键格式已一致 ⇒ 等价'),
    'IgonreReactPos': ('FORM', '真源是「设置」忽略标志；本页是「查询时判」。同一概念两端'),
    'getParameterDic': ('FORM', '真源构 {名→参数} 字典；本页按名查索引，无字典概念'),
    'changeDragParameter': ('FORM', '真源按参数名找 drag 再 setTarget；本页 paramExec 按参数名索引直接写'),
    'loadL2dFinal': ('FORM', '真源只置 `_loadL2dStep` 标志；本页直接做最终动作，无中间标志'),

    # ── PORT（确认等价）──
    'getParameterUpdateFlag': ('PORT', '真源读 _parameterUpdateFlag；本页 _flagOn 按 actionTrigger.type 算出来的就是该值'),
    'getReactCondition': ('PORT', '真源读 reactConditionFlag；本页 _reactBlocked 按 idle_on/idle_off 判，比真源更完整'),
    'live2dActionChange': ('PORT', '真源 isPlaying+门控重装+回调；本页 play 是超集'),
}

data = json.load(open(NM, encoding='utf-8'))
counts = {'TODO': 0, 'SKIP': 0, 'FORM': 0, 'PORT': 0}
for k, (verdict, why) in V.items():
    if k not in data:
        continue
    if verdict == 'TODO':
        data[k] = {'impl': None, 'why': '**未实现（映射退回）**：' + why,
                   'verified': True, 'kind': 'todo'}
    elif verdict == 'SKIP':
        data[k] = {'impl': None, 'why': why, 'verified': True, 'kind': 'skip'}
    else:
        tag = '形态差异：' if verdict == 'FORM' else ''
        data[k] = {'impl': data[k].get('impl'), 'why': tag + why,
                   'verified': True, 'hits': 0}
    counts[verdict] += 1

with open(NM, 'w', encoding='utf-8') as f:
    json.dump(data, f, ensure_ascii=False, indent=1)

print('=' * 84)
print('第 4 层定案')
print('=' * 84)
print(f'  PORT {counts["PORT"]} / FORM {counts["FORM"]} / TODO {counts["TODO"]} / SKIP {counts["SKIP"]}')
print()
for k, (v, why) in sorted(V.items()):
    print(f'  [{v}] {k:<26} {why[:64]}')
print(f'\n映射表总条数: {len(data)}')
