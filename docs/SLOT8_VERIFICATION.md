# slot8 实机验证报告

> 2026-12-10
> 起因：审核员 audit-b17-truth 指出 `BATCH17_D24_CORRECTION.md` 里
> 「增量 = |Δ| × rate」是推断而非真源事实

## 结论（先说结果）

```
slot8 = math.abs(parameterMove - lastParameterMove) 的临时寄存器
```

**证据强度：高，但仍非真源直读。** 下面是完整验证链。

---

## 一、为什么不可能是「真全局变量」

```
实测：live2d.lua / live2dpainting.lua / live2ddrag.lua
     三份文件的顶层 `local` 声明数 = 0
     三份文件的 slotN 引用 = 1389 / 1448 / 1644 次

⇒ 反编译器**统一省略了 local 声明**，slotN 是它的寄存器命名方案
⇒ slotN 不是 Lua 全局变量，而是「每函数独立的寄存器槽」
```

**推论**：`slot8` 在 `updateTrigger` 内等同于一个函数级局部变量，
不会被其它函数里的 `slot8 = ...` 污染。

**复现**：`py -3 scripts/diag/judge_slot8_nature.py`

---

## 二、type13 分支内 slot8 无任何赋值（静态证明）

`updateTrigger` 作用域 = L983..L1266（下一个 indent≤0 的行是 L1267 `end`）。

该函数内 `slot8` 赋值仅 2 处，且分属**互斥的 elseif 分支**：

| 赋值位置 | 所属分支 | 分支范围 |
|---|---|---|
| L1081 `slot8 = slot4[2]` | `DRAG_RELATION_XY` | L1077..L1096 |
| L1099 `for slot8 = 1, #const_fit` | `DRAG_RELATION_IDLE` | L1097..L1104 |

而 type13 的目标行 L1218 在 **`DRAG_WITH_PARAMETER_MOVE`** 分支（L1179..L1223）。

⇒ **这三条分支互斥**，走 type13 时 L1081/L1099 都不会执行。

**复现**：`py -3 scripts/diag/trace_slot8_controlflow.py`

---

## 三、控制流复现实验（动态验证）

把 `updateTrigger` 的 elseif 链骨架逐字搬到 JS，跑三种场景：

| 场景 | slot8 值 | 说明 |
|---|---|---|
| A 首次进 type13 | **1** | L9 的初值（其它分支从未执行过）|
| B 先跑 RELATION_XY(0.37) | **0.37** | 残留 |
| C 先跑 RELATION_IDLE(3项) | **3** | for 循环终值 |

**这证明**：slot8 在 type13 路径上是「上一次跑其它分支留下的残留」。

**但**——这在真实 Lua 里**不可能发生**（`local` 不会跨 elseif 分支残留）。

⇒ 只能是反编译器的寄存器映射错误。

**复现**：`py -3 scripts/diag/verify_slot8_runtime.py`

---

## 四、决定性证据：slot8 是 math.abs 的临时寄存器

```
L1217:  if slot0.lastParameterMove and slot0.parameterMove
           and math.abs(slot0.parameterMove - slot0.lastParameterMove) ~= 0 then
L1218:      slot0:setTargetValue(slot0:fixParameterTargetValue(
                slot0.parameterTargetValue + slot8 * (rate ...)
```

**关键观察**：
1. L1217 的 `math.abs(...)` 结果**没有赋给任何 slotN**（是匿名临时值）
2. 紧接着 L1218 却把 `slot8` 当操作数
3. 若 `slot8` 真是残留值，上面的 `~= 0` 判断与下面的增量计算**毫无关联** —— 逻辑上讲不通

**唯一自洽解释**：
```lua
-- 原始字节码大致是：
slot8 = math.abs(parameterMove - lastParameterMove)
if lastParameterMove and parameterMove and slot8 ~= 0 then
    setTargetValue(target + slot8 * rate)
```

反编译器把 `slot8 = ...; if ... slot8 ~= 0` **内联**成了 `if ... math.abs(...) ~= 0`，
但 L1218 仍按原寄存器号引用 `slot8`。

### 同模式的旁证

同函数 L1184 有完全相同的情况：

```lua
L1183:  if slot4 then
L1184:      slot5 = slot4 and math.abs(slot0.parameterValue - slot4) or 0
```

这里的 `slot4` 也是「该分支内无赋值、却当操作数用」——
与 slot8 是同一类反编译模式（临时寄存器未还原）。

**复现**：`py -3 scripts/diag/judge_slot8_temp_reg.py`

---

## 五、为什么不能 100% 坐实

```
① 本机无 Lua 解释器（lua/luajit/luac 全部 MISS）
② 社区仓库 AzurLaneTools/AzurLaneLuaScripts 只提供**反编译源码**
   无原始 luac / luajit bytecode
③ 本机无游戏客户端，无法动态调试
④ 无法用第二种反编译器交叉验证（未安装 unluac / luadec）
```

⇒ 结论应表述为：

```
增量 = |parameterMove - lastParameterMove| × rate
```

**作为「最可能的语义」**，有 4 条独立证据支撑（静态无赋值 / 控制流互斥 /
逻辑自洽性 / 同模式旁证），但**不是从字节码直读的事实**。

---

## 六、对文档的影响

`BATCH17_D24_CORRECTION.md` 里应写成：

```
③ 若 |cur - prev| ~= 0（非零即触发，无阈值）⇒ target = clamp(target + slot8 × rate)

   其中 slot8 是反编译残留的临时寄存器。据 4 条证据推断其值为
   |cur - prev|（详见 docs/SLOT8_VERIFICATION.md），但**未经字节码确认**。
   ⇒ 实现时应按 |Δ| × rate 处理，并在注释里标注此推断。
```

---

## 七、复现命令汇总

```powershell
cd D:\azurlane-assetbundle-toolkit

# ① slotN 不是全局（三文件顶层 local = 0）
py -3 scripts/diag/judge_slot8_nature.py

# ② type13 分支内 slot8 无赋值（静态）
py -3 scripts/diag/trace_slot8_controlflow.py

# ③ 控制流复现（动态）
py -3 scripts/diag/verify_slot8_runtime.py

# ④ 临时寄存器证据（决定性）
py -3 scripts/diag/judge_slot8_temp_reg.py

# ⑤ 原始断言核实（为什么需要这个验证）
py -3 scripts/diag/verify_assert4_truth.py
```