# Live2D 模块归属文档（批 15 · P1）

> 生成时间：2026-12-10
> 复现条件：`{model: n/a, draw: n/a, idleGroup: n/a, paramState: n/a}`（本文档为静态归属分析）

## 这份文档回答什么

对每个模块回答三个问题（用户目标里的「17 模块 × 三问」）：

| # | 问题 | 判据 |
|---|---|---|
| **Q1** | 对应**真源的哪一段**？ | lua 行号 / SIREN 采纳编号 / DD 行号；都没有则标「无真源引用」 |
| **Q2** | 输出**被谁消费**？ | `window.__l2Xxx` 导出 → 谁读它 |
| **Q3** | **是不是真源**（`isTrueSource`）？ | 见下方三级定义 |

### Q3 的三级定义（`isTrueSource`）

```
TRUE_SOURCE     直接读真源数据（lua / gamecfg / model3 / moc3），
                输出是该数据的**投影**，不含额外推断
DERIVED         基于真源做的**确定性计算**（公式来自真源行号），
                输入真源、输出可复现
PRESENTATION    纯展示/交互/工具，不产生新的语义结论
⚠️ 三者都不是「权威」——只有 lua 与游戏实测是权威
```

> ⚠️ **重要限定**：`isTrueSource=TRUE_SOURCE` 只表示「这一层没有加自己的推断」，
> **不表示「结果对」**。结果对不对要靠 `docs/LUA_CROSSCHECK_REAL.md` 那类独立校验。

---

## 模块清单（20 个，目标说的 17 个含在其中）

### 1. `l2d_game_constants.js` — 游戏真源常量
```
Q1 真源   SIREN camera.js:10/12/14/16 + math.js:4/5/7/9/11（S1-S8）
          另有 live2ddrag.lua:821、DD:824 直接引用
Q2 消费    l2d_hud_data.js（取景计算）、任何要算 baseK 的地方
Q3 归属    TRUE_SOURCE —— 12 个常量逐个对得上 SIREN 行号，无自创
```
**验证**：`node scripts/diag/probes/l2d_game_constants_selftest.js` → 55 项

---

### 2. `l2d_hud_data.js` — HUD 12 组数据聚合
```
Q1 真源   SIREN hud/index.js 的 ctx.hud.value + dragmachine/readouts.js
          的 hudInfo()/gateInfo()；差分组的 want 来自 motion3 Curves
          S 编号：S1/S2/S3/S11/S15
Q2 消费    l2d_hud_panel.js（全部 12 组）、__l2Hud 全局（探针）
Q3 归属    DERIVED —— 只读各处状态并组装，取景公式用 S1-S3 常量
          ⚠️ 但不产生新语义：所有数都来自 core / rows / cooling / motion3
```
**验证**：`l2d_hud_data_selftest.js` → **107 项**

---

### 3. `l2d_hud_panel.js` — HUD 可视面板
```
Q1 真源   SIREN components/hud/HudPanel.vue + groups/*.vue（S15）
Q2 消费    人（目视）
Q3 归属    PRESENTATION —— 纯展示，只读 __l2Hud，不写业务状态
```
**验证**：`l2d_hud_panel_selftest.js` → **94 项**

---

### 4. `l2d_hittest.js` — 命中判定
```
Q1 真源   SIREN src/interaction/hitTest.js（模块级对照，无逐行引用）
Q2 消费    l2d_clickresp / l2d_typejudge / l2d_slider / l2d_split
Q3 归属    DERIVED —— 几何计算（mdl.toLocal → /ppu → P2V），输入是
          drawable 顶点 + 屏幕坐标
```

---

### 5. `l2d_trigger.js` — 触发链（冷却/互斥锁）
```
Q1 真源   live2d.lua:190/196、live2ddrag.lua:305/1281/1326（6 处 lua 引用）
          + SIREN dragmachine/machineTrigger.js
Q2 消费    l2d_clickresp / l2d_typejudge / l2d_hud_data（able 组）
          导出 __l2CoolBlocked / __l2CoolMark / __l2CoolDbg
Q3 归属    TRUE_SOURCE —— 冷却时长与互斥规则逐条对 lua 行号
```

---

### 6. `l2d_relation.js` — relation 拖拽状态机
```
Q1 真源   live2ddrag.lua:907 + SIREN machineRelation.js
Q2 消费    l2d_split / l2d_hud_data（relations 组）
Q3 归属    DERIVED —— 状态机迁移规则来自 lua，但迁移实现是自写
```

---

### 7. `l2d_rows.js` — 配置行查询（只读过滤）
```
Q1 真源   live2ddrag.lua:53（Rays / 行结构）
Q2 消费   几乎所有交互模块（每帧查行）
Q3 归属    DERIVED —— 只读 KEY2ROWS_CACHE，做纯过滤，无副作用
```

---

### 8. `l2d_typejudge.js` — 点击类型判定（type1/type3）
```
Q1 真源   live2ddrag.lua:1029 + SIREN dragmachine/type1.js + type3.js
Q2 消费    l2d_clickresp
Q3 归属    DERIVED —— 资格判定规则来自 lua 行号
```

---

### 9. `l2d_motion.js` — 动作曲线纯函数
```
Q1 真源   SIREN l2d/motion/patches.js:13-40（normalizeCurveTargetOrder 同款补丁）
Q2 消费    renderLive2D（曲线排序）、l2d_hud_data（diff 组）
Q3 归属    DERIVED —— 纯函数，无状态
```

---

### 10. `l2d_target.js` — 参数目标值存储
```
Q1 真源   无直接 lua 引用（架构性模块）
Q2 消费   所有写目标值的地方（单一写入出口原则）
Q3 归属    PRESENTATION（架构工具）—— _tvStore/_tvAudit/_tvWriteN 三张表
```

---

### 11. `l2d_util.js` — 零依赖工具函数
```
Q1 真源   无（纯计算/几何）
Q2 消费   广泛（idle 变体号等）
Q3 归属    PRESENTATION（工具）
```
> ⚠️ 注意：`_idleNumOf('idle')` 返回 **1**，而 SIREN 的 `idleIndex` 初值是 **0**
> ⇒ 这是已知的语义分歧，留批 17（D35 idle 门控）用游戏实测裁决

---

### 12. `l2d_look.js` — 视线/陀螺跟随
```
Q1 真源   SIREN l2d/interaction/lookFollow.js（模块级对照）
Q2 消费   每帧（renderLive2D）
Q3 归属    DERIVED —— 每帧参数计算
```

---

### 13. `l2d_clickresp.js` — 点击响应链
```
Q1 真源   SIREN dragmachine/type1.js 的 focus/target 段 + runtime.js 的 react_pos 段
Q2 消费   renderLive2D
Q3 归属    DERIVED
```

---

### 14. `l2d_ambient.js` — 氛围层（effect 曲线/戒指/调色板/连续摆位）
```
Q1 真源   SIREN l2d/fx/ambient.js + ring.js + palette.js + runtime.js 的 carry 段
Q2 消费   renderLive2D
Q3 归属    DERIVED
```
> ⚠️ **这里就是 SIREN palette 的对应物**！之前 HUD 的 `readPalette` 返回 null 时说
> 「页面无色轴状态机」——但 `l2d_ambient.js` 的注释明确写了「调色板」。
> ⇒ **待核**：是本模块有调色板但没暴露出口，还是只是同名不同物？

---

### 15. `l2d_split.js` — 分屏线（拖动型参数互动区）
```
Q1 真源   SIREN dragmachine/machinePointer.js 的「拖动参数→反解目标值」一族
Q2 消费   renderLive2D
Q3 归属    DERIVED
```

---

### 16. `l2d_slider.js` — 滑杆型参数互动区
```
Q1 真源   SIREN interaction/slider.js
Q2 消费   renderLive2D
Q3 归属    DERIVED
```

---

### 17. `l2d_uictrl.js` — 序列播放/暂停控制
```
Q1 真源   无（页面交互状态机，非游戏语义）
Q2 消费   页面 UI
Q3 归属    PRESENTATION
```

---

### 18. `l2d_fx.js` — 触点特效（点击涟漪）
```
Q1 真源   SIREN src/l2d/fx/clickEffect.js
Q2 消费   纯 DOM
Q3 归属    PRESENTATION —— 与交互判定链无关，只依赖 __l2ClickFxOn 开关
```

---

### 19. `l2d_colorpatch.js` — Cubism 4.2 颜色补丁
```
Q1 真源   无真源（是 vendor 版本缺陷的修补）
          问题：pixi-live2d-display 0.4.0 的着色器没有 u_multiplyColor/u_screenColor
Q2 消费   vendor 渲染器（monkey-patch）
Q3 归属    PRESENTATION（兼容层）
```

---

### 20. `l2d_hud.js` — 参数读/写小工具
```
Q1 真源   无（SIREN l2d/hud/* 的对照，但只是工具）
Q2 消费   参数平滑（setParamSmooth）
Q3 归属    PRESENTATION（工具）
```
> ⚠️ **命名冲突**：与 `l2d_hud_data.js` / `l2d_hud_panel.js` 都以 `l2d_hud` 开头，
> 但这个是**参数读写工具**，那两个是**HUD 数据/面板**。新人按名索骥必踩。

---

## 汇总表

| 模块 | 行数 | Q3 归属 | 有 lua 引用 | 主要对照 SIREN |
|---|---|---|---|---|
| `l2d_game_constants` | 324 | **TRUE_SOURCE** | ✅ :821 | camera/math |
| `l2d_trigger` | 245 | **TRUE_SOURCE** | ✅ 6 处 | machineTrigger |
| `l2d_hittest` | 272 | DERIVED | — | hitTest |
| `l2d_hud_data` | 1025 | DERIVED | — | hud/index + readouts |
| `l2d_relation` | 128 | DERIVED | ✅ :907 | machineRelation |
| `l2d_rows` | 103 | DERIVED | ✅ :53 | — |
| `l2d_typejudge` | 91 | DERIVED | ✅ :1029 | type1/type3 |
| `l2d_motion` | 88 | DERIVED | — | motion/patches |
| `l2d_look` | 95 | DERIVED | — | lookFollow |
| `l2d_clickresp` | 162 | DERIVED | — | type1 + runtime |
| `l2d_ambient` | 245 | DERIVED | — | fx/ambient+ring+palette |
| `l2d_split` | 284 | DERIVED | — | machinePointer |
| `l2d_slider` | 52 | DERIVED | — | interaction/slider |
| `l2d_hud_panel` | 557 | PRESENTATION | — | HudPanel.vue |
| `l2d_target` | 80 | PRESENTATION | — | — |
| `l2d_uictrl` | 136 | PRESENTATION | — | — |
| `l2d_fx` | 117 | PRESENTATION | — | fx/clickEffect |
| `l2d_colorpatch` | 385 | PRESENTATION | — | — |
| `l2d_hud` | 85 | PRESENTATION | — | hud/* |
| `l2d_util` | 52 | PRESENTATION | — | — |

**统计**：TRUE_SOURCE **2** / DERIVED **11** / PRESENTATION **7**

---

## 三个必须记录的问题

### ✅ 问题 1（已修）：`l2d_ambient.js` **确实有**调色板，成本轮已接线

```
我最初写这份文档时判断"页面无色轴状态机"——**这是错的**。
核 l2d_ambient.js 后确认它已经有完整调色板：

  l2PaletteMount(core, modelKey)   挂载（按 touch_drag11~14 色轴 + BANZI 面板参数）
  l2PaletteTick(core)              每帧 tick
  l2PaletteCycle(axisId)           切换某个色轴
  L2PALETTE 状态对象               {axes, panelIdx, values, model}
  __l2PaletteDbg                   诊断出口（mounted/model/...）

而 index.html L14827 也早已有 getPalette: ()=>L2PALETTE，
**但从未暴露到 window** ⇒ HUD 的 readPalette 只能返回 null。

⇒ 这是本项目反复出现的「已实现但未接线」的又一例。

## 已修（2026-12-10）

① index.html 新增三个出口：
   __l2PaletteState()   返回 {axes, axisIds, panelIdx, values, model, count}
   __l2PaletteCycle(id) 转发到 l2PaletteCycle
   __l2PaletteReset()   清空 values

② l2d_hud_data.js 的 readPalette 改为读该出口，
   并补上 SIREN 的 cycle/reset 回调
   （对齐 SIREN `{...paletteRead, cycle(id), reset()}`）

③ l2d_hud_panel.js 的 renderPalette 从「未实现」改为显示真状态：
   色轴数 / 面板索引 / 模型 / 已设色轴 / 各色轴当前值

④ 自测断言同步：
   数据层 107 → 117 项（新增 cycle/reset 转发、出口抛错降级）
   面板   94 → 101 项（新增调色板真状态 6 条 + 阴性）
```

### 🟠 问题 2：`_idleNumOf('idle')` 与 SIREN 差 1

```
我们：'idle' → 1（l2d_util.js 注释写「与真源 idleIndex 命名一致」）
SIREN：idleIndex 初值 0，idleClipFor 查表 {"0":"idle","1":"idle1"}
⇒ 系统性偏移 1
⇒ 留批 17（D35 idle 门控）用游戏实测裁决
```

### 🟡 问题 3：`l2d_hud.js` 与 HUD 三兄弟命名冲突

```
l2d_hud.js       参数读写小工具（85 行）
l2d_hud_data.js  HUD 数据聚合（1025 行）
l2d_hud_panel.js HUD 可视面板（557 行）
⇒ 建议：把 l2d_hud.js 改名为 l2d_param.js（它的职责就是参数读写）
⇒ 成本：改 1 个文件名 + 1 处 script 标签 + deploy FILES + 若干引用
```

---

### 21. `l2d_drag_types.js` — 拖拽类型常量表
```
Q1 真源   live2d.lua:31-46  DRAG_*（1-16）
          live2d.lua:47-53  ON_ACTION_*（1-7）
          live2d.lua:81-84  relation_type_*（101-104）
Q2 消费   设计上供各模块取常量名替换魔法数字；
          当前实际状态是"只提供对照表，各处仍在用数字"
Q3 归属   TRUE_SOURCE —— 逐条对 lua 行号，零自创
   ⚠️ 限定：本文件是**常量表的投影**，不保证使用处已改成常量名
```
**为什么单独立文件**（批 17 教训）：D19/D20/D24/D25/D26/D30 全靠魔法数字散落在
`l2d_clickresp` / `l2d_typejudge` / `l2d_relation` 里，`if (type === 13)` 这种行
读的人必须翻 lua 才知道 13 是什么。集中一处后每个数字都有行号出处。

**未做的**：强制替换成常量名会在一次大改里引入大量回归，采用「新增代码用常量名、
旧代码逐步替换」策略。这条已登记在下方待办。

---

### 22. `l2d_selftest.js` — 页内自检
```
Q1 真源   无真源引用（本文件是**验证工具**，不是还原实现）
Q2 消费   外部 runner（scripts/diag/run_selftest_multi.py）读
          document.title 的 [SELFTEST] p<N> f<M> 摘要 + <pre id=__selftest_out> 的完整 JSON
Q3 归属   PRESENTATION —— 不产生新的语义结论，只观测与断言
```
**触发**：URL 带 `?selftest=1`。
**为什么需要它**（2026-12-10 教训）：
```
外部反复连 CDP 触发断言 ⇒ 每轮失败都要重试 ⇒ 起了 21 个 headless Edge
⇒ 每个 15~25 进程（含 SwiftShader 软渲染）⇒ CPU 被压满
⇒ 改为：页面自己跑完、结果写进 title/DOM，外部只读一次
```
**12 条断言的分组**（固定条数，palette 为 null 时记 skip 不消失）：
```
view①-⑦   取景三轴（zoom/offX/offY）的渲染侧真值与幂等 + 2 条阴性对照
palette⓪   前置：core 可读（堵 fail-open）
palette①   cycle 后 core 里该参数**真的变了**（载荷判据）
palette②   reset 后 core 里该参数**真的回到 0**
palette③   values 键数 === axisIds 长度（HUD 侧一致性，辅助）
palette④   mountedFor === skinKey
palette⑤   null 归因：只有「core 可读 且 无 BANZI/无色轴」才允许 null
```

---

## 待办（本文档产生的）

| # | 事项 | 优先级 | 状态 |
|---|---|---|---|
| 1 | 核 `l2d_ambient.js` 是否真有调色板；若有，接上 `readPalette` | 🔴 高 | **✅ 已完成**（确认真有，已接线）|
| 2 | `_idleNumOf` 的 0/1 语义分歧 → 批 17 游戏实测裁决 | 🟠 中 | ⏳ 待办 |
| 3 | `l2d_hud.js` → `l2d_param.js` 改名 | 🟡 低 | ⏳ 待办 |
| 4 | 补 `l2d_ambient` / `l2d_look` / `l2d_clickresp` 等的真源行号 | 🟡 低 | ⏳ 待办 |
| 5 | `l2d_drag_types` 的常量逐步替换各模块里的魔法数字 | 🟠 中 | ⏳ 待办（批 17 一起）|
| 6 | `l2d_selftest` 的 12 条断言：palette 只有 `wuzang_3` 走真路径，需扩样验证 | 🟠 中 | ⏳ 待办 |

---

## 复现命令

```powershell
# 重新生成模块清单（行数/头注/lua引用/导出）
py -3 .diag/_scan_modules2.py     # 若已归档，见 .diag/cleanup/orphans_*.zip

# 各模块的自测
node scripts/diag/probes/l2d_game_constants_selftest.js   # 55 项
node scripts/diag/probes/l2d_hud_data_selftest.js         # 107 项
node scripts/diag/probes/l2d_hud_panel_selftest.js        # 94 项
```