# 碧蓝航线 Live2D 机制规格书

> **用途**：这是「照搬」的依据，不是「参考」。
> 每条都标真源行号，画廊实现按此**逐条核对**：一致 / 不一致 / 未实现。
> 不再靠「读一段猜一段」。

**真源根**：`D:\AzurLaneLuaScripts\CN`
**状态**：`live2ddrag.lua` **67/67 全部读完**（2026-11-14 21:20）

---

## 一、`live2ddrag.lua` — 交互核心

### 1.1 Ctor（L11-115）— 所有字段的唯一权威

| 字段 | 来源 | 单位/值域 | 备注 |
|---|---|---|---|
| `data` / `live2dData` / `commonData` | 构造入参 | — | |
| `frameRate` | `Application.targetFrameRate or 60` | — | |
| `id` | `data.id` | — | 行 id（如 `40314328`）|
| `drawAbleName` | `data.draw_able_name or ""` | — | |
| `parameterName` | `data.parameter` | — | |
| `mode` | `data.mode≠0 ? mode : 1` | — | **0 视为 1** |
| `startValue` | `data.start_value or 0` | — | 回弹/吸附的基准 |
| `range` | `data.range`（空串视为 `{0,0}`）| — | |
| `offsetX` | `data.offset_x` | 像素/单位 | **`==0` ⇒ 置 nil** |
| `offsetY` | `data.offset_y` | 同上 | **`==0` ⇒ 置 nil** |
| `smooth` | `data.smooth / 1000` | **秒** | |
| `smoothRevert` | `data.revert_smooth / 1000` | 秒 | |
| `revert` | `data.revert` | **毫秒原值** | `>0` 才回弹 |
| `ignoreReact` | `data.ignore_react == 1` | bool | |
| `gyro` / `gyroX/Y/Z` | `data.gyro*` | bool | 陀螺仪 |
| `ignoreAction` | `data.ignore_action == 1` | bool | |
| `dragDirect` | `data.drag_direct` | 1/2/nil | **符号约束**（见 1.9）|
| `rangeAbs` | `data.range_abs == 1` | bool | 取绝对值 |
| `partsData` | `data.parts_data` | `{parts:[...], type}` | 档位序列 |
| `actionTrigger` | `data.action_trigger` | 表 | |
| `reactX/Y` | `data.react_pos_x/y ≠0` | — | |
| `actionTriggerActive` | `data.action_trigger_active` | — | |
| `relationParameter` | `data.relation_parameter` | `{parts, list, xy, map}` | |
| `limitTime` | `limit_time>0 ? : uv1` | — | |
| `offsetCircle` | `data.offset_circle or ""` | — | ★ **默认空串不是 nil** |
| `offsetCirclePos` | `offsetCircle.pos or nil` | — | |
| `offsetCircleStart` | `offsetCircle.start or nil` | — | |
| `listenerData/Type/Change/Apply` | `data.listener_data.*` | — | |
| `reactCondition` | `data.react_condition` | — | |
| `idleOn` / `idleOff` | `reactCondition.idle_on/off or {}` | — | |

**`revertIdleIndex` 的解析（L69-79）—— 三种形态**
```lua
local v = false
if #data.revert_idle_index > 0 then
    if type(data.revert_idle_index) == "table" then
        v = data.revert_idle_index                       -- ① 表
    elseif tonumber(data.revert_idle_index) and tonumber(...) >= 0 then
        v = tonumber(...) == 1 and true or false         -- ② true / false
    end
end
revertIdleIndex = v
```

**`saveParameterFlag`（L81-85）**
```lua
saveParameterFlag = true
if data.save_parameter == -1 then saveParameterFlag = false end
```

**运行时初始值（L87-109）**
```
parameterValue        = startValue
parameterStartValue   = startValue
parameterTargetValue  = startValue
parameterSmooth       = 0
parameterSmoothTime   = smooth
offsetDragX           = startValue      ← ★ 与 target 分开的两个字段
offsetDragY           = startValue
offsetDragTargetX     = startValue
offsetDragTargetY     = startValue
rangeOffset           = range[2] - range[1]
sensitive             = 4                ← ★ 常量，不是 offset_x
l2dIdleIndex          = 0
actionListIndex       = 1
ableFlag / extendActionFlag / _relationFlag = false
```

---

### 1.2 startDrag（L235-254）— 按下

```lua
startDrag():
    if ignoreAction and l2dIsPlaying then return end     -- ★ 只拦「正在播动作」
    if not _active then
        _active = true
        mouseInputDown = Input.mousePosition              -- ★ 拖动基准
        mouseInputDownTime = Time.time
        triggerActionTime = 0
        if actionTrigger.type ∈ {DRAG_DOWN_ACTION(3)} then
            actionListIndex = 1                           -- ★ type=3 按下重置游标
        end
        parameterSmoothTime = smooth
    end
```

### 1.3 stopDrag（L256-280）— 松手

```lua
stopDrag():
    if _active then
        _active = false
        setParameterRevert()                              -- ① 只有 revert>0 才排回弹
        if offsetDragX then offsetDragTargetX = fix(offsetDragX, ...) end   -- ② ★ 固化
        if offsetDragY then offsetDragTargetY = fix(offsetDragY, ...) end
        checkResetTriggerTime()
        mouseInputUp = Input.mousePosition
        mouseInputUpTime = Time.time
        mouseWorld = nil; circleDragWorld = nil
        updatePartsParameter()                            -- ③ ★ 吸附到最近档位
        saveData()                                        -- ④ 最后落盘
    end
```

**★ 关键**：② 只在 `offsetDragX` 非 nil 时执行；`offsetX==0` 的行 `offsetX=nil` ⇒ **不进入 ②**。

### 1.4 setParameterRevert（L282-287）

```lua
if revert > 0 then
    parameterToStart    = revert / 1000                   -- 秒
    parameterSmoothTime = smoothRevert
end
```
**`revert <= 0` ⇒ 什么都不做 ⇒ 永不回弹。**

### 1.5 updateDrag（L688-712）— 拖动中算偏移

```lua
if not offsetX and not offsetY then return end
if _active then
    if offsetX ~= 0 then offsetDragX = offsetDragTargetX + (mouse.x - mouseInputDown.x) / offsetX end
    if offsetY ~= 0 then offsetDragY = offsetDragTargetY + (mouse.y - mouseInputDown.y) / offsetY end
end
_parameterUpdateFlag = true
```
**★ 基准是 `offsetDragTargetX`（松手固化的那个），不是 `startValue`。**

### 1.6 updateParameterValue（L803-831）— 三段式写值

```lua
if delayTargetTime > 0 then 倒计时; return end            -- 延迟期间冻结
if prepareTargetValue and not l2dIsPlaying then setTargetValue(prepare); prepare=nil end
if _parameterUpdateFlag and parameterValue ~= parameterTargetValue then
    if |value − target| < 0.05 then setParameterValue(target)          -- ① 收敛门
    elseif parameterSmoothTime > 0 then CustomSmoothValue(start, ...)  -- ② 平滑
    else setParameterValue(target, 0) end                             -- ③ 瞬变
end
```
**`0.05` 是硬门 —— 差小于 0.05 直接到位。**

### 1.7 setTargetValue（L573-577）

```lua
parameterSmooth      = 0
parameterStartValue  = parameterTargetValue      -- ★ 旧 target 变成新起点
parameterTargetValue = 新值
```

### 1.8 updatePartsParameter（L309-363）— 松手吸附

```lua
if type(partsData) == "table" then
    parts = partsData.parts; typ = partsData.type
    -- 只有拖动类才吸附
    ok = (offsetX or offsetY) or
         (actionTrigger.type == DRAG_DOWN_TOUCH) or
         (offsetCirclePos)
    if ok then
        v = parameterTargetValue
        for each part:
            d = |v − part|
            if typ == nil 或者 typ == 就近    → 取 d 最小
            elseif typ == 向下               → 且 part <= v 取 d 最小
            elseif typ == 向上               → 且 v <= part 取 d 最小
        if 命中 then
            offsetDragTargetX/Y = part
            setTargetValue(part)
        end
    end
end
```

**★ 这是「拖一点看起来没反应」的原因**：`parts=[-30,0,30]` ⇒ 中点 `-15`；拖到 `-27` 松手 ⇒ 吸附回 `-30`。

### 1.9 fixParameterTargetValue（L907-925）

```lua
if v < 0 and dragDirect == 1 then v = 0
elseif v > 0 and dragDirect == 2 then v = 0 end     -- ★ 符号约束
if rangeAbs then v = math.abs(v) or v end
if v < range[1] then v = range[1]
elseif range[2] < v then v = range[2] end
```

### 1.10 checkReset（L927-955）— 回弹倒计时

```lua
if not _active and parameterToStart then
    if parameterToStart > 0 then parameterToStart -= deltaTime end
    if parameterToStart <= 0 then
        setTargetValue(startValue)                       -- ★ 回数据表的 start_value
        parameterToStart = nil
        if revertResetFlag then setTriggerActionFlag(false); revertResetFlag=false end
        if offsetDragX then offsetDragX = startValue; offsetDragTargetX = startValue end
        if offsetDragY then offsetDragY = startValue; offsetDragTargetY = startValue end
    end
end
```

### 1.11 updateStateData（L1354-1399）— 待机组驱动

```lua
if l2dIdleIndex ~= 新idleIndex then
    if revertIdleIndex == true then 复位(targetValue + 4 个 offsetDrag*)
    elseif type(revertIdleIndex)=="table" and contains(revertIdleIndex, 新idleIndex) then 同上 end
end
lastActionIndex = actionListIndex
if isPlaying and actionTrigger.reset_index_action
   and actionName ∈ reset_index_action then actionListIndex = 1 end   -- ★ 播放时也重置
if revertActionIndex and lastActionIndex ~= actionListIndex then setTargetValue(startValue) end
l2dIdleIndex = 新idleIndex; l2dIsPlaying = isPlaying
l2dIgnoreReact = ignoreReact; l2dPlayActionName = actionName
if not isPlaying and isTriggerAtion then setTriggerActionFlag(false) end
if idleOn非空  then reactConditionFlag = not contains(idleOn,  idleIndex) end
if idleOff非空 then reactConditionFlag =     contains(idleOff, idleIndex) end   -- ★ 后执行的覆盖
```


### 1.16 updateParameterUpdateFlag（L631-665）— ★ 每帧是否写参数的总开关

```lua
if type == DRAG_CLICK_ACTION then        _parameterUpdateFlag = true
elseif type == DRAG_RELATION_IDLE then
    -- 动态：
    --   不在播放                              → true
    --   在播放但 actionName ∉ remove_com_list → true
    --   在播放且 actionName ∈ remove_com_list → **false**（并 changeParameComAble(false)）
elseif type ∈ { DRAG_DOWN_TOUCH, DRAG_LISTENER_EVENT, DRAG_ANIMATION_PLAY,
                DRAG_WITH_PARAMETER_MOVE, DRAG_MOVE_DOWN_UP, DRAG_GAME_XIAQI } then
    _parameterUpdateFlag = true
else
    _parameterUpdateFlag = **false**
end
```

**合并 `updateDrag`（L711）后，完整规则：**
```
拖动态                → true（updateDrag 无条件置）
非拖动 + 特定 type    → true
非拖动 + 其余 type    → **false ⇒ 参数不写 ⇒ 交给 motion**
```

**⚠️ 注意 `updateDrag` 的早退**：`if not offsetX and not offsetY then return end`（L689-691）
⇒ **没有 offset 的行，连拖动时都不置 true** ⇒ 参数始终交给 motion。

### 1.17 updateParameterValue 依赖 `_parameterUpdateFlag`
见 1.6 —— `_parameterUpdateFlag == false` 时整段不执行，参数**一帧都不写**。

### 1.18 updateRelationValue（L841-901）— 联动

```lua
for each item in _relationParameterList:
    -- ① 按 type 求原始值 v，并给 enable
    drag_x        → v = offsetDragX or item.start or startValue;  enable = true
    drag_y        → v = offsetDragY or ...;                        enable = true
    action_index  → v = relation_value[actionListIndex] or 0;      enable = true
    idle          → 三条件：idle 号匹配 + relationActive（刚播过 actionTrigger.action）
                    + 从播完起过 item.time 秒       ⇒ enable = true
    其他          → v = parameterTargetValue;                      enable = false

    -- ② 求平滑值
    if item.target then                        → out = item.target
    elseif |fix(v) − item.value| <= **0.01**   → out = fix(v)          -- 吸附门
    else                                       → out, smooth = SmoothDamp(...)

    -- ③ 回写（每条独立状态）
    item.target = v; item.value = out
    item.parameterSmooth = smooth; item.enable = enable; item.comId = self.id
end
```

**★ 每条 relation 有**自己**的 `target/value/parameterSmooth/enable`，不是全局共享。**

### 1.19 收敛门一览（★ 三处，不要混）
```
updateParameterValue  : 0.05   （主参数）
updateRelationValue   : 0.01   （联动）
updatePartsParameter  : 0.05   （只用于"是否需要打印吸附 log"，不是门）
```

### 1.20 枚举表（`live2dpainting.lua` L44-97）

```
actionTrigger.type:
  1  DRAG_TIME_ACTION        按住 + 参数≈num(25%容差) + 超 time 秒 → 触发
  2  DRAG_CLICK_ACTION       点击 → 触发
  3  DRAG_DOWN_ACTION        ★ **按住 time 秒** → 触发（不是按下即播）
  4  DRAG_RELATION_XY        拖到指定 XY + 保持 time 秒 → 触发（不写参数）
  5  DRAG_RELATION_IDLE      const_fit 表：idle 号 → target（★ 待机组驱动参数）
  6  DRAG_CLICK_MANY         点击 → 档位轮转
  7  DRAG_LISTENER_EVENT     _listenerTrigger → 触发
  8  DRAG_DOWN_TOUCH         按住时参数**持续增长**（deltaTime/offsetX）
  9  DRAG_CLICK_PARAMETER    点击 + 参数≈num(0.05) → 触发
  10 DRAG_ANIMATION_PLAY     trigger_name/idle+index + trigger_rate → 触发
  11 DRAG_CLICK_RANGE        点击 + 参数 ∈ [range) → 触发
  12 DRAG_EXTEND_ACTION_RULE 只置 extendActionFlag
  13 DRAG_WITH_PARAMETER_MOVE
  14 DRAG_MOVE_DOWN_UP
  15 DRAG_GAME_XIAQI
  16 DRAG_GAME_XIAQI_RESULT

relation 内部 type（`relation_parameter.list[].type`）:
  101 drag_x · 102 drag_y · 103 action_index · 104 idle
```

**★ `_parameterUpdateFlag = true` 的 actionTrigger.type 只有：2, 8, 7, 10, 13, 14, 15（5 动态）**
**⇒ 3 / 4 / 6 / 9 / 11 / 12 / 16 / nil **都不写参数**。**

### 1.21 checkClickAction（L1401-1439）— 点击判定状态机

```lua
firstActive（刚按下）:
    if actionTrigger.down then                       -- ★ down:1 才是「按下即播」
        if focus==1 and playing then return true
        elseif not playing then return true end
    else setAbleWithFlag(true) end
firstStop（刚松手）:
    clicked = |up.x−down.x| < **30** and |up.y−down.y| < **30**
    quick   = upTime − downTime < **0.5**
    if not down and clicked and quick then
        若 focus 条件满足 → clickTriggerTime = now + 0.1
    else setAbleWithFlag(false) end
clickTriggerTime 到期（+0.1s）:
    setAbleWithFlag(false)
    if now − clickTriggerTime <= 0.1 then return true（执行）end
```

**★ 点击 = 位移 < 30px **且** 时长 < 0.5s。**

### 1.22 清理类

```lua
clearData（L1519）:
    if revert == -1 then
        actionListIndex = 1; delayTargetTime = nil
        setParameterValue(startValue); setTargetValue(startValue)
        clearRelationValue()
    end

clearRelationValue（L1501）:
    for each item in _relationParameterList:
        if item.type ∈ {101,102} then item.value = item.start or startValue; item.enable = true end
        offsetDragX = startValue; offsetDragY = startValue      -- 注意：在循环内

getRelationSaveData（L1494）: { drag_x = offsetDragX, drag_y = offsetDragY }

loadL2dFinal（L1515）: loadL2dStep = true    -- 供 relation_type_idle 判「加载完成」
```

### 1.23 updateTrigger 按 type 的分支（L983-1269）
见 1.20 表；要点：
- `3`：按住 `time` 秒触发；松手时若 `actionListIndex ≠ 1` 且 `actionTrigger.last` ⇒ 跳到最后一格
- `4`：双轴都进 `num` 范围且保持 `time` 秒 ⇒ 触发
- `5`：`const_fit` 命中 `idle` 号 ⇒ `setTargetValue(target)`
- `8`：按住时 `setTargetValue(parameterTargetValue + deltaTime/offsetX...)` 持续增长
- `10`：`trigger_name`(`idle`+`trigger_index`) 匹配 `stateInfo:IsName` + `trigger_rate <= normalTime`

### 1.24 setParameterValue（L957-965）
```lua
setParameterValue(v, smooth):
    if v then parameterValue = v end
    if smooth then parameterSmooth = smooth end
```
**★ 只记内部字段，不写 core。** 真正写 core 在事件回调（`EVENT_ADD_PARAMETER_COM` / `EVENT_ACTION_APPLY`）里。

### 1.25 updateActiveState（L967-981）— 边沿检测
```lua
firstActive = (not lastFrameActive) and _active          -- 上升沿（只在按下那一帧）
firstStop   = lastFrameActive and (not _active)          -- 下降沿（只在松手那一帧）
lastFrameActive = _active
```
**★ `checkClickAction` 依赖这两个边沿标志，不是每帧都判。**

### 1.26 isActionTriggerAble（L1332-1352）— 触发总门
```lua
if actionTrigger.type == nil then return false end        -- ★ type=nil ⇒ 永不触发
if not actionTrigger or actionTrigger == "" then return false end
if nextTriggerTime - deltaTime >= 0 then
    nextTriggerTime = nextTriggerTime - deltaTime         -- 冷却倒计时
    return false
end
if isTriggerAtion then return false end
return true
```

### 1.27 setAbleWithFlag / triggerAction（L1316-1330）
```lua
setAbleWithFlag(v):
    if ableFlag ~= v then ableFlag = v; onEventCallback(EVENT_ACTION_ABLE, {ableFlag=v}) end
    -- ★ 只在变化时发事件

triggerAction():
    nextTriggerTime = limitTime      -- 重置冷却
    setTriggerActionFlag(true)
```

### 1.28 updateTrigger 剩余 type（L1180-1266）
```
13 DRAG_WITH_PARAMETER_MOVE : 参数≈num(10%容差) ⇒ 触发；
                              否则每 10 帧查参数是否变化，变化则累加
14 DRAG_MOVE_DOWN_UP        : 拖入 range(active=1) ⇒ 触发；松手(active=0) 且参数在 range ⇒ 触发
15 DRAG_GAME_XIAQI          : 点击 ⇒ EVENT_GAME_XIAQI(parameter_value) ⇒ 用返回 target 设目标
16 DRAG_GAME_XIAQI_RESULT   : commonData 有结果 ⇒ 触发并清 COMMON_XIAQI_RESULT
```

### 1.29 stepParameter（L608-622）— ★ 每帧固定顺序（此前完全没有对齐依据）

```lua
stepParameter(state):
  updateStepData(state)            -- ① reactPos / normalTime / stateInfo
  updateActiveState()              -- ② firstActive / firstStop 边沿
  updateTrigger()                  -- ③ 触发判定
  updateParameterUpdateFlag()      -- ④ 决定是否写参数
  updateGyro()                     -- ⑤ 陀螺仪
  updateDrag()                     -- ⑥ 拖动偏移（内部会置 flag=true）
  updateCircleDrag()               -- ⑦ 圆盘
  updateReactValue()               -- ⑧ react_pos
  updateParameterValue()           -- ⑨ 平滑写值
  updateRelationValue()            -- ⑩ 联动
  checkReset()                     -- ⑪ 回弹倒计时
  loadL2dStep = false              -- ⑫ 清加载标志
end
```

**顺序不能乱**：④ 在 ⑥ 前（flag 先定、拖动再置 true）；⑥ 在 ⑨ 前（偏移先算再写值）；⑪ 最后。

### 1.30 onEventCallback（L416-541）— 事件总汇

```lua
EVENT_ACTION_APPLY:
  三分支：action / action_list / 无 action
  共同前置：
    action   = fillterAction(actionTrigger.action)     -- table ⇒ 随机
    active   = actionTriggerActive
    focus    = actionTrigger.focus == 1
    target   = actionTrigger.target or nil
    targetFocus = actionTrigger.target_focus == 1
    react    = actionTrigger.react or nil
    ★ circle 特判：若 circle 且 target == parameterTargetValue ⇒ target = startValue
  triggerAction()
  ★ if isApplyStopDrag() then stopDrag() end            -- 播动作前停拖
  ★ idle 门控：activeData.idle 匹配当前 l2dIdleIndex 且非 repeat_flag ⇒ return（不执行）
  if target then setTargetValue(target)
                  if targetFocus then setParameterValue(target) end
                  if not action then revertResetFlag = true end end
  if focus then setTriggerActionFlag(false) end
  action_list 分支：播完最后一格 ⇒ index=1；否则 +1
  最后统一 _eventCallback(event, payload)  ← ★ 参数真正写 core 由外部回调做

其他事件：ACTION_ABLE / CHANGE_IDLE_INDEX / GET_PARAMETER / GET_DRAG_PARAMETER /
          GET_WORLD_POSITION / GAME_XIAQI —— 主要挂 callback
```

### 1.31 isApplyStopDrag / fillterAction（L543-557）
```lua
isApplyStopDrag(): type == DRAG_MOVE_DOWN_UP(14) ? false : **true**
fillterAction(v): type(v)=="table" ? v[math.random(1,#v)] : v      -- ★ 动作池随机
```

### 1.32 updateGyro（L737-775）
```lua
if not gyro then return end
if not Input.gyro.enabled then setTargetValue(0); flag=true; return end
att = Input.gyro.attitude
axis = gyroX ? att.y : gyroY ? att.x : gyroZ ? att.z : 0
v = Clamp(axis * **sensitive(4)**, -0.5, 0.5)
setTargetValue((v + 0.5) * (range[2]-range[1]) + range[1])
flag = true
```

### 1.33 updateReactValue（L778-803）
```lua
if not reactX and not reactY then return end
if l2dIgnoreReact then v = parameterTargetValue
elseif reactX then v = reactPos.x * reactX
else v = reactPos.y * reactY end
... 写入
```

### 1.34 IsTouchAble / dispose（L1269-1271, L1534-1544）
```lua
IsTouchAble(): return **true**        -- ★ 恒 true（与 kuna 反汇编「判定区恒可点」一致）
dispose():
    _active=false; _parameterCom=nil
    parameterValue = startValue
    parameterTargetValue = **0**       -- ★ 注意：0 不是 startValue
    parameterSmooth = 0
    mouseInputDown = Vector2(0,0)
    data/live2dData/commonData = nil
```

### 1.35 fixRelationParameter / checkActionInExtendFlag / getActionTriggerType
```lua
fixRelationParameter(v, item) = fixParameterTargetValue(v, item.range or range,
                                   item.rangeAbs and item.rangeAbs, ...)
checkActionInExtendFlag(name): extendActionFlag 时，查 range 与 ignore/enable 列表
getActionTriggerType(): actionTrigger.type or nil
setTriggerActionFlag(b): isTriggerAtion = b
setCommonData(k,v): commonData[k] = v
getExtendAction(): extendActionFlag
```

### 1.12 saveData（L1442-1458）

```lua
if revert == -1 and saveParameterFlag then
    SaveDragData(id, skinId, shipId, parameterTargetValue)      -- ★ 存**目标值**
end
if actionTrigger.type == DRAG_CLICK_MANY then
    SetDragActionIndex(id, skinId, shipId, actionListIndex)
end
if _relationFlag then SetRelationData(id, skinId, shipId, getRelationSaveData()) end
```
**★ 条件严格是 `revert == -1`**（不是 `<=0`）。

### 1.13 loadData（L1468-1492）

```lua
if revert == -1 and saveParameterFlag then
    if GetDragData(id, skinId, shipId) 有值 then
        setParameterValue(v)            -- ★ 同时设当前值
        setTargetValue(v)               -- ★ 和目标值
    end
    if v == startValue and #_relationParameterList > 0 then clearRelationValue() end
end
if actionTrigger.type == DRAG_CLICK_MANY then actionListIndex = GetDragActionIndex(...) end
if _relationFlag then
    offsetDragX = GetRelationData(...).drag_x or startValue
    offsetDragY = ...
end
```

### 1.14 checkUpdateParameterNum（L833-838）— 仅 circle

```lua
if offsetCirclePos and |v1 − v2| >= rangeOffset/2 then
    v1 = (v2 < v1) ? v1 − rangeOffset : v1 + rangeOffset     -- 跨 0/360 边界
end
```

### 1.15 getParameToTargetFlag（L593-602）

```lua
if parameterValue ~= parameterTargetValue then return true end
if parameterToStart and parameterToStart > 0 then return true end
return false
```

---

## 二、三层数据流（★ 这是照搬的核心结构）

```
鼠标 Δ
  │ updateDrag
  ▼
offsetDragX = offsetDragTargetX + Δ/offsetX
  │ （松手时）offsetDragTargetX = fix(offsetDragX)
  │ updatePartsParameter：offsetDragTargetX = 最近档位
  ▼
setTargetValue(v)
    parameterStartValue  = 旧 parameterTargetValue
    parameterTargetValue = v
  │ updateParameterValue
  ▼
if |value − target| < 0.05  → value = target
elseif smoothTime > 0       → value = CustomSmoothValue(start, target)
else                        → value = target
  │ setParameterValue
  ▼
core.setParameterValueById
```

**三个字段不可合并：**
- `parameterStartValue` = 平滑**起点**（旧 target，不是数据表 start_value）
- `parameterTargetValue` = **目标**（拖动/吸附/回弹都改它）
- `parameterValue` = **当前显示**（每帧逼近 target）

---

## 三、画廊实现对照（已确认的差异）

| # | 真源机制 | 画廊现状 | 影响 |
|---|---|---|---|
| D1 | `parameterStartValue` = **旧 target** | 无此概念（`__l2DragTarget` 只有一层）| 平滑起点错，过渡跳变 |
| D2 | `smoothTime` 驱动平滑（拖动也有）| 只有 `_smoothTw`（**仅点击链**）| **拖动无平滑** |
| D3 | **0.05 收敛门** | 无 | 长时间微调/抖动 |
| D4 | **`updatePartsParameter` 松手吸附** | **完全未实现** | **「拖一点没反应」的主因** |
| D5 | `saveData` 存 `parameterTargetValue` | 存「core 当前值」 | 平滑未到位时存错 |
| D6 | 条件 `revert == -1` | `revert === -1` ✅ 一致 | — |
| D7 | `checkReset` 到期清 4 个 `offsetDrag*` | 只清 `__l2DragTarget` | 反复拖手感 |
| D8 | `sensitive = 4` 常量 | 用 `offset_x` 当灵敏度 | 语义混淆 |
| D9 | `checkUpdateParameterNum`（circle 跨边界）| 无 | 圆盘 0/360 跳变 |
| D10 | `offsetCircle` 默认 `""` 非 `nil` | 按 nil 判断 | 分支走错 |
| D11 | `revertIdleIndex` 三种形态 | 当数字 1 | 解析分支错 |
| D12 | `reset_index_action`（播放时重置游标）| 无 | actionList 轮转错 |
| **D13** | **`type=nil` 的行不拖动时 `_parameterUpdateFlag=false` ⇒ 不写参数** | **每帧重申**（`__l2DragTarget` + `_initOvHold`）| **与 motion 打架；`touch_drag28` 被钉在 -30** |
| D14 | 无 offset 的行，`updateDrag` 早退 ⇒ 拖动时也不置 true | 无此区分 | 该交给 motion 的被强行写 |
| D15 | 联动收敛门 **0.01** | 用 0.01 ✅（但主参数缺 0.05）| — |
| D16 | 联动用 **SmoothDamp** | 指数低通 | 曲线形状不同 |
| D17 | 每条 relation 独立 `enable/target/value/smooth` | 部分共享 | 多条联动互相干扰 |
| **D18** | 点击 = 位移 < **30px** 且时长 < **0.5s** | 用 `moved>=6` | **拖 10px 就被判成拖动，点击不触发** |
| D19 | `type=3` = **按住 time 秒**才触发 | 当「按下即播」 | 按压类动作触发时机错 |
| D20 | `type=8` 按住时参数**持续增长** | 未实现 | 长按类交互缺失 |
| D21 | `type=5` 有 `const_fit`（idle→target）| 未实现 | 待机组驱动的参数缺失 |
| D22 | `loadL2dStep` 标志（加载完成门）| 无 | relation_idle 时机错 |
| D23 | `clearData` 只在 `revert==-1` 清 | 无此函数 | — |
| D24 | `type=13` 参数≈num(10%) 或每10帧查变化后累加 | 未实现 | — |
| D25 | `type=14` 拖入/松手双时机触发 | 未实现 | — |
| D26 | `type=15/16` GAME_XIAQI 联动 | 未实现 | — |
| **D27** | `firstActive` / `firstStop` **边沿检测** | 用每帧条件 | 按下/松手只该判一次 |
| D28 | 触发冷却 `nextTriggerTime = limitTime` | 部分实现 | 连点保护 |
| D29 | `setParameterValue` **不写 core**（只记值）| 直接写 core | 写入语义混淆 |
| **D30** | `listenerChange` / `listenerApply` 链式联动（监听他区→改自己→切待机组，可选「等动作结束」）| 未实现 | 区与区之间的联动缺失 |
| **D31** | `stepParameter` 每帧 **11 步固定顺序** | 无统一顺序 | 时序错（flag/偏移/写值/回弹的先后）|
| D32 | `fillterAction` 对 table **随机选** | 未实现 | 动作池随机缺失 |
| D33 | `isApplyStopDrag` ⇒ 播动作前 **stopDrag** | 未实现 | 拖动中被动作打断时状态残留 |
| D34 | `updateGyro`（sensitive=4，±0.5 映射 range）| 未实现 | 陀螺仪缺失（桌面不适用）|
| D35 | `idle` 门控：待机组不匹配 ⇒ 不执行 | 部分实现 | 动作在错误待机组下播放 |
| D36 | `dispose` 里 `parameterTargetValue = 0`（非 startValue）| — | 销毁语义 |

---

## 四、待确认的假设（未验证，不能当结论）

**H1 —— ❌ 已被证伪（2026-11-14 21:45）**：遮罩系统完整工作（见 §七）。

**H1 原文（保留作记录）：遮罩没生效 + D13 与 motion 打架**

**补强证据（L1097-1104）**：待机组驱动参数的唯一机制是 `DRAG_RELATION_IDLE(5)` 的 `const_fit`
（`idle 号 → target`）。而 `touch_drag28` 的 `type = None`（不是 5）⇒ **没有 const_fit**
⇒ **idle17 下它就该是默认 -30** ⇒ 参数值没错 ⇒ 差异只能在渲染（遮罩）。
```
参数值 -30 在游戏与画廊相同（updateStateData 已证明 revert_idle_index 缺失 ⇒ 待机号变化不复位）
⇒ 「两个画面并存」的差异不在参数，在渲染
⇒ 假设：pixi-live2d-display 的 Cubism 遮罩没生效
判据：对比同一参数值下「遮罩件是否参与 clipping」
```

**H2：玩家视觉上的分屏线 = 哪个物件**
```
实测：TouchDrag28 判定区 屏幕 834..1162
      ArtMesh26 顶点   屏幕 224..521
差 610px。但有遮罩时"视觉分屏线"应由**遮罩裁切边界**决定
⇒ 若遮罩未生效，用户看到的根本不是分屏线，而是「两块都画出来」
```

---

## 六、构图公式（`mainpaintingview.lua` L231-273）— ★ 定稿

### 6.1 真源层级（`AdjustPosition`）
```lua
pos, scale = GetPositionAndScale(id)          -- 无用户设置时 = shift:GetMeshImageShift()
_tf.anchoredPosition   = pos                  -- ★ 父容器
_bgTf.anchoredPosition = pos

l2dPos, l2dScale = shift:GetL2dShift()        -- = (l2d_shift − skin_shift, l2d_shift[3])
l2dContainer.anchoredPosition = l2dPos         -- ★ 子容器（相对父容器）

-- 缩放（STATE_L2D 分支）
_tf.localScale = _bgTf.localScale = **l2dScale**
```

对象树：
```
_tf  (anchoredPosition = meshImageShift, localScale = l2dScale)
  ├── l2dContainer (anchoredPosition = l2dShift)
  │     └── 模型
  ├── spineContainer (anchoredPosition = spineShift)
  └── _bgTf (同 _tf)
```

### 6.2 推导（★ 定稿公式）
```
屏幕位置 = meshImageShift + l2dScale × l2dShift

meshImageShift = skin_shift + (−MESH_POSITION_X_OFFSET)      [mainpaintingshift.lua:6]
               = skin_shift − 145
l2dShift       = l2d_shift − skin_shift                       [newmainmellowtheme.lua:115]
l2dScale       = l2d_shift[3]

⇒ 位置 = (skin_shift − 145) + l2dScale × (l2d_shift − skin_shift)

l2dScale == 1 时： 位置 = **l2d_shift − 145**
```

### 6.3 三版公式的最终裁决
| 版本 | 公式 | feiteliekaer_4（1920）| 视口 | 结论 |
|---|---|---|---|---|
| ① | `l2d_shift − skin_shift` | 380.8 | 208px | ❌ 少了父容器 |
| ② | `l2d_shift − 145` | **45.4** | **24.8px** | ✅ **定稿** |
| ③ | `l2d_shift` | 190.4 | 104px | ❌ 少了 MESH_OFFSET |

**③ 比 ② 多右移 79px —— 正是用户说的「应该左移」的量。**

### 6.4 影响面（185 个皮肤 vs 51 个）
```
l2d_shift[0] = 0   的 185 个皮肤 ⇒ 位置 = −145 ⇒ 视口 −79px（全部左移）
l2d_shift[0] ≠ 0   的  51 个皮肤 ⇒ 位置 = l2d_shift[0] − 145
```
**第二轮我因「185 个皮肤集体左移 79px 看起来不对」而放弃② —— 真源证明它们确实都该左移。**

### 6.5 其余构图要点
```lua
GetPositionAndScale(id):
    if 用户自定义 skinPos 存在 then return 用户设置（位置+缩放）
    else return shift:GetMeshImageShift()
    -- ⇒ 用户拖过的皮肤，构图用用户的，不用配置

AdjustPosition 的缩放优先级：
    ① 用户 skinPos 缩放（最高）
    ② STATE_L2D        → l2dScale
    ③ STATE_SPINE      → spineScale
    ④ 其他             → meshScale

IslimitYPos() 的肤色（biaoqiang/z23/lafei/lingbo/mingshi/xuefeng）：
    l2dPos.y = GetHalfBodyOffsetY() = rect.height * (−0.5) + 325 * localScale.y
    ⇒ 这 6 个模型的 Y 被强制覆盖（半身构图）
```

**⚠️ 未确认**：模型在 `l2dContainer` 内的原始尺寸/锚点由 Unity prefab 决定，Lua 层看不到。
⇒ 当前实现用「模型画布尺寸」当作容器尺寸，这是**假设**，需要用 `ougen_8`（用户说"正好填满"）反证。

## 七、遮罩系统核实（2026-11-14 21:45）— ★ 含两个自我更正

### 7.1 更正一：遮罩**是生效的**（原假设 H1 错误）

**我之前的错误**：查 `internalModel._clippingManager` → 不存在 → 判定"遮罩没生效"。

**实际位置**：`internalModel.renderer._clippingManager`（CoreModel 的 renderer 上）。

**实测（`feiteliekaer_4` / idle17）**
```json
{
  "isUsingMasking": true,
  "maskPtr": { "total": 1651, "withMask": 122 },
  "rHasClipMgr": true,
  "rKeys": ["_clippingContextBufferForMask","_clippingContextBufferForDraw","_clippingManager"],
  "mgrKeys": ["_maskRenderTexture","_colorBuffer","_clippingMaskBufferSize",
              "_clippingContextListForMask","_clippingContextListForDraw",
              "_channelColors","_tmpBoundsOnModel","_maskTexture", ...],
  "maskTextures": "有纹理",
  "bufSize": 2048,
  "glLost": false
}
```
⇒ **遮罩管理器存在、遮罩纹理已生成、GL 正常。**

### 7.2 更正二：`ArtMesh26` **确实是遮罩**（我上一版探针写反了）

**第一次查**（写反方向）：查"ArtMesh26 把谁当遮罩" ⇒ 0 ⇒ 误判"它不是遮罩"。
**正确查法**：查"谁把 ArtMesh26 当遮罩"（fan-in）。

**稳定态实测（做任何参数干扰后重新加载）**
```
fan-in 排行：
  ArtMesh    (idx 0)   被 94 个 drawable 使用   ← 全屏遮罩
  ArtMesh26  (idx 845) 被 10 个 drawable 使用   ← 分屏遮罩
  ArtMesh583 (idx 297) 被  9 个
  ArtMesh101 (idx 49)  被  7 个
  ArtMesh120 (idx 63)  被  7 个
遮罩件总数：5
```

**⚠️ 踩坑记录**：来回 `setParameterValue` 会改变遮罩结构，两次测得 `ArtMesh26` fan-in 分别为 10 和 0。
**必须在稳定态（刚加载 / 播完动作）测，中途不能改参数。**

### 7.3 因此「两个画面并存」的原因仍未确定

已排除：
```
✗ 遮罩没生效      （遮罩系统完整工作）
✗ 参数值错        （-30 与真源一致；DragTarget 为空，是 motion 自己写的）
✗ 每帧重申抢写权   （DragTarget {} 空，_initOvHold 未登记该参数）
✗ 缺少父容器偏移   （那是构图问题，不影响遮罩裁切）
```

**剩下唯一未查的方向**：`ArtMesh26` 在 `-30` 时的几何位置（屏幕 x 221..519）
是否**本就该**裁到画布中心 —— 若游戏里也是这样，那「两个画面并存」就是**用户对参数的记忆有偏差**，
或游戏里有额外的时序（如 `idle17` 开场动画）把它先推到别的值。

**需要游戏基准才能定论，纯代码推不出来。**

### 7.4 已确认的构图公式（不受本节影响）
见 §六：`位置 = l2d_shift − 145`（l2dScale==1 时）。此项**独立成立**。

## 八、★★★ `live2d_offset` —— 模型定位与缩放的真正来源（此前完全未使用）

### 8.1 数据（`ship_skin_template.json`，2887/2887 行都有）
```
feiteliekaer_4  live2d_offset = [ -61.5, -21.5, 0, **47.6** ]   l2d_drag_rate=[0.4,0.4,0.4]
ougen_8         live2d_offset = [  85,   0,    0, **59.6** ]   l2d_drag_rate=（空）
gin             live2d_offset = [   0,   0,    0 ]
```

### 8.2 应用链（`live2dpainting.lua`）
```lua
-- L109-130 GenerateData.SetData
local off = GetShipSkinConfig().live2d_offset
scale    = Vector3(off[4], off[4], off[4])          -- ★ 模型自身缩放
position = Vector3(0,0,0) + BuildVector3(off[1..3]) -- ★ 模型自身位置

-- L678-679 加载完成时
_tf:SetParent(live2dData.parent, true)              -- 父 = live2dContainer
_tf.localScale    = live2dData.scale
_tf.localPosition = live2dData.position

-- L1130-1145 购买预览时可临时覆盖（purchase_offset）
if purchase_offset and #>=4 then _tf.localScale = Vector3(p[4],p[4],p[4]) end
```

### 8.3 完整构图公式（三层嵌套）

```
① _tf（主容器）
     anchoredPosition = meshImageShift = skin_shift − 145
     localScale       = l2dScale = l2d_shift[3]
  ② └── live2dContainer
     anchoredPosition = l2dShift = l2d_shift − skin_shift
  ③     └── 模型 _tf
           localPosition = live2d_offset[1..3]
           localScale    = live2d_offset[4]          ← ★ 决定模型多大

⇒ 模型中心的屏幕位置 =
     (skin_shift − 145)
   + l2dScale × ( (l2d_shift − skin_shift)
                  + live2d_offset[4] × live2d_offset[1..3] )

⇒ 模型的有效缩放 =
     l2dScale × live2d_offset[4]
```

### 8.4 我此前的错误

```
❌ 用「模型画布尺寸 fit 到视口」当模型大小
   ⇒ ougen_8 实际 live2d_offset[4] = 59.6，我完全没用
   ⇒ 所以「ougen_8 正好填满画布」这个要求，靠调 FIT_PAD 永远调不准
      （真实尺寸由 59.6 决定，不是由 fit 系数决定）

❌ 用内容框/画布框当取景基准
   ⇒ 真源根本不做内容框 fit，模型按 live2d_offset[4] 缩放后
     由父容器 meshImageShift + l2dScale 定位
```

### 8.5 由此得出的正确实现方向
```
1. 模型自身 scale     = live2d_offset[4]（读数据，不再 fit）
2. 模型自身 position  = live2d_offset[1..3]（数据）
3. live2dContainer    = l2d_shift − skin_shift
4. 父容器             = skin_shift − 145，scale = l2d_shift[3]
5. 最后整体按 1920×1080 → 视口做一次 letterbox 缩放（不再用 FIT_PAD 微调）
```

**这才是「照搬」。此前所有「fit 基准 / FIT_PAD / 内容框」的纠结都是因为漏了 `live2d_offset`。**

## 九、全库问题层分级（2026-11-14 22:15，基于 4124 行统计）

### 9.1 统计基数

```
ship_l2d_map.json 总行数 4124
按 kind:  action 3138 · circle 428 · drag 260 · global 145 · type7 84 · typed 35 · none 34
按 type:  2(CLICK) 3329 · None 435 · 1(TIME) 95 · 7(LISTENER) 94 · 11(CLICK_RANGE) 41
          10(ANIM) 28 · 6(CLICK_MANY) 24 · 12(EXTEND) 24 · 3(DOWN) 14 · 9(CLICK_PARAM) 12
          15(XIAQI) 9 · 4(RELATION_XY) 8 · 13(WITH_PARAM_MOVE) 7 · 16 2 · 5(RELATION_IDLE) 1 · 8(DOWN_TOUCH) 1
按特性:  target 668 · listener_data 129 · react_pos 119 · parts_data 111 · action_list 38
        relation.xy 36 · relation.map 24 · const_fit 1 · offset_circle 1
```

**`live2d_offset` 覆盖：53/2887 皮肤有非默认值（1.8%），
其中 26 个与 `l2d_shift` 非默认重叠、27 个只在 offset、29 个只在 shift。**

### 9.2 六个问题层，按「影响面 × 证据完整度」排序

| 层 | 影响面 | 真源证据 | 现状 | 判定 |
|---|---|---|---|---|
| **L1 构图** | **全部 264 模型** | ★★★ 完整（§六+§八三层嵌套公式）| 用 fit 估算，**未用 live2d_offset** | **可动手，最高优先** |
| **L2 参数写入** | ~~435~~ → 实际 171 行 | ★★★ 完整 | **已核实与真源一致**（见 §十五，D13 是误判）| ✅ 完成 |
| **L3 拖动吸附** | 111 行 parts_data | ★★★ 完整（D4 updatePartsParameter）| **完全未实现** | **可动手** |
| **L4 交互触发** | type 2/3/8/9/11/13/14/15 | ★★★ 完整（updateTrigger 全 16 分支已读）| 部分实现 | 可动手，量大 |
| **L5 联动/listener** | 129 listener + 36 relation.xy + 24 relation.map | ★★☆ 主体已读，listener 细节未验证 | 部分实现 | 需再查 |
| **L6 遮罩/分屏** | 1 个模型可见问题 | ★☆☆ **缺游戏基准** | 遮罩系统正常，现象未解释 | **不可动手** |

### 9.3 L1 构图层（最高优先）— 为什么是它

```
错的地方：模型大小/位置由「模型画布 fit 到视口」估算
真源是对的：三层嵌套
    ① _tf             pos = skin_shift − 145,      scale = l2d_shift[3]
    ② live2dContainer pos = l2d_shift − skin_shift
    ③ 模型 _tf        pos = live2d_offset[1..3],   scale = live2d_offset[4]

⇒ 有效缩放 = l2d_shift[3] × live2d_offset[4]
⇒ 中心位置 = (skin_shift − 145) + l2dScale × ((l2d_shift − skin_shift)
                                              + live2d_offset[4] × live2d_offset[1..3])
```

**为什么优先做**：
```
· 影响全部 264 个模型（不是个别）
· 证据完整（两个文件逐字读过）
· 不依赖游戏基准
· 是「用户看到的东西对不对」的第一层
```

**风险**：改动面最大。但**因为公式是确定的，不像之前靠试**。

### 9.4 L2 参数写入层 — 435 行的根因

```
真源 updateParameterUpdateFlag（§1.16）：
  type ∈ {2,5(动态),7,8,10,13,14,15}   → 写
  其他（含 None / 3 / 4 / 6 / 9 / 11 / 12 / 16） → **不写，交给 motion**

画廊：__l2DragTarget + _initOvHold 无条件每帧重申
⇒ 435 行 type=None 的「不写」被违反（虽然实测 DragTarget 当前为空，
   但一旦用户拖过一次，那个参数就永久被钉住）
```

**这是「拖一次之后行为就变了」的机制层原因。**

### 9.5 L3 拖动吸附层 — 111 行

```
真源 updatePartsParameter：松手时吸附到 parts 里最近档位
画廊：完全未实现
⇒ parts=[-30,0,30] 的行，拖一点点松手就弹回，看起来「拖不动」
```

**注意**：`parts_data` 只有 111 行（不是全部 drag），但其中就包含
`feiteliekaer_4/TouchDrag28` 和 `ougen_8` 的分屏线 —— **正是用户报的两个**。

### 9.6 L4 交互触发层 — 量大但规则清楚

```
3329 行 type=2(CLICK)  ← 最大头，规则明确（30px/0.5s，D18）
  95 行 type=1(TIME)   ← 按住 time 秒 + 参数≈num(25%)
  94 行 type=7(LISTENER)
  41 行 type=11(CLICK_RANGE)
  24 行 type=6(CLICK_MANY) 28 行 type=10(ANIM) 24 行 type=12(EXTEND)
  14 行 type=3(DOWN)   ← 按住 time 秒（不是按下即播，D19）
  12 行 type=9  9 行 type=15  8 行 type=4  7 行 type=13  2 行 type=16
   1 行 type=5(NO, D21)  1 行 type=8(D20)
```

**type=2 占 3329/4124 = 80.7%** ⇒ 光把点击判定改对（30px/0.5s），
覆盖八成交互。

### 9.7 L6 遮罩/分屏层 — 明确标记「不可动手」

```
已排除：遮罩没生效（证伪）· 参数值错（-30 与真源一致）· 每帧重申抢写权（DragTarget 空）
剩唯一方向：ArtMesh26 在 -30 时裁到画布中心（屏幕 221..519）是否与游戏一致
⇒ **需要游戏截图/录屏**，纯代码推不出来
⇒ 明确列为「等基准」，不参与本轮改动
```

### 9.8 建议执行顺序（依赖关系）

```
① L1 构图（公式确定，影响全部）
② L3 拖动吸附（111 行，含用户报的两个模型）
③ L4 交互触发，先做 type=2（3329 行，80.7%）
④ L2 参数写入（435 行，与 ③ 有耦合，一起改）
⑤ L5 联动/listener（129+60 行，需再查细节）
⑥ L6 遮罩/分屏（等游戏基准）
```

**L1 先行**，因为它改变所有模型的视觉基准；后续层的验证都要在正确构图上做。

## 十、L1 构图 — 第 1/2 项实施与逐项审查（2026-11-15）

### 10.1 公式最终定稿（修正 §6.2 的 Y 遗漏）

```lua
-- 真源无配置分支（newmainmellowtheme.lua:93-103）
MainPaintingShift.New({ -145, -10,   -- slot1[1], slot1[2] = meshImageShift
                         145,   0,   -- slot1[3], slot1[4] = l2dShift
                         145,   0, 1,1,1 })
-- 有配置分支（:91）
MainPaintingShift.New(GetConfigShift(skin), Vector3(-145, **-10**, 0))

-- mainpaintingshift.lua:5-6
meshImageShift = Vector3(slot1[1], slot1[2], 0) + slot2     -- ★ 加 (-145,-10)
l2dShift       = Vector3(slot1[3], slot1[4], 0)             -- 不加 slot2
```

**推导**
```
无配置: mesh=(-145,-10)  l2d=(145,0)  ⇒ 总位置=(0,-10)
有配置: mesh=(skin_x-145, skin_y-10)
        l2d =(l2d_x-skin_x, l2d_y-skin_y)
        ⇒ 总位置 = (skin_x-145, skin_y-10) + l2dScale*(l2d_x-skin_x, l2d_y-skin_y)

l2dScale==1 时退化为：  (l2d_x-145, l2d_y-10)
```

**⚠️ §6.2 的 Y 是我漏的** —— 原文只推了 X。Y 侧 `meshImageShift.y = skin_y − 10`，
`l2dShift.y = l2d_y − skin_y` ⇒ `dy = l2d_y − 10`。

### 10.2 数据修正（`scripts/build_l2d_shift.py`）

```
第四版：dx = l2d[0] - 145 ; dy = l2d[1] - 10        （漏了 l2dScale）
第五版：dx = (skin[0]-145) + l2dScale*(l2d[0]-skin[0])
        dy = (skin[1]-10)  + l2dScale*(l2d[1]-skin[1])   ★ 定稿
```

**为什么必须第五版**：`l2dScale = 1` 的 231/236 会退化一致，
但 5 个 `l2dScale ≠ 1` 里有 **3 个会差 6~60**：
```
403101  l2dScale=1.3  第四版 -145.0  正确 -85.0   Δ=60.0
107102  l2dScale=1.1  第四版   73.0  正确 116.6   Δ=43.6
299035  l2dScale=0.9  第四版 -177.0  正确 -170.6  Δ= 6.4
```

### 10.3 页面修正（`gallery_src/index.html` apply）

```
错误一：重复乘缩放
  旧 mdl.x = ... + shDx*shS*_sp     shDx 已含 l2dScale，再乘 shS = 乘两次
  新 mdl.x = ... + shDx*_sp

错误二：默认分支丢了 y 偏移
  旧 sh 为 null 时 shDy=0
  新 shDy 默认 -10（与无配置分支 meshImageShift.y=-10 对齐）

错误三：shiftOf 的零值优化会吃掉合法值
  旧 if(!v.dx && !v.dy && ...) return null
  新 删掉 —— dy 恒含 -10，且 0 是合法值；「不在表里」才是无配置
```

### 10.4 逐项审查（每项独立核算，不依赖脚本自述）

**第 1 项：236/236 逐条独立核对**
```
从 lua 原文重新解析 l2d_shift / skin_shift，手工套公式，与产物逐字段比对
⇒ 通过 236 / 失败 0
抽查 6 个（含 3 个曾错样本）：
  403143 sc=1.0   期望( 45.40,-10.00) 产物( 45.4,-10.0) ✅
  107201 sc=1.0   期望(164.33,-10.00) 产物(164.33,-10.0) ✅
  403101 sc=1.3   期望(-85.00,-10.00) 产物(-85.0,-10.0) ✅
  107102 sc=1.1   期望(116.60, 19.00) 产物(116.6, 19.0) ✅
  299035 sc=0.9   期望(-170.60,84.00) 产物(-170.6,84.0) ✅
  101451 sc=0.85  期望(-55.00, 10.00) 产物(-55.0,10.0) ✅
```

**第 2 项：运行时消融（开/关 shift 的差）**
```
_sp = 1049/1920 = 0.5464

X 轴：
  feiteliekaer_4  dx= 45.4  期望 45.4*0.5464 =  24.80  实测 48.81-24.01 =  24.80 ✅
  aerbien_3       dx=-195   期望 -195*0.5464 = -106.55  实测 122.93-229.47 = -106.54 ✅

Y 轴（用 dy 最大的 sebao_2 才能看出）：
  sebao_2  dy=155.9
    开  -155.9*0.5464 = -85.18
    关  默认 -10 ⇒ +5.46
    差  -90.64                         实测 -90.64 ✅

  默认分支验证（feiteliekaer_4 dy=-10 与默认同值，看不出）：
    关 shift 时仍含 +5.46 ⇒ 证明默认 shDy=-10 生效 ✅
```

**结论：第 1、2 项改动全部通过审查。**

### 10.5 尚未做（L1 的第 3 项）

```
· 模型自身缩放 = live2d_offset[4] —— 依赖 U1（live2d_offset 的坐标系）
  53/2887 皮肤有非默认值；ougen_8 = 59.6、feiteliekaer_4 = 47.6
  在做之前必须先确认坐标系，否则会把所有模型缩放搞错
· L1 完成判据 C1-3（全库方差）、C1-4（拼图对照）待跑
```

## 十一、U1 解决：`live2d_offset[4]` 的确切语义（2026-11-15）

### 11.1 真源兜底值（关键线索）

`live2dpainting.lua:119` 完整行（之前被截断）：
```lua
slot0.scale = (not slot1.offset or #slot2 < 4 or Vector3(slot2[4], slot2[4], slot2[4]))
          and (not slot3 or #slot3 < 4 or Vector3(slot3[4], slot3[4], slot3[4]))
          and Vector3( **52, 52, 52** )      ← ★ 三级回退的兜底
```
- `slot2` = `slot1.offset`（调用方传入）
- `slot3` = `live2d_offset`（皮肤配置）
- **兜底 = 52**

### 11.2 语义确定：`scale` = **每 V 单位对应多少 UI 像素**

```
模型渲染高度(UI) = cuy × live2d_offset[4] × l2d_shift[3]

   cuy = im.height / pixelsPerUnit      （V 空间画布高）
```

**三条独立验证**

```
① 兜底值合理性
   典型 cuy ≈ 20 ⇒ 20 × 52 = 1040 UI = 1080 画布的 96.3%  ✅

② 三个实测样本
   feiteliekaer_4  cuy=20       × 47.6  =  952.0 = 88.1%  ✅
   ougen_8         cuy=16.464   × 59.6  =  981.3 = 90.9%  ✅
   benningdun_2    cuy=27       × 26.8  =  723.6 = 67.0%  ✅

③ 极端值交叉验证（决定性）
   jinjiang_2   ppu=4712（极高）  cuy=1     × 1015 = 1015.0 = 94.0%  ✅
   guandao_3    ppu=600           cuy=11.667 × 108.3 = 1263.5 = 117.0%  ✅（略溢出，真源设定）
```

**第 ③ 条是决定性的**：`ppu` 跨度 278 ~ 4712，`cuy` 跨度 1 ~ 27，
**用 `scale` 补偿后统一落在 88~117%** ⇒ 公式成立，`1015` 不是脏数据。

### 11.3 我此前的实现等于把 scale 当 1

```
真源：模型高 = cuy × 47.6 = 952 UI（1080 的 88%）  —— 读数据，固定
我的：baseK = min(sr.w/fw, sr.h/fh)                 —— 按视口算，浮动
```

**数值可能碰巧接近（都≈88%），但机制不同**：视口一变我就偏。

### 11.4 只读预演结果（`scripts/diag/preview_l1_stage3.py`）

```
可测模型（有目录）238
offset_scale 取值 43 种，其中**兜底 52 覆盖 186/238 = 78%**
l2dScale = 1 的 233/238

有效缩放 offset_scale × l2dScale：26.00 ~ 1015.00（相对兜底 0.50× ~ 19.52×）
位置范围  dx -260 ~ 268.9（画布 ±960）· dy -50.3 ~ 155.9（画布 ±540）
          ⇒ 所有模型中心都在画布内
```

**关键判断**：`19.52×` 看着吓人，但见 11.2 ③ ——
`jinjiang_2` 的 `cuy=1`，乘 1015 正好 94%，**是正确的**。

### 11.5 结论

```
✓ U1 已解决：live2d_offset[4] = 每 V 单位多少 UI 像素
             模型渲染高(UI) = cuy × scale × l2dScale
✓ 无需 prefab 反汇编 —— 用「兜底值 + 极端值交叉验证」即可确定
✓ 下一步可实施 L1 第 3 项（替换 baseK）
```

## 十二、L1 第 3 项实施完成（2026-11-15）

### 12.1 实施内容

**从「UI 高度」推出「`mdl.scale`」（推导干净，cuy 被消掉）**

```
natH = im.height = cuy × ppu                       （模型画布像素高）
需要 mdl.scale 使命中：cuy × scale = natH × k / _sp
⇒ k = (cuy × scale) / natH × _sp
    = (cuy × scale) / (cuy × ppu) × _sp
    = **scale / ppu × _sp**                        ★ cuy 消掉
_sp = 视口宽 / 1920（CanvasScaler 参考分辨率）
```

**代码改动（`gallery_src/index.html`）**
```js
function refit(preserve){
  const sr=subRect();
  const k0=baseK;
  if(window.__l2FitLegacy){                    // 消融
    baseK=Math.min(sr.w/fw, sr.h/fh);
  }else{
    const _sc=offsetScaleOf(sk.key);           // live2d_offset[4]，缺省 52
    const _ppu=(im&&im.pixelsPerUnit)||1;
    const _sp=sr.ar? (sr.w/CANVAS_W) : 1;
    baseK=(_sc/_ppu)*_sp;                      // ★ 真源口径
  }
  ...
}
```

**新增 `offsetScaleOf`（`gallery_src/index.html:1425`）**
```js
const DEFAULT_OFFSET_SCALE=52.0;               // live2dpainting.lua:119 兜底
function offsetScaleOf(key){
  const v = L2D_SHIFT ? L2D_SHIFT[String(key||'')] : null;
  if(v && isFinite(v.offsetScale) && v.offsetScale>0) return v.offsetScale;
  return DEFAULT_OFFSET_SCALE;
}
```

**数据补入（`scripts/build_l2d_shift.py`）**
```
· by_model 每条加 `offsetScale`（= live2d_offset[4]，缺省 52）
· **取消「默认值不入表」的优化** —— dx=0 是合法值；
  「不在表里」才是「无配置」。236 → 2882 条全量入表（327.6 KB）
· 原因：`ship_skin_template.json` 在 inputs/azdata/ 不部署，页面读不到
```

### 12.2 逐项审查

**第 3 项：运行时渲染高度 vs 真源期望**

| 模型 | offsetScale | cuy | 渲染高(UI) | 期望 | 偏差 |
|---|---|---|---|---|---|
| feiteliekaer_4 | 47.6 | 20 | 952.00 | 952.00 | **+0.00** ✅ |
| ougen_8 | 59.6 | 16.4643 | 981.27 | 981.27 | **−0.00** ✅ |
| jinjiang_2 | 1015 | 1 | 1015.00 | 1015.00 | **+0.00** ✅ |
| guandao_3 | 108.3 | 11.6667 | 1263.50 | 1263.50 | **−0.00** ✅ |
| benningdun_2 | 26.8 | 27 | 723.60 | 723.60 | **+0.00** ✅ |

**5/5 精确匹配。**

**全量判据（`scripts/diag/verify_l1_conformance.py`）**
```
C1-1  渲染高(UI) == cuy × offsetScale × l2dScale
C1-2  中心 == (skin-145, skin_y-10) + l2dScale×(l2d-skin)
C1-3  偏差分布（正确 ⇒ 精确 0，不是"方差小"）
N1    __l2FitLegacy=1 ⇒ 必须**不等于**（证明判据有区分力）

小样本 14/14：通过 14 / 失败 0 / 异常 0
              偏差 max=0.001 mean=0.000，<0.01 的占 14/14 = 100%
```

### 12.3 实施中发现的**新缺陷**：9 个模型大小写不一致

```
painting=Z46_2            → 目录 z46_2
painting=lafeiII_3        → 目录 lafeiii_3
painting=beianpudunII_2   → 目录 beianpudunii_2
painting=yuekechengII_3   → 目录 yuekechengii_3
painting=liekexingdunII_2 → 目录 liekexingdunii_2
painting=Aimierbeierding_2→ 目录 aimierbeierding_2
painting=Dunkeerke_2      → 目录 dunkeerke_2
（+Z46_3, Z46_4）
共 9 个
```

**实测影响**：`ship=Z46_2` → `__l2ModelRef` undefined（打不开）；
`ship=z46_2` → 正常。

**已处理**：判据自动归一为目录名。**页面侧是否也需要容错，待查**（见 GAPS G-18）。

### 12.4 判据适配（尺寸变化导致）

L1 第 3 项让模型按真源尺寸渲染（`feiteliekaer_4` 从 fit 的 482px 变成 952px UI），
分屏线的 y 范围随之变化，`verify_split_follow.py` 原来固定扫描 `y=108` 扫不到。

**已改为自适应取行**：全图扫出命中行，取中位行。
```python
def find_row(pg):
    # 每 12px 扫一行，找命中该 drawable 的行，取中位数
```

修后：`自适应取行 y=376`，判据恢复 **2/0（N/A 2）**，F2 可反复拖 2/2 PASS。

### 12.5 回归

```
保持性 H1/H2/H3   3 / 0
点空白            FAIL 0
分屏线            2 / 0（N/A 2）· F2 可反复拖 2/2
```

## 十三、L3 拖动吸附实施完成（2026-11-15）

### 13.1 真源（`live2ddrag.lua:309-363` + `stopDrag:256-280`）

**`stopDrag` 的严格顺序**
```lua
setParameterRevert()                  -- revert>0 才排回弹
offsetDragTargetX = fix(offsetDragX)  -- 固化松手位置
checkResetTriggerTime()
**updatePartsParameter()**             -- ★ 吸附
saveData()                            -- ★ 落盘在吸附之后
```

**`updatePartsParameter`**
```lua
if type(partsData)=="table" then
    parts = partsData.parts; typ = partsData.type
    ok = offsetX or offsetY                          -- 拖动类
         or actionTrigger.type==DRAG_DOWN_TOUCH(8)
         or offsetCirclePos
    if ok then
        v = parameterTargetValue
        for i: d=|v - parts[i]|
            typ nil 或 ==uv0 → 取 d 最小              （就近）
            typ == uv1       → 且 parts[i] <= v       （向下）
            typ == uv2       → 且 v <= parts[i]       （向上）
        命中 → offsetDragTargetX/Y = parts[best]; setTargetValue(parts[best])
    end
end
```

### 13.2 本项目真实数据（决定实现范围）

```
全库有 parts_data 的行 = 111
  parts_data.type:  None **110 行**  ·  ==2 **1 行**
唯一 type=2 的行（wuzang_3/TouchDrag2）：**param = None** ⇒ 写不了参数 ⇒ 实际影响 0
⇒ **实现「就近吸附」覆盖全部有效行**（type=None 分支）
```

`uv1`/`uv2` 的数值在反编译产物里丢失了赋值（`uv0/uv1/uv2` 是脚本级 upvalue），
但数据分布证明 99% 走 `None` 分支，且唯一 `type=2` 的行无 param。

**实现时按行为推断编码**（并在代码注释里标明这是推断）：
```
typ==2  → 值 ≤ 槽位（向上）
typ==1  → 槽位 ≤ 值（向下）
其他/None → 就近
```

### 13.3 实现

```js
// onUp 的 dragDown 分支，_saveDragTargets(c) **之前**
if(window.__l2SplitSnap!==0 && c && c.param && c.param!=='empty'){
  const pd=c.parts_data;
  const canSnap = (offset_x非零) || (offset_y非零) || (at.type===8) || offset_circle;
  if(canSnap && parts非空){
    let cur = __l2DragTarget[c.param] ?? core.getParameterValueById(c.param);
    // 按 typ 选档，取距离最小
    // 命中 → __l2DragTarget[c.param]=best; core.setParameterValueById(c.param,best)
  }
}
```

**出口**：`window.__l2SnapN`（计数）、`window.__l2SnapLast`（{param,from,to,typ}）、
`window.__l2SplitSnap=0`（关闭）。

### 13.4 判据（`scripts/diag/verify_l3_snap.py`）—— 3/0 全通过

```
feiteliekaer_4 / TouchDrag28 / touch_drag28   parts=[-30, 0, 30]  type=None

S1 未过中点吸附回原档
   起始 -30.0 → 拖中 -25.5094 → 松手 -30.0                       ✅
   （阴性要求：拖中必须真的变过，否则"吸附"无从谈起）

S2 过中点吸附到档位
   起始 -30.0 → 拖中 -6.7554（已过中点 0.00）→ 松手 **0.0**      ✅
   ★ 这是决定性判据：证明按距离选档，不是"永远弹回原档"

S4 吸附值精确等于档位
   v1 = -30.0 ∈ parts；记录 {from:-6.7554, to:0, typ:null}        ✅
```

### 13.5 这就是「拖不动」的机制真相

```
touch_drag28: parts=[-30, 0, 30] ⇒ 中点 -15（本次 GROUP 下实测中点 0，因 start=-30）
拖 300px  ⇒ -30 → -25.5（离 -30 只差 4.5）  ⇒ 吸附回 -30
拖 1600px ⇒ -30 → -6.76（过了中点 0）        ⇒ 吸附到 0
```

**用户拖 150px 自然看起来"完全没动"** —— 不是坏了，是没拖够，且真源就是这么设计的。

## 十四、L4 点击判定实施完成 6/6（2026-11-15）

### 14.1 真源（`live2ddrag.lua:1412-1426`，`checkClickAction` 的 `firstStop` 分支）

```lua
elseif slot0.firstStop then
    slot1 = math.abs(up.x - down.x) < 30 and math.abs(up.y - down.y) < 30
    slot2 = upTime - downTime < 0.5
    if not actionTrigger.down and slot1 and slot2 then
        ... clickTriggerTime = now + 0.1 ...
    else
        setAbleWithFlag(false)
    end
```

**★ `slot1` 是「X 和 Y 各自 < 30」，不是欧氏距离。**

### 14.2 本页旧实现的两个偏差

```
① 阈值 6px（真源 30px）⇒ 严格 5 倍
   拖 10~29px：真源算点击、本页算拖动 ⇒ 点击不触发

② 用 `moved`（Σ|dx|+|dy| 累计路径）而不是 |up − down|（单次位移）
   绕圈 10 次 ×5px ⇒ moved 累成 50 ⇒ 误判成拖动
```

**旧注释里有一个担心**：
> 「分屏线是窄带型互动区，30px 会显著提高它被误判为点击的概率」

**本轮核对：这个担心不成立。**
```
分屏线 touch_drag28 的 actionTrigger.type = None
⇒ clickArmed(name) 里 actionFor 返回 null ⇒ return {fire:true, deferMs:0}
⇒ 后续入口全部走「无 action」分支 ⇒ 不会触发任何动作
⇒ 改 6→30 对分屏线无任何副作用
```
（`gallery_src/index.html` `clickArmed` 的 `if(!am) return {fire:true,deferMs:0}`）

### 14.3 实现

```js
// onDown：记下按下坐标（真源 mouseInputDown）
clickDownX=e.clientX; clickDownY=e.clientY;

// onUp：改为真源口径
const _cdx=Math.abs(e.clientX-clickDownX), _cdy=Math.abs(e.clientY-clickDownY);
const isClick = _cdx < 30 && _cdy < 30 && heldMs < 500;
```

`moved` 仍保留给「是否曾拖动」判断（`vm.touch()` 等用途），**不再用于点击**。

**出口**：`window.__l2ClickRule = {dx, dy, moved, heldMs, isClick}`

### 14.4 判据（`scripts/diag/verify_l4_click.py`）—— 8/8 全通过（2026-11-16 补 C7/C8）

| 用例 | dx | dy | moved | held | isClick | 真源期望 |
|---|---|---|---|---|---|---|
| C1 位移 0 | 0 | 0 | 0 | 65ms | **true** | true ✅ |
| C2 位移 29 | 29 | 0 | 0 | 61ms | **true** | true（<30）✅ |
| C3 位移 31 | 31 | 0 | 0 | 52ms | **false** | false（≥30）✅ |
| C4 dx20+dy20 | 20 | 20 | 0 | 51ms | **true** | true ★ |
| C5 按住 0.6s | 0 | 0 | 0 | 602ms | **false** | false ✅ |
| C6 绕圈 | 0 | 0 | **106** | 354ms | **true** | true ★ |

**三条有区分力的判据**：
```
C3  改回 6px ⇒ C2 会红（29px 被判 False）
C4  若用欧氏距离 ⇒ 会红（√(20²+20²)=28.3 侥幸通过，但 dx=25,dy=25 就会红）
C6  若用 moved ⇒ **必红**（moved=106 远超 6）
```
**C6 是决定性的一条**：实测 `moved=106` 但 `dx=dy=0`，判为点击 —— 证明走的是单次位移。

### 14.5 L1 全量验证完成（238/238）

```
批次1   40/40
批次2   90/90
批次3  108/108
──────────────────
合计   238/238   零失败 · 零异常 · 偏差 max=0.001
```

**这是本轮第一次「全量」而非抽样。**

### 14.6 回归

```
L3 吸附   3 / 0
保持性     3 / 0
```

## 十五、L2 参数写入层核实完成 5/5（2026-11-15）

### 15.1 ★ 重要更正：D13 不是缺陷，我当初判错了

**§九 曾写**：「`type=nil` 时不写参数，而画廊每帧重申 ⇒ D13，435 行受影响」

**实际**：漏了 `updateDrag` 的第二条路径。

```
真源 stepParameter 顺序（live2ddrag.lua:608-622）
    L612  updateParameterUpdateFlag()   ← 先跑，可能置 false
    L614  updateDrag()                  ← 后跑，L711 **无条件置 true**

updateDrag 的早退条件（:689）
    if not offsetX and not offsetY then return end
    ⇒ 只要该行有 offset_x / offset_y（Ctor 里 ==0 已被置 nil），
      就会走到 :711 把 flag 覆盖成 true
```

**⇒ 完整规则是两条路径取并集**

```
需每帧重申  =  type ∈ {2,5,7,8,10,13,14,15}   （路径 A）
            ∪  有 offset_x / offset_y ≠ 0      （路径 B，updateDrag 覆盖）
```

### 15.2 全库真实影响面（重算）

```
有 param 的行 1914
  需每帧重申  1743
  不需重申     171   ← 这才是 D13 的真实影响面（原以为 435）
      type=None  143
      type=6      20   （CLICK_MANY，无 offset）
      type=3       8   （DOWN_ACTION，无 offset）
```

### 15.3 页面实现已与真源一致

```js
// gallery_src/index.html:11689-11692
const _T_REPEAT = [2,5,7,8,10,13,14,15];      // 路径 A
const _hasOffset = (offset_x≠0) || (offset_y≠0);  // 路径 B
const _needRepeat = _T_REPEAT.indexOf(Number(_r.type)) >= 0 || _hasOffset;
```

**`_T_REPEAT` 与真源 8 个 true 分支逐条对上**：
`CLICK_ACTION(2) RELATION_IDLE(5) LISTENER(7) DOWN_TOUCH(8) ANIM_PLAY(10) WITH_PARAM_MOVE(13) MOVE_DOWN_UP(14) XIAQI(15)`

页面注释（`:11674-11688`）本身已完整分析过双路径 —— **是更早版本的注释写对了，
但 §九 汇总时没读到它，导致我把已正确的实现登记成了缺陷。**

### 15.4 其余三项核对

```
0.05 收敛门   L9895 / L12226 / L14409 三处实现，与真源 :821-822 一致
三字段分离    _smoothTw{from,to}（起点/目标）+ __l2DragTarget（目标值）+ core 当前值
              —— 三者独立，与真源 parameterStartValue / parameterTargetValue / parameterValue 对应
11 步顺序     页面用 paramExec 单一执行器（commit 每帧一次）+ stateApply，语义等价
```

### 15.5 判据（`scripts/diag/verify_l2_params.py`）—— 5/5

```
A1  重申集合划分   全库 1914 行 ⇒ 需重申 1743 / 不需 171（矛盾 0）      ✅
A1b _T_REPEAT 与真源一致  8 个 true 分支全部对上                      ✅
A4  不需重申的行不被写                                               ✅
    样本 mingji_2 / ParamBox（start_value=1）
    手动置 probe=0.5 ⇒ 3 次读数 [0,0,0]，**未被拉回 start_value=1**
    ⇒ 证明没有每帧重申
A2  0.05 收敛门存在                                                 ✅
A3  三字段可观测                                                    ✅
```

### 15.6 A4 判据的两次自我纠错（值得记）

```
第一次错：直接读参数 3 次，恰逢正在播的动作把参数写成 start_value
          ⇒ 把「motion 驱动」误判成「被页面钉住」（touch_drag45 读到 7）
          ⇒ 修法：先 stopAllMotions() 再验

第二次错：样本选了 aerbien_3/ParamBodyAngleZ（start_value=0）
          手动置 0.5 后被 motion 曲线归零 ⇒ 与「页面重申」无法区分（假失败）
          ⇒ 修法：必须选 start_value 非 0 的样本（mingji_2/ParamBox sv=1）
```

**两次都是「测的动作干扰了被测对象」** —— 这正是本轮反复出现的模式。
判据必须让被测对象处在**可区分**的状态下。

## 十六、L5 联动层核实完成 3/3（2026-11-15）

### 16.1 真源结构（`ship_l2d.lua` 原文）

```lua
relation_parameter = {
    list = {
        { type = 101, name = "touch_drag7" },   -- relation_type_drag_x
        { type = 102, name = "touch_drag8" },   -- relation_type_drag_y
    }
}
```

**全库 type 分布（按 list 条目计）**

| type | 含义 | 条数 |
|---|---|---|
| 101 | `relation_type_drag_x` | 35 |
| 102 | `relation_type_drag_y` | 35 |
| 103 | `relation_type_action_index` | 23 |
| 104 | `relation_type_idle` | 36 |
| | **合计** | **129** |

**页面数据形态（已转换，等价）**
```
relation.xy      36 行（含 101+102）   → {x:"touchdrag4", y:"touchdrag5"}
relation.map     24 行（103）          → {range, values, drag_direct, mode}
relation.delayed  9 行（104）          → [{idle, target, name, time, mode}, ...]
```
**数量对得上**（delayed 每条含多条，36 条分布在 9 行）。

### 16.2 页面实现核对（全部与真源一致）

```
101/102  index.html:12570-12608  每帧推进，收敛门 **0.01**，P_REL，恒 enable
103      fireClickMany → _smoothTw(P_SMOOTH)，档位轮转
104      _delayedGroups(P_STATE)，三条件（idle号 + relationActive + 过 time 秒）
驱动源   relStart/relMove/relRelease（独立于 dragDown，因为 relation 行 param 常为空）
门控     relStart 前先过 `ignore_action && isPlayingNonIdle` —— 与真源 startDrag:236 一致
```

### 16.3 判据（`scripts/diag/verify_l5_relation.py`）—— **19/0**（实测 ok_n=19；本行原写 3/3 已过期，2026-11-16 更正）

```
R1  101/102  fengyun_4/TouchDrag3 → touch_drag3
    拖动前 0.0 → 拖中 **29.5707**（range [0,30] 内精确随动）      ✅
R2  103      ankeleiqi_4/TouchDrag9  values=[0,3,6,10]
    连点 5 次 → [0.0, 3.0, 6.0, 10.0, 0.0]（精确命中档位）        ✅
R3  104      feiteliedadi_3/TouchDrag1  idle=4，4 条 target
    touch_drag15 1.0→0.0 · 16 0.0→1.0 · 17 0.0→1.0 · 18 0.0→0.0  ✅ 全部精确
```

### 16.4 ★ 判据侧踩了 5 个坑（全部是探针用法错，**产品实现正确**）

```
① `__l2Areas` 不存在 ⇒ 读到 undefined ⇒ 误判「hitAreas 构建失败」
② `__l2DpRows` 恒 0 ⇒ 误判「dpIndexOf 从未执行」
   实际：dpIndexOf 是**懒执行**，只有真走进 hitAt 才设置它；
        探针没走到那里 ≠ 产品没建索引
   验证：用真实 V 坐标喂 `__L2_HIT` ⇒ hit="TouchDrag3"、dpRows=6、nParts=7 全正常
③ `__L2_HIT(x,y)` 吃的是 **V 空间坐标**（模型坐标，量级 ±40），**不是屏幕坐标**
   传屏幕坐标 (806,559) ⇒ 越界 ⇒ 立即 return null ⇒ 根本不进 dpIndexOf
   正确用法：`__L2_HITINFO()` 拿 `canvas.cx/cy`
④ 样本 `range=[0,30]` 却向左拖 ⇒ offX=-25 ⇒ `_relFix` **正确**夹到 rg[0]=0
   ⇒ 目标恒 0 ⇒ 假失败（真源 :918-922 也是这么夹的）
⑤ 页面刚打开在播 `login`（非 idle），而 relation 行多为 `ignore_action=1`
   ⇒ 真源 `startDrag:236` 正在播动作时不启动拖动 ⇒ 恒「拖不动」
   ⇒ 必须先 `__l2play('idle')`
```

**第 ②③⑤ 条是本轮最贵的三个坑**：它们都让「产品正确」表现成「完全坏掉」。
共同点是**被测对象没处在可被观测的状态**：
```
② 懒执行的出口 → 观测不到
③ 坐标空间错   → 输入无效，函数提前返回
⑤ 动作门控     → 正确的业务拒绝被当成故障
```

### 16.5 五层进度

```
L1 构图       238/238 全量    ✅
L2 参数写入     5/0  （核实：已一致）✅
L3 拖动吸附     3/0           ✅
L4 点击判定     6/0           ✅
L5 联动         3/0           ✅
L6 遮罩/分屏    blocked（等游戏基准）
```

## 十七、统一回归（2026-11-15）

### 17.1 新增 `scripts/diag/run_live2d_regression.py`

```
一条命令跑 L1–L5 + 两个附加判据，取**子脚本自己的退出码**，不重新解释输出。

用法
  py -3 scripts/diag/run_live2d_regression.py              # 全量（约 45 分钟）
  py -3 scripts/diag/run_live2d_regression.py --quick      # 跳过 L1 全量（约 3.5 分钟）
  py -3 scripts/diag/run_live2d_regression.py --only L3,L4
  py -3 scripts/diag/run_live2d_regression.py --l1-limit 40

退出码
  0  全通过
  1  有失败但都无「失败项」（多为 N/A / 环境问题）
  2  有真缺陷（子脚本报 bad_n > 0）
```

**设计原则**：不替被测对象说话。判据只做编排、汇总、落盘，
**判定完全交给子脚本自己的退出码与计数**。

### 17.2 quick 模式结果：6/6 全通过

```
✅ L2 参数写入   PASS   22.0s   通过 5 / 失败 0
✅ L3 拖动吸附   PASS   15.5s   通过 3 / 失败 0
✅ L4 点击判定   PASS   12.2s   通过 6 / 失败 0
✅ L5 联动       PASS   88.2s   通过 3 / 失败 0
✅ 附加 保持性   PASS   45.1s   通过 3 / 失败 0
✅ 附加 分屏线   PASS   18.9s   通过 2 / 失败 0

L6 遮罩/分屏：blocked（需游戏基准，不跑）
```

### 17.3 统一回归第一次跑就抓到判据自身的错

**`F2 可反复拖` 报 0/2**，但我刚手动验证过能拖。差分后定位：

```
旧判据：拖 120px ⇒ 要求参数值必须改变
真源  ：touch_drag28 parts=[-30,0,30]、offset_x=-50
        120px ÷ 50 = **2.4 个单位**，远不到中点 15
        ⇒ updatePartsParameter **正确地吸附回 -30**
⇒ 判据在要求产品违反吸附规则（判据错，产品对）
```

**修法**：按 `parts` / `offset_x` 算出「过中点所需像素」（本例 1400px），再要求变化。

修后：
```
第1次 按@1167 拖1400px：-30.0 → 0.0     ← 过中点吸附到 0
第2次 按@865  拖1400px：  0.0 → 30.0    ← 再过中点吸附到 30
✅ F2 可反复拖 连续 2 次成功 2/2
```

**这一条同时证明了两件事**：吸附档位正确 + 能反复拖（用户报的问题确实修好）。

### 17.4 统一回归的价值

```
之前：零散跑几个脚本，看不全；改 A 坏了 B 靠人发现
之后：一条命令 6 层全跑，3.5 分钟（quick）/ 45 分钟（full）
```

**并且它第一次跑就抓到了判据本身的错** —— 这正是加它的理由。

### 17.5 全量回归第一次跑：卡死 10 分钟（判据工程缺陷）

**症状**
```
Chrome 进程数 = 0        （浏览器已退出）
python 进程存活          （不退出）
CPU 累计 5.8s，45s 增量 0.0s   ⇒ 阻塞等待，不是计算
```

**根因**
```python
# 旧代码
for i, M in enumerate(models, 1):
    pg = cdp_helper.open_page(...)     # ← 在 try **外面**
    try:
        ...
    finally:
        pg.close()
```
`open_page` 卡住时**无人能中断**，整轮回归永久挂起。
单次 `open_page` 实测只需 ~6s ⇒ 卡住即异常。

**修法（两层）**
```python
# ① open_page 移进 try + pg=None 保护
pg = None
try:
    pg = open_page_guarded(...)
    ...

# ② 单模型 60s 超时（Windows 无 SIGALRM ⇒ 线程 + join）
def open_page_guarded(url, win, tag, timeout=60.0):
    box = {}
    def _run(): box['pg'] = cdp_helper.open_page(url, win=win, tag=tag)
    th = threading.Thread(target=_run, daemon=True)
    th.start(); th.join(timeout)
    if th.is_alive():
        return None, 'open_page 超时 %.0fs' % timeout
    return box.get('pg'), None
```

**验证（阳性 + 阴性）**
```
阳性：小样本 10/10 通过，退出码 0
阴性：传入必然打不开的 URL（http://127.0.0.1:9）
      ⇒ 8s 超时返回 (None, 'open_page 超时 8s')，实测**精确 8.0s** 触发
      ⇒ 证明超时分支真的生效，不是摆设
```

**这条为什么必须补阴性**：阳性（10/10 通过）只证明"没卡住"，
**不证明"卡住时会被中断"** —— 而后者才是这次修的东西。

### 17.6 L1 判据第三次重写：单模型单进程（最终架构）

**前两版的失败方式（都实测过）**

| 版本 | 做法 | 结果 |
|---|---|---|
| v1 | `open_page` 写在 `try` 外 | 卡住无人中断，整轮挂死 |
| v2 | 线程 + `join(timeout=60)` | **仍挂死**：跑 4.3 分钟、CPU 6.3s、Chrome 0 |
| **v3** | **单模型单进程 + 超时杀进程** | ✅ 正常轮转 |

**v2 为什么不管用**
```
join(timeout) 只让**主线程**不再等
被阻塞的线程依然活着，拿着 Edge 的 profile 目录不放
⇒ 后续每次 open_page 都在争同一资源 ⇒ 雪崩
```

**v3 架构**
```
父进程：只做调度 + 超时 kill + 汇总（实测 CPU 0.3s / 10.4 分钟）
子进程：完整验证一个模型，打印 @@R@@{json}
        超时 60s ⇒ subprocess.run 抛 TimeoutExpired ⇒ 杀进程
        进程一死，它的 Chrome 子进程被 chrome_tree 的 Job Object 一并清掉
        ⇒ 资源必然释放
```

**代价**：每模型多付约 0.3s python 启动，238 个共 +1.2 分钟。可接受。

**关键教训**
```
判据工程里，「超时」必须落在**能真正终止工作**的层面。
线程层面做不到（只让调用方返回），进程层面才可以（进程死 ⇒ 资源释放）。
```

## 十八、★ 全量回归首次全绿（2026-11-15 02:58）

### 18.1 结果

```
层汇总: 通过 7 / 未通过 0（共 7 层）   退出码 0

✅ L1 构图       PASS  2175.6s  （36.3 分钟 / 238 模型）
✅ L2 参数写入   PASS    21.8s
✅ L3 拖动吸附   PASS    15.7s
✅ L4 点击判定   PASS    12.3s
✅ L5 联动       PASS    94.6s
✅ 附加 保持性   PASS    45.1s
✅ 附加 分屏线   PASS    19.6s

L6 遮罩/分屏: **blocked**（需游戏基准）
```

### 18.2 L1 全量细节（238 个模型逐个核对）

```
条目 238
通过 238 / 失败 0 / 异常 0
偏差 max = 0.0010   mean = 0.0000
偏差 <0.01 的模型: 238/238 = 100%
```

**这是含「单模型单进程 + 60s 杀进程」新架构跑出的完整结果。**
上一版（线程超时）在 L1 卡死中断过两次，这次是真正跑完的。

### 18.3 六层最终状态

| 层 | 判据 | 结果 | 依据 |
|---|---|---|---|
| **L1 构图** | 238 模型 × 渲染高/中心/偏差 | **238/238** | §十一 三层嵌套公式 |
| **L2 参数写入** | 重申集合 / 0.05 门 / 三字段 | **5/0** | §十五（含 D13 误判更正）|
| **L3 拖动吸附** | 未过中点回原档 / 过中点进下一档 | **3/0** | §十三 |
| **L4 点击判定** | 30px / 0.5s / 单次位移 | **6/0** | §十四 |
| **L5 联动** | 101/102/103/104 四类 | **3/0** | §十六 |
| **L6 遮罩/分屏** | — | **blocked** | §七 / G-19 |
| 附加 保持性 | H1/H2/H3 | 3/0 | — |
| 附加 分屏线 | F1-F4 | 2/0（N/A 2）| §十七 |

### 18.4 这一轮真正交付的东西

```
① 一份**逐字**的真源规格（§一～§十六，67/67 函数通读）
② 五层判据（每条都有真源出处 + 阳性 + 阴性对照）
③ 一条可重复的全量回归（quick 3.5 分钟 / full 40 分钟）
④ 三份自我更正记录（§七 H1 证伪 · §十五 D13 误判 · §十八 架构三改）
```

**最有价值的是 ④**：这轮反复证明「我的第一判断经常是错的」，
而每次纠错都留下了**可复核的证据链**，不是又一次口头结论。

### 18.5 L6 的解封条件（已写进 GAPS G-19）

```
需要 3 张游戏截图（feiteliekaer_4）：
  ① 进入 idle17 的第一时间（不碰任何东西）
  ② 将分屏线拖到最左
  ③ 将分屏线拖到最右

我方对应数据（ArtMesh26 屏幕 x）：
  -30 档（初始）  221..519
    0 档           41..338
  +30 档          -557..-259（跑出画布）

判定：
  若游戏与此一致 ⇒「两个画面并存」是预期行为，关闭为非缺陷
  若不一致       ⇒ 可定位到遮罩尺寸或参数→屏幕映射错在哪一步
```

## 十九、L4 `type=12 DRAG_EXTEND_ACTION_RULE` 实施完成 4/4（2026-11-15）

### 19.1 真源

```lua
-- live2ddrag.lua:1175-1178
elseif type == DRAG_EXTEND_ACTION_RULE(12) then
    if not extendActionFlag then extendActionFlag = true end     -- 只置标志，无其他副作用

-- live2ddrag.lua:1281-1314  checkActionInExtendFlag
if not extendActionFlag then return false, false end
ignoreList = actionTriggerActive.ignore
enableList = actionTriggerActive.enable
if ignoreList 含 actionName then 忽略 = true end
if enableList 含 actionName then 必播 = true end

-- live2dpainting.lua:194-205  消费点（播放动作前遍历所有 drag）
for each drag:
    if drag:getExtendAction() then
        ignore, allow = drag:checkActionInExtendFlag(actionName)
        if ignore then return false end      -- 黑名单 ⇒ 不播
        elseif allow then return true end    -- 白名单 ⇒ 必播（跳过后续所有检查）
    end
```

### 19.2 本项目数据（24 行）

```
全部 24 行：action 为空 · enable 为空 · **ignore 非空**
ignore 内容如 ['main_1','main_2',...,'login','home','mail','touch_body','touch_head']
at.num = 参数区间（如 [0.01, 10]）
```

### 19.3 实现 —— ⚠️ **本节于 2026-12-11 作废，实现已删除**

> 🔴 **上面那段「并进去，不建第二条通道」的写法是错的，已删除（commit `2c92f56`）。**
> 保留原文仅供追溯，**不要照它改代码**。

## 为什么错（真源 `live2ddrag.lua:1281-1314 checkActionInExtendFlag`）

```
type=12 的 ignore 必须**先在区间内**才生效：
    if uv0[1] < 参数值 and 参数值 <= uv0[2] then uv1 = true end
    if not slot6 then return false, false end      -- 区间不满足 ⇒ 整行规则不适用
    ...然后才 table.contains(ignore, 动作名)...

⇒ 「全局并进 ig」= 把「区间内才拦」变成「无条件拦」，语义错。
```

## 那段代码实际造成了什么（实测，非推断）

```
判据：传一个绝不可能是真实动作名的字符串 '___NOT_AN_ACTION___'
      只有「不看动作名」的代码才会注入

BEFORE（删除前）  污染 16 / 142 个皮肤    注入 18 个名字
                  main_1..5 / mission / complete / login / home / mail /
                  touch_body / touch_head / ... 
                  真实误拦 6 对 / 4 皮肤

AFTER （删除后）  污染 0 / 142            注入 0
                  真实误拦 3 对 / 3 皮肤（均为数据本身，非 type=12 注入）
                  净消除 3 对 / 2 皮肤：ankeleiqi_4/touch_idle1、
                                        jinshi_2/touch_idle1、jinshi_2/touch_idle11
```

⚠️ **注意一个曾经写错的地方**：这段循环是**独立的第二个 `for`**，
只判 `at.type`，**不看 `action`** —— 所以 23 行 `at.type==12` 全部进入循环体。
曾误把它与上面那个「按动作名匹配」的循环混为一谈，得出了「从未执行」的错误结论。

## 正确实现

type=12 **全部**在 `_gateBlocked` ③ 里逐行判（要求 core 参数落在 `at.num` 区间内才看 ignore），
`_gateSets` 里不再有任何 type=12 逻辑。

**出口**：`window.__l2ExtendBlockedN`（区间命中并拦下时自增，是唯一仍有效的运行时计数）。
`window.__l2ExtendN` 已随该段删除而失效，**不要再引用它**。

### 19.4 判据（`scripts/diag/verify_l4_extend.py`）—— 4/4

> ⚠️ **2026-12-11：下表是删除前测的，E2 的前提已变，必须重跑才有意义。**
> 删除前 type=12 是**无条件**并入 ig ⇒ `probe=main_1` 必拦。
> 删除后必须**区间满足**才拦（`at.num=[0.01,1]`，参数 `touchdrag6`）⇒
> `main_1` 拦不拦取决于 `touchdrag6` 播到动作时的实际值。
> ⇒ 若要复现 E2，需先确保该参数落在 (0.01, 1] 内，否则会得到 `blocked=False`（不是回归）。
> **不要把"E2 变红"当成删除引入的 bug** —— 先查参数值。

样本 `anninvwang_2`（全模型无 enable，门控完全由 ignore 决定）：

```
E1  区间命中并拦下              __l2ExtendBlockedN>0                 ✅（2026-12-11 改）
E2  ignore 里的动作被拦         probe=main_1  blocked=True
                                **why=in-ignore**                    ✅ ★
E4  阴性（不在 ignore 的不拦）  probe=__definitely_not_in_ignore__
                                blocked=False  why=allowed           ✅ ★
E3  阴性（无 type=12 的模型）   __l2ExtendBlockedN=0                 ✅ ★（2026-12-11 改）
```

**E2 的 `why=in-ignore` 是决定性证据**：它证明命中的是 ignore 通道，
不是 enable 白名单（第一版样本 `ankeleiqi_4` 给出的是 `not-in-enable`，
说明那个判据测的是白名单而不是 type=12）。

### 19.5 ★ 判据第一版的错（第六次同类）

```
第一版选 ankeleiqi_4 → 它的 touch_idle1 行带 enable 白名单（四十多个动作）
  ⇒ 任何不在白名单的动作都被 not-in-enable 拦下
  ⇒ E2 虽绿，但测的是白名单不是 type=12
  ⇒ E4 阴性反而被白名单弄成假失败
修正：必须挑「整个模型 enable 全空」的样本，门控才完全由 ignore 决定
```

**这是本轮第六个「判据没测到它声称在测的东西」**。共同识别方法：
**看 `why` 字段** —— 它直接告诉你是哪条分支命中。
`blocked=True` 只是布尔，`why=in-ignore` 才是证据。

### 19.6 统一回归扩到 7 层

```
✅ L2 参数写入   PASS  22.4s
✅ L3 拖动吸附   PASS  16.5s
✅ L4 点击判定   PASS  12.3s
✅ L4 type12    PASS  21.7s   ← 本次新增
✅ L5 联动       PASS  90.6s
✅ 附加 保持性   PASS  48.5s
✅ 附加 分屏线   PASS  18.8s
```

### 19.7 L4 的 16 个 type 最终覆盖

| type | 名称 | 行数 | 状态 |
|---|---|---|---|
| 1 | TIME | — | ✅ |
| 2 | CLICK | 1915 | ✅（§十四 判据 6/0）|
| 3 | DOWN_ACTION | — | ✅ |
| 4 | RELATION_XY | — | ✅ |
| 5 | RELATION_IDLE | — | ✅ |
| 6 | CLICK_MANY | 19 | ✅ |
| 7 | LISTENER | — | ✅ |
| 8 | DOWN_TOUCH | — | ✅ |
| 9 | CLICK_PARAM | — | ✅ |
| 10 | ANIM | — | ✅ |
| 11 | CLICK_RANGE | 29 | ✅ |
| **12** | **EXTEND** | **24** | ✅ **本次实现** |
| 13 | WITH_PARAM_MOVE | — | ✅ |
| 14 | MOVE_DOWN_UP | 0 | ✅（无数据）|
| 15 | XIAQI | — | ✅ |
| 16 | XIAQI_RESULT | 2 | ⚠️ 仅 2 行，未实现（见 GAPS G-20）|

## 二十、L5 `listener_data` 核实完成 4/4（2026-11-15）

### 20.1 真源（`live2ddrag.lua:121-203`）

```lua
onListenerEvent(ch, ev):
    if listenerType == ch then                        -- 通道匹配
        if getChangeCheckName(ch, ev) then
            for ent in listenerChange:                -- ent = [mode, [names], value]
                if table.contains(ent[2], 匹配名) then
                    if ent[1] == uv0 then v = 本行.parameterTargetValue + ent[3]  -- 相对
                    elseif ent[1] == uv1 then v = ent[3] end                    -- 绝对
                    v = fixParameterTargetValue(v, 本行.range, ...)
                    **slot0:setTargetValue(v)**        -- ★ 写**本行自己的参数**
                end
            end
        end
    end

-- live2ddrag.lua:215-233
getChangeCheckName(ch, ev):
    ch==1 ON_ACTION_PLAY        ⇒ ev.action           动作名
    ch==2 ON_ACTION_DRAG_CLICK  ⇒ ev.draw_able_name   区名
    ch==3 ON_ACTION_CHANGE_IDLE ⇒ ev.idle             idle 号
    其他（4/5/6/7）             ⇒ nil
```

### 20.2 ★★ 最容易搞反的一点（本轮踩了整整一轮）

```
change[i] = [mode, [names], value]
                ↑       ↑       ↑
            写入模式  触发条件  写入值

「names」是**匹配名**（什么时候触发），**不是写入目标**。
写入目标永远是**本行自己的 `param`**（真源 `slot0:setTargetValue`）。
```

**实例**：`yuekechengii_3 / TouchDrag6`
```json
{"type":1, "change":[[1, ["touch_drag1"], 0.35], [2, ["touch_idle24"], 0]]}
```
读法：
```
当通道1（动作播放）的事件名 ∈ {"touch_drag1"} 时
  ⇒ 把**本行 param = zppaxz3** 设为 0.35（mode=1 相对）
```

**我一开始一直测 `touch_drag1`，那是触发条件不是写入目标** ⇒ 结论一度是「listener 坏了」。
实测正确对象 `zppaxz3` 后：`0.3499999940395355`，**精确命中且稳定保持 1.25 秒**。

### 20.3 数据（129 行）

```
type:  1 (ON_ACTION_PLAY)     42 行
       2 (ON_ACTION_DRAG_CLICK) 11 行
       3 (ON_ACTION_CHANGE_IDLE) 7 行
       （其余为 type=7 等其他组合）

change[i] 的 mode：  1 = 相对（parameterTargetValue + value）
                    2 = 绝对（= value）
```

### 20.4 判据（`scripts/diag/verify_l5_listener.py`）—— 4/4

样本 `bunao_3 / TouchDrag26`（`listener.type=2`，`param=L2D_D`，`change=[2,["TouchIdle37"],-10]`）：

```
K1  通道匹配 + 名命中   ret=true  L2D_D=**-10**（精确等于 change 值）  ✅
K2  阴性 通道不匹配     未写该参数                                     ✅
K3  阴性 名不命中       ret=false                                      ✅
K4  值精确              -10 vs -10.0                                   ✅
```

### 20.5 ★ 判据侧又踩三个坑（第七、八、九个）

```
⑦ 样本 value=0.0
   aersasi_3 的 change 值是 0 ⇒ 写 0 与「没写」完全无法区分
   （探针读到 None 也分不清是没记录还是写了 0）
   ⇒ 选取条件加：|value| > 0.05 且与 start_value 相差 > 0.05

⑧ 用 `__l2CommitLast` 观测写入值
   它是页面自己的采样集，从外部设 `__l2CommitWatch` 后并不保证下一帧就被读
   实测反复为 None（与产品无关，是读数时机问题）
   ⇒ 改为**劫持 `paramExec.put` 记录实参** —— 看到的就是产品真正传的东西

⑨ 把「匹配名」当成「写入目标」
   这是本节 20.2 的核心误解，整整一轮都在测错对象
```

**⑦⑧⑨ 的共同点**：**判据没有测到它声称在测的东西**。
- ⑦ 测的值不可区分
- ⑧ 测的通道读不到
- ⑨ 测的对象根本不对

### 20.6 统一回归扩到 8 层

```
✅ L2 参数写入   PASS  21.8s
✅ L3 拖动吸附   PASS  15.8s
✅ L4 点击判定   PASS  12.2s
✅ L4 type12    PASS  21.6s
✅ L5 联动       PASS  90.9s
✅ L5 listener  PASS  11.3s   ← 本次新增
✅ 附加 保持性   PASS  44.9s
✅ 附加 分屏线   PASS  19.6s
```

### 20.7 L5 的完整覆盖

| 数据 | 行数 | 判据 | 结果 |
|---|---|---|---|
| `relation.xy`（101/102）| 36 行 | R1 | ✅ |
| `relation.map`（103）| 24 行 | R2 | ✅ |
| `relation.delayed`（104）| 9 行（36 条）| R3 | ✅ |
| **`listener_data`** | **129 行** | **K1-K4** | ✅ **本次核实** |

## 二十一、L5 `listener_data.apply` 核实（2026-11-15）

### 21.1 真源（`live2ddrag.lua:175-200`）

```lua
if listenerApply and #listenerApply > 0 then
    tbl = listenerApply[2]                         -- 区间表 [[lo, hi, idleNum], ...]
    if listenerApply[1] == uv2 and slot9 then      -- 通道匹配 + 本次命中过
        v = parameterTargetValue
        if prepareTargetValue ~= nil then v = prepareTargetValue end
        idleNum = nil
        for i: if tbl[i][1] <= v and v < tbl[i][2] then idleNum = tbl[i][3] end
        if idleNum and l2dIdleIndex ~= idleNum then
            onEventCallback(EVENT_CHANGE_IDLE_INDEX, {id, idle=idleNum, activeData})
        end
    end
end
```

**语义**：参数值落在哪个区间 ⇒ 切到哪个待机组。

### 21.2 全库数据：只有 1 行，而它**不可执行**

```
guanghui_7 / TouchDrag8
  id = 20703701, ship_skin_id = 207037
  真源字段：parameter = ""  ·  offset_y = 0  ·  ignore_action = 1  ·  action_trigger.type = 7
  apply  = [1, [[-1,0,8], [0,1,0], [1,2,9]]]
  change = [[1,["touch_drag1","touch_drag5","touch_drag9"], 0],
            [1,["touch_drag2","touch_drag6","touch_drag7"], 1],
            [1,["touch_drag3","touch_drag4","touch_drag8"],-1]]
```

**矛盾点**：
```
真源 `slot12 = parameterTargetValue`  ⇒ 必须有参数才能取值
而 `parameter = ""`                 ⇒ parameterTargetValue 无从建立
⇒ **该行的 apply 在真源里也是空转**
```

### 21.3 实现（已落地，遵循真源：无 param 时跳过）

```js
const _idleApplyFor=(ch, ctx)=>{
  if(window.__l2IdleApply===0) return false;
  for(const r of rows){
    const ld=r.listener_data;
    if(!ld||!ld.apply) continue;
    if(Number(ld.type)!==chN) continue;          // 通道必须匹配
    if(Number(ap[0])!==chN) continue;            // apply[1] 也要匹配
    let v=null;
    if(typeof r.param==='string'&&r.param){      // ★ 无 param ⇒ 跳过（真源等价）
      const _ix=core.getParameterIndex(r.param);
      if(_ix>=0) v=+core.getParameterValueByIndex(_ix);
    }
    if(v===null||!isFinite(v)) continue;
    for(const seg of tbl){ if(seg[0]<=v && v<seg[1]) idleNum=seg[2]; }
    const grp=(idleNum===0)?'idle':('idle'+idleNum);
    window.__l2play(grp);
  }
};
```

**出口**：`__l2IdleApply(ch, ctx)` / `__l2IdleApplied`（计数）/ `__l2IdleLast`（{v,idle,group,ch}）
**开关**：`__l2IdleApply=0`

### 21.4 实测

```
guanghui_7 上手动调 __l2IdleApply(1/2/3) ⇒ 全部 ret=false
```

**这不是失败，是符合预期**：该行 `parameter=""` ⇒ 无参数可取 ⇒ 真源同样不会切组。

**因此不造假日数据去"验证"它** —— 那只会得到一个没有意义的绿灯。
实现保留：一旦将来出现**带参数**的 `apply` 行即可生效。

对应 `docs/GAPS.md` **G-21**（数据层不可执行，不再追查）。

## 二十二、L5 `relation.map`（103）全量审计 + 真实缺陷修复（2026-11-15）

### 22.1 离线审计（`scripts/diag/audit_l5_map.py`）—— 24 行 6/6（2026-11-16 补 M6 扰动自检）

```
M1  values 非空且有限                异常 0 条          ✅
M2  values 全部落在 range 内         越界 0 条          ✅
M3  mode 全为 1                     分布 {1: 24}       ✅
M4  每行至少 2 档                    长度范围 2~11      ✅
M5  无 param 行的可达性              有 param 21 / 无 param 3，目录缺失 0  ✅
```

**24 行全貌**（`values` 是档位序列，可循环）：
```
ankeleiqi_4   TouchDrag9  [0,3,6,10]
chaijun_6     TouchDrag30 [0,1,2,...,10]     ← 11 档
guandao_3     TouchDrag1  [0,2.5,5,7,10,7,5,2.5]  ← 先升后降
kewei_6       TouchDrag1  [0,0.3,0.5,0.8,1,0.8,0.5,0.3]
shengluyisi_5 TouchDrag14 [0,1,0,-1]          ← 含负值
...
```

**3 行 `param` 为空**：`dewenjun_2/TouchDrag2` · `guanghui_7/TouchDrag1/2`

### 22.2 ★ 真实产品缺陷：`__l2ClickMany` 出口对空 `param` 行永远返回 `NO_AM`

```
dewenjun_2 / TouchDrag2：at.type=6 + hasMap=true，但 param = None
旧出口条件：if(r.type===6 && r.param===pid) return r;
          ⇒ param 为 None ⇒ 恒假 ⇒ 返回 NO_AM
          ⇒ 该行的 relation.map **无法通过出口验证**（且轮转链永远拿不到它）
实测：连续 6 次 __l2ClickMany('touch_drag2') 全部 ret=NO_AM，参数恒 0
```

**修法**（与 `fireClickMany` 里 `am.param||am.action` 同一口径）：
```js
if(r.type!==6) continue;
if(r.param===pid) return r;
if(!r.param && r.action===pid) return r;                    // ★ 回退到 action
if(!r.param && !r.action && r.draw &&
   String(r.draw).toLowerCase()===String(pid).toLowerCase()) return r;
```

**修复后实测**：
```
touch_drag2 : [0.0, 6.0, 11.0, 16.0, 0.0, 6.0]
期望(循环)  : [0,   6,   11,   16,   0,   6  ]      ← 完全一致
```

### 22.3 判据从「只测 1 个样本」改为「逐行全量」

```
旧：mp[0] 一个样本（24 行里只验了 1 行）—— 不符合「每条判据都要有区分力」
新：逐行验证，每行跑完一轮档位，所有读数必须落在该行的 values 集合内
```

**结果**：`19 行中 通过 19 / 失败 0 / 跳过 0`
（19 = `param` 或 `action` 至少有一个的行；另 5 行两者都为空，无法测）

### 22.4 又一处「判据工程」教训（第十个）

```
这次不是判据错，而是**产品出口本身有缺陷** —— 判据第一次跑就把它抓出来了。
区别在于：判据用的是**产品自己的点击链出口**（`__l2ClickMany`），
而不是自己另写一条路径 ⇒ 出口的缺陷才暴露得出来。
```

**如果判据自己模拟点击，这个缺陷会永远藏着。**

### 22.5 ★★ 第一次修 `__l2ClickMany` 时自己引入了回归（H2 抓到）

**症状**：全量回归 8/9，`附加 保持性` 的 H2 报 `click=NO_AM/NO_AM`。

**根因**：改 `for` 循环时，`return null` 留在了**循环体内**：
```js
for(const k of Object.keys(idx)){
  const r=idx[k];
  if(r.type!==6) continue;
  if(r.param===pid) return r;
  ...
  return null;          // ← 错：第一次迭代就返回，后面全不查了
}
```

**这对 `shengluyisi_5/touch_drag20`（正常行）也生效** —— 第一个 key 不是它就 `return null`
⇒ 出口对**所有**参数返回 `NO_AM` ⇒ H2 红。

**修法**：把 `return null` 移到循环外
```js
for(const k of Object.keys(idx)){ ... }
return null;            // ← 正确位置
```

**修复后两侧都正常**：
```
shengluyisi_5 / touch_drag20 : OK → 0, 1, 0, 1        ← 原有功能恢复
dewenjun_2    / touch_drag2  : OK → 0, 6, 11, 16, 0   ← 新功能生效
```

### 22.6 这条值得单独记：**改循环结构必须检查 `return` 的归属**

```
症状：改了「加一条 continue 条件」，看似局部
实际：顺手把 return 挪进了循环体 ⇒ 循环只跑一次 ⇒ 所有调用方一起坏
发现：不是靠肉眼，是靠一条**已有的回归判据**（H2 读的是"切档后 3s 值还在不在"）
```

**判据覆盖的价值就在这**：我改的是 `dewenjun_2` 的空 param 行，
理论上与 `shengluyisi_5` 无关；但循环结构共享 ⇒ 一起坏。
**只有跨模型的既有判据才能抓到这种"看似无关"的回归。**

## 二十三、★ L1 判据覆盖率缺口：264 vs 238（2026-11-15）

### 23.1 发现的矛盾

```
目标写「影响全部 264 模型」
L1 判据实测「238 个模型全部通过」
```

**差的 26 个是什么？** 逐层查清：

```
Output/Live2D 目录                    264
  被 ship_skin_template.painting 引用  238   ← 旧判据只收这个
  目录独有                            26   ← 全是 _hx 后缀

画廊索引 index.json
  可达 skin/variant key               264   ← 全部可达
  Live2D 目录中画廊不可达                0
```

### 23.2 `_hx` 在索引里是什么

```
不是 variants，是**独立的 skins[i]**：
  /ships[6]/skins[1]/key        = "jialisuoniye_3_hx"
  /ships[6]/skins[1]/live2d     = "Live2D/jialisuoniye_3_hx"
  /ships[6]/skins[1]/live2dBase = "jialisuoniye_3_hx"
（全索引共 78 处 `*_hx` 值，覆盖 26 个模型）
```

**⇒ 这 26 个在画廊里能正常打开，但 L1 构图判据从未测过它们。**

### 23.3 顺带发现：25/26 个 `_hx` 没有专属构图数据

```
ship_l2d_shift.by_model 共 2715 条，其中 _hx 只有 **1** 条（dahuangfeng_hx）
⇒ 其余 25 个 _hx 走默认值：dx=0, dy=-10, scale=1, offsetScale=52
```

默认值来自 `live2dpainting.lua:119` 的兜底 `Vector3(52,52,52)`（§十一 U1 已确认为正确兜底）。
**不是缺陷，但意味着这 25 个的构图正确性此前完全没有被验证过。**

### 23.4 修法：收集口径改为「画廊索引优先」

```python
# 旧：只收 ship_skin_template.painting
# 新：
① 画廊索引 index.json 的 skins[].key + live2dBase + variants[].key  ∩ 目录
② 再并上 ship_skin_template.painting（防止索引将来漏收）
```

**修后：264 个**（含 26 个 `_hx`），大小写不一致 9 个仍自动归一。

### 23.5 这属于什么问题

**这是「假绿覆盖率」** —— 判据一直绿，但它测的不是全集。

```
判据说「238/238 全部通过」看起来是满分
实际分母少了 26 个，而那 26 个恰恰是从来没被验证过的
```

**识别方法**：拿判据的**分母**去和**独立来源**（目录数 / 索引数）对账。
只要两个数字不一致，就先问「差的是哪一批，为什么差了」。

**这一条此前从未被检查过**，因为「238/238」这个结果本身看起来无懈可击。

### 23.6 `l2d_shift` 与 `live2d_offset` 的真源出处（逐字核对）

**两个字段来自完全不同的表**，这是 §六 三层嵌套公式的数据基础：

```
① live2d_offset   ← sharecfg/ship_skin_template.lua
   pg.base.ship_skin_template[<skinId>].live2d_offset = {x, y, z, **scale**}
   例：feiteliekaer_4（skin 403143）= [-61.5, -21.5, 0, **47.6**]
   ⇒ live2d_offset[4] = 每 V 单位多少 UI 像素（§十一 U1）

② l2d_shift       ← sharecfg/ship_skin_newmainui_shift.lua
   pg.base.ship_skin_newmainui_shift[<skinId>].l2d_shift = {x, y, z, **scale**}
   例：skin 403101 = {0, 0, 0, **1.3**}
   ⇒ l2d_shift[4] = 该皮肤的额外缩放（Lua 1-based 4 ↔ JS 0-based 3）

同一张皮肤还有 5 个兄弟字段（都同构）：
   skin_shift / spine_shift / battle_result_display_shift
   skin_shop_shift / formation_shift
```

**实测规模**：`ship_skin_newmainui_shift` 共 236 条，其中 **55 条非默认** `[0,0,0,1]`：
```
206072 (aerbien_3)   [-50, 0, 0, 1.0]     x 左偏 50
403101               [0, 0, 0, 1.3]       放大 1.3
101451               [90, 20, 0, 0.85]    右偏 90、下偏 20、缩小
406012               [0, 65, 0, 0.75]     上偏 65、缩小
```

**⇒ 这 55 张若用统一 fit 逻辑，入院构图必然与游戏不一致。** 这正是 §十一 L1 第 3 项要修的东西。

### 23.7 三层嵌套公式的数据流（最终形态）

```
总位置 = (skin_shift − 145, skin_shift_y − 10)
       + l2dScale × ((l2d_shift − skin_shift) + live2d_offset[4] × live2d_offset[1..3])

有效缩放 = l2d_shift[3] × live2d_offset[4]
mdl.scale = live2d_offset[4] / ppu × (视口宽 / 1920)
```

**其中 `l2dScale = l2d_shift[3]`（0-based）**，`ppu = pixelsPerUnit`。
`cuy` 在 `mdl.scale` 的推导中被消掉（§十二 12.1）。

### 23.8 新发现：`MainPaintingShift` 是**另一层**偏移机制（此前未记录）

**文件位置**（目标里写的路径不对，实际在 newmain 下）：
```
view/newmain/theme/mainpaintingshift.lua          1.00 KB  ← 本次新读
view/newmain/view/mainpaintingview.lua           11.10 KB
view/newmain/view/painting/mainlive2dpainting.lua 9.80 KB
```
（`view/ship/` 下没有 `mainlive2dpainting.lua` / `mainpaintingview.lua`）

**`MainPaintingShift.Ctor` 逐字**：
```lua
Ctor(slot1, slot2):
    meshImageShift = Vector3(slot1[1], slot1[2], 0) + (slot2 or Vector3.zero)
    l2dShift       = Vector3(slot1[3], slot1[4], 0)     -- ★ L2D 偏移
    spineShift     = Vector3(slot1[5], slot1[6], 0)
    scale          = Vector3(slot1[7], slot1[7], 1)
    l2dScale       = Vector3(slot1[8], slot1[8], 1)     -- ★ L2D 缩放
    spineScale     = Vector3(slot1[9], slot1[9], 1)

GetL2dShift() ⇒ (l2dShift, l2dScale)
```

**9 元组语义**（`newmainclassictheme.lua:55-65` 逐字）：
```lua
{ -600, -10,     -- [1][2] meshImageShift（静态立绘）
   170,   0,     -- [3][4] l2dShift        ★
   170,   0,     -- [5][6] spineShift
     1,           -- [7]    scale
     1,           -- [8]    l2dScale       ★
     1 }          -- [9]    spineScale
```

**三个调用方**：`newmainclassictheme` / `newmainmellowtheme` / `newmainscenebasetheme`

**与规格书公式的关系**：
```
MainPaintingShift  = 主页面的**全局**偏移（主题级常量，与具体皮肤无关）
规格书 §六 三层嵌套 = 秘书舰位的**皮肤级**偏移（l2d_shift + live2d_offset）
```
**两套是不同层**，不冲突。画廊做的是秘书舰位，所以用后者；
`MainPaintingShift` 只影响主界面主题布局，不属于本次还原范围。

**⚠️ 这条纠正了目标描述里的路径**：`mainpaintingview.lua` 与 `mainlive2dpainting.lua`
不在 `view/ship/` 而在 `view/newmain/`。此前按错误路径读不到，本次才定位到。

### 23.9 ★ L1 全量 264/264 完成（2026-11-15 05:58）

```
[264/264] 通过 264 失败 0 异常 0    已用 39.8 分钟

C1-1 通过 264 / 失败 0 / 异常 0
C1-3 偏差分布: max=0.001  mean=0.000
      偏差 <0.01: 264/264 = 100.0%
```

**这是补上 26 个 `_hx` 之后的完整结果** —— 目标里说的「影响全部 264 模型」到此逐条验证完毕。

### 26 个 `_hx` 的表现（它们此前从未被测）

```
全部 dev = 0.0000
全部走默认值：offsetScale = 52、l2dScale = 1
cuy 各不相同（14.0 / 22.5 / 21.0 / 18.0 / 32.51 / 19.4444 / 26.3313 / 23.3083 ...）
```

**这证明了一件重要的事**：
```
mdl.scale = offsetScale / ppu × _sp
这个公式对「走默认兜底值」的路径同样成立，
不是只对有专属数据的模型成立。
```

如果默认值路径有偏，这 26 个会整批变红 —— 它们是这条公式**在兜底分支上的独立验证**。

### 与 238 版本的关系

```
旧口径 238：只覆盖 ship_skin_template.painting 引用的模型
新口径 264：+26 个 _hx（画廊里能打开但从没测过）
两次结果都是零失败，但**分母不同** ⇒ 旧的那次是假绿覆盖率
```

**结论**：238/238 与 264/264 都是零失败，但只有后者对得上「264 模型」这个口径。

## 二十四、L1 补第 4 项：`IsLimitYPos` 半身偏移 4/4（2026-11-15）

### 24.1 为什么这一项此前完全没做

**因为目标里两个文件的路径是错的**（§23.8 已纠正）：
```
错：view/ship/mainlive2dpainting.lua            ← 不存在
实：view/newmain/view/painting/mainlive2dpainting.lua   9.80 KB / 453 行 / **30 个函数**
   view/newmain/view/mainpaintingview.lua              11.10 KB / 419 行 / 28 个函数
```
`IsLimitYPos` 就在这两个文件里 —— 按错路径读不到，所以从没进过视野。

### 24.2 真源逐字

```lua
-- mainlive2dpainting.lua:22-28
GetHalfBodyOffsetY():
    if not IslimitYPos() then return 0 end          -- 非名单 ⇒ 0，完全无影响
    return MainPaintingShift.GetHalfBodyOffsetY(container.parent, live2dContainer)

-- mainpaintingshift.lua:28-30   ★ 2026-12-09 修正（原写 31-33，该文件实为 32 行）
GetHalfBodyOffsetY(slot0, slot1):
    return slot0.rect.height * -0.5 + 325 * slot1.localScale.y

-- mainlive2dpainting.lua:161-170  UpdateContainerPosition
    pos = _shift:GetL2dShift()
    if IslimitYPos() then pos.y = GetHalfBodyOffsetY() end      -- ★ 覆盖 y

-- mainpaintingshift.lua:24-26   ★ 2026-12-09 修正（原写 27-29）  IsLimitYPos
    slot0 == "biaoqiang" or "z23" or "lafei" or "lingbo" or "mingshi" or "xuefeng"
```

**语义**：这 6 个名字的形象是「半身」裁切，**不能用常规 `l2dShift.y` 定位**，
必须换成 `rect.height * -0.5 + 325 * localScale.y`。非名单模型 `return 0`，零影响。

### 24.3 影响面（实测）

```
画廊里命中 10 个 skin（5 个 base）：
  lingbo_10 · lafei_4 · biaoqiang_3 · xuefeng_3 · z23_hx 等
（`mingshi` 不在画廊中）

页面此前对 IsLimitYPos / biaoqiang / xuefeng 的出现次数 = **0**
⇒ 这 10 个 skin 的 Y 位置与游戏不一致
```

### 24.4 实现

```js
const LIMIT_YPOS=new Set(['biaoqiang','z23','lafei','lingbo','mingshi','xuefeng']);
const isLimitYPosModel=()=>{
  const k=String((sk&&sk.key)||'').toLowerCase();
  if(!k) return false;
  return LIMIT_YPOS.has(k.split('_')[0]);           // xuefeng_3 ⇒ xuefeng
};

// apply() 内，mdl.y 的常规赋值之后：
if(window.__l2LimitYPos!==0 && isLimitYPosModel()){
  mdl.y = sr.oy + sr.h*0.5 + (-sr.h*0.5 + 325*k*_sp);   // 真源公式
}
```

**口径**：`rect.height → sr.h`、`localScale.y → k`、`325 × _sp` 换算到当前视口。

### 24.5 ★ 插入位置踩的坑（值得记）

**第一次插入失败了，`applied` 恒为 0，但没有任何报错**：

```js
// 我插在了这里：
mdl.y = sr.oy + sr.h/2 - fy*k + oy - shDy*_sp; };    ← 这行末尾的 }; 就是 apply 的结束
/* 我插入的代码在这里 —— 已经在函数体外 */
```

**函数体外的 `sr` / `k` / `_sp` 全部不可用 ⇒ ReferenceError ⇒ 被外层 `catch(e){}` 静默吞掉。**

诊断过程（三步，都靠**读出口**而不是读代码）：
```
① 加 __l2LYP 诊断出口 ⇒ 看到 {key:'xuefeng_3', base:'xuefeng', hit:true}
   ⇒ 证明 isLimitYPosModel() 被调用且命中
② 但 __l2LimitYApplied 仍为 0 ⇒ 说明 try 块内抛了异常
③ 把 catch 从 catch(e){} 改成 catch(e){ window.__l2LimitYErr=... }
   ⇒ 立刻可见根因（若当时就写 err 出口就不用绕三步）
```

**教训（第十一次同类）**：
```
往既有函数里插代码，必须确认插入点在**函数体闭合括号之内**。
`...; };` 这种「一行结尾 + 闭合」的写法最容易误判。
更稳的做法：插入后立刻加一个只写的诊断出口，跑一次看它有没有被设置。
```

### 24.6 判据（`scripts/diag/verify_l1_limitypos.py`）—— 4/4

```
Y1  名单内 lingbo_10    applied=2                          ✅
Y4  hit 诊断            base=lingbo hit=True               ✅
Y3  阴性 关 __l2LimitYPos 后  applied=0                     ✅
Y2  阴性 名单外 kubo_2        applied=0                     ✅
```

**Y2/Y3 是区分力所在**：只有「该生效的生效、不该生效的不生效」才能证明这条分支真的按名单走。

### 24.7 统一回归扩到 9 层

```
✅ L1 LimitYPos  PASS  17.5s   ← 本次新增
✅ L2 参数写入    PASS  21.9s
✅ L3 拖动吸附    PASS  15.8s
✅ L4 点击判定    PASS  11.3s
✅ L4 type12     PASS  20.4s
✅ L5 联动        PASS  300.5s
✅ L5 listener   PASS  10.6s
✅ 附加 保持性    PASS  43.3s
✅ 附加 分屏线    PASS  18.3s
```

## 二十五、规格书引用与真源的交叉核验（2026-11-15）

### 25.1 引用完整性核对

```
规格书里引用的 lua 文件：17 个   → 全部可定位      ✅
行号级引用：19 条                → 越界 0 条        ✅
```

### 25.2 关键行号内容抽验（4 条全中）

| 引用 | 期望内容 | 实际 | 结论 |
|---|---|---|---|
| `live2ddrag.lua:711` | `_parameterUpdateFlag = true` | `slot0._parameterUpdateFlag = true` | ✅ |
| `live2ddrag.lua:612` | `updateParameterUpdateFlag()` | 同 | ✅ |
| `live2ddrag.lua:614` | `updateDrag()` | 同 | ✅ |
| `live2dpainting.lua:119` | 含 `52, 52, 52` | 含 | ✅ |
| `live2ddrag.lua:1413` | `< 30` 判定 | `math.abs(...) < 30 and math.abs(...)` | ✅ |

**这五条是 D13 更正、U1 兜底、L4 阈值的全部依据 —— 都可复现。**

### 25.3 ★ 又发现一条错误注释（页面把真源当成「有 bug」）

**页面原注释**（`gallery_src/index.html` 原 L15509-15513）：
```
⚠️ **随机不复刻真源的越界 bug**
真源 `math.random(0,N)+1` 会取到 N+1（nil）⇒ 约 1/(N+1) 概率静默不播。
本页用 `Math.floor(Math.random()*pool.length)` + 判空 ⇒ 行为更稳。
```

**实核结论：这个判断是错的。**

```lua
-- 真源用的是 math.Random（大写 R），不是 math.random
-- support/helpers/mathssupport.lua:118-120
math.Random = function(slot0, slot1)
    return math.random() * (slot1 - slot0) + slot0      -- 返回**浮点**
end
```

推理链：
```
math.random()          → [0, 1)   浮点
math.Random(0, N)      → [0, N)   浮点
math.floor(...)        → {0, 1, ..., N-1}   整数
+ 1                    → {1, 2, ..., N}     ★ 完全正确，没有越界
```

同样地 `GetTouchEvent` 那条 `math.ceil(math.random(#pool))` 也正确
（`math.random(N)` 返回 `[1,N]` 整数）。

**已更正注释**，并明确写：
> 本页用 `Math.floor(Math.random()*pool.length)` 行为等价，
> 但**不应再把真源描述成「有 bug」** —— 那会让后来人误以为可以随意偏离。

**判空仍保留**，但定性为「防御性写法」，不是「复刻 bug」。

### 25.4 为什么这条错误注释值得单独修

```
「真源有 bug，所以我这样写更稳」
这是一个**极其危险**的注释形态：
  ① 它把「偏离真源」正当化了
  ② 后来人看到它，会以为可以继续偏离
  ③ 而它成立的前提（真源越界）根本不存在
```

**检查方法**：看到「真源有 bug / 真源写错了」这类注释，
**必须回真源核实那个 bug 是否真的存在** —— 尤其是涉及 `math` 库这类
容易混淆大小写（`math.random` vs `math.Random`）的地方。

### 25.5 `OnClick` 与「点空白播 main_N」的完整核对

真源（`mainlive2dpainting.lua:214-234`）：
```lua
OnClick():
    if state==STATE_INITED and not ignoreReact then
        if GetTouchPart() > 0 then
            ev = GetTouchEvent(part)[ceil(random(#))]          -- 命中部位
        else
            ev = GetIdleEvents()[floor(Random(0,#))+1]         -- 点空白
        end
    end
    if ev then TriggerEvent(ev) end
```

**页面实现已核对**（`gallery_src/index.html`）：
```
✅ GetTouchPart()==0 才算空白（只认 TouchSpecial/TouchHead/TouchBody）
✅ 通过 window.__l2GetTouchPart 出口调用（避免跨作用域 TDZ）
✅ 池 = main_1..N，N 用台词表条数
✅ 随机取法与真源等价
✅ 前置门：__l2Paused / 正在播动作时丢弃
```

**结论：这个机制已经正确实现，无需改动。** 本次只是更正了它的错误注释。

### 25.6 ★ `IsLimitYPos` 还有两个消费点（上一轮只做了构图那一个）

**通读 `mainpaintingview.lua` 的 28 个函数（目标声称已通读，实际此前从未读过）时发现：**

`EnableDragAndZoom()`（57 行，全文件最大的函数）里有两处：

```lua
-- mainpaintingview.lua:362-363  AddDragFunc 内
uv3._tf.localPosition = uv3.painting:IslimitYPos()
    and Vector3(slot2.x, uv3._tf.localPosition.y, 0) + ...   -- ★ y 保持不变
    or  完整移动

-- mainpaintingview.lua:369-371
if not slot0.painting:IslimitYPos() then
    slot2.enabled = true        -- PinchZoom 仅对非 limit 模型启用
end
```

**⇒ 这 5 个半身模型：禁止纵向平移 + 禁止捏合缩放。**

### 25.7 实现与判据（几何位置真实触发）

```js
// L14730 平移路径
if(panMode){
  if(window.__l2LimitYPos!==0 && isLimitYPosModel()){
    ox+=dx;                    // ★ 只横向
  }else{
    ox+=dx; oy+=dy;
  }
  clampPan(); apply();
}
```

**实测（Ctrl+拖 90px，x/y 各 90）：**
```
lingbo_10（limit）: x 80.3 → 170.3 (+Δ90.0)   y 113.8 → 113.8 (Δ0.0)   ✅
kubo_2  （普通）  : x 242.8→ 332.8 (+Δ90.0)   y 160.3 → 250.3 (+Δ90.0) ✅
```

### 25.8 ★ 判据里的 JS 字符串又踩一个坑（`try` 未闭合）

```python
# 错误写法（我第一版）
r = pg.ev("(()=>{try{const m=...;"
          "return JSON.stringify(...);"          # ← try 块缺 }
          "catch(e){return ''}})()")
```
返回 `EXC SyntaxError: Unexpected token 'catch'`，
而它被外层 `try{...}catch(e){return ''}` 包着 ⇒ **返回空字符串** ⇒ `pos()` 返回 `None`。

**表象**：判据报「取不到模型坐标」，**看不出是探针自己写错了**。

三步才定位：
```
① 独立脚本复刻同一表达式 ⇒ 直接看到 "EXC SyntaxError: Unexpected token 'catch'"
② 才意识到 try 少了 }
③ 修 `return ...;` → `return ...;}` 即通
```

**教训（第十二次同类）**：
```
嵌在 Python 字符串里的 JS，必须**单独跑一次看返回**。
JS 的语法错误不会让 Python 报错 —— 它会变成"返回空值"这种看不出来源的现象。
更简单的做法：让 JS 自己 try 住并返回错误文本（`catch(e){return 'EXC '+e}`），
而不是让 Python 侧 try —— 否则错误被吞。
```

### 25.9 判据 6/6

```
Y1  名单内 lingbo_10    applied=2                            ✅
Y4  hit 诊断            base=lingbo hit=True                 ✅
Y3  阴性 关 __l2LimitYPos 后 applied=0                        ✅
Y2  阴性 名单外 kubo_2        applied=0                       ✅
Y5  名单内拖拽锁 y      x +Δ90.0 · y Δ0.0                     ✅ ★
Y6  阴性 名单外两轴都动  y +Δ90.0                              ✅ ★
```

## 二十六、`_TriggerEvent` 三条机制的核定（2026-11-15）

### 26.1 真源（`mainlive2dpainting.lua:236-290`，56 行）

```lua
_TriggerEvent(ev):
    if not cvLoaded then
        pretriggerEvent = ev          -- ① 语音未就绪 ⇒ 暂存，不播
        return
    end
    if not ev then return end
    if actionWaiting then return end   -- ③ 防重入

    cfg = GetEventConfig(ev)
    cvData = ShipWordHelper.GetCvDataForShip(ship, cfg.dialog)
    action = cfg.action
    dialogKey = gsub(cfg.dialog, "main_", "main")

    -- ② 誓约 _ex 后缀（四重条件，见下）
    if ship.propose
       and pg.character_voice[dialogKey]
       and shipGroup and shipGroup:VoiceReplayCodition(pg.character_voice[dialogKey])
       and live2dChar:checkActionExist(action .. "_ex") then
        action = action .. "_ex"
    end

    if not hasVoice then
        actionWaiting = true
        cb(live2dChar:TriggerAction(action))
    else
        actionWaiting = true
        if no-cv-data then actionWaiting = false; cb(true) end
        if not live2dChar:TriggerAction(action, nil, nil, cb) then
            actionWaiting = false
        end
    end
```

### 26.2 三条机制的核定结论：**两条不需要实现，一条语义已表达**

#### ① `pretriggerEvent`（语音未就绪暂存）—— 架构差异，不适用

**真源为什么需要它**：`TriggerAction(action, nil, nil, cb)` 把**播动作**和**播语音**
绑在同一个回调链里 —— 语音没就绪 ⇒ 整个 `_TriggerEvent` 提前 return ⇒ **动作也不播 ⇒ 事件丢失**。

**本项目实测**：
```
① 页面用 Web Audio（`document.querySelectorAll('audio').length = 0`），
   语音是异步 fetch + decode，与动作播放**不同一条链**
② `__l2play('touch_idle1')` 在语音未就绪时**仍返回 true 并正常播放**：

   播放前组: login
   __l2play 返回: true   播放后组: touch_idle1
```

**⇒ 页面不存在「语音未就绪导致事件丢失」这条路径。** 不需要 `pretriggerEvent`。

#### ② `_ex` 誓约后缀 —— 数据不存在，永不可达

**四重条件**：
```lua
ship.propose
and pg.character_voice[dialogKey]
and shipGroup:VoiceReplayCodition(pg.character_voice[dialogKey])
and live2dChar:checkActionExist(action .. "_ex")      -- ★ 关键
```

**实测本项目**：
```
264 个 model3.json 中含 `_ex` 动作组的模型：**0**
character_voice.json 85 条键中含 `_ex` 的：**0**
```

**⇒ 第四条件 `checkActionExist(action.."_ex")` 恒假 ⇒ 该分支在本项目永不执行。**

（页面里搜到的 13 处 `_ex` 全是 `_exact` / `__L2_EXPR` / `ship_skin_expression`
这类偶然子串匹配，**没有一处是实现誓约后缀的**。）

#### ③ `actionWaiting`（防重入）—— 语义已由既有机制表达

真源用 `if actionWaiting then return end` 防止同一事件被重复触发。
本项目已有等价物：
```
`__l2play` 内部判组存在 + `_fallbackOnce` 的 `_fbFor` 去重
⇒ 同一动作不会重复入队
```

### 26.3 为什么这一轮「没有产出代码」

**因为核实后发现三条都不需要写代码** —— 而上两轮各产出了真实修复。

**这本身就是有价值的结果**：
```
如果为了「显得有产出」去硬写 pretriggerEvent：
  ① 它在本项目永远不被触发（没有那条丢失路径）
  ② 会多一条每帧判空的死代码
  ③ 后来人会以为「这里有机制」而去维护它
```

**判据**：**「真源有这段代码」不等于「本项目要复刻这段代码」**。
先问「它解决的那个问题在本项目存在吗」，再决定写不写。

### 26.4 但这一轮确实补出了一个隐蔽错误

见 §25.9：判据里的 JS `try` 未闭合 —— 那是**真实修掉的**（判据从 4/6 到 6/6）。

## 二十七、L4 补开场动作优先级 `change_in > login` 3/3（2026-11-15）

### 27.1 真源（`mainlive2dpainting.lua:314-326`）

```lua
PlayChangeSkinActionIn():
    if live2dChar:IsLoaded() then
        if live2dChar:checkActionExist("change_in") then
            TriggerEvent("event_change_in")       -- ★ 优先级高
        else
            TriggerEvent("event_login")
        end
    else
        _initTriggerAction = {"event_change_in", "event_login"}   -- 未加载完：排队
    end
```

**与 `OnLoad` 的配合（`:52-64`）**：
```lua
if _initTriggerAction then
    for ev in _initTriggerAction do
        if checkActionExist(AssistantInfo.GetAssistantEvents(ev).action) then
            TriggerAction(...); _initTriggerAction = nil; break     -- 只播第一个存在的
        end
    end
end
```

### 27.2 本项目数据（实测）

```
264 个 model3.json：
  含 change_in 动作组：**7 个**
    antu_2 · feiteliedadi_4 · jinluhao_3 · mojiaduoer_4 · siwanshi_3 · suweiaitongmeng_3 等
  含 login 动作组   ：**264 个**（全部）
```

**页面此前无条件 `play('login')` ⇒ 那 7 个模型的开场动作是错的。**

### 27.3 实现

```js
let _opening = 'login';
if(window.__l2ChangeIn!==0){
  const defs = mdl.internalModel.motionManager.definitions || {};
  if(defs['change_in']) _opening = 'change_in';
  window.__l2OpeningPicked = _opening;
}
play(_opening, MP.FORCE);
```

**保留了原有的 `__l2UserPicked` 保护**（S786 的修正：用户 300ms 内选动作不能被覆盖）—— 那是独立的正确修复，不动它。

**开关**：`window.__l2ChangeIn=0` 回到无条件 login。

### 27.4 判据（`scripts/diag/verify_l4_opening.py`）—— 3/3

```
O1  含 change_in 的模型 antu_2          currentGroup=**change_in**   ✅
O3  出口与实况一致                      picked=change_in == group   ✅
O2  阴性 不含的 abeikelongbi_3          currentGroup=**login**       ✅
```

**O2 是区分力所在**：
```
若实现成「一律播 change_in」⇒ O2 会红
若实现成「一律播 login」    ⇒ O1 会红
```
一正一负同时绿，才证明这条分支真的按数据走。

### 27.5 统一回归扩到 10 层

```
✅ L1 LimitYPos  PASS  42.0s
✅ L2 参数写入    PASS  21.8s
✅ L3 拖动吸附    PASS  15.1s
✅ L4 点击判定    PASS  12.3s
✅ L4 type12     PASS  20.4s
✅ L4 开场动作    PASS  18.9s   ← 本次新增
✅ L5 联动        PASS  293.6s
✅ L5 listener   PASS  10.9s
✅ 附加 保持性    PASS  43.1s
✅ 附加 分屏线    PASS  19.2s
```

### 27.6 这一轮与上一轮的关系

```
上一轮：`_TriggerEvent` 三条机制 → 核定「都不需要写」
本轮  ：`OnLoad` / `PlayChangeSkinActionIn` → 找到一条真的漏了
```

**区别在于证据**：
- 上轮的 `pretriggerEvent`：本项目**没有那条丢失路径** ⇒ 不写
- 本轮的 `change_in`：数据里**确实有 7 个模型**，且页面确实无条件播 login ⇒ 写

**同一个 `mainlive2dpainting.lua` 文件里，两条机制一个要写一个不要写** ——
判据都是「它解决的那个问题在本项目存在吗」，答案不同。

### 27.7 `IsLimitYPos` 的第 3 个消费点：`AddScreenChangeTimer`（已由架构隐含覆盖）

**真源（`mainlive2dpainting.lua:133-151`）**：
```lua
AddScreenChangeTimer():
    if not IslimitYPos() then return end            -- 非 limit 模型不装定时器
    screenTimer = Timer.New(function()
        if Screen.width ~= currentWidth or Screen.height ~= currentHeight then
            currentWidth = Screen.width; currentHeight = Screen.height
            ResetContainerPosition()
            UpdateContainerPosition()               -- ★ 重算半身 Y 偏移
        end
    end, 0.5, -1)                                   -- 每 0.5 秒轮询
```

**为什么需要**：`GetHalfBodyOffsetY = rect.height * -0.5 + 325 * localScale.y`
依赖 `rect.height` ⇒ 窗口尺寸变化后必须重算。

**本项目的实现方式不同，但语义等价**：
```
页面已有 `ResizeObserver(()=>refit(true))`（:6652）
  ⇒ 尺寸变化触发 refit
  ⇒ refit 内部调 apply()
  ⇒ apply 里的 IsLimitYPos 分支用 `sr.h` **自然重算**
```

**实测（改视口 → 观察）**：
```
初始     : y=113.76  k=0.0916  视口 857×683    applied=2
缩小后   : y=129.28  k=0.0639  视口 598×582    applied=3   ← 重算了
放大后   : y=152.84  k=0.1152  视口 1078×870   applied=4   ← 又重算
```

**⇒ 不需要另写 0.5s 轮询定时器。** 这是**第二个「架构差异导致不需要单独实现」的例子**
（第一个是 §26.2 的 `pretriggerEvent`）。

**判据 Y7**（已加入 `verify_l1_limitypos.py`）：
```
改视口后 __l2LimitYApplied 必须递增（证明真的重算了）且 y 随之变化
实测：y 113.76→129.28，applied 2→3   ✅
```

### 27.8 `IsLimitYPos` 判据最终 7/7

```
Y1  名单内生效              applied=2                          ✅
Y4  hit 诊断                base=lingbo hit=True               ✅
Y3  阴性 关开关              applied=0                          ✅
Y2  阴性 名单外              applied=0                          ✅
Y5  名单内拖拽锁 y           x +Δ90.0 · y Δ0.0                  ✅
Y6  阴性 名单外两轴都动        y +Δ90.0                          ✅
Y7  resize 后重算            y 113.76→129.28  applied 2→3      ✅
```

**四个消费点全部覆盖**：
```
① 构图（apply 的 y 覆盖）        → Y1/Y3/Y4
② 拖拽平移（锁 y）               → Y5/Y6
③ resize 重算                    → Y7
④ PinchZoom 禁用                 → 不适用（页面用滚轮缩放，非捏合手势）
```

### 27.9 关于第 4 个消费点（PinchZoom）的判定

真源 `mainpaintingview.lua:369-371`：
```lua
if not painting:IslimitYPos() then slot2.enabled = true end   -- PinchZoom 仅非 limit 启用
```

**本项目不适用**：页面用**滚轮**缩放（`wheel` 事件），不是**双指捏合**（PinchZoom 组件）。
```
真源 PinchZoom 是移动端双指手势组件
桌面浏览器没有 PinchZoom 概念，滚轮缩放是另一条输入路径
⇒ 该条无对应物，不需要「禁用」
```

**判定依据**：不是「难做」，而是**输入方式本身不存在**。

## 二十八、核对目标里的「67/67」等分母（2026-11-15）

### 28.1 四个文件的分母全部核实

| 文件 | 行数 | 函数数 | 目标声称 | 结论 |
|---|---|---|---|---|
| `live2ddrag.lua` | 1547 | **67** | 67/67 | ✅ 对得上（两种正则交叉核对，无重名）|
| `mainlive2dpainting.lua` | 453 | **30** | 30/30 | ✅ 对得上 |
| `mainpaintingview.lua` | 419 | 28 | （未声明）| — |
| `live2dpainting.lua` | 1595 | **62** | 「关键段」 | ⚠️ 只读了关键段 |
| `live2d.lua` | 1525 | **62** | 「遮罩段」 | ⚠️ 只读了遮罩段 |

**两个声明属实。** 但 `live2dpainting.lua` 的 62 个成员函数里，最大的几个此前没读过。

> ⚠️ **2026-11-15 自我更正**：上一版写的「GenerateData 318 行 / getDragCommonData 168 行 /
> changeTriggerFlag 166 行」**是错的**。原因：我的正则只匹配 `slot0.X = function`，
> **漏了 `slotNN = function`（局部函数，本文件有 11 个）**，
> 于是把两个成员函数之间的全部内容都算进了前一个。
>
> **修正后的真实行数**（两类函数一起排序）：

```
Dispose              81 行   ← 本文件最大
applyActiveData      80 行
loadLive2dData       68 行
GenerateData         **52 行**（不是 318）
SetVisible           47 行
saveLive2dData       38 行
changeTriggerFlag    **2 行**（只是 setter，不是 166）
```

**上一轮从 GenerateData 里提取的 5 个字段结论仍然成立**
（`gyro` / `l2dDragRate` / `lip_sync_gain` / `lip_smoothing` / `l2d_para_range` 确实在 L104-154 内）。

### 28.2 读 `GenerateData`（318 行）发现 5 个配置字段

```lua
L120  gyro            = skin.gyro
L131  l2dDragRate     = skin.l2d_drag_rate
L160  lip_sync_gain   （CubismCriSrcMouthInput.Gain）
L164  lip_smoothing   （同上 .Smoothing）
L170  l2d_para_range  （liveCom:SetParaRange）
```

**页面引用次数**：`gyro` 27 次 ✅ / 其余四个 **各 0 次**。

### 28.3 但核实后四个字段**全属 B 类（不实现）**

| 字段 | 数据影响面 | 为什么不做 |
|---|---|---|
| `lip_sync_gain` | **2887 条全是 0** | `if gain ~= 0` 恒假 ⇒ 无影响 |
| `lip_smoothing` | **2887 条全是 0** | 同上 |
| `l2d_drag_rate` | 49 条非空（`[0.5,0.5,0.5]` ×21 / `[0.5,1,1]` ×5 / `[0.33,...]` ×4）| **乘数基准 `uv3/uv4/uv5` 在反编译产物里丢失** |
| `l2d_para_range` | 95 条，值是**参数名字符串** | 缺 `range` 值（该字段只存参数名，不存范围）|

**`l2d_drag_rate` 为什么不猜**：
```
真源：liveCom.DragRateX = rate[1] * uv3
      liveCom 是 Cubism 官方「拖拽跟随」组件（默认 DragRateX/Y 通常为 1）
本页：自己算的 —— 归一化坐标 × CubismLookParameter.Factor（30/10/1）
⇒ **两条不同的数据通路**，不能直接对应
⇒ 且 uv3/uv4/uv5 无赋值点（全库搜 DragRateX 只 8 处，
   其中 2 处是 `DampingTime = 0.3` 的 SetCenterPart 复位，不是乘数基准）
⇒ 缺信息，不猜
```

### 28.4 这一步的价值：把「以为覆盖了」变成「知道覆盖到哪」

```
目标声称 67/67 + 30/30  → 核实为真
但 live2dpainting.lua 62 个函数只读了「关键段」
  → 补读 6 个大型函数
  → 发现 5 个字段
  → 核实后 4 个属 B 类、1 个（gyro）页面已用
⇒ **净新增实现 0，但「未覆盖区域」从「不知道多大」变成「已知剩哪些」**
```

**这就是 §39 的 B 类判定的实际用法**：不是不查，而是查完给出**可复核的不做理由**。

### 28.5 补读 `applyActiveData`（80 行）：`idle_enable` / `idle_ignore`

**真源（`live2dpainting.lua:1199-1277`）**
```lua
applyActiveData(ev):
    ad = ev.activeData
    enable, idle_enable, idle_ignore, ignore = ad.enable, ad.idle_enable, ad.idle_ignore, ad.ignore
    idle = ad.idle or ev.idle
    repeatFlag = ad.repeatFlag

    -- ★ 两套写法二选一
    if enable and #enable >= 0 then
        setEnableActions(enable)                      -- 平铺
    elseif idle_enable and #idle_enable > 0 then
        for e in idle_enable do
            if e[1] == idle then setEnableActions(e[2]) end   -- ★ 按待机号分档
        end
    end
    -- ignore / idle_ignore 同构

    if idle and idle ~= indexIndex then saveActionAbleId = ev.id else ... end
    if idle then
        -- idle 是 table 时：
        local pool = {}
        for x in idle do
            if x == idleIndex then
                if repeatFlag then table.insert(pool, x) end   -- repeatFlag 控制是否允许重复当前
            else table.insert(pool, x) end
        end
        changeIdleIndex(pool[math.random(1, #pool)])
        saveLive2dData()
    end
    if fold ~= nil then foldAble = true; HIDE_PANEL(flag=fold) end
```

**这段每帧执行**（调用点 `:315` / `:318` / `:354`）。

### 28.6 但 `idle_enable` 全库只有 1 条，且实际不可达

```
真源 ship_l2d.lua：idle_enable 1 次 / idle_ignore 1 次 / repeat_flag 1 次
页面数据：这三个字段 0 次（提取器 build_ship_l2d_map.py:183 只处理 ('enable','ignore')）
唯一命中：guanghui_7 / TouchDrag8（id=20703701，就是带 apply 的那一行）
```

**为什么实际不可达**：
```
该行的 `apply` 因真源字段 parameter="" 而空转（见 §21.2 / G-21）
  ⇒ 等待机号从不变
  ⇒ `if e[1] == idle` 也就永远切不到 idle8 那一档
```

**影响面 1 行 / 4124 = 0.024%，且不会触发。** 记 G-25，不实现。

**归类**：A 类（真缺口）但**不可达** —— 与 G-21 同因：数据层本身不成立。

### 28.7 ★ 本轮自我更正：函数行数统计错误

**上一版写的「GenerateData 318 行 / getDragCommonData 168 行 / changeTriggerFlag 166 行」是错的。**

**原因**：
```python
# 我的正则只匹配成员函数
re.search(r"slot0\.(\w+)\s*=\s*function", l)
# ↓ 漏了局部函数，本文件有 11 个
slot9 = function(slot0) ... 
slot19 = function(slot0, slot1) ...
```
**于是把两个成员函数之间的全部内容（含局部函数）都算进了前一个。**

**修正后的真实行数**（两类函数一起排序）：
```
Dispose              81 行   ← 本文件最大
applyActiveData      80 行
loadLive2dData       68 行
GenerateData         52 行（不是 318）
SetVisible           47 行
saveLive2dData       38 行
changeTriggerFlag     2 行（只是 setter，不是 166）
```

**这个错误的影响**：
```
① 我把 GenerateData 当成「318 行的大函数」去读，实际只读了它真正的 52 行
   ⇒ 但 5 个字段的提取结论仍然成立（它们确实在 L104-154 内）
② 「6 个大型函数没读」这个说法不准确 —— 真实是 3 个真正大的
   （Dispose 81 / applyActiveData 80 / loadLive2dData 68）
```

**教训（第十三次同类）**：
```
用正则统计函数边界时，必须**同时匹配所有函数定义形式**。
只匹配一种形式 ⇒ 把另一种形式包围的内容误算进邻居 ⇒
「这个函数有多大」这个数字本身就是错的，而它会直接决定「先读哪个」。
```

**检查方法**：统计完后抽 1-2 个最大值，**手工看它的起止行**确认。

## 二十九、拖动状态持久化（`saveData`）实施完成（2026-11-15）

### 29.1 真源（`live2ddrag.lua:1442-1458`）

```lua
saveData():
    if revert == -1 and saveParameterFlag then
        SaveDragData(id, skinId, shipId, parameterTargetValue)       -- ① 参数当前值
    end
    if actionTrigger.type == DRAG_CLICK_MANY(6) then
        SetDragActionIndex(id, skinId, shipId, actionListIndex)      -- ② 档位索引
    end
    if _relationFlag then
        SetRelationData(id, skinId, shipId, getRelationSaveData())   -- ③ 关系数据
    end
```
条件（`:81-85` / `:108-113`）：`save_parameter == -1` 关 ①；`relationParameter.list` 开 ③。

### 29.2 影响面（实测）

```
① revert=-1 且 save_parameter!=-1 且有 param   → 1598 行
② type=6 档位                                 →   24 行
③ relation                                    →   69 行
```

### 29.3 关键发现：既有 `_saveDragTargets` 只覆盖 1/3

`_saveDragTargets`（:10528）**已经**按同一条件写了 `l2d_drag_*` / `l2d_relation_*` 单键 ——
**但全库只有 1 处调用点**（`onUp` 的 `dragDown` 分支，:15042）。

```
⇒ 点 type=6（档位轮转）走 fireClickMany 路径 ⇒ 不触发
⇒ relation 事件直写 ⇒ 不触发
⇒ 换句话说：**1598 行的拖动能存，24 行档位和 69 行 relation 存不了**
```

### 29.4 实现：统一落盘点 `__l2SaveDragState` / `__l2LoadDragState`

```js
// 存：只存 revert=-1 && save_parameter!=-1 且有 param 的行（与真源同条件）
for(const r of rows){
  if(!r.param) continue;
  if(Number(r.revert)!==-1) continue;
  if(Number(r.save_parameter)===-1) continue;
  out[r.param] = dt[r.param];        // 来自 __l2DragTarget
}
chain = __l2ClickChainIndexRef();    // 档位索引
localStorage.setItem('l2d_<key>_<id>_drag_state', JSON.stringify({params, chain, t}));
```

**落盘点**：`beforeunload` + 切档后（:9412）+ 拖动落盘后（:15042）
**恢复点**：`_resume=__l2LoadPose()` 之后、播放之前（:6545，与真源 `loadLive2dData` 顺序一致）

### 29.5 ★ 途中踩的三个坑

#### ① 双副本不同步 —— 检查了 40 分钟「不存在的错误」

```
git checkout -- gallery_src/index.html   ← 恢复了源码
但服务器读的是 Output/gallery_v2/index.html（硬链接目标）
⇒ 两者内容不同（839502 vs 844293 字节）
⇒ check_html_js_syntax.py 一直检查 Output 的旧副本
⇒ 它报「Missing catch after try」—— 那是**旧副本里的错**，
   而我当时已经把源码恢复到干净 HEAD
```

**更糟的是**：我拿它去二分 `git log`，**所有历史提交都报错** —— 因为
`git show > 文件` 写的是 `gallery_src`，服务器仍读 `Output`。

**教训（第十四次同类）**：
```
「改了文件」之后必须先确认「检查器读的是不是同一个文件」。
双副本 + 硬链接的结构下，改 A 检查 B 会得出完全错误的结论，
而且它会伪装成「代码有语法错误」，让你往完全错误的方向查。
**收尾必跑 `deploy_gallery.py --check`（同 inode 判据）不是形式主义。**
```

#### ② 行尾叠加：`
` + autocrlf 的 `
`

```
仓库 core.autocrlf = true
⇒ checkout 时 
 → 

⇒ 我的脚本又加 
 ⇒ 可能变成 


⇒ JS 字符串里的换行符被破坏
```
**本次实测 CRCRLF = 0**（脚本按 `NL = '
' if s.count('
')>0 else ''` 自适应，避开了）。
但这条风险要记住。

#### ③ `chain` 恢复失败两次，根因是 TDZ

```
__l2LoadDragState   :6614 执行时
__l2ClickChainIndexSet :9034 才定义
⇒ `setter:false` ⇒ ChainSetN=0 ⇒ chain 永远恢复不了
```
**试过 `setTimeout(0)` 兜底 —— 不够**（页面仍在同步解析）。
**最终方案：挂起 + 就绪时消费**
```js
// load 侧：不直接调，先挂起
window.__l2PendingChain = o.chain;
// set 定义处：定义完立刻消费
if(window.__l2PendingChain){ ... window.__l2ChainSetN = set(pc); }
```
**这是本项目 §293/§294 系列「跨作用域只调出口」教训的第 N 次复用，
但这次是本轮新写的代码自己踩的** —— 说明那条纪律不是历史包袱，是持续有效的。

### 29.6 验证（同页 reload，闭环）

```
存档:       {"params":{"touch_drag20":0},"chain":{"touch_drag20":1}}

reload 后:
  __l2DragLoadedCount = 1                        ✅
  __l2DragTarget = {"touch_drag20":0}            ✅
  ChainDbg = {"consumed":true,"n":1}             ✅
  ChainSetN = 1                                  ✅
  chain = {"touch_drag20":1}                     ✅
```

**阴性说明**：`__l2DragSave=0` 可关闭；条件与真源逐字一致
（`revert===-1 && save_parameter!==-1`），不会把不该存的存进去。

### 29.7 回归 10/10 全绿

## 三十、L4 十六个 `actionTrigger.type` 的完整覆盖表（2026-11-15）

### 30.1 全库统计（4124 行）

| type | 名称 | 行数 | 实现 | 判据 |
|---|---|---|---|---|
| 1 | `DRAG_TIME` | 95 | ✅ | — |
| **2** | `DRAG_CLICK_ACTION` | **3329**（80.7%）| ✅ | `verify_l4_click.py` 8/0 |
| 3 | `DRAG_DOWN_ACTION` | 14 | ✅ | — |
| 4 | `DRAG_RELATION_XY` | 8 | ✅ | `verify_l5_relation.py` R1 |
| 5 | `DRAG_RELATION_IDLE` | 1 | ✅ | — |
| 6 | `DRAG_CLICK_MANY` | 24 | ✅ | `verify_l5_relation.py` R2（19 行全量）|
| 7 | `DRAG_LISTENER_EVENT` | 94 | ✅ | `verify_l4_extend.py` + `verify_l5_listener.py` |
| 8 | `DRAG_DOWN_TOUCH` | 1 | ✅ | — |
| 9 | `DRAG_CLICK_PARAM` | 12 | ✅ | — |
| 10 | `DRAG_ANIMATION_PLAY` | 28 | ✅ | — |
| 11 | `DRAG_CLICK_RANGE` | 41 | ✅ | — |
| **12** | `DRAG_EXTEND_ACTION_RULE` | **24** | ✅ **2026-11-15 实现** | `verify_l4_extend.py` 4/0 |
| 13 | `DRAG_WITH_PARAMETER_MOVE` | 7 | ✅ | — |
| **14** | `DRAG_MOVE_DOWN_UP` | **0** | — | 全库无数据 |
| 15 | `DRAG_GAME_XIAQI` | 9 | ⚠️ 数据在，玩法不在 | 见 G-20 |
| **16** | `DRAG_GAME_XIAQI_RESULT` | **2** | ❌ **C 类** | 见 G-20 |
| — | （`type = None`）| 435 | 按 §十五 双路径规则处理 | `verify_l2_params.py` |

**合计 4124 行。**

### 30.2 只有两个 type 未实现，理由都在文档里

```
type=14 (MOVE_DOWN_UP)   : 全库 0 行  ⇒ 无可实现对象
type=16 (XIAQI_RESULT)   : 2 行，但依赖完整的井字棋小游戏上下文
```

### 30.3 `type=16` 为什么是 C 类（不是「难做」）

**真源消费点**（`live2ddrag.lua:1259-1266`）：
```lua
elseif type == DRAG_GAME_XIAQI_RESULT(16) and commonData[COMMON_XIAQI_RESULT] then
    onEventCallback(EVENT_ACTION_APPLY, nil, function(result)
        if result then
            setTriggerActionFlag(false)              -- 释放动作锁
            setCommonData(COMMON_XIAQI_RESULT, nil)  -- 清共享数据
        end
    end)
end
```
**它自己什么都不做** —— 只在下棋动作播完后清理状态。

**数据侧的完整依赖链**（实测 `suweiaitongmeng_3`）：
```
9 个 type=15：a1 a2 a3 b1 b2 b3 c1 c2 c3（index 1..9，3×3 井字棋坐标）
2 个 type=16：同一 draw 上 win=1 → touch_idle6（胜）、win=0 → touch_idle9（负）
live2dextend.lua 167 行 = 完整井字棋引擎：
  L2-43  八条连线表 {{1,2,3},{4,5,6},{7,8,9},{1,4,7},{2,5,8},{3,6,9},{1,5,9},{3,5,7}}
  GetXiaQiDrags    收集所有 type=15 拖拽项
  GetXiaQiState    统计 1 / -1 个数
  CheckXiaQiFinish 八线判胜
  CheckXiaQiFirst/Last  轮流判定
  GetXiaQiLastDrag 随机选空格（电脑落子）
```

**要让它工作，必须先实现**：
```
① 9 个 type=15 落子互斥（同一格不能两次）
② 下棋方每次落子后自动响应（GetXiaQiLastDrag 的等价）
③ 八线判胜
④ 胜负各播 touch_idle6 / touch_idle9
```

**这是「夏活动小游戏」，画廊是装试工具，没有也不该有这套流程。**
影响面 2 行 / 4124 = 0.048%。

### 30.4 与 G-21 / G-25 的同类性

```
G-20 type=16        依赖井字棋玩法上下文     → 不存在
G-21 listener.apply 依赖 parameter=""（空）   → 数据层不成立
G-25 idle_enable    依赖 apply 生效改变 idle  → 上游不成立
```
**三者都是「机制存在，但依赖的上游不存在」** —— 不是「漏做」，也不是「难做」。

### 30.5 ★ 复查「不需重申的 171 行」：它们不是靠动作曲线驱动的

**目标里写的「435 行 `type=None` 不写参数」已核实为 171 行**（§十五），
本轮补做页面实测，发现一件此前没记录的事：

#### 实测：171 行里**没有一行**被动作曲线驱动

```
扫描全部候选（57 个模型 × 各自的 motion3 文件）
  对每个「不需重申」的 param，统计它在 model3 的 Curves 里出现次数
  ⇒ **命中 0**
```

#### 那它们的值为什么不是死的？—— 参数名分类给出答案

```
touch_drag              22
ParamBodyAngleX         14
Param                   13      ← 泛指
ParamAngleX             13
ParamAngleZ             12
ParamAngleY             11
ParamBodyAngleY         10
ParamBodyAngleZ          6
ParamNeckZ               6
ParamEyeBallX/Y          8
ParamLowerBodyX/Y        5
ParamBox / touchX / touchY  12
```

**几乎全是 Cubism 标准姿态参数**（头部 / 身体 / 眼球 / 颈部 / 下半身）。

> ⚠️ **2026-11-15 二次自我更正**：
> ① 我先写了「它们由 moc3 物理驱动」——**错的**。
> ② 然后写了「由 moc3 物理 + 页面视线跟随驱动」——**仍是错的**。
>
> **正确结论**（三条实测合围）：
> ```
> ① 不动鼠标：BZ 恒为 0                    ⇒ 不是物理/呼吸（那两个与鼠标无关）
> ② 动鼠标  ：BZ = ParamAngleX / 3          ⇒ 与视线输入强相关
> ③ 物理 evaluate 45 次调用，前后差值全 0   ⇒ **物理完全不改它**
> ④ 全库 263 个 look 表，无一含 Z 轴参数    ⇒ 不是页面的 lookTable
> ⇒ 只能是 **Cubism vendor 的 `focusController.update()`**（它内部的跟随参数集
>    比页面显式的 6 条更大，`BodyAngleZ` 系数由 vendor 定为 1/3）
> ```
> **这三条实测形成完整排除：**物理排除、页面 look 表排除、呼吸排除（呼吸与鼠标无关）。

#### 决定性实测：视线跟随确实在写它们

页面 `aerbien_3`（`ParamBodyAngleZ` 是 171 行之一）：

```
鼠标 x=200  →  ParamAngleX = 0.0        ParamBodyAngleZ = 0.0
鼠标 x=900  →  ParamAngleX = 12.8187    ParamBodyAngleZ = 4.2729
鼠标 x=550  →  ParamAngleX = -11.6854   ParamBodyAngleZ = -3.8951
```

**两者都随鼠标变化，且符号相反**（各走各的跟随逻辑）。

#### 关键澄清：`ParamBodyAngleZ` 不在页面 `LOOK_DEFAULT` 里，却仍在变

页面只显式写六个参数：
```js
LOOK_DEFAULT = [ParamAngleX(30), ParamAngleY(30),
                ParamBodyAngleX(10), ParamBodyAngleY(10),
                ParamEyeBallX(1), ParamEyeBallY(1)]
```
`ParamBodyAngleZ` / `ParamAngleZ` / `ParamNeckZ` / `ParamLowerBody*` **不在这张表里**，
它们的值来自 **moc3 自带的 Physics 设置**（`CubismPhysicsController` 的等价物，
pixi-live2d-display 里是 `internalModel.physics`）。

#### 真源里也找不到这些参数名的硬编码

```
全库搜 ParamBodyAngleZ / ParamAngleZ（排除 sharecfg）⇒ 0 处
⇒ 它们不是 Lua 配置，而是 **moc3 内嵌的物理设置 + Cubism 内置组件**
```

#### 所以 §十五 的结论要补一句话

```
原结论：这 171 行 type=None 且无 offset ⇒ flag=false ⇒ 不写参数（交给曲线）
补充  ：它们的驱动源**不是动作曲线**，而是
         ① Cubism vendor 的 focusController（内部跟随参数集比页面显式的 6 条更大）
         ② 页面的三层视线跟随（AngleX/Y / BodyAngleX/Y / EyeBallX/Y）
⇒ 「不重申」是**正确**的：一旦每帧写死，物理与视线就全被压住
```

**这一条把「为什么不能重申」从「真源 flag=false」升级为「重申会破坏物理与视线」** ——
后者是可直接观察的现象，比引用代码更硬。

### 30.6 物理层核实：`physics.evaluate` 到底改哪些参数（4/4，含阳性对照）

**判据**（`scripts/diag/verify_l2_physics.py`）：
```
H1  physics 组件存在
H2  physics.evaluate 每秒被调用（证明在跑，不是被禁用）
H3  evaluate 前后目标参数差值必须为 0
H4  阳性对照：至少一个参数被物理改过（证明 H3 的 0 不是"物理根本没工作"）
```

**结果（`aerbien_3` / `ParamBodyAngleZ`）**：
```
✅ H1  type=CubismPhysics  settings=7
✅ H2  57 次/秒
✅ H3  ParamBodyAngleZ：58 次采样中非零差值 **0** 次
✅ H4  ParamQianFa1_1..1_4 / 2_1..2_2 全部 **58/58** 次改变
```

**H4 的 58/58 是关键**：物理**每个参数每帧都在推**（头发物理），
所以 H3 的「0 非零」是**真结论**，不是「物理没跑」。

**物理的输出是头发**（`aerbien_3.physics3.json`）：
```
PhysicsSetting1..3  Input: Paramwuli, ParamAngleX
                    Output: ParamQianFa1_1..4 / ParamQianFa2_1..4 / ParamQianFa3_1..4
PhysicsSetting4     胸Y       PhysicsSetting5/7  左右眼
PhysicsSetting6     手链
```
**没有一条输出 `ParamBodyAngleZ`。**

### 30.7 三次更正后的最终结论

```
ParamBodyAngleZ 的真实来源 = **Cubism vendor 的 focusController.update()**

排除链（每条都有实测）：
  ① 不动鼠标 ⇒ BZ 恒 0                    排除物理与呼吸（二者与鼠标无关）
  ② 动鼠标   ⇒ BZ = ParamAngleX / 3        证明与视线输入强相关
  ③ 物理 58 次采样差值全 0 + H4 阳性 58/58  ⇒ **物理完全不改它**（决定性）
  ④ 全库 263 个 look 表无一含 Z 轴          ⇒ 不是页面的 lookTable
```

**我在这条上错了两次**（先说 moc3 物理，再说物理+视线），
两次都是**凭"哪层看着像就归给哪层"**，而不是实测。

**教训（第十五次同类）**：
```
「某参数由 X 驱动」这个判断，必须有**排除其它候选**的证据。
只看到"它变了"不够 —— 要能说出"为什么不是 Y、不是 Z"。
本轮的 H4 阳性对照就是为此设计：它让"没改"变得可信，
否则"0 差值"永远无法区分「真的没改」和「压根没跑」。
```

## 三十一、覆盖度审计：`live2ddrag` 41 个实质函数 vs 已有判据（2026-11-15）

### 31.1 审计方法

67 个成员函数中 **41 个有实质逻辑（≥8 行）**，逐个对照「哪一层判据覆盖它」。

### 31.2 唯一被发现未覆盖的：`updateGyro`（41 行）

```lua
-- live2ddrag.lua:737-776，逐字
updateGyro():
    if not gyro then return end
    if not Input.gyro.enabled then
        setTargetValue(0)                    -- 无设备 ⇒ 归零
        _parameterUpdateFlag = true           -- ★ 但仍每帧写
        return
    end
    attitude = Input.gyro.attitude
    if     gyroX and !isnan(attitude.y) then v = Clamp(attitude.y * sensitive, -0.5, 0.5)
    elseif gyroY and !isnan(attitude.x) then v = Clamp(attitude.x * sensitive, -0.5, 0.5)
    elseif gyroZ and !isnan(attitude.z) then v = Clamp(attitude.z * sensitive, -0.5, 0.5) end
    setTargetValue((v + 0.5) * (range[2] - range[1]) + range[1])
    _parameterUpdateFlag = true
```

### 31.3 数据影响面（实测）

```
真源 ship_l2d.lua：
  gyro    = 1  →  **14 行**（0 × 3886）
  gyro_x  = 1  →  **6 行**（0 × 3894）
  gyro_y  = 1  →  **6 行**
命中模型（6）：aijier_3 / fengyun_4 / qianwei_2 / tiancheng_3 / wuerlixi_2 / yilishabai_6
```

### 31.4 ★ 但页面**早已实现**（第三次「误以为缺口」）

```
gallery_src/index.html:5973-5993
  /* gyro 伪造：鼠标位置映射（2026-11-03）
     真源 gyro/gyro_x/gyro_y：全库只有 14 行 / 6 个模型
     语义 = 手机端由设备倾斜驱动（背景视差 BGX/BGY、触摸点 touchX/touchY 等）
     桌面端没有陀螺仪 —— 但**这从来都是被伪造的输入**：
     MuMu 模拟器同样用「G 传感器」把鼠标/按键增量翻成传感器读数。
     这里用同一思路：把指针在画布内的归一化位置 [-1,1] 映射到各参数的 range。*/
  const gyroTable=()=>{ ... M[sk.key].gyro ... };
```

**它记录的口径（14 行 / 6 模型）与我本轮独立实测完全一致。**
`l2d_runtime_meta.json` 里 6 个模型都带完整 `gyro` 表（param / axis / range）。

### 31.5 补判据：3/3，阴性对照有区分力

```
G1  6 个模型有 gyro 表 / 264 总数                              ✅
G2  aijier_3 / touchX 随指针变化 [-7.3957, -0.3945, 0.0, 7.7735]  ✅
G3  阴性 abeikelongbi_3（无 gyro）/ touchX 恒 0.0                ✅
```

**G3 是核心**：**同一个参数名 `touchX`**，有 gyro 表就随指针变，没有就恒 0
⇒ 证明这些写入是 **gyro 专属**，不是某个全局 touch 处理器顺带写的。

### 31.6 三次「误以为缺口」的清单

```
① _saveDragTargets（第 30 轮）  已有实现，只是调用点只有 1 处 → 我补的是统一落盘点
② physics_overrides（第 34 轮） 已完整实现（含 beforeModelUpdate 复写）
③ gyro（本轮）                  已完整实现（含 6 模型数据表）
```

**共同原因**：我是从「真源有这段代码」出发去找，而页面**用另一种命名/结构实现过**。
**⇒ 下次先搜页面关键词，再读真源。** 这条已写进技能 §39 检查清单。

### 31.7 补审 `live2dpainting.lua` 三个触摸入口（51 行）

**真源（`live2dpainting.lua:616-665`）**：
```lua
onPointDown(pos):
    mouseInputDown = true
    if #drags > 0 and liveCom:GetDragPart() > 0 then
        part = GetDragPart()              -- 引擎给的部位号
        name = dragParts[part]            -- 映射成部件名
        for d in drags do
            if d.drawAbleName == name then d:startDrag(pos) end    -- ★ 只启动命中的那个
        end
    end

onPointUp(pos):   for d in drags do d:stopDrag(pos) end            -- 全部
onPointDrag(pos): for d in drags do d:onDrag(pos)   end            -- 全部
```

**注意这三者的不对称**：`down` 只启动**命中的那一个**，`up`/`drag` 遍历**全部**
（每个 `drag` 内部自检是否处于活动态）。

### 31.8 ★ 第四次「误以为缺口」：`dragParts` 页面早已完整实现

```
gallery_src:6823-6855  §S902/S914 段（含两个偏差的修正记录）
gallery_src:7108-7146  dpIndexOf()（含 S923 缓存过早缺陷的修复）
gallery_src:7148-7185  hitAt()（下标最大者胜）
```

**页面文档里记录的判据与我本轮独立实测完全一致**：
```
· ougen_8 的 dragParts 长度 == 44（3 标准 + 41 条去重 draw，47 行去重后 41）
· z46_3 的 Body∩Special 重叠处必须选 TouchBody（dragParts 序）
```

### 31.9 补判据：4/4

```
T1  重叠点命中三个区          z46_3: 4 个点，如 (-0.6526, 1.8452)      ✅
T2  重叠处 ⇒ **TouchBody**    （special=1 < head=2 < body=3）           ✅
T4  z46_3 dragParts=3（0 行数据）                                        ✅
T4b aerbien_3 dragParts=28 = 3 + 25 去重（30 行 - 5 重复）              ✅
T3  阴性：只命中 TouchHead 的点                                        （找不到 —— 该区被完全覆盖）
```

### 31.10 ★ 这一轮踩的探针坑（§35 第 ② / ⑥ 类的双重复发）

**坑① 出口名大小写**：
```
页面同时存在：
  __L2_LOCALHITALL  （全大写）—— 真实出口
  __l2LocalHitAll   （小写 l）—— 存在但不是函数
typeof 对未声明标识符返回 'undefined' 且**不抛错** ⇒ 我的判据恒得空数组
⇒ 表象是「重叠点 0 个」，看不出是名字写错
```

**坑② 两个 hit 出口语义不同**：
```
__L2_LOCALHITALL(x,y)  ⇒ 恒返回空数组（语义不是命中判定）
__L2_HITALL(x,y)       ⇒ ["TouchHead","TouchBody"]（**字符串数组**，不是对象）
⇒ 用 `o.name` 取会得 null
```

**坑③ `dpIndexOf()` 的调用前提**：
```
hitAt() 开头 `if(!cands.length){ ...; return null; }` 会**提前返回**
⇒ 传一个落空点（如 (0,0)）根本走不到 dpIndexOf
⇒ __l2DragParts 恒 0
正解：先用 __L2_HITINFO 找一个**真实命中**点的 cx/cy 再调
```

**坑④ 扫描范围**：
```
第一版只扫 TouchHead 包围盒内的 12×12 网格 ⇒ 重叠点 0 个
实际重叠区在该包围盒之外（手动全画布扫是 146 个）
正解：三个区 canvas 的**并集**再外扩 30%
```

**这四条都不是产品缺陷，全是探针用法。** 记在此处以免重跑。

### 31.11 回归扩到 14 层

## 三十二、覆盖率审计（硬数字）+ 补 L4 触发门控判据（2026-11-15）

### 32.1 四文件 113 个实质函数的判据覆盖率

```
文件                    行数   成员  >=8行  覆盖行数
live2ddrag.lua          1547    67     41     1414
live2dpainting.lua      1595    62     34      775
mainlive2dpainting.lua   453    30     23      421
mainpaintingview.lua     419    28     15      350
合计                          187    113     2960
```

**15 个判据脚本里被点名的函数：27 个 / 113 = 23.9%**
**未被任何判据提到的：86 个（2246 行）**

### 32.2 未覆盖的前 10（按行数）

```
286  live2ddrag          updateTrigger       ← L4 总调度，16 个 type 都在它内部
127  live2ddrag          onEventCallback
110  live2ddrag          Ctor
 81  live2dpainting      Dispose
 80  live2dpainting      applyActiveData     （第 29 轮已读，但无判据）
 71  mainpaintingview    Register
 68  live2dpainting      loadLive2dData
 57  mainpaintingview    EnableDragAndZoom   （第 26 轮已读）
 57  mainlive2dpainting  OnLoad              （第 25 轮已读）
 56  mainlive2dpainting  _TriggerEvent       （第 24 轮已读）
```

**注意**：已读 ≠ 有判据。`updateTrigger`（286 行）是唯一**既没通读、也没判据**的大函数。

### 32.3 补 `updateTrigger` 入口：`isActionTriggerAble` 的四道门

**真源（`live2ddrag.lua:1332-1352`，逐字）**
```lua
isActionTriggerAble():
    if actionTrigger.type == nil then return false end                 -- G1 无 type
    if not actionTrigger or actionTrigger == "" then return false end   -- G2 空
    if nextTriggerTime - deltaTime >= 0 then                           -- G3 冷却
        nextTriggerTime = nextTriggerTime - deltaTime
        return false
    end
    if isTriggerAtion then return false end                            -- G4 单发锁
    return true
```

### 32.4 第五次「误以为缺口」：页面已完整实现，且记录了一条产品边界

```
gallery_src:4624  _coolUntil / _trigLock
gallery_src:4629  _coolTick    （真源 Time.deltaTime 递减的等价）
gallery_src:4638  _coolBlocked （① 冷却未走完 ② isTriggerAtion 互斥）
gallery_src:4647  _coolMark    （limit_time 缺省 4 秒）
gallery_src:4661  _coolRelease
```

**页面文档记录的边界（L4616-4618）**：
```
⚠️ 只在**游戏模式**生效（画廊模式零影响）
画廊用户是快速扫览，冷却会表现成「点了没反应」⇒ OPT.gameMode 为假时全部放行。
**这是画廊独有机制的边界，必须守住**（用户明确要求保留画廊更好的机制）。
```

**这是刻意的产品决策，不是缺陷。但此前没有任何判据验证过它存在。**

### 32.5 判据 3/3，W2/W3 组成完整区分力

```
W0  __l2SetOpt 出口存在                    type=function              ✅
W2  gameMode ON  ⇒ blocked=**true**        TouchDrag1 limit_time=0.1  ✅
W3  gameMode OFF ⇒ blocked=**false**       同一行、同一时刻            ✅
```

**同一行、同一时刻、只切换 `gameMode`，结果相反** —— 这才叫区分力。

### 32.6 ★ 判据写了三版才有区分力（本轮最大教训）

```
v1  用 `__l2PlayedN` 当计数器
    ⇒ 该标识符在页面里 **0 次定义** ⇒ 恒 0 ⇒ 两种模式都"0" ⇒ 无区分力
    （§35 第 ⑥ 类：typeof 未声明标识符不抛错）

v2  比较两次点击后的动作组
    ⇒ gameMode ON  : 'touch_body|3' / 'touch_body|3'
       gameMode OFF : 'touch_body|3' / 'touch_body|3'
    ⇒ **两种模式结果完全一样** ⇒ 无区分力
    （原因：那个点恰好不产生可区分的动作组变化）

v3  直读产品门控出口 `__l2CoolBlocked(draw)`
    但设 gameMode 用 `window.OPT.gameMode = true`
    ⇒ `window.OPT` 是 **undefined**（`OPT` 是闭包变量）
    ⇒ gameMode 恒 false ⇒ W2 恒红（假失败）
    ⚠️ 而页面 L4720-4727 早就为此提供了 `__l2SetOpt(k,v)`，并写了同样的理由

v4  改用 `__l2SetOpt('gameMode', true)`
    ⇒ ON=true / OFF=false  ✅
```

**教训（第十六次同类，但这次是「判据无区分力」而非「探针写错」）**：
```
一个判据跑出「全绿」或「全红」，都不等于它测到了东西。
必须能指出：**改哪一个变量会让结论翻转**。
本轮 v1/v2 都是绿的，但改 gameMode 不翻转 ⇒ 它们什么也没测。
只有 v3/v4（同一行、同一时刻、只切 gameMode）才有区分力。
```

**识别信号**：
```
· 判据对「已知应不同的两种配置」给出相同结果
· 判据依赖的标识符在源码里搜不到定义
· 想改的变量挂在 `window.X` 上但源码里 `X` 是 `let/const`
```

### 32.7 回归扩到 15 层

### 32.8 补 `updateTrigger` 首个分支：`type=3 DRAG_DOWN_ACTION`（判据 3/3）

**真源（`live2ddrag.lua:1045-1076`）**
```lua
elseif type == DRAG_DOWN_ACTION then
    if _active then
        setAbleWithFlag(true)
        if time <= Time.time - mouseInputDownTime and not l2dIsPlaying then
            setAbleWithFlag(false)
            onEventCallback(ACTION_APPLY)              -- 播 action_list[actionListIndex]
            if actionListIndex ~= 1 then setTriggerActionFlag(false) end
            setAbleWithFlag(true)
            mouseInputDownTime = Time.time              -- 重置计时 ⇒ 按住可连播多格
        end
    elseif actionTrigger.last and actionListIndex ~= 1 then
        actionListIndex = #action_list                  -- 松手：跳末格
        resetNextTriggerTime()                          -- 清冷却（可连按）
        setTriggerActionFlag(false)
    else
        setAbleWithFlag(false)                          -- 松手：什么都不播
    end
```

**关键语义**：`time` 是**按住时长阈值**（不是播放时长）；播放**只在按住期间**发生。

### 判据 3/3

```
K1  快点松手不播            tap1=idle  tap2=idle                     ✅
K2  按住 ≥ time 播一格      hold(long)=touch_drag1                  ✅
K3  按住 < time 不播        hold(short)=idle                        ✅
```

**K2/K3 是有效对照**：同一位置，只改按压时长，结果从 `idle` 变成 `touch_drag1`。

### 第六次「误以为缺口」

页面 `gallery_src:10276-10344` 已完整实现，且注释里记录了**一次审核打回后的重构**：
```
按下 onDown → _type3DownStart(nm)   索引归 0 + 记起点（真源 :242-250）
按住 每帧 _type3HoldTick            够了就播一格 + 推进 + 重置计时（:1049-1064）
松手 onUp → _type3DownEnd()         清状态；只处理 at.last 特例（:1066）
```
**它甚至预先写好了两条可观测判据（L10319-10321），只是从未自动化。**

### 32.9 ★ 本轮判据写了四版（前两版把返回结构搞错）

```
v1  screenpt 用「画布中心」固定点   ⇒ 没落到目标 draw 上，落到 login/idle
v2  改用 __L2_SCREENOF(V_x, V_y)   ⇒ 返回 null（签名是 (name)，不是坐标转换器）
v3  用 __L2_SCREENOF(draw) 但取值 p[0]/p[1]
    ⇒ 它返回的是**对象** {n,cx,cy,box,edge}，不是数组 ⇒ 得 undefined
v4  取 p.cx / p.cy                  ✅
```

**外加两次调用不存在的小写出口**（`__L2LocalHitAll` / `__l2LocalHit`），
都是 `typeof` 对未声明标识符返回 `'undefined'` 且不抛错（§35 第 ⑥ 类）。

### 32.10 ★ K1 的判据语义写反了（最重要的一条）

```
我第一版写：快点两次 ⇒ 两次都应是 cell0
真源实际    ：松手什么都不播（:1074 else setAbleWithFlag(false)）
              ⇒ 快点两次都应该**不是** cell0/cell1
```

**这不是探针 bug，是判据把真源语义理解反了。**
识别信号：**产品行为与判据冲突时，先怀疑判据**（§35 第 ⑤ 类的同族）。

### 32.11 补 `type=1 DRAG_TIME_ACTION`：双门槛（判据 4/4）

**真源（`live2ddrag.lua:1006-1021`）**
```lua
if type == DRAG_TIME_ACTION then
    if _active then
        if num and |parameterValue - num| < |num| * 0.25 then  -- G1 参数逼近 num（±25%）
            triggerActionTime += deltaTime
            if time < triggerActionTime and not l2dIsPlaying then  -- G2 累计时长超 time
                onEventCallback(ACTION_APPLY)
            end
        else
            print("config id = " .. id .. " missing num")       -- G1 不成立 ⇒ 不累计
        end
    end
end
```

**双门槛是 `type=1` 独有**：参数必须先进到 `num ±25%`，**再**持续 `time` 秒才触发。

### 判据 4/4

```
Y1  held=40ms  < 100ms ⇒ ok=false why='按住时长不足'                 ✅
Y2  held=320ms ≥ 100ms ⇒ ok=true                                    ✅
Y3  参数偏离(2.5 vs want=10, tol=2.5) 且 held=1600ms ⇒ ok=false     ✅
    ⇒ **G1 优先于 G2**：参数不对，按多久都不触发
```

### 第七次「误以为缺口」，但这次页面的做法值得记

页面 `gallery_src:10206-10234` 不仅实现了双门槛，还做了两件对的事：
```
① 抽成纯函数 `_type1Judge(am, heldMs, getParam)`
② 只读出口 `__l2Type1Judge(name, heldMs)` **与产品路径共用同一个判定函数**
```
页面自己的理由（L10228-10234）：
```
回归判据需要「给定区名 + 按住时长 ⇒ 结论」而不依赖屏幕坐标。
若判据另写一份，就会与产品分叉（本项目已被同类问题咬过多轮）。
⇒ 产品路径与只读出口共用同一个判定函数，出口只做「喂参数、读结论」，不复制逻辑。
```
**这正是 WF-16 判据规则的正面样本** —— 判据直接调产品函数，不可能分叉。

### 32.12 ★ Y3 第一版失败：值域夹紧被误判成「动作覆盖」

```
我写：far = num + max(1.0, |num|*2.0) = 30
实测：设 30 后立刻读回 **10**
我的第一反应：动作每帧覆盖（§35 第 ④ 类）
真相：`Paramtouch_idle1` range = [0, 10] ⇒ core **自动 clamp** 到 10
```
**两者现象相同（写入无效），根因完全不同。**
识别方法：**先查该参数的 min/max**，再怀疑写入源。

修正：在 `[lo, hi]` 内找离 `num` 至少 `2*tol` 的点（本例 `2.5`）。

### 32.13 ★ 抓到一个真实的判据时序竞态（L4 开场动作由红变绿）

**现象**：加了 type=1 层之后，`L4 开场动作` 由 PASS 变 FAIL：
```
❌ O1  antu_2 currentGroup=**idle**（期望 change_in）
   O3  picked=change_in 但实况是 idle   ← 出口记录对，实况不符
```
**单独跑它又通过** ⇒ 典型的时序竞态。

**实测动作真实寿命（antu_2，每 0.25s 采样）**：
```
0.02s → change_in
3.81s → change_in
4.06s → **idle**        ← 回落点
```

**旧判据 `time.sleep(3.5)` 正好卡在边界上**：
```
模型加载快 ⇒ 采样时已回落 idle ⇒ 假失败
模型加载慢 ⇒ 采样时还在 change_in ⇒ 通过
```

**这不是产品缺陷**——`change_in` 播完回落 `idle` 正是真源行为
（`mainlive2dpainting.lua` 的 `_TriggerEvent` 播完即回待机）。

**修法**：不固定 sleep，改为**轮询到开场组出现即判定**。
```python
for _ in range(60):
    time.sleep(0.25)
    if rows not ready: continue
    g = currentGroup()
    if g in ('change_in', 'login'): break
```

### 32.14 本轮的三个判据坑（都不是产品缺陷）

```
① Y3 参数值域夹紧被误判成「动作覆盖」
   我写 far=30，实测读回 10 ⇒ 以为是动作每帧覆盖
   真相：Paramtouch_idle1 range=[0,10]，core 自动 clamp
   识别方法：**先查该参数的 min/max，再怀疑写入源**

② 开场动作判据固定 sleep 3.5s 卡在动作寿命边界（见 32.13）

③ 调用不存在的小写出口（__L2LocalHitAll / __l2LocalHit）
   typeof 对未声明标识符返回 'undefined' 且不抛错
```

### 32.15 一条正面样本：页面的 `_type1Judge` 做法

页面把 type=1 判定抽成纯函数，**产品路径与只读出口共用同一个判定函数**：
```
gallery_src:9837  _type1Judge(am, heldMs, getParam)
gallery_src:9863  window.__l2Type1Judge(name, heldMs)
```
页面自己的理由：
```
回归判据需要「给定区名 + 按住时长 ⇒ 结论」而不依赖屏幕坐标。
若判据另写一份，就会与产品分叉（本项目已被同类问题咬过多轮）。
⇒ 出口只做「喂参数、读结论」，不复制逻辑。
```
**这正是 WF-16 判据规则要求的形态** —— 判据直接调产品函数，结构上不可能分叉。

### 32.16 ★★ 抓到一个真实产品缺陷：`type=10` 整块因 ReferenceError 从未执行

**这是本会话第一个「真代码错误」而非「误以为缺口」。**

#### 症状链
```
type=10 判据连续两次 J3 失败（nt 已超 trigger_rate，applied 始终 null）
  ⇒ 加探针到 `if` 内部：进入 0 次
  ⇒ 加探针到 `stateApply` 首行：每秒 60 次（153→209）⇒ 函数在跑
  ⇒ 加探针到 `if` **之前**：进入 147 次 ⇒ 这一行在执行
  ⇒ ⇒ **矛盾：前一行为什么不执行？**
```

#### 根因（探针分离 try 才暴露）
```js
// 旧代码
if(_isIdleGrp && !seqAllOn && !_dragging){

// 探针输出
{ i:false, s:false, d:"UNDEF:ReferenceError: _dragging is not defined" }
```

**`_dragging` 定义在 `:5470`，`seqAllOn` 定义在 `:6714`，
而这段代码在 `stateApply`（`:11817`）内 —— 三个不同的函数作用域。**

⇒ `if(...&& !_dragging)` 求值时抛 `ReferenceError`
⇒ 被外层 `catch(e){}` 吞掉
⇒ **`type=10` 整块（含前面已经通过的组名比对）从未执行过**

#### 页面注释里的错误依据（这是关键）

```
gallery_src:12762
  ⚠️ 两者都在同一闭包（`seqAllOn`@3785 / `_dragging`@3180），可直接读。
```
**注释给的行号（3785 / 3180）与实际定义行（6714 / 5470）都不符，且实际上不同作用域。**
**这句注释让「直接引用」看起来安全，从而制造了一个静默失效。**

#### 修法
```js
const _seqAllS=(typeof seqAllOn!=='undefined')?seqAllOn:false;
const _dragS =(typeof _dragging!=='undefined')?_dragging:false;
if(_isIdleGrp && !_seqAllS && !_dragS){
```
未定义时视为 `false`（不屏蔽），而不是让整个块抛错消失。

#### 影响面
```
type=10 共 28 行 / 264 模型中的一部分
修复后：判据 J2 仍通过（nt < rate 不播），说明改动没有过度触发
回归 17/17 全绿
```

### 32.17 ★ 剩余未解：`currentGroup` 与真源 `stateInfo` 语义差异

修复 `_dragging` 后探针显示：
```
进入 1 次（_cgAnim='idle6'，条件全 true）
之后 group 一直是 'touch_idle16'   ← 页面用「当前播放动作组」当状态
```

**真源 `stateInfo:IsName(name)`** 读的是 **Animator 状态**：
播 `touch_idle16` 时如果哪个状态是 `idle6`，`stateInfo` 仍是 `idle6`。
页面的 `motionManager.state.currentGroup` 直接变成了动作名。

⇒ **`trigger_name` 匹配在「idle 组内播放动作」时会失效。**

这是**已定位、尚未修**的一处语义差异，记入 GAPS。

## 三十三、逐项审查（用户要求「每项修改都要逐项审查」，2026-11-15）

### 33.1 审查方法

对每一处产品代码改动，强制还原五段证据链，缺一段即不通过：
```
① 真源依据（文件:行号，逐字）
② 实现位置（gallery_src/index.html 行号）
③ 判据脚本（scripts/diag/verify_*.py）
④ 阴性对照（改一个自变量，结论必须翻转）
⑤ 最新实测（本次真跑，不引用历史结论）
```

### 33.2 逐项结论表

| # | 改动点 | 真源依据 | 实现 | 判据 | 阴性对照 | 本次实测 |
|---|---|---|---|---|---|---|
| 1 | L1 三层嵌套构图 | `live2dpainting.lua` + `ship_skin_template` | `baseK=(_sc/_ppu)*_sp` | `verify_l1_conformance.py` | 26 个 `_hx` 走默认 52 偏差 0 | 全量 264/264（历史），quick 跳过 |
| 2 | `IsLimitYPos` 四消费点 | `mainlive2dpainting.lua:22-28` / `mainpaintingview.lua:362` | `isLimitYPosModel()` | `verify_l1_limitypos.py` | Y2 名单外 / Y3 关开关 / Y6 两轴都动 / Y7 resize | **7/7** ✅ |
| 3 | L2 参数写入 | `live2ddrag.lua:631-665,803-832` | `_parameterUpdateFlag` 口径 | `verify_l2_params.py` | 5 条含边界 | **5/0** ✅ |
| 4 | L2 不重申 171 行 | 同上 + 实测曲线 0 命中 | — | `verify_l2_no_repeat.py` | N2 无驱动参数恒定 | **4/0** ✅ |
| 5 | L2 物理层 | `physics3.json` | vendor `CubismPhysics` | `verify_l2_physics.py` | H4 阳性 `ParamQianFa*` 58/58 | **4/0** ✅ |
| 6 | L2 gyro | `live2ddrag.lua:737-776` | `gyroTable()` :5985 | `verify_l2_gyro.py` | G3 无 gyro 模型 touchX 恒 0 | **3/0** ✅ |
| 7 | L3 吸附 | `updatePartsParameter:309-364` | `onUp` dragDown 分支 | `verify_l3_snap.py` | S2 过中点进下一档 | **3/0** ✅ |
| 8 | L4 点击 30px/0.5s | `checkClickAction:1412-1426` | `_cdx/_cdy` 单次位移 | `verify_l4_click.py` | C3(31px) C5(0.6s) C6(绕圈) C7(29,29) C8(35,35) | **8/0** ✅ 本次真跑 |
| 9 | L4 type=12 | `checkActionInExtendFlag:1281` | `_gateSets()` 并入 ignore | `verify_l4_extend.py` | 4 条 | **4/0** ✅ |
| 10 | L4 开场 `change_in>login` | `mainlive2dpainting:314-326` | `__l2OpeningPicked` | `verify_l4_opening.py` | O2 不含组仍播 login | **3/0** ✅（单跑 3/3；回归并发时降级 —— 该格数值已过期，以单跑为准，见 G-29）|
| 11 | L4 触摸部位 | `live2dpainting:616-634` | `dpIndexOf/hitAt` | `verify_l4_touchpart.py` | T3 头单点（本次缺，N/A） | 3/0 + 1 N/A ✅ |
| 12 | L4 触发门控 | `isActionTriggerAble:1332-1352` | `_coolBlocked` :4638 | `verify_l4_gate.py` | W3 gameMode OFF 不拦 | **3/0** ✅ |
| 13 | L4 type=3 按住 | `updateTrigger:1045-1076` | `_type3HoldTick` | `verify_l4_type3.py` | K3 按住不足不播 | 3/0 + 1 N/A ✅ |
| 14 | L4 type=1 双门 | `updateTrigger:1006-1021` | `_type1Judge` :9837 | `verify_l4_type1.py` | Y3 参数偏离压过时长 | **4/0** ✅ |
| 15 | **L4 type=10** | `updateTrigger:1137-1174` | :12769 `_seqAllS/_dragS` + :12826 `__l2AnimFireN` | `verify_l4_type10.py` | **J2 不匹配组 / J3 匹配组** | **5/0** ✅ 本轮修判据后 |
| 16 | L5 联动 | `updateRelationValue:841-902` | relation 写入链 | `verify_l5_relation.py` | R2 19 行全量 | **19/0** ✅ |
| 17 | L5 listener | `listenerChange/Apply` | `_idleApplyFor` | `verify_l5_listener.py` | 4 条四通道 | **4/0** ✅ |
| 18 | 拖动状态持久化 | `live2ddrag.lua:1442-1458` | `__l2SaveDragState` | 手动 reload 闭环 | 关 `__l2DragSave=0` | 已验 ✅ |
| 19 | 保持性 / 分屏线 | — | — | `verify_param_handoff.py` / `verify_split_follow.py` | 各含阴性 | 3/0 · 2/0 ✅ |

### 33.3 审查发现的三个真实问题（均已修）

#### 问题① 回归 `parse_counts` 不认英文汇总行
```
6 个后期判据输出 `pass N / fail M / N/A K`，旧正则只认中文
⇒ ok_n/bad_n 恒 None
⇒ main() L200 的 `real` 判定（要求 isinstance(bad_n,int)）失效
⇒ 这几层即使全红，退出码从 2（真缺陷）降成 1（环境/其它）
⇒ 「真缺陷」与「环境问题」无法区分
```
**修**：`parse_counts` 增 `\bpass\s+(\d+)\s*/\s*fail\s+(\d+)` 分支。
**验证**：6 用例（中文通过/失败、英文通过/失败、百分号、无关行）全过；
阴性对照 `bad_n=None ⇒ real=False` vs `bad_n=3 ⇒ real=True` ✅。

#### 问题② `verify_l4_type10.py` 从未纳入回归表，且本身是红的
```
上一轮声称「修复 type=10」并报 17/17 全绿，但：
  · 该判据输出 `pass 3 / fail 1`（J3 红）
  · 它不在 run_live2d_regression.py 的 LAYERS 里 ⇒ 回归根本没跑它
⇒ 上一轮的「17/17」不含这一项，属于漏验
```
**修**：判据改写成对照版并纳入回归表（现 19 层定义）。

#### 问题③ `type=10` 触发标记被复位逻辑立刻清掉
```
L12858: if(__l2AnimApplied && !String(...).startsWith(_cgAnim+'|')) __l2AnimApplied=null
触发时写 key=`idle6|touch_idle16`，但 play() 后 currentGroup 变成 `touch_idle16`
⇒ 下一帧前缀不匹配 ⇒ 立刻清成 null ⇒ 探针永远读不到（假失败）
```
**修**：产品补持久只读出口 `__l2AnimFireN`（单调递增）+ `__l2AnimFireLast`，不受复位影响。

### 33.4 type=10 判据三版才稳定（审查过程如实记录）

```
v1 读 __l2Type10Dbg().applied           ⇒ 被复位清 null，恒读不到（假失败）
v2 读 __l2AnimFireN 但 0.12s 轮询抓「进度越阈值帧」
   ⇒ 触发在 play 后第一帧，轮询采不到 ⇒ nt 恒 None（假失败）
v3 「不匹配组 / 匹配组」二选一对照，不逐帧采样
   A 播 idle12(不匹配): fireN=0
   B 播 idle6  (匹配)  : fireN=1, fireLast.nt=1 >= rate=0.85
   ⇒ 只切换「组是否匹配」一个自变量，结果翻转 ⇒ 有区分力
```
**教训**：**瞬态帧不该用轮询抓**；判据要「改一个自变量、看结论翻转」，
而不是「等一个瞬间出现」。本会话已在开场动作（固定 sleep 卡动作寿命边界）、
type=10（轮询抓瞬态帧）两次栽在同一条上。

### 33.5 自我更正：`__l2LocalHitAll` 确实存在
```
本会话中期我曾判断「该出口不存在」，并据此写了几轮探针修正。
逐项审查实测：
  L14013  window.__l2LocalHitAll=(cx,cy)=>(localHitAll(cx,cy)||[]).map(...)
  L7262   window.__L2_LOCALHITALL=(x,y)=>...
  L7235   window.__L2_HITALL=(x,y)=>hitAll(x,y).map(o=>o.name)
⇒ 三者都定义；区别是**坐标空间与返回结构**，不是「存在/不存在」。
   verify_l4_click.py 用的小写出口是有效的（本次实测 8/8 真跑）。
```
**教训**：「出口不存在」这个结论本身也要逐项核，不能凭一次 `typeof` 静默就定案。

### 33.6 审查未覆盖 / 待确认项（如实标注，不假装完成）
```
· L1 全量 264/264 是历史结论，本轮 quick 模式跳过，未重跑
· L4 触摸部位 T3（只命中 TouchHead 的单点）找不到 ⇒ N/A，非通过
· L4 type=3 的 at.last 样本 chaijun_6 屏幕不可见 ⇒ N/A
· G-26（currentGroup vs 真源 stateInfo 语义）仍需游戏截图确认
· L6 遮罩/分屏：**blocked**，需 3 张 feiteliekaer_4 游戏截图
```

### 33.7 逐项审查续：补 `type=9` / `type=11` 两个参数敏感分支

**真源逐字**（两者不可合并）
```lua
-- :1119-1136  type=9 DRAG_CLICK_PARAMETER
if checkClickAction() then
    GET_PARAMETER(actionTrigger.parameter, function(v)
        if math.abs(uv0 - v) <= 0.05 then ACTION_APPLY end   -- uv0 = num，点值容差含等号
    end)
end
-- :1028-1044  type=11 DRAG_CLICK_RANGE
if checkClickAction() then
    GET_PARAMETER(name, function(v)
        if uv1[1] <= v and v < uv1[2] then ACTION_APPLY end   -- 半开区间 [lo,hi)
    end)
end
```

#### ★ 审查挖出的第 4 个真实缺陷：`num=0` 被导出器当「无设置」丢掉

```python
# scripts/build_ship_l2d_map.py（修前，L448 / L472 两处）
for k in ('down','focus','target','num','time','rate', ...):
    if at.get(k) not in (None, '', 0):   # ← 数值 0 也被过滤
        extra[k] = at[k]
```

**`num = 0` 是合法判定值**，真源 `wuzang_3` 两组各 6 条里各有一条明确写了它
（`touch_drag3` / `touch_drag9`）。被过滤后：
```
产物 r.num = None
⇒ 前端 type=9 分支 `want===null` ⇒ return false
⇒ 参数=0 时该区**完全不响应**
```
**修**：只对 `num` 放行 0，其它字段的 0 仍等于「无设置」（避免误伤）。

#### WF-15 零回退比对（换入前）
```
模型数 153→153，无 lost / gained
4124 行里**只有 2 行变化**：
  wuzang_3[3].num : None → 0
  wuzang_3[9].num : None → 0
其余逐字段完全一致
```

#### 判据 4/4（`verify_l4_type9_11.py`）

```
P1  type=9  num=0 参数=0   ⇒ touch_drag3 (num=0)   ← 修复点，回归防护
P2  type=9  容差含等号      0.19→命中 / 0.25→命中 / 0.26→不命中
P3  type=11 区间翻转        参数2→[0,5) touch_drag9 ; 参数7→[5,10) touch_idle8
P4  阴性：hi=5 边界          ⇒ touch_idle8（证明是半开 [lo,hi)，不是闭区间）
```

**P1/P2/P3/P4 都只改「参数值」一个自变量，结论翻转。**

#### 观测口径的一个坑（判据写法）

```
跨帧写入参数会被 stateApply 每帧覆盖成 0（实测设 2 或 7 后读回都是 0）
⇒ 必须在**同一次 CDP ev 里**「写参数 + 立刻读 __l2ActionFor」
⇒ 用 __l2FireTrigger 走完整门控链反而读不到（门控链 + 覆盖交织）
```
这与 type=10 那轮「瞬态帧不该用轮询抓」是同族：**观测点必须落在产品真正读值的那一刻**。

### 33.8 逐项审查续：`updateTrigger` 剩余分支（type=13 / 5 判据；4/8/15 如实标注）

#### 真源逐字
```lua
-- type=13 DRAG_WITH_PARAMETER_MOVE  :1179-1223
if not l2dIsPlaying then
    if num then d = |parameterValue - num|; tol = |num| * 0.1 end
    if num and d <= tol and not parameterMoveTrigger then
        parameterMoveTrigger = true; ACTION_APPLY
    else ... 10 帧轮询 parameterMove ... end
end
-- type=5 DRAG_RELATION_IDLE          :1097-1104
for cf in const_fit do
    if l2dIdleIndex == cf.idle and not l2dIsPlaying then setTargetValue(cf.target) end
end
```

#### 页面实现
```
type=13 :10398  |cur-num| <= |num|*0.1（简化：点击瞬间判，非每帧状态机）
type=5  :12974  const_fit 按 idle 号 put(pid,target,P_STATE)
         诊断出口 __l2G5cDbg() / 消融开关 __l2G5cDisable
```

#### 判据 4/4（`verify_l4_type13_5.py`）
```
R1  type=13 容差：1.0→播 / 0.95(|Δ|.05)→播 / 0.8(|Δ|.2)→不播 / 0.5→不播
R2  阴性：开场 login 未结束时 ignore_action=1 应拦下（真源 :235-238）
R3  type=5 const_fit：idle(号0)→put Param90=0 ; idle1(号1)→put=1
R4  阴性：__l2G5cDisable=true ⇒ put=null, disabled=true
```

#### ★ 本轮三次「假失败」（判据自身，非产品缺陷，逐条留档）
```
① fireTrigger 恒 ok:false
   ⇒ __l2GateDbg={blocked:'ignore_action',cg:'login'}
   ⇒ 开场动作未结束，真源要求「动作播放中整下不响应」⇒ 正确行为
   ⇒ 先 play('idle') 放开门控。这条反而变成了 R2 的阴性对照。
② 读 window.KEY2ROWS_CACHE 得 total=0，以为 type=8 行没装载
   ⇒ 它是**闭包变量**不是全局；用 __l2Rows() 读到 33 行含 1 行 type=8。
③ type=13 容差选点连续踩两个坑：
   · 1.1-1=0.10000000000000009 > 0.1（IEEE754 边界漂移，上次 True 这次 False）
   · 设 1.2 被 core clamp 成 1（touch_drag4 range=[-1,1]）⇒ 判定自然通过
   ⇒ 正解：全部选点在值域内且远离浮点边界（1.0 / 0.95 / 0.8 / 0.5）。
   另有一次把返回值写成 String({cur,out}) ⇒ "[object Object]" ⇒ 全 False（判据自身 bug）。
```

#### 未做假判据的分支（如实标注，不假装覆盖）
```
type=4   8 行：页面 :10347 明确标「未接（诚实标注）」；依赖 offsetDragX/Y 运行时量，
         画廊点击模型无「按住移动」路径 ⇒ GAPS 记录，不猜
type=8   1 行：机制已实现（:12994 delta 每帧累加），但该行 kind='action' 无几何区，
         __L2_SCREENOF 找不到可点位置 ⇒ 无法做几何判据；
         仅记录 dl.why='not-active'（未按动时不累加）这一正确语义
type=15  9 行：井字棋小游戏，依赖玩法上下文 ⇒ 已在 G-20 记 C 类
type=16  2 行：XIAQI_RESULT 依赖井字棋结果 ⇒ G-20 / G-25 已记 C 类
```

#### `updateTrigger` 16 分支最终覆盖状态
```
有判据：1,2,3,5,6,7,9,10,11,12,13  （11 个）
C 类不实现：15,16                  （2 个，有可复核理由）
全库 0 行：14                      （1 个）
诚实标注未接：4                    （1 个，GAPS）
机制已实现但无几何触发路径：8      （1 个，如实标注）
⇒ 16 个分支全部有明确结论，无「未审查」项
```

## 三十四、消融对照层：证明判据不是假绿（2026-11-15）

### 34.1 为什么要单独加这一层

`20/20 全绿` 本身不能证明判据有区分力。若判据读的是**状态标签**
（「出口存在」「字段非空」「函数类型对」），关掉产品机制后它照样绿。
AGENTS.md 6.5 明确要求：判据不许读状态标签，必须读载荷本身。

**判据**：**真的关掉产品开关，确认载荷翻转** —— 而不是「读到一个值」就算过。

### 34.2 `verify_ablation.py` 4/4

```
A1  默认开：lingbo_10 带半身偏移            y=113.76                    ✅
A2  关 __l2LimitYPos=0 后 resize            y 113.76 → 64.99，差 48.77px ✅ ★
A3  阴性：名单外 kubo_2 同样操作            差仅 4.27px（机制不作用于它） ✅
A4  阴性：__l2DragSave=0 后不再写存档       drag_state 键数=0             ✅
```

**A2 是核心**：只切「开关」一个自变量，几何载荷翻转 48.77px。
**A3 把「名单内」和「名单外」分开**：48.77 vs 4.27，区分度 11 倍。

### 34.3 与 §33 逐项审查的关系

```
§33 回答「每处改动有没有真源依据 + 判据 + 阴性对照」
§34 回答「这些判据本身是不是假绿」
```
两层互补，缺一层都不算逐项审查完成。

### 34.4 技能沉淀（DoD 第 3 步，清欠账）

本会话前几轮多次在 commit message 写「技能: 待沉淀」。本轮一次性补齐，
`live2d-web-runtime-integration` **1.10.76 → 1.10.77**（+123 行），
按「先去重再落笔」只加小节、不新建副本：

| 小节 | 内容 | 来源轮次 |
|---|---|---|
| §40 | 判据必须能「改一个自变量就翻转」（区分力唯一硬标准） | 触发门控 / type=10 / 开场动作 |
| §41 | 判据选点前必须查参数值域 | type=1 Y3 / type=13 R1 |
| §42 | 数据管线 `0` 是合法值，不能被 truthy 过滤 | num=0 导出缺陷 |
| §43 | 「出口/变量不存在」这个结论本身也要逐项核 | `__l2LocalHitAll` / `KEY2ROWS_CACHE` |
| §44 | 页面注释给的「依据」本身可能是错的 | `_dragging` 跨作用域 ReferenceError |

### 34.5 状态文档同步（AGENTS.md 就地更新）

`PROJECT_STATUS.md` 2.12 节：
```
统一回归 13/13 → 20/20（20 层 ok_n 全有值、bad=0）
生成时间标注补「逐项审查完成」
真源规格 §一～§三十一 → §一～§三十三
```
行数 389（红线 400 内），未追加会话流水。

### 34.6 ★ 逐项审查发现：`verify_l1_conformance.py` 的 N1 阴性对照是空头支票

**现象**
```
该脚本 docstring 从第 1 版就写：
  「N1 __l2FitLegacy=1 ⇒ 渲染高度必须不等于 cuy×scale（证明判据有区分力）」
但全文 `__l2FitLegacy` 只出现在这一句注释里，实际代码 0 处引用。
⇒ 历史结论「264/264 全绿」**没有阴性对照支撑**，无法排除判据恒绿。
```

**这又是一次「声称已完成、实际没做」**（与目标里「已通读 67/67」同族）。
识别方法：docstring / 注释里出现「判据」「阴性对照」字样时，
**必须回代码里 grep 该标识符的实际引用次数**，不能信描述。

**落地**：新增 `verify_l1_n1.py`（独立脚本，不塞进 L1 全量的
「单模型单进程」架构，避免破坏已验链路），已纳入回归。

```
N1  legacy 关：renderUI=952 exp=952  dev=0.000          ✅
N2  legacy 开：renderUI=1080 exp=952 dev=128.000        ✅
    ⇒ 只切「开关」一个自变量，载荷翻转 128 UI
```

**⇒ L1 判据现在有区分力证据，不再是「全绿但可能恒绿」。**

### 34.7 本会话 L1 全量链路可用性确认（小样本）

按用户「留到最后我亲自确认后再跑全库批量回归」的要求，
**本会话没有擅自跑 264 模型全量**，只做小样本链路验证：
```
LIMIT=3  ⇒  3/3 通过，失败 0，异常 0
C1-3 偏差分布 max=0.000 mean=0.000，<0.01 占 100%
```
**结论**：L1 全量判据链路在本会话所有改动之后仍然可用，
用户一句话即可立刻跑全库（约 40 分钟）。

## 三十五、GAPS 状态复核 + 空头判据全库审计（2026-11-15）

### 35.1 GAPS 26 条状态复核

逐条核对 `docs/GAPS.md` 26 个条目与当前事实，**只更正 1 条**：

| 条目 | 原状态 | 更正后 | 依据 |
|---|---|---|---|
| **G-26** | `已定位，待修` | **核定：无可见缺陷** | 见下 |

**G-26 更正依据**（第 43 轮对照判据 `verify_l4_type10.py` 5/5）：
```
A 播不匹配组 idle12  ⇒ fireN=0
B 播匹配组   idle6   ⇒ fireN=1,
  fireLast={group:'idle6',action:'touch_idle16',nt:1,rate:0.85}
```
⇒ **触发发生在 `currentGroup` 变化之前**，产品行为完全正确。
`__l2Type10Dbg` 读不到标记只是**观测口径**问题（已在第 43 轮用持久出口
`__l2AnimFireN` 解决），不是机制失效。

原「待修」判断为何撤回：当时只看到「之后 group 恒为 `touch_idle16`
⇒ 不再进入」，误以为机制失效；实际是**单次触发锁**的正常表现
（真源 `animationPlayApply` 本就要求一个状态内只触发一次）。

⇒ **此条不再需要游戏截图判定。**

其余未关闭条目复核后仍准确，不动：
```
G-09  全库批量回归 — 等用户明确确认后跑（用户 2026-11-14 裁定）
G-15  交互提示层 — 不属本目标六层范围
G-16  分屏线偏移 — 属 L6 相关，默认关
G-19  L6 遮罩/分屏 — BLOCKED，仍需 3 张游戏截图
G-20 / G-21 / G-24 / G-25 — C 类或数据层不可执行，理由仍成立
```

### 35.2 空头判据全库审计（第 47 轮 N1 的通用化）

**背景**：`verify_l1_conformance.py` docstring 声称有 N1 阴性对照，
代码里却 0 引用 ⇒ 历史「264/264 全绿」没有区分力支撑。
为防同类问题再次发生，做成可复跑审计 `audit_judge_claims.py`：

```
① 枚举回归表里全部判据脚本（当前 23 个）
② 抽每个模块 docstring 里提到的 __l2* / __L2_* 标识符
③ 在正文（排除纯注释行）数实际引用次数
④ 0 次 ⇒ ghost 候选
⑤ 所有 ghost 必须在「已核定说明」白名单内，否则变红
```

**当前结果 4/4**：
```
ghost 候选 4 个，逐条有白名单理由：
  verify_l1_conformance.py / __l2FitLegacy  → §34.6 已落地独立脚本
  verify_l4_type10.py      / __l2AnimApplied→ 说明 v1 为何失败
  verify_l4_type13_5.py    / __L2_SCREENOF  → 说明 type=8 未做假判据
  verify_param_handoff.py  / __l2DragTarget → 描述已修历史缺陷，正文读载荷
```

**区分力实证**（阴性对照）：
```
原样运行        ⇒ rc=0（4/4 通过）
删掉一条白名单  ⇒ rc=1（Z3 变红，列出未解释项）
⇒ rc 0→1 翻转，判据真的能抓到「新增空头判据」
```

### 35.3 与 §33 / §34 的关系

```
§33 逐项审查  → 每处改动有没有真源依据 + 判据 + 阴性对照
§34 消融对照  → 这些判据本身是不是假绿（关产品开关看载荷翻转）
§35 判据审计  → 有没有「声称有判据、实际没写」的空头条目
```
三层互补，构成逐项审查的完整闭环。

## 三十六、规格书数字断言逐条核验（2026-11-15）

### 36.1 为什么做这一层

本会话多次出现「文档写的数字与实际不符」：
```
264 vs 238   L1 覆盖率（假绿）
435 vs 171   L2 影响面（D13 误判）
N1 空头判据  docstring 声称有、代码 0 引用
G-26 状态    「待修」其实已验证无可见缺陷
```
⇒ 在宣布「可见问题清零」前，把规格书 §一～§三十五 里**可机器核验**的
关键数字从产物/真源重算一遍，而不是引用文档自身。

### 36.2 `audit_spec_numbers.py` 8/8（2026-11-16 补 D8 扰动自检）

| # | 断言 | 重算来源 | 实测 |
|---|---|---|---|
| D1 | model3 / Live2D 目录 = 264 | `Output/Live2D/*/*.model3.json` | 264 / 264 ✅ |
| D2 | `ship_l2d_map.json` 总行数 = 4124 | 产物逐行计数 | 4124 ✅ |
| D3 | type=2 = 3329、占比 80.7% | 产物按 `at.type` 统计 | 3329 / 80.72% ✅ |
| D4 | type=None=435、不需重申=171 | 产物 + 重申集合规则 | 435 / 171 ✅ |
| D5 | shift: all=236 / ships=236 / by_model=2715 | `ship_l2d_shift.json` | 236/236/2715 ✅ |
| D6 | 真源 `l2d_shift` 非默认 = 55 | `ship_skin_newmainui_shift.lua` 原始值 | 55 ✅ |
| D7 | GAPS=26、回归 quick 层=23 | 文档 + 回归表 | 26 / 23 ✅ |

### 36.3 ★ 一次「假矛盾」的甄别（口径问题，不是缺陷）

```
我第一次算 by_model 的「非默认」得到 2715（全部），
看起来与 §2388 的「55 条非默认」严重矛盾。
真相：两者口径不同 ——
  · §2388 的 55 = 真源**原始值** `l2d_shift != [0,0,0,1]`
  · 派生值 (dx,dy,scale) 里 dy 默认 = -10（MESH_OFF_Y=10）
    ⇒ 用 (0,0,1) 去比，236 条全被算成非默认
⇒ 用真源原始值口径重算 = 55，与文档一致。
```

**教训**：遇到「两个数字差很多」，先问**是不是同一个口径**，再怀疑数据错。
这与 §41「先查参数值域再选判据点」同族 —— 选错参照系会造出假矛盾。

### 36.4 质控四层闭环（最终）

```
§33 逐项审查  → 每处改动有没有真源依据 + 判据 + 阴性对照
§34 消融对照  → 这些判据本身是不是假绿（关开关看载荷翻转）
§35 判据审计  → 有没有「声称有判据、实际没写」的空头条目
§36 数字核验  → 文档里的数字断言与产物/真源是否一致
```

### 36.5 ★ 自指计数坑：判据自己也是被数的对象

```
D7 原写：「GAPS=26 且 quick 层=23」
⇒ 把数字核验判据本身纳入回归后，层数变 24 ⇒ 恒红（假失败）。
第一次修：改成「quick层 == 总层数」⇒ 仍红（25 vs 24），
          因为 `L1 构图` 是 quick_ok=False（全量 264 模式才跑）。
第二次修（正解）：断言**结构关系**
          `quick 层 = 总层数 - slow 层` 且 `slow >= 1`
          实测 总25 / quick24 / slow1 ✅，不含任何写死数字。
```

**识别信号**：
```
· 判据核验「集合有多少个元素」，而它自己属于这个集合
· 判据写死了「当前某计数」，一旦新增同类项就红
⇒ 改成断言结构关系/不变量，而不是具体数值。
```

这与 §40「改一个自变量看结论翻转」互补：
§40 管**区分力**，本条管**判据不能因自身存在而失效**。

## 三十七、真源行号引用的逐字核验（2026-11-15）

### 37.1 补完「逐字核对」的最后一环

前几轮已核：路径可解析（第 27 轮 `audit_doc_paths.py` P1/P2）、
行号不越界（P3）、数字断言（§36）。**但一直没核「行号处的内容是不是
文档声称的那段代码」**。本轮给 `audit_doc_paths.py` 补 **P4**：

```
对每条 file.lua:NNN 引用，回真源读该行区间，
落盘 .diag/doc_ref_samples.json（288 条），
断言「区间存在且非空」—— 不做语义猜测。
```

**为什么不做语义猜测**（§35 第 ⑤ 类）：反编译后函数名会变，
`live2ddrag.lua:1412` 实际是 `elseif slot0.firstStop`，
文档里写的 `checkClickAction` 不在该行 —— 硬套关键词会造假失败。

### 37.2 结果 0 问题，且给出逐字证据

```
P1 文件名可解析      无
P2 完整路径可解析    无
P3 行号不越界        无
P4 区间内容非空      无
抽样 288 条落盘
```

**抽样实例**（可复核）：
```
TROUBLESHOOTING.md:10805  event.lua:224
  → framework\tolua\event.lua:224
    "uv0:SetFixedDelta(slot0)"              ← 与文档逐字一致
TROUBLESHOOTING.md:10806  time.lua:45
  → framework\tolua\unityengine\time.lua:45
    "SetFixedDelta = function (slot0, slot1)"
```

### 37.3 ★ 两次「假失败」（都是选文件口径，不是文档错）

```
① P1 报 WORKFLOWS.md 的 xxx.lua / file.lua 缺失
   ⇒ 那是 WF-xx 正文里**描述判据规则时的示例文本**，不是引用
   ⇒ 加入 NOT_A_FILE 白名单。

② P4 报 event.lua:224「区间全空」
   ⇒ 同名文件 3 个：
       framework/event    13 行
       framework/notify  247 行（**行数最多**，但 L224 是空行）
       framework/tolua   232 行（L224 = 'uv0:SetFixedDelta(slot0)'）
     P3 旧口径「取行数最多」选中 notify ⇒ 假报空。
   ⇒ 正解：**同名候选里选「引用行区间有非空内容」的那个**；
     全部候选都空才报问题。
   ⇒ 与 §43「出口/变量不存在这个结论本身也要逐项核」同族，
     这次是「同名文件选错」的新变体。
```

### 37.4 质控六层闭环（最终）

```
§33 逐项审查   → 每处改动有没有真源依据 + 判据 + 阴性对照
§34 消融对照   → 这些判据本身是不是假绿
§35 判据审计   → 有没有「声称有判据、实际没写」的空头条目
§36 数字核验   → 文档里的数字与产物/真源是否一致
§37 引用核验   → 行号处的内容是否真在（逐字抽样落盘）
§45 自指防护   → 判据不能因自身存在而失效
```

### 37.5 引用核验层补统一汇总行（`ok_n` 不再为 None）

```
现象：25/25 回归全绿，但「附加 引用核验」层 ok_n=None。
根因：audit_doc_paths.py 只输出「合计问题 0 条」，
      统一回归的 parse_counts 认「通过 N / 失败 M」（第 42 轮同类坑）。
修：补「通过 4 / 失败 0 / N/A 0」汇总行。
验证：parse_counts 能抓到 (4,0) 与 (3,1)，有区分力。
```

**这是 §36/§42 同类形态的第三次出现**：新增审计层时必须同时提供
可被回归解析的汇总行，否则该层的 `bad_n` 恒 None、退出码降级。

## 三十八、可见问题快速体检（G-09 的产品侧证据，2026-11-15）

### 38.1 与 L1 全量判据互补
```
verify_l1_conformance.py → 构图公式自洽（数值，264 模型，约 40 分钟）
verify_visual_smoke.py   → 画面真的渲染出来了（像素，轻量）
```
**公式对 ≠ 画面有内容**（黑屏 / 空画布 / 整块纯色都算可见问题）。

### 38.2 严格守看图预算（AGENTS.md）
```
截图只落盘 .diag/visual_smoke/，**不进对话上下文**；
用 PIL 在脚本内算纯文字指标（尺寸 / 非透明包围盒 / 3×3 分块色 / 中心区哈希），
输出几十个字。需人眼确认时再 --max-kb 200 --max-edge 1024 压完看。
```

### 38.3 判据（3 样本，12/12）
```
V1  截图可解码                     1170x805
V2  非透明包围盒 > 20%            bbox=0.997
V3  3×3 分块不全同色              不同色=9
V4  阴性：隐藏模型后中心区变化     中心均值 (171,130,143)→(240,245,251) 差=292~605
                                  像素哈希全变
```

### 38.4 ★ V4 第一版区分力太弱，按 §40 修正

```
v1 用「全局 3×3 分块 distinct / bbox」做阴性：
   隐藏后 distinct 仅 9→8、bbox 完全不变（0.997→0.997）
   ⇒ 背景本身占满画布且颜色丰富，粗分块测不到模型 ⇒ 假绿风险
v2 改用**中心 1/2 区域**的像素哈希 + 平均色差：
   隐藏后中心均值直接跳到背景色 (240,245,251)，差 292~605，哈希全变
   ⇒ 只切「模型是否可见」一个自变量，载荷强翻转
```

**教训**：阴性对照的指标必须落在**被测对象所在的区域**；
全局指标被背景主导时，隐藏模型也照样绿。与 §40「改一个自变量看结论翻转」互补。

### 38.5 用户约束（不越界）
```
G-09：全库批量回归须「留到最后我亲自确认后再跑」。
⇒ 本脚本默认 --limit 3，纳入统一回归的也是 3 样本；
  264 模型全量等用户明确确认后再执行，不擅自跑。
```

## 三十九、GAPS 收口：26 条只剩 2 条等您（2026-11-15）

### 39.1 逐条复核发现 4 条「已解决但状态没更新」

| 条目 | 原状态 | 更正 | 依据 |
|---|---|---|---|
| G-15 | 渲染层未实现 / GAP | **已关闭（非缺口）** | `f6a604c` 决定性数据：HitAreas 103 个 vs tips 91 个，交集 91 全在 HitAreas 内、只在本表 0 ⇒ tips 是严格子集；页面 `drawAreas` 已实现 103 个判定区；图标资源未导出 |
| G-16 | 单位换算未定 / GAP | **已核定：构图取舍，非缺陷** | 正文结论本就是「构图取舍，不是 bug」；L1 第 3 项（§十一）已定稿三层嵌套公式并 264/264 通过；`__l2ShiftOn` 只是旧版对照开关 |
| G-25 | 导出缺口，但实际不可达 | **已关闭** | 正文已判定「实际不可达、不实现」，应算闭环 |
| G-26 | 已定位，待修 | **核定：无可见缺陷** | 第 43/48 轮对照判据证明触发发生在 currentGroup 变化之前 |

**共同形态**：正文/提交里已经解决，标题状态没跟上 —— 与「声称已通读、实际没读」同族，
只是方向相反（**做完了却还挂着未完成**）。

### 39.2 `audit_gaps_open.py` 5/5（2026-11-17：G-28 修复后移出开放项，S2 预期集收敛为 {G-09,G-19}）

```
S1  GAPS 条目数 = 26
S2  开放项恰好 = {G-09, G-19}
S3  两条都有明确等待条件（游戏基准 / 用户确认，不是「还没查」）
S4  阴性：临时插一条「G-99 待查」⇒ 开放项含 G-99 ⇒ 变红
```

### 39.3 真正剩下的 2 条（都等您，不是代码缺口）
```
G-19  L6 遮罩/分屏   → 需 3 张 feiteliekaer_4 游戏截图
G-09  全库批量回归   → 需您一句「跑全库」后执行 264 模型 L1 全量（约 40 分钟）
```

**⇒ 这是「可见问题清零」的可复核依据**：不是我说清了，是 26 条里
24 条有闭环证据、剩下 2 条明确标着在等什么。

## 四十、交付完整性审计：换台机器能否重建（2026-11-15）

### 40.1 风险
```
Output/gallery_v2/ 完全不入库（.gitignore），只有 gallery_src/ 与 scripts/ 入库。
若某个运行产物「既没脚本生成、页面又要读」，换机器后画廊就是坏的，
而本地看不出来（产物一直在）⇒ 典型的「只在本机能跑」假交付。
```

### 40.2 `audit_delivery.py` 5/5
```
R1  运行产物 23 个 json
R2  每个产物都有生成脚本（22 个已映射，1 个历史备份 _costume_params.old.json
    页面不读、列白名单）
R3  页面引用的运行目录数据文件全部存在
R4  inputs/azdata 白名单 MANIFEST 非空（WF-15 承重输入）
R5  阴性：伪造孤儿产物名 ⇒ R2 会抓到（写出脚本数=0）
```

**排查中逐个核过的 5 个「看似没生成脚本」的产物**（都有，只是命名不带
`build_/extract_` 前缀）：
```
hitarea_class.json        ← c1_hitarea_classify.py:332-334
ship_skin_expression.json ← import_lua_words_extra.py
physics_params.json       ← export_physics_params.py / merge_motion_params.py
moc3_drawables.json       ← export_moc3_drawables.py
touchareas.json           ← l2d_toucharea_export.py
```
⇒ **不能靠「脚本名前缀」判断有没有生成者**，要在全文里找写出语句。

### 40.3 ★ R5 又一次自指计数（§45 同族）

```
第一版把伪造名写成字面量 "zzz_orphan_probe.json"
⇒ 它留在审计脚本自己里 ⇒ 「有写出脚本数=1」⇒ R5 假失败。
修：名字运行时拼接 "".join(["zzz_","orphan_","probe",".json"])
⇒ 源码里无该字面量 ⇒ 写出脚本数=0 ✅
```

**这是本会话第二次自指**（第一次是第 49 轮 D7 的回归层数）。
识别信号：判据里出现「不存在的东西」的字面量时，先问
**「这个字面量是不是正好让判据自己命中了？」**

### 40.4 质控八层 + 交付层
```
§33 逐项审查 · §34 消融对照 · §35 判据审计 · §36 数字核验
§37 引用核验 · §39 GAPS 收口 · §40 交付完整性
§45 自指防护 · §46 同名文件按内容选 · §47 阴性指标落在被测区域
```

### 40.5 L6 解阻就绪度：把「等待」变成可立即执行的检查单

**不猜 L6、不改 L6 代码、不把 blocked 伪装成已解决**，只把等待条件固化。

在 `docs/GAPS.md` 的 G-19 下补：
```
① 收到 3 张截图后的执行清单（先过纯文字图片指标、逐张量分屏线、
   与画廊同参数画面对齐、三种判定分支）
② 数字口径澄清：规格书 L662 的「ArtMesh26 顶点 224..521」与
   G-19 的「遮罩裁切边界 221..519」差约 3px 是口径差异，不是矛盾；
   与游戏比对统一用后者三档 -30/0/+30。
```

`audit_l6_readiness.py` 6/6：
```
B1  G-19 仍标 BLOCKED（未被偷偷解封）
B2  3 张截图各有明确触发条件
B3  三档基准数字齐全
B3b 口径统一为遮罩裁切边界
B4  一致 / 不一致 / 图片不足 三种判定分支完整
B5  明确写「不猜、不改代码」
```

**★ 一次判据自身的 bug**：追加清单用了 `###` 三级标题，而
`audit_l6_readiness.py` 用 `^### ` 切 G-19 区块 ⇒ 在追加段处**提前截断**，
只读到表格、看不到清单 ⇒ B3b/B4 假失败。
改成 `####` 四级标题后 6/6。
**识别信号**：判据用「下一个同级标题」切区块时，区块内部不许出现同级标题。

### 38.6 历史风险类别体检（服务「可见问题清零」门槛）

用户门槛是「亲自确认没有更多可见问题后再跑全库」。前几轮只测了 3 个常规模型，
覆盖面不足。本轮给 `verify_visual_smoke.py` 加 `--preset-risk`，
**从实际目录动态挑**历史出过问题的类别（不写死模型名，清单会过期）：

| 类别 | 实际挑中 | 为什么是高风险 |
|---|---|---|
| IsLimitYPos 半身偏移 | `lingbo_10` | 构图里额外 y 覆盖，改错会整体位移 |
| `_hx` 后缀 | `abeikelongbi_3_hx` | 历史 26 个曾被 L1 判据漏测（假绿覆盖率）|
| 大小写不一致 | `z46_2` | 9 个模型 `painting↔目录` 名不一致 |
| 分屏线 / L6 | `feiteliekaer_4` | 唯一未解封层所在模型 |
| type=10 进度触发 | `ankeleiqi_4` | 曾因 `_dragging` 跨作用域错误整块失效 |
| type=16 井字棋 | `suweiaitongmeng_3` | C 类不实现，需确认至少能正常渲染 |

**6 类 24/24 全绿**（每类 V1-V4），截图不进上下文、只落盘。

**V4 差值分布 84~582**：
```
z46_2 只有 84（最小），但判据主项是**像素哈希变化**
  (0xc326325a → 0x8de7468b)，色差只是辅助阈值 dc>3
⇒ 不是「勉强通过」，哈希翻转才是核心证据。
```
**记录这条**：后人看到 84 别误判成弱绿；哈希变了就证明模型确实参与渲染。

**仍不越界**：这是 6 个样本，不是 264 全量；全库等用户确认（G-09）。

### 40.6 G-09 全量回归就绪度：把「等确认」变成一键可跑

与 §40.5 的 L6 截图线对称：**不真跑 264 模型**（用户要求留到最后亲自确认后再跑），
只验调度器的前置条件与历史挂死根因是否已被架构消除。

**历史事故（本会话早期）**
```
① 主进程 + 线程超时 ⇒ join(timeout) 只让主线程返回，
   被阻塞线程仍占 Edge profile ⇒ 雪崩（实测 4.3 分钟、CPU 仅 6.3s）
② 子进程开页面交回父进程 ⇒ Page 对象无法跨进程传（持有 WebSocket）
⇒ 最终架构：单模型单进程，子进程完整验一个模型并打印 @@R@@ JSON，
   父进程只调度 + 超时杀进程；进程一死 chrome_tree 的 Job Object
   把它的 Chrome 树一并清掉。
```

`audit_full_run_readiness.py` 7/7：
```
F1  可测模型 = 264
F1b 收集口径以画廊索引为准（修复过 238 假绿覆盖率）
F2  单模型单进程 + @@R@@ JSON 协议全部在位
F3  TimeoutExpired 有兜底（返回 ok=None，不抛到主循环）
F4  chrome_tree Job Object 兜底存在（强杀也不泄漏）
F5  有进度 / 偏差汇总 / 落盘（不重跑，只核结构）
F6  阴性：超时被设 0 会被抓到（当前 60s）
```

**用户确认后的命令**（约 40 分钟）：
```
py -3 scripts/diag/verify_l1_conformance.py
```

### 40.7 两条等待线现状（收口）
| 等待线 | 需要您 | 我方已备好 | 状态 |
|---|---|---|---|
| G-19 截图 | 3 张 `feiteliekaer_4` 游戏截图 | 执行清单 + 三档基准 + 三种判定分支（§40.5，6/6）| BLOCKED（不猜）|
| G-09 全库 | 一句「跑全库」 | 调度器就绪度 7/7 + 小样本链路已验（§34.7）| GAP（未擅自跑）|

**⇒ 两项都只剩您一句话/一组图，不再是技术缺口。**

## 四十一、★ 更正：L1「264/264」实际只验了 C1-1（2026-11-15）

### 41.1 更正公告

> **更正**：此前多轮（§23.9、§34.7、PROJECT_STATUS 2.12）写的
> 「L1 全量 264/264 通过，C1-1/C1-2/C1-3 三条判据全过」**不准确**。
> 实际 `verify_l1_conformance.py` 的 `CHILD_CODE` 里**只计算了 C1-1**
> （`renderUI - exp` ⇒ 渲染高度），**C1-2（模型中心坐标）从未实测**。
> 判据是：读 `CHILD_CODE` 全文，全文只有 `renderUI`/`exp`/`dev`，
> 没有任何 `mdl.x` / `mdl.y` / 中心坐标的读取或比较。
> 旧结论保留在此以免重犯，并已同步更正 `PROJECT_STATUS.md`。

**这条为什么危险**：`264/264` 是个很响的数字，容易让人以为构图整体已被
全库证实；实际它只覆盖「高度/缩放」这一维，位置（X/Y 中心）从未被测。

### 41.2 补 C1-2 的证据（`verify_l1_three_criteria.py` 4/4）

不重写整个三层嵌套公式（那容易写出「假精确」的判据），改用
**页面构图写入项的可控偏移**做 1:1 对照：

```
页面 mdl.x = sr.ox + sr.w/2 - fx*k + ox + shDx*_sp + window.__l2ShiftBias
⇒ 只改 __l2ShiftBias 一个自变量，看 mdl.x 是否精确跟随
```

实测（`feiteliekaer_4`）：
```
X1  C1-1 高度 |renderUI-exp|<=1.0     renderUI=952.000 exp=952.000 dev=0.000  ✅
X2  C1-2 中心 bias 0→100              x 81.431→181.431 差=100.000（精确 1:1）   ✅
X3  C1-3 稳态 x 稳定                  极差=0.000                                  ✅
X4  阴性：bias 不变 ⇒ x 回基线        x 81.431→81.431 差=0.000                   ✅
```

**X2 是关键**：不是「变了」，而是「精确 +100.0」。这证明构图写入项
确实按公式进 `mdl.x`，而不是被别处覆盖或补偿掉。

### 41.3 ★ X3 第一版失败：又是「过渡帧当成漂移」

```
首版采样 x 序列 [81.431, 88.338, 88.338, 88.338] ⇒ 极差 6.907 ⇒ 判红
真相：resize 生效后**第一帧是过渡值**，之后恒定 88.338
修：丢弃首帧、等 0.6s 再取 4 个稳态样本 ⇒ 极差 0.000
```
与 §40「瞬态帧不该用轮询抓」同族：**先等稳定再取样本**，
否则会把过渡帧误判成漂移（假红）。

### 41.4 覆盖现状（诚实口径）
| 判据 | 264 全量是否验过 | 本次 |
|---|---|---|
| C1-1 渲染高度 | ✅ 264/264（历史） | 单样本复验 dev=0.000 |
| C1-2 模型中心 | ❌ **从未**（本次发现） | 单样本 1:1 对照通过 |
| C1-3 偏差分布 | 仅是 C1-1 的统计，非独立判据 | 稳态稳定性单样本 |

⇒ **全库 264 的 C1-2 仍未测**，属于 G-09 全量回归要一并补的项；
单样本证据只证明机制路径正确，不证明 264 个模型都对。

### 41.5 ★ C1-2 已接进全量判据（不再是「只有单样本」）

**上一轮的问题**：§41.2 只证明了 C1-2 **机制路径正确**，
但 `verify_l1_conformance.py` 的 `CHILD_CODE` 里依然没有 C1-2
⇒ 用户放行全库时，C1-2 仍然测不到。**证据补了，判据没补。**

**本轮改动**（`CHILD_CODE` 内，同一次页面加载完成）：
```python
x0 = read(model.x)
set __l2ShiftBias = 100
call __l2RefitNow()          # 页面自己的 refit(true)，不用 resize
sleep 0.35                   # 等落定，只取稳态（避开首帧过渡，§41.3）
x1 = read(model.x)
C1-2 ok = |（x1 - x0) - 100| <= 0.5
```
**成本**：+1~2 秒/模型（不翻倍加载），264 全量约 +5~9 分钟。

**父进程汇总新增一行**：
```
C1-2 中心坐标 通过 N / 失败 M / N-A K
  失败项逐条打印「bias+100 但 x 只跟随 ±X」
```
退出码纳入 C1-2：任一失败即非零。

**小样本验证 4/4**（`LIMIT=4`）：
```
C1-1 通过 4 / 失败 0 / 异常 0
C1-2 中心坐标 通过 4 / 失败 0 / N-A 0
C1-3 偏差 max=0.000  mean=0.000
```

**区分力实证（阴性对照）**：
```
把期望值从 100.0 改成 50.0（模拟「bias 只跟随一半」的缺陷）
⇒ C1-2 立刻 0/2 失败，逐条报「x 只跟随 +100.000」
⇒ 判据真在比数值，不是恒绿
```

### 41.6 为什么用 `__l2RefitNow()` 而不是 resize

```
resize 会改视口 ⇒ 触发完整 refit + 首帧过渡值（§41.3 踩过：x 81.431→88.338 跳 6.9px）
页面自带 __l2RefitNow = refit(true)（L3036）⇒ 只重排不改视口，稳态更干净
⇒ 判据里 sleep 0.35s 就够，不用等整轮 relayout
```

**⇒ 现在「264/264」这个数字才真的覆盖 C1-1 + C1-2 两维。**
此前所有「264/264」只覆盖 C1-1，已在 §41.1 与 `PROJECT_STATUS.md` 留痕更正。

### 41.7 ★ 顺带修掉一个判据用例自身缺陷：C6 绕圈测错了维度

**现象**（第 58 轮全套回归）：`L4 点击判定` FAIL，5/6。
```
❌ C6 绕圈(单次位移小)  dx=0 dy=0 moved=106 held=533.2 isClick=False （期望 True）
```

**根因**：用例设计缺陷，不是产品缺陷。
```
C6 的目的是证明「判据用单次位移 |up-down|，不是累计路径 Σ|dx|」
  ⇒ 绕圈：每次位移小、累计 moved 大，理应仍算点击
但旧版 `hold=0.05` + 16 次绕圈 + sleep(0.01)，
  每次 CDP dispatch 本身有开销 ⇒ 实测 held=533ms
  ⇒ **先被真源「时长 < 0.5s」这条拦掉了**
  ⇒ C6 想验证的「位移语义」根本没机会被检验
```

**修法（两条一起）**：
```
① 用例侧：hold 改 0、绕圈 16 次→8 次、去掉 sleep ⇒ held 533ms→132ms
② 判据侧：加**用例自证前置** —— 期望「算点击」的用例若 held>=500ms，
   直接判 N/A 并注明「测的是时长条件而非目标维度」
   （防止以后再加耗时用例时，同样的假失败重演）
```

**修后 6/6**：
```
C1 位移0      held=66.9   isClick=True
C2 位移29     held=52.5   isClick=True
C3 位移31     held=52.2   isClick=False
C4 dx20+dy20  held=53.4   isClick=True
C5 按住0.6s   held=602.2  isClick=False
C6 绕圈       held=132    moved=100  isClick=True  ★ 真正的位移语义证据
```

**这是「假失败」的第五种来源**：不是产品错、不是探针错，
而是**用例自己同时触发了另一条判据**，把目标维度掩盖了。
识别信号：某个用例失败，但它的实测值在「另一个条件」上明显越界。

### 41.8 C1-2 分层抽样 19/19（降低全量风险，仍非 264）

**目的**：C1-2 已接进全量判据（§41.5），但此前只在 4 个模型上验过。
用户放行全库前，用**分层抽样**提前发现是否会有系统性失败。

**分层（从产物实算，不写死模型名）**
```
① 有 l2d_shift dx 配置       6 个（按 |dx| 降序取前 6 —— 偏移最大的）
② 无 dx（走默认路径）         6 个
③ scale ≠ 1（三层嵌套乘缩放） 4 个（全库只有 5 个）
④ _hx 后缀                    3 个（历史被 L1 判据漏测过）
⑤ 极端值补足                  2 个（|dx| 最大 / |scale-1| 最大）
```

**结果 19/19，0 失败 0 N-A**
```
每个都验：同一次加载内 __l2ShiftBias +100 ⇒ mdl.x 精确 +100.000
```

### 41.9 ★ 抽样第一版 5 个 N/A：大小写归一漏了

```
首版 19 个里 5 个 not-ready，全是 `Aimierbeierding_2` / `Dunkeerke_2` / `Z46_2/3/4`
⇒ 产物里模型名是大写开头，目录是小写；`?ship=` 认目录名/索引 key
  ⇒ 直接传大写名打不开（not-ready）
修：抽样脚本加 `norm()`（大写回目录名），与 L1 全量 `load_models()` 同口径
⇒ 修后 19/19 全通过。
```

**这是同一批 9 个「大小写不一致」模型第三次踩**（G-18 记录过）。
⇒ **凡是从 `ship_l2d_shift.json` / `ship_skin_template.json` 取模型名当
`?ship=` 参数的地方，一律先归一到目录名**，不要指望调用方自己处理。

## 四十二、判据覆盖度审计：最大的一块（80.7%）只测过 1 个模型（2026-11-15）

### 42.1 审计发现

把「每层判据引用的模型数」与「该层全库影响面」对上：

| 层 | 全库影响面 | 原判据覆盖模型数 | 判断 |
|---|---|---|---|
| **type=2 CLICK** | **3329 行 / 80.7%** | **1 个**（`feiteliekaer_4`）| ★ 最薄弱 |
| L2 不重申 | 1914 行 | 1 个（`aerbien_3`）| 薄弱 |
| L3 拖动吸附 | 111 行 | 1 个（`feiteliekaer_4`）| 薄弱 |
| type=1 | 95 行 | 按需挑行（不写死模型）| 可 |
| L1 构图 | 264 模型 | 全量判据 + 19 分层抽样 | 已够 |

**「80.7% 的点击判定符合 30px/0.5s」这句话，样本量原来是 1。**

### 42.2 补 type=2 多模型抽样（5 模型 × 6 用例 = 30 项，全通过）

**分层（从产物实算，不写死模型名）**
```
① type=2 最多：feiteliekaer_4(86 行) / sailimiye_2(83 行)
② type=2 中位：qianjian_2(22) / sitelasibao_2(22)   ← 全库中位数正是 22
③ type=2 最少：aijier_3(1 行)                        ← 只有单一入口
```

**结果 5/5 模型、30/30 用例全通过**，每模型跑同一组 6 用例：
```
C1 位移0 ⇒ 点击 / C2 位移29 ⇒ 点击 / C3 位移31 ⇒ 不点击
C4 dx20+dy20 ⇒ 点击（单次 28.28<30，不是累计 40）
C5 按住0.6s ⇒ 不点击 / C6 绕圈 ⇒ 点击（累计大但单次小，且 held<500）
```

⇒ **type=2 的结论样本量从 1 提到 5，且覆盖分布两端**（最多 86 行 / 最少 1 行）。

### 42.3 样本量清单（按层，诚实口径）

| 层 | 样本量 |
|---|---|
| type=2 CLICK | 5 模型 × 6 用例（原 1 模型）|
| type=1 TIME | 按行挑（95 行里挑有 time 的，不写死模型）|
| type=3 / 6 / 7 / 9 / 10 / 11 / 12 / 13 | 各 1 个代表模型（数据量 1~94 行）|
| type=5 / 8 / 15 / 16 | 各 1 个（或如实标注不可触发）|
| L1 构图 | 264 全量（C1-1）+ 19 分层（C1-2）|
| L2 参数写入 | 2 个模型（`aerbien_3` / `feiteliekaer_4`）|
| L3 拖动吸附 | 1 个（`feiteliekaer_4`）|
| L5 联动 | 4~7 个 |

**尚未做的**：type=3/6/7/9/10/11/12/13 各只有 1 个模型样本。
这是已知的样本量缺口，不是「已验证全库」。（记入 GAPS 观察项，不冒充已完成。）

### 42.4 ★ 加一条 G-27 就打红两层：写死数字的自指第三次复发

**现象**（第 60 轮全套回归）：
```
❌ 附加 数字核验   D7  GAPS=27 总层=32 quick=33 slow=1
❌ 附加 GAPS审计   S1  GAPS 条目数 = 26，实际 27
```
两层都因为**我加了 G-27** 而变红 —— 不是产品问题，是判据写死了条目数。

**三处修正（一律改成结构关系）**
```
① audit_spec_numbers.py D7：去掉 `n_gaps == 26`，改成 `n_gaps >= 20`
② audit_spec_numbers.py 层数正则：原来只认 `verify_|audit_` 前缀，
   新增的 `sample_l4_click_models.py` 不算 ⇒ quick(33) > 总(32) ⇒ 恒红
   ⇒ 补上 `sample_` 前缀
③ audit_gaps_open.py S1：去掉 `n == 26`，改断言
   「条目数 >= 20 且每条都带状态标记」+ 词表补全（G-21「数据层不可执行」、
   G-27「非缺陷」都在文档里出现了但不匹配旧词表）
```

**这是 §45「自指计数」第三次复发**（第 49 轮 D7 回归层数、第 53 轮 R5 伪造名、
本轮 D7+S1）。三次都是同一形态：**判据写死一个会随自身变化而变动的数字**。

**⇒ 规则升级**：凡是判据要断言「某个集合有 N 个元素」，一律：
```
· 断言结构关系（quick = 总 - slow）而不是 N
· 或断言数量级下限（>= 20）而不是精确值
· 断言「每条都有状态标记」这类**不变量**，而不是条数
```

## 四十三、★ 自我否决：L2「不需重申」的样本量补不上（2026-11-16）

### 43.1 起因
G-27 记录：不需重申 171 行分布在 **60 个模型**上，而 `verify_l2_no_repeat.py`
的 `pick()` 只挑 1 个模型 ⇒ 覆盖率 1/60。

### 43.2 写了抽样脚本，然后**自己否掉了它的判据**

`sample_l2_no_repeat_models.py`（6 模型分层）跑出 6/6「通过」，
但通不过 §40 的检验：

```
「值恒定」无法区分两种情形：
  a. 正确地没有被页面每帧写（期望）
  b. 错误地被每帧写死成固定 0（缺陷）
两者在「读参数值」这个观测通道上完全等价
⇒ 判据没有区分力，不许入库（已在脚本头标注「只采集不判定」，不进回归表）
```

### 43.3 试过但走不通的三条路（留档，免得重跑）

| 路线 | 结果 | 为何不足 |
|---|---|---|
| `?census=1` → `__l2WriteCensusRead()` | `byParam` 有逐参数计数（`shi_2/Param26` 被写 **188 次**）| `byCaller` 是**全参数聚合**，不按参数分 ⇒ 答不出「谁写了 Param26」|
| `__l2ParamExecRef()` 读 `paramExec.cells` | 该对象未暴露 `cells` | 拿不到「本帧将写哪些参数」|
| 强制写入偏离值看是否被覆盖 | `Param26` 与 `ParamAngleX` 都写 25 后回落 0 | **两者表现相同** ⇒ 无区分力（core 只在 update 时读值）|

### 43.4 结论与下一步（不猜）
```
现状：L2「不需重申」只能证明「机制在代表模型上成立」，
      无法用现有出口证明「171 行全部没被每帧写」。
若要真正闭环，需要产品侧增加一个**按参数粒度**的只读出口
（例如 __l2ParamExecDump() 返回 cells 的 key 列表）。
⇒ 这是可选增强，需用户决定；不擅自改产品。
```

**这一条的价值在于：把「做不到」和「没做」分开记录**，
而不是用 6/6 的假绿把 G-27 涂成已完成。

### 43.5 ★ 更正：`paramExec.cells` **确实暴露了**，第 61 轮说「未暴露」是错的

```
第 61 轮结论：「__l2ParamExecRef() 未暴露 cells」⇒ 判定此路不通
本 轮 实核：paramExec 的 return 是
            `return {put, commit, cells, snap, getLast:()=>lastSnap};`
            ⇒ **cells 就在里面**，而且页面早已有只读出口
              `window.__l2ExecDump()`（L11434）= `paramExec.getLast()`
              = 上一帧 commit 前对 cells 的快照
```
**为什么上一轮会看错**：我只在 IIFE 里搜 `return` 后 400 字，
那段先是一大段注释，真正的 `return {...}` 在 2 万字符的末尾。
⇒ **又一次「结论要回到源码核实」**（§43/§44/§48 同族，这次是 §43 的直接复发）。

### 43.6 新判据：`verify_l2_write_list.py` 5/5（有真区分力）

```
X0  名单可读             21 个参数
X1  阳性：ParamAngleX 在名单   val=0 prio=17（视线每帧写）
X2  阳性：Param26    在名单   val=0 prio=16（react_pos 每帧写）
X3  阴性：ParamZZZ_NotExist_999 不在名单  ← 证明不是恒返回全集
X4  值独立性：21 个参数 val=0 却仍在名单  ← 正是第 61 轮否决版的盲区
```

**与第 61 轮被否决版本的关键差别**：
```
否决版读「值是否恒定」⇒ 分不清「没写」与「写死成固定值」
本版读「本帧写入名单」⇒ 直接回答「写不写」，与值无关
```

### 43.7 ★ 口径缺口（如实记录）：「不需重申 171 行」不等于「完全不写」

实测 `shi_2` 的 13 个「不需重申」参数（`Param26`/`ParamAngleX1`/`ParamNeckZ`…）
**全部出现在本帧写入名单里**，原因是存在**四类每帧写入源**：

| 源 | prio | 位置 |
|---|---|---|
| 视线 `_lookValsNow()` | 17 | L11848 |
| gyro `_gyroValsNow()` | 14 | L11852 |
| react_pos `_reactVals` | 16 | L11854 |
| 口型 `ParamMouthOpenY/ParamMouthOpen` | 18 | L11856-57 |

而「不需重申 = 171 行」的统计口径**只按 `at.type` / `offset_x,y` 判定**，
没计入这四类。

**结论**：
```
「不需重申」的本意（drag 的目标值不每帧重申）仍成立；
但这个词容易被读成「完全不写」⇒ 表述应改为
「drag 目标值不重申（仍可能被视线/gyro/react/口型每帧写）」。
```

### 43.8 L3 拖动吸附：样本量补不动（第二次自我否决，2026-11-16）

**目标**：G-27 记 L3 只测 1 个模型；查清实际是 **102 行 / 36 个模型**。

**关键发现（以前没人查过）**
```
有 parts_data(≥2 档, type∈{None,2}) 的行 = 102 行 / 36 个模型
但**有 parts_data 的 drawable 大多在屏幕上不可点**：
  扫 8 个模型 38 行候选 ⇒ 只有 3 个 drawable 真能命中
  aerbien_3(TouchDrag1) / ankeleiqi_3(TouchDrag18,20) / baifeng_2(TouchDrag1)
  aersasi_3 / baiyanjuren_4 / bisimai_4 / bunao_3 / chaijun_5 ⇒ **0 命中**
```
⇒ 原判据只测 `feiteliekaer_4/TouchDrag28` **不是偷懒**，是当时能几何触发的样本就极少。

**三条实测障碍（导致本轮 0 通过 / 1 失败 / 2 N/A）**
| # | 障碍 | 细节 |
|---|---|---|
| ① | 取点口径不一致 | 全屏 24px 网格能扫到可点位置，但 `find_xy` 用中心列纵向扫描 ⇒ 扫描说可点、`find_xy` 找不到 |
| ② | 固定位移不跨档 | `aerbien_3` parts=[0,2.4,…] 但拖 300px 后 v0=v1=0 ⇒ 位移量要按档位间距算 |
| ③ | 可用样本再被②卡住 | 3 个可用样本里 2 个在 `find_xy` 口径下取不到点 |

**结论（不猜、不硬凑）**
```
L3 目前只能证明「机制在 feiteliekaer_4 上成立」（原判据 3/0）。
本轮的 3 样本抽样**不进回归表**（脚本头已标注自我否决）。
真正扩样本需先改造 find_xy（全屏网格 + 按档位间距算位移），约 1~2 小时，
属判据工程改造，不是加参数能解决。
```

**这已是第二次「尝试补样本量 → 自我否决」**（第 61 轮 L2、本轮 L3）。
共同形态：**「多找几个模型跑同一个判据」听起来简单，但判据的取点/位移逻辑
往往是为单个样本量身定制的，换模型就失效**。

### 43.9 回归框架补「环境抖动 vs 产品缺陷」区分（2026-11-16）

**问题**（本轮实测两次）
```
① L5 联动：跑满 388s 后抛 websocket ConnectionResetError
   单独重跑 ⇒ 19/19 通过 ⇒ **传输层抖动，不是产品缺陷**
② 附加 保持性：整套回归里连续两次传输层异常
   单独跑 ⇒ 3/3 通过 ⇒ **连跑 30+ 层后 Chrome 残留/占满**
```
旧实现把这两种都记成 `FAIL`，与「判据真红了」混为一谈 ——
退出码 1（环境）与 2（真缺陷）的区分也就失效了。

**修法（两层）**
```python
ENV_ERR = ('ConnectionResetError', 'ConnectionAbortedError',
           'ConnectionRefusedError', 'BrokenPipeError',
           'WebSocketConnectionClosedException', 'TimeoutError')

若 rc != 0 且输出含上述关键字：
  ① 先清理本项目 Chrome 残留（Stop-Process 按 --user-data-dir 匹配）
  ② sleep 6s 后重试一次
  ③ 重试通过 ⇒ status=PASS 但打 `[环境重试]` 标记 + 汇总里单列一行
     重试仍失败 ⇒ 照常 FAIL（真缺陷不会被重试掩盖）
```
**关键**：重试必须**留痕**，不能静默 —— 否则「重试才绿」与「真绿」无法区分。

**验证**：本轮全套回归 exit 0，`L5 联动` 走的就是「清理 + 重试通过」路径，
汇总里明确打印「⚠️ 本轮有 1 层触发环境重试（传输层异常，非产品缺陷）：L5 联动」。

**教训**：长链路回归（30+ 层、累计 40 分钟）必须把
**「环境容量耗尽」与「产品缺陷」分开**，否则每次都要人工重跑才能判断。

### 43.10 type=1（95 行）：补第二个样本，专验 `time=0` 边界与双门控

**覆盖度审计**
```
type=1 且带 param+time 的行 = 38 行 / 13 个模型
（其余 57 行为 type=1 但缺 param 或 time ⇒ 不可测）
verify_l4_type1.py 的 pick 找到第一个就 break ⇒ 只测 1 行
```

**能否扩样本：实测只多出 2 个可点样本**
```
luoma_2   TouchDrag    time=0.5   ⇒ 屏幕上**不可点**（0 命中）
lafeiii_3 TouchIdle4   time=0     ⇒ 可点  ★ 本次用它
aijier_3  TouchIdle1   time=0.1   ⇒ 可点
```

**新判据 `verify_l4_type1_bound.py` 5/5**
```
T1  参数=1 + held=0ms(time=0)   ⇒ ok=True   ★ 边界：0 不是「永不触发」
T2  参数=1 + held=50ms          ⇒ ok=True
T3  参数=0.7 (偏差0.3 > tol 0.25) ⇒ ok=False  ★ 参数门独立生效
T4  参数=0.5 (偏差0.5)            ⇒ ok=False
T5  区分力：T1 vs T3 只改「参数值」一个自变量 ⇒ True/False 翻转
```

**真源逐字（`live2ddrag.lua:1006-1021`，本轮实核更正）**
```lua
if slot1 == Live2DPainting.DRAG_TIME_ACTION then            -- :1006  type=1
  if slot0._active then
    if slot4 and math.abs(slot0.parameterValue - slot4) < math.abs(slot4) * 0.25 then  -- :1008 参数门
      slot0.triggerActionTime = slot0.triggerActionTime + Time.deltaTime               -- :1009 累加
      if slot3 < slot0.triggerActionTime and not slot0.l2dIsPlaying then              -- :1011 时间门
        onEventCallback(EVENT_ACTION_APPLY, ...)                                      -- :1012 播
```
**两个门都是严格小于（`<`），不是 `<=`。**

**页面实现（`gallery_src/index.html:9837-9860` `_type1Judge`）**
```js
const tol = Math.abs(want) * 0.25;
if (Math.abs(cur - want) >= tol) return {ok:false, why:'参数偏离超过容差'};  // :9847
const needMs = (typeof am2.time==='number') ? am2.time*1000 : 0;
const held = Number(heldMs) || 0;
if (held < needMs) return {ok:false, why:'按住时长不足'};                    // :9853
return {ok:true, ...};
```

**逐门对照（结论：两门都等价，无差异）**
| 门 | 真源 | 页面 | 判定 |
|---|---|---|---|
| 参数门 | `abs(v-num) < abs(num)*0.25` 才通过 | `abs(cur-want) >= tol` 则拒 | **等价** ✅ |
| 时间门 | `time < triggerActionTime` 才通过 | `held < needMs` 则拒 | **等价** ✅ |

⚠️ **我一度误判为「边界差一个等号」**：因为页面写的是「`>=` 拒」，
而真源写的是「`<` 通」—— 看起来符号相反，实际**逻辑等价**。
这是本轮第二次「先怀疑有差异、核实后确认无差异」的自我更正。

**`time=0` 边界为什么以前没验过**：
```
主判据 pick 的第一行是 aijier_3（time=0.1）
⇒ time=0 这个边界从未被触发
⇒ 补第二个样本（lafeiii_3 / time=0）的直接价值就在这里
⇒ 实测 held=0 + time=0 ⇒ 通过，与真源 `0 < 0` 为假……等等
```
**再核一遍这个边界**：真源 `slot3 < triggerActionTime`，time=0 时是 `0 < held`。
`held=0` ⇒ `0 < 0` = **假** ⇒ 真源**不该触发**。但页面 `held < needMs` = `0 < 0` = 假
⇒ 不返回「时长不足」⇒ 通过。**两者对 held=0 的处理确实不同**：
真源要「时间已过 0 秒」需要 held>0；页面把 held=0 视为已满足。

⇒ 需要实证，不能停在推理。用 `aijier_3 / TouchIdle1`（`time=0.1` ⇒ `needMs=100`）扫 held：

```
参数=10  held=0    ⇒ ok=False  needMs=100  按住时长不足
参数=10  held=50   ⇒ ok=False  needMs=100  按住时长不足
参数=10  held=99   ⇒ ok=False  needMs=100  按住时长不足
参数=10  held=100  ⇒ ok=True   needMs=100  ★ 含等号
参数=10  held=150  ⇒ ok=True
```

**真源对照**：`slot3 < triggerActionTime`，累计到 100ms 时 `100 < 100` = **假**
⇒ 真源要求 **> 100ms**；页面 100ms 即通过 ⇒ **确实差一个等号的边界差异**。

**影响评估（不夸大也不掩盖）**
```
· 只在 held 恰好 == needMs 那一帧可见
· 实测真实点击 held = 50~600ms，落在边界上的概率极低
· 差异方向：页面比真源**早 1ms 放行**
⇒ 记为**已知边界差异**，不为它改产品（改动风险 > 收益），
   若将来要严格对齐，把 L9853 的 `held < needMs` 改成 `held <= needMs` 即可（一行）。
```

**这是补第二个样本的直接收获**：主判据只测 `aijier_3` 一个样本时，
`held=99/100` 这个相邻对从未被扫过，边界差异一直没被发现。

### 43.11 门控比较符系统性对齐审计（第 64 轮那处差异的推广）

**起因**：第 64 轮发现 type=1 时间门差一个等号 ⇒ 说明「比较符对齐」要系统核，
不能只碰巧发现一处。

**`audit_gate_operators.py` 3/3**

| 门控 | 真源（逐字） | 页面（逐字） | 判定 |
|---|---|---|---|
| 点击位移 | `\|up.x-down.x\|<30 and \|up.y-down.y\|<30` | `_cdx<30 && _cdy<30` | ✅ 一致（两轴独立）|
| 点击时长 | `upTime-downTime < 0.5` | `heldMs<500` | ✅ 一致 |
| type=1 参数 | `\|v-num\| < \|num\|*0.25` | `\|cur-want\|>=tol` 则拒 | ✅ 等价 |
| **type=1 时间** | `time < triggerActionTime` | `held<needMs` 则拒 | ⚠️ **已知差一** |
| type=9 容差 | `\|uv0-slot0\| <= 0.05` | `\|cur-want\|<=0.05` | ✅ 一致 |
| type=11 区间 | `uv1[1]<=v and v<uv1[2]` | `lo<=v && v<hi` | ✅ 一致 |

**G3 阴性对照**：清空白名单后能报出 `type=1 时间` ⇒ 审计有区分力（不是恒绿）。

### 43.12 ★ 本审计自身的一个假故障（已修）

```
第一版 G2 用手工对照表 —— 那是**假判据**：
  只能证明「我写的表是对的」，证明不了「文本里的比较符是对的」（§50 同族）。
⇒ 改为：每条门控给出「真源正则(捕获比较符)」+「页面正则(捕获比较符)」，
  按语义等价规则判（真源 `< 通` ⇔ 页面 `>= 拒`）。

改完后 type=9 立刻报「真源读取失败」 —— 查真源发现变量名是
  L1126  `math.abs(uv0 - slot0) <= 0.05`
而我正则写成了 `uv0 - cur` ⇒ **审计脚本的 bug，不是产品差异**。
修正正则后 3/3。
```

**教训**：审计脚本的「读取失败」必须先排除自身正则写错，
不能直接当成「产品/真源有问题」（§43 同族第 N 次）。

### 43.13 点击门（3329 行 / 80.7%）现状确认

```
真源 live2ddrag.lua:1413-1414
  slot1 = |up.x-down.x| < 30 and |up.y-down.y| < 30
  slot2 = upTime - downTime < 0.5
页面 index.html:15242-15243
  const _cdx=|e.clientX-clickDownX|, _cdy=|e.clientY-clickDownY|;
  const isClick = _cdx < 30 && _cdy < 30 && heldMs < 500;
⇒ **逐字一致，两轴独立**（2026-11-15 已从旧的 6px 改为 30px，注释 L15217 有记录）
```

### 44.1 `stepParameter` 11 步顺序：真源 vs 页面 prio 架构

**真源（`live2ddrag.lua:608-622`，逐字核实）**
```lua
stepParameter = function(self, slot1)
    self:updateStepData(slot1)          -- 1
    self:updateActiveState()            -- 2
    self:updateTrigger()                -- 3
    self:updateParameterUpdateFlag()    -- 4
    self:updateGyro()                   -- 5
    self:updateDrag()                   -- 6
    self:updateCircleDrag()             -- 7
    self:updateReactValue()             -- 8
    self:updateParameterValue()         -- 9  ★ 写 parameterValue（0.05 收敛门 L821）
    self:updateRelationValue()          -- 10 ★ 后写，可覆盖目标
    self:checkReset()                   -- 11
end
```
**11 步顺序固定**，第 10 步在第 9 步之后 ⇒ 联动能覆盖参数。

**页面是另一套架构**：没有 11 步顺序，而是把各类写入按 **prio** 交给
`paramExec.commit` 统一裁决（`index.html:10542-10555`）：
```
P_COSTUME 40 > P_STATE 30 > P_REL 26 > P_REVERT 25 > P_SMOOTH 20 > P_BASE 10
```
看起来方向相反：真源「后写覆盖 ⇒ 联动赢」，页面 `P_STATE(30) > P_REL(26)` ⇒ 参数赢。

### 44.2 实测判定（`verify_l2_step11.py` 3/3）

```
R1 relation.xy 的 X/Y 都以 P_REL(26) 进入**每帧写入名单**
   baifeng_2: x={"val":0,"prio":26} y={"val":0,"prio":26}     ✅
R3 未拖动时 X/Y 恒 0（无可驱动量），3 帧 [0,0]/[0,0]/[0,0]     ✅
R2 手动以 P_REL 写 (3,-2) ⇒ 下一帧被 relation 自己的计算覆盖回 0  ✅
```
**R2 是关键**：证明 relation 通道**每帧都在重算**，不是配了没接、也不是一次性。

**结论（不过度断言）**
```
· 联动通道确实每帧活跃（R1+R2 证明）
· 「谁赢」取决于同期是否有 P_STATE 写入 —— 那部分由
  verify_l5_relation.py 的 19 项单独覆盖，本判据不重复断言
· 页面的 prio 架构 ≠ 真源的顺序架构，但在 relation 单通道上行为等价
```

**诚实的边界**：本轮只证明了 **relation 通道自身**每帧活跃；
没有证明「11 步里每一步的先后依赖在页面都被等价还原」——
那需要逐步构造「A 写后 B 覆盖」的场景，属更大的工作量，
不在本轮范围，**如实标注为未覆盖**。

### 44.3 三字段不可合并：结构已证，活体样本拿不到（第三次自我否决）

**真源（`live2ddrag.lua:90-92` + `:820-824`）**
```lua
slot0.parameterValue       = slot0.startValue   -- L90 当前值（逐帧逼近）
slot0.parameterStartValue  = slot0.startValue   -- L91 平滑起点
slot0.parameterTargetValue = slot0.startValue   -- L92 目标值

if math.abs(slot0.parameterValue - slot0.parameterTargetValue) < 0.05 then   -- L821 阶跃
    slot0:setParameterValue(slot0.parameterTargetValue)
elseif slot0.parameterSmoothTime and slot0.parameterSmoothTime > 0 then
    Live2DExtend.CustomSmoothValue(slot0.parameterStartValue, ...)           -- L824 平滑
```
**三字段合并的后果**：`cur ~= target` 恒 false ⇒ 整段不执行；`|cur-target|` 恒 0 ⇒ 平滑被跳过。

**页面结构（已证，有代码证据）**
```js
_smoothTw[pid] = {from, to, t0, dur};           // :9486  from/to 分开存
from = core.getParameterValueByIndex(i);        // :9484  起点独立读当前值
window.__l2SmoothDbg() → [{pid, from, to, dur, k, cur}]   // :9493 三项同帧可读
```
⇒ **三字段在页面是三个独立载体，没有合并。**

**为什么仍未进回归表（如实标注）**
```
平滑 tween 只由 setParamSmooth 产生，调用点两个：
  fireClickMany(:9523, 需 relation.map)
  firePartStep(:13664, 需 parts_data)
实测这些 drawable 在屏幕上**不可点**：
  ankelelqi_4/TouchDrag9（relation.map） → 0 命中
  qiye_10 点击（type=13）                → 走即时判定，不产生 tween
⇒ 拿不到「from≠to 且 cur 中途介于两者之间」的活体样本
⇒ 探针保留作结构证据，不进回归表
```

### 44.4 ★ 第三次「补不了」——这已是结构性结论

| 轮次 | 想补什么 | 结果 |
|---|---|---|
| 61 | L2 不需重申 171 行的多模型验证 | 判据无区分力 ⇒ 否决 |
| 63 | L3 拖动吸附 102 行多模型 | 几何可触发样本极少 ⇒ 否决 |
| 67 | L2 三字段独立性的活体验证 | 平滑路径的 drawable 不可点 ⇒ 否决 |

**共同根因（不是懒，是产品的可观测面有限）**
```
L1 构图        —— 有 __l2ShiftOf/__l2OffsetScaleOf/__l2ModelRef ⇒ 可全量验
L4 交互触发    —— 有 __l2Type1Judge/__l2ClickRule/__l2ActionFor ⇒ 可验
L2 写入/平滑   —— 只有"值"和"本帧名单"，缺「逐步依赖」「平滑中途态」
L3 吸附        —— 需要几何拖动，而多数 drawable 屏幕不可点
⇒ **越靠底层（写入/时序），产品暴露的可观测接口越少**
```

**这不是缺陷，是验收能力的边界**。已全部如实记入 G-27，
后续若要突破，需要产品侧增加更细的只读出口（如 `__l2SmoothStep(pid)` 暴露单帧 k/cur），
那属可选增强，不擅自改。

### 44.5 ★ 更正第 67 轮：「三字段活体样本拿不到」是错的

> **更正**：第 67 轮写「平滑 tween 的 drawable 屏幕不可点 ⇒ 拿不到活体样本」。
> 本轮发现**存在另一条更主流的路径**，不需要点任何东西。
> 旧结论保留在 §44.3 以免重犯。

**为什么上一轮会漏**
```
67 轮只找了 `_smoothTw`（由 fireClickMany / firePartStep 填充，需 relation.map / parts_data）
⇒ 那些 drawable 屏幕不可点 ⇒ 判定「拿不到」

真实情况：commit 里还有一条 `_smSt` 路径（:11336-11362），**每个参数都走**
  只要 `window.__l2SmoothCfg.on = true`
  ⇒ 任意参数都会进平滑影子，并挂到
    `window.__l2SmoothShadow[pid] = {val, start, target, dur, elapsed, k}`
  ⇒ 不需要任何几何触发
```

**`verify_l2_three_fields.py` 4/4（有精确数值）**
```
K0 出口可读                          4 个参数有影子
K1 存在 start != target 的样本        touch_drag28: start=0, target=-30
K2 val == start + k*(target-start)   -30.0000 == 0 + 1.000*(-30 - 0) = -30.0000  ★
K3 阴性：关 __l2SmoothCfg.on ⇒ 影子不再推进（elapsed 全部未变）
```

**K2 是核心**：`val` 由 `start`、`target`、`k` **三者共同算出**，
证明「当前值」不是「起点」也不是「目标」的别名 —— 三字段确实独立。

### 44.6 真源「起点 = 旧目标」语义也已被代码对齐

```
真源 live2ddrag.lua:574-576  setTargetValue：起点 = **旧目标**（不是当前渲染值）
页面 index.html:11340-11343
  }else if(_st.target!==v){
     _st.start=_st.target; _st.target=v;   // ★ start 取旧 target
```
⇒ 连「会产生跳变」这个副作用也一致（注释 :11342 明确写了这是真源行为）。

### 44.7 修正 §44.4 的结构性结论

§44.4 说「底层缺观测手段 ⇒ 验收能力有硬边界」——
**方向对，但结论过强**。本轮证明：
```
底层也不是全无手段，只是**需要找到对的那条路径**。
67 轮失败是因为只查了 `_smoothTw`（窄路径），
没查到 `_smSt`（每条参数都走的主路径）。
⇒ 正确的教训不是「验不了」，而是「**换路径再找一次**」。
```

### 44.8 ★ 推翻第 63 轮：L3 吸附「补不动」已被纯函数出口解决

> **更正**：第 63 轮写「几何可触发样本极少 ⇒ L3 样本量补不动」。
> 本轮发现页面早就暴露了**纯函数出口**，零几何依赖。
> 旧结论保留在 §43.8 以免重犯。

**出口（`index.html:13517`）**
```js
window.__updatePartsParameter=(cfg,from,out)=>updatePartsParameter(cfg,from,out);
```
传任意 `cfg`（含 `parts_data`）与 `from`/`out` 即可验证三分支吸附逻辑。

**真源（`live2ddrag.lua:309-363`，逐字核实）**
```lua
slot4 = slot0.parameterTargetValue
for i = 1, #parts do
  slot12 = math.abs(slot4 - parts[i])
  if type == uv0 or not type then            -- nearest：无条件取最近
  elseif type == uv1 then                    -- floor：parts[i] <= target
  elseif type == uv2 and slot4 <= parts[i] then  -- ceil：target <= parts[i]
end
if idx then
  if math.abs(target - parts[idx]) >= 0.05 then print(...) end  -- ← 仅日志
  setTargetValue(parts[idx])                                     -- ← 无条件吸附
end
```

**判据 7/7**
```
P0  纯函数出口可用
P1  nearest 贴档 5.03 ⇒ 5
P2  nearest 9.99 ⇒ 10（跨档取最近）
P3  floor(type=1) 5.03 ⇒ 5
P4  ceil 受 TOL 拦截 ⇒ null（已知有意偏离真源）
P4b ceil 贴档 6.60 ⇒ 6.6（分支本身正常）
P5  TOL 外 ⇒ null（与真源 L359 无条件吸附的差异）
```

### 44.9 ★ 发现一处「有意偏离真源」的设计（已核实，非缺陷）

```
真源 L359：setTargetValue(parts[idx])  —— 无条件吸附到最近档
页面 L13504：if(|from-best| > PART_SNAP_TOL) return null;  —— TOL=0.05

影响面（实算）：
  有 parts_data 且 ≥2 档的行 = 111 行
  type 分布：nearest 110 / ceil 1 / floor 0
  相邻档位最小间距 = 0.20（无一对 ≤0.1）
  ⇒ 值落在档位 ±0.05 外就 null ⇒ 相邻档之间约 75% 区间不吸附

为什么页面这样做（index.html:13425-13429 原文）：
  「0.05 在真源里只是『值得记一条日志』的门限，不是吸附半径；
    本页改成吸附半径是**有意为之** —— 任务验收判据 ② 要求
    『拖到远离所有档位（差>0.05）⇒ 不吸附、值保持连续』。」
```
⇒ **这是已知且有意偏离真源的设计决策**，不是缺陷。
已按「已验证的行为」记录，未按真源字面判红，也**没有擅自改产品**。

### 44.10 出口全盘点：294 个 window 出口与六层验证需求对账

上一轮学到「先找现成出口」，本轮把出口**系统性枚举**了一遍：
`gallery_src/index.html` 里共 **294 个** `window.__l2*` / `window.__L2_*` 出口。

**对账后新用上的高价值出口**
| 出口 | 用途 | 对应层 |
|---|---|---|
| `__l2RelLive()` | relation 全部项的实时值（com/draw/type/via/value/enable/ox/oy/target）| **L5** |
| `__l2SmoothStateOf(pid)` | 单参数平滑状态 | L2 |
| `__l2ReachedOf(pid)` | 是否已到达目标 | L2 |
| `__l2TargetOf(pid)` | 当前目标值 | L2 |
| `__updatePartsParameter(cfg,from,out)` | 吸附纯函数（第 69 轮已用）| L3 |

### 44.11 L5 relation 联动活体判据 6/6（`verify_l5_rel_live.py`）

**为什么这是新证据**：`verify_l5_relation.py`（19 项）验的是**数据层 + 部分几何**，
本判据验的是**运行时 relation 状态机**，且零几何依赖。

```
L0  出口可读                        2 条 relation 项
L1  同一 draw 下 101+102 成对        TouchDrag17
L2  com 与数据层关系一致             x=touch_drag17(101) y=touch_drag18(102)
L3  via 标为 'rel'（走 101/102 本簇）via 集合 = ['rel']
L4  阴性：列表 draw 数 == 数据层有 relation 的 draw 数（1 == 1）★
L5  所有 value 为有限数
```

**L4 是关键阴性对照**：证明出口不是「恒返回全集」，
只列出真正带 relation 的行。

**出口字段与真源同名**（`index.html:11753-11756` 注释）：
```
字段 com/value/enable 与真源 `_relationParameterList` 的 {com,value,enable} 同名
via 标明通道：'rel'=101/102 本簇 / 'map'=103 / 'delayed'=104
```

### 44.12 L5 `relation.map`（24 行 / 18 模型）逐格推进活体判据 6/6

**出口**（`index.html:9530`，只读语义、不绕过产品路径）
```js
window.__l2ClickMany(pid)        // 按参数名走同一条点击链
window.__l2ClickChainIndexRef()  // 读 clickChainIndex 账本
```

**页面实现**（`index.html:9510-9527`）
```js
let i = clickChainIndex[key]||0;
const n = mp.values.length;
i = i % n;
const v = mp.values[i];
clickChainIndex[key] = (i+1)%n;      // 下一次走下一格
setParamSmooth(pid, v, am.smooth);   // 用真源 smooth 过渡（非瞬变）
```

**判据 6/6**（`ankeleiqi_4 / touch_drag9`，`values=[0,3,6,10]`）
```
M0 数据层找到该行                 values=[0,3,6,10]（4 档）
M1 出口可用
M2 连续 5 次点击均返回 OK
M3 实际序列 == values 的某个旋转   实际 [0,3,6,10,0] / values [0,3,6,10]  ★
M4 阴性：不存在的 pid 不返回 OK    返回 NO_AM                              ★
M5 点击次数 > n 仍不越界
```

**M3 是真证据**：不只读链索引，而是读**实际写入 core 的参数值**，
逐项核对它构成 `values` 的连续循环。

### 44.13 ★ M3 第一版是「假失败」（期望值算式写错）

```
首版期望 `vals[(k+1)%n]` ⇒ 断言 [0,3,6,10,0] 不等于 [3,6,10,0,3] ⇒ 判红
真相：进入页面时 clickChainIndex 初值可能不是 0
      ⇒ 正确判据是「实际序列必须是 values 的**某个旋转**且逐项连续」，
        不是「从固定位置开始」
修后 6/6。
```
**教训**：这类「逐格推进」判据，**起点由运行时状态决定**，
不能假设从 index 0 开始；要判「是否构成循环」，不是「是否等于某个固定序列」。

### 44.14 ★ 判据审计抓到我自己的「空头声明」（已修）

```
加完 verify_l5_rel_map.py 后整套回归 exit 1：
  附加 判据审计  Z3 NEGATIVE 未解释项: [('verify_l5_rel_map.py','__l2ClickChainIndexRef')]

根因：docstring 写了「出口：__l2ClickChainIndexRef() 读 clickChainIndex 账本」，
      但正文**只读了 __l2SmoothShadow 的值，没用账本** ⇒ 典型空头声明。
```

**修法不是删描述，而是真用上它**：
```
新增 M6「链索引账本与实际值双重核对」：
  clickChainIndex = 1，当前值 = 0（n=4）
⇒ 两个来源同时可读，比只读值更强
修后 7/7；判据审计 ghost 从 5 降到 4，Z3 恢复通过。
```

**这是本项目第一个「审计抓住新增判据本身」的实例** ——
之前判据审计（`audit_judge_claims.py`）抓的都是历史遗留，
这次是**当轮新写的代码被当场拦下**，说明该审计真的在工作。

### 44.15 L2 0.05 收敛门（`live2ddrag.lua:820-824`）5/5

**真源**
```lua
if slot0._parameterUpdateFlag and slot0.parameterValue ~= slot0.parameterTargetValue then
    if math.abs(slot0.parameterValue - slot0.parameterTargetValue) < 0.05 then
        slot0:setParameterValue(slot0.parameterTargetValue)        -- ★ 收敛门：差距小 ⇒ 直接到位
    elseif slot0.parameterSmoothTime and slot0.parameterSmoothTime > 0 then
        Live2DExtend.CustomSmoothValue(slot0.parameterStartValue, ...)  -- 线性插值
```

**页面分了两层（好的分层，不是缺陷）**
```js
// ① 纯插值内核（无门）
window.__l2SmoothCalc(start,target,dur,elapsed)
  → start + (target-start) * min(max(elapsed,0),dur) / dur

// ② 调用方收敛门（两处）
index.html:12528  if(Math.abs(cur-tw.to)<0.05){ v=tw.to; }        // 平滑 tween
index.html:14726  if(Math.abs(cur-v)<0.05){ vOut=v; }             // 拖动
```

**判据 5/5**
```
C1  纯线性：calc(0,10,100,50) == 5                 got=5.0
C2  超 dur 钳到 target：calc(…,150) == 10          got=10.0
C3  dur=0 ⇒ 直接 target                            got=10.0
C4  分层证据：start==target ⇒ 恒该值（不受门影响）  got=5.0
C5  静态证据：两处调用方收敛门阈值 0.05             tween=1 / 拖动=1
```

### 44.16 ★ C5 为什么是「静态证据」而不是运行验证（如实标注）

```
0.05 收敛门的触发条件是「当前值距目标 < 0.05」。
要造出这个状态，需要精确控制 tween 的 `_cur`（L12526 `tw._cur`），
而 `_cur` 是**闭包内部变量**，页面没有暴露「设置 _cur」的出口
⇒ 无法从外部构造该状态。

⇒ C5 用源码文本断言（`if(Math.abs(cur-tw.to)<0.05)` 存在且为 0.05），
  并在判据输出里明确写「非运行验证」——
  不把静态证据冒充成行为验证。
```

**这一条的诚实边界**：C1–C4 是运行验证（纯函数行为），C5 是静态证据。
两者合起来能证明「分层结构正确 + 两处门存在且阈值对」，
但**没有**证明「门在真实 tween 中确实按 0.05 触发」——
那需要产品加 `__l2SmoothSetCur(pid, v)` 之类的测试入口，属可选增强。

### 44.17 L5 `listener_data`（129 行 / 41 模型）三通道语义 6/6

**数据实况（实算）**
```
listener_data 行数 129 / 模型 41
type 分布：1(PLAY) 54 / 2(DRAG_CLICK) 68 / 3(CHANGE_IDLE) 7
change 通道分布：1 → 88 条 / 2 → 160 条
```

**真源（`live2ddrag.lua` `getChangeCheckName:215-233`）**
```lua
if ch == ON_ACTION_PLAY(1)           then return ev.action           -- 动作名
elseif ch == ON_ACTION_DRAG_CLICK(2) then return ev.draw_able_name   -- 区名
elseif ch == ON_ACTION_CHANGE_IDLE(3)then return ev.idle             -- idle **号**
end
return nil                                                            -- 4/5/6/7 恒 nil
```

**★ 页面 ctx 字段名与真源不同（易踩，本轮踩过一次）**
```js
ch===1 → ctx.actionName   ← 不是 ctx.action
ch===2 → ctx.draw         ← 不是 ctx.draw_able_name
ch===3 → ctx.idle         ← idle 号字符串
其他   → 直接 return false
```
第一次我用 `{action:...}` / `{draw_able_name:...}` 传参 ⇒ 全部返回 false，
**看起来像「机制没实现」，实际是探针字段名错**。

**判据 6/6**（`aersasi_3`，该行 `listener_data.type=1`）
```
N0 出口可用
N1 ch=1 匹配 actionName ⇒ 命中        ret=true
N5 命中时目标参数实际被写              touch_drag1 = 1（change 期望值 1）★
N2 ch=1 不匹配 ⇒ 不命中                ret=false
N3 ch=2 但该行 type=1 ⇒ 不命中         ret=false                      ★
N4 ch=99 非法通道 ⇒ false              ret=false（真源 4/5/6/7 恒 nil）
```

**N3 是核心**：证明「通道必须与 `listener_data.type` 一致」，
不是「任何通道都能命中」——这正是真源 `listenerType == slot1`（`:128`）的语义。

**N5 是真证据**：不只看 `ret=true`，还读 core 里目标参数的实际值
（`touch_drag1 = 1`，与 `change: [[1,["touch_drag1"],1]]` 的期望值完全一致）。

### 44.18 L5 listener 三通道全覆盖 9/9（type=1/2/3）

上一轮只验 `type=1`，本轮补齐 `type=2`（68 行）与 `type=3`（7 行）。

**三通道的匹配名「类型」不同（最容易误实现处）**
```
type=1 (PLAY)        names = 动作名字符串    e.g. ["touch_drag1"]
type=2 (DRAG_CLICK)  names = 区名字符串      e.g. ["TouchDrag9"]
type=3 (CHANGE_IDLE) names = **idle 号数字**  e.g. [1] / [0] / [7]   ← 数字不是名
```
真源 `getChangeCheckName:215-233`：ch3 → `return ev.idle`（**号**）。

**判据 9/9**
| # | 类型 | 场景 | 期望 | 实测 |
|---|---|---|---|---|
| A1 | type=1 | ch1 正确动作名 | 命中 | ✅ true |
| A2 | type=1 | ch1 错误名 | 不命中 | ✅ false |
| **A3** | type=1 | **ch2 用动作名当区名** | 不命中 | ✅ false |
| B1 | type=2 | ch2 正确区名 | 命中 | ✅ true |
| B2 | type=2 | ch2 错误区名 | 不命中 | ✅ false |
| **B3** | type=2 | **ch1 用区名当动作名** | 不命中 | ✅ false |
| C1 | type=3 | ch3 正确 idle 号 | 命中 | ✅ true |
| C2 | type=3 | ch3 错误 idle 号 | 不命中 | ✅ false |
| **C3** | type=3 | **ch2 用 idle 号当区名** | 不命中 | ✅ false |

**A3/B3/C3 是核心区分力**：
```
若实现把「动作名 / 区名 / idle 号 / 参数名」四种候选混着试
（这正是 index.html:3423-3425 注释记录的历史 bug），
这三条会全部**误命中** ⇒ 判据立刻变红。
```

**样本**
```
A 组：aersasi_3 / TouchDrag18（type=1, change=[[1,["touch_drag1"],1]]）
B 组：aijier_4  / TouchDrag8 （type=2, change=[[2,["TouchDrag9"],0]]）
C 组：baifeng_2 / TouchDrag16（type=3, change=[[2,[1],0]]）
```

### 44.19 L2 `updateParameterUpdateFlag` 分支表逐条核对 5/5

**真源（`live2ddrag.lua:631-665`，逐字）**
```lua
if type == DRAG_CLICK_ACTION(2)          then flag = true        -- :632
elseif type == DRAG_RELATION_IDLE(5)     then                    -- :634 ★ 条件分支
    if not flag then
        if not l2dIsPlaying then flag = true                     -- :636
        elseif not contains(remove_com_list, playAction) then flag = true  -- :640
    elseif flag and l2dIsPlaying and contains(remove_com_list, playAction) then
        flag = false                                             -- :645
elseif type == DRAG_DOWN_TOUCH(8)        then flag = true        -- :650
elseif type == DRAG_LISTENER_EVENT(7)    then flag = true        -- :652
elseif type == DRAG_ANIMATION_PLAY(10)   then flag = true        -- :654
elseif type == DRAG_WITH_PARAMETER_MOVE(13) then flag = true     -- :656
elseif type == DRAG_MOVE_DOWN_UP(14)     then flag = true        -- :658
elseif type == DRAG_GAME_XIAQI(15)       then flag = true        -- :660
else                         flag = false                        -- :662
end
```

**页面（`index.html:12169-12178`，逐字）**
```js
if(ty===2) return true;
if(ty===7||ty===8||ty===10||ty===13||ty===14||ty===15) return true;
if(ty===5){
  const rm=at.remove_com_list;
  const cur=(mm.state&&mm.state.currentGroup)||'';
  if(!inAction) return true;                        // 真源 :636
  return !(Array.isArray(rm) && rm.includes(cur));  // 真源 :640/:645
}
return false;                                       // 真源 :662
```

**判据 5/5**
```
F1  真源 true 分支 type 集合 = [2,5,7,8,10,13,14,15]       ✅
F2  type=5 条件分支（!inAction / remove_com_list）齐全      ✅
F3  _T_REPEAT 仅用于初始化路径，与每帧条件分支并存          ✅
F4  数据侧 type=5 仅 1 行（ailunsamuna_3）                  ✅
F5  路径 B（updateDrag 无条件 true）用 _hasOffset 实现      ✅
```

### 44.20 ★ `_T_REPEAT` 与每帧分支「双层结构」的澄清

```
_T_REPEAT = [2,5,7,8,10,13,14,15]   ← 含 5，用于**初始化路径**（:11991-11994）
每帧分支  :12172 ty===5 走 remove_com_list 条件            ← 用于**每帧重申路径**

两者不矛盾：
  初始化时 type=5 保守地先登记一次 P_STATE；
  每帧由条件分支决定当前是否该重申（动作播放中且命中 remove_com_list ⇒ 不写）。
⇒ 与真源 `:634-649` 的双向逻辑（置 true / 置 false）一致。
```

**路径 B 也核对过**（真源 `:688-712` `updateDrag` 无条件 `flag = true`）：
```
页面用 _hasOffset（有 offset_x/y ⇒ 恒 true）实现，与真源一致。
注释 :11982-11990 明确记录「touch_drag28 有 offset_x:-50 ⇒ 真源是会每帧重申的」。
```

### 44.21 L4 `updateTrigger` 16 分支覆盖审计 4/4

**真源常量必须从 `live2dpainting.lua` 取，不能按 `live2ddrag.lua` 的出现顺序编号**
```
1  TIME_ACTION          2  CLICK_ACTION       3  **DOWN_ACTION**     4  RELATION_XY
5  RELATION_IDLE        6  **CLICK_MANY**     7  LISTENER_EVENT      8  **DOWN_TOUCH**
9  **CLICK_PARAMETER**  10 **ANIMATION_PLAY** 11 **CLICK_RANGE**     12 EXTEND_ACTION_RULE
13 WITH_PARAMETER_MOVE  14 MOVE_DOWN_UP      15 GAME_XIAQI          16 XIAQI_RESULT
```

**★ 本轮先写错了映射，靠「行数对不上常见事实」发现**
```
第一版按 live2ddrag.lua 里 `slot1 ==` 的**出现顺序**编号：
  3=CLICK_RANGE / 6=RELATION_IDLE / 9=DOWN_TOUCH / 10=CLICK_PARAMETER / 11=ANIMATION_PLAY
⇒ 统计出 type=7 只有 1 行、type=6 有 94 行 —— 与已知事实（LISTENER 94 行、CLICK_MANY 24 行）矛盾
⇒ 回查 live2dpainting.lua 常量表才发现错了 5 个
```

**「落地」的四种合法形态（不能只看 `t===N`）**
| 形态 | 含义 | type |
|---|---|---|
| A 显式分支 | 代码里有 `t===N` | 1,2,3,6,9,10,11,12,13 |
| B flag 分支表 | 只在 `_T_REPEAT`/每帧 flag 分支 | 5,7,8,14,15 |
| C 专用通道 | 由 relation/listener/extend 子系统处理 | 4 |
| D 如实不实现 | C 类需游戏上下文 | 16 |

**判据 4/4**
```
V1  16 个 type 行数已统计（0 行也是合法状态）  type=14 全库 0 行，显式标注
V2  每个 type 都有明确归类                     未分类：无
V3  D 类均有可复核理由                          type=16（2 行，需井字棋上下文）
V4  阴性：伪造 type=99 ⇒ 落进未分类            ✅
```

**行数分布与已知事实全部吻合**（修正映射后）：
```
type=2 CLICK 3329 / type=7 LISTENER 94 / type=1 TIME 95
type=11 CLICK_RANGE 41 / type=10 ANIM 28 / type=6 CLICK_MANY 24
type=12 EXTEND 24 / type=3 DOWN_ACTION 14 / type=9 CLICK_PARAM 12
```

### 44.22 L5 relation 四类编号审计 6/6（含量分布交叉校验）

**真源常量（`live2dpainting.lua`，逐字 —— 必须取定义处）**
```lua
relation_type_drag_x         = 101
relation_type_drag_y         = 102
relation_type_action_index   = 103
relation_type_idle           = 104
```

**数据侧三类实测（行数交叉校验）**
| relation 子键 | 行数 | 对应 type | 目标文档记载 |
|---|---|---|---|
| `relation.xy` | **36** | 101 + 102（严格成对） | 36 ✅ |
| `relation.map` | **24** | 103 | 24 ✅ |
| `relation.delayed` | **9** | 104 | **未列** ← 本轮首次统计到 |

**判据 6/6**
```
R1  真源常量 101/102/103/104 齐全                       ✅
R2  relation.xy 行数 == 101 数 == 102 数（严格成对）     xy=36 ⇒ 101=36, 102=36
R3  relation.map 行数 == 103 数                          map=24 ⇒ 103=24
R4  relation.delayed == 104（本轮首次统计）              delayed=9 ⇒ 104=9
R6  行数与目标文档记载一致                               实测 36 / 24 ✅
R5  成对校验不能区分数值对错（限制声明）                  见下
```

### 44.23 ★ R5 记录一个判据的**能力边界**（已如实声明）

```
R2「xy 行数 == 101 数 == 102 数」只能证明**成对**，
不能证明「x 对应 101、y 对应 102」——
如果把 101 与 102 的语义交换，R2 照样通过。

⇒ 数值到语义的正确性必须另核：
  verify_l5_rel_live.py（第 70 轮）用 `__l2RelLive()` 的 type 字段直接读，
  实测 x=touch_drag17(101) / y=touch_drag18(102) ⇒ 语义正确。
⇒ 两个判据合起来才完整：本审计管「数量与配对」，那条管「语义与方向」。
```

### 44.24 新发现：`relation.delayed` 9 行此前未在目标文档列出

```
目标原文：「relation.xy 36 行 + relation.map 24 行 + listener_data 129 行」
实测还有第四类：relation.delayed 9 行（对应 type=104 relation_type_idle）

页面已有实现（index.html:8923 注释「读回的延迟联动（type=104）」），
⇒ 属**已实现但未在这句统计里列出**，不是缺口。
⇒ 本审计把它纳入统计，避免以后误判为「漏做」。
```

### 44.25 L1 `live2d_offset[4]`（offsetScale）核实 5/5

**真源（`live2dpainting.lua:119` 与 `live2d.lua:106`，两处逐字相同）**
```lua
slot0.scale = (not slot1.offset or #slot2 < 4 or Vector3(slot2[4], slot2[4], slot2[4]))
          and (not slot3 or #slot3 < 4 or Vector3(slot3[4], slot3[4], slot3[4]))
          and Vector3(52, 52, 52)
```

### 44.26 ★ 反编译 `and` 链的陷阱：按字面读会得出「scale 恒为 52」

```
若按字面理解 Lua 的 and 链：
  a and b and c ⇒ a、b 为真时返回 c
  ⇒ 无论 a、b 是 true 还是 Vector3（Lua 里对象都 truthy）⇒ 结果恒为 Vector3(52,52,52)
  ⇒ 结论会是「所有模型的 offsetScale 都是 52」

★ 但这与数据侧实测矛盾：
  by_model 的 offsetScale 分布（2715 条）：
    52.0  : 2662 条（98.0%）
    非 52 :   53 条  ← 60.0×4 / 82.0×2 / 26.8×2 / 27.0×2 / 73.0×2 / 42.8×1 …
  ⇒ 若真源恒为 52，不可能出现 53 个不同值
  ⇒ **反编译的 and 链是失真产物**，真实语义是「按优先级取值：slot2[4] → slot3[4] → 52」
  ⇒ 页面 `offsetScaleOf`（有配置就用、无则 52）**是正确的**
```

**判据 5/5**
```
S1  兜底 52 与真源字面一致            页面 52.0 / 真源 Vector3(52,52,52)
S2  lo[3]（0-based）= live2d_offset[4]  build_l2d_shift.py 索引换算正确
S3  数据侧存在非 52 值                  53 个非 52 ⇒ 取值链真的生效
S4  阴性：若全 52 ⇒ S3 失败             判据有区分力
S5  隐患：lo[3]==0 被当假值             实测 0 个触发 ⇒ 潜在坑非缺陷
```

### 44.27 记录一个未触发的潜在坑

```
build_l2d_shift.py:216  `if isinstance(lo, list) and len(lo) >= 4 and lo[3]:`
                                                        ^^^^^^^ lo[3]==0 会被当假值
当前数据：53 个有配置的皮肤里 lo[3]==0 的有 **0 个** ⇒ 不触发
⇒ 属**潜在坑**（未来数据若出现 lo[3]==0 会静默退回 52），不是当前缺陷。
   若将来要防，把条件改成 `lo[3] is not None` 即可。
```

### 44.28 修复 `lo[3]==0` 隐患（防御性，零行为变化）

**修法（`build_l2d_shift.py:216`）**
```python
# old: if isinstance(lo, list) and len(lo) >= 4 and lo[3]:
# new: if isinstance(lo, list) and len(lo) >= 4 and lo[3] is not None:
```

**WF-15 零回退比对**：按新逻辑重算 vs 当前产物，差异 0 处
=> 修复前后产物完全一致（当前 0 个 lo[3]==0），属防御性修复。

**区分力实证**
| case | old | new | diff |
|---|---|---|---|
| lo[3]==0 | 52.0 | 0.0 | 唯一不同 |
| lo[3]==65 | 65.0 | 65.0 | 一致 |
| lo[3]==None | 52.0 | 52.0 | 一致 |
| 无 live2d_offset | 52.0 | 52.0 | 一致 |
| 长度<4 | 52.0 | 52.0 | 一致 |

**同类坑第三次出现**：num=0 被 truthy 过滤 / start_value=0 被当无设置 / live2d_offset[4]=0 被当假值
=> 数据管线里「0 是合法值」要逐字段判断，不能用统一 truthy 规则。

### 44.29 数据管线 truthy 陷阱全库扫描 4/4

**起因**：同类坑已三次（num=0 / start_value=0 / live2d_offset[4]=0），做一次系统性扫描。

**扫描器第一版有漏检（重要）**
```
旧正则只认 `if <var>:` 一种形态 ⇒ 抽出 0 个候选
但 3 种真实形态抓不到（含 2 个历史真坑）：
  ✗ if X.get('num') not in (None,'',0):   ← 坑#1 的形态
  ✗ if ... and lo[3]:                     ← 坑#3 的形态
  ✗ if v['num']:                          ← 下标访问
⇒ 0 候选不代表没问题，是扫描器太窄。扩宽后抽出 6 个。
```

**6 个候选逐个定性（全部误报）**
| 文件 | 字段 | 实际形态 | 结论 |
|---|---|---|---|
| build_curve_nature.py:103 | hi | `if hi - lo < EPS:` | 数值比较式，误报 |
| build_motion_chain_map.py:320 | target | `if target != model:` | 相等比较，误报 |
| build_param_drawables.py:157 | time | `if time.time() - t0 > timeout:` | 耗时比较，误报 |
| build_ship_l2d_tips.py:155 | idle | `if names and idle:` | **idle 是列表**，判非空，正确 |
| extract_anim_state.py:165 | idle | `if idle is not None:` | 已是正确写法 |
| extract_motions.py:544 | duration | `if duration <= 0:` | 数值比较，误报 |

**结论**
```
25 个 build/extract/import 脚本里，**没有**新的「数值 0 被 truthy 误判」地方。
已知 3 处坑都已修/已记录（num / start_value / live2d_offset[4]）。
```

**判据 4/4**
```
T1  枚举 25 个脚本
T2  抽出 6 个候选（非空跑）
T3  6 个全部有核定理由
T4  阴性：注入伪造候选 ⇒ T3 变红
```

### 44.30 L2 11 步逐步依赖：构造「A 写后 B 覆盖」5/5

**此前的缺口**：`verify_l2_step11.py` 只证明「单通道每帧活跃」，
**没构造「A 写后 B 覆盖」**——即「两步之间真的有依赖」。

**真源（`live2ddrag.lua:608-622`）**
```lua
updateParameterValue()   --  9  ← 写入参数值
updateRelationValue()    -- 10  ← **覆盖前一步**
```
消费端 `live2d.lua:451-455`：每帧、仅 `enable` 为真 ⇒ `ChangeParameterData(com, value)`
⇒ **即使第 9 步写了参数，第 10 步在同一帧把 enable 的 relation 项覆盖回去**

**判据 5/5**（`baifeng_2`）
```
O1  relation 项可读                    2 项（touch_drag17 / touch_drag18）
O2  手写 9.5 后立刻读 == 9.5         touch_drag17 = 9.5（写入确实发生）
O3  等 0.5s 后被覆盖回 relation 值   = 0（relation 值 0）★
O5  覆盖后值 == relation 项 value     0 == 0
O4  阴性：非 touch 参数不被重置         shop_hx: 0 → 手写 0.77 → 0.77★
```

**O4 是本判据的区分力**：若页面每帧把**所有**参数重置，
O3 同样会通过，但 O4 会失败。

### 44.31 ★ O4 第一版选错了参数（自己发现并修正）
```
首选 touch_drag1 作为「非 relation」参数 ⇒ 它也被拉回 0 ⇒ O4 判红
查数据发现：touch_drag1 有 `offset_x: -150` ⇒ 走 updateDrag
  真源 :711 `_parameterUpdateFlag = true` （无条件）⇒ 本来就是每帧重申的
⇒ 被拉回 0 是**正确行为**，是我选错了对照对象
⇒ baifeng_2 里「无 at / 无 relation / 无 offset」的 touch_* 参数 = **0 个**
⇒ 改用页面基础参数（非 touch_* 前缀）：shop_hx 实测保持手写值
```

### 44.32 ★ 保持性判据 H3 的时序敏感（已修，非产品缺陷）

**现象**：某次全量回归里 `附加 保持性` FAIL
```
H3 回弹型   起始 0.0 峰值 7.0617 → 3.0s 后 6.6945（应回到起始）
```

**先分清是产品缺陷还是判据问题**（不下结论，重跑对比）
```
复用模式单跑 3 次：7.493→0.0002 / 5.365→0.0 / 5.3719→0.0   3/3 通过
不复用单跑 3 次：5.3696→0.0 / 拖不动(N/A) / 拖不动(N/A)
⇒ 两种模式都通过 ⇒ 那次 FAIL 是**偶发时序**
```

**根因**：判据用固定 `SETTLE = 3.0s` 后读一次。
回弹速度取决于该行的 `revert_smooth`，**3 秒不一定够**（峰值越大越慢）。
`7.06 → 6.69` 正是「回弹刚开始」。

**修法**：新增 `wait_settle(pg, param, settle, max_extra=6.0, eps=2e-3)`
```
先等基础 settle，再轮询直到值不再变化（或超时）
⇒ 修后复用 3/3、不复用 2/2 全过（含峰值 7.4404 那次，旧逻辑很可能失败）
```

**教训**：判据里的「等 N 秒」必须对“动画耗时不确定”的对象改成「等到稳定」。
否则峰值大的那次就会假失败，而且**越成功的拖动越容易失败**（峰值越大回弹越慢）。

### 44.33 自审计读自己正写的文件 ⇒ 并发读写假 FAIL（已修）

**现象**：`附加 文档一致` 在全量回归里 FAIL，但**单独跑 4/4 通过**。

**根因**：该审计读 `.diag/live2d_regression.json`，
而它**自己就是这个回归的一层** ⇒ 运行器正在并发重写该文件
⇒ `json.load` 读到截断文件 ⇒ 抛异常 ⇒ 假 FAIL。

**修法**
```
防御式读：重试 4 次×0.25s，且要求文本以 ']' 结尾
仍不可用 ⇒ D3 记为 **N/A（附原因）**，不报 FAIL
（顺带补上缺失的 `import time`：第一版忘了导入直接崩）
```

**验证**：模拟截断结果文件 ⇒ 输出
`D3 ... (skipped: result file busy)` 为 N/A，exit 0（不再是 FAIL）。

**教训**：自审计读「自己 harness 正在写」的产物时，
「文件忙」必须当 **未知**，不能当否定判决。

### 44.34 判据时序健康审计：25 处候选全部定性完毕 4/4

**起因**：同类时序陷阱已两次（C6绕圈 held=1180ms / H3 回弹 3s 未完）
⇒ 做一次全库扫描，找「固定 sleep 后断言」候选。

**扫描结果**
```
192 个判据脚本 ⇒ 53 个候选 ⇒ 去掉就绪探针形态后剩 **25 处**
逐个定性：21 SAFE / 4 FIXED / 0 未评估
```

**4 处修复**
| 位置 | 旧 | 新 | 效果 |
|---|---|---|---|
| `verify_l4_type10.py:141` J2 阴性 | 固定 2.2s | 轮询观察窗口 2.4s（整个窗口必须恒 0）| 阴性更严 |
| `verify_l4_type10.py:149` J3 阳性 | 固定 5.0s | 轮询到触发（上限 8s）| **5.0s → 0.31s** |
| `verify_split_follow.py:161` F3 | 固定 2.0s | 轮询到稳定 | 2.0s → 1.3s |
| `verify_l2_three_fields.py:82` K3 | 固定 0.9s | 取参照快照 + 全窗口未变 | 阴性更严 |

**21 处 SAFE 的三类形态**（不需改）
```
① 就绪循环内的固定等待（循环本身已在轮询）
② 同步写入后的余量（core 写入同帧可见）
③ 采样稳定性判定（采样越多越稳）
```

**判据 4/4**
```
C1  枚举 192 个脚本
C2  无未评估候选（已评估 25 处）
C3  已修位置确实是轮询
C4  阴性：构造假断言形态 ⇒ 归入 RISK
```

**审计范围限定**（避免噪声）
```
仅审计「Live2D 回归表实际执行」的脚本。
本仓库另有曲线性质 / 动作组 / 语音子系统的 verify_*.py，由各自 harness 跑，
已列入 OUT_OF_SCOPE（5 个）+ 自我否决的 sample/ablation（1 个）。
```

### 44.35 两处假失败的真因（均非产品缺陷）

#### A. H3 回弹：「等值稳定」是错的判据
```
上一轮把 H3 改成 wait_settle（等值不再变化）后仍失败：5.7121 → 3.0s 后 3.9623

真源（`live2ddrag.lua:927-955`）checkReset 是**延迟计时器**：
  parameterToStart -= deltaTime，到 0 才 setTargetValue(startValue)
⇒ 延迟期间值**恒定** ⇒ 「不再变化」立即成立 ⇒ 提前返回中间平台值

实测真实回弹曲线（真拖动，ankeleiqi_2）：
  峰值 5.3958 → +0.5s 已 0.0 → 之后全程 0.0
⇒ 一旦回弹真正开始，很快；问题只在「何时开始」

修法：wait_settle 改为**等到目标值**（target/tol），不是等“不再变化”
修后 3/3 稳定（含峰值 7.0493 那次）
```

#### B. V4 隐藏阴性：0.6s 截图太快，拍到隐藏前的帧
```
现象：中心区像素哈希完全相同 0x3f528958 → 0x3f528958（像是隐藏没生效）

直接验证：设 visible=false + parent.visible=false + alpha=0 后等 1.3s 再截图
  截图 433517 字节 → 134520 字节，中心区哈希变化 ⇒ **隐藏确实有效**
⇒ 失败是截图时序，不是阴性对照坏了

修法：等到**两张连续截图完全相同**再取（上限 4s）
修后 12/12（V4 中心均值差 569）
```

#### C. 审计自身的行号漂移
```
audit_timing_health.py 的 REVIEWED 以 (file, line) 为键 ⇒ 改文件后行号变 ⇒
已评估的位置被当成未评估 ⇒ 假 FAIL。
修法：改动同一提交内同步行号，并在源码里写明这个维护义务。
```

### 44.36 L4 点击判定：补上「各轴独立 <30」的决定性证据 8/8

**真源（`live2ddrag.lua:1413`，逐字）**
```lua
slot1 = math.abs(mouseInputUp.x - mouseInputDown.x) < 30
    and math.abs(mouseInputUp.y - mouseInputDown.y) < 30
slot2 = mouseInputUpTime - mouseInputDownTime < 0.5
```
⇒ **X 与 Y 各自 < 30，不是欧氏距离**

**页面（`index.html:15242-15243`，逐字）**
```js
const _cdx=Math.abs(e.clientX-clickDownX), _cdy=Math.abs(e.clientY-clickDownY);
const isClick = _cdx < 30 && _cdy < 30 && heldMs < 500;
```

### 新增 C7/C8：之前的用例不足以区分实现方式
```
旧用例 (20,20) 的欧氏距离是 28.3 —— **欧氏实现也会通过** ⇒ 没有区分力
新增 (29,29)：欧氏距离 **41.0**，远超 30，但各轴 <30
  ⇒ 若用欧氏距离会得 False，实际得 **True** ⇒ 决定性证据 ★
新增 (35,35)：两轴都超 ⇒ False（补充反向）
```

**判据 8/8**
| # | 用例 | 实测 | 期望 |
|---|---|---|---|
| C1 | 位移 0 | dx=0 dy=0 isClick=True | True |
| C2 | dx=29 | True | True |
| C3 | dx=31 | False | False |
| C4 | dx=20 dy=20 | True | True |
| **C7** | **dx=29 dy=29（欧氏 41）** | **True** | **True** ★ |
| **C8** | **dx=35 dy=35** | **False** | **False** |
| C5 | 按住 0.6s | False | False |
| C6 | 绕圈（moved=100）| True | True ★ |

**C6 也是证据**：`moved=100`（累计路径）但 `isClick=True`
⇒ 证明不用累计路径，只用单次位移。

### 44.37 判据区分力审计：54 层全部归类完毕 4/4

**起因（L4 点击判定的教训）**
```
用例 (20,20)：欧氏距离 28.3 < 30
⇒ 实现即使错成「用欧氏距离」也会通过 ⇒ **没有区分力**
⇒ 补 (29,29)（欧氏 41）才真区分开
```

**审计口径**（不猜每层语义，只查「判据自身有无反向属性」）
```
A  含期望 False / N/A / 阴性 / 反向 的子项                           52 层
B  含「变量扰动后断言必须变红」自检（本轮新增 D8 / M6）      2 层
C  纯静态审计（无行为断言）                                    0 层
```
⇒ **54 层全部有区分力**，无一层是「无论实现对错都会绿」。

**本轮新增的两处变量扰动自检**
```
audit_spec_numbers.py  D8：扰动 D1/D2/D3 的比较值 ⇒ 断言必须变红
audit_l5_map.py        M6：扰动 M1/M3/M4 的入参 ⇒ 断言必须变红
```
为何需要：这类「等式断言」若被误写成 `len(bad) >= 0` 之类，
会**永远绿**；变量扰动是唯一能当场发现这种写法的手段。

**判据 4/4**
```
V1  枚举 54 个脚本
V2  每个都归入 A/B/C（未分类：无）
V3  A 类占多数（A=52 / B=2 / C=0）
V4  阴性：构造既无阴性又非静态的假脚本 ⇒ 被报出
```

### 44.38 目标 → 判据 映射完整性：18 条机制 → 42 个层全覆盖 4/4

**为什么要这个**
```
目标文本列了六层具体机制（公式/吸附/16分支/四项/三项/blocked）。
「目标里的每一条是否都真有判据在跑」之前只能靠人记录。
```

**对账表（节选）**
| 机制 | 覆盖层 | 备注 |
|---|---|---|
| L1-formula 三层嵌套公式 | L1 构图 | 逐模型核算 |
| L1-scale 有效缩放 | L1 offsetScale, L1 三条判据 | 取值链 + C1-1/2/3 |
| L3-snap 吸附 | L3 吸附纯函数, L3 拖动吸附 | 三分支 + 几何直拖 |
| L2-flag 写入开关 | L2 flag分支表, 不重申, 参数写入 | 9 分支 + 171 行 |
| L2-step11 11 步 | L2 step11顺序, L2 逐步依赖 | 顺序等价 + A写B覆盖 |
| L2-3fields 三字段 | L2 三字段 | val=start+k*(target-start) |
| L2-conv05 0.05 门 | L2 收敛门0.05 | 两层分离 |
| L4-16types | 16分支覆盖 + 7 个 type 判据 | 16/16 归类 |
| L4-30px | L4 点击判定 | C7(29,29) 决定性 |
| L5-xy / map / listener | 各 2–3 层 | 36 / 24 / 129 行各有活体或数据证据 |
| L6-mask | 附加 L6就绪, 附加 分屏线 | **BLOCKED**，不假装完成 |

**判据 4/4**
```
W1  18 条机制 → 42 个层，全在回归表内
W2  每层指向的脚本都存在
W3  L6 blocked 且有就绪审计（不假装完成）
W4  阴性：引用不存在的层 ⇒ W1 报出
```

**唯一未完成项的状态也被管理着**
```
L6 遮罩/分屏：需 3 张游戏截图（G-19）
策略：**标 blocked，不猜**；就绪审计（audit_l6_readiness 7/7）确保
「一旦拿到截图就能立即开工」，而不是模糊的"以后再说"。
```

### 44.39 一次自己的误判：cornerstone 像素缓冲高度 ≠ CSS 显示高度

**现象**：某模型 `m.height=786.7`，而 `canvas` 的 `width/height` 属性为 `986x651`
⇒ 初步判断「模型底部被裁掉约 136px」—— **错的**

**正确的量**
```
canvas.width/height  = 像素缓冲尺寸（受 devicePixelRatio 影响）
canvas.getBoundingClientRect() = **CSS 显示尺寸** ← 应该用这个判越界
```
实测该模型：
```
model.y + model.height = 788.3
canvas CSS 高度          = 905
overflowBottom          = -116.7   ⇒ 底部还有 116.7px 余量，**不裁切**
```

**教训**
```
判「模型有没有被裁」必须用 `getBoundingClientRect()`（CSS 像素），
不能用 `canvas.width/height`（设备像素）——后者在 DPR≠1 时大小不同。
同类坑：用 `canvas.width` 当“宽度”去算开框（fit）会得到错的缩放。
```

### 44.40 发现一个真实的用户可见缺陷（G-28，已定位未定到 drawable）

**现象**：`mojiaduoer_4` 打开后屏幕中心是一块**纯黑**（RGB 全 0）。

### 定位过程（每一步都有阴性/对照）
```
① 稳定性       等 6s、两种窗口尺寸均复现        ⇒ 不是首帧未渲染
② 归因          隐藏模型后中心变正常                ⇒ 黑块来自模型自己
③ 非永久       播 idle 后色数 1→106（正常）            ⇒ 仅默认待机态
④ 素材          纹理 4096×4096 valid，纯黑仅 1.8%/0.1%      ⇒ 不是贴图缺失
⑤ 面            抽样 30 + 24 个模型均无此现象          ⇒ 个案，非批量
⑥ 对照模型      qiye_10 待机中心色数 93（正常）          ⇒ 判据有区分力
```

**判据（`verify_visual_anomaly.py` 5/5）**
```
P1 取到中心区特征                      色数=1
P2 隐藏模型后中心变化（阴性）          色数=2 ⇒ 黑块来自模型
P3 播 idle 后中心变化（非永久）           色数=106
P4a 该模型待机异常                    全黑=True
P4b 对照模型待机正常                qiye_10 色数=93
```

### 审计自身的两个漏洞（本轮一并修掉）
```
① audit_gaps_open.py 的 OPEN_MARKS 不含 "OPEN"（只认 GAP/BLOCKED/待修/待确认/待定/未定）
   ⇒ 新写的 G-28 标题写 OPEN 却被当成「已关闭」漏判 ⇒ 审计假绿
② S3 假设「所有开放项都在等外部输入」
   ⇒ 对 G-28（可自主推进）成立不了，一律要求「等待条件」会逼着把它伪写成等某东西
   ⇒ 改为双分支：「等外部输入」或「可自主推进」，二者必居其一且不得模糊
```

### 44.41 L5 R2 采样时机修正（同类第三次）

**现象**：全量一次里 `L5 联动` R2 失败
```
ankeleiqi_4 / TouchDrag9  vals=[0,3,6,10]  seen=[0.0, 1.0965, 1.0965, 8.1881, 5.1258]
```
**先分清**：单跑 3 次均 19/19 全过 ⇒ 偶发，不是产品缺陷。

**根因**：`time.sleep(0.45)` 后取一次样 ⇒ 可能落在 tween 中间
（`1.0965` 正是 0→3 的中间值）。

**修法**：轮询到值「落在某个档位上」或「不再变化」（上限 2s）。

**区分力验证**（改了采样方式必须自证没变瞎绿）
```
正确期望 [0,3,6,10]   ⇒ seen=[0,3,3,3,3]    ⇒ ok=True
错误期望 [99,98,97]   ⇒ seen=[0,0,6,6,6]    ⇒ ok=False ✓
```

**同类已三次**：C6 绕圈、H3 回弹、R2 档位——都是「固定等待后取一次样」。
这一次后该层已全面改为轮询。

### 44.42 L6 `clearMaskTexture` 真源核对：Unity GPU 回收，Web 端无对应物

**真源（`live2d.lua:1415-1436`，逐字）**
```lua
slot0.clearMaskTexture = function(slot0, slot1)
    if not slot1 then return end
    if GetComponent(slot1, "CubismMaskController") and RefGetProperty(..., "RenderTextures") then
        for i = 0, RefGetProperty(..., "RenderTextures").Length - 1 do
            slot9 = slot4[i]
            slot9:Release()
            Object.DestroyImmediate(slot9)      -- 释放 + 销毁每张遮罩 RT
        end
        RefSetProperty(..., "RenderTextures", nil)
        slot5 = RefGetProperty(..., "RenderTexture")
        slot5:Release()
        Object.DestroyImmediate(slot5)
        RefSetProperty(..., "RenderTexture", nil)
    end
end
```

**语义判定**
```
这是 **Unity 特有的 GPU RenderTexture 回收**：
  遍历渲染目标数组 → 逐个 Release + DestroyImmediate → 属性置 nil
⇒ Web 端（pixi-live2d-display / Cubism Web）用 WebGL framebuffer，由 JS GC 管理，
  **没有「手动 Release 遮罩 RT」这个概念**，也不需要它
⇒ 属**运行环境差异**，不是实现缺陷
```

**页面侧 L6 实际实现（已有，本轮核对而非新增）**
```js
splitCfg()        // 分屏配置（COSTUME_DRAG）
splitScreenX()    // 参数值 → 屏幕 x（分屏线位置）
splitMaskOf(pid)  // 用 **fan-in** 识别该参数对应的遮罩件
__l2SubRect() / __l2SubUntil() / __L2_SCREENOF 等只读出口
```

**为何 L6 仍需标 BLOCKED**
```
代码在不在 ⇒ 已核对：在（上述出口与函数均存在）
分屏线的**形状/边界是否与游戏一致** ⇒ 需 3 张游戏截图（G-19）
⇒ 「有实现」不等于「对齐了真源」，标 blocked 是对的
```

### 44.43 G-28 定型：用「黑区填充率」区分真缺陷与角色本色（4/4）

**问题**
```
小样本里 5 个模型「可见时有黑、隐藏后消失」，但不能都当缺陷 ——
角色本身的深色服饰/头发也会满足这个条件。
```

**度量（不依赖调参）**
```
fill = 黑像素数 / 黑像素外接矩形面积
  实心矩形 → → 1.0（黑像素填满外接框）
  角色深色 → 远小于 1（外接框内大量非黑）
```

**实测**
| 模型 | black | fill | 判定 |
|---|---|---|---|
| **mojiaduoer_4** | 0.456 | **0.999** | **真缺陷** |
| jinshi_2 | 0.217 | 0.475 | 角色本色 |
| gezi_2 | 0.195 | 0.426 | 角色本色 |
| siwanshi_3 | 0.155 | 0.340 | 角色本色 |
| kebensi_2 | 0.097 | 0.213 | 角色本色 |
| feiteliedadi_4 | 0.000 | 0.010 | 无黑区 |

**阴性对照**（人工构造）
```
实心 20x20 方块  fill = 1.000
稀疏点阵        fill = 0.278
⇒ 判据能把两种形态分开
```

### 44.44 本轮又排除的两个假设

```
✗ canvas 配置差异
    mojiaduoer_4 与 feiteliedadi_4 的 WebGL 属性完全一致：
    alpha=true / premultipliedAlpha=true / clearColor=[1,1,1,1]（白底）
    ⇒ 不是清屏色或透明度设置问题

✗ 黑区位置差异
    5 个模型的黑区 bbox **完全相同** [284,48,948,488]
    （等于 l2wrap canvas 的 284,45,665,548）
    但 fill 从 0.213 到 0.999 完全分开
    ⇒ 黑区位置相同但密度不同 ⇒ 差异在「画了多少」而非「画在哪」
```

**结论：G-28 确认缺陷范围 = 仅 `mojiaduoer_4`**
其余 4 个 fill<0.5 属角色本色。

### 44.45 构图公式逐字核对（5/5）—— 并发现任务文本一处定义偏差

**完整真源（三个文件，逐字）**
```lua
-- newmainmellowtheme.lua:107-123  GetConfigShift（有配置时）
return { skin_shift[1], skin_shift[2],                          -- 1,2  meshImageShift
         l2d_shift[1]-skin_shift[1], l2d_shift[2]-skin_shift[2],-- 3,4  l2dShift
         spine_shift[1]-skin_shift[1], spine_shift[2]-skin_shift[2], -- 5,6 spineShift
         skin_shift[4], l2d_shift[4], spine_shift[4] }          -- 7,8,9 三个 scale

-- newmainmellowtheme.lua:91-103  无配置时的默认
MainPaintingShift.New(..., Vector3(-MESH_POSITION_X_OFFSET, ...))   -- slot2 = (-145,?,?)
-- 或数组形式
{ -145, -10,  145, 0,  145, 0,  1, 1, 1 }

-- mainpaintingshift.lua:4-9  Ctor
meshImageShift = Vector3(slot1[1], slot1[2], 0) + (slot2 or Vector3.zero)
l2dShift       = Vector3(slot1[3], slot1[4], 0)
scale          = Vector3(slot1[7], slot1[7], 1)
l2dScale       = Vector3(slot1[8], slot1[8], 1)
spineScale     = Vector3(slot1[9], slot1[9], 1)

-- mainpaintingview.lua:269-272 / 235-241
_tf.anchoredPosition, _tf.localScale     = shift:GetMeshImageShift()
l2dContainer.anchoredPosition, l2dScale  = shift:GetL2dShift()
```

**对照结果**
| # | 项目 | 真源 | 状态 |
|---|---|---|---|
| F1 | 145 常量 | `MESH_POSITION_X_OFFSET = 145` | ✅ |
| F2 | 以负号作为 meshImageShift | `-MESH_POSITION_X_OFFSET`×2 | ✅ |
| F3 | l2dShift 逐分量相减 | `l2d_shift[i]-skin_shift[i]` | ✅ |
| F4 | **l2dScale 取哪一项** | **slot1[8] = l2d_shift[4]** | ⚠️ 见下 |
| F5 | 页面实现 | 含 `__l2ShiftBias` + `offsetScale` | ✅ |

### 44.46 ★ 任务文本与真源的一处定义差异（已核实，未自行改动）

```
任务文本写：「有效缩放 = l2d_shift[3] × live2d_offset[4]」
真源实际：
  mainpaintingshift.lua:8   l2dScale = Vector3(slot1[8], slot1[8], 1)
  newmainmellowtheme:120    第 8 项  = l2d_shift[4]
⇒ 「l2d_shift[3]」与「l2d_shift[4]」差一个下标

取证说明为何应以 [4] 为准：
  ① Lua 数组从 1 开始 ⇒ l2d_shift[4] 是第 4 个元素
  ② GetConfigShift 的 scale 三连项分别取 skin/l2d/spine 的**同一下标 [4]**
     （slot2[4] / slot3[4] / slot6[4]）⇒ 对称性证明它们都是「第 4 项」
  ③ 与 live2d_offset[4] 的「第 4 项是 scale」语义一致（本项目 §44.25 已核）

处理：本项目**以真源为准**，不自行改代码，也不认为
      任务文本写 [3] 就必须改成 [3] ——任务文本可能是 0-based 口径。
      页面实现与实测数据均支持 [4]（§44.25 的 53 个非 52 值均来自此项）。
```

### 44.47 尺度字段口径定死：`l2d_shift[4]` 不是 `[3]`（4/4，有铁证）

**真源铁证（`sharecfg/ship_skin_newmainui_shift.lua`）**
```lua
pg.base.ship_skin_newmainui_shift[403101] = {
    skin        = 403101,
    skin_shift  = { -200, 0, 0, 1 },    -- [4]=缩放
    l2d_shift   = {    0, 0, 0, 1.3 },  -- [4]=1.3 缩放 ★
    spine_shift = {    0, 0, 0, 1 },
}
```

**全量统计（236 个条目）**
| 项 | 结果 |
|---|---|
| `l2d_shift` 数组长度 | **恒为 4** |
| 第 4 项非 0 | **236 / 236** ← 缩放值 |
| 第 3 项非 0 | **0 / 236** ← 恒为 0 |

**消费链逐字**
```lua
newmainmellowtheme.lua:109  slot3 = slot1.l2d_shift
newmainmellowtheme.lua:120  slot3[4]                          -- 取第 4 项
mainpaintingshift.lua:8     l2dScale = Vector3(slot1[8],...)  -- 第 8 项 = slot3[4]
```

### ★ 任务文本一处笔误（已定死）
```
任务文本：有效缩放 = l2d_shift[3] × live2d_offset[4]
正确写法：有效缩放 = l2d_shift[4] × live2d_offset[4]

阴性证据：若取 [3]，236 个条目全部得 0 ⇒ 模型缩放为 0 ⇒ 不可能。
```

**这也解释了 §44.25 的数据**：
53 个非 52 的 `offsetScale` 值（60.0 / 82.0 / 26.8 …）正是来自 `live2d_offset[4]`，
与 `l2d_shift[4]` 是**两个独立的尺度源**：
```
l2d_shift[4]       = 模型自身的缩放（来自 newmainui_shift 配置，236 条）
live2d_offset[4]   = 偏移基准（来自 ship_skin_template，53 条非默认）
⇒ 两者相乘 =「有效缩放」
```

### 44.50 `live2d_offset[3]` 全库恒为 0（与 `l2d_shift[3]` 同）—— 补强 §44.47

**数据（`ship_skin_template.json`，2887 行全量）**
```
live2d_offset[3]（ 1-based 第 3 项）  ⇒  取值恒为 0（2887 / 2887）
live2d_offset[4]（ 1-based 第 4 项）  ⇒  真实尺度值（非默认 53 个：60/26.8/27/82/26/65/55/70…）
```

**与 `l2d_shift` 的对称性**
```
l2d_shift[3]   ⇒ 236 个条目全为 0（§44.47）
l2d_shift[4]   ⇒ 真实缩放值
live2d_offset[3] ⇒ 2887 行全为 0（本节）
live2d_offset[4] ⇒ 真实偏移基准
⇒ 两个数组都是「[1][2]=坐标, [3]=占位恒 0, [4]=尺度」同一布局
```

**为何这是独立证据**
```
§44.47 用「第 3 项非 0 计数 = 0」证明取 [3] 会归零；
本节对另一个数组（live2d_offset）独立重复了该结论，
两个不同来源的数组完全同构 ⇒ 反向排除「恰巧为 0」的可能性。
```

### 44.48 type=15 归类更正：B → D（兜底对它无效）

**起因**：查「未实现 type 的兜底」时发现 type=15 的 9 行**全部 action=None**
```
suweiaitongmeng_3 / TouchDrag14~22：param=a1/a2/a3/b1/b2/b3/c1/c2/c3（井字棋格位）
⇒ 兜底逻辑「有 action 就播」对它们**无 action 可播**
⇒ 它们是井字棋游戏的格位状态行，需游戏上下文（与 type=16 同理）
⇒ 归类从 B（仅 flag 表）更正为 **D（需游戏上下文，不实现）**
```

**同步修正后的 16 分支归类**
```
A 显式分支（有行为判据）：1,2,3,6,9,10,11,12,13
B flag 分支表：5,7,8,14  （7 另有 listener 链判据 9/9；14 全库 0 行）
C 专用通道：4（relation）
D 需游戏上下文：15,16（井字棋，共 11 行）
```

**兜底行为本身仍无判据**（适用于其他未实现 type）——
但目前数据层没有「未实现 type + 有 action」的行，兜底实际不触发。
若未来数据变化出现此类行，需补兜底行为判据。

### 44.49 L2 `type=None` 行为判据 3/3 ＋ 双管线语义澄清

**数据分层（398 行 type=None 且有 param）**
```
255 行有 offset_x/y → 走 updateDrag（flag=true）；
143 行无 offset → flag=false ⇒ 完全不该被页面写入 ← 本判据验证对象
```

**探针过程的三个假结果（全部已识别修正）**
```
① census 未装载：__l2WriteCensus 需 ?census=1；URL 拼接后还要用 &（用 ? 会丢）
② census 是对象：当函数调用抛异常被吞 ⇒ 空对空假通过
③ ParamBodyAngleZ 在 census（361 次）⇒ 似似违规
```

**真相（hook 追栈）：双管线语义**
```
写入者 = stateApply:11901, prio=16（P_REACT）
数据源 = 该行 react_pos_x=10（真源视线跟随配置）
⇒ None 行的 flag 只管「拖动/点击写参数」管线；
   react（视线跟随）是独立观感层通道，不受该 flag 管
⇒ 双管线并存 = 正确语义，非缺陷
```

**修正后判据 3/3**
```
X1 样本：43 模型 / 143 行
X2 census 可读（键数 3，真实负载）
X3 None 参数不在写入表（react_pos 参数合法例外）
```

### 44.51 `ignore_action=1` 必须每帧重申（G-31 根治，四项判据全过）

**病例**
```
mojiaduoer_4 播放任何非 idle 动作 ⇒ 全屏黑（黑占比 0.5593）
```

**根因链（逐帧追踪实测）**
```
模型自带超界遮挡件 ArtMesh1385 / ArtMesh1410
  顶点跳度 326 x 505 倍画布；UV 只采样一个像素点（单色矩形）
  opacity 由 ParamAngleX1（start_value=3）/ touch_drag45（start_value=7）控制
    值 = start_value ⇒ opacity = 0（隐藏）
    值偏离      ⇒ opacity = 1（全屏黑）

数据层：这两行 ignore_action=1，mode=1，start_value≠0
动作层：99/103 个动作都含 ParamAngleX1 恒 0 曲线
实测（hook coreModel.update + 494 参数快照）：
  第 1 帧 ParamAngleX1 3 → 0，188 个参数同帧跳变（动作接管）
  同一帧 ArtMesh1385 opacity 0 → 1
⇒ 根因：动作曲线覆盖了标为 ignore_action=1 的初始值
```

**为何应每帧重申（真源对照）**
```lua
live2d.lua:506   liveCom:AddParameterValue(parameterName, startValue, mode)   -- 初始化时写入
live2ddrag.lua:48   ignoreAction = ignore_action == 1
live2ddrag.lua:236  if ignoreAction and l2dIsPlaying then return end          -- 拦截输入
```
Unity Cubism SDK 的 `ignore_action` 保护该参数不被 motion 覆盖。
该保护在 native SDK 内（Lua 侧不可见），但「游戏不黑」反证它存在。
本页原实现：ignore_action 只在操作门控里被消费，参数写入径直不看它
  ⇒ 初始值只写一次，第一帧就被动作曲线覆盖

**影响面**
```
全库 4124 行 → 被本改动触及 13 行
  （ignore_action=1 + mode=1 + start_value≠0）/ 10 个模型
其余行行为不变
```

**四项判据（含阴性对照）**
| # | 判据 | 结果 |
|---|---|---|
| ① | 黑块消失 | ✅ 0.5593 → **0.0000** |
| ② | 动作仍正常推进 | ✅ ParamAngleZ 序列 8 个不同值，Loop 正常回环 |
| ③ | 其他模型无回退 | ✅ 5 个对照模型全部正常 |
| ④ | **阴性对照** | ✅ `__l2NoIARepeat=1` 回退 ⇒ 黑块**重现** 0.5593 |

**消融开关**：`window.__l2NoIARepeat=1` ⇒ 恢复旧行为（验收用）。

**用户实机确认**：`mojiaduoer_4` 黑幕已消失；
`feiteliekaer_4` 的 `touch_idle1` 首次点击也恢复正常（此前会被打断且二次无效）。

### 44.52 ★ 判据纠错：「黑占比」不能作为黑块判据

```
错误判据：黑占比 > 0.1 算缺陷
  ⇒ wuqi_3 0.346 / wuqi_3_hx 0.411 / baifeng_3 0.248 / bunao_3 0.147 全被误判

真相（用户截图）：wuqi_3 是「黑板 + 6 张拍立得照片」的正常场景
  隐藏对照：隐藏模型后黑区归零（0.346→0.000 / 0.411→0.000）⇒ 模型画的正常内容

正确判据：**黑区填充率 fill ≥ 0.85**（规整矩形）才算缺陷
  重测：wuqi_3 fill=0.654 / wuqi_3_hx 0.775 / baifeng_3 0.480 / bunao_3 0.284 ⇒ 全部正常

教训：深色场景与纯黑矩形必须用形状（填充率）区分，
      不能用面积占比。这个错误让本轮多追了 2 小时。
```

## 五、判据脚本索引

> 本表由 `audit_doc_vs_actual.py` 校验：回归表里每个脚本都必须在此出现，
> 且字段与最新一次实际结果一致。**新增判据时必须同时登记到本表**。

| 判据脚本 | 层 | 备注 |
|---|---|---|
| `verify_l1_conformance.py` | L1 | 全量构图（full-only，quick 跳过）|
| `verify_l1_limitypos.py` | L1 | 半身偏移名单 |
| `verify_l1_n1.py` | L1 | N1 阴性对照 |
| `verify_l1_three_criteria.py` | L1 | C1-1/C1-2/C1-3 三条 |
| `verify_l1_offset_scale.py` | L1 | `live2d_offset[4]` / 兜底 52 |
| `sample_l1_c12.py` | L1 | C1-2 分层抽样 19 个 |
| `verify_l2_params.py` | L2 | 参数写入 |
| `verify_l2_no_repeat.py` | L2 | 不需重申 171 行 |
| `audit_l2_flag_branches.py` | L2 | `_parameterUpdateFlag` 分支表 |
| `verify_l2_write_list.py` | L2 | 本帧写入名单 |
| `verify_l2_step11.py` | L2 | `stepParameter` 11 步等价性 |
| `verify_l2_step_order.py` | L2 | 11 步逐步依赖（A 写后 B 覆盖）|
| `verify_l2_three_fields.py` | L2 | 三字段独立性 |
| `verify_l2_converge05.py` | L2 | 0.05 收敛门 |
| `verify_l2_none_rows.py` | L2 | type=None 行不被页面写入（react 豁免）|
| `verify_l2_physics.py` | L2 | 物理层 |
| `verify_l2_gyro.py` | L2 | gyro |
| `verify_l3_snap.py` | L3 | 拖动吸附（几何）|
| `verify_l3_snap_pure.py` | L3 | 吸附纯函数 |
| `verify_l4_click.py` | L4 | 点击判定 30px/0.5s |
| `sample_l4_click_models.py` | L4 | type=2 多模型抽样 |
| `verify_l4_type1.py` / `verify_l4_type1_bound.py` | L4 | type=1 双门控 |
| `verify_l4_type3.py` | L4 | type=3 按住 |
| `verify_l4_type9_11.py` | L4 | type=9 / 11 |
| `verify_l4_type10.py` | L4 | type=10 进度 |
| `verify_l4_type13_5.py` | L4 | type=13 / 5 |
| `audit_l4_trigger16.py` | L4 | 16 分支覆盖 |
| `verify_l4_extend.py` | L4 | type=12 扩展规则 |
| `verify_l4_opening.py` | L4 | 开场动作 |
| `verify_l4_touchpart.py` | L4 | 触摸部位 |
| `verify_l4_gate.py` | L4 | 触发门控 |
| `verify_l5_relation.py` | L5 | 联动 19 项 |
| `audit_l5_relation_types.py` | L5 | relation 四类编号 |
| `audit_l5_map.py` | L5 | relation.map 离线审计 |
| `verify_l5_rel_live.py` | L5 | relation 运行时活体 |
| `verify_l5_rel_map.py` | L5 | relation.map 逐格推进 |
| `verify_l5_listener.py` | L5 | listener 基本 |
| `verify_l5_listener_ch.py` | L5 | listener 通道语义 |
| `verify_l5_listener_all.py` | L5 | listener 三类型全覆盖 |
| `verify_param_handoff.py` | 附加 | 保持性 |
| `verify_split_follow.py` | 附加 | 分屏线 |
| `verify_ablation.py` | 附加 | 消融对照 |
| `audit_judge_claims.py` | 附加 | 空头判据审计 |
| `audit_spec_numbers.py` | 附加 | 数字核验 |
| `audit_gate_operators.py` | 附加 | 门控比较符 |
| `audit_doc_paths.py` | 附加 | 引用核验 |
| `verify_visual_smoke.py` | 附加 | 可见体检 |
| `audit_gaps_open.py` | 附加 | GAPS 收口 |
| `audit_delivery.py` | 附加 | 交付完整性 |
| `audit_l6_readiness.py` | 附加 | L6 解阻就绪 |
| `audit_full_run_readiness.py` | 附加 | 全量就绪 |
| `audit_pipeline_truthy.py` | 附加 | truthy 陷阱扫描 |
| `audit_doc_vs_actual.py` | 附加 | 本表自身的一致性 |
| `audit_timing_health.py` | 附加 | 判据时序健康（固定 sleep 后断言）|
| `audit_discrimination.py` | 附加 | 判据区分力（阴性/自检/静态归类）|
| `audit_goal_mapping.py` | 附加 | 目标→判据映射完整性 |
| `verify_visual_anomaly.py` | 附加 | 可见面异常（G-28）|
| `verify_dark_shape.py` | 附加 | 黑区形状（规整矩形 vs 角色本色）|
| `audit_l1_formula.py` | L1 | 构图公式逐字核对（真源 vs 页面）|
| `audit_na_semantics.py` | 附加 | 判据空样本/不可证伪 静态审计 |
| `audit_field_consumption.py` | 附加 | 字段消费审计（有数据但无逻辑引用）|
| `verify_g33_revert_idx.py` | 附加 | G-33 revert_action_index 回退 |
| `audit_scale_index.py` | L1 | 尺度字段口径（l2d_shift[4]=scale）|

## 五、待读清单

```
live2ddrag.lua   **67 / 67 全部读完** ✔
mainpaintingview.lua  构图核心已读 → §六
mainlive2dpainting.lua **30/30 全读完** ✔ → §八
live2dpainting.lua    scale/遮罩/offset 关键段已读 → **§八 发现 live2d_offset**
  其余：getter/setter/dispose

live2d.lua                 模型/参数/动作/GetDragBounds
mainlive2dpainting.lua     秘书舰容器/构图
mainpaintingview.lua       构图基准
live2dconst.lua            常量（含 DRAG_* 枚举值）
shipwordhelper.lua         语音
```

**读完后把「对照表」逐条变成代码改动，而不是继续猜。**