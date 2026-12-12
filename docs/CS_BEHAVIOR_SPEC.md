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
③ 命中数 eax <= 0 ⇒ **返回 0**（`0x3B83558 jle 0x3B83635` → `mov eax,r13d`，r13d=0）——这是**唯一**返回 0 的路径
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

## 四、`Live2dChar.AddParameterValue()`（RVA `0x3B83F87`）

```
0x3B83FE9: mov rdi, [rbp + 0xB0]    ; this->_CustomParameterDic
0x3B83FF0: test rdi, rdi
0x3B83FF3: je 0x3b840a9             ; 字典为 null ⇒ 提前返回
0x3B84000: mov rdx, [rax]           ; 类型句柄
0x3B84003: mov rsi, r15             ; parameter
0x3B84006: call 0x52cb18e           ; Dictionary.TryGetValue
```

⇒ `AddParameterValue` 先查 `_CustomParameterDic`（`Dictionary<CubismParameter, CustomsParameterData>`），
命中后走自定义数据，否则退回标准 `SetParameterValue`。

**`CustomsParameterData`**（`dump.cs` TypeDefIndex 735）是我们**尚未实现**的一层——
它可能是「同一参数多来源叠加」的记账结构（对应 `removeParameterValue`）。

---

## 五、`Live2dChar` 字段表（`dump.cs:58574-58605`，关键项）

| 偏移 | 字段 | 含义 |
|---|---|---|
| `0x0` | `static DragCheckRate` | **拖动检测率（全局常量）** |
| `0x30/0x34` | `DragRateX / DragRateY` | 拖动灵敏度 |
| `0x38` | `ResponseClick` | 是否响应点击 |
| `0x4C` | `reactPos` | 响应位置 |
| `0x58` | `DampingTime` | 阻尼时间 |
| `0x88` | `tgtCamera` | raycast 用的相机 |
| `0x98` | `raycaster` | CubismRaycaster |
| `0xB0` | `_CustomParameterDic` | 参数叠加记账 |
| `0xB8` | `DragParts` | 拖动区名数组 |
| `0xD0` | `hitResults` | raycast 结果缓冲 |
| `0xD8` | `touchParts` | 点击区名数组 |
| `0xE0` | `paraRanges` | `Dictionary<string, float[]>` 参数量程 |
| `0xF0` | `inDrag` | 拖动中标志 |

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
| `DragCheckRate` | **`1.0f`** | `.cctor` 指令 `0x3B84438`（`mov dword [rax],imm32`），**立即数在 `0x3B8443A`**（读 4 字节 `0000803f`；直读 0x3B84438 得 `0x000000C7` 是指令中间） | 拖动检测率（static） |
| LateUpdate 的 Override weight | **`1.0f`** | `0x12DCC98` | 每帧驱动 = 纯覆盖 |
| Multiply 的 C1 | **`-1.0f`** | `0x12DCDDC` | `((v-1)*w+1)*cur` |
| Multiply 的 C2 / Override 的 1.0 | **`1.0f`** | `0x12DCC98` | 同上 |

---

## 八、待办（P0-b 剩余）

| 项 | 目标 | RVA |
|---|---|---|
| `FixedReactRange` | react 范围固定条件 | `0x3B83D97` |
| `IgonreReactPos` | 何时忽略响应位置 | `0x3B83EF1` |
| `ChangeParameterData` | 与 Add 的区别 | `0x3B84192` |
| `removeParameterValue` | 叠加的移除语义 | `0x3B840D8` |
| `SetParaRange` | 量程来源 | `0x3B83658` |
| `GetDrawablePart` | drawable 反查 | `0x3B83A08` |
| `SetAction` / `SetReactMotions` | 动作/响应动作设置 | `0x3B83014` / `0x3B82F01` |
| `OnAnimEvent` / `OnFinishAnim` | 动画事件回调 | `0x3B82FF9` / `0x3B82FDE` |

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
