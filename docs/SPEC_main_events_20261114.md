# 真源：秘书舰「点空白播 main_*」机制（2026-11-14 查实）

> 用户指出 TD20/21 其实是「点空白处播 main_*」的机制，我此前误当成普通判定区。
> 本文件记录**从真源逐层挖到底的完整链条**，作为实现依据。

---

## 完整真源链条（4 个文件）

### ① 入口：`mainlive2dpainting.lua:214-234` OnClick
```lua
slot0.OnClick = function(slot0)
	slot1 = nil
	if slot0.live2dChar and slot0.live2dChar.state == Live2DPainting.STATE_INITED
	   and not slot0.live2dChar.ignoreReact then
		if not Input.mousePosition then return end
		if slot0.live2dChar:GetTouchPart() > 0 then
			slot4 = slot0:GetTouchEvent(slot3)                    -- 点中触区
			slot1 = slot4[math.ceil(math.random(#slot4))]         -- ★ 随机
		else
			slot4 = slot0:GetIdleEvents()                         -- ★ 点空白
			slot1 = slot4[math.floor(math.Random(0, #slot4)) + 1] -- ★ 随机
		end
	end
	if slot1 then slot0:TriggerEvent(slot1) end
end
```

### ② `mainbasepainting.lua:455-459` GetIdleEvents
```lua
slot0.GetIdleEvents = function(slot0)
	slot1 = slot0.ship:getCVIntimacy()          -- ★ 好感度（此处取值但下句未用，见注）
	return uv0.filterAssistantEvents(
	    uv0.GetShipMainEvents(slot0.ship:getSkinId(), 0), slot0.ship:getSkinId(), 0)
end
```
⚠️ 注：`slot1 = getCVIntimacy()` 赋值后**没有被后续使用**（反编译产物里是孤立赋值）。
好感度真正生效在 `ShipWordHelper.GetMainSceneWordCnt(skinId, intimacy)`（见 ④）。

### ③ `gamecfg/assistantinfo.lua:111-125` GetShipMainEvents
```lua
slot1.GetShipMainEvents = function(slot0)          -- slot0 = skinId
	if not slot0 then return {} end
	slot2 = {}
	slot3 = nil
	slot3 = (uv0.ship_skin_template[slot0].skin_type ~= ShipSkin.SKIN_TYPE_TB
	         or EducateCharWordHelper.GetMainSceneWordCnt(...))
	for slot7 = 1, slot3 do
		table.insert(slot2, "main_" .. slot7)      -- ★ main_1 .. main_N
	end
	return slot2
end
```

### ④ `view/helper/shipwordhelper.lua:313-331` GetMainSceneWordCnt（决定 N）
```lua
slot0.GetMainSceneWordCnt = function(slot0, slot1)     -- slot0=skinId, slot1=intimacy
	if not uv0[slot0] or not slot2[WORD_TYPE_MAIN] or slot2[WORD_TYPE_MAIN] == "" then
		slot2 = uv0[uv2(slot0)]                        -- 回退到本体行
	end
	slot3 = 0
	if slot2 and slot2[WORD_TYPE_MAIN] and slot2[WORD_TYPE_MAIN] ~= "" then
		slot3 = #string.split(slot2[WORD_TYPE_MAIN], "|")   -- ★ main 词条按 | 拆几段
	end
	slot4, slot5 = uv3(slot0, slot1)                        -- ★ 好感度相关的额外词条
	if slot4 then slot3 = slot3 + table.getCount(slot5) end
	return slot3
end
```

### ⑤ `gamecfg/assistantinfo.lua:411-426` filterAssistantEvents（按词条数过滤）
```lua
slot1.filterAssistantEvents = function(slot0, slot1, slot2)
	slot4 = ShipWordHelper.GetMainSceneWordCnt(slot1, slot2 or 0)
	for slot8, slot9 in ipairs(slot0) do
		if string.split(uv0.GetAssistantEvents(slot9).dialog, "_")[1] == "main" then
			if tonumber(slot12[2]) <= slot4 then           -- ★ main_N 的 N <= 词条数 才保留
				table.insert(slot3, slot9)
			end
		else
			table.insert(slot3, slot9)
		end
	end
	return slot3
end
```

---

## 我们的现状（已查实）

| 项 | 数据 |
|---|---|
| `feiteliekaer_4` model3 的 main_* 组 | **`main_1`, `main_2`, `main_3`**（存在） |
| 页面是否播它们 | ❌ **从不播**（点空白什么都不做） |
| `skin_words.m[feiteliekaer_4]` | `403143`（词表可查） |
| `ship_l2d.json` 里有无 main_* 相关行 | ❌ 无（main_* 不走 action_trigger） |

⇒ 这是**独立于 `ship_l2d` 配置的一整层机制**，我们从未实现。

---

## TD20/21 的真实身份（更正）

用户原话：「TD20/21 是之前说的初始 idle 点击空白处播放 main_* 的机制，我搞错了，TD20/21 相当于空白处」

数据侧佐证：
- `TouchDrag20/21` 的 `parameter = "empty"`、`action_trigger = ""`（global 行）
  或 `action="touch_drag20", type=1, num=1, time=0.3`（action 行）
- `type=1` 判据 `|parameterValue(0) - num(1)| < |1|*0.25` **不成立** ⇒ 真源这一行自身也不播
- ⇒ 它们**不是**「点空白」的实现载体，只是**数据上落在空白区域的残留行**

**真正的机制是 `OnClick` 的 `else` 分支（`GetIdleEvents` + 随机）**，与 `ship_l2d` 无关。

---

## 待实现（本文件作为依据）

### 最小实现（对齐真源）
在页面 `onUp`（未命中任何区）时：
1. 取该模型的 `main_*` 组清单（从 `model3.json` 的 Motions 键）
2. 过滤：`main_N` 的 `N <= GetMainSceneWordCnt(skinId, intimacy)`
3. **随机**挑一个 `play()`

### 判据（必须有区分力）
- 阳性：连续点空白 10 次，**至少出现 2 个不同的 main_* 组**（证明随机）
- 阴性：命中某个真实判定区时，**不得**触发 main_*（证明只在空白处生效）
- 边界：若模型没有 main_* 组 ⇒ 点空白无反应（不得报错）

### 待确认
- `intimacy`（好感度）在画廊里取什么值？用户要求「满好感度」⇒ 应取上限。
  但 `GetMainSceneWordCnt` 的 `uv3(skinId, intimacy)` 具体实现未读到（是闭包 upvalue），
  需要确认「满好感」对应多少条额外词条。
