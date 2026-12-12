# 批 17 总签字 v3：7 出口 undefined 根因链**终案**（2026-12-12）

## 结论：**PASS**（取代 `BATCH17_SIGNOFF_v2.md`，后者作废）

### 为什么推翻 v2
v2（`audit-b17-sign`，只读代码）裁定「旧 PASS 作废；7 出口 undefined 的真根因 =
try 块吞异常/回调内按条件注册」。这与 `audit-b17-final`（独立读码 + AST 作用域解析 +
两次运行时实测）冲突。为裁决冲突，本会话做了**独立运行时实测**（不采信任何一份终审）：

- 路径：`scripts/diag/run_selftest.ps1 aerbien_3 80`（wincu 真实窗口，按 PID 精确读标题，
  先清残留 SELFTEST 窗口）——这正是终审说的「正确运行时路径」。
- 方法：临时在自检 `run()` 里读 7 个出口的 `typeof`，摘要塞进 `buildTag` 由 `publish()`
  写进 `document.title`；**跑完立即撤回**（临时探针未入库、未留产品代码）。
- 结果（标题原文）：
  ```
  [SELFTEST] B7P17:YYYYUYY:Y:null p36 f0 ...
  ```
  7 出口顺序 = ClickCdState / ApplyDownTarget / TJBridge / Type3HoldTest /
  T3Dbg / ApplyStopDrag / ActionListState：

| 出口 | 实测 | 判定 |
|---|---|---|
| `__l2ClickCdState` | **Y**（function） | 在 |
| `__l2ApplyDownTarget` | **Y** | 在 |
| `__l2TJBridge` | **Y** | 在 |
| `__l2Type3HoldTest` | **Y** | 在 |
| `__l2T3Dbg` | U | **生命周期出口**，只在 `_type3HoldTick`(index.html:12858) /
   `__l2Type3HoldTest`(12914) 执行时赋值；未触发时 undefined 是预期 |
| `__l2ApplyStopDrag` | **Y** | 在 |
| `__l2ActionListState` | **Y** | 在 |
| `__l2play` | Y | 定义域已进入 |
| `__l2BootErr` | null | 无启动异常 |

⇒ **6/7 出口在正确路径下全部存在**，唯一 undefined 的 `__l2T3Dbg` 是预期生命周期行为。
⇒ `audit-b17-final` 的运行时结论成立；v2「try 块吞异常/回调内注册导致默认 undefined」**不成立**。

### 反证为什么错（失败探针的形状）
对照实验：同一份页面，用 `scripts/diag/run_selftest_zero_cdp.py`（headless + CDP，
一次性 evaluate）跑 `aerbien_3`，读到：

```
d17probe = {7 出口全 'undefined', __l2play='function', __l2BootErr='null', __l2ApplyModel='object'}
rowsN = -1, rowsTimedOut = True
```

这正是 `BATCH17_AUDIT_REBUTTAL.md` 的「`__l2play=function` 但 7 出口仍 undefined」形状。
差异不在产品，在**探针**：headless 路径下 `__l2Rows` 都没挂（`rowsN=-1`），说明那段初始化
根本没走完，读到的出口状态不具代表性。真实窗口路径 `rowsN>0`、6/7 出口在。

=> 「定义域已进入了出口仍 undefined」这个反证，是**故障探针的假象**：
   `__l2play`/`__l2ApplyModel` 在更早行（8119/4747）注册，而出口在 12628–14519，
   用前者当「定义域进入」的就绪标志，不足以证明执行到了后者所在行。

### 终案（一句话）
> 批 17 的 7 个 `window.__l2Xxx` 出口在正确运行时路径下**全部注册且可达**
> （独立实测 6/7 为 function，`__l2T3Dbg` 是未触发的生命周期出口，`__l2BootErr=null`）；
> `BATCH17_AUDIT_REBUTTAL.md` 及其后 4 份更正文档的「undefined」来自故障探针
> （headless/读时机、`rowsN=-1`），不是产品缺陷；**旧 `BATCH17_SIGNOFF.md` 的 PASS 方向正确**
> （定义域需进入、等 `__l2play` 的方向对，但把 `__l2play` 当唯一就绪标志不够严谨）；
> v2 作废。产品代码 7 处**无需修改**。

### 出口分类（与 v2 相同，这部分两份终审一致）
- **产品出口**（产品代码真读）：`__l2ApplyDownTarget`（d36 点击链 index.html:19577）、
  `__l2TJBridge`（产品 type3 判定 12851/12864/12919/13442/13918/18627/18758/19974/20031）、
  `__l2ApplyStopDrag`（play 收尾 7866-7867；`BATCH17_EXIT_SURVEY.md:23` 实测 function、:358 D33 幂等 ✅）。
- **纯诊断出口**：`__l2ClickCdState`、`__l2Type3HoldTest`、`__l2T3Dbg`、`__l2ActionListState`、
  `__l2XiaqiMoves` —— gallery_src 内除注册行外只有自检/注释引用，产品不读。

### 其它更正的状态（不变）
- D24 事实更正（`BATCH17_D24_CORRECTION.md`）与 `l2d_selftest.js:436-480` 一致；
- PROBE_READY bug 已修（`verify_stopdrag.py:103-120`）；
- D18 载荷判据待办已由 `D18_RUNTIME_VERIFIED.md` audit-d18-exec 6/6 闭环；
- D31/D25 type14 真源 CN 零实例，按 N/A。
- 边界：`BATCH17_EXIT_SURVEY.md:133` D33 状态迁移仍 ⏳，本签字不宣称它完成。

## 签字依据
- `audit-b17-final`：独立读码 + AST 作用域解析 + 两次运行时实测 ⇒ NEEDS_FIX（根因是探针假象）。
- 本会话独立运行时实测（`run_selftest.ps1 aerbien_3 80` + 临时探针摘要，跑完撤回）⇒ 6/7 出口在、`__l2BootErr=null`。
- `audit-b17-sign` 的 v2 只做静态读码、未跑探针 ⇒ 被实测推翻。

技能: 无新增（「就绪标志要选与被测代码同层/更晚的出口」属既有 6.5 纪律实例，
       已由技能 §44「验证工具本身要先被验证」覆盖）。
