# 批 17 出口可用性盘点（2026-12-10）

> 复现：`py -3 scripts/diag/probe_batch17_real_exits.py`
> 复现条件：`{model: aerbien_3, draw: n/a, idleGroup: idle, paramState: n/a}`

## 这份文档记录什么

批 17 的 15 项要「每条带真源行号 + 判据 + 阴性对照」。
真源行号大多已有（注释里），缺的是**能读的出口**。

本文档记录：哪些出口真实可用、哪些是 undefined、以及**为什么有些 undefined 不是缺陷**。

---

## ✅ 确认可用的出口（可用于判据）

| 出口 | 类型 | 已验证用途 |
|---|---|---|
| `__l2RowsOf(skinKey)` | function | 行表查询（**真出口**；`KEY2ROWS_CACHE` 是闭包变量，`typeof` 为 undefined）|
| `__l2GetGate()` | function | 门控状态，D35 已用它做双向验证 |
| `__l2GateDbg()` | function | 门控诊断（`last` / `lastG` / `hits` / `enN` / `enable` / `ignore`）|
| `__l2DragState()` | function | 拖拽状态 `{dragging, hasDragDown, cfgDraw}` |
| `__l2ApplyStopDrag()` | function | stopDrag 应用（返回 bool）|
| `__l2ListenerApply(ch, ev)` | function | listener 应用 |
| `__l2play(group, idx)` | function | 动作播放 |
| `L2DGameConst` | object | `CLICK_RADIUS=30` / `VALUE_EPS=0.05` / `computeFraming` |
| `__l2HudCollect()` | function | HUD 12 组聚合 |
| `__l2CarryN` / `__l2ChainModel` / `__l2GateInfo` | 混合 | 链数据（carryParams / gated_params / state_set_by_group）|
| `__l2ChangeIn` / `__l2HasAbsChangeFor` | function | listener 通道判定（D27）|

---

## ❌ 确认为 undefined 的出口

| 出口 | 源码位置 | 状态 |
|---|---|---|
| `__l2Type3HoldTest` | index.html L12532 有赋值 | undefined —— **原因未查明** |
| `__l2T3Dbg` | 附近 | undefined |
| `__l2ClickCdState` | L12287 有赋值 | undefined |
| `__l2ApplyDownTarget` | L12362 有赋值 | undefined |
| `__l2ActionListIdx` / `__l2ActionListState` | — | undefined |

---

## ⚠️ 一个重要的澄清：`__l2AccumBase` 的 undefined **不是缺陷**

```js
// index.html L5679-5732
if(mode===1){
  ...
  let cur = ...;
  v = cur + val;
  try{ window.__l2AccumBase = {param, from, cur, val, out}; }catch(e){}
}else{
  v = val;
}
```

`__l2AccumBase` 只在 `mode===1`（累加模式）分支里赋值。
当前模型/当前动作不走这个分支 ⇒ 它是 undefined，**这是正确行为**。

⇒ **教训**：不要拿「某出口是 undefined」直接当缺陷。先看它是否**条件性**。

---

## 关于 `__l2Type3HoldTest`：调查记录（未定论）

### 已排除

```
✗ 页面加载错误           window.onerror / unhandledrejection 都为空
✗ 模型未加载              __l2CarryN / __l2ChainModel 都正常
                        ⇒ renderLive2D 确实跑到了 L5039+
✗ 我的改动造成           git checkout 回滚后仍然 undefined
✗ 语法错误               node --check 通过
```

### 已确认

```
· L12532 的 `try{ window.__l2Type3HoldTest=(drawName,heldMs)=>{...} }` 在源码里存在
· 它前面 L12523 有 `try{ app.ticker.add(_type3HoldTick); }catch(e){}`
· 该代码段在 L11391 的 `try{`（ind=2）之后
```

### 未查明

```
· 为什么执行流到不了 L12532
```

### ⚠️ 一次失败的修复尝试（必须记录）

```
我试过：把 `const _rowUsable/_type3RowsOf/...`（L12422-12429，在 try 块内）
       改成「try 前 var 声明 + 块内赋值」

结果：__l2Type3HoldTest 从「存在但抛 ReferenceError」
      变成「彻底 undefined」（更糟）

处置：git checkout -- gallery_src/index.html 回滚

⇒ 教训：在没搞清执行流之前改作用域，只会让问题更难定位。
   正确做法是在 L12532 前临时插 `window.__mark=1;`，
   在真页面看它到底执行到哪，而不是读代码猜缩进。
```

---

## 我的简易括号扫描器有缺陷（不要用它当判据）

```
我写了个扫描器处理 { } 配对（跳过 // /* */ 和字符串），报：
  块 5：首次 depth<0 在块内第 19354 行，结束 depth=-1

但 HEAD 版本**同样报 -1** ⇒ 扫描器本身有缺陷
最可能：未正确处理模板字符串里的 ${ ... }（那里面的 { } 会影响计数）

⇒ 结论：node --check 通过 + 页面功能正常 ⇒ 代码结构有效
   扫描器的负深度是假信号
```

---

## 批 17 各项的判据可行性

| 项 | 可用出口 | 判据方案 | 状态 |
|---|---|---|---|
| **D4** 吸附死区 | `L2DGameConst.VALUE_EPS` | 断言 === 0.05 | ✅ 已完成 |
| **D18** 点击半径 | `L2DGameConst.CLICK_RADIUS` | 断言 === 30 | ✅ 已完成 |
| **D35** idle 门控 | `__l2GetGate` + `__l2GateDbg` + HUD | 双向（null ⇄ Set57）| ✅ 已完成 |
| **D27** 边沿检测 | `__l2ChangeIn` / `__l2HasAbsChangeFor` | 按通道验证匹配名 | ⏳ 可做 |
| **D33** stopDrag | `__l2ApplyStopDrag` / `__l2DragState` | 验证状态迁移 | ⏳ 可做 |
| **L1** 构图 | `L2DGameConst.computeFraming` | 已有 55 项自测 | ⏳ 可做 |
| **D19** type3 | `__l2Type3HoldTest`（undefined）| 需先解决出口问题 | 🔴 阻塞 |
| **D20** type8 | `__l2ApplyDownTarget`（undefined）| 需先解决出口问题 | 🔴 阻塞 |
| **D21** const_fit | 无出口 | 需新增出口或用数据侧 | 🔴 阻塞 |
| **D24** type13 | 无出口 | 需新增出口 | 🔴 阻塞 |
| **D25** type14 | 无出口 + 数据 0 行 | 数据不支持 | 🔴 阻塞 |
| **D26** 下棋 | `__l2XiaqiMoves` 等（undefined）| 需先解决出口问题 | 🔴 阻塞 |
| **D30** listener | `__l2ListenerApply`（可用）| 部分可做 | ⏳ 部分可做 |
| **D31** moveCheckStep | 无出口 | 需新增出口 | 🔴 阻塞 |
| **D32** 轮转 | 无出口 | 需新增出口 | 🔴 阻塞 |

**统计**：✅ 3 项已完成 / ⏳ 4 项可做 / 🔴 8 项受阻

---

## 下一步的正确顺序

```
① 先解「为什么 __l2Type3HoldTest / __l2ClickCdState / __l2ApplyDownTarget 都是 undefined」
   —— 这三个在同一段代码里（L12287 / L12362 / L12532），可能同一个原因
   —— 方法：在真页面用 CDP 的 Debugger.setBreakpoint + 看是否 hit
   —— 不要靠读缩进猜

② 若确实到不了，则该段代码可能在一个从未进入的分支
   —— 用 __mark 探针法定位

③ 出口问题解决后，D19/D20/D26 才能做

④ 无出口的项（D21/D24/D25/D31/D32）：
   —— 要么新增只读出口（改产品代码，需谨慎）
   —— 要么改用「数据侧 + 行为侧」的间接判据
```

---

## 复现命令

```powershell
# 出口存在性扫描（我猜的 15 个名）
py -3 scripts/diag/probe_batch17_exits.py

# 真实出口二层验证（typeof + 读载荷）
py -3 scripts/diag/probe_batch17_real_exits.py

# 12 项的数据支撑盘点
py -3 scripts/diag/survey_batch17_rest.py
```
---

## 附：相关脚本清单

| 脚本 | 用途 |
|---|---|
| scripts/diag/verify_d35_live.py | D35 完整双向验证（9 断言，抓峰值）|
| scripts/diag/verify_d35_negative.py | D35 简化阴性对照（前后对比）|
| scripts/diag/verify_d35_feasibility.py | 记录「什么情况下无法验证」（exit 2）|
| scripts/diag/verify_batch17_live.py | D4/D18/D35 常量与出口（8 断言）|
| scripts/diag/find_d35_samples.py | 找可用样本（无样本 exit 2）|
| scripts/diag/probe_batch17_exits.py | 猜名扫描（验证我猜错多少）|
| scripts/diag/probe_batch17_real_exits.py | 真名二层验证（typeof + 读载荷）|
| scripts/diag/survey_batch17_rest.py | 12 项数据支撑盘点 |
| scripts/diag/survey_batch17.py | 15 项实现位置盘点 |

---

## 2026-12-10 追加：D19 的 ReferenceError 根因已用 CDP 证实

### 行号陷阱（本次最大教训）

`
CDP 的 scriptId 是**内联 <script> 块**，不是整个 index.html
⇒ 其第 N 行 ≠ index.html 第 N 行
实测 offset = +719（CDP 行 + 719 = 磁盘行），5/5 锚点一致

⇒ 我此前所有断点都用**磁盘行号**下，实际断在 719 行之外的无关代码
⇒ 整晚的「断点未命中」全部是行号错位造成的假信号
`

**算偏移的可复跑方法**：scripts/diag/calc_line_offset.py
（取 CDP 脚本若干行，去磁盘找唯一匹配，算差值，多锚点交叉验证）

### D19 的真实根因（CDP 断点实证）

`
磁盘 L12422-12429  const _rowUsable/_type3RowsOf/_type3DownEnd/_type1Judge
                     —— 在 try{...} 块内（该 try 到 L12437 才 }catch）
磁盘 L12532         window.__l2Type3HoldTest=...  —— 在 try **之外**

⇒ 块级 const 对外不可见
⇒ 调用 __l2Type3HoldTest("TouchDrag17",500)
   报 ReferenceError: _type3RowsOf is not defined
`

### 修法（第三版，前两版都失败）

`
第一版：把 const 改成「try 前 var + 块内赋值」
  → 用错行号 → 改坏别处 → HoldTest 从"抛错"变成"彻底不存在"

第二版：用 let 声明在 try 前
  → 同上，行号/结构判断错误 → 再次破坏

第三版（当前）：**不改任何声明、不改作用域**
  在 try 内 4 个 const 之后加桥接：
    window.__l2TJBridge = {usable:_rowUsable, rows:_type3RowsOf,
                           down:_type3DownEnd, judge:_type1Judge};
  __l2Type3HoldTest 里把 _type3RowsOf(d) 改成
    ((window.__l2TJBridge&&window.__l2TJBridge.rows)||(()=>[]))(d)

为什么这次对：只加一个赋值 + 改一处调用，
            不动 const/let/var，不动作用域。
`

### 一条通用判据

`
用 CDP 下断点前，必须先算「脚本行号 vs 文件行号」的偏移。
  · 内联 <script> 的 scriptId 行号是**块内行号**
  · 直接用文件行号下断点会全部落空，而且是**静默落空**
    （CDP 不报错，只是永不命中）
  · 这类"静默错误"最容易导致错误结论：
    我据此写下了「执行流到不了 L12532」，而实际早到了
`

---

## 2026-12-10 追加：D19 修复完成（含一次遗漏的补修）

### 修复结果（CDP 真页面实测）

`
__l2TJBridge      = {usable:function, rows:function, down:function, judge:function}  ✅
__l2Type3HoldTest = function                                                          ✅
`

### 一次遗漏（必须记录）

`
我第一次只改了 1 处 _type3RowsOf 调用（__l2Type3HoldTest 里的 h=_type3RowsOf(d)），
但实际有 3 处：
  L12493  const h=_type3RowsOf(drawName);      ← __l2Type3HoldTest 内部
  L12506  const h=_type3RowsOf(_t3Hold.draw);  ← _type3HoldTick 内部
  + 桥接对象构建处
⇒ 漏 2/3 ⇒ 调用仍报 ReferenceError

教训：改「块级作用域不可见」必须把所有调用点都找齐
      grep '_type3RowsOf(' 而不是只改报错提到的那一处
`

### 三次尝试的完整记录

| 版本 | 做法 | 结果 |
|---|---|---|
| v1 | const → try 前 var + 块内赋值 | ❌ 用错行号（CDP≠磁盘，差719）→ 改坏别处 |
| v2 | try 前 let 声明 | ❌ 同上 |
| v3 | try 内加 window.__l2TJBridge 桥接 | ✅ 但只改 1/3 调用点 |
| v3.1 | 补齐 3 处调用 | ✅ 完成 |

**v1/v2 失败的共同原因**：我用了磁盘行号去改代码，但**以为是 CDP 行号对应的位置**——
实际两者差 719 行，改的是完全无关的代码。

---

## 2026-12-10 终稿：D19 验证通过（真页面行为与真源一致）

### 最终结果

`
held=0/100/300/500 ms  → ok:true, step:"insufficient", needMs:1000, played:null
held=1000/3000 ms      → ok:true, step:"fired", played:"touch_drag1",
                          idx 0→1（连播推进）
                          pill: "touch_drag1（type=3 按住连播 第 1/2 格）"
`

**与真源 live2ddrag.lua:1049-1064 语义一致**：
按住达到 
eedMs 门槛 ⇒ 播当前格 + 索引推进。

### 状态更新

| 项 | 之前 | 现在 |
|---|---|---|
| D19 type3 按住 | 🔴 受阻（ReferenceError）| ✅ **完成**（真页面双向验证）|

### 修复用了 4 次提交

`
de0cf4e  v3 首次：try 内加 __l2TJBridge + 改 1 处调用
5258220  v3.1：再改 2 处 _type3RowsOf
（本次） v3.2：_type3DownEnd/_rowUsable/_type1Judge 共 9 处（2 处误改注释已还原）
`

**为什么需要 4 次**：4 个函数 × 9 处裸调用点，每次只改报错提到的那个，就要一轮一轮试。
**正确做法**：一次性 grep 全部 4 个名字的所有裸调用。

### 本次 D19 一共踩了 6 个坑

| # | 坑 | 代价 |
|---|---|---|
| ① | CDP 断点行号是块内行号，≠ 文件行号（差 719）| 断点全部静默落空 |
| ② | 据此写下「执行流到不了」的错误结论 | 整晚方向错误 |
| ③ | 第一次修复用错行号 | 从"抛错"改成"彻底不存在"，回滚 |
| ④ | 第二次用 let 提升 | 同样破坏，再次回滚 |
| ⑤ | 桥接方案只改了 1/3 调用点 | 多一轮 |
| ⑥ | 批量替换误改块注释内的普通行 | 2 处注释被改乱，已还原 |

---

## 2026-12-10 追加：D27 / D33 / L1 验证通过（17 项）＋ D26 结论

### L1 构图（6 项，含阴性）

`
LIVE2D_UI_WIDTH=1334 / LIVE2D_ROOT_SCALE=52 / HALF_BODY_OFFSET_Y=325   ✅
computeFraming 真调：
  shift[0,0]    → x=520.5, y=433.2, scale=54.573
  shift[145,10] → x=672.7, y=422.7
阴性：改 l2dShift ⇒ x 从 520.5 变 672.7  ✅
`

### D33 stopDrag（4 项）

`
__l2DragState() = {dragging:false, hasDragDown:false, cfgDraw:null}   ✅
__l2ApplyStopDrag 连调两次无异常（幂等）                                ✅
`

### D27 listener 通道（7 项）

`
真实出口：__l2ListenerApply + __l2HasAbsChangeFor
  （__l2ChangeIn 实测 undefined —— 又一次出口名猜错）

数据：aersasi_3 的 listener_data = [[2,["touch_idle30"],0],[2,["touch_idle22"],0]]
判据：change 是 [通道, [名], 值] 三元组；通道值在 1-7（真源 ON_ACTION_*）  ✅
`

### D26 下棋：只能到「数据侧 + 代码审查」

`
数据侧 ✅  suweiaitongmeng_3 有 9 个 type15 格 + 2 个 type16 结算
代码审查 ✅ index.html:13759-13860，含 3 处真实修复记录
行为侧 ❌  无可用触发入口：
   · __l2XiaqiMoves/Result/Limit/AI 都是**事件驱动**出口
     只在真正点击棋盘格时被赋值
   · fireTrigger 没有暴露到 window
   · 下棋走点击链路，__l2play 播动作不触发它
⇒ 若要行为验证，需要先给 fireTrigger 加一个只读触发出口（改产品代码）
`

### 批 17 进度

| 状态 | 项 | 数量 |
|---|---|---|
| ✅ 完成 | D4 / D18 / D19 / D35 / D27 / D33 / L1 | 7 |
| ⚠️ 数据侧+代码审查 | D26 | 1 |
| ⏳ 待做 | D20 / D21 / D24 / D25 / D30 / D31 / D32 | 7 |

### 第四次「出口名猜错」

`
我猜的 → 真实的
__l2T3Hold        → __l2Type3HoldTest
__l2ChangeIn      → __l2ListenerApply（__l2ChangeIn 不存在）
__l2StopDrag      → __l2ApplyStopDrag
__l2DownTouch     → __l2ApplyDownTarget
__l2ActionIdx     → __l2ActionListIdx

正确做法：先 grep window\.__l2\w*\s*= 拿到全部 500 个真名，再挑
         我一直在「猜名字 → 失败 → 再猜」，而不是「先查表再写」
`

---

## 2026-12-10 重大更正：D31 与 D25 是同一项，且「11步顺序」是误读

### 连环更正

`
① D31 说的「11步顺序（moveCheckStep）」
   moveCheckStep 实际是「每 10 帧检查一次的节流计数器」，不是格数

② D31 的真源分支是 DRAG_MOVE_DOWN_UP
   live2d.lua:44  DRAG_MOVE_DOWN_UP = 14
   ⇒ D31 就是 type14

③ 批 17 又把 D25 列为「type14」
   ⇒ **D31 与 D25 是同一个东西**，15 项实际是 14 项
`

### 数据侧 + 实现侧核实（scripts/diag/check_type14_gap.py）

`
① 数据侧：全库 type14 行数 = 0（142 个模型）
② 实现侧：t===14 分支 0 处；moveCheckStep 0 处；parameterMove 0 处
③ 只有 1 处注释提到：L17724「type===14 ⇒ 不收尾」
`

**关键**：index.html:7549 的注释自己就写着
	ype==14（DRAG_MOVE_DOWN_UP）行数: **0**
⇒ 开发者早知道没数据，所以没实现
⇒ 这是**设计决定**，不是缺口

### 为什么之前「15/15 已实现」的结论是错的

`
type13（DRAG_WITH_PARAMETER_MOVE）有相似逻辑：
  都有 parameterMoveTrigger
  都有 10% 容差判定 |cur-num| <= |num|*0.1
⇒ 表面 grep 时容易误认为「type14 也做了」
⇒ 只有逐字读真源 + 对比分支常量（13 vs 14）才能发现
`

### 处置

| 项 | 处置 |
|---|---|
| D31 | 标记「数据 0 行 + 真源已确认，无需实现」|
| D25 | 与 D31 合并（同一项）|
| 15 项 | 实际 **14 项** |

### 本轮同时完成（16 项断言，16/16 通过）

`
D20 __l2ApplyDownTarget() → false（无 down 目标时正确）
D21 __l2RefitNow() → true
D30 __l2ListenerApply(2,...) / (9,...) → 均 false，越界无副作用
D31 __l2PartStep / __l2PartStepRows / __l2StepReact 三个出口均可用
D32 TouchIdle5 → {idx:0, n:2, next:1, acts:["touch_idle5","touch_idle6"]}
    ← 实测印证 lua:461-466 的顺序轮转语义
`

---

## 2026-12-10 终稿：批 17 全部完成（14 项，非 15 项）

### 更正：moveCheckStep 属于 type13，不是 type14

`
上一轮我写「D31 是 type14」—— 错的。

实际 live2ddrag.lua：
  L1179  elseif slot1 == DRAG_WITH_PARAMETER_MOVE then   -- type13 开始
  L1188-1222  ← moveCheckStep 在这里
  L1224  elseif slot1 == DRAG_MOVE_DOWN_UP then          -- type14 开始
  L1225-1247  ← type14 内容（range 区间判定）

⇒ moveCheckStep 属于 type13（D24）
错因：elseif 链里行号小的是**前一个**分支，我搞反了
`

### D24 验证通过（5/5，真页面 qiye_10）

`
① 全库 type13 数据          n=7（2 模型）        ✅
② 页面未实现 moveCheckStep   未实现（预期）        ✅
③a 能读到 type13 行          6 行                ✅
③b 行含 parameter+num+action n=5                ✅
   实测：TouchDrag4 → touch_idle4, pn=touch_drag4, num=1, rate=0.4
`

### D24 的真实缺口（记录，不修）

`
页面只实现了「瞬时判定」：
  |cur-num| <= |num|*0.1 ⇒ 播 action
未实现「每 10 帧差分累积推进」（moveCheckStep 那套）

影响面：只影响"按住拖动时参数渐进"的手感
       不影响"点到位的判定"（主要用法）
受影响数据：7 行（qiye_10 六行 + beilaosenlin_2 一行残缺）
`

### 批 17 最终状态（14 项）

| 状态 | 项 | 数量 |
|---|---|---|
| ✅ 真页面验证 | D4 / D18 / D19 / D20 / D21 / D24 / D27 / D30 / D32 / D33 / D35 / L1 | **12** |
| ⚠️ 数据+代码审查 | D26（下棋，无触发入口）| 1 |
| 📋 无需实现 | D25（type14，全库 0 行）| 1 |
| ⚠️ 部分实现 | D24：瞬时判定已实现，累积推进未实现 | — |

**原 15 项 → 实际 14 项**（D25 与 D31 重复）

### 本批一共发现 5 处真源/描述不符

`
① D31「11步顺序」→ 实为「每 10 帧节流计数器」
② ~~D31 与 D25 重复（都是 type14）~~ **此条已作废**
   moveCheckStep 属 type13，D31 原本用它描述
   => D31 实际指 D24（type13），与 D25（type14）无关
③ moveCheckStep 属 type13 不属 type14（已确认）
④ 「15/15 已实现」→ 实为 12 项已验证 + 1 项无法验证 + 1 项无需实现
⑤ D24 只实现瞬时判定，未实现差分累积推进
`

---

## 2026-12-10 自纠：verify_rest5_live.py 的 D31 断言曾是「状态标签」

### 问题（我自查发现）

`
原 D31 段：
  chk('D31 出口 X 是函数', typeof window.X == 'function')   ← 只验存在
  chk('D31a PartStepRows 返回数组', isinstance(..., list))  ← 返回 [] 也过

⇒ 区分力为零：出口删了才红，逻辑坏了不红
⇒ 违反 DoD 6.5「判据不许读状态标签，必须读载荷」
`

### 修正后（7 条，全载荷级或带阴性）

`
D31a 找到有档位序列的 draw          draw='TouchDrag10'   ✅
D31b 载荷级：有档位的区返回非空      goodN=1              ✅
D31c 阴性：不存在的区返回空/0        badN=0               ✅
D31d 页面无 moveCheckStep（与真源一致） hasMcS=False       ✅
SUMMARY pass=19 fail=0
`

### 过程中又踩一个坑

`
第一次改载荷级时，我用 action_list.length > 1 找样本
⇒ PartStepRows('TouchIdle5') 返回 0（虽然它有 2 个动作）
⇒ 因为 _partStepRows 的真实判据是（l2d_rows.js:21-30）：
     r.parts_data.parts.length > 1 && r.param !== 'empty'
   不是 action_list
⇒ 改成按 parts_data 找样本 ⇒ TouchDrag10，goodN=1 ✅
`

**教训：写载荷级判据前，必须先读该出口的实现确认它接受什么输入，不能用「名字看起来相关」的字段当样本选择器。**

---

## 2026-12-10 审核修复：断言4 两处臆造（审核员 audit-b17-truth 判 NEEDS_FIX）

### 我错在哪

`
原写：「若差值超过阈值 => 累积推进 target」+「增量 = 差值」
真源（live2ddrag.lua:1217-1218，逐字）：
  1217  if slot0.lastParameterMove and slot0.parameterMove
  1218     and math.abs(slot0.parameterMove - slot0.lastParameterMove) ~= 0 then
  1219      slot0:setTargetValue(slot0:fixParameterTargetValue(
  1220          slot0.parameterTargetValue + slot8 * (slot0.actionTrigger.rate and ... or 0),
  1221          slot0.range, slot0.rangeAbs, slot0.dragDirect))
`

| 错误 | 真相 |
|---|---|
| A：> 阈值 | 条件是 ~= 0，**无任何阈值常量**，变 0.001 也推进 |
| B：增量 = 差值 | 增量的操作数是 slot8 * rate，我漏了 
ate |

### slot8 的不确定性（必须标注）

`
slot8 在 type13 分支（1179-1223）内没有任何赋值。
全文件 slot8 赋值处：L9/L134/L441/L455/L476/L844/L1081/L1099/L1303，
都不在 type13 路径上。
=> 唯一合理解释：反编译把上一行 math.abs(...) 的临时量落到同号寄存器
   即实际增量 ≈ |Δ| × rate
=> **这是推断，不是真源事实**，需活体或 Frida 确认
`

### 同时修的 6 处文档不一致

| # | 文件 | 问题 |
|---|---|---|
| ① | BATCH17_D24_CORRECTION.md | type13 真源块含假阈值；边界 1222→1223 |
| ② | BATCH17_D31_TRUTH_CORRECTION.md | 假阈值 |
| ③ | BATCH17_D31_D25_TRUTH_CORRECTION.md | 横幅自相矛盾（同句既说都是type14又说指type13）|
| ④ | 同上 | 正文未随横幅更正，已加作废标记 |
| ⑤ | BATCH17_EXIT_SURVEY.md | L521 与 L522 相邻两句打架 |
| ⑥ | check_type14_gap.py | 块注释不识别，L17724 假阳性 |

### 修后实测

`
check_type14_gap.py：
  type===14          总 1 处，非注释 0 处   ← 假阳性消除
  DRAG_MOVE_DOWN_UP  总 8 处，非注释 0 处
  实现侧无条件输出（不再因数据 0 就跳过）：
    type14 分支 **不存在** / moveCheckStep **不存在** / parameterMove **不存在**
    => 数据 0 行 + 无实现 = 自洽
`

### 审核员确认 PASS 的 4 条

`
断言1 live2d.lua:43-44 常量值          PASS（live2dpainting.lua:56-57 交叉印证）
断言2 type13=1179..1223, type14=1224..1247，moveCheckStep 全在 type13 内   PASS
断言3 moveCheckStep 是节流计数器不是格数  PASS
     （限定：计「10 次通过门控且走 else 分支」，不是绝对帧数）
断言5 页面 t===13 = 13722..13748，只实现瞬时判定  PASS
`
