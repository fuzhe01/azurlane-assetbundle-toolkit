# 批 1-3 补审签字全记录（2026-12-12）

来源：`PROJECT_STATUS.md §2.27` 的详细流水外迁（WF-39 体量红线：≤460 行）。

## 批 1：`docs/SIREN_ADOPTIONS.md`（234→192 行）

### 审核链
| 轮 | 子代理 | 结论 | 核心问题 |
|---|---|---|---|
| 1 | `audit-batch1` | NEEDS_FIX | S2 假依据 / 1334 数字错 / D 表过期 / 标题矛盾 |
| 2 | `audit-batch1-r2` | NEEDS_FIX | S2 只修了位置、没修语义解释 |
| 3 | `audit-batch1-r3` | PASS | S2 语义改正后终核通过 |

### 四项修复（逐条独立核实）

**① 标题**（:19）：「S1-S8 ✅ 已确认」→「S1 ⚠️ 待实测；S2-S8 见各行状态」（S1 已 12-10 降级）。

**② S2 依据**（:60）—— 本轮最有价值的一条：
- 我第一版写：`live2dpainting.lua:119 ... and Vector3(52,52,52)`，offset 不足 4 元素时短路到 52。
- r1 审核员说「假依据，去 `view/newmain/` 找」——**位置判断错**（原文确在 `view/ship/live2dpainting.lua:119`）。
- r2 审核员给出**语义分析**：Lua `A and B and Vector3(52,52,52)`，A/B 两括号都是 truthy
  （`true` 或 `Vector3`），⇒ **恒返回 52**，「不足 4 元素短路」不是条件分支。
- 我独立核实项目自己的 `scripts/diag/verify_l1_offset_scale.py:9-19`：早已证明该反编译
  `and` 链语义失真，数据侧 `ship_l2d_shift.by_model` 2715 条中 **2662=52 / 53 非 52**
  （如 60.0/82.0/26.8）⇒ 真实语义「有配置 `slot2[4]`/`slot3[4]` 用配置，无则 52」。
- 实跑该脚本：`pass 6 / fail 0 / EXIT=0`。
- ⇒ 最终依据列改为数据侧交叉校验表述，并保留「一度误读字面 and 链 / 审核员位置判断错」
  的可追溯说明。

**③ 1334 数字**（:39 / :45）：
- 精确赋值 `= 1334`：文档 9 文件/26 行 ⇒ 实测 **10 文件/27 行**
  （多出 `framework/tolua/system/injection/injectionbridgeinfo.lua:6130 LoadBackgroundFolder = 1334`；
  排除 framework/tolua 后仍 9/26）。raw 112/1653 与词边界 17/81 原本属实，未改。
- 引文：原写「同文件 :160」⇒ 错（`valentineqtegameconst.lua` 仅 89 行）；
  真身在 `view/activity/valentineqtegame/valentineqtegamepage.lua:160`。

**④ D 表**（:165-180）全面刷新（此前停留在 12-09，把已实现项全标 ❌）：
| D 编号 | 旧 | 新 | 依据 |
|---|---|---|---|
| D4 | ❌ | ⚠️ | `MECHANISM_PARITY.md:55` nearest 已实现，显式 type 偏离 |
| D18 | ❌ | ✅ | `l2d_game_constants.js:88/94` CLICK_RADIUS=30 / CLICK_TIME=0.5；PARITY:57 verify_l4_click 8/8 |
| D19 | ❌ | ✅ | `PROJECT_STATUS.md:270` 实现本已正确，补判据 |
| D20 | ❌ | ✅ | `:271` dt8Down + onUp/onCancel |
| D21 | ❌ | ✅ | `BATCH17_SURVEY.md:64` + 真页面验证 |
| D24 | ❌ | ✅ | `PROJECT_STATUS.md:272` qiye_10 6 行可判 |
| D26 | ❌ | ✅ | `:273` `if(!am)` 直通 + type16 重定向 |
| D27 | ❌ | ⚠️ | PARITY:57 `{fire,deferMs}`+`downFired` 等价表达，非逐字 port |
| D30 | ❌ | ✅ | `:269` 修 3 真缺陷 |
| D32 | ❌ | N/A | `:267` `const.lua:350 L2D_USE_RANDOM_ATTI=false` |
| D33 | ❌ | ✅ | `BATCH17_SURVEY.md:72` + 真页面验证 |
| D35 | ⚠️ | ⚠️ | 与 `:294` 数据链 PASS / 运行时待验一致，保持 |

## 批 2：`scripts/verify_pipeline_sync.py`（`audit-batch2-3` PASS）

- 实跑 exit=1，汇总「孤儿生成器 21（真 0，豁免 21）｜配置不在管道 0｜配置无写入点 0｜.diag 依赖 59 行」。
- 21 条 `EXEMPT_ORPHANS` 每条带理由（`:322-349`：9 调参 + 6 文档 + 6 手工），与实跑列表一一对应。
- exit=1 的唯一来源是 `diag_dependencies=59`（`:921-925`），其余三项均 0。
- `docs/FIX_selfcheck_falsegreen.md:28` 标注为「已知限制，非本批产物」；自检判据已改为
  `rc==0 and not '有缺口需补'`（不再恒 True）。
- ⇒ ❌ 是**如实记录已知限制**，不是漏修 bug，不强求改绿。

## 批 3：`docs/GALLERY_CONFIG_CONTRACT.md`（同上 PASS）

- 359 行 / 14028 B；15 个 JSON 总览表 + 逐个契约 + 依赖图 + 拆分计划 + 补齐清单。
- 自检 ✅；审核独立统计 .json 引用 95 处（自检报 93，口径差异，不阻塞）。
- 非阻塞观察：`:33` 写「14/15（skin_voice 未接）」与 `:69` 写「15/15」口径矛盾；
  实跑 skin_voice 为「✅ 在管道」，支持 15/15；矛盾只在历史快照注释，不影响契约主体。

## 自检修（`scripts/diag/audit_b1to13_selfcheck.py`）

当前 **11/13**。批 1（S1 来自 SIREN 非真源）/ 批 2（exit=1）判 ❌ 均为如实记录已知限制；
其余 11 项 ✅。
