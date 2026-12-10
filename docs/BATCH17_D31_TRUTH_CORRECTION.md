# 批 17 D31 真源修正：「11 步顺序」是误读

> 2026-12-10 逐字读真源后更正
> 真源：`D:\AzurLaneLuaScripts\CN\view\ship\live2ddrag.lua`

## 批 17 原描述（错的）

```
D31 11步顺序（moveCheckStep）
```

## 真源实际内容（L1188-1222）

```lua
1188  if slot4 and slot5 <= slot6 and not slot0.parameterMoveTrigger then
1189      slot0.parameterMoveTrigger = true
1191      slot0:onEventCallback(Live2DPainting.EVENT_ACTION_APPLY, nil, function() end)
1193  else
1194      if not slot0.moveCheckStep then
1195          slot0.moveCheckStep = 10          -- 初始化 10
1196      end
1198      if slot0.parameterMoveTrigger then
1199          slot0.parameterMoveTrigger = false
1201          slot0:setParameterValue(slot0.startValue)      -- 回落到起始值
1202          slot0:setTargetValue(slot0.startValue)
1203      end
1205      slot0.moveCheckStep = slot0.moveCheckStep - 1      -- 每帧递减
1207      if slot0.moveCheckStep <= 0 then                   -- 每 10 帧检查一次
1208          slot0.moveCheckStep = 10
1209          slot0.lastParameterMove = slot0.parameterMove
1211          slot0:onEventCallback(Live2DPainting.EVENT_GET_PARAMETER,
1212              {name = slot0.actionTrigger.parameter}, function(uv0)
1214              uv0.parameterMove = slot0
1215          end)
1217          if slot0.lastParameterMove and slot0.parameterMove
1218             and math.abs(slot0.parameterMove - slot0.lastParameterMove) > 阈值 then
1218              slot0:setTargetValue(slot0:fixParameterTargetValue(
1219                  slot0.parameterTargetValue + slot8 ...))
1219              print("检测数值发生改变 = " .. slot0.parameterTargetValue)
1220          end
1221      end
1222  end
```

## 正确的语义

```
moveCheckStep 不是「步进序号的计数器」，而是「每 N 帧检查一次的节流器」：
  · 每帧 moveCheckStep -= 1
  · 减到 <= 0 时（即每 10 帧）执行一次「参数变化检测」
  · 检测：当前 parameterMove vs 上次 lastParameterMove
  · 若差值超过阈值 ⇒ 推进 targetValue（累积）
  · 然后重置 moveCheckStep = 10

⇒ 这是**参数驱动的累积推进**，不是「按住时按格前进」
⇒ 目的：避免每帧都查参数（性能节流），且只在参数"真的变了"时才推进
```

## 与 D32 的区别（现在清楚了）

| 项 | 语义 | 触发方式 |
|---|---|---|
| D32 顺序轮转 | `actionListIndex` 0→1→...→0 循环 | 每次 click 触发一次 |
| D31 parameterMove | 每 10 帧检测参数变化，变了就累积推进 | 连续拖动时持续 |

**两者是不同机制，不是同一个「顺序」的两种说法。**

## 批 17 的描述错在哪里

```
原描述「11步顺序」暗示：
  action_list 有 11 格，按住时一格一格走完

实际：
  · moveCheckStep 初值 10，减到 0 就重置 —— 是**节流周期**，不是格数
  · 推进的量由参数变化幅度决定（+slot8），不是固定的"一格"
  · action_list 的长度与 moveCheckStep 无关
```

## 影响

```
如果按原描述实现（"按住时 11 格顺序推进"），会得到错误的代码：
  · 会去数 action_list 长度
  · 会做"按住 N 毫秒走一格"的逻辑
  · 而真源是"每 10 帧看参数变了多少，变了就加多少到 target"

⇒ 必须按真源实现：帧计数节流 + 参数差分累积
```

## 验证方式

```
这项**无法用"格数"验证**，因为根本没有"格"。
正确判据：
  ① 连续拖动时，targetValue 应单调累积（不是跳到下一格）
  ② 参数不动时，每 10 帧的检测应判定"未变化"⇒ 不推进
  ③ 阴性：把拖动停住但保持按住 ⇒ 不应继续推进

现有出口：__l2PartStep / __l2PartStepRows / __l2StepReact
  —— 名字暗示"部件步进"，需确认是否就是 parameterMove 的实现
  —— 实测 __l2PartStepRows() 返回 []（该模型无相关行）
```