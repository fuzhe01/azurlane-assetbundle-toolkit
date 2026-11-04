# Live2D 机制清单（从游戏 Lua 业务层重建，2026-11-04）

> **来源**：`D:\AzurLaneLuaScripts\CN\view\ship\` 的 Lua 反编译源码（游戏真实业务层）。
> **用途**：替代 `PLAN_live2d_v2` 的 C（判定区重建）/ D（参数保留收敛）阶段 ——
> 那两阶段建立在**我们自己的探针**上，而 2026-11-04 已证明探针会失效、结论会自相矛盾。
> **证据规则**：每条带 `文件:行号` + 原文片段；无片段的标 `未取证`，不得当结论用。

## 文件清单

| 文件 | 作用 | 行数 |
|---|---|---|
| `live2d.lua` | 主状态机 / 触摸入口 / 触发类型枚举 | 1525 |
| `live2ddrag.lua` | 单个判定区的行为（拖拽/点击/参数） | 1547 |
| `live2dpainting.lua` | 立绘模式（另一套实现） | 1595 |
| `live2dconst.lua` | 常量与存盘 | 205 |
| `live2dboundsui.lua` | 判定区 UI 可视化 | 缺 |
| `live2dextend.lua` | 扩展 | 167 |

⚠️ 缺文件: ['live2dboundsui.lua']

## 机制条目

### M01 触发类型枚举

**来源**：`live2d.lua`　**语义**：16 种 action_trigger.type，与 ship_l2d 真源一一对应

```lua
-- live2d.lua:31
slot7 = 0.3
slot0.DRAG_TIME_ACTION = 1
slot0.DRAG_CLICK_ACTION = 2

-- live2d.lua:32
slot0.DRAG_TIME_ACTION = 1
slot0.DRAG_CLICK_ACTION = 2
slot0.DRAG_DOWN_ACTION = 3

-- live2d.lua:33
slot0.DRAG_CLICK_ACTION = 2
slot0.DRAG_DOWN_ACTION = 3
slot0.DRAG_RELATION_XY = 4

-- live2d.lua:34
slot0.DRAG_DOWN_ACTION = 3
slot0.DRAG_RELATION_XY = 4
slot0.DRAG_RELATION_IDLE = 5

-- live2d.lua:35
slot0.DRAG_RELATION_XY = 4
slot0.DRAG_RELATION_IDLE = 5
slot0.DRAG_CLICK_MANY = 6

-- live2d.lua:36
slot0.DRAG_RELATION_IDLE = 5
slot0.DRAG_CLICK_MANY = 6
slot0.DRAG_LISTENER_EVENT = 7

```

### M02 动作事件枚举

**来源**：`live2d.lua`　**语义**：7 种内部动作通知类型

```lua
-- live2d.lua:47
slot0.DRAG_GAME_XIAQI_RESULT = 16
slot0.ON_ACTION_PLAY = 1
slot0.ON_ACTION_DRAG_CLICK = 2

-- live2d.lua:48
slot0.ON_ACTION_PLAY = 1
slot0.ON_ACTION_DRAG_CLICK = 2
slot0.ON_ACTION_CHANGE_IDLE = 3

-- live2d.lua:49
slot0.ON_ACTION_DRAG_CLICK = 2
slot0.ON_ACTION_CHANGE_IDLE = 3
slot0.ON_ACTION_PARAMETER = 4

-- live2d.lua:50
slot0.ON_ACTION_CHANGE_IDLE = 3
slot0.ON_ACTION_PARAMETER = 4
slot0.ON_ACTION_DOWN = 5

-- live2d.lua:51
slot0.ON_ACTION_PARAMETER = 4
slot0.ON_ACTION_DOWN = 5
slot0.ON_ACTION_XY_TRIGGER = 6

-- live2d.lua:52
slot0.ON_ACTION_DOWN = 5
slot0.ON_ACTION_XY_TRIGGER = 6
slot0.ON_ACTION_DRAG_TRIGGER = 7

```

### M03 触摸入口

**来源**：`live2d.lua`　**语义**：三个入口；onPointDown 只处理拖拽，点击在 drag 对象内部

```lua
-- live2d.lua:585

slot0.onPointDown = function(slot0, slot1)
	if not slot0._l2dCharEnable then

-- live2d.lua:606

slot0.onPointUp = function(slot0, slot1)
	if not slot0._l2dCharEnable then

-- live2d.lua:624

slot0.onPointDrag = function(slot0, slot1)
	if not slot0._l2dCharEnable then

```

### M04 命中来源

**来源**：`live2d.lua`　**语义**：★ 命中由 Live2dChar(C#) 返回索引，Lua 不参与几何计算

```lua
-- live2d.lua:592

	if #slot0.drags > 0 and slot0.liveCom:GetDragPart() > 0 then
		slot2 = slot0.liveCom:GetDragPart()

-- live2d.lua:593
	if #slot0.drags > 0 and slot0.liveCom:GetDragPart() > 0 then
		slot2 = slot0.liveCom:GetDragPart()
		slot3 = slot0.dragParts[slot2]

-- live2d.lua:614
	if slot0.drags and #slot0.drags > 0 then
		if slot0.liveCom:GetDragPart() > 0 then
			slot3 = slot0.dragParts[slot2]

-- live2d.lua:1028
slot0.GetTouchPart = function(slot0)
	return slot0.liveCom:GetTouchPart()
end

```

### M05 点击判定（距离/时长）

**来源**：`live2ddrag.lua`　**语义**：★ 位移阈值；配套时长阈值 0.5s

```lua
-- live2ddrag.lua:1413
	elseif slot0.firstStop then
		slot1 = math.abs(slot0.mouseInputUp.x - slot0.mouseInputDown.x) < 30 and math.abs(slot0.mouseInputUp.y - slot0.mouseInputDown.y) < 30
		slot2 = slot0.mouseInputUpTime - slot0.mouseInputDownTime < 0.5

```

### M06 播动作时是否响应

**来源**：`live2ddrag.lua`　**语义**：l2dIsPlaying 时默认不触发（focus==1 且同动作除外）

```lua
-- live2ddrag.lua:236
slot0.startDrag = function(slot0, slot1)
	if slot0.ignoreAction and slot0.l2dIsPlaying then
		return

-- live2ddrag.lua:636
		if not slot0._parameterUpdateFlag then
			if not slot0.l2dIsPlaying then
				slot0._parameterUpdateFlag = true

-- live2ddrag.lua:645
			end
		elseif slot0._parameterUpdateFlag == true and slot0.l2dIsPlaying and table.contains(slot0.actionTrigger.remove_com_list, slot0.l2dPlayActionName) then
			slot0._parameterUpdateFlag = false

-- live2ddrag.lua:814

	if slot0.prepareTargetValue and not slot0.l2dIsPlaying then
		slot0:setTargetValue(slot0.prepareTargetValue)

-- live2ddrag.lua:862

			if slot0.l2dIsPlaying then
				if slot0.l2dPlayActionName == slot0.actionTrigger.action then

-- live2ddrag.lua:1011

				if slot3 < slot0.triggerActionTime and not slot0.l2dIsPlaying then
					slot0:onEventCallback(Live2DPainting.EVENT_ACTION_APPLY, nil, function (slot0)

```

### M07 待机门控 idle_on/idle_off

**来源**：`live2ddrag.lua`　**语义**：两个字段**反向语义**：idle_on 是白名单、idle_off 是黑名单

```lua
-- live2ddrag.lua:1393
	if slot0.l2dIdleIndex and slot0.idleOn and #slot0.idleOn > 0 then
		slot0.reactConditionFlag = not table.contains(slot0.idleOn, slot0.l2dIdleIndex)
	end

-- live2ddrag.lua:1397
	if slot0.l2dIdleIndex and slot0.idleOff and #slot0.idleOff > 0 then
		slot0.reactConditionFlag = table.contains(slot0.idleOff, slot0.l2dIdleIndex)
	end

```

### M08 拖拽会话开关 _active

**来源**：`live2ddrag.lua`　**语义**：★ startDrag 置 true / stopDrag 置 false，是「手指按下」状态，不是「可点性」

```lua
-- live2ddrag.lua:88
	slot0.randomAttitudeIndex = L2D_RANDOM_PARAM
	slot0._active = false
	slot0._parameterCom = nil

-- live2ddrag.lua:243
	if not slot0._active then
		slot0._active = true
		slot0.mouseInputDown = Input.mousePosition

-- live2ddrag.lua:258
	if slot0._active then
		slot0._active = false

-- live2ddrag.lua:1535
slot0.dispose = function(slot0)
	slot0._active = false
	slot0._parameterCom = nil

```

### M09 忽略动作 ignoreAction

**来源**：`live2ddrag.lua`　**语义**：ignore_action=1 时，播动作期间不响应按下

```lua
-- live2ddrag.lua:236
slot0.startDrag = function(slot0, slot1)
	if slot0.ignoreAction and slot0.l2dIsPlaying then
		return

```

### M10 换装区是否可点 IsTouchAble

**来源**：`live2ddrag.lua`　**语义**：★ **恒 return true**，游戏不用它筛选

```lua
-- live2ddrag.lua:1269

slot0.IsTouchAble = function(slot0)
	return true

```

### M11 判定区收集 GetDragBounds

**来源**：`live2d.lua`　**语义**：★ 判据链：有 Part → IsTouchAble(恒真) → 收集 MeshRenderer 交给 Unity 射线

```lua
-- live2d.lua:1314
			for slot4 = 1, #slot0.drags do
				if slot0.liveCom:GetDrawablePart(slot0.drags[slot4].drawAbleName) then
					slot0.drags[slot4]:IsTouchAble()

```

### M12 冷却 click_cd

**来源**：`live2ddrag.lua`　**语义**：配置里的点击冷却列表

```lua
-- live2ddrag.lua:207
	if slot1 == Live2DPainting.ON_ACTION_DRAG_CLICK then
		if slot0.actionTrigger.click_cd and table.contains(slot0.actionTrigger.click_cd, slot2.draw_able_name) then
			slot0.nextTriggerTime = slot0.limitTime

-- live2ddrag.lua:207
	if slot1 == Live2DPainting.ON_ACTION_DRAG_CLICK then
		if slot0.actionTrigger.click_cd and table.contains(slot0.actionTrigger.click_cd, slot2.draw_able_name) then
			slot0.nextTriggerTime = slot0.limitTime

```

### M13 触发延迟窗

**来源**：`live2ddrag.lua`　**语义**：★ 0.1 秒延迟触发窗

```lua
-- live2ddrag.lua:1419
				if slot0.l2dPlayActionName == slot0.actionTrigger.action then
					slot0.clickTriggerTime = Time.realtimeSinceStartup + 0.1
				end

-- live2ddrag.lua:1422
			elseif not slot0.l2dIsPlaying then
				slot0.clickTriggerTime = Time.realtimeSinceStartup + 0.1
			end

```

### M14 参数平滑 smooth

**来源**：`live2ddrag.lua`　**语义**：smooth 驱动参数过渡时长

```lua
-- live2ddrag.lua:94
	slot0.parameterSmooth = 0
	slot0.parameterSmoothTime = slot0.smooth
	slot0.mouseInputDown = Vector2(0, 0)

-- live2ddrag.lua:252

		slot0.parameterSmoothTime = slot0.smooth
	end

-- live2ddrag.lua:285
		slot0.parameterToStart = slot0.revert / 1000
		slot0.parameterSmoothTime = slot0.smoothRevert
	end

```

### M15 回弹 revert

**来源**：`live2ddrag.lua`　**语义**：stopDrag 时调用，回弹到 revert 目标

```lua
-- live2ddrag.lua:260

		slot0:setParameterRevert()

```

### M16 参数范围修正

**来源**：`live2ddrag.lua`　**语义**：拖动值夹进 range / range_abs / drag_direct

```lua
-- live2ddrag.lua:155
						slot9 = true
						slot20 = slot0:fixParameterTargetValue(slot20, slot0.range, slot0.rangeAbs, slot0.dragDirect)

-- live2ddrag.lua:263
		if slot0.offsetDragX then
			slot0.offsetDragTargetX = slot0:fixParameterTargetValue(slot0.offsetDragX, slot0.range, slot0.rangeAbs, slot0.dragDirect)
		end

-- live2ddrag.lua:267
		if slot0.offsetDragY then
			slot0.offsetDragTargetY = slot0:fixParameterTargetValue(slot0.offsetDragY, slot0.range, slot0.rangeAbs, slot0.dragDirect)
		end

-- live2ddrag.lua:707
		if slot1 then
			slot0:setTargetValue(slot0:fixParameterTargetValue(slot1, slot0.range, slot0.rangeAbs, slot0.dragDirect))
		end

-- live2ddrag.lua:797
	if slot2 then
		slot0:setTargetValue(slot0:fixParameterTargetValue(slot1, slot0.range, slot0.rangeAbs, slot0.dragDirect))
	end

-- live2ddrag.lua:904
slot0.fixRelationParameter = function(slot0, slot1, slot2)
	return slot0:fixParameterTargetValue(slot1, slot2.range or slot0.range, slot2.rangeAbs and slot2.rangeAbs == 1 or slot0.rangeAbs, slot2.drag_direct and slot2.drag_direct or slot0.dragDirect)
end

```

## 关键结论（与现有实现的差异）

| # | 游戏的做法 | 我们的做法 | 差异 |
|---|---|---|---|
| 1 | 命中由 C# `Live2dChar.GetDragPart()` 返回**索引**，Lua 不做几何计算 | 前端用 `geomOf`+`hitAll` 自己算顶点几何 | ⚠️ 我们在重实现 C# 的活 |
| 2 | 可点性判据 = Unity `MeshRenderer`（`GetDragBounds` 收集它给射线） | 我们试过画布求交 / vis / opacity，全错 | ⚠️ **判据层级完全不同** |
| 3 | `IsTouchAble()` **恒 return true**，不参与筛选 | 我们不断给它加条件 | ⚠️ 游戏根本不用它筛 |
| 4 | 点击判定：位移 < 30px **且** 时长 < 0.5s | 无此判据 | ⚠️ 缺 |
| 5 | 0.1 秒延迟触发窗 | 无 | ⚠️ 缺 |
| 6 | `l2dIsPlaying` 时默认不触发（`focus==1` 同动作除外） | 只做了 `_gateBlocked`（熵源门控） | ⚠️ 语义不同 |
| 7 | `idle_on` 白名单 / `idle_off` 黑名单，**反向语义** | 有 `_reactBlocked`（游戏模式才生效） | ✅ 基本一致 |
| 8 | `_active` 是「手指按下」状态，与可点性无关 | 无对应 | — 不需要 |

## 待补取证

- `Live2dChar`（C#）里 `GetDragPart` / `GetTouchPart` 的**具体算法** ——
  在 `global-metadata.dat` 能读到签名，但函数体需要 `libil2cpp.so`（**本机没有**）。
- `GetDragBounds` 在 Lua 里**只有定义、没有调用方** ⇒ 应由 C# 侧调用。
- `live2dpainting.lua` 是立绘模式，`GetDragBounds` 有第二份实现（第 1389 行）。

