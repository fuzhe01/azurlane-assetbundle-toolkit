# V17 收尾方案：四项未闭环工作（2026-12-12）

> 前提：V16（批 1–17）已全部完成并签字，HEAD = `61167bf`（随后清理提交到 `81f65c1`/`61167bf`）。
> 本方案**不重开 V16 目标**，只处理 V16 清单之外遗留的四项。
> 执行纪律不变：每步独立审核子代理签字（PASS/NEEDS_FIX/REJECT），≤3 并发；
> 验证锁 `{model, draw, idleGroup, paramState}`，缺则 INVALID_EVIDENCE；
> 判据读载荷（core 真值 / 文件字节 / 前后差），不读状态标签。

---

## 项 1：符纸第三张保留（用户可见缺陷，最高优先级）

### 现状（已查证，不是猜测）
| 事实 | 证据 |
|---|---|
| 游戏里三张符纸播完保留 | 用户明确（2026-12-08 起多次） |
| WF-137 曾判「验证通过」 | `docs/WORKFLOWS.md` WF-137 |
| **该验证是假绿** | `verify_talisman_3clicks.py:64` 第 3 次点击后只等 **2.5 s** snap；`touch_drag8` 时长 **4.833 s** ⇒ 读数时动作未播完，p164=1 只是曲线中段值 |
| **当前数据链已断** | `Output/gallery_v2/ship_l2d_map.json` 里 `TouchDrag6/7/8` 的 `state_sets` = **None** |
| A2「state_sets 不丢」没兜住 | `build_map_state_sets.py` 认为 feiteliekaer_4 `changed=0`（白名单/源数据不匹配），未补值 |

### 根因（三层叠加）
1. **数据层**：符纸末值没进最终产物（`state_sets=None`）。
2. **验证层**：2.5 s 假绿掩盖了问题，导致后续无人复查。
3. **机制层（部分）**：全局状态属主未统一（A 方案未执行）——但**最小修复不需要做全局**。

### 方案（最小闭环，不动 A 方案全局）
**Step 1.1 诊断数据链**（只读，审核签字）
- 跑 `build_map_state_sets.py feiteliekaer_4`（预览），查为什么 changed=0：
  - 检查 `motion_chain.json` 的 `models.feiteliekaer_4.state_params` 是否含 `Param162/163/164`；
  - 检查 `interaction/feiteliekaer_4.interaction.json` 的 `clips.touch_drag6/7/8.state` 是否含末值。
- 产出：明确缺的是白名单还是源数据，给出补法。

**Step 1.2 补 state_sets 并确认落产物**（需审核）
- 修 `build_map_state_sets.py`（或补一个专用生成器）让符纸三行有：
  ```
  touch_drag6 → {"Param163": 1}
  touch_drag7 → {"Param162": 1, "Param163": 1}
  touch_drag8 → {"Param162": 1, "Param163": 1, "Param164": 1}
  ```
- `--apply` 后核对 map 里三行 `state_sets` 非 None；`deploy_gallery.py --check` 37/37。

**Step 1.3 真判据：8 秒后 core 真值**（需审核）
- 改进 `repro_talisman_after8s.py`：
  - 锁复现条件 `{model=feiteliekaer_4, draw=TouchDrag6, idleGroup=idle21, paramState=p162/p163/p164}`；
  - 点第 3 次后**等 ≥8 s**（> touch_drag8 的 4.833 s + 回落），每 1.5 s 读一次 `core.getParameterValueByIndex('Param162/163/164')`；
  - 判据：最终三次采样**全为 1**（不是动作中途值）。
- **阴性对照**：临时把三行 `state_sets` 清空（字节级备份还原），8 s 后必须有参数掉 0 ⇒ 判据有区分力。

**Step 1.4 页面侧确认**（若 1.3 仍失败才做）
- 查 `_truthStateFor` / `stateApply` 的 pin 优先级是否压过 idle 的 0 写入（符纸靠动作末值跨动作保留，idle 写 0 是正常，不能被 idle 覆盖持久值）。
- 只改必需的一处，不启动 A 方案全局重构。

**验收**：阳性 8 s 后 p162=p163=p164=1；阴性掉 0；五模型回归 p36 f0；每步审核签字。

---

## 项 2：`:707` 死代码 vs 丢寄存器（方法论缺口，不是用户可见缺陷）

### 现状
- `live2ddrag.lua:693 slot1=nil`、`:706 if slot1 then` 恒假 ⇒ 字面 `:707 setTargetValue` 永不执行。
- 但 `offsetDragX/Y` 全部 16 处用途中**写进 `parameterTargetValue` 的是 0 处**（chk-707c 实测）；
  `offset` 非零 401 行、带 `relation.map` 仅 1 行 ⇒ 若 `:707` 真死，400 行拖动行主参数全程 0 写入，与配置矛盾。
- 结论：**倾向丢寄存器**，但差铁证。

### 方案（活体拖动探针，需审核）
1. 从 401 个 offset 非零行里挑一个**几何在画面内、可点**的区（避免 pizibao_2 那类亚像素区）。
2. 派发真实 `pointerdown → pointermove(多次) → pointerup`，读 `core.getParameterValueById(param)` **前后差**。
3. 判据：拖动后参数变化（载荷），且变化量符合 `dx/offsetX` 的符号与方向。
4. **阴性对照**：把该行 `offset_x/offset_y` 临时改 0（字节备份还原），再拖一次 ⇒ 参数不动。
5. 结论落文档：若动 ⇒ `:707` 丢寄存器，`unknown(:707)` 关闭；若不动 ⇒ 真死代码，需重新审视 400 行拖动语义。

### 风险
- 可能找不到几何可点的 offset 行（画面上判定区普遍很小）⇒ 退化为「不确定，维持开放」，不强求关闭。

---

## 项 3：A 方案全局修法未执行（决策项，不是 bug）

### 现状
- `docs/PLAN_A_GLOBAL_FIX.md` 是 12-08 用户选 C→A 后的全局修法计划（4 步：motion_chain 状态属主 / interaction 交互语义 / 页面状态属主 / 验收）。
- 实际走了 V16（批 14–17 六层实现 + D 系列），**A 方案未执行**；已标注「历史方案，勿当现状」。

### 方案（二选一，需用户拍板）
| 选项 | 内容 | 代价 |
|---|---|---|
| **A（建议）正式废弃** | 把 A 方案的 4 步逐条对照 V16 实现，写明「已覆盖 / 已由别的方式解决 / 不再需要」，归档关闭 | 低，半天 |
| B 缩减版重启 | 只做 A 方案里与符纸相关的「状态属主统一」（项 1 已覆盖大部分），不做全局 | 中，1–2 天 |

**建议 A**：V16 的 H 批已经实现了大部分机制，A 方案的全局重构重复度高、风险大。项 1 已解决符纸这个具体案例。

---

## 项 4：D33 状态迁移验证 —— ✅ **已关闭**（2026-12-12，审核更正）

### 我的初判错了（审核 audit-d33-gate 三处更正）
| 我说的 | 实际 |
|---|---|
| `l2d_ignore_drag` 全库 0 例 | **不成立**：`inputs/azdata/ship_skin_template.json` 有 **4 行=1**（205015/307014/404041/702042）；`sharecfgdata/ship_skin_template.lua` **2887 次** |
| 它是 D33 的前置 | **归属错**：它在 `CheckStopDrag`(`:13459`)，对应真源 `live2d.lua:1268-1273` 的 `TriggerAction`（禁用点击与拖动响应），**不是** D33 |
| D33 不触发是设计使然 | **D33 本身已通**：`docs/D33_POSITIVE_PASS.md` 记阳性 PASS（真实 pointer、阴性 0/阳性 1、`dragging` 状态迁移） |

### 真源核对（审核给的）
`live2ddrag.lua:543-549` `isApplyStopDrag` 唯一条件是
`actionTrigger.type == DRAG_MOVE_DOWN_UP` ⇒ return false，否则 true；调用点 `:425`。
**全函数不含 `l2d_ignore_drag`**。页面 `__l2ApplyStopDrag`（`:18325-18348`）只判 type14 + had drag，未读该字段 ⇒ 移植正确。

### 结项
**D33 关闭**（已实现 + 阳性判据 PASS，与 `l2d_ignore_drag` 无关）。

### 另立：`CheckStopDrag` 缺 `__skinCfgOf` 出口（真缺陷，非 D33）
`window.__skinCfgOf` 在 `gallery_src/` **只有调用(`:13461`)与注释(`:7775`)，零定义**
⇒ `cfg` 恒 null ⇒ `CheckStopDrag` 恒 false ⇒ AGENTS 6.5 第 ⑥ 类「守卫静默恒 false」。
页面注释 `:7774-7777` 自己写明这是**有意留的缺口**（「一旦将来补了皮肤配置产物，这条会自动生效」）。
- 数据现成：`inputs/azdata/ship_skin_template.json` 有 4 行 `l2d_ignore_drag=1`。
- 修法：补一个导出产物（`ship_skin_cfg.json`：skin_id → `{l2d_ignore_drag}`）并注册
  `window.__skinCfgOf`，让 `CheckStopDrag` 对这 4 个皮肤生效。
- 影响面：4 个皮肤（205015/307014/404041/702042）播动作时会强制结束拖动；其余不变。

---

## 项 4 原始分析（保留留痕，勿当现状）

### 现状
- `__l2ApplyStopDrag` 出口可达已证（`BATCH17_EXIT_SURVEY.md:23` function、`:358` D33 幂等 ✅）。
- 但完整状态迁移（`_active` true→false、`parameterToStart` 设置、`offsetDragTarget` 固定）仍标 ⏳。

### 方案（需审核）
1. 真源 `live2ddrag.lua:256-280` `stopDrag` 逐字读，列出 4–6 个可观测状态迁移点。
2. 页面找对应出口（若无则加只读出口，需 DoD 6.5 真调用）。
3. 验证脚本：真实触发一次拖动→松手，读迁移前后差。
4. 阴性对照：不拖动直接调 stopDrag ⇒ 不得产生状态迁移（真源 `if _active then` 门控）。
5. 结论：关闭 ⏳ 或明确「哪些点不可观测，记为 N/A」。

---

## 执行顺序与依赖

```
项 1（符纸）  ← 最高优先，用户可见，且能复用项 2 的探针手法
     ↓
项 2（:707）  ← 与项 1 共用「真实拖动探针」基础设施
     ↓
项 4（D33）   ← 共用同一套出口读取
     ↓
项 3（A 方案决策） ← 可并行，只需用户拍板
```

**预计**：项 1 约 1 天（含 3 轮审核），项 2 约半天，项 4 约半天，项 3 半天。

## 用户决议（2026-12-12，经项 1.0 审计后更新）

- **项 1：完成阶段 B（真源数据流消费）** —— 用户改选前者。
  ⚠️ 不再按 A 方案做全局状态属主统一，也不再补 state_sets —— 项 1.0 审计已证明
  真源数据 `l2d_behavior/<model>.json` 里的 `stateParams` 早就记着符纸属主与末值
  （`Param162/163/164 writtenBy=touch_drag6/7/8 endValues=1.0 reason=idle 写 0 需跨动作保留`），
  但页面 `index.html:3396` 明确标注「阶段 A：只读不消费」(`__l2UseBehavior !== 1`)。
  ⇒ **真正的最小根治 = 完成阶段 B（页面双读，l2d_behavior 优先，旧数据兜底，证零回归）**。
- **项 3：A 方案正式废弃** —— 文档已标注废弃（`docs/PLAN_A_GLOBAL_FIX.md`）。
  A 方案的「全局状态属主统一」不再执行；其思想由**真源数据流 stateParams** 以数据形式承载。

### 项 1' 执行分解（阶段 B，每步审核签字）

1. **1'.0 审计**（已完成，2026-12-12）：阶段 B **部分已实现**——
   `index.html:3507-3541` 的 `STATE_TOGGLES` 已支持 `?beh=1` 走 behavior 数据；
   `l2d_hud_data.js:489/525` 也读了 `beh.stateParams`，但**只用于 HUD 展示**。
   真正裂口在 `index.html:5113`：实际写入链的 `stateParams` Set 来自 `motion_chain.json`
   的 `state_params`（不含符纸持久语义），而正确的 `l2d_behavior.stateParams`
   （`Param162/163/164 endValues=1 reason=idle写0需保留`）只到 HUD，**没到写链**。
   ⇒ 阶段 B 剩余工作 = 让**写链**消费 behavior stateParams。
2. **1'.1 页面双读**：在 `index.html:5113` 构造 stateParams 处改为
   `l2d_behavior.stateParams`（优先）→ `motion_chain.state_params`（兜底）；
   并让 `actionStatePins` 的 `_truth` 从 behavior 的 `endValues` 取值（待 audit-v17-b-point 确认最小改动点）。
   ⚠️ 默认开关 `__l2UseBehavior` 阶段 B 应对**符纸参数**启用（或 borne 子集白名单），
   不一次性全模型切换，以证零回归。
3. **1'.2 真判据**：8 秒后 core 三值全 1（不是动作中途值）；阴性对照：
   临时把真源 stateParams 的符纸 endValues 改 0（字节备份还原）⇒ 8 秒后必掉 0。
4. **1'.3 零回归**：3 个对照模型抽查（无 stateParams 差异的模型行为不变）；
   批 1-13 自检 11/13 不变；deploy --check 37/37。
5. **1'.4 文档**：把 `PLAN_SINGLE_SOURCE_L2D.md` 阶段 A 状态改成阶段 B 已完成（带判据）。

### 项 3 归档动作（已完成）
`docs/PLAN_A_GLOBAL_FIX.md` 头部已加「正式废弃」标注，不再作为独立待办。

按「每步审核签字」纪律推进，不一次性全改。

---

# V17-b：符纸重播 + 全局检验能力补强（2026-12-12 第二轮）

## 一、符纸「快速点击重播」的完整定位

### 用户结论（2026-12-12 目视）
> 游戏里贴第三张符纸的动作可以**快速点击该判定区**打断并重播；
> 我们的画廊未实现；**SIREN 也没还原**这一点。

### 真源依据
`live2ddrag.lua:1417-1420`（`checkClickAction` 的 `firstStop` 分支）：
```lua
if slot0.actionTrigger.focus == 1 and slot0.l2dIsPlaying then
    if slot0.l2dPlayActionName == slot0.actionTrigger.action then
        slot0.clickTriggerTime = Time.realtimeSinceStartup + 0.1   -- 允许重播
```
数据：`feiteliekaer_4/TouchDrag8` 有 `focus=1, down=1`（6/7 都没有）。
页面 `:18627-18631` 早已逐字实现这个判断。

### 障碍 ①：库的 `MotionState.reserve` 硬拒同组同 index —— **已修**
库 `pixi-live2d-display-cubism4-patched.js` 的 `reserve()` 第一句：
```js
if (group === this.currentGroup && index === this.currentIndex) {
    logger.log(this.tag, 'Motion is already playing.');
    return false;          // ← 播放中重播被硬拒
}
```
修法：`play()` 检测 `window.__l2ForceReplay`（`clickArmed` 置位）走
`mm._startMotion(motion, cb)` 直调绕过 reserve。
只读探针证实：`_startTimeSeconds 11.1352 → 12.6616`（真重播）、`_motions` 仍为 1。

### 障碍 ②：点第三张命中的是 TouchDrag6，不是 TouchDrag8 —— **待修（手头任务）**
实测（`diag_clickarmed`）：
```
am6: {action:'touch_drag6', focus:false, down:false}   ← 实际命中的区
am8: {action:'touch_drag8', focus:true,  down:true}    ← 有 focus 的区
stateAtRetrigger: cg='touch_drag8', forceReplay=null   ← 未走重播分支
```
符纸三张**共用屏幕位置**（真源「逐层出现」：上一张点完把下一张移入画布），
7/8 的 drawable 在画布外（y=-526/-586）⇒ 只能点到 6 的位置。

### C# 反汇编确认（本轮新增，`scripts/diag/disasm_il2cpp.py`）
`Live2dChar.GetDragPart()` @ RVA `0x3B83482`（**x86_64** 版 so，模拟器架构）：
```
① call Raycast 得命中数 eax；若 <=0 ⇒ 返回 0
② 循环每个命中：
   [this+0xD0] = hitResults 数组
   [hitResults[i]] → 取 drawable 名字
   [this+0xB8] = DragParts 数组
   DragParts.IndexOf(name) → index
   返回 max(index + 1)
```
**⇒ 它用射线检测命中的「当前可见 drawable」名字，在 DragParts 里查序号，
   返回序号最大的那个。不是按几何位置取区名。**

⇒ 游戏侧点第三张时 `GetDragPart()` 返回的是 **TouchDrag8**（可见的那张），
   ⇒ `focus=1` 生效 ⇒ 允许重播。

### 修法（手头任务）
`__L2_LOCALHITALL` 当前按几何命中返回所有区名；应改为
**几何命中后过滤掉不可见的 drawable**（`core.getDrawableDynamicFlagIsVisible(idx)`）。
⇒ 三张符纸只有当前那张 `vis=true` ⇒ 命中 TouchDrag8 ⇒ `focus=1` 生效。

⚠️ 影响面：所有 3934 行。必须：
1. ~~只读探针：对比「几何命中」vs「几何命中+可见性过滤」在 3-5 个模型上的差异~~
   ✅ **已否证**（2026-12-13，§674）：反汇编 `GetDragPart` @0x3B83482 →
   `CubismRaycaster.Raycast` @0x59DFC6E → `RaycastDrawable` @0x59DFFB8，
   全程只有 `Behaviour.enabled` + 几何射线-三角形相交，**没有可见性/alpha 判断**。
   现有 `hitAll`（几何四边形）与真源等价，**不需要加过滤**。
2. 确认不破坏现有可达性普查（3934 行 / 24 不可达）
3. 阴性对照（关掉过滤 ⇒ 回到 TouchDrag6）
4. 只对「同位置多 drawable」的场景启用（保守），或全局启用但先证零回归

---

## 二、全局检验能力补强（修正版补法）

### 三条依据的权威度（排序，不可颠倒）
| 级别 | 依据 | 能回答 | 状态 |
|---|---|---|---|
| **A** | 游戏实测（用户目视 / 录屏） | 「游戏里应该是什么样」 | 需用户参与 |
| **B** | 真源 Lua + C# dump | 「机制应该怎么实现」 | **本轮开始补** |
| **C** | 一致性自检（自己和自己比） | 「我改坏了没」 | 已有 |

**之前只做了 C。** V16 的「缺 1 游戏行为基准」做成了自己和自己比（`golden_aerbien_3_*.json`
是画廊自己跑的），只能答「变没变」，答不了「对不对」。

### 补法（P0 → P3，每步审核签字）

| 优先级 | 做什么 | 状态 |
|---|---|---|
| **P0-a** | 移植 `disasm.js` → `scripts/diag/disasm_il2cpp.py`（capstone） | ✅ **已完成** |
| **P0-b** | 反汇编 `Live2dChar` 全部方法，产出行为规格 | ⏳ 待做（`GetDragPart` 已读） |
| **P0-c** | 符纸重播障碍②：`LOCALHITALL` 加可见性过滤 | ✅ **已否证**（§674：`GetDragPart` 反汇编无可见性判断，现有几何判定与真源等价） |
| **P1-a** | 移植 `diff.mjs` 的「写入者归属」能力 | ⏳ |
| **P1-b** | 建「症状清单」：每条 = 游戏现象 + 真源行号 + 判据 | ⏳ |
| **P2** | 扩 `l2d_sim_selftest.js` 到 SIREN `test_dragmachine.mjs` 覆盖度 | ⏳ |
| **P3** | 环闭合类结构测试（照 `test_ladder_loop.mjs` 思路，但结构从真源读） | ⏳ |

### 关于 SIREN 的边界（用户澄清，重要）
- ❌ **SIREN 不是行为权威**：它也没还原符纸重播，且只做 Live2D + 有互动的 Spine
- ✅ SIREN 是**工具与方法的金矿**：`disasm.js`（反汇编）、`diff.mjs`（参数差分+写入者归属）、
  `suite.mjs`（断言框架）、`fakes.mjs`（假模型）、`test_dragmachine.mjs`（合成配置驱动的单测形态）
- ⇒ 复用的是**工具形态**，不是它的**行为结论**

### 执行纪律（不变）
- 每步独立审核子代理签字（PASS / NEEDS_FIX / REJECT），≤3 并发
- 判据读载荷（core 真值 / 文件字节 / 前后差），不读状态标签
- 阴性对照 = 把缺陷改回去，判据必须变红
- 锁复现条件 `{model, draw, idleGroup, paramState}`
- 每步 commit + 文档 + 审核签字

---

## V17-c：D33 stopDrag 顺序缺陷（2026-12-12，已定位，待实施）

### 现象
`scripts/diag/verify_d33_positive.py` **3/6 FAIL**（flaky）：拖动中播动作时
`__l2StopDragApplied` 计数不增、`dragging` 不清零。

### 根因（页面真调用诊断 + 真源逐字核对）
```
拖动后:  dragging=true  stopApplied=0
播idle:  played=true
播后:    dragging=true  stopApplied=0    ← stopDrag 从未执行
```
我们的调用顺序：
```
index.html:7620  play() 入口
:7648-7662  playing gate → return false     ← ★ 拖动中播非 idle ⇒ 在此返回
:7981        __l2ApplyStopDrag(g)             ← 永远到不了
```
真源顺序（`live2dpainting.lua:310-315`）：
```lua
if uv1(slot0, slot4, slot8 or false) then     -- uv1 = playAction（含 :240 门控）
    slot0:onListenerHandle(ON_ACTION_PLAY, {action = slot4})
    slot0:applyActiveData(slot2)               -- ← stopDrag 在这里面
```
真源 stopDrag 闭包定义在 `live2ddrag.lua:424-428`（`slot11`），
调用点 `:444`（action 分支）/`:464`（action_list 末台）/`:484`（无 action 分支）
—— **都在 `applyActiveData` 内，而 `applyActiveData` 不经 `:240` 播放门控**。

⇒ **差别不在顺序，在「stopDrag 所在的函数是否经过播放门控」**。
（我第一版推断「真源先 stopDrag 再播」是**错的**，已更正。）

### 修法（审核复核结论 = (C)）
把 `__l2ApplyStopDrag` 从 `play()` 内部（`:7981`）移到 **drag 侧派发路径**
（对应真源 `applyActiveData` 位置），使其不受 playing gate 影响。

⚠️ 落点待定（两个候选，实施前必须逐字核对「这个点是不是 drag 触发的播放」）：
- `:20859` `if(play(g)){...}` —— 注释说「拖动（位移 ≥6px）与点击走同一条播放入口」；
  但 `g` 也可能来自空白点击路径（那不是 drag 行，真源不会 stopDrag）⇒ **需先确认 `g` 的来源**。
- `:18924` `play(am.action, _forceDown ? MP.FORCE : undefined)` —— `am.down` 分支，
  是符纸的「按下即播」路径（已为符纸做过 FORCE 适配）。

### 验收（必须全过）
1. `verify_d33_positive.py` **连跑 ≥5 次全 PASS**（当前 3/6 FAIL）
2. 阴性对照：非拖动时播动作 ⇒ `__l2StopDragApplied` 仍为 0（`had` 判据在 `:18419`）
3. 门控语义不变：「动作播到一半被打断」仍被拦（`__l2PlayingGateOff` 消融对照）
4. 回归：五模型 `p36 f0` + 符纸重播判据 PASS + `verify_talisman_persist.py` PASS
5. 审核子代理签字 PASS

### 已知连带（同源，可能一并暴露）
- `:20813` `window.__l2GetTouchPart` **未注册**（注释自述）⇒ 空白点击分支的
  「是不是触摸部位」判据失效 ⇒ 退化成「不播 main_N」。属另一处缺口，未修。


---

## V17-d：参数量程钳制（2026-12-12，方案待实施）

### 现状（实测）
```
look 通道 index.html:9550-9588：v = eyeT.x × factor(30/10/1)
量程来自 prange(id, factor)  →  l2d_hud.js:65
  prange 当前用 **moc3 参数自身的 min/max**（core.getParameterMinimum/MaximumValueById）
  查不到 ⇒ 回退 [-factor, factor]（即 ±30/±10/±1）
```
⇒ 与游戏量程无关。实测越界：
```
bulaimodun_5  ParamAngleX    24.03  vs 游戏量程 [-20, 20]   ⚠️
              ParamEyeBallX   0.80  vs [-0.1, 0.1]          ⚠️（8 倍）
bunao_3       ParamAngleX    24.03  vs [-15, 15]            ⚠️
```

### 数据已就绪
`scripts/build_para_range.py` → `Output/gallery_v2/ship_para_range.json`
（94 模型 / 258 参数条目 / 8482 B，源自 `azdata_ship_skin_template.json` 的
**字典形态** `l2d_para_range`，真源 `live2dpainting.lua:170` 的 `type(x)=="table"` 只认这个）。

### 接法（最小侵入）
```
① index.html 新增 loadParaRange()：读 Output/gallery_v2/ship_para_range.json，
   按当前模型 key 取子表（{参数名: [min,max]}），挂在 window.__l2ParaRange
② l2d_hud.js 的 createHudParams 增加可选依赖 getParaRange()
   prange(id, factor) 查表顺序改为：
     查 getParaRange()[id]  →  命中 ⇒ 用它（**游戏量程**）
     否则 → moc3 min/max → 否则 [-factor, factor]（现状回退）
③ 缓存 _rangeCache 必须按「模型键」失效（切皮肤要重算）
```

### 真源依据
```
C# FixedReactRange @0x3B83D97：react 激活 ⇒ 参数钳进 [min,max]（来自 paraRanges 字段 0xE0）
live2dpainting.lua:169-175：SetParaRange(name, range) ← 皮肤配置 l2d_para_range
```

### 验收（必须全过）
1. **生效证据**：`probe_para_range_effect.py` 在 4 个抽样模型上「越界参数数」从 22 → 0
2. **阴性对照**：把 `window.__l2ParaRange` 置空 ⇒ 越界数回到 22（判据有区分力）
3. **不误伤**：没有量程数据的模型（94 之外的 206 个）行为不变（仍走 moc3 min/max）
4. **画面回归**：五模型 `p36 f0`；`feiteliekaer_4` 符纸重播判据仍 PASS
5. **审核签字 PASS**

### 风险
- `prange` 是**每个参数每次查一次**的热路径（有 `_rangeCache`），加一层查表要保证 O(1)。
- 游戏量程可能比 moc3 min/max **更窄**（如 ParanEyeBallX: 游戏 [-0.1,0.1] vs moc3 可能 [-1,1]）
  ⇒ 视觉上眼睛转动幅度会**变小**。这是**符合真源**的，但用户会看到变化，需提前说明。
