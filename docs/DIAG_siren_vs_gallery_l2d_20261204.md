# SIREN 与画廊 Live2D 实现完整对比（2026-12-04）

> 目标：逐模块对比 SIREN（`D:\azurlane-assetbundle-toolkit\.diag\ref_siren\SIREN-main`）
> 与画廊（`gallery_src/index.html`）的 Live2D 实现，找出结构性差异与缺口。
>
> 双方底座相同：**pixi-live2d-display 0.4.0 (cubism4) + pixi 6.x + live2dcubismcore 5.x**。
> 所有差异都不是"换了框架"，而是**在同一库上打补丁的方式不同**。

---

## 一、架构层面对比

| 维度 | SIREN | 画廊 | 评价 |
|---|---|---|---|
| 代码组织 | 12 个目录 / 50+ 模块（ES module） | 单文件 `index.html`（约 19000 行） | SIREN 可维护性高；画廊改一处需全局搜 |
| 状态载体 | `ctx` 对象（每皮肤重挂 = 新 ctx） | `window.__l2*` 全局 + 闭包 | SIREN 无跨皮肤污染；画廊靠显式清理 |
| 补丁安装 | `installMotionPatches(ctx)` 幂等原型级 | 内联在 `renderLive2D` 里 | SIREN 补丁单例 + `activeCtx` 跟随；画廊每模型重装一次 |
| 挂载时序 | `_mountSeq` 令牌防竞态 | `_l2seq` + `l2State.cancelled` | 等价 |

---

## 二、动作系统对比（核心差异区）

### 2.1 动作交叉渐变

| | SIREN | 画廊 |
|---|---|---|
| 做法 | 不调 `stopAllMotions`，改用 `queueManager.startMotion` | 同 |
| 补丁位置 | `Cubism4MotionManager.prototype.createMotion` | 内联 `createMotion` 包装 |
| 渐变时长 | **逐 clip 查 `fades.json`**（从 AnimatorController 提取） | 读 motion3 的 `FadeInTime`，`FadeOutTime` 强制 0 |
| 默认兜底 | `config.motionFadingDuration=300` | 无统一兜底 |

**差异点**：SIREN 的 `fades.json` 是**游戏侧真实转场时长**（系统/触摸 0.5s、新条目 0.25s、login/change_* 0s 硬切）。
画廊用 motion3 自带的 `FadeInTime`——但碧蓝的 motion3 **大多没声明**这个字段，所以实际走库缺省 1s。
⇒ **画廊的转场比游戏慢约 2~4 倍**（游戏 0.25~0.5s vs 画廊 1s）。

### 2.2 Meta.Loop 尊重

| | SIREN | 画廊 |
|---|---|---|
| 是否实现 | ✅ `createMotion` 里 `setIsLoop(true)+setIsLoopFadeIn(false)` | ✅ 同样实现（§3.3 记录） |
| 作用范围 | 所有 `Meta.Loop` 为真的 clip | **仅 idle 组**（`idleSet.has(group)`） |
| 理由 | 未特别说明 | 注释：drag/长动画虽 Loop=true 但不应循环 |

**差异点**：SIREN 对所有声明 `Meta.Loop` 的 clip 都启用循环；画廊只给 idle。
画廊的选择更保守，但**如果某个 touch 组设计成循环（如抚摸），画廊会播一次就停**。
需实测哪些组的 `Meta.Loop=true` 且预期循环。

### 2.3 idle 确定性选支

| | SIREN | 画廊 |
|---|---|---|
| 做法 | 覆写 `startRandomMotion`，idle 组按 `orch.idleIndex` 确定性取 | 有类似机制（`__l2IdleIdx`） |
| 阻塞条件 | 节点非中性（菜单摊开）时不回落 idle | 未实现 |

**差异点**：画廊未实现「状态机节点非中性时保持姿态、不回落 idle」。
游戏里摊开菜单后应保持，画廊可能立刻回 idle 导致菜单收起。

### 2.4 曲线目标排序（**画廊缺失**）

| | SIREN | 画廊 |
|---|---|---|
| 实现 | ✅ `normalizeCurveTargetOrder(data)` | ❌ 无 |
| 作用 | 曲线数组按 `Model(0) → Parameter(1) → PartOpacity(2)` 排序 | —— |

**SIREN 注释原文**：
> 内核求值循环按曲线类型顺序遍历（Model→Parameter→PartOpacity 三段各一个循环，遇类型切换即停），
> 曲线数组里目标混排时其后所有同型曲线整体失去求值

**这是画廊的真实缺口**：
如果我们的 motion3.json 里曲线未按目标分组排序，**排在类型切换之后的曲线全部不生效**。
需先验证我们的 motion3 是否已排序（导出侧可能已保证）。

---

## 三、参数与状态机对比

### 3.1 参数写入优先级

| | SIREN | 画廊 |
|---|---|---|
| 机制 | `InteractionRuntime.node`（Map）+ 有向图状态转移 | `paramExec` + 8 级优先级 |
| 优先级层 | 隐含在调用顺序 | 显式：P_COSTUME 40 / P_STATE 30 / P_REL 26 / P_REVERT 25 / P_SMOOTH 20 / P_MOUTH 18 / P_REACT 16 / P_LOOK 15 / P_BASE 10 |
| 归属校验 | 表驱动（`statePids`/`carryPids`） | §31~§33 已加 |

**画廊更强**：显式优先级 + 归属校验是画廊独有的（SIREN 靠层叠顺序，没有优先级概念）。
代价是画廊多了一层复杂度，也是 §31~§33 那些 bug 的来源。

### 3.2 状态转移（state / carry）

| | SIREN | 画廊 |
|---|---|---|
| 状态源 | `interaction.json` 的 `state`/`carry` 边 | `motion_chain.json` 的 `state_params` |
| 时机 | `trackMotionStart` / `trackMotionFinish` / `applyEnd` | `captureActionState` / `stateApply` |
| 回零边 | `_syncBoundary` 表外补全（首末均 0 的开关被剔除后的回补） | 无对应机制 |

**差异点**：SIREN 有「表外补全」——因为导出时剔除了「首末均为 0 的开关曲线」，
但那正是回零边，所以运行时要按实际驱动补回。画廊没有这层，可能导致**开关参数不复位**。

### 3.3 参数复位

| | SIREN | 画廊 |
|---|---|---|
| 机制 | `beginSmoothReset`（平滑缓动，避免瞬跳破坏渐变） | `__l2RevertTween`（P_REVERT 25） |
| 触发 | `motionStart` 监听器（后于 runtime 注册） | onUp 回弹 |
| 豁免 | 新动作驱动的参数（`loadMotionDriven`） | 同（有 dragTarget 校验） |

### 3.4 呼吸层

| | SIREN | 画廊 |
|---|---|---|
| 处理 | `model.internalModel.breath?.setParameters?.([])` 全关 | `im.breath.setParameters(need?BREATH_CFG:[])` **可配** |
| 理由 | 游戏 C# 组件无 Breath，双驱动导致姿态偏离 | 同（默认关） |

**画廊更灵活**：留了 `BREATH_CFG` 开关，但默认行为一致。

---

## 四、交互层对比

### 4.1 命中判定

| | SIREN | 画廊 |
|---|---|---|
| 位置 | `interaction/hitTest.js` | 内联 `hitAt` |
| 形状 | 三角形 raycast（Cubism 原生） | 同类 |
| 多框重叠 | 面积最小优先 | 需核实 |

### 4.2 拖拽参数机

| | SIREN | 画廊 |
|---|---|---|
| 位置 | `dragmachine/`（9 个模块，含状态机/触发器/分层） | `__l2DragTarget` + `DRAG_MAP` |
| 复杂度 | 高（有向图 + 分层 + xiaqi 小游戏） | 中 |
| 参数写入 | `readDragParameter` 从机器读 | `paramExec.put(P_REL)` |

**SIREN 明显更完整**：9 个模块构成的状态机（`machine.js`/`machineStep.js`/`machineTrigger.js`/`triggers.js`/`layers.js`/`playRoute.js`/`xiaqi.js`），
画廊是简化版。

### 4.3 提示层

| | SIREN | 画廊 |
|---|---|---|
| 实现 | `hints/`（7 模块）：**只画半透明圆点 radius 9** | **已删除**（§634） |
| 默认 | `visible = false` | 无 |
| 依据 | 不加载任何游戏 prefab | —— |

**已对齐**：画廊删掉了整层，与 SIREN 行为一致。

---

## 五、取景与渲染对比

### 5.1 取景基准

| | SIREN | 画廊 |
|---|---|---|
| 基准 | `measureScene()`：遍历所有 drawable 顶点算真实包围盒（跳过 opacity≤0.001） | `internalModel.width/height` + `baseK×z` + `ox/oy` |
| 偏移 | `mainuiShift`（游戏位移表） | `ship_l2d_shift.json` |
| 16:9 | 有（`scene.width > 2*halfW` 判断） | 有（`subRect`，`__l2Canvas16x9`） |

**SIREN 更精确**：`measureScene` 逐 drawable 求包络，能处理"巨型离屏 quad 撑爆包围盒"；
画廊用 `internalModel.width` 是**理论画布尺寸**，遇到离屏 quad 会偏。

### 5.2 渲染补丁

| | SIREN | 画廊 |
|---|---|---|
| 调色板换色 | `installColorPatch()`（per-drawable multiply/screen） | 有调色板模块（`__l2PaletteWant`） |
| 点击特效 | `clickEffect.js` / `ring.js` | 需核实 |
| 遮罩 MSAA | 无 | ✅ `l2InstallMaskMsaa`（画廊独有，4x MSAA 软化分屏硬边） |

**画廊有增强**：MSAA 遮罩软化是画廊解决 ougen_8 分屏毛刺的方案，SIREN 没有。

---

## 六、缺口汇总（按优先级）

### P0 — 真实功能缺口

| # | 缺口 | 影响 | 依据 |
|---|---|---|---|
| 1 | **曲线目标排序缺失** | 若 motion3 曲线未按 Model→Parameter→PartOpacity 排序，类型切换后的曲线**全部失效** | SIREN `normalizeCurveTargetOrder` + 注释 |
| 2 | **表外补全缺失** | 首末均 0 的开关曲线被剔除后，无回零边 ⇒ 开关参数不复位 | SIREN `_syncBoundary` |
| 3 | **节点非中性时不保持姿态** | 摊开菜单后立刻回 idle，姿态被拽回 | SIREN `startRandomMotion` 覆写 |

### P1 — 行为差异（可能可接受）

| # | 差异 | 说明 |
|---|---|---|
| 4 | 转场时长 | 画廊走库缺省 1s，游戏实际 0.25~0.5s ⇒ 观感偏慢 |
| 5 | Loop 作用范围 | 画廊只 idle 循环，SIREN 全部 Meta.Loop 循环 |
| 6 | 取景基准 | 画廊用理论尺寸，SIREN 用实测包络 ⇒ 极端模型可能偏 |

### P2 — 画廊更优的部分（无需改）

| 项 | 说明 |
|---|---|
| 参数优先级 | 显式 8 级 + 归属校验，SIREN 无 |
| 遮罩 MSAA | 画廊独有 |
| 呼吸层可配 | 画廊保留 `BREATH_CFG` |

---

## 七、下一步验证清单（先证再改）

```
□ P0-1 曲线排序：抽 5 个模型的 motion3，检查 Curves 数组的 Target 顺序是否已分组
     已分组 ⇒ 不是缺口（导出侧已保证）
     混排   ⇒ 真缺口，加 normalizeCurveTargetOrder

□ P0-2 表外补全：找「首末均 0 的开关参数」，播动作后看是否复位
     不复位 ⇒ 真缺口

□ P0-3 节点保持：找有分支的交互（如菜单类），点开后看是否被 idle 拽回

□ P1-4 转场：对比 SIREN 与画廊同一动作的转场时长（录屏或测量 fadeInTime）

□ P1-5 Loop：统计全库哪些组的 Meta.Loop=true 且非 idle

□ P1-6 取景：找有离屏 quad 的模型，对比 internalModel.width vs measureScene 包络
```

---

## 八、涉及文件

**SIREN 侧（`.diag/ref_siren/SIREN-main/`，只读）**
```
src/l2d/mount/l2dMount.js          挂载链主流程
src/l2d/motion/patches.js          ★ 动作补丁（曲线排序/Loop/渐变/idle选支）
src/interaction/runtime.js         ★ 状态机运行时
src/interaction/hitTest.js         命中判定
src/dragmachine/orchestrator.js    拖拽编排
src/l2d/camera.js                  取景
src/l2d/fx/                        调色板/点击特效/氛围层
```

**画廊侧**
```
gallery_src/index.html             单文件，关键段：
  L4680-4760   createMotion 补丁（Loop / fade）
  L4810-4840   breath 控制
  L12300-12400 氛围层曲线
  paramExec / stateApply / hitAt
```

---

## 九、P0-1 实测与修复（2026-12-04 当日完成）

### 全库审计结果（不是抽样，是 8270 个 motion3 全量）

```
全库 motion3 文件:        8270
未按 Target 排序:         1808  (21.9%)
受影响模型:               167 / 264
其中 idle 类未排序:       79 个模型   ← 影响最直接（待机时就在丢曲线）
```

**最严重的模型**（未排序文件数）：
```
gaoxiong_7    88 个        gezi_2        57 个
kebensi_2     49 个        shuixinghao_2 40 个
pizibao_2     36 个        longwu_2      31 个
shi_3         31 个        meiyinci_3    23 个
```

**Target 组合分布**（说明切换点在哪）：
```
Model + Parameter              705 个
Model + Parameter + PartOpacity 1037 个   ← PartOpacity 全在末尾，切换后全丢
Parameter + PartOpacity          66 个
```

### 这意味着什么

Cubism 内核求值循环是**三段各一个循环**（Model → Parameter → PartOpacity），
**遇类型切换即停**。以 `Model + Parameter + PartOpacity` 混排为例：

```
[Model, Model, Parameter, Parameter, ..., Model, Parameter, PartOpacity]
                                     ↑
                            这里再次遇到 Model ⇒ 之后的 Parameter/PartOpacity 全部不参与求值
```

⇒ **动作看起来在播，但部分部件纹丝不动**，尤其换装/显隐类（PartOpacity）。
这就是为什么有些模型"动得对"、有些"动了一半"——一直没人发现。

### 修复（已在画廊实施并验证）

`gallery_src/index.html` 的 `createMotion` 补丁里，**在交给 vendor 解析之前**排序：

```js
const TARGET_ORDER={Model:0,Parameter:1,PartOpacity:2};
const normalizeCurveTargetOrder=(data)=>{
  const curves=data&&data.Curves;
  if(!curves||!curves.length) return data;
  let lastRank=-1, needSort=false;
  for(const curve of curves){
    const rank=TARGET_ORDER[curve.Target]!==undefined?TARGET_ORDER[curve.Target]:TARGET_ORDER.Parameter;
    if(rank<lastRank){ needSort=true; break; }
    lastRank=rank;
  }
  if(!needSort) return data;              // 已分组 ⇒ 原样返回，不动数据
  const sorted=[...curves].sort(/* 按 rank 稳定排序 */);
  data.Curves=sorted;
  if(Array.isArray(data.Meta&&data.Meta.Curves)) data.Meta.Curves=sorted;  // 镜像同步
  return data;
};
mm.createMotion=(json,group,def)=>origCreateMotion(normalizeCurveTargetOrder(json),group,def);
```

⚠️ **`Meta.Curves` 必须同步替换**：它是 `Curves` 的镜像数组，只改一个会导致文件内两份表不一致。

### 判据（实测，非推断）

```
① 代码路径走通：window.__l2CurveReorderCount() = 1（首次加载 idle 时触发）
② 按需触发：播 login（该文件未排序）后计数 1 → 2
③ 已排序文件不动：播 main_1 / mail / mission（sorted=True）计数不增
④ 窗口 visible + rAF 91/1.5s（仪器可用，排除 §30 节流假象）
⑤ 当前组确认：state.currentGroup = "login"（真的在播）
```

### 剩余待办

```
□ 导出侧根治：在 build/export 阶段就排序（运行期排序只是兜底，
  每模型每次加载都要扫一遍数组，267 模型全量首载有成本）
□ P0-2 表外补全（_syncBoundary 对应的机制）尚未核查
□ P0-3 节点非中性保持姿态尚未核查
```

---

## 十、P0-2 / P0-3 核查结论（2026-12-04）

> 按 §39 的四分类法（A 真缺口 / B 架构差异 / C 输入不存在 / D 语义已表达）逐条判定。
> **结论：两条都不是我们的缺口。**

### P0-2「表外补全」→ D 类（语义已表达，且我们根本没有那个前提）

**SIREN 为什么需要它**（`interaction/runtime.js:181`）：
```
SIREN 的导出侧**剔除**了「首末值均为 0 的开关曲线**
（原文：extract.js clipBoundaryState / constantKeys / boundarySwitchLike）
理由：「节点学不到回零边」
⇒ 剔除后就没有回零边了 ⇒ 必须用 _syncBoundary 在运行时按 clip 实际边界补回来
```
也就是说：**`_syncBoundary` 是在补 SIREN 自己制造的缺口。**

**我们的实测（关键否证）**：
```
抽样 20 个 motion3：Parameter 曲线 6703 条
其中「首末均为 0」的 4430 条 —— 66.1% 全部保留
⇒ 我们**没有剔除**这类曲线
```

**判定**：既然没剔除，「切动作时曲线自然把参数写回 0」这条回零边天然存在，
`_syncBoundary` 要解决的问题在我们这里**不存在**。
再叠加我们已有的 `state_params`（`source: nonzero_end` 只收末值非 0 的）
和 `stateApply` 消费机制，语义已完整表达。

⇒ **不实现。** 硬实现会引入「补一次已经是 0 的值」这种空转代码。

⚠️ 但要留一个醒：**如果将来导出侧为了瘦身开始剔除首末均 0 曲线，
届时必须同时实现补账机制**。这条联动关系已记在这里。

### P0-3「节点非中性保持姿态」→ B 类（架构差异）

**SIREN 的做法**（`patches.js:110-130`）：
```
覆写 startRandomMotion：节点非中性（菜单摊开等状态残留）期间**不回落 idle**，
保持最后一帧姿态，直到分支由后续手势收尾
```
前提是它有 `orch.idleIndex` + 有向图节点状态。

**我们的做法**：
```
单一回落出口 _fallbackOnce()（index.html:4468）
  ① 选组判据 = action_trigger_active.idle → animDispatch（不猜）
  ② _fbFor 保证一个动作只回落一次（结构上消除竞争）
  ③ 选组基于 lastGroup（页面请求的动作），回落内部不回写
  ④ pose_keep 与回落同处写，命中才写
回落目标由 anim_state.json 的 ActionId/idle=N 指定（L2078/4498）
```

**判定**：我们用的是**「动作→目标 idle 的显式映射」**（数据驱动），
SIREN 用的是**「有向图节点状态 + 条件拦截」**（状态机驱动）。
两种路径表达的是同一个产品语义（播完回哪支待机），只是机制不同。

⇒ **不实现 SIREN 那套。** 我们的映射表更直接可查，且已覆盖实际需求；
引入有向图会与现有 `paramExec` 优先级体系打架（§31~§33 的教训）。

### 汇总

| 项 | 判定 | 依据 |
|---|---|---|
| P0-1 曲线目标排序 | **A 真缺口** | 全库 21.9% 未排序，已修（§九） |
| P0-2 表外补全 | **D 语义已表达** | 我们保留首末均0曲线（66.1%），前提不存在 |
| P0-3 节点保持姿态 | **B 架构差异** | 我们用 anim_state 显式映射，SIREN 用有向图 |

### 唯一留下的联动风险
```
导出侧若开始剔除「首末均 0 曲线」⇒ 必须同时实现补账
否则开关参数不复位（SIREN 正是先剔除后补账，两步缺一不可）
```

