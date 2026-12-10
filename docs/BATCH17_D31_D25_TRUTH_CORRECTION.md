# 批 17 D31 / D25 真源修正：「11 步顺序」与「type14」是同一件事

> 🔴🔴 **2026-12-10 本文件有误，已被 `BATCH17_D24_CORRECTION.md` 更正**
>
> **本文的错误**：「D31 的真源分支是 DRAG_MOVE_DOWN_UP（=14）」这句话是**错的**。
>
> ```
> 实际：moveCheckStep 在 live2ddrag.lua:1194-1208
>       L1179  elseif slot1 == DRAG_WITH_PARAMETER_MOVE then   -- type13 开始
>       L1188-1222  ← moveCheckStep 在这里（type13 内）
>       L1224  elseif slot1 == DRAG_MOVE_DOWN_UP then          -- type14 开始
>       L1225-1247  ← type14 的内容（range 区间判定）
>       ⇒ moveCheckStep 属于 **type13（D24）**，不是 type14
> ```
>
> **我为什么错**：只看了「L1224 是 DRAG_MOVE_DOWN_UP」就以为 L1194 在它之后，
> 实际 elseif 链里**行号小的是前一个分支**。我把方向搞反了。
>
> **仍然正确的部分**：
> - 「11 步顺序」确实是误读（moveCheckStep 不是格数）
> - type14 全库 0 行数据、页面未实现
>
> **已更正 / 作废的部分**：
> - moveCheckStep 属于 **type13（D24）**，不属于 type14
> - ❌ **「D31 ≡ D25（都是 type14）」这个并项结论作废**
>   D31 原本是用 moveCheckStep 描述的，而 moveCheckStep 属 type13
>   => D31 实际指的是 **D24（type13）** 的逻辑，不是 D25（type14）
>   => 真正缺的是 **type13 的累积推进**，不是 type14 的任何东西


> 2026-12-10 逐字读真源后更正
> 真源：`D:\AzurLaneLuaScripts\CN\view\ship\live2ddrag.lua` + `live2d.lua`

> 🔴 **本文件正文全部基于已作废的「D31 ≡ D25」前提，仅供追溯，不要当结论**。正确版本见 `BATCH17_D24_CORRECTION.md`。

## 连环更正（三步）

```
第一步：批 17 说 D31 是「11步顺序（moveCheckStep）」
  ⇒ moveCheckStep 实际是「每 10 帧检查一次的节流计数器」，不是格数

第二步：D31 的真源分支是 DRAG_MOVE_DOWN_UP
  ⇒ live2d.lua:44  DRAG_MOVE_DOWN_UP = 14
  ⇒ 所以 D31 就是 **type14**

第三步：批 17 把 D25 列为「type14」
  ⇒ **D31 与 D25 是同一个东西**
  ⇒ 批 17 的 15 项里有两项重复
```

## 真源逐字（live2ddrag.lua:1188-1222）

```lua
-- 这是 DRAG_MOVE_DOWN_UP (=14) 分支内部
if slot4 and slot5 <= slot6 and not slot0.parameterMoveTrigger then
    slot0.parameterMoveTrigger = true
    slot0:onEventCallback(Live2DPainting.EVENT_ACTION_APPLY, nil, function() end)  -- 播放
else
    if not slot0.moveCheckStep then
        slot0.moveCheckStep = 10            -- 初始化
    end
    if slot0.parameterMoveTrigger then
        slot0.parameterMoveTrigger = false
        slot0:setParameterValue(slot0.startValue)     -- 复位
        slot0:setTargetValue(slot0.startValue)
    end
    slot0.moveCheckStep = slot0.moveCheckStep - 1     -- 每帧递减
    if slot0.moveCheckStep <= 0 then                  -- 每 10 帧
        slot0.moveCheckStep = 10
        slot0.lastParameterMove = slot0.parameterMove
        slot0:onEventCallback(Live2DPainting.EVENT_GET_PARAMETER,
            {name = slot0.actionTrigger.parameter}, function(uv0)
            uv0.parameterMove = slot0
        end)
        -- 参数变化超过阈值 ⇒ 累积推进 target
        if slot0.lastParameterMove and slot0.parameterMove
           and math.abs(slot0.parameterMove - slot0.lastParameterMove) ~= 0（无阈值） then
            slot0:setTargetValue(slot0:fixParameterTargetValue(
                slot0.parameterTargetValue + slot8 * rate))
        end
    end
end
```

## 正确的语义

```
type14 = DRAG_MOVE_DOWN_UP（按住拖动）
  · 进入时：若参数已接近目标(num, 10% 容差) ⇒ 直接播 action（同 type13 的判定）
  · 否则：
      · 每 10 帧（moveCheckStep 节流）读一次 actionTrigger.parameter 的当前值
      · 与上次值比较，差值超阈值 ⇒ 把差值累积到 parameterTargetValue
      · 参数不动 ⇒ 不推进
  · 离开时：复位到 startValue

⇒ 这是「按住拖动时参数累积推进」，用 10 帧节流避免每帧查参数
⇒ 与「11 格顺序」毫无关系
```

## 批 17 的两处描述错误

| 项 | 批 17 描述 | 真源 |
|---|---|---|
| D31 | 「11步顺序（moveCheckStep）」 | 每 10 帧检测参数变化的**节流器**，且属于 type14 |
| D25 | 「type14」 | **与 D31 是同一个东西** |

## 页面实现现状

```
grep parameterMove / moveCheckStep in gallery_src/index.html：
  只找到 parameterMoveTrigger（L13702-13708）
  且它在 **t===13** 分支里（D24，DRAG_WITH_PARAMETER_MOVE）

⇒ page 实现了 type13 的"瞬时判定"（点击那刻判 |cur-num|<=10%）
⇒ **type14 的"按住累积推进"没有实现**
⇒ D25/D31 是一个**真实缺口**，不是已实现项
```

## 这说明什么

```
docs/BATCH17_SURVEY.md 里写「15/15 全部已实现」是**错的**。
实际：type14 的按住累积推进没有实现。

⇒ 这个缺口用表面 grep 找不到（因为 type13 有相似逻辑，容易误认为
   "type14 也做了"）
⇒ 只有逐字读真源 + 对比分支常量才能发现
```

## 验证方式（如果补实现）

```
① 数据侧：找 type14 行（全库统计）
② 行为侧：按住拖动某参数 ⇒ parameterTargetValue 应累积增加
③ 阴性：按住但不动 ⇒ 不推进
④ 阴性：松开 ⇒ 复位到 startValue

现有出口：无（type14 未实现）
```

## 待办

```
[ ] 补 type14 (DRAG_MOVE_DOWN_UP) 的"按住累积推进"实现
    · 10 帧节流（moveCheckStep）
    · 参数差分累积到 parameterTargetValue
    · 离开时复位 startValue
[ ] 更正 docs/BATCH17_SURVEY.md 的「15/15 已实现」结论
[ ] 更正批 17 的 D31 描述
```