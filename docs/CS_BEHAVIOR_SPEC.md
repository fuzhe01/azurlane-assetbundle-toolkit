# C# 层行为规格（从 il2cpp 反汇编提取）

> 来源：`files/il2cpp/libil2cpp.so`（**x86_64**，模拟器版）+ `.diag/il2cpp/dump/script.json`（RVA 表）
> 工具：`scripts/diag/disasm_il2cpp.py`（capstone，自动识别 e_machine）
> 建立：2026-12-12（V17-b P0-b）
>
> ✅ **已被用户目视验证的结论**：符纸 6/7/8 递进 + 第三张快速点击重播
> （GetDragPart 的 raycast→IndexOf 语义据此确认，见 §二）
>
> ⚠️ 这是**依据 B**（真源），权威度高于一致性自检（C），低于游戏实测（A）。
> 每条都带 RVA，可复现：`py -3 scripts/diag/disasm_il2cpp.py <RVA> --limit N`

---

## 一、`CubismParameterBlendMode` 的精确语义（**最重要**）

枚举定义（`dump.cs` TypeDefIndex 13983）：
```
Override = 0, Additive = 1, Multiply = 2
```

实现位置：`CubismParameter.SetParameterValue` 尾部内联，
RVA `0x59DDEBB`（`SetParameterValue` 的 `jmp 0x59ddeeb` 目标）。

### 三分支（`0x59DDF42-0x59DDFB2`）
```asm
0x59DDF42: cmp ebp, 2          ; blendMode
0x59DDF45: je  0x59DDF65       ; == Multiply
0x59DDF47: cmp ebp, 1
0x59DDF4A: jne 0x59DDF7E       ; != Additive ⇒ 走 Override（内联）
```

### 公式（从汇编逐条读出，非推测）

| blendMode | 公式 | 汇编证据 |
|---|---|---|
| **Override (0)** | `new = value*weight + current*(1-weight)` | `0x59DDF83-0x59DDFA7`：`1.0 - weight` → `* current` → `value*weight` → 相加 |
| **Additive (1)** | `new = value*weight + current` | `0x59DDE3C-0x59DDE4D`：`value*weight` → `+ current` |
| **Multiply (2)** | `new = ((value - 1) * weight + 1) * current` | `CubismParameterExtensionMethods$$MultiplyValueBy` @**0x59DDE5D**，算式在 **0x59DDEBA–0x59DDEE5**：`+(-1.0)` → `*weight` → `+1.0` → `*current` |

常量实测（`read_range` 读出）：
```
0x12DCDDC = -1.0   （Multiply 的 C1）
0x12DCC98 = +1.0   （Multiply 的 C2 与 Override 的 1.0）
```

### 与页面的对照（**已核，结论：等价**）
`LateUpdate` 每帧驱动的调用是：
```asm
0x3B83B8B: call 0x59DDEBB      ; SetParameterValue
   rdi = param, xmm0 = value, xmm1 = weight, edx = 0(Override)
0x3B83B81: movss xmm1, [rip-0x28a6ef1]
```
该常量实测 = **`1.0f`**（地址 `0x12DCC98`）。
⇒ `Override` 且 `weight==1` ⇒ `new = value*1 + current*0 = value` = **纯硬覆盖**。
⇒ **我们页面「直接写 core」与游戏每帧驱动等价，无需改。**

⚠️ `weight != 1` 只出现在**平滑过渡**场景（`AddParameterValue` 的调用方传
`startValue` 或平滑进度）。若页面在某处做了硬覆盖而真源是插值，会出现「参数突变」——
**待查**：真源 Lua 侧 `setParameterValue(p, mode)` 调用点里，`weight` 从哪来。
（`live2ddrag.lua:957` 的 `setParameterValue = function(slot0, slot1, slot2)` 只有 2 参，
说明 Lua 层不传 weight ⇒ 走默认，很可能是 1.0。）

---

## 二、`Live2dChar.GetDragPart()`（RVA `0x3B83482`）

### 逻辑（逐条读出）
```
① [this+0x88] = tgtCamera；为 null ⇒ **抛 NullReferenceException**（`0x3B834E4 je 0x3B83647` → `call 0x358a641` noreturn 桩）；raycaster 为 null（`0x3B83520`）走同一桩
② `0x3B834FA call 0x6914D2F` = **Camera.ScreenPointToRay**（不是 Raycast）；
   真 Raycast 在 **`0x3B8354D call 0x59DFC6E`**（`CubismRaycaster.Raycast`）
③ 命中数 eax <= 0 ⇒ 提前返回 0（`0x3B83558 jle 0x3B83635` → `mov eax,r13d`，r13d 于 `0x3B834EA xor r13d,r13d` 初值 0）；**此外**命中数 > 0 但所有命中名字都不在 `DragParts[]` 时也返回 0（`FindIndex` 返回 -1 ⇒ `lea ecx,[rax+1]` = 0 ⇒ `cmovns` 不生效 ⇒ r13d 仍 0）⇒ **返回值 = max(0, max(idx+1))**，返回 0 有两条路径，不止一条。
④ 循环每个命中 i：
     [this+0xD0] = hitResults 数组
     [hitResults[i]] → 取 drawable 名字（string）
     [this+0xB8] = DragParts 数组
     **`System.Array$$FindIndex<object>(DragParts, x => x == drawableName)`** （`0x3B83612 call 0x4361401`；predicate 由 `0x3B835FD call 0x498cfc1` 构造并捕获名字）→ idx
     记录 max(idx + 1)
⑤ 返回 max
```

### 关键结论
- **用射线检测（`CubismRaycaster.Raycast` @0x3B8354D），不是按几何位置查表**
- 返回的是「命中的 drawable 名字在 `DragParts[]` 里的序号 + 1」
- ⇒ **游戏侧拿到的是「当前可见的那一张」**，这解释了符纸 6/7/8 递进出现的重播行为

### 与页面对照
页面 `__L2_LOCALHITALL` 按几何扫描返回区名。对符纸三张（共用位置、逐层移入）
实测结果一致（贴第三张后命中 `TouchDrag8`），**故此处无需改**。
⚠️ 但 `GetDragPart` 的「取 max(index+1)」语义我们**没有**——若一个位置同时命中多个
drawable（几何重叠），游戏取序号最大的，我们取第一个。这是潜在差异，待查影响面。

---

## 三、`Live2dChar.GetTouchPart()`（RVA `0x3B83290`）

结构与 `GetDragPart` **几乎完全相同**，差别只在查的表：
- `GetDragPart` 查 `[this+0xB8]` = `DragParts`
- `GetTouchPart` 查 `[this+0xD8]` = `touchParts`

⇒ 同样的「raycast → IndexOf → max(idx+1)」语义。

---

## 四、参数叠加三件套：`_CustomParameterDic` 机制

### 共享的数据结构
```csharp
private class Live2dChar.CustomsParameterData {   // dump.cs TypeDefIndex 735
    public float value;                            // 0x10
    public CubismParameterBlendMode blendMode;     // 0x14
    public CustomsParameterData(float value, CubismParameterBlendMode blendMode) { }  // RVA 0x3B840AE
}
// this->_CustomParameterDic : Dictionary<CubismParameter, CustomsParameterData>  ← 字段偏移 0xB0
```
与 `AddParameterValue` 汇编完全对应：`[rdx+0x14]` 取 blendMode、`[rdx+0x10]` 取 value。

### 三个方法都走同一张字典
| 方法 | RVA | 关键指令 |
|---|---|---|
| `AddParameterValue` | `0x3B83F87` | `0x3B83FE9 mov rdi,[rbp+0xB0]` → `0x3B84006 call 0x52CB18E`（`Dictionary.TryGetValue`） |
| `removeParameterValue` | `0x3B840D8` | `0x3B8413E mov rdi,[r14+0xB0]` → `0x3B84157 call 0x52CB18E` → 命中则 `0x3B84180 jmp 0x52CC47C`（`Dictionary.Remove`） |
| `ChangeParameterData` | `0x3B84192` | `0x3B841CA mov rdi,[rbx+0xB0]` → `0x3B841E3 call 0x52CB18E` |

⇒ **同一个参数可以带一条「自定义叠加数据」（值 + 混合模式）**，
   由 `Add`/`Remove`/`Change` 三个操作维护。`Dictionary` 为 null 时全部提前返回。

### 与我们页面的对照
我们的 `paramExec.put(p, v, prio)` 只有「值 + 优先级」两元，
**没有 blendMode 维度** ⇒ 对应真源的 `SetParameterValue`（硬覆盖路径），
**未实现 `_CustomParameterDic` 这层自定义叠加**。

### 真源 Lua 侧的调用链（已逐字核实）
```lua
-- live2ddrag.lua:22   每个拖动行的 mode 归一化为 1 或 2（0 → 1）
slot0.mode = slot1.mode and slot1.mode ~= 0 and slot1.mode or 1

-- live2ddrag.lua:675-684  拖动行的 add/remove 事件
slot0:onEventCallback(Live2DPainting.EVENT_ADD_PARAMETER_COM,
    { com = slot0._parameterCom, start = slot0.startValue, mode = slot0.mode })
slot0:onEventCallback(Live2DPainting.EVENT_REMOVE_PARAMETER_COM,
    { com = slot0._parameterCom, mode = slot0.mode })

-- live2d.lua:325-328  事件处理方
elseif slot1 == Live2D.EVENT_ADD_PARAMETER_COM then
    slot0.liveCom:AddParameterValue(slot2.com, slot2.start, uv2[slot2.mode])
elseif slot1 == Live2D.EVENT_REMOVE_PARAMETER_COM then
    slot0.liveCom:removeParameterValue(slot2.com)

-- live2d.lua:85-89  uv2 = blendMode 映射表（**Lua 表 1-based**）
slot9 = { CubismParameterBlendMode.Override, CubismParameterBlendMode.Additive, CubismParameterBlendMode.Multiply }
```

⇒ **Lua mode → blendMode 的实际取值**：
| Lua `mode` | `uv2[mode]` | blendMode | 语义 |
|---|---|---|---|
| `1` | `uv2[1]` | **Override** | `v*w + cur*(1-w)` |
| `2` | `uv2[2]` | **Additive** | `v*w + cur` |
| `3` | `uv2[3]` | Multiply | **永不使用**（mode 归一化后只有 1/2） |

⚠️ **命名陷阱**：`live2ddrag.lua` 里有两个都叫 `mode` 的东西，**不是同一个**：
| 位置 | 含义 | 我们页面对应 |
|---|---|---|
| `slot0.mode`（`:22`） | **blendMode 来源**（Override/Additive） | ❌ 未实现 |
| `listener_data.change[i].mode` | 相对/绝对（`setTargetValue` 的 `uv0`/`uv1`） | ✅ 已实现（`state_modes` → `_mode===1` 跳过） |

我们的 `state_modes`（`build_ship_l2d_map.py:386`）取的是**后者**（相对/绝对），
用法正确；但**前者（blendMode）整层缺失**。

⇒ 影响面：每个可拖区初始化时游戏都会 `AddParameterValue(param, startValue, Override)`，
   我们没有这一层 ⇒ 「同一参数多来源叠加」（如 relation 与 state 同时写一个参数）时行为可能与游戏不同。
   **待查**：真源里 `AddParameterValue` 与 `SetParameterValue` 的分工（哪些走 Add、哪些走 Set）。

---

## 四之二、参数量程（`SetParaRange`）—— 🔴 **发现缺口**

### C# 侧（RVA `0x3B83658`，极简）
```asm
0x3B83682: mov rdi, [rbx + 0xE0]     ; this->paraRanges (Dictionary<string, float[]>)
0x3B83689: test rdi, rdi
0x3B8368C: je  0x3B836A8            ; 为 null ⇒ 抛异常（noreturn 桩）
0x3B836A3: jmp 0x52CAF86            ; Dictionary<string,float[]>.Add/Set(name, range)
```
⇒ **`paraRanges[参数名] = [min, max]`**（字段偏移 `0xE0`）。

### 真源 Lua 侧（`live2dpainting.lua:169-175` / `live2d.lua:157-162`）
```lua
slot0.liveCom:SetParaRange(slot6, slot7)
```
其前置条件（`:170`）：
```lua
if slot0.live2dData:GetShipSkinConfig().l2d_para_range ~= nil
   and type(slot2) == "table" then
```
⇒ **量程来自皮肤配置的 `l2d_para_range`，且必须是 table 形态**。

### 我们的数据现状（2026-12-12 精确分类）
| 来源 | 形态分布 | **有效量程（字典）** |
|---|---|---|
| `inputs/azdata/ship_skin_template.json` | 空串 2791 + **非空字符串 95** + list 1 | **0** |
| `inputs/azdata/azdata_ship_skin_template.json` | 空串 2769 + **字典 94** | **94** |
| `inputs/azdata/ship_l2d.json`（3900 行交互区表） | 无此字段 | 0 |
| **我们的导出产物**（`index.json` / `ship_l2d_map.json`） | **完全没有** | **0** |

⚠️ **先前一处口径错误已更正**：「96 行有该字段」被当成了「96 行有效量程」——
   实际上绝大多数是**空串 `''`**，而 `ship_skin_template.json` 的 95 个非空字符串
   （如 `"ParamEyeBallY"`）是**另一种语义**（不是 `{参数名: [min,max]}`），
   真源 `type(x)=="table"` 会把它们**全部跳过**。
⇒ **唯一有效的量程来源 = `azdata_ship_skin_template.json` 的 94 个字典**。

### 影响面（实测）
- 94 行有效量程，其中 **88 个 prefab 是有 Live2D 的皮肤**（63 个在 `ship_l2d_map.json` 里）
- 受限参数 **15 个**（去重）：
  `ParamAngleX/Y/Z`、`ParamAngleYB`、`ParamAngleZ2`、`ParamBodyAngleX/Y`、
  `ParamEyeBallX/Y`、`ParamNeckZ`、`ParamNeckZ2`、`ShentiX/Y`、`ZhunxingX/Y`
- 样本：`hailunna_4` → `{ParamAngleX:[-15,15], ParamAngleY:[-15,15],
  ParamBodyAngleX:[-8,8], ParamBodyAngleY:[-8,8], ParamEyeBallX:[-0.4,0.2], ParamEyeBallY:[-0.4,0.4]}`
⇒ 全是**姿态/视线/身体角度**类参数 —— 即游戏里「角色朝向被限制在一定角度内」的机制。
⇒ **我们的实现没有这层钳制 ⇒ 这些皮肤的身体/视线角度可以超出游戏限制。**

### 消费链（已从 C# 侧确认，只有一个消费者）
```
皮肤配置 l2d_para_range (字典)
  → live2dpainting.lua:170-173  SetParaRange(name, range)   ← type=="table" 门控
  → C# this->paraRanges[name] = [min,max]                  ← 字段 0xE0
  → FixedReactRange (RVA 0x3B83D97)                        ← **唯一消费者**
      react 激活 ⇒ 参数钳进 [min,max]
```
⚠️ Lua 侧 `live2d.lua:559` / `live2dpainting.lua:590` 只是 `slot0.paraRanges = slot0.liveCom.paraRanges`
（**只赋值不读**）⇒ 量程的钳制**完全在 C# 侧**。
⇒ **缺口是两段**：① 数据（94 条量程没导出）② 钳制（react 时不钳）。
   而 react 本身还缺第三段门控（`reactMotions`，见 §四之四）⇒ **三段同源**。

---

## 四之三、`FixedReactRange`（RVA `0x3B83D97`）—— 🔴 **发现缺口**

### 逻辑（逐条读出）
```
0x3B83E0C: mov rbx, [r15+0xE0]        ; paraRanges
0x3B83E18: call 0x6981EDD              ; 取参数名（string）
0x3B83E33: call 0x52CCAFB              ; paraRanges.TryGetValue(name, out range)
0x3B83E3A: je  skip                    ; 没查到 ⇒ 跳过
0x3B83E4A: cmp dword [rax+0x18], 2     ; range.Length == 2 ?
0x3B83E4E: jne skip
0x3B83E50: cmp byte [r15+0x48], 0      ; this->react 激活？
0x3B83E55: je   skip
0x3B83E57: movss xmm1, [r12+0x2C]      ; 参数当前值 cur
0x3B83E62: movss xmm2, [rax+0x20]      ; range[0] = min
0x3B83E67: movss xmm0, [rax+0x24]      ; range[1] = max
0x3B83E6C: ucomiss xmm2, xmm1           ; min vs cur
0x3B83E6F: setbe al                     ; al = (min <= cur)
0x3B83E72: minss  xmm0, xmm1           ; xmm0 = min(max, cur)
```

⇒ **语义：react 激活时，把参数值硬钳进 `[min, max]`**
- `cur < min` ⇒ 取 `min`
- 否则 ⇒ 取 `min(max, cur)`

### 与页面的对照
- 我们**有** react 驱动（`index.html:9336` 每帧 `reactPos.x * reactX`）✅
- 我们**有**拖动路径的量程钳制（`fixParameterTargetValue` / `_relFix`，`:5596`）✅
- 但 **react 路径的量程钳制缺失** ⇒ 参数在 react 时可以跑出 `[min,max]`

⚠️ 影响面取决于量程数据是否补齐（见 §四之二：`l2d_para_range` 整条导出链缺失）
⇒ **两处缺口同源**：先补数据，再补钳制。

---

## 四之四、react 的开关链（`SetAction` / `SetReactMotions`）

### C# 侧
```asm
; SetReactMotions(RVA 0x3B82F01)
  this->reactMotions = Dictionary<int, bool>   ← 字段 0x40

; SetAction(RVA 0x3B83014)
0x3B83050: mov rdi, [rbx + 0x40]        ; reactMotions
0x3B83057: je  skip                     ; 字典为 null ⇒ 不改 react
0x3B83065: call 0x521709C               ; reactMotions.TryGetValue(action)
0x3B8306A: mov byte [rbx + 0x48], al    ; this->react = 该 action 是否在列表里
```
⇒ `react`（字段 `0x48`）**由「当前播放的动作是否在 reactMotions 里」决定**，
     而 `FixedReactRange` 正是读 `[this+0x48]` 来决定要不要钳量程。

### 真源 Lua 侧
```lua
live2d.lua:664          slot0.liveCom:SetReactMotions(uv0.idleActions)
live2d.lua:226          slot0.liveCom:SetAction(slot3)
live2dpainting.lua:250  slot0.liveCom:SetAction(slot3)
live2d.lua:952  changeActionIdle:
    slot1 = uv0.idleActions[math.ceil(math.random(#uv0.idleActions))]
```
⇒ `idleActions` = **切换待机时用的动作 id 列表**（`changeActionIdle` 从中随机挑一个）。
   ⚠️ **不是**「哪些动作会触发 react」——`react` 的真正判据见下。

### 🔴 2026-12-13 更正：`react` 的真实判据（`live2d.lua:434-466`）
```lua
for slot9 = 1, #slot0.drags do
    slot0.drags[slot9]:stepParameter(slot5)
    slot11 = slot0.drags[slot9]:getActive()
    if (getParameToTargetFlag() or slot11) and getIgnoreReact() then
        slot2 = true          -- 有交互 且 该行 ignore_react==1 ⇒ 暂停跟随
    elseif getReactCondition() then
        slot2 = true          -- 或 reactConditionFlag 为真 ⇒ 暂停跟随
    end
end
if slot2 ~= slot0.ignoreReact then slot0:setReactPos(slot2) end
```
⇒ **`react` 控制的是「鼠标跟随时机」，判据是「有没有拖动交互」+ `react_condition` 配置，
   **与 idle 是否在播放无关**。

`reactConditionFlag`（`live2ddrag.lua:1392-1398`）：
```lua
idle_on  非空 ⇒ reactConditionFlag = not contains(idle_on, l2dIdleIndex)
idle_off 非空 ⇒ reactConditionFlag = contains(idle_off, l2dIdleIndex)
```

### 数据实测（权威源 `inputs/azdata/ship_l2d.json`，3900 行）
```
ignore_react 全库：0 → 162 行；1 → 3738 行
react_pos_x/y 行（119）：ignore_react **全部 = 0** ⇒ 不因拖动暂停
react_condition（57 行 / 56 皮肤）：这 57 行 ignore_react **全部 = 1**，
                                  且**没有一行**同时有 react_pos
idle_on 取值：[0] 52 行 / [0,1] 1 / [0,17] 1 / [0,1,2,3] 1
```
⇒ `idle_on=[0]` + `l2dIdleIndex=0`（默认态）⇒ `flag = not contains([0],0) = false`
   ⇒ **不暂停**。只有切到非 0 待机变体时才暂停。

⚠️ **我们页面没有 `reactMotions` 这层**，但**在当前数据下它不会产生任何效果**：
   ① `react_pos` 行 `ignore_react` 全 0 ⇒ 第一条分支恒 false
   ② `react_condition` 那 57 行与 `react_pos` 行**完全不相交**
   ⇒ 详见 TROUBLESHOOTING §664。

⇒ 原写的「react 链三个缺口（数据/门控/钳制）」中，**门控这一项在当前数据下是空改动**；
   真正有影响的是 `react_condition`（56 皮肤，仅 `idleIndex != 0` 时）。

---

## 五、`Live2dChar` 字段表（`dump.cs:58574-58605`，关键项）

| 偏移 | 字段 | 含义 |
|---|---|---|
| `0x0` | `static DragCheckRate` | **拖动检测率（全局常量）** |
| `0x30/0x34` | `DragRateX / DragRateY` | 拖动灵敏度 |
| `0x38` | `ResponseClick` | 是否响应点击 |
| `0x40` | `reactMotions` | `Dictionary<int,bool>`：**哪些动作会触发 react** |
| `0x48` | `react` | react 是否激活（`SetAction` 查 `reactMotions` 得出） |
| `0x4C` | `reactPos` | 响应位置 |
| `0x58` | `DampingTime` | 阻尼时间 |
| `0x88` | `tgtCamera` | raycast 用的相机 |
| `0x98` | `raycaster` | CubismRaycaster |
| `0xB0` | `_CustomParameterDic` | 参数叠加记账（`OnDestroy` 会 Clear） |
| `0xB8` | `DragParts` | 拖动区名数组（`SetDragParts` 写） |
| `0xC0` | `FinishAction` | 动作结束委托（`OnFinishAnim` 转发到 `[+0xC0]+0x18`） |
| `0xC8` | `EventAction` | 动作事件委托（`OnAnimEvent` 转发到 `[+0xC8]+0x18`） |
| `0xD0` | `hitResults` | raycast 结果缓冲 |
| `0xD8` | `touchParts` | 点击区名数组（`SetTouchParts` 写） |
| `0xE0` | `paraRanges` | `Dictionary<string, float[]>` 参数量程 |
| `0xE8` | `phyCtrl` | 物理控制（`Start` 用它做 enable(false)→(true) 重置） |
| `0xF0` | `inDrag` | 拖动中标志 |
| `0x100` | `mouseInputDown` | 鼠标按下动作（`SetMouseInputActions` 写） |
| `0x108` | `mouseInputUp` | 鼠标抬起动作（同上） |
| `0xA0` | `screenPos` | `SetCenterPart` 算出的屏幕坐标（Lua 无消费者） |

> 2026-12-13 审核补证：`0xC0`/`0xC8`/`0xE8`/`0x100`/`0x108` 此前在字段表**完全缺失**，
> 现按 `dump.cs:58595-58603` + 本轮反汇编补入。

---

## 六、每帧驱动（`Update` / `LateUpdate`）

### `Update()`（RVA `0x3B836AD`）—— **输入事件转发层，无业务逻辑**
```asm
0x3B836D8: call 0x69FCADA      ; Input.GetMouseButtonDown(0)?
0x3B836DF: je 0x3B8370B
  按下：记录 startPos = mousePosition
       [rbx+0xF0] = 0          ; inDrag = false
       [rbx+0x38] = 1          ; ResponseClick = true
       rax = [rbx+0x100]       ; mouseInputDown 委托
       → call [rax+0x18]       ; 调用委托（进 Lua 的 onPointDown）

0x3B8370F: call 0x69FCB01      ; Input.GetMouseButtonUp(0)?
  抬起：[rbx+0xF0] = 0         ; inDrag = false
       rax = [rbx+0x108]       ; mouseInputUp 委托
       → 调用委托（进 Lua 的 onPointUp）
```
⇒ `Update` 只做「检测鼠标 → 调委托」，**业务全在 Lua 层**。
⇒ 我们页面把输入处理放在 `onDown`/`onUp` 里，**结构等价**。

### `LateUpdate()`（RVA `0x3B83A81`）—— **每帧驱动 react / 叠加**
```
0x3B83B0F: cmp byte ptr [r15+0x110], 0    ; ignoreReact
0x3B83B17: je  0x3B83BB5                  ; ==0 → 正常 react（_destinations 逐项写）
                                          ; !=0 → 0x3B83B1D（_CustomParameterDic 路径）

正常路径（0x3B83BB5）：
  rax = [r15+0x70]      ; _destinations 数组
  循环 i：
    param = _destinations[i]
    SetParameterValue(param, value, Override, weight=1.0)
```

⇒ **`ignoreReact` 决定走哪条路**：
- `0` ⇒ 标准 CubismLook 驱动（`Sources` → `Destinations`）
- `非 0` ⇒ 自定义叠加（`_CustomParameterDic`，对应 `AddParameterValue` 的记账）

---

## 七、常量表（从 `.cctor` 与内联字面量读出）

| 常量 | 值 | 地址/RVA | 含义 |
|---|---|---|---|
| `DragCheckRate` | **`1.0f`** | `.cctor` 指令 `0x3B84438`（`mov dword [rax],imm32`），**立即数在 `0x3B8443A`**（读 4 字节 `0000803f`；直读 0x3B84438 得 `0x000000C7`（是 opcode+ModRM+imm 高 2 字节，不是数据）） | 拖动检测率（static） |
| LateUpdate 的 Override weight | **`1.0f`** | `0x12DCC98` | 每帧驱动 = 纯覆盖 |
| Multiply 的 C1 | **`-1.0f`** | `0x12DCDDC` | `((v-1)*w+1)*cur` |
| Multiply 的 C2 / Override 的 1.0 | **`1.0f`** | `0x12DCC98` | 同上 |

---

## 八、P0-b 进度

### 已读出（24/35 方法，2026-12-13 补 8 个；余 11 个中 8 个无业务价值、3 个已在别处覆盖）
| 方法 | RVA | 产出 |
|---|---|---|
| `SetParameterValue` | `0x3B83A6D` | 三 blendMode 公式（§一） |
| `GetDragPart` | `0x3B83482` | raycast→FindIndex→max(idx+1)（§二） |
| `GetTouchPart` | `0x3B83290` | 同上，查 `touchParts`（§三） |
| `AddParameterValue` | `0x3B83F87` | `_CustomParameterDic` 机制（§四） |
| `removeParameterValue` | `0x3B840D8` | 同上，TryGetValue→Remove |
| `ChangeParameterData` | `0x3B84192` | 同上 |
| `SetParaRange` | `0x3B83658` | `paraRanges[name]=range`；🔴 数据链缺失（§四之二） |
| `FixedReactRange` | `0x3B83D97` | react 激活 ⇒ 钳进 `[min,max]`；🔴 我们缺（§四之三） |
| `SetAction` | `0x3B83014` | `react = reactMotions[action]`（§四之四） |
| `Update` | `0x3B836AD` | 纯输入转发（§六） |
| `LateUpdate` | `0x3B83A81` | 每帧驱动，weight=1.0 Override（§六） |
| `IgonreReactPos` | `0x3B83EF1` | 单指令：`[this+0x110] = sil`（`ignoreReact` 的 setter） |
| `GetDrawablePart` | `0x3B83A08` | `GetDrawableIndex(name)` → Transform |
| `.cctor` | `0x3B8440A` | `DragCheckRate = 1.0f`（§七） |

### 🔴 本轮挖出的 react 链缺口（**已实测量化**）

#### 缺口 ①：参数量程数据链缺失（§四之二）
`l2d_para_range` 的**有效量程只在** `azdata_ship_skin_template.json` 的 94 个字典里
（另一份 `ship_skin_template.json` 是字符串形态，真源 `type()=="table"` 会全跳过）。
我们导出产物里 **0 条**。

#### 缺口 ②：reactMotions 门控缺失（§四之四）
无「哪些动作触发 react」这层（真源 `react = reactMotions[action]`）。

#### 缺口 ③：react 路径量程钳制缺失（§四之三）
`FixedReactRange` 在 react 激活时把参数硬钳进 `[min,max]`，我们无此钳制。

#### 🔴🔴 实测证据（`scripts/diag/probe_para_range_effect.py`，真读 core 值）
派发真实 `pointermove` 触发 react 后，参数**大幅越界**：
```
bulaimodun_5: ParamAngleX    24.03  vs 量程 [-20, 20]   ⚠️ 越界
              ParamAngleY    24.00  vs 量程 [-15, 15]   ⚠️ 越界
              ParamBodyAngleX 8.01  vs 量程 [-8, 8]     ⚠️ 越界
              ParamEyeBallX   0.80  vs 量程 [-0.1, 0.1]  ⚠️ 越界（8 倍）
bunao_3      : ParamAngleX    24.03  vs 量程 [-15, 15]   ⚠️ 越界
              ParamEyeBallX   0.80  vs 量程 [-0.1, 0.1]  ⚠️ 越界
合计越界参数数: 22（4 个模型抽样）
```
⚠️ **归因（2026-12-12 审核更正：原判「越界来自 react」是错的）**：
越界值来自 **look（鼠标跟随）通道**，不是 react_pos：
```
index.html:9550-9588  look ticker：v = eyeT.x(或 -eyeT.y) * factor
                     factor = 30（头）/ 10（身）/ 1（眼）
                     默认量程 rg = [-f, f]（即 ±30/±10/±1），**不是**游戏量程 ±15
实测：eyeT.x = 0.8009 ⇒ ParamAngleX = 0.8009×30 = 24.03 ✓
     ⇒ ParamBodyAngleX = 0.8009×10 = 8.01 ✓、ParamEyeBallX = 0.8009×1 = 0.80 ✓
反证：bulaimodun_5 / bunao_3 的 **react_pos 行数 = 0** ⇒ 其越界不可能来自 react_pos
```
⇒ **两条通道都会越界**：

| 通道 | 实现位置 | 现状 |
|---|---|---|
| **look（鼠标跟随）** | `index.html:9550-9588`（ticker）+ `:9589` 第二写入点 | 用 `[-f, f]` 默认量程，**不是**游戏 `l2d_para_range` |
| **react_pos（点击反应）** | `index.html:7265` 闭包变量 + `fireReactPos/stepReactPos`（`l2d_clickresp.js:91/115`） | `dur = smooth`（**100ms**，不是 180ms）；只对**有 react_pos 的行**生效（如 `anninvwang_2` 4 行） |

⚠️ **探针要点（保留）**：不派发 `pointermove` 时采样恒为 0 ⇒ 必须派发事件才测得出
（第一版探针因此得到「全 0」的假结论）。
⚠️ **但不是「没有动作曲线」**：`Output/Live2D/bulaimodun_5/motion/main_2.motion3.json`
**有** `ParamAngleX` 曲线（`Segments` 扁平数组里值到 **24.0 / 30.0**，与实测 24.0282 吻合）
⇒ 静置采样只是**没撞上曲线的时间窗**，不是「参数无曲线」。

#### 🔴 更深一层：真源有两套钳制，我们只有一套且量程来源不同
```
真源 ①  live2ddrag.lua:907-925  fixParameterTargetValue(v, row.range, row.rangeAbs, dragDirect)
          ⇒ 按**该行的 range** 钳（每行自己的量程）
真源 ②  C# FixedReactRange @0x3B83D97  按**paraRanges** 钳（皮肤级 l2d_para_range）
          ⇒ 两套并存
我们    look 通道用 `[-f, f]`（`:9567` 默认值），既不是 ① 的行 range 也不是 ② 的 paraRanges
```
⇒ **修法顺序（更正）**：
1. **补 94 条量程数据**（`build_para_range.py` 已写好，待 --apply）；
2. **同时给 look 通道（`:9567`）与 react_pos 通道（`:9426`）加钳制**（用同一份 paraRanges）；
3. **再补 reactMotions 门控**（`react = reactMotions[action]`，C# 字段 0x40/0x48）。
⚠️ 原写的「先对齐 react 语义 → 再补数据 → 再补钳制」**前提错误**（越界不是 react 造成的，
   且连续跟随 ticker `:9397-9431` 早已实现），已按审核意见更正。

### 未读（8/35）
`LoadPics` / `ClearPics` / `OnTransformParentChanged` / `OnDestroy` /
`get_Sources` / `set_Sources` / `get_Destinations` / `set_Destinations`
—— 全部已在 §九 9.5 逐一记录实情（含 `ret` 空方法、尾调 AutoSetCamera 等）。

---

## 复现命令

```bash
# 列 Live2dChar 全部 35 个方法
py -3 scripts/diag/disasm_il2cpp.py --list Live2dChar

# 反汇编任意方法
py -3 scripts/diag/disasm_il2cpp.py '0x3B83482' --limit 60

# 按名字（PowerShell 里 $$ 需引号）
py -3 scripts/diag/disasm_il2cpp.py 'Live2dChar$$GetDragPart'
```


## 九、其余方法（2026-12-13 批量反汇编补全）

### 9.1 纯存取器 / 事件转发（无业务逻辑，6 个）

| 方法 | RVA | 实质 | 汇编证据 |
|---|---|---|---|
| `SetTouchParts` | `0x3B8326A` | `[+0xD8] = rsi` | `mov [rdi+0xd8], rsi` + write barrier |
| `SetDragParts` | `0x3B8327D` | `[+0xB8] = rsi` | `mov [rdi+0xb8], rsi` + write barrier |
| `SetMouseInputActions` | `0x3B8392D` | `[+0x100] = rsi`、`[+0x108] = rdx` | 两次赋值 + write barrier |
| `OnFinishAnim` | `0x3B82FDE` | 转发到 `[+0xC0]` 的委托 | `rax=[rdi+0xc0]; jmp [rax+0x18]` |
| `OnAnimEvent` | `0x3B82FF9` | 转发到 `[+0xC8]` 的委托 | `rax=[rdi+0xc8]; jmp [rax+0x18]` |
| `Start` | `0x3B82ECA` | **重置物理**：`set_enabled(false)` → `set_enabled(true)` | `0x3B82EDE call 0x69796DB(phyCtrl,0,0)` → `0x3B82EF7 jmp 0x69796DB(phyCtrl,1,0)` |

⇒ **页面不需要为这 6 个方法实现任何逻辑**（它们是 C# ↔ Unity 的接线）。

### 9.2 `GetCubismParameter(name)` @0x3B8396A —— 按名字线性查找

```asm
; 惰性初始化（缓存字段 0x80）
0x3B83975  r12 = [rdi+0x80]        ; 参数数组缓存
0x3B8397C  if (r12) goto loop
0x3B83984  rdi = [rdi+0x78]        ; CubismModel
0x3B83993  call 0x59E5830          ; CubismModel.get_Parameters
0x3B83998  [rdi+0x80] = rax        ; 写缓存 + write barrier

loop:                               ; 线性扫描
0x3B839AE  eax = [r12+0x18]        ; Length
0x3B839C0  rbx = [r12 + rax*8 + 0x20]  ; Parameters[i]
0x3B839CF  call 0x6981EDD          ; Component.get_name
0x3B839DC  call 0x5BCA04F          ; string.Equals(name, wanted)
0x3B839E1  if (al) goto found
0x3B839E5  i++ ; cmp i, Length ; jl loop
0x3B839F0  rbx = 0                 ; 未找到 ⇒ **null**
0x3B839F2  return rbx
```

**语义**：按名字找 `CubismParameter`，未找到返回 `null`（不是抛异常）。

**与真源的对应**（`live2ddrag.lua`）：
```lua
-- 多处用到：GetCubismParameter(name) 为 nil 时，该行「只记账不写模型」
if slot0.parameter and slot0:getParameterUpdateFlag() and slot0:getParameterCom() then ...
```
⇒ 我们的等价实现：`core.getParameterIndex(name)` 返回 `-1` 时**跳过写入**（已在多处实现）。

### 9.3 `AutoSetCamera` @0x3B82E3F —— 自动找相机

```asm
0x3B82E64  call Component.get_transform        ; this.transform
0x3B82E7B  call Component.GetComponent<Camera> ; 找相机组件
0x3B82E85  rcx = [rax+0x18]
0x3B82E8C  if (!rcx) goto 0x3B82E9F
0x3B82E92  rsi = [rax+0x20]
0x3B82E96  [rbx+0x88] = rsi                    ; ★ 写相机字段（与 GetDragPart 的 r15 同字段）
0x3B82E9F  call 0x6915198                      ; Camera.get_main（兜底）
```

**语义**：先找自身/子物体上的 `Camera`，找不到用 `Camera.main`，写进 `[+0x88]`。
`[+0x88]` 正是 `GetDragPart` 用的相机字段（`0x3B834D3 mov r15, [r14+0x88]`）。

⇒ **页面等价**：`l2d_hittest.js` 的 `geomOf` 用 `mdl.toLocal` 做等价投影，
不依赖 Unity 相机，因此**无需实现 AutoSetCamera**。

### 9.4 `SetCenterPart` @0x3B830BB —— 计算并写入 `screenPos`

真源 `live2d.lua:248-250` 逐字：
```lua
slot0.liveCom:SetCenterPart("Drawables/TouchHead", Vector3.zero)
...
slot0.liveCom:SetDampingTime(0.3)          ← ⚠️ 同一处还有这一行（旧版 spec 漏记）
```

**C# 侧实测**（审核补证）：尾部
```asm
0x3B83243  movlps [r14+0xa0], xmm      ; screenPos.x/y
0x3B8324B  movss  [r14+0xa8], xmm      ; screenPos.z
```
读 `[+0x88]`（相机）→ `TransformPoint` → `WorldToScreenPoint` ⇒ **写 `screenPos` @0xA0**。

**页面等价**：`D:\AzurLaneLuaScripts\CN` 全库 **grep `screenPos` 零命中**
⇒ 没有 Lua 消费者 ⇒ 页面不需要实现。
⚠️ **不是**「`dpIndexOf()` 已覆盖」—— `dpIndexOf()` 覆盖的是 `GetTouchPart` 的下标，
与 `screenPos` 无关（旧版 spec 的理由是错的，已更正）。

### 9.5 剩余 8 个（实测实情，2026-12-13 审核更正）

| 方法 | RVA | 实测内容 | 页面等价 |
|---|---|---|---|
| `LoadPics` | `0x3B830B4` | **`ret` 空方法**（不是图片加载！） | 无需实现 |
| `ClearPics` | `0x3B830B5` | **`ret` 空方法** | 无需实现 |
| `OnTransformParentChanged` | `0x3B830B6` | **`jmp 0x3B82E3F` = 尾调 `AutoSetCamera`**（不是生命周期钩子） | 页面无相机概念，无需实现 |
| `OnDestroy` | `0x3B84227` | 清 `[0xC0]`/`[0xC8]` 两委托 **+ Clear `[0xB0]` `_CustomParameterDic`**（`jmp 0x52CB139`） | 见下 |
| `get_Sources` | `0x3B82BD6` | `mov rax,[rdi+0x68]` 纯 getter | 无需实现 |
| `set_Sources` | `0x3B82BDB` | 纯 setter + write barrier | 无需实现 |
| `get_Destinations` | `0x3B82BE8` | 纯 getter | 无需实现 |
| `set_Destinations` | `0x3B82BED` | 纯 setter + write barrier | 无需实现 |

**`OnDestroy` 的语义**：清的是**参数叠加记账字典** `_CustomParameterDic`（`0xB0`），
不是我们的 pins（`__actionStatePinsByModel`）。
页面等价结论仍成立（Live2D 实例不复用、真源 Lua 无 `_CustomParameterDic` 消费者），
但**证据是「实例不复用」而不是「仅资源释放」**。

⚠️ 之前的描述错误（已更正）：
```
✗ LoadPics/ClearPics = "图片载入，我们走自己的纹理加载"  → 实测都是 ret 空方法
✗ OnTransformParentChanged = "Unity 生命周期钩子"        → 实测是尾调 AutoSetCamera
✗ OnDestroy = "资源释放"                                 → 实测还清 _CustomParameterDic
```

### 9.6 P0-b 进度更新
```
已读出：27/35（原 16 + 本轮 11：6 个存取器 + GetCubismParameter + AutoSetCamera + SetCenterPart + .ctor + Awake）
未读  ：10/35（`.ctor` 与 `Awake` 从未列入任何清单，需补读；其余 8 个已覆盖）
⇒ **P0-b 实质完成**（行为语义层面）：所有**影响参数/动作/交互**的方法都已读出。
⚠️ `.ctor` 与 `Awake` 仍未读 —— 它们可能含初始化顺序信息，下一轮补。
```


### 9.7 `.ctor` @0x3B8429E 与 `Awake` @0x3B82BFA（2026-12-13 补读）

#### `.ctor` —— 关键常量就在这里
```asm
0x3B84309  movabs rax, 0x4040000040A00000
0x3B84313  mov    [r14+0x30], rax
```
拆成两个 float32（小端：低 4 字节 → 低地址）：
```
低 32 位 0x40A00000 = 5.0f  →  [+0x30] = 5.0   ← DragRateX
高 32 位 0x40400000 = 3.0f  →  [+0x34] = 3.0   ← DragRateY
```
**交叉验证**：SIREN 的 `.char.json` 记着 `DragRateX: 5, DragRateY: 3` —— **完全一致**。
⇒ 这条印证了 SIREN 的 `.char.json` 确实是 C# 字段的忠实导出。

```asm
0x3B8431A  mov byte [r14+0x38], 1     ; 另一个 bool 默认 true（响应点击？）
```

#### `Awake` —— 纯初始化，顺序明确
```asm
0x3B82C79  GetComponent<...>  →  [+0x90] = animator
0x3B82CA1  GetComponent<...>  →  [+0x98] = raycaster
0x3B82CC9  GetComponent<...>  →  [+0xE8] = phyCtrl
0x3B82CE7  call 0x3B82E3F               ; AutoSetCamera（写 [+0x88] 相机）
0x3B82D02  byte [+0x20] = 1             ; bool 标志
0x3B82D07  rdi = [+0x28]
0x3B82D0D  call 0x59F0F4D               ; 参数相关初始化
0x3B82D1B  rbx = [+0xE8]                ; 接着用 phyCtrl
```

⇒ **`Awake` 无业务逻辑**（只取组件 + 调 AutoSetCamera + 初始化参数容器）。
页面等价：三个 GetComponent 对应页面的 `mdl.internalModel` / `l2d_hittest` 的 core 访问，
`AutoSetCamera` 页面不需要（见 9.3）。

### 9.8 P0-b 最终进度
```
已读：27/35
未读：8/35  —— 全部是空方法 / 纯存取器 / 尾调转发，已在 9.5 逐一记录实情
⇒ **P0-b 完成**：Live2dChar 所有有行为语义的方法都已读出、记录、并与页面对照。
```
