# 批 17 总签字 v2：7 出口 undefined 根因链定案（2026-12-12）

> ❌ **本 v2 已作废（2026-12-12 同日）：见 `BATCH17_SIGNOFF_v3.md`。**
> v2 只做静态读码、未跑探针，裁定「try 块吞异常/回调内按条件注册导致默认 undefined」。
> 随后的独立运行时实测（`run_selftest.ps1 aerbien_3 80`，按 PID 精确读标题）显示：
> 7 出口中 6 个在正确路径下**全部存在**（`B7P17:YYYYUYY:Y:null`），唯一 undefined 的
> `__l2T3Dbg` 是未触发的生命周期出口。v2 的根因结论被实测推翻。
> **保留本文件仅为留痕，勿当现状/勿据此改代码。**

## 结论：**PASS**（`audit-b17-sign` 独立终审）

### 旧签字作废
`docs/BATCH17_SIGNOFF.md` 的 2026-12-10 PASS（audit-b17-rootcause）**作废**：
- 旧理由：「7 出口 undefined 是因为定义域未进入 `renderLive2D`，等 `__l2play` 即可」。
- 反证（`BATCH17_AUDIT_REBUTTAL.md`，`probe_batch17_correct_path.py`）：按旧理由严格执行
  `?ship=aerbien_3` + 点 tab 11 次 ⇒ `__l2play === 'function'`，但 7 出口**仍 undefined**。
- ⇒ 旧定性被自己的反证推翻；本 v2 取代它。

### 真根因（独立读码确认，非「定义域未进入」）
| 出口 | 注册位置 | 为什么默认 undefined |
|---|---|---|
| `__l2ClickCdState` | `index.html:12628` | 与 `__l2ApplyDownTarget`/`__l2TJBridge` 同处一个 `try{`(L12627)→`}catch(e){}`(L12825)；任一步抛异常 ⇒ **整段注册被吞跳过** |
| `__l2ApplyDownTarget` | `index.html:12720` | 同上 try 块 |
| `__l2TJBridge` | `index.html:12815` | 同上 try 块 |
| `__l2Type3HoldTest` | `index.html:12914` | `try{...}catch{}` 内注册（且依赖桥接对象，见 L12789-12804 根因注释） |
| `__l2T3Dbg` | `index.html:12860` | 在 `_type3HoldTick` **ticker 回调内**赋值，未触发时永不写 |
| `__l2ActionListState` | `index.html:14519` | `try{...}catch{}` 内，默认首页分支不注册 |
| `__l2XiaqiMoves` | `index.html:14202` | 在**落子点击回调内**赋值，未点棋盘格前 undefined 是预期 |

⇒ 与「`__l2play=function` 后仍 undefined」完全自洽；与 `BATCH17_ROOTCAUSE_CORRECTION.md`
「各出口分散在 L12400~L18000，不是某一点执行流截断，更可能在条件块/另一个函数里」一致。

### 产品出口 vs 诊断出口（决定「是否影响功能」）
| 类别 | 出口 | 证据 |
|---|---|---|
| **产品出口**（产品代码真读） | `__l2ApplyDownTarget` | `index.html:19577-19578` d36 点击写目标链 |
| | `__l2TJBridge` | `index.html:13442/13918/18627/18758/19974/20031` 产品 type3 判定 |
| | `__l2ApplyStopDrag` | `index.html:7866` `play()` 收尾调用；`BATCH17_EXIT_SURVEY.md:23` 实测 `function`、:358 D33 幂等 ✅ |
| **纯诊断出口**（仅自检/探针读） | `__l2ClickCdState`、`__l2Type3HoldTest`、`__l2T3Dbg`、`__l2ActionListState`、`__l2XiaqiMoves` | gallery_src 内除注册行外只有自检/注释引用；产品代码不读 |

⇒ **undefined 不影响产品功能**：诊断出口按条件注册是预期；产品出口由真路径调用并已验证。
⚠️ 保留边界：`BATCH17_EXIT_SURVEY.md:133` D33「状态迁移验证」仍标 ⏳ 可做 —— 出口可达已证，
但完整状态迁移行为未逐项验证，本签字不宣称它已完成。

### 其余更正的收口状态
- **D24 事实更正**（`BATCH17_D24_CORRECTION.md`）：moveCheckStep 属 type13 非 type14、
  ±10% 瞬时判定 + 每 10 帧差分累积；`l2d_selftest.js:436-480` 逐条对应（7 行 / 2 皮肤）。
  当前已由 12-11 审计改为 2 条断言 + 记录项（条数与旧文档「5/5」不同，方向一致）。
- **PROBE_READY bug**（`BATCH17_PROBE_READY_BUG.md`）：**已修** ——
  `scripts/diag/verify_stopdrag.py:103-120` 已加切 `mTabs[dataset.k==='live2d']` +
  等 `__l2play==='function'`；:29-32 端口 8778→8777。
- **D18 载荷判据待办**（`BATCH17_CRITERIA_AUDIT.md:36`）：**已闭环** ——
  `D18_RUNTIME_VERIFIED.md` audit-d18-exec 6/6 PASS（读 `__l2ClickRule.isClick`，
  边界 29 True / 30 False / 超时 False）；`D18_FINAL_VERIFIED.md` audit-d18-voice 统计版 PASS；
  `BATCH17_CRITERIA_INVENTORY.md:7-8` 已列入「已完成（真载荷+阴性）」。
- **D31/D25 type14 开放待办**（`BATCH17_D31_D25_TRUTH_CORRECTION.md`）：事实部分被
  `BATCH17_EXIT_SURVEY.md` 局部 PASS 覆盖；「补 type14 实现」仍开放 —— 真源已确认 CN 零实例，
  按 N/A 处理，不作为待修缺陷。

## 覆盖范围
本 v2 取代并覆盖以下 5 份同链文档的签字需求：
`BATCH17_AUDIT_REBUTTAL.md` / `BATCH17_ROOTCAUSE_CORRECTION.md` /
`BATCH17_RUNTIME_DIAG.md` / `BATCH17_PROGRESSIVE_REGISTRATION.md` /
`BATCH17_DIAGNOSTIC_EXITS.md`。

审核员：`audit-b17-sign`（独立读码，未采信任何旧文档定性）；结论 **PASS**。
技能: 无新增（「try 块吞异常导致整段出口没注册」属既有 6.5 纪律实例）。
