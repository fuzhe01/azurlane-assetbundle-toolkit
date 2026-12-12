# SIREN 采纳清单（来源标记表）

> 建立于 2026-12-09。用途：**记录每一条从 SIREN 采纳的内容及其出处**，
> 以后若发现 SIREN 与游戏真源冲突，能立刻知道「这条是从哪抄的、当时依据是什么」。
>
> **铁律**：SIREN 不是权威。用户明确纠正过「d27=1 点左 SIREN 无反应、游戏有反应」。
> 每条采纳都必须有「真源依据」或「待游戏实测」的标注。

## 状态图例

| 标记 | 含义 |
|---|---|
| ✅ 已确认 | 有真源依据，可直接采纳 |
| ⚠️ 待验证 | SIREN 说如此，但真源未确认，需游戏实测 |
| 🔬 观察项 | 仅供参照，不直接采纳 |

---

## S1-S8：构图公式与真源常量（S1 ⚠️ 待实测；S2-S8 见各行状态）

SIREN 的 `src/l2d/camera.js` 与 `src/dragmachine/math.js` 已经解出了
`LIVE2D_GOAL.md §四` 里 U1/U2/U5 三条「明确不知道的事」。

| 编号 | 内容 | SIREN 出处 | 真源依据 | 状态 |
|---|---|---|---|---|
| **S1** | `LIVE2D_UI_WIDTH = 1334` （母港 UI 设计分辨率宽 pt，按宽适配） | `src/l2d/camera.js:10` | `mainlive2dpainting.lua` 半身像轮询屏幕尺寸重算 ⇒ 只有按宽适配才需要 | ⚠️ |

> ⚠️ **2026-12-10 审核降级：S1 的 1334 无 lua 依据**
> ```
> 文档原写「真源依据 = mainlive2dpainting.lua 半身像轮询屏幕尺寸重算
>   ⇒ 只有按宽适配才需要」，但这只能推出「必须按宽适配」，
>   **推不出 1334 这个数值**。
> 在 `D:\AzurLaneLuaScripts\CN` 里搜 `1334`（**口径很重要，2026-12-10 审核更正**）：
>
> | 口径 | 文件数 | 行数 | 说明 |
> |---|---|---|---|
> | raw 子串 `1334` | 112 | 1653 | 含 `11334`/`13340` 等数字噪声，**不能用** |
> | 词边界精确匹配 | 17 | 81 | **正确口径** |
> | 精确赋值 `= 1334` | 10 | 27 | 最严格（2026-12-12 补审实测；多出的是 `framework/tolua/system/injection/injectionbridgeinfo.lua:6130 LoadBackgroundFolder = 1334,`。排除 framework/tolua 后为 9/26） |
>
> **81 行精确命中里有 1 处是 UI 布局尺寸**：
> ```
> view\activity\valentineqtegame\valentineqtegameconst.lua:8
>   slot0.SLIDEWAY_WIDTH = 1334
> `view\activity\valentineqtegame\valentineqtegamepage.lua:160`  slideWay.sizeDelta = Vector2(SLIDEWAY_WIDTH, ...)   -- 证实是 UI 尺寸（2026-12-12 补审更正：此句不在 const.lua 里，const.lua 仅 89 行）
> ```
> ⇒ 但那是**情人节活动小游戏的滑条宽度**，不是母港 UI 设计宽
> ⇒ 「推不出母港设计宽 = 1334」这个**结论仍成立**，
>    但原文「没有一处是 UI 设计宽度」这个**依据是假的**，必须换掉
>
> ⇒ **1334 来自 SIREN 源码，真源无法独立验证。**
> ⇒ 按本文档自己的铁律（「每条采纳都必须有真源依据或待游戏实测」），
>   此条已降为 ⚠️ 待游戏实测。
>
> **反证方式**：需游戏 prefab 或 UI 配置，本机都没有；
> 或游戏内截图量「母港 UI 参考宽」。
> **影响**：S1 影响所有取景计算（scale/offset）。若 1334 有误，
>        取景会整体偏。但当前与 SIREN 一致，至少两边同错或同对。

| **S2** | `LIVE2D_ROOT_SCALE = 52`（`live2d_offset[4]` 缺省时的根缩放） | `camera.js:12` | ⚠️ **真源依据靠数据侧交叉校验，不靠反编译 and 链字面**：`view/ship/live2dpainting.lua:119` 的 `... and Vector3(52, 52, 52)` 按字面 Lua 语义**恒返回 52**（A/B 两括号皆 truthy，非条件分支）；`scripts/diag/verify_l1_offset_scale.py` 已证该反编译链语义失真 —— 数据侧 `ship_l2d_shift.by_model` 2715 条中 **2662=52（缺省）/ 53 非 52（配置生效，如 60.0/82.0/26.8）** ⇒ 真实语义「有配置 `slot2[4]`/`slot3[4]` 用配置，无则 52」（2026-12-12 二次补审更正：我一度把字面 and 链当「不足4元素短路到52」的依据，是误读；上一轮审核员位置判断错——原文确在 `view/ship/`——但「假依据」实质判断对） | ✅ |
| **S3** | `MELLOW_FALLBACK_SHIFT_X = 145`（`MainPaintingView.MESH_POSITION_X_OFFSET`） | `camera.js:14` | mellow 主题容器位移 | ✅ |
| **S4** | `HALF_BODY_PAINTINGS`（`MainPaintingShift.IsLimitYPos` 半身像老皮肤名单） | `camera.js:16` | 半身公式覆盖容器 y | ✅ |
| **S5** | `CLICK_RADIUS = 30`（位移 < 30px 才算点击） | `math.js:4` | `live2ddrag.lua checkClickAction` | ✅ |
| **S6** | `CLICK_TIME = 0.5`（时长 < 0.5s 才算点击） | `math.js:5` | 同上 | ✅ |
| **S7** | `CLICK_CONFIRM = 0.1`（松手判定成功后 0.1s 才触发） | `math.js:7` | `clickTriggerTime` | ✅ |
| **S8** | `VALUE_EPS = 0.05`（与目标差 < 0.05 直接贴合） | `math.js:9` | `updateParameterValue` | ✅ |

### S8b：SMOOTH_RATE（重要，解释手感差异）

```
SIREN math.js:11
  export const SMOOTH_RATE = (fixedDeltaTime 0.02) * 30 = 0.6 每秒

含义：游戏端 stepParameter 挂 30Hz 定时器，平滑进度每 tick 只走 0.02s
⇒ 配置 100ms 的平滑实际耗时约 167ms（1.67× 拉伸）
⇒ 这就是拖拽阻尼感的来源

我们现状：按 smooth 配置值直接算时长 ⇒ 手感偏快
```

状态：✅（`live2ddrag.lua DD:824` 有明确依据）

### 完整取景公式（S1-S4 组合）

```js
// 常量
LIVE2D_UI_WIDTH   = 1334
LIVE2D_ROOT_SCALE = 52
MELLOW_SHIFT_X    = 145

// 计算
rootScale = l2dOffset[3] ?? 52
pxPerPt   = canvasinfo.PixelsPerUnit / rootScale
shiftX    = mainuiShift ? l2d_shift[0] - 145 : 0
shiftY    = mainuiShift ? l2d_shift[1] - 10  : -10

// 半身像皮肤覆盖
if (HALF_BODY.has(painting)) {
  shiftY = -10 - (1334 * viewH / viewW) / 2 + 325
}

scale = viewW / (1334 * pxPerPt) * fill * zoom
model.position = (
  viewW/2 - (internal.width/2  - (l2dOffset[0]+shiftX)*pxPerPt) * scale + offX*viewW,
  viewH/2 - (internal.height/2 + (l2dOffset[1]+shiftY)*pxPerPt) * scale + offY*viewH
)
```

---

## S9-S10：⚠️ 待验证（SIREN 独有说法，真源未确认）

| 编号 | 内容 | SIREN 出处 | 真源依据 | 状态 |
|---|---|---|---|---|
| **S9** | **参数写入不做量程钳制**：游戏自研运行时把曲线原值直写核心参数数组，越出 moc3 量程的曲线值是合法姿态。Cubism 官方 Web 框架 `setParameterValueByIndex` 写值前把值钳进量程，**与游戏本体语义相反**，移植端需要在动作库补丁层去钳位对齐 | `docs/azurlane.md §12` | ⚠️ 自研运行时语义，需游戏实测 | ⚠️ |
| **S10** | **关键形态分支吸附**（moc3 v5 + Cubism Core 5.1 实测）：分支开关参数的值发生一次变化后，绑定网格会切入另一关键形态分支并跨帧保持，**把参数复位也不解吸，只有重建模型才回到初始分支** | `docs/azurlane.md §12` | ⚠️ SIREN 实测，需独立复现 | ⚠️ |

**S10 的潜在价值最高**：可能是「判定区8第四次不重播+抖动」的深层原因
（若网格已切到另一分支，参数复位也回不去 ⇒ 视觉上像"卡住"）。

---

## S11-S15：测试基础设施（✅ 已确认可用）

SIREN 的 `scripts/tests/helpers/` 有 11 个基础设施，
其中三个直接解决本项目「读数不可复现 / 手工比对 / 依赖真浏览器」的痛点。

| 编号 | 内容 | SIREN 出处 | 解决我们什么问题 | 状态 |
|---|---|---|---|---|
| **S11** | **`clock.mjs`** 可控单调时钟（场景/点击窗/采样共用同一时间轴） | `tests/helpers/clock.mjs` (0.8KB) | 帧率波动导致读数不可复现（今晚多次遇到） | ✅ |
| **S12** | **`trace.mjs`** 逐帧 trace 记录与差异定位 | `tests/helpers/trace.mjs` (2.6KB) | 替代手工多次 `ev()` 读值 | ✅ |
| **S13** | **`fakes.mjs`** 假 coreModel / 假 pixi 模型工厂 / stubLocalStorage | `tests/helpers/fakes.mjs` (2.2KB) | 单测不需要真浏览器（CDP 一崩就全废） | ✅ |
| **S14** | **测试设计四原则**（见下） | `docs/test.md` | 组织方式 | ✅ |
| **S15** | **`sim.mjs`** 全管线仿真 harness（真实 runtime/orchestrator/actions） | `tests/helpers/sim.mjs` (10.6KB) | 在 Node 里跑完整交互链，不启浏览器 | ✅ |

### S14：测试设计四原则

```
① 「缺资产整支跳过而非失败」—— asset/ 类测试
② 「合成配置驱动的纯逻辑测试」—— unit/ 类不依赖 models/
③ 「逐帧 trace 确定性回归」—— 同一输入必须产同一输出
④ 「诊断 CLI 不进 run_all」—— probe/ 单独跑
```

### 其余 helper（🔬 观察项）

| 文件 | 大小 | 内容 |
|---|---|---|
| `cubism.mjs` | 2.2KB | Node 下加载 Cubism Core + moc3 模型 |
| `engine.mjs` | 3.2KB | 引擎侧封装 |
| `geometry.mjs` | 3.1KB | drawable 包围盒 / 顶点快照 / 位移排名 |
| `machines.mjs` | 0.7KB | 按条目 id 取机器 |
| `model_files.mjs` | 1.5KB | 皮肤目录解析 / JSON 读取 / 分区名归一化 |
| `motion3.mjs` | 3.6KB | motion3 曲线采样 + interaction clip 取值 |
| `suite.mjs` | 2.6KB | check/eq/near/section 断言套件 |

---

## 关键实现参考（不是「采纳」，是「对照」）

这些是 SIREN 已实现而我们未实现的机制，按 `LIVE2D_MECHANISM_SPEC.md` 的 D 表对照：

| 我们的 D 编号 | SIREN 实现位置 | 我们的状态 |
|---|---|---|
| D4 松手吸附 `updatePartsParameter` | `machineStep.js` `updatePartsSnap` + `partsDataType` | ⚠️ 已实现 nearest，显式 type 1/2/3 偏离（`MECHANISM_PARITY.md:55`） |
| D18 点击判定 30px/0.5s | `machinePointer.js` `onUp` | ✅ `l2d_game_constants.js:88/94` CLICK_RADIUS=30 / CLICK_TIME=0.5（`MECHANISM_PARITY.md:57` verify_l4_click 8/8） |
| D19 type=3 按住 time 秒 | `machineTrigger.js` | ✅ 实现本已正确，补判据（`PROJECT_STATUS.md:270`） |
| D20 type=8 按住充能 | `machineStep.js` | ✅ `dt8Down` + onUp/onCancel 停止（`PROJECT_STATUS.md:271`） |
| D21 type=5 const_fit | `machineTrigger.js` | ✅ `index.html:16977-16983`（`BATCH17_SURVEY.md:64`，真页面验证通过） |
| D24 type=13 参数从动轮 | `machineStep.js` handler | ✅ qiye_10 6 行可判（`PROJECT_STATUS.md:272`） |
| D25 type=14 拖入/松手双时机 | — | ❌ CN 零实例（真源无实例，保持 N/A） |
| D26 type=15/16 下棋 | `orchestrator.js xiaqiClick` | ✅ `if(!am)` 直通 + type16 重定向（`PROJECT_STATUS.md:273`） |
| D27 firstActive/firstStop 边沿检测 | `machinePointer.js` | ⚠️ 用 `{fire,deferMs}` + `downFired` 等价表达，非逐字 port（`MECHANISM_PARITY.md:57`） |
| D30 listenerChange/Apply 链式联动 | `machine.onListenerEvent` | ✅ 修 3 真缺陷（`PROJECT_STATUS.md:269`） |
| D31 stepParameter 11 步固定顺序 | `machineStep.js step()` | ⚠️ 已逐字实现顺序（见 `BATCH17_*` 文档），但步进仍分散 |
| D32 fillterAction 随机选 | `orchestrator` | N/A 真源 `const.lua:350 L2D_USE_RANDOM_ATTI=false` ⇒ 随机体永不执行（`PROJECT_STATUS.md:267`） |
| D33 isApplyStopDrag ⇒ stopDrag | `machineTrigger.js` | ✅ `index.html:7541-7560`（`BATCH17_SURVEY.md:72`，真页面验证通过） |
| D35 idle 门控 | `machineStep.js` `triggerAble` | ⚠️ 数据链 PASS / 运行时待验（`PROJECT_STATUS.md:294`） |
| offset_circle 圆盘拖拽 | ⚠️ SIREN 也标"未实现但留通路" | ⚠️ 我们有数据但未消费 |

> ⚠️ **2026-12-12 补审更新**：上表状态已按 `PROJECT_STATUS.md §2.17~2.26` 与
> `docs/BATCH17_SURVEY.md` 全面刷新 —— 此前 D 表停留在 2026-12-09，
> 把已实现并真页面验证通过的 D18/D19/D20/D21/D24/D26/D30/D33 全标成 ❌，属**过期**。
> 本表是**采纳清单的历史快照**，状态以 `MECHANISM_PARITY.md` 与 `PROJECT_STATUS.md` 为准。

### 状态变量契约表（SIREN `machine.js` 头部，最有价值的一张表）

SIREN 用一张 15 行 × 3 列的表钉死每个状态变量的**属主 / 写入点 / 复位时机**：

| 变量 | 写入点 | 复位时机 |
|---|---|---|
| `_active` | onDown 置真；onUp/onCancel/stopDragIfApply 置假 | reset |
| `clickTriggerTime` | onDown(down型)/onUp 判定成功置；applyClickTrigger/step 作废清 | reset |
| `nextTriggerTime` | triggerAction 置 limitTime；noteMotionStart 塌缩 0.2 | step 递减 / reset |
| `isTriggerAtion` | triggerAction 置真；无 action/focus=1/type3 下标≠1/step !playing 清 | reset |
| `parameterToStart` | onUp/onCancel（revert>0）置；step 归零并回 startValue | reset |
| `parameterSmoothTime` | onDown=smooth；onUp/onCancel=smoothRevert | reset（跨域残留防回归点） |
| `actionListIndex` | onDown(type3)/applyTrigger 推进回绕/onListenerEvent/loadSaved | reset / clearData |
| `triggerActionTime` | onDown 归零；type 1/4 累加 | reset |
| `extendActionFlag` | type12 handler 置真（一次性） | reset |
| `animationPlayApply` | type10 handler 闩锁；state 离开清 | reset |
| `offsetDragX/Y/TargetX/Y` | onMove 累加；step 落 target；commitDragBase 落账；updatePartsSnap 覆盖 | 各自路径 + reset |
| `parameterMoveTrigger/moveCheckStep/parameterMove/lastParameterMove` | type 13 handler | step + reset |
| `delayTargetTime` | setTargetValueDelay 置；step 先减后判 | step + reset |
| `relations[].value/velocity/enable` | updateRelations 每帧 | reset |
| `machineAble`（按压锁） | **属主在 orchestrator，machine 禁止直改** | reset |

**我们的现状**：完全没有这张表 ⇒
`_initOvHold` 谁清、`_trigLock` 谁释放、`clickTriggerAt` 谁作废，全靠散落代码
⇒ 每加一个写者就多一个残留源（今晚反复踩）。

---

## SIREN 待挖清单（尚未读）

| 优先级 | 文件 | 大小 | 预期价值 |
|---|---|---|---|
| P1 | `scripts/pull_lua.js` | 7.5KB | 社区 lua 快照拉取 ⇒ 真源交叉校验 |
| P1 | `scripts/pull_cs.js` | 13.9KB | C# dump（`GetDragPart`/`AddParameterValue`）⇒ U4 答案 |
| P2 | `scripts/extract/motion.js` | 16.6KB | motion3 提取 ⇒ 对照我们的 `extract_motions.py` |
| P2 | `docs/test.md` | 20.5KB | 测试方法论（已提取 S14） |
| P3 | `orchestrator.js` + `playRoute.js` | 16.6+10.9KB | 多机编排 + 动作路由 |
| P3 | `scripts/gen_catalog.js` | 10.3KB | 目录生成 ⇒ 对照 `build_gallery_index.py` |
| P3 | `src/l2d/motion/patches.js` | 14.1KB | 动作补丁层（可能含 S9 的"去钳位"实现） |

---

## 冲突处置流程

```
发现 SIREN 与游戏真源/实测不一致：
  ① 查本表定位该条的编号与真源依据
  ② 若本表标 ✅ 但实测冲突 ⇒ 立即降级为 ⚠️，并在"冲突记录"节写明
  ③ 若本表标 ⚠️ ⇒ 按实测结论定案
  ④ 以**游戏实测**为最终裁决，SIREN 与我们的推理都服从它

## 冲突记录
（暂无）
```