# SIREN 项目完全解析 — 2026-12-06

> 解析对象：`.diag/ref_siren/SIREN-main`（只读源码快照，无 .git，2026-11-28 上游版本）
> 方法：8 个分析单元并行深读全部源码（src 69 文件 / scripts 54 文件 / docs 3 篇 / .agent 10 篇），
> 每条结论带 `文件:行号`。本报告是**参考实现解析**，SIREN 不是本项目的判据来源（判据优先级：真源 Lua > 游戏实测 > SIREN）。
> 与你项目的对照写在每章末尾的「对本项目的启示」。

---

## 0. 项目总览

**SIREN = SIREN Is Redressing the Entire Navy**，非官方碧蓝航线"外置换装系统"：adb 连手机/模拟器拉资源，浏览器里查看 Live2D/Spine 皮肤，免模拟器（`README.md:3-5,17`）。`mobile` 分支另有 Capacitor Android 壳。

**技术栈**：Vue 3 + Vite + PixiJS 6 + pixi-live2d-display（Cubism 4/5）+ @pixi-spine/all-3.8；工具链纯 Node + unityfs-js 解 UnityFS + texture2ddecoder-wasm 解 ASTC + AnimationClip→motion3 转换；adb 采集；Il2CppDumper 仅逆向语义参考（`README.md:44-53`）。

**资产边界**：仓库零游戏资产；模型在 `models/`（dev 中间件白名单伺服，不进 `public/`），`public/` 仅自绘资源。

**三层数据流**：一个皮肤 = bundle 内的模型/动画 + Lua 参数机 + 控制层规则（`azurlane.md:45-49`）；extract 拆成可检查的 JSON/二进制，viewer 再组合成可交互模型。唯一依赖 Vue 的运行时模块是 `src/catalog.js`，其余是普通模块 + ctx 对象，便于 node 测试复用。

```mermaid
flowchart TD
  DEV[游戏客户端] -->|adb| PB[pull_bundles.js] & PL[pull_lua.js] & PC[pull_cs.js/disasm.js]
  PB --> TMP[.tmp/bundles UnityFS]
  PL --> LUA[.tmp/lua sharecfg]
  TMP & LUA --> EX[extract.js + extract/*]
  EX --> MODELS[models/角色/皮肤id/]
  MODELS --> WEB[Vue + catalog.js]
  WEB --> L2D[src/l2d] & DM[src/dragmachine] & IT[src/interaction]
  L2D & DM & IT --> PIXI[PixiJS 6 渲染]
```

**目录规模**：src 69 文件 / 400KB（dragmachine 12、interaction 10、l2d 15、components 20+）；scripts 54 文件（extract 13、tests 30+）；docs 3 篇 60KB（azurlane.md 27KB 是核心真源原理）；.agent 10 篇架构文档。

---

## 1. 架构分层（对应 `.agent/architecture.md`）

| 层 | 目录 | 职责 |
|---|---|---|
| 查看器运行时 | `src/l2d/` | 挂载链 `mountL2dModel`/`mountSpineModel`、揭幕 `waitRevealGate`/`scheduleReveal`、动作 `playMotion`、取景 `fitModel`、视线 `followGaze` |
| 交互层 | `src/dragmachine/` + `src/interaction/` | 参数机 `DragMachine`、编排器 `DragOrchestrator`、播放路由、下棋、参数图层、命中 `meshHitTest`、有向图状态机 |
| 前端界面 | `App.vue` + stage/hud/sidebar 组件 | 皮肤列表、HUD 调参、舞台 |
| 提取工具链 | `scripts/extract/*` | 从 UnityFS 还原 moc3/model3/motion3/texture/spine |

**对本项目的启示**：SIREN 把"运行时壳"与"自由函数实现"分离（machine.js 只是壳，实现在 machinePointer/machineTrigger 等），状态所有权用注释契约表锁定——本项目 `index.html` 是单文件 1.9 万行，状态散落，这正是本项目反复出 TDZ/接线 bug 的结构性原因。

---

## 2. 真源认知（核心：`docs/azurlane.md` 27KB）

**SIREN 的态度**：bug 先查游戏逆向（dump.cs 签名、Lua 快照、bundle 资产结构），不凭直觉改码（`conventions.md:31`）。运行时数据源明确是"游戏 C# dump + live2d.lua 控制层"（`.agent/runtime.md:3`）。

关键结论（逐条带行号）：

| 主题 | 结论 | 行号 |
|---|---|---|
| SDK 两代 | Cubism 4/5 并存，Unity 字段名一致，只 moc3 版本字节不同，原样保留 | `azurlane.md:53` |
| 无 model3.json | Unity 直接序列化 CubismMoc/Parameter/Part/Drawable/Physics/Raycastable，参数名=GameObject 名 | `azurlane.md:55-66` |
| 动作格式 | Unity AnimationClip（streamed/dense/constant 三段，CRC32 绑定），非原生 motion3 | `azurlane.md:74` |
| Animator | 整数参数 + AnyState 转移；`idle` 是整数（0/1/8…）；**动作结束显式回 idle 并选变体，不是随机待机** | `azurlane.md:86-98` |
| 转场时长 | AnyState 时长进 fades.json（老 0.5s / 新与 `_ex` 0.25s / login/home/change 0s 硬切） | `azurlane.md:90` |
| 回调死代码 | `onEventCallback(EVENT, payload, callback)` 一律用 nil 调 callback，所有 `if slot0 then…` 副作用游戏里从未跑过 | `azurlane.md:172`、`traps.md:35` |
| 参数三值 | `parameterValue/TargetValue/StartValue`，三种写目标：立即平滑 / 等播完 / 立即落账冻结平滑 | `azurlane.md:176-193` |
| 参数三 mode | Override / Additive / Multiply，后两者每帧"先撤后叠"防累积 | `azurlane.md:195-203` |
| 门控读节点 | 实时参数含眨眼/呼吸/物理扰动，不能作门控依据；前置必须 moc3 默认值可满足 | `azurlane.md:285-289` |
| 一帧顺序 | 恢复上帧叠加→动作曲线→交互复位缓动→参数图层→relation→物理→渲染 | `azurlane.md:295-310` |
| 参数不钳制 | 游戏直写核心数组，越 moc3 量程是合法姿态；Web 官方 setter 钳位语义相反 | `azurlane.md:312` |
| Core 5.1 | 关键形态分支一次写入即跨帧吸附、复位不解吸 | `azurlane.md:314` |
| 空表落账 | enable/ignore 的 Lua 空表要写空名单清残留，当"没字段"会永久残留 | `azurlane.md:246` |
| ani/spine | spine 3.8 骨架，主 bundle 只有 SkeletonGraphic，骨架在 `_res` 伴生，PMA 贴图 | `azurlane.md:41` |

**对本项目的启示**：本项目技能库里"去钳位直写 `_parameterValues`""FadeIn/OutTime 0.5/0.25/0""空表清残留""曲线目标排序"等结论，SIREN 的 azurlane.md 独立佐证——这些是真源事实而非我们的臆测。特别是"回调恒 nil"解释了本项目 `live2dpainting.lua` 里很多看着有副作用但游戏里不发生的分支。

---

## 3. DragMachine 交互状态机（`src/dragmachine/` 12 文件）

架构是**两层壳 + 自由函数实现**：`machine.js`/`orchestrator.js` 是壳（状态属主 + 委托桩），实现在 `machinePointer.js`/`machineTrigger.js`/`machineStep.js`/`playRoute.js`/`xiaqi.js`/`layers.js`/`readouts.js`，`triggers.js` 是类型分派表。

### 3.1 生命周期

- **构造**：`DragMachine.constructor`（machine.js:29-128）读配置（offsetX/Y、时间÷1000、revert、relations、actionTrigger、listenerData、limitTime 缺省 4s），初始化 `parameterValue=TargetValue=StartValue=startValue`、`_active=false`、`clickTriggerTime=null`、`actionListIndex=1`。编排器（orchestrator.js:33-62）建机器 + 下棋态 + 逐机 loadSaved。
- **startDrag** = `machinePointer.onDown`（machinePointer.js:4-36）：ignoreAction 拒按→置 `_active`、记 down 点/时、type3 重置 index→点击型 pressLock→down 型排 clickTriggerTime。
- **step 每帧**（machineStep.js:6-83）9 步：同步播放态→冷却递减→点击确认窗到期→类型分派→回弹倒计时→拖拽落 target→落子延迟闸→平滑趋近→relations。
- **trigger** 两条入口：点击型（onUp→clickTriggerTime→applyClickTrigger→applyTrigger），自动型（TRIGGER_HANDLERS[type] 每帧）。
- **notice 广播**：`orchestrator.notice(type,data)` 无差别扇给全部机器 `onListenerEvent`（orchestrator.js:227-229）。
- **stopDrag** = `onUp/onCancel/stopDragIfApply`：回弹→点击判定→解锁→落账→吸附→存档。

### 3.2 trigger 类型分派（type 1-16）

| type | 名称 | 实现 | 判据 |
|---|---|---|---|
| 1 | 按住计时 | triggers.js:9-24 | 按住 + `|value-num|<|num|*0.25` 累计 time 秒且非播放 |
| 2 | 点击 | machineTrigger.js:17-57 | 位移<30px、时长<0.5s + 播放闸 → clickTriggerTime→apply |
| 3 | 长按连播 | triggers.js:36-67 | 按住每帧 pressLock，`now-down>=hold` 播 action_list 当前项 |
| 4 | 双轴邻域 | triggers.js:69-81 | 双轴 target 进 num±25% 累计 time |
| 5 | idle 常量跟随 | triggers.js:27-33 | idleIndex==e.idle 且非播放→setTargetValue |
| 6 | 连点循环 | machineTrigger.js:81-98 | 共用点击判定，index 推进/回卷，持久化 |
| 7 | listener 事件 | triggers.js:100 空占位 | 原文死路径，真实行为在 onListenerEvent |
| 8 | 按住充能 | triggers.js:88-98 | 每帧 target += dt/delta |
| 9 | 点击他参贴近 | machineTrigger.js:21-29 | `|num-v|<=0.05` 才触发 |
| 10 | 动作链进度 | triggers.js:104-120 | playingClip==trigger_name 且 idleIndex 匹配、进度>=rate |
| 11 | 点击他参区间 | machineTrigger.js:30-44 | `num[0]<=v<num[1]`（左闭右开）|
| 12 | 扩展门 | triggers.js:83-85 + machineTrigger.js:212-224 | 外参落 `(num[0],num[1]]`（左开右闭），ignore/enable 裁决 |
| 13 | 参数从动轮 | triggers.js:124-161 | 本体贴近播 action + 外参按 10 帧分频差分×rate 步进 |
| 14 | 移动按下抬起 | 未实现 | 已破译但 CN 数据零实例 |
| 15 | 下棋格 | machineTrigger.js:45-50 | 转 xiaqiClick，不发 DRAG_CLICK |
| 16 | 下棋终局 | triggers.js:164-169 | result==win 时播 action |

注意 **type11 左闭右开、type12 左开右闭**方向相反（本项目对账表也记录了这条）。

### 3.3 notice 广播契约

| 事件 | type/data | 发出点 | 消费 |
|---|---|---|---|
| PLAY | 1/{action} | playRoute.js:55（动作播出成功后） | checkName=data.action |
| DRAG_CLICK | 2/{draw_able_name} | machineTrigger.js:55-56（type2/9/11 apply 后；type6 不发） | checkName=区名 + click_cd 自封冷却 |
| CHANGE_IDLE | 3/{idle} | playRoute.js:132（changeIdleIndex 无条件发） | checkName=idle |
| DOWN/XY/DRAG_TRIGGER | 5/6/7 | 死路径不移植 | — |

消费三段（machineTrigger.js:154-201）：冷却副作用→change 段（kind1 相对增量 / kind2 绝对赋值）→apply 段（target 落 `[low,high)` 切 idle）。

### 3.4 下棋小游戏

type15/16 独占 `suweiaitongmeng_3`。九宫格，格子机 target：0 空/+1 玩家/-1 角色；8 条连线（3 横 3 纵 2 斜）；`xiaqiClick` 1s 限频 + 玩家落子 + 终局检查 + AI 随机应手（setTargetValueDelay 0.2s 显形延迟）；终局 0.5s 延迟写账；结算 type16 播出成功才清 result（`xiaqi.js:52-87`、`triggers.js:164-169`）。

**对本项目的启示**：本项目 `__l2Xiaqi*` 与 SIREN 的 type15/16 同构；分量/连线表可直接对照。

---

## 4. InteractionRuntime 有向图状态机（`src/interaction/`）

**核心思想**：游戏不在动作间复位参数，状态建立在参数连续性上。`touch_idle1` 播完 `caidan=1`（菜单摊开）持续到分支播完（carry）；起播=1 是前置门控；门控查**跟踪节点**而非实时参数。

- **节点** node = Map<pid,value>，键是 `preservePids = statePids ∪ carryPids`，初值 moc 默认。
- **gatedPids**（runtime.js:54-65）：`end===1 && start!==1` 的 state 项 + 默认值=1 的加入 + 默认值≠1 的删除（排除自供给死锁）。
- **事件驱动主循环**：`trackMotionStart`（idle 立即落账，因为循环不 finish）→`trackMotionFinish`→`applyEnd`（state/carry 写节点、idle 家族归位、表外参数按 motion3 末值补账，seq 防竞态）。
- **canPlay 门链**（runtime.js:309-322）：白名单→无 interaction 放行→反应动作播放中拒→state 前置 `|node-1|>0.05` 拒。
- **命中播放** `playHitMotion`：分区名→动作组→canPlay 过滤→FORCE 播放。
- **复位双路径**：平滑复位（sine 缓动 `k=0.5-0.5cos(πt)`）+ 挂载时硬复位。

**hitTest**（`hitTest.js`）：复刻 Unity CubismRaycaster 的**逐三角形点测**（Web 库自带的是包围盒矩形，凹形网格会误命中），`toModelPosition` 转模型坐标，命中按渲染序降序取最上层，返回分区名数组。

**hints 系统**（测试可视化）：每命中区画圆点+真实网格绿框（boundaryLoops 串边界环）；标签画驱动参数名而非网格名；`judgeRings` 给 type11 区间机画收缩引导环；`anchorSweep` 逐参数归因"锚点出画"元凶（写默认→update→sane）另有诊断工具。

**对本项目的启示**：本项目的 `state/carry/gated` 推导（`infer_state_params.py`）与 SIREN runtime.js 口径一致；逐三角形命中比包围盒更准（本项目 §4 已独立得出同一结论）。SIREN 用事件驱动（motionStart/Finish）而非每帧轮询，项目可借鉴。

---

## 5. L2D/Spine 挂载与渲染（`src/l2d/`）

**挂载时序令牌**：`seq=++ctx._mountSeq`，每个 await 后 `stale()` 检查，防快速切皮肤时旧实例覆盖新实例（l2dMount.js:21-26）——本项目反复踩的"async 竞态"在这里被系统性解决。

**l2dMount 11 步**（l2dMount.js:18-254）：令牌→清旧状态/保留旧模型可见→`Live2DModel.from`→移除库 Breath（游戏无 Breath）→加载 fades→常驻氛围层→addChild→InteractionRuntime+DragOrchestrator→补 trackMotionStart（库 auto idle 的 motionStart 早于监听器）→落基础 idle→fitModel→揭幕→挂 hit→hints rebuild。

**揭幕 reveal.js**：`waitRevealGate` 期间逐帧预上传一张纹理摊平 4096 级开销；`scheduleReveal` 两帧 rAF 后重适配、等复位缓动闭合（3s 硬上限防黑屏）、**收旧模型先 removeChild 再下一帧 destroy**（防同步 GPU 释放卡顿）。

**Spine mount**：`setSkin`+`setSlotsToSetupPose`（否则部件不可见）、分层 prefab（按 parts 顺序加载）、spineFit 取景不信任 spine.json 画布头。

**fx 层**：ambient（常驻氛围曲线）、clickEffect（点击涟漪）、colorPatches（色彩补丁）、palette（调色板落笔豁免）、ring（光环）。

**对本项目的启示**：时序令牌 stale 检查是本项目"装好了没接线/async 竞态"类 bug 的现成解法；"旧模型先摘离再下一帧 destroy"可直接用于解决本项目的换肤卡顿。

---

## 6. 动作系统与补丁（`src/l2d/motion/`）

- **patches.js 核心补丁**：曲线 Target 排序（Model→Parameter→PartOpacity，内核遇类型切换即停）、Meta.Loop→`setIsLoop(true)`+`setIsLoopFadeIn(false)`、去钳位（直写越界核心值）、组名对齐 `mm.groups.idle`。这些与本项目技能库 §3.3/§6.5/§35 结论独立吻合。
- **actions.js**：playLuaAction / idleClipFor / 动作组选取。
- **diff.js**：动作逐参数对比算法（用于 test_engine_motion 外部基准）。

**changeskin**：L2D↔ani 双形态切换，内嵌骨架的独立转场 bundle。**minigames**：除下棋外的内嵌小游戏机制。

---

## 7. 解包管线（`scripts/extract/` 13 文件）

从 adb 拉取到产物的完整链路：`pull_bundles.js`（UnityFS）→`extract/bundle.js`（UnityPy 等价，unityfs-js）→按类型分派：
- `extract/motion.js`（17KB）：AnimationClip→motion3 映射，streamed/dense/constant 三容器，CRC32 绑定反查 Transform 路径，绝对贝塞尔控制点
- `extract/spineSkel.js`（36KB）：spine 3.8 `.skel` 二进制解析
- `extract/spineBake.js`（20KB）：spine 烘焙/取景
- `extract/texture.js`+`png.js`：ASTC 解码（texture2ddecoder-wasm）
- `extract/moc3.js`/`physics.js`：moc3 节表/物理
- `extract/lua.js`/`animator.js`/`bytes.js`/`api.js`/`node-io.js`：配置解析/Animator 状态机/字节流/io

产物：`models/<角色>/<皮肤id>/` 下 `*.moc3/*.model3.json/motion/*.motion3.json/*.png` 及 `char/interaction/l2d/fades/defaults/inventory` 六类 json（`unpack.md:139-146`）。

**与本项目关键差异**：
| 维度 | SIREN | 本项目 |
|---|---|---|
| UnityFS 读取 | unityfs-js（Node） | UnityPy 1.25.4（Python 3.15） |
| 目标 | 全资产精细还原 + 真源语义保真（测试即规格） | 立绘/音频/Live2D/Spine/画廊，工程化批量 |
| 参数语义 | 完整三值三 mode，测试覆盖 | 已大量对齐（对账表 67 函数），字段级仍在补 |
| 交互机制 | 原生 DragMachine 结构 | 单文件实现，机制覆盖高但结构耦合 |

**对本项目的启示**：SIREN 的 extract 产物六类 json 与本项目 `ship_l2d_map.json`/`anim_state.json`/`motion_chain.json` 等可交叉验证；特别是 `fades.json`（逐 clip 转场时长）本项目已独立导出（`apply_motion_fades`）。

---

## 8. 拉取/设备/开发工具

`pull_bundles.js`/`pull_lua.js`/`pull_cs.js`：adb 拉游戏资源/Lua 快照/C# dump；`adb/connect.js`：adb Connect 连接层（devices -l 三态解析、多端口同设备 token 去重）；`gen_catalog.js`：解析 Lua 模板生成皮肤目录（交集/派生/撞名合并）；`dev/api.js`/`dev/models.js`：dev server 白名单与单任务槽、调试 API；`disasm.js`：IL2CPP 反汇编参考。

**与本项目对比**：本项目 `mumu_sync.py` 走 MuMu 模拟器 `/sdcard/Android/data/...` 目录，SIREN 走 adb Connect（可直连手机）；两者都做增量（SIREN 用 hashes.csv，本项目用 ledger）。

---

## 9. UI 组件与入口

`main.js`→`App.vue`：`catalog.js` 加载皮肤目录 → sidebar（SkinTab 选皮肤/StateTab 触发动作）→ stage（L2dStage.vue 承载 Pixi 画布，stageLifecycle 管理生命周期）→ HUD（hud/HudPanel.vue + 7 个 group：Calibration/Inject/Machine/Minigame/Playback/State/View）。

**对本项目的启示**：SIREN 的 HUD 把"机器状态/门控/参数"可视化为调参面板——本项目早期想做 SRDebugger 面板后放弃，SIREN 证明这类面板对调试交互机制极有价值。

---

## 10. 测试体系

**无框架**，node 直跑，`npm test` = `node scripts/tests/run_all.mjs [子串] [--fail-fast]`（docs/test.md:3-11）。

| 类别 | 文件 | 覆盖 |
|---|---|---|
| unit 8 | test_dragmachine（58KB，最大） | 参数机 type 1/2/3/6/8/9/12 + 冷却/pressLock/additive 还原/resetAll/listener/小游戏 |
| | test_catalog / test_interaction / test_ladder_loop / test_render / test_spine_skel / test_spine_expressions / test_adb_connect | 目录/有向图/梯子环回/渲染层/spine 解析/表情/adb |
| asset 4 | test_models / test_trace / test_engine_motion / test_extract | 资产体检/逐帧确定性/真引擎一致性/解包全量回归；缺资产跳过 exit 0 |
| probe 7 | moc3/config/drive/diff/engine_motion_chain/pixi_events/scrollbar | 静态阅读/配置摘要/交互驱动/参数差分/真引擎链/浏览器事件/滚动条 |

**质量关注点**（`.agent/testing.md`、`docs/test.md`）：
1. 测试即"游戏语义可执行规格"，断言直接来自逆向结论；
2. 判据落载荷不落标签（死分区审计用"动作播出/参数位移>0.01/联动带动"三者）；
3. 真引擎一致性：自建引擎必须带 fades 表并覆盖四处分歧（物理输出/结尾淡出/混合期/一帧延迟）；
4. 可复现：统一虚拟时钟，trace 确定性；
5. 二进制格式用合成字节流复刻读取器语法。

**对本项目的启示**：SIREN 的"unit 测试 = 逆向规格可执行化"正是本项目 AGENTS.md 反复强调的"判据落载荷、阴阳对照"的成熟实践；其 `test_dragmachine.mjs` 58KB 覆盖全类型，可直接作为本项目机制对账的交叉参考。

---

## 11. 已知陷阱清单（`.agent/traps.md` 摘要）

| 类别 | 现象→根因 |
|---|---|
| 提取 | bundle undefined→8KB Buffer 池偏移；skel/atlas 坏二进制→TextAsset 被 UTF-8 毁字节，取 info.object.data |
| 全 0/趴平 | 物理全趴→缺 Normalization；动作不全→曲线 Target 混排致内核遇类型切换即停 |
| 姿态 | 双臂变形→越界值合法需去钳位；张臂不回正→松手回正语义；Core5.1 吸附不解吸 |
| 取景 | 皮肤偏小→l2d.json 缺 live2d_offset；露画布边→fill 口径 |
| 交互 | 触点全灭→canPlay 前置不可满足/motionStart 竞态；"框无点"→路由缓存键须含姿态；巨大判定框→背景板本体；序号≠分区名 |
| 逆向 | callback+if-guard 段恒不执行（游戏用 nil 调 callback） |
| Ani/spine | atlas 重复 add→ESM 自动注册；身体不可见→回落 skins[1]；twoColor 崩→缺 dark 键；event 不触发→双参 (entry,event)；换挂顿帧→GPU 销毁+预热 |

完整 50+ 条见 `.agent/traps.md:5-48`。

---

## 12. 总结：SIREN 对本项目的总体价值

1. **真源佐证**：Cubism 内核 Target 排序、去钳位、fades 真值、回调死代码、空表落账——本项目技能库的多条硬结论在 SIREN 独立实现里得到交叉验证。
2. **结构借鉴**：状态所有权契约表、时序令牌 stale、两层壳+自由函数、事件驱动状态机——本项目单文件 1.9 万行的耦合结构可从中学到解耦方式。
3. **机制参考**：DragMachine 全 type 分派、InteractRuntime state/carry/gated、hitTest 逐三角、fades 表——本项目对账表已覆盖大部分，此报告提供另一实现对照。
4. **非判据**：SIREN 对游戏有自己的取舍简化（如值为1时点左无反应而游戏有反应），分歧处以真源 Lua 与游戏实测为准。

本文件是只读解析成果，未改任何项目源码。
