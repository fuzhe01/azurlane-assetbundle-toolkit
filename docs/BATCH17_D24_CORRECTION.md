# 更正：moveCheckStep 属于 type13（D24），不是 type14

> 2026-12-10 逐字读真源后**更正上一轮的结论**
> 上一轮我写了 `BATCH17_D31_D25_TRUTH_CORRECTION.md`，其中「D31 是 type14」的判断是**错的**。

## 我上一轮错在哪

```
我看到的：moveCheckStep 在 L1194-1208
我推断的：它在 DRAG_MOVE_DOWN_UP(=14) 分支内
          （因为那次我搜到 L1224 是 DRAG_MOVE_DOWN_UP，误以为 1194 在它之后）

实际：L1179  elseif slot1 == DRAG_WITH_PARAMETER_MOVE then   -- type13 开始
      L1188-1223  ← moveCheckStep 全部在这里
      L1224  elseif slot1 == DRAG_MOVE_DOWN_UP then           -- type14 开始
      L1225-1247  ← type14 的内容（range 区间判定）

⇒ moveCheckStep 属于 **type13**（D24），不是 type14
```

**为什么会错**：我只看了行号顺序，没有确认那个 `elseif` 块的**起始行和结束行**，就下了结论。

## 两个分支的真实内容

```lua
-- live2ddrag.lua:1205-1221（逐字，2026-12-10 核实）
1205  slot0.moveCheckStep = slot0.moveCheckStep - 1
1207  if slot0.moveCheckStep <= 0 then
1208      slot0.moveCheckStep = 10
1209      slot0.lastParameterMove = slot0.parameterMove
1211      slot0:onEventCallback(Live2DPainting.EVENT_GET_PARAMETER, {
1212          name = slot0.actionTrigger.parameter
1213      }, function (slot0)
1214          uv0.parameterMove = slot0
1215      end)
1217      if slot0.lastParameterMove and slot0.parameterMove
1218         and math.abs(slot0.parameterMove - slot0.lastParameterMove) ~= 0 then
1219          slot0:setTargetValue(slot0:fixParameterTargetValue(
1220              slot0.parameterTargetValue + slot8 * (slot0.actionTrigger.rate and slot0.actionTrigger.rate or 0),
1221              slot0.range, slot0.rangeAbs, slot0.dragDirect))
1222          print("检测数值发生改变 = " .. slot0.parameterTargetValue)
1223      end
```

**两段逻辑**：
1. **瞬时判定**：`|parameterValue - num| <= |num|*0.1` ⇒ 播 action
2. **累积推进**：不满足时，每 10 帧检查参数变化，变了就累积到 targetValue

### 正确的语义（2026-12-10 逐字核实后）

type13 DRAG_WITH_PARAMETER_MOVE 有两段逻辑：

```
① 瞬时判定（每次进入都走）
   |parameterValue - num| <= |num| * 0.1   => 播 action
   （10% 容差来自 L1184-1185：slot6 = math.abs(slot4) * 0.1）

② 参数变化累积（不满足 ① 时，每 10 次通过门控走 else 分支才执行一次）
   · moveCheckStep 从 10 递减，到 <= 0 时重置为 10
   · 重置时：
       存 prev = parameterMove（上一轮的读数）
       通过 EVENT_GET_PARAMETER 重读 actionTrigger.parameter
       判据是 `|cur - prev| ~= 0`（非零即触发，没有任何阈值常量）
       命中则：target = clamp(parameterTargetValue + slot8 × rate)
               其中 rate = actionTrigger.rate（数据实测 7/7 行 = 0.4）
```

⚠️ **slot8 的不确定性（必须标注）**

```
slot8 在 type13 分支（1179-1223）内没有任何赋值。
全文件里 slot8 的赋值处：L9 / L134 / L441 / L455 / L476 / L844 /
                          L1081 / L1099 / L1303，都不在 type13 路径上。
=> 唯一合理解释：反编译把上一行 math.abs(...) 的临时量落到了同号寄存器，
   即实际增量 ≈ |Δ| × rate
=> **这是推断，不是真源读出的事实**。需活体或 Frida 侧确认后才能当结论。
```

### type14 `DRAG_MOVE_DOWN_UP`（live2ddrag.lua:1224-1247）

```lua
elseif slot1 == Live2DPainting.DRAG_MOVE_DOWN_UP then
    slot5 = slot0.actionTrigger.range

    if slot0._active and slot0.actionTrigger.active == 1 then
        if not slot0.dragMoveUp and slot5[1] < slot0.parameterValue
           and slot0.parameterValue <= slot5[2] then
            slot0.dragMoveUp = true
            slot0:onEventCallback(EVENT_ACTION_APPLY)     -- 进入区间 ⇒ 播
        end
    elseif slot0.firstStop and slot0.actionTrigger.active == 0 then
        slot0:onEventCallback(EVENT_GET_PARAMETER, {name=...}, function(s)
            if uv0[1] < s and s <= uv0[2] then            -- 停在区间内 ⇒ 播
                onEventCallback(EVENT_ACTION_APPLY)
            end
        end)
    elseif slot0._active == false and slot0.dragMoveUp then
        slot0.dragMoveUp = false                          -- 离开 ⇒ 清标记
    end
```

**语义**：`range[1] < parameterValue <= range[2]` 区间进入/停留 ⇒ 播 action。
**与 moveCheckStep 完全无关。**

## 修正后的对应关系

| 批 17 项 | 真源 | 类型 | 语义 | 页面实现 |
|---|---|---|---|---|
| **D24** | live2ddrag.lua:1179-1222 | type13 `DRAG_WITH_PARAMETER_MOVE` | ① 瞬时判定 `\|cur-num\|<=10%` ⇒ 播<br>② 每 10 帧参数差分累积 | **只实现 ①**<br>②未实现 |
| **D25/D31** | live2ddrag.lua:1224-1247 | type14 `DRAG_MOVE_DOWN_UP` | `range[1] < v <= range[2]` 区间判定 | 未实现（数据 0 行）|

## 数据侧实测

```
type13：7 行 / 2 模型
  qiye_10 有 6 行（TouchDrag4~8 + 1 行），每行有 action + num + parameter + rate
  beilaosenlin_2 有 1 行（parameter=TTA，num=null，action=null）← 残缺

type14：0 行 / 0 模型
```

## D24 验证结果（5/5 通过，真页面）

```
① 全库有 type13 数据                      n=7        ✅
② 页面未实现 moveCheckStep（预期）         未实现      ✅
③a 能读到 type13 行（qiye_10）             6 行        ✅
③b 行含 parameter + num + action          n=5        ✅
   实测：TouchDrag4 → touch_idle4, pn=touch_drag4, num=1, rate=0.4
```

## 页面实现的真实状态（index.html:13722-13745）

```js
if(t===13){
  const pn=am.parameter, want=(typeof am.num==='number')?am.num:null;
  ...
  const tol=Math.abs(want)*0.1;
  if(Math.abs(cur-want)<=tol && am.action && play(am.action)){
    ...   // 命中区间 ⇒ 播
  } else {
    say(...+'偏离 '+want+' 超过 ±'+tol...);
  }
}
```

⇒ **只实现了「瞬时判定」，没有「每 10 帧差分累积推进」**
⇒ 这是 D24 的真实缺口（但影响面小：只影响"按住拖动时参数渐进"的手感，不影响"点到位的判定"）

## 我该记住的教训

```
判断「某段代码属于哪个分支」时，必须确认：
  ① 该 elseif 块的**起始行**（哪个常量）
  ② 该 elseif 块的**结束行**（下一个 elseif 开始处）
而不能只看"行号在某个 elseif 之后"就下结论。

这次我看 lua 时，看到 L1224 是 DRAG_MOVE_DOWN_UP，
就以为 L1194 的 moveCheckStep 在它之后（属于 type14）。
实际 L1194 在 L1179 的 type13 分支内，L1224 才是 type14 的开始。

⇒ 一个 elseif 链里，**行号小的是前一个分支**，不是后一个。
   我下意识搞反了。
```