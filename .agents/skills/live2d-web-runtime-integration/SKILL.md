---
name: live2d-web-runtime-integration
description: 在网页里集成 Live2D Cubism Web 运行时做模型渲染与动作播放（pixi 6.5.2 + live2dcubismcore 5.1.0 + pixi-live2d-display 0.4.0 组合），覆盖 model3.json 加载、动作触发（startMotion 传参陷阱）、按部位点击触发（HitAreas 命中判定）、模型尺寸与 fit 基准、交互层反模式、内存销毁与无头 CDP 验证判据，**以及"点模型说话 + 台词字幕"层（§9：语音被下一条动作 dispose、首播竞态、按皮肤序号取词、正文与音频同源、字幕要在全屏目标内、开关验收要反向证据、"这一格没声"要先分清是没接上还是上游没下发）**，**以及逐帧探针的仪器体检前置（§25：十三条仪器 bug，含「手动 `im.update` 步进不能代替自然播放」与「冻结后首帧 extract 仍会推进一次，必须先丢弃一帧」、出帧源解耦、采样点挂 `coreModel.update` 入口、保活必须周期重发、坐标只许用页面出口、`stringify` 丢 undefined 键、pins 对比须先让渡）**，**以及「模型少了一个部件」的定性流程（§27：不透明度绑定反查必须带阳性对照、几何镜像配对区分「有件但关着」与「真的缺件」、真实播放态不冻结审计回答观感、像素差分不能当缺件证据、canvas rect 只许问页面、`getParameterId` 不存在、`getParameterIndex` 越界返回 count）**。当需要让 .moc3/.model3 模型在浏览器里"真的动起来"、或反馈"模型不动/乱抖/点不出动作/显示不全/少一只鞋少一条腿/某个部位消失"、或要在国内网络下载 Live2D 运行时库时使用。触发词：Live2D 网页播放、Cubism 运行时、pixi-live2d-display、Live2DModel 动作、模型点不动、idle 不播、HitAreas 点击、播完动作就卡死、判定区全丢、参数残留复位、模型画面是碎片堆、部件乱叠在一起、贴图错绑、Textures 顺序、加载成功但画面错乱、话没说完就被掐、一点声音都没有、台词字幕、点立绘出声、全屏没字幕、有声没字幕、audio 播放器看不见、逐帧探针、出帧源、1Hz 节流、fps 假绿、探针仪器坏了、部位消失、少一只鞋、少一条腿、部件是不是丢了、参数反查、不透明度绑定、镜像配对、参数效果测量、冻眨眼、相对阈值、整模重建。不适用于 Live2D 模型文件的 AssetBundle 逆向还原（那是 unity-assetbundle-painting-restore）与纯截图导出（headless-chrome-cdp-batch-export）。
version: 1.10.144
---

# Live2D 网页运行时集成

## Overview

把 Cubism 4 的 `.model3.json` 模型在浏览器里渲染成可交互、会播动作的 Live2D。核心难点不在"加载出来"，而在**动作真的在播**、**点击部位触发对应反应**、**构图不越界**——这三处各有一个会静默失败的陷阱。

## 适用判断

- 页面里已有/可放 `live2dcubismcore.min.js` 等运行时，要让模型动起来 → 用本流程
- 只是把模型贴图当静态图展示 → 不需要运行时，直接 `<img src="texture_00.png">`
- 要产出的不是"网页里的模型"而是从游戏包还原模型文件本身 → 先走 `unity-assetbundle-painting-restore`

## 1. 运行时三件套与版本组合

必须**按序**加载，且版本要成对（新 pixi 会破坏 display 适配层）：

1. `live2dcubismcore.min.js`（Cubism Core，实测 5.1.0）
2. `pixi.min.js`（实测 **6.5.2**）
3. `pixi-live2d-display-cubism4.min.js`（实测 **0.4.0**）

- **别用 pixi 7 / display 0.5**：本项目实测 pixi 6.5.2 + display 0.4.0 是可用组合。
- 国内网络：`live2dcubismcore.min.js` 可从 l2d 系站点直链取；pixi 与 display 走 npmmirror 的 **tgz 下载后解包取 `dist/`**（registry 元数据接口可能被拦）。下载细节见 `cn-blocked-resource-mirror-fetch`。
- 全部放本地 `vendor/live2d/`，**别用 `P`（资源相对路径前缀）拼 vendor**：若 vendor 与页面同目录，用 `./vendor/live2d/…`。判定办法是在页面里 `fetch('../vendor/…')` 与 `fetch('/<页面目录>/vendor/…')` 对比状态码，**别信 curl 的绝对路径**（curl 的 200 会掩盖相对路径错误）。
- 懒加载（点标签才加载）比顶部 `<script>` 好：用 `loadScriptOnce(src)`（按 `script[data-x]` 去重并缓存 Promise），避免首屏拖慢与重复注入。

## 2. 加载模型

```js
const mdl = await PIXI.live2d.Live2DModel.from('<dir>/<name>.model3.json', { autoInteract: false });
app.stage.addChild(mdl);
```

- `autoInteract: false` 时库自带的 hit test/视线跟随都关掉，交互自己实现（见 §4）。
- 需要 `FileReferences.Motions` 的组名列表：`mdl.internalModel.motionManager.definitions`（键即组名）。

## 3. 动作播放：八个必踩陷阱（3.1–3.8）

### 3.1 `startMotion` 的 index 不能传 `null`

```js
mm.startMotion(group, null, false)   // ✗ 静默失败，什么都不播
mm.startMotion(group, 0, MP.FORCE)   // ✓
```

库内部会取 `motion[group][index]`；传 `null` 得到 `undefined` 后**直接 return false，不报错**。`priority` 也不能传 `false`——会被当成 0，低于当前优先级同样被拒。用 `PIXI.live2d.MotionPriority.FORCE`（枚举 NONE/IDLE/NORMAL/FORCE = 0/1/2/3）。

### 3.2 判"有没有在播"要读运行时状态，且要等一拍

`startMotion` 内部要 `fetch` 动作 JSON，调用后立刻读会拿到空值：

```js
mm.startMotion(g, 0, MP.FORCE);
await new Promise(r => setTimeout(r, 1500));
const playing = mm.state.currentGroup === g;   // 唯一可靠判据
```

**帧哈希/drawImage 比对不能当判据**：无头环境 rAF 被节流会**假阴性**；而 physics 与眨眼会让画面逐帧变化，造成"动作在播"的**假阳性**。另外注意：idle 播完后 `state.currentGroup` 会**自动归 null**，所以"值变了"才说明有东西被触发。

### 3.3 `Meta.Loop` 被忽略 → 但**不要**用前端定时器假装循环

vendored 0.4.0 的 cubism4 模块里 `setIsLoop()` **有定义、全 bundle 无调用点**，`Meta.Loop:true` 被无视，
动作播完即停。用定时器"到点重开"是**陷阱**：`startMotion` 是 async（返回 Promise），
`mm.startMotion(...) !== false` **恒成立**，于是被 `state.reserve()` 以
`"Motion is already playing"` 拒绝时前端完全无感，而重开定时器又照原周期重新武装 →
实测 idle 播 9.1s 后**冻结 9.2s**（`currentGroup=null`、队列 0 条、参数纹丝不动），50% 占空比。

正确修法（三行，交回运行时）：
```js
// ① 把 Meta.Loop 灌进 CubismMotion 本体（核心会自己做时间回绕：f>duration 就减 duration）
const orig = mm.createMotion.bind(mm);
mm.createMotion = (json, group, def) => { const m = orig(json, group, def);
  if (group === idleGroup && json?.Meta?.Loop && m.setIsLoop) {
    m.setIsLoop(true); m.setIsLoopFadeIn?.(false); }   // ← 后者必须设！
  return m; };
// ② 对齐库自带的"播完自动回 idle"：默认值是 'Idle'，与我们的 'idle' 不匹配 → 一直静默失效
mm.groups.idle = idleGroup;
```
⚠️ **`setIsLoopFadeIn(false)` 不能漏**：否则每次回绕都会 `setFadeInStartTime(now)`，
淡入权重每循环归零重爬一遍，观感 = "每隔 N 秒身子被拽回去"。
设了 ①② 之后**前端不需要任何动作计时器**，回落 idle 由库逐帧接管。

### 3.4 `_startMotion` 里的 `stopAllMotions()` 让动作切换**完全没有交叉淡化**

库的 cubism4 管理器每次起动作都先 `queueManager.stopAllMotions()` → 旧动作被瞬间掐死，
姿态硬跳（观感 = "动作不对、身子拧着、穿模"）。而队列管理器自己的 `startMotion`
**本来就会给现存条目 `setFadeOut()`** —— 所以只要不再调 stop 就恢复官方交叉淡化：
```js
mm._startMotion = (m, onFinished) => { try{ m.setFinishedMotionHandler(onFinished); }catch(e){}
  return mm.queueManager.startMotion(m, false, performance.now()); };
```
配合 3.3 的循环动作要注意：`_isLoop=true` 时 `getDuration()` 返回 −1 → `endTime=-1` →
淡出权重恒 1；但条目被 `setFadeOut` 触发淡出时 `startFadeOut` 会把 `endTime<0` 改成
`now+fadeOut`，所以**循环动作仍能正常淡出退场**，不会赖着不走。

### 3.5 运行时自加的 Cubism2 式「呼吸层」——Cubism4 模型必须关掉

`Cubism4InternalModel` **无条件**挂 `CubismBreath`，每帧在动作**之后**再 ADD 五个参数：
`ParamAngleX ±7.5°@6.5s / Y ±4°@3.5s / Z ±5°@5.5s / ParamBodyAngleX ±2°@15.5s / ParamBreath ±0.25@3.2s`。
而 Cubism4 模型的动作**本来就自带**这些参数的动画（碧蓝全库 74~85% 的 idle 有）→ **头部双驱动**，
观感 = "一直在有点快地动、不自然"。铁证：游戏侧 bundle 的 MonoBehaviour 组件清单
（`CubismMoc/Model/Parameter/PhysicsController/Raycaster/MouthController/Live2dChar`）里**根本没有 Breath**。
```js
internalModel.breath?.setParameters([]);   // 关掉，播放完全等于动作数据本身
```
（`updateFocus()` 也是每帧 ADD，但 `autoInteract:false` 时 focusController 恒为 0，无害。）

### 3.6 判定区/淡入淡出/Groups 别自己拍脑袋，跟权威实现对齐

model3.json 里三处最容易自以为是：
- **淡入淡出**：给每条动作硬写 `FadeInTime/FadeOutTime:0.5` 会让"回落 idle"比运行时默认
  （idle 组 **2s**、其余 0.5s）快 4 倍 → 反应没收尾就被拽回去。**不写**才交给运行时默认。
  若 idle 带大量定值曲线，2s 淡出会在点击后继续拖尾 2 秒把参数往回拽 → 显式拆开
  `FadeInTime:2.0, FadeOutTime:0.5`（库里这两值默认共用同一个 idle 常量，只能显式覆盖）。
- **`Groups`** 缺 `EyeBlink`/`LipSync` 时 `internalModel.eyeBlink` 直接是 undefined（模型不眨眼）。
- **`HitAreas` 不止 Head/Body/Special**：moc3 里可能有几十个 `Touch*` 标记（碧蓝安土有 76 个：
  `TouchDrag1-24`、`TouchIdle1-47`）。只登记三个 → 点其它区域毫无反应。
  补登时务必实测**新框与核心框是否重叠**（安土实测零重叠才敢上）。

### 3.6b 姿态异常不是动作文件时，别把“关物理”当修复

源包 `CubismPhysicsController.m_Enabled=1` 且 GameObject 激活时，网页必须启用 physics3；关闭物理
虽然会改变姿态，但那是偏离游戏而不是还原。正确次序是先证 motion3 与源绑定/全部关键帧一致
（含 Stepped 端点要用 `t < t1` 语义，否则会把正确数据误报成差异），再排除环境层、snap 钉值、
硬切和可推状态链。若这些都不改变异常，才考虑 physics/draw 的运行时求值差异；任何物理改动都要
有游戏同帧基准或源组件状态作依据，不能只凭“关了以后顺眼”。

### 3.7 销毁与泄漏

`app.destroy(true,{children:true,baseTexture:true,texture:true})` 不会移除 `window` 级监听。把所有监听存进状态对象并提供 `off()`，切换标签/关闭弹窗时统一调用：

```js
state.off = () => { ro.disconnect(); wrap.removeEventListener(...); window.removeEventListener('pointermove', onMove); ... };
```

### 3.8 clip 驱动过的参数无人回写 → 模型整体移位、判定区全丢（"进去就出不来"）

**症状**：某个动作（安土 `touch_idle1`）播完之后判定区集体失效。实测画布 20×16 模型单位，静止态 57 个判定区已有 53 个在画布外（只有核心 3 个 + `touch_idle1` 真可点）；播完这条 clip 后 **57 个全部出画**，核心三个一起被甩到同一点 `(-36.37,-52.81)`，回到 idle 也不恢复。
> ⚠️ **别把"静止态出画"当成脏数据**（2026-09-27 实测否证过一次误判）：那些出画的 `TouchIdle*/TouchDrag*`
> 往往是**换装/互动按钮的停放位**——它们挂在会动的道具上，播对应动作时才随部件进画面。
> 判别方法：逐动作组播一遍、每组重新量"有几个标记落回画布内"（本项目 `l2d_hit_offcanvas.py --sweep`）；
> 静止态 4/26 → 播某些组时 7~10 个，即证明是动画驱动，**不可按几何位置批量删除**。
> 换装状态的落地形态是「各 clip 用定值曲线锁住 `TouchSiwa`/`Paramaixin` 这类开关参数」，
> 所以按钮的 `HitAreas[].Name` 就是那条动作组名，与"随机取同组另一条"的命中规则天然兼容。

**根因**：Cubism 只对"本 clip 有曲线的"参数施权，**缺曲线的参数停在上一个动作留下的值上**。该 clip 252 条曲线里 **15 条 `idle` 从不驱动**（含整体位移）→ clip 末帧值永久残留。游戏侧靠 `change_in`/`home` 状态机复位，Web 运行时没有状态机，所以同一份数据在游戏里不暴露。（导出侧同一条机制见 §6.5「`m_ConstantClip` 定值曲线不是惰性的」。）

**定位 = 参数集求差，不靠猜**：对 motion3.json 取 `{c.Id | c.Target=="Parameter"}`，算 `clip集 − idle集`。
⚠️ `Id` 有两种形态，纯字符串 或 `{string:"ParamX"}`，判据要兜两种：
```js
const curveId = c => typeof c.Id === 'string' ? c.Id : (c.Id && c.Id.string) || null;
```
差集非空即锁定嫌疑人。

**修法**：复用 §3.3 那个 `createMotion` 补丁顺手登记每组参数集（零额外请求），`play()` 里 `if (g !== idleGroup) played.add(g)`，再用一个 ticker 回写：

```js
const restTick = () => { const cg = mm.state?.currentGroup;
  if (cg && cg !== idleGroup) { rest = null; return; }               // ② 只在回 idle/队列空时才动
  if (!rest) { const idleS = paramSets[idleGroup]; if (!idleS || !played.size) return;
    const want = new Set();                                          // ① 只碰播过的 clip 驱动过的参数
    played.forEach(g => (paramSets[g] || new Set()).forEach(p => { if (!idleS.has(p)) want.add(p); }));
    played.clear(); const items = [];
    want.forEach(p => { let i = -1; try { i = cm.getParameterIndex(p); } catch (e) {}
      if (i >= 0) try { items.push([i, cm.getParameterValueByIndex(i), cm.getParameterDefaultValue(i)]); } catch (e) {} });
    if (!items.length) return;
    rest = { items, t0: performance.now() + REST_DELAY }; return; }  // ③ 先等上一条淡出跑完
  const el = performance.now() - rest.t0; if (el < 0) return;
  const k = Math.min(1, el / REST_MS);
  for (const it of rest.items) try { cm.setParameterValueByIndex(it[0], it[1] + (it[2] - it[1]) * k); } catch (e) {}
  if (k >= 1) rest = null; };
app.ticker.add(restTick);   // REST_DELAY=400, REST_MS=700
```

三道防误伤约束：① 只处理「播过的 clip 驱动、idle 不驱动」的参数，物理/眨眼/口型等 clip 无关参数一律不动；
② 只在回到 idle（或队列空）时触发；③ 先等 `REST_DELAY` 让淡出跑完，再线性渐变过去（硬赋值会跳帧）。
目标值取 **moc3 默认值**（`getParameterDefaultValue`）而非"进动作前的快照"：这些参数在静止态本就没人动，
默认值 ≡ 静止位，且与快照时机无关。

**坑：`paramSets[idleGroup]` 为空 ⇒ 复位永远不触发**（那个 `if (!idleS) return` 是静默的）。
当 idle 的 motion 在补丁挂上**之前**就被创建时发生——库的预加载分支是
`switch (config.motionPreload) { default: e = [this.groups.idle] }`，所以 `motionPreload:'ALL'`
或组名恰为库默认的 `Idle` 时必踩。本项目组名是小写 `idle` 而 `mm.groups.idle` 要到 §3.3 的补丁里才被改成小写，
默认路径不预加载、侥幸躲过——但**判据必须显式断言 `paramSets[idleGroup]?.size > 0`**。
兜底做法：另 fetch 一次 idle 各条 json 登记参数集，顺带补 `Meta.Loop`（同一份 json，别开第二条管线）。

### 3.9 多阶段互动不能只靠“播完回 idle”：进入动作与停留循环要显式接续

游戏常见的互动结构是 `touch_idle*`（不循环的进入动作）→ `idle*`（循环停留并开放下一批 HitAreas），
但 **目标编号不一定相同**，Animator 也可能完全没有出边过渡，调度在游戏代码里。只能登记有证据的链：
优先取游戏配置/实录；次级证据是逐曲线比较进入动作末帧与停留动作首帧（只看停留循环中真正运动的曲线）。
不能把相同编号或名称相似直接当成调度表。

pixi-live2d-display 的 `motionFinish` 在 `state.complete()` 和自动 idle 请求**之前**发出，此时仍能读到
刚完成的 `currentGroup`。接续要在这段窗口内完成，并用 pending 压住这一次基础 idle 请求；
目标起播 Promise 完成后放行，用户主动选动作则清 pending。目标停留组也要走 §3.3 的
`setIsLoop(true)+setIsLoopFadeIn(false)`，否则它播完仍会掉回基础 idle。

```js
const shouldRequestIdle = mm.state.shouldRequestIdleMotion.bind(mm.state);
mm.state.shouldRequestIdleMotion = () => !chainPending && shouldRequestIdle();
mm.on('motionFinish', () => {
  const next = verifiedChains[mm.state.currentGroup];
  if (!next || chainPending) return;
  chainPending = next;
  mm.startMotion(next, 0, MP.FORCE)
    .then(() => { if (chainPending === next) chainPending = null; });
});
```

验收必须包含完整状态链，而非只看 `currentGroup` 出现过：① 进入动作完成后**没有经过基础 idle**；
② 目标 `_isLoop=true`，并越过一次完整 `Duration` 仍保持；③ 在停留态真实点击当前可用 HitArea 能起下一动作；
④ 主动选基础 idle 能退出；⑤ 无规则模型仍回原 idle。三个探针假判据要防：停留态核心三框可能不可点，
应找当前真正可用的框；点击结果要排除当前停留组；等待“回 idle”前必须先确认进入动作已起播，
否则初始 idle 会造成恒绿灯。本项目工具：`scripts/diag/l2d_stay_chain_probe.py --full-loop`。

## 4. 按部位点击触发（HitAreas）

游戏里的 Live2D 是**点击部位**触发（不是悬停）。数据在 `model3.json` 顶层 `HitAreas`：

```json
[{"Id":"TouchHead","Name":"Head"}, {"Id":"TouchBody","Name":"Body"}, {"Id":"TouchSpecial","Name":"Special"}]
```

- **`HitAreas[].Name` 通常就是动作组名**（本项目 256 模型 768 个判定区对 `FileReferences.Motions` 键 **768/768 精确匹配**）。先跑一次全库统计验证这个假设，别凭直觉找 `tap*` 组——多数模型根本没有裸 `tap` 组，于是"点哪儿都不动"。
- 取判定几何：`idx = coreModel.getDrawableIndex(a.Id)`，再 `coreModel.getDrawableVertexPositions(idx)`（模型单位，x/y 交替）。**点击瞬间实时读，不要缓存**——框会随呼吸/物理每帧位移，缓存坐标会点空。
- 坐标换算：`const lp = mdl.toLocal(new PIXI.Point(屏幕x - wrapRect.left, 屏幕y - wrapRect.top)); const 单位 = lp.x / internalModel.pixelsPerUnit`。
- **判定形状 = 部件的真实四边形（两三角），不是它的轴对齐包围盒**（2026-09-23 二次修订，推翻本条旧结论）。
  游戏侧 `CubismRaycaster` 就是对 `Touch*` 部件做三角形 raycast。这些标记是 4 顶点不可见 quad，
  **部分模型的 quad 是斜的**：四边形面积/包围盒面积比 = `yingrui_3` 0.489~0.755、`z46_3` 0.645~0.942，
  用包围盒等于把判定区放大最多 2 倍 → 点旁边空地也触发（用户报"有些点击不准"）。
  正矩形模型（碧蓝安土 `antu_2` 等，比值 1.000）两种判定**逐点等价**，零行为变化。
  ⚠️ **本条旧结论"三角面反而更差、包围盒 767/768"是错的**：那次实测是在**坐标系换算还没修对**时做的，
  且试图用 `coreModel.getDrawableIndices()` —— **该方法在 live2dcubismcore 的 Model 包装上根本不存在**
  （只有 `core.drawables.indices[i]`），拿到 undefined 后判定全崩，被误当成"三角面数据不规整"。
  正确做法：4 顶点按**三角带序**拆成 `(v0,v1,v2)+(v1,v3,v2)`，无需索引缓冲；实测 5 个模型
  `带序面积 == 凸包面积`，证明带序假设成立。包围盒只当**快速预筛**用。
- **顶点序是三角带，画多边形必须换环序**：`getDrawableVertexPositions` 给的是 `(TR,TL,BR,BL)` 带序，
  直接 `drawPolygon(v0,v1,v2,v3)` 会连成**自交蝴蝶结**。无自交环序是 `[0,1,3,2]`。
- 多个框同时包含时（部位框常重叠/嵌套）取**面积最小的框**（最具体的部位优先）。
  旧的"归一化中心距离就近取"在嵌套框上会选到大框；改最小面积后安土等正矩形模型行为不变，
  `yingrui_3`/`z46_3` 的斜框误伤被剔掉（实测收窄 26.4%）。
- 容差只给 **2%**（吸收测试派发延迟的几十毫秒位移）。给到 8% 会把视觉上明显空白的角落判成命中——Live2D 画布四周有大量透明边距，模型单位范围比可见内容大得多。
- **兜底动作只给没有 `HitAreas` 的模型**。有判定区却点框外，就什么都不播（与游戏一致）。否则点哪儿都蹦一个 `touch_drag*`，观感极差。前端配套：`fallbackG = hitAreas.length ? null : <兜底组>`——`hitAreas` 非空时把兜底组设为 `null`，才会出现"点框外不播"；否则形同空壳。

## 4.5 生成真实 HitAreas（修补占位 Id，2026-09-22 碧蓝航线实测）

§4 讲的是**消费**已有 HitAreas；本节讲**如何为占位模型批量生成正确 HitAreas**（`fix_model3.py` 一类管线）。典型根因：还原管线早期只往 `model3.json` 补占位 Id `HitArea/HitArea2`，而前端 `getDrawableIndex("HitArea")` 取不到 drawable → 判定区被过滤成空 → 点部位退化成兜底乱播。

- **保守只替换占位 Id**：仅当某模型现有 `HitAreas[].Id ⊆ {HitArea, HitArea2}` 时才改写；已带正确 Id 的模型**一律不动**。这样"256 个既有模型零回退"是**构造性保证**（压根不进改写分支），不靠事后校验兜底。
- **`Id`**：碧蓝统一用 `TouchHead/TouchBody/TouchSpecial`，须能被 `getDrawableIndex(a.Id)` 解析（返回值 `≥0`）。**改写前先逐字节探针确认该 drawable 真的在 moc3 里**——判据是 `getDrawableIndex("TouchHead") >= 0` **且** `getDrawableVertexPositions(idx)` 非空（如 4 点 = `vlen=8`）。只有**部件名**（Part）不算，必须是**drawable**，否则前端仍取不到框。
- **`Name`**：必须是**该模型真实存在的动作组**，即能在 `FileReferences.Motions` 的键里找到。按候选顺序取第一个命中的（小写回落，兼容不同命名世代）：
  - `Head → [Head, head, tapHead, taphead, tap_head, touch_head, TapHead]`
  - `Body → [Body, body, tapBody, tapbody, tap_body, touch_body, TapBody]`
  - `Special → [Special, special, tapSpecial, tapspecial, tap_special, touch_special, TapSpecial]`
  经验：老模型组名是 `Head/Body/Special`，新换入模型是 `touch_head/touch_body/touch_special`——两代都要覆盖，只认其一就是"点哪儿都不动"的来源。
- **改后必须证"仅该字段变"**：跑前对全部 `model3.json` 快照 `(path, mtime, sha256)` 清单，跑 `fix_model3` 后 diff → 断言"**仅 N 个文件变、且每个文件仅 `HitAreas` 字段变**"（顶层键集合不变、`changed_fields == ['HitAreas']`）。任何其它字段被顺带改动 = 回退，立即排查。
- **收尾**：`hit_verify --only <这批 key>` 逐个证 **3/3 命中**（点击各 drawable 框中心 → `state.currentGroup == HitAreas[].Name`）；再全库复跑确认命中数增量 == 新启用的判定区数（本项目 13 模型 × 3 = +39，768→807、767→806，同一 `z46_3` 嵌套框歧义为既有非回退项）。
- **⚠️ 静止态落在画布外的 `Touch*` 不等于脏数据，不许按几何位置批量过滤或删除**。这类标记常挂在**会动的道具**上（按钮/绳索/手持物），静止态被停在画布外几千像素处，播对应动作时才随部件进画面才可点。判别式只有一个：**逐动作组播一遍（走页面自己的 `play()`，别直接 `startMotion`），每组重新量"落回画布内"的标记数**——静止态 4/26、播某些组时 7~10 个即证明是动画驱动。
- **换装/开关类交互的落地形态是"各 clip 用定值曲线锁住开关参数"**（如 `TouchSiwa`/`Paramaixin` 这类 Parameter，`touch_idle31` 里 `Paramaixin=1.6` 就是爱心眼）。所以按钮的 `HitAreas[].Name` 本来就是那条动作组名，**不需要另造切换机制**；反过来，一个 `Touch<X>` 若没有同名动作组，多半是"开关参数 + 停放标记"，而不是可点部位。

## 5. 构图与 fit 的两个陷阱

1. **别用 `mdl.width` 当模型尺寸**：pixi-live2d-display 下它可能返回 1 或被污染的包围盒（个别模型被巨型离屏 quad 撑到百万像素）。可靠基准是 `internalModel.width / internalModel.height`（= Cubism 画布单位 × `pixelsPerUnit`，如 8000×8000）。
2. **`fit()` 必须幂等**：`DisplayObject.width` 已含 `scale`。若在 fit 里用 `mdl.width` 算缩放，`ResizeObserver` 二次触发时会**正反馈放大**，画面糊成局部特写。做法：加载后缓存未缩放尺寸（或直接用 `internalModel.width`），维护 `baseK(适配) × z(用户缩放)` 与偏移 `ox/oy`，`apply()` 统一由这三者算 scale 与位置；`fit()` 只是把 `z/ox/oy` 归零后 `apply()`。

## 6. 交互层反模式

- **不要 `preventDefault` 劫持裸滚轮**。鼠标经过模型时用户可能正在滚页面，被劫持后页面不动、模型一路放大并累积平移，看起来像"模型自己乱动、位置不对"。改成 **Ctrl/⌘/Alt + 滚轮**才缩放，并在提示文案里写明。
- 拖拽必须处理 `pointercancel` 与 `window blur`，否则拖拽态卡住，之后每次鼠标移动都在平移模型。
- 平移量要钳制（如 `max(wrapW,wrapH)*0.6`），防止把模型拖出视野再也找不回。
- 位移 < 6px 视为"点击"而非"拖拽"，用来触发动作。

## 6.5 motion 数据从哪来：Unity AnimationClip → motion3.json 的权威映射

（从 Unity AssetBundle 侧还原动作时的正确姿势，2026-09-21 碧蓝航线实测）

- **curve index ↔ `m_ClipBindingConstant.genericBindings[i]` 同序**；且
  `genericBindings[i].path = crc32("Parameters/<GameObject名>")`，部件是 `crc32("Parts/"+名)`。
  实测 946274 个绑定的解析率 99.77%（未解析的 0.226% 是第三类属性哈希，运行时无对应 motion target，只能跳过）。
  不是 sdbm/djb2/FNV——别再试别的哈希函数。
- `CubismParameter` 组件的 `m_Name` 是**空**的：真名挂在 **GameObject** 上，`_unmanagedIndex` 才是
  moc3 参数序号。被动画化的序号是**稀疏**的（实测 `lingbo/idle` = 0,1,2,8,9,12,13,14,15,18,…），
  所以**绝不能假设 "curve idx == 参数序号（从 0 连续）"**——这是"眼睛数据写进眉毛参数"的来源，
  模型会照常动，只是动得面目全非（乱飘/乱闪/个别没反应）。按组件枚举顺序取参数名同样是错的。
- StreamedClip 的**帧 0 是 `time=-3.4e38` 的参考姿态帧，一帧合法写完全部曲线**（大模型一帧 380~520 个 key）。
  任何 `if numKeys > N: break` 之类的"合理性护栏"都会在帧 0 崩掉整条动作；
  只能靠 `+inf` 结束符 + 缓冲区边界停。该帧要当作各曲线 t=0 的基准值，而不是当普通关键帧丢掉。
- **⚠️⚠️ 贝塞尔控制点是「绝对 (时间, 值)」，不是归一化分数**（2026-09-23 血泪根因）。
  段序仍是 `[1, c1x, c1y, c2x, c2y, 终点time, 终点value]`（终点在最后，官方没有第 5 个
  "interpolation" 字段），但运行时解析器是**直读不做任何还原**：
  ```js
  case Bezier:
    points[a]   = new j(seg[l+1], seg[l+2])   // (时间, 值) —— 绝对坐标
    points[a+1] = new j(seg[l+3], seg[l+4])
    points[a+2] = new j(seg[l+5], seg[l+6])
  ```
  若按归一化写 `[1, 1/3, by1, 2/3, by2, t, v]`，控制点会被读成「t=0.333 **秒**、值=0.667」——
  落在段外且值接近 0 → **每条贝塞尔都先猛蹿到≈0 再跳到目标值**。表现为"部件各动各的、
  像刚学建模的人做的、穿模"，而**曲线数/时长/参数名/量程全部校验都能通过**，极难自察。
  正确写法 = Unity 三次 Hermite 的等价控制多边形：
  `c1=(t0+dt/3, v0+outSlope·dt/3)`、`c2=(t1−dt/3, v1−inSlope·dt/3)`。
- **但"格式正确"≠"效果正确"**：Unity **密集键**（相邻键 ≪ 周期）的那对切线字段本就不该当 Hermite
  切线用，照上面算会飞出几百个参数单位。碧蓝实测三种写法对权威基准的逐曲线偏差（121 点采样）：
  | 写法 | 偏差中位 | 偏差>0.5 的曲线 | 最甚 |
  |---|---|---|---|
  | 归一化控制点 | 1.376 | 92/98 | 9.35 |
  | 绝对控制点·全贝塞尔 | 0 | 88/278 | **296** |
  | **关键帧 + 线性**（采用） | 0 | 11/278 | 1.95 |
  → 从 Unity AnimationClip 反解时，**默认就该发线性段**；`|dv|<1e-3·max(1,|v0|,|v1|)` 的退化线性
  与 `|by|>3` 拉直都是掩盖格式错误的权宜，别当成优化保留。
- **`Meta` 要对齐**：`Fps` 取 `AnimationClip.m_SampleRate`（别硬编码 30）；`AreBeziersRestricted:true`
  的含义是"控制点横向恒在 1/3、2/3"→ 运行时走朴素参数化求值（不解三次方程），与上面的发法自洽。
- **⚠️ Unity 曲线分装在三个容器，只读 `m_StreamedClip` 会丢数据**：
  `m_Clip.data` 有 `m_StreamedClip` / `m_DenseClip` / `m_ConstantClip`，
  而 `genericBindings` 的顺序 = **[streamed][dense][constant]**（实测 98+0+180=278 且名字零冲突）。
  `m_ConstantClip` 是"整段保持定值"的曲线，**不是惰性的**：Cubism 只对"本 clip 有曲线的"参数施权，
  缺曲线的参数在切动作时**停在上一个动作留下的值上** → 被 `touch_*` 动过的手臂回不到静止位 → 部件错位。
  参考实现的 `idle` 曲线数正是 streamed+constant 之和。**务必一并导出定值曲线**
  （`Segments:[0, v, 0, duration, v]`，每条 1 段 2 点）。
- 运行时**完全不读 `pose3.json` / model3 的 `Pose` 键**（该字符串在 pixi-live2d-display 里出现 0 次），
  但支持 motion3 的 `Target:"PartOpacity"` → 换装/部件可见性只能写进 motion3.json，出 pose3 是死路。

### 6.6 `Textures` 清单是**按索引**消费的：枚举序必须显式归一 + 闸门 + 看图

`model3.json` 的 `FileReferences.Textures` 数组，运行时把第 i 项绑给 moc3 的**纹理索引 i**。
moc3 文件里**不含任何贴图名**（碧蓝 269 个 moc3 全量搜不到 `texture_*.png` 字符串），
所以"哪张图是索引 0"这件事**只能由清单顺序决定**，错了不会报错、只会画面碎。

- **典型症状**：模型加载成功、动作在播、参数在动，但画面是"几十个部件碎片叠一堆"
  ——每个 art mesh 从别的图集里采样。背景层（往往集中在某一张图）看起来还大体成形，
  这反而最容易骗人："渲染出东西了"被当成"渲染对了"。
- **导出侧的坑**：从 Unity bundle 落贴图时用的是序列化对象的**枚举顺序**，
  它 ≠ 索引顺序。碧蓝实测 **51/269 个模型两者不一致**（最狠的一个 6 张图枚举成 `[02,05,00,03,04,01]`）。
  也就是说这一步**必须在写完后显式归一**，不能指望生产方的迭代顺序；
  归一化是承重步骤，不是装饰。
- **归一规则**：按名中数字排（`texture_%02d` 的编号即索引），无数字者排在带数字之后按名称序。
  前提是先全量确认命名齐整（碧蓝：`非 texture_%02d 命名 = 0`），否则"编号即索引"这条约定不成立。
- **闸门**（退出码即判据，只读检查、`--apply` 才写）：`l2d_texorder_check.py`。
- **完整性对账**（另一类静默失败：解码 `except: continue` 悄悄少一张，结构仍合法）：
  逐模型比 源 bundle 的 `Texture2D` 清单 vs 磁盘 PNG，报 `missing / extra / 命名异常`。
- **⚠️ 验收必须包含"逐张看图"**：加载成功、`getDrawableCount()`、参数跨帧 min/max、帧哈希在变——
  在错绑这一类故障下**全部为真**。代理指标只能证"没死"，不能证"对"。
  看图工具要现成（否则它自然被代理指标顶替），且**判据要写明"和什么比"**：
  本技能实测把一张"人躺在地上、腿朝镜头"的正常前缩透视误判过一次"姿势反常"，
  拿同皮肤的静态立绘一比即证伪。可比对象优先级：同皮肤静态立绘 > 同批未改动对照组 > 权威外部实现。
- **局部色差先还原到具体 drawable 与 UV 原图**：依次排除 PartOpacity、部件颜色覆盖、材质颜色和环境层，
  再逐点命中、逐片隐藏，并裁出该 mesh 的官方贴图区域。原图本身的颜色不是网页调色 bug；
  只有游戏同帧证明透明度或混合时序不同，才允许改运行时。无头慢帧的模型 `elapsedTime` 可被 capped delta
  拖慢，不能拿墙钟超过 `Duration` 断言动作被截断。

## 7. 无头验证判据（配合 CDP）

### 7.0 自研管线必须找**外部权威实现**做基准，自证清白一定会漏

**教训**：碧蓝 Live2D 的 motion3.json 控制点格式错了整整一个量级（见 §6.5），但
曲线数、时长、参数名映射、量程、空壳率**全部校验通过**，`hit_verify` 也是 806/807 全绿——
因为这些都只验证"结构自洽"，不验证"和原作一样"。用户反馈"部件各动各的、像刚学建模的人做的"
持续了好几轮，我先后误判成呼吸层、误判成插值护栏，**直到拿到同模型的权威导出才一次锁定**。

可用的外部基准（同一批游戏模型、成熟 Cubism 实现）：
```
https://static.l2d.su/azurlane/live2d/<key>/<key>.model3.json
https://static.l2d.su/azurlane/live2d/<key>/motions/<组>.motion3.json   # 注意 motions/ 复数
```
路径规律是从它的 SPA bundle（`/assets/index-*.js`）里 grep `model3.json` 模板反查出来的；
只覆盖部分模型（抽样 8/14），404 就跳过。比对**逐曲线按运行时真实语义采样求值**
（linear 插值 / stepped 取起点 / bezier 在 `AreBeziersRestricted` 下用归一化时间直接当贝塞尔参数），
判据：组与曲线集合零缺失、**关键帧零不一致**、偏差中位 ≤0.5、偏差>0.5 占比 ≤12%
（12% 是按"结构完全正确时的真实残差"校准的，不是拍脑袋）。

**没有外部基准时的次优锚点**：① 目标实现的录屏/截图做目视基准；② 用**不经过被测映射**的
可见语义点反查（如"屏幕上的头/胸/髋三点应分别落入对应判定框"）；③ 逐字段 diff 对照组证零回退。
只做"自己算一遍再和自己比"的回归 = 验证自洽性，不是验证正确性。

- **判"动作真的有效"要同时满足两条**：① 正在播的 motion 的 `_motionData.curveCount > 0`；
  ② 取该 motion 自己的曲线 Id，`getParameterValueById` / `getPartOpacityById` 的值随时间变化。
  只看 `state.currentGroup` 变了没有，会让 `"Curves": []` 的空壳全部绿灯通过
  （本项目就曾因此报出"260/260 全通过"，而实际 57% 是空壳、其余曲线名全错）。
  按部位点击的断言同理：别只断言组名标签，要断言内容。
- **采样必须在 clip 时长内高频密采，不能在载入若干秒后才比对两点**：本项目运行时把**每条 idle 都解析成 `isLoop:false`**（与 motion3 的 `Meta.Loop:true` 无关），idle 播完一遍即回静帧、`state.currentGroup` 归 null、参数回落到基准。若"载入→等 9~12s→两次快照逐参数相减"，短 idle（5~8s）早已播完 ⇒ 假报 `moved=0`（曾据此误判新换入的 `bunao_3`/`guanghui_9` 坏了）。**正确做法**：载入并进入该 clip 后，每 ~420ms 推一帧（手动 `PIXI.Ticker.shared.tick()+app.render()`）、**累积每个参数跨帧 min/max**，判据=「播放窗口内 `max-min>1e-3` 的参数条数 > 0」。另注意手动 `startMotion(group,0,FORCE)` 会与页面自动播相互打断，验证"用户打开即所见"时**别再手动 startMotion**，直接密采。

批量验证 260 个模型时的做法（驱动细节见 `headless-chrome-cdp-batch-export`）：

- 页面内串行遍历：`await renderLive2D(ship, sk)` → 等 1.5~2s → 读 `state.currentGroup` 与 `motionManager.definitions` 数。每轮先 `stopLive2D()` 释放，否则 WebGL 上下文/纹理堆积。
- 断言落在**产品语义**上，不要落在"我猜它不该命中"上。例：断言"有判定区的模型任何点击都不该播出 `touch_*/tap*` 兜底组"，而不是"点某个自算的空白点不该有反应"——后者会因 `toGlobal → 屏幕坐标 → toLocal` 往返误差在极端点被放大而恒失败。
- 冷启动（删过 profile 后）页面里访问 `window.GALLERY` 之类全局数据要先轮询等待，否则 `ReferenceError`。
- **两个 chrome 实例并发跑 CDP 会互相抢**，报 `Execution context was destroyed`；批量验证要串行。
- 清理残留 chrome 必须按 `--user-data-dir` 精确匹配进程命令行再 kill，**绝不能按进程名全杀**（会误杀用户自己的浏览器）。

### 7.1 全库规模（数百模型）必须分批起新 Chrome

上面"每轮 `stopLive2D()` 释放"只能撑一小段：**单个 headless Chrome 顺序加载约 110 个模型后 WebGL 上下文耗尽**，CDP 连接断，报 `Connection to remote host was lost`（标签崩溃），与 `l2d_sweep` 的"单次 evaluate 卡住/断连"同类。靠单进程 + 手动释放扛不住全库，必须**换成分批新进程**：

- **切批**：用 `--only "k1,k2,..."` 逗号清单把模型切成 **~40 个一批**（本项目 269 → 4 批），**每批一个全新 Chrome**（每次调用只起一次进程），而不是一个长循环从头跑到尾。
- **冷启动首模型易报错**：每批新进程加载的第一个模型常撞 `window.GALLERY 未就绪` / `stopLive2D is not defined`（harness artifact，非模型问题）。对策：给每批 `--only` 清单**头部塞一个已知良好的预热模型**（如 `lingbo`，不计入统计），或对报错的首项单独复跑；一旦 warm 起来同模型即 3/3。
- **汇总口径 = 按 key 去重取最优**：合并所有分批日志，同一模型 key 在任一批 `ok` 即算 `ok`，避免某批崩溃漏记被误判成回退。
- 实测：分批后 **269/269 覆盖、806/807 命中**，唯一 miss `z46_3`（Special 框嵌套在 Body 内）是 §4 记录的既有"归一化中心距离"歧义，非本轮回退。

### 7.2 验证前端自己挂的逻辑，必须驱动页面的真实入口

复位、淡出、随机变体这类逻辑挂在页面的 `play()` 上（下拉框 onchange / 点击 handler / 按钮）。
探针直接 `mm.startMotion(g,0,FORCE)` 会**整层绕过它**，于是"复位没生效"其实是"根本没进被改的那段代码"——
2026-09-23 本项目就据此把一个**正确的**修复误判成无效。

```js
const sel = document.getElementById('l2Motion');
if (!sel) return JSON.stringify({ err: '动作下拉框不存在，无法走真实播放路径' });  // 不许回落假路径
sel.value = grp; sel.onchange();                        // ✓ 真实路径
// mm.startMotion(grp, 0, MP.FORCE);                    // ✗ 绕过前端交互层
const started = mm.state.currentGroup;                  // 必须回读：区分「静默失败」与「没复位」
```

handler 缺失时探针要**显式报错**，绝不回落到 `mm.startMotion` 继续测——回落等于自造假阴性。
验收判据（工具 `scripts/diag/l2d_touchidle_probe.py`）：before 出画 53 → mid 57（clip 生效）→
after **53（与 before 相等）**，且位移 >0.3 的判定区数 = **0**。

### 7.3 CDP 就绪必须三件同时成立——`about:blank` 的 `readyState` 天生就是 `'complete'`

**症状**（会被误判成产品坏了）：探针一连上就报
`ERR openShip is not defined` / `openShip is undefined` /
`Cannot read properties of undefined (reading 'internalModel')` / `Execution context was destroyed`。

**根因**：CDP 连上 tab 的瞬间，执行上下文可能还是 `about:blank`，而
`about:blank` 的 `document.readyState` **天生就是 `'complete'`**。于是

```js
while (document.readyState !== 'complete') sleep();   // ✗ 第一次判就放行
```

这个门槛形同不存在，后续所有 `Runtime.evaluate` 都打在空白页上。

**实测指纹**（空白上下文 vs 真实页面）：

| 判据 | `about:blank` | 真实页面 |
|---|---|---|
| `document.URL` | `about:blank` | 目标 URL |
| `document.scripts.length` | 0 | 多个 |
| `document.documentElement.outerHTML.length` | 39 | 数十万 |
| `window.GALLERY` | `false`/undefined | 对象 |
| 时间线 | 连上即刻 | **41~43 秒**才 complete（263KB html + vendor + 索引） |

**正确判据（三件同时成立，缺一不可）**：

1. `location.href` 真的等于目标（含 query / `#` 差异归一）
2. `document.readyState === 'complete'`
3. **业务标志在**（如 `typeof window.GALLERY === 'object'`）—— 这一条才是真正区分
   「页面加载完了」与「执行上下文还没换过去」的判据

固化实现：`scripts/diag/cdp_wait.py` 的 `wait_ready(ev, want_url, budget, flag)`，
返回 `ok` + 实际耗时，超时给出最后观测到的三项状态。踩坑补充：

- 等待中的 `continue` **不要计入重试预算**，否则慢页面（本项目 41s）会被判超时。
- 连 `/json` 列表时 `chrome-extension` 的 `background_page` 会混进来，
  **必须按目标 URL 子串过滤 tab**（如 `gallery_v2`），不能取列表第 0 个。
- 页面级就绪 ≠ 模型级就绪：本项目点完 live2d tab 后模型进舞台还要更久，
  「45s 内模型未进入舞台」是模型级超时，别拿它反推页面没加载好。

## 8. 落地检查清单

- [ ] 三件套版本成对且按序加载；vendor 相对路径在页面上下文里 `fetch` 验证过
- [ ] `startMotion` 显式 index + `MotionPriority.FORCE`
- [ ] 用 `state.currentGroup`（等待后）证明动作真的在播，不靠帧比对
- [ ] fit 基准取 `internalModel.width`，且 fit 幂等（ResizeObserver 多次触发不放大）
- [ ] 部位命中实时读框；兜底只给无 HitAreas 的模型；容差 2%
- [ ] 裸滚轮不被劫持；`pointercancel`/`blur` 解除拖拽；平移钳制
- [ ] `stopLive2D()` 里 `app.destroy()` + `off()` 都做
- [ ] 无头批量验证：全量命中率与失败清单，含"无判定区"模型列表
- [ ] 参数残留复位：断言 `paramSets[idleGroup]` 非空；「clip 驱动 − idle 驱动」差集写回 moc3 默认值；复位探针走页面 `play()` 入口，after 出画数 == before 出画数
- [ ] 全库规模（数百模型）分批起新 Chrome（~40/批），首模型预热重跑、各批日志按 key 去重取最优
- [ ] 补占位 HitAreas：Id 逐字节确认是 moc3 drawable、Name 取该模型真实存在的组（候选小写回落）、仅替换 Id⊆{HitArea,HitArea2}、改后 sha256 清单证"仅 N 文件且仅 HitAreas 字段变"
- [ ] `Textures` 清单按名中数字归一 + 闸门跑到退出码 0；源 bundle `Texture2D` 清单与磁盘 PNG 对账 missing/extra/命名异常全为 0
- [ ] **逐张看图**（走页面真实入口、按 canvas 裁剪只截模型区）：新 bundle 换入后必做，且指明"和什么比"；代理指标全绿不构成完成证据
- [ ] 接了语音/台词层 → 过 §9 的九条（自持 Audio、等表再开播、按皮肤序号直取、正文与音频同源、字幕在全屏目标内、audio 可见高度、CDP 反向证据 + 阴性对照、"有正文无音频"独立一档不造假控件、"没声"先分清是没接上还是上游没下发）


## 深入参考（按需加载，不要一次全读）

1. **不要用运行时库的 Sound 通道**（`definitions[g][0].Sound`）。那条由 SoundManager 托管，**下一条动作一 `startMotion` 就把上一条 dispose 掉**；而 idle 播完会自动回落 idle ⇒ 凡是"动作时长 < 语音时长"的组都会话说一半被掐（实测 `touch_head` 动作 5.17s、语音 9.24s，在 `currentTime=4.48s` 处被 `pause`）。改成**页面自持一个 Audio 元素**：只有用户再次触发、切标签、换皮肤才打断，运行时回落 idle 不打断。⚠️ 动作时长本身是忠实的（`Meta.Duration` == 曲线末帧 == 源 clip），别去数据层找原因。
2. **首播竞态**：语音表是异步 `fetch` 的，模型就绪那一瞬播的动作拿不到 Sound ⇒ 表现成"第一个动作没声音，之后才有"。开播前 `await` 表到位。**加了台词层之后要把正文表一起等**，否则同样的位置换成"有声没字幕"。
3. **取词按皮肤序号，不许随机抽**：cue 名尾部的 `_N` 是**该语音包内的皮肤档位**，不是"同一条台词的随机变体"。导出侧按本皮肤档位选档，前端一律直取。当成变体随机抽的后果：三皮肤船有 2/3 概率播到**别的皮肤**的台词，且 `_9`（改造皮肤）永远取不到。⚠️ 但**这个档位不等于皮肤行 id 的末位**——皮肤序号 ≥10 之后游戏给新皮肤换了号段（第二位 0→3，末位变成批次内顺序号），把两者当同一个数就是 §86 那次整页台词派错船的起点。另：**画法变体（同一张皮肤的另一幅画，如 `_n`/`_hx` 后缀）不是另一张皮肤**，做"一个目录名分一个档位"这类分配时要把它们排除、直接继承本皮肤，否则变体占掉别人的档。
4. **正文与音频必须同源——"同一档位"，不是"同一行"**：❌ 旧写法 `皮肤行id = cv*10 + idx`（拿语音包号和档位反推主键）在皮肤序号 ≥10 处会**进位撞进下一艘船的那一行**：行存在、正文非空，`if not row` 这类护栏根本不响，只有"字幕比语音短"这种人耳判得住的矛盾会露出来。⇒ 行 id 要**按皮肤名查权威表得到**（查到后回查那一行的归属是不是本皮肤），且台词表里存 `cv`/`idx` 字段的情况极少，别指望反推。
   两层取值规则：音频用的是**本皮肤档**文件的槽位 ⇒ 正文只许取这一档自己的词，取不到就**空着**（宁缺勿错派）；音频落在**基础档**的船级类别（誓约/资料/委托/强化，皮肤行里通常没这些字段）⇒ 回退到本体那一行。同一 painting 有多行时（META/联动另开一档），要**优先取与音频同一个语音包**的那一行。
   类别名之间的对应（cue 类别 / Live2D 动作组 / 触摸槽 / 台词正文字段）全查 `character_voice` 的 `key ↔ resource_key ↔ l2d_action`，**先断言一个运行时名不对多个字段**（有歧义就拒绝，别猜）。
   ⚠️ 还有一类没有来源的：**活动限定变体**（cue 名带 `_ex<code>`，与本体同 `cat`）在台词表里通常**没有**对应字段 ⇒ 前端必须给它独立标签且**不配字幕**，并按 `cat` 取值的地方把它排除掉；否则同一个类别出两行、字幕一模一样（实测 15319 行）。
5. **字幕条必须挂在"会被 `requestFullscreen()` 的那个元素"里面**。各视图通常把自己的全屏按钮做成 `容器.requestFullscreen()`，全屏时**只有那棵子树**被渲染出去；字幕若挂在容器外面（例如挂在上一层 flex 容器上）就是"全屏没台词"。又因为各视图会 `el.innerHTML=...` 整块重写，这个节点要**按需取用/重建**，不能常驻在骨架里。
6. **`<audio controls>` 在列向 flex 容器里会被压成 0 高**：`flex:1` 展开是 `flex-basis:0%`，容器高度由内容决定时没有剩余空间可长 ⇒ 播放器看不见（点都点不到），但行还在。写 `flex:none` + 固定高，判据量 `getBoundingClientRect().height`。
7. **验收（CDP 无头）七条判据**：① 走真实 UI 路径（点语音按钮 / 点画面 / 点部位），不直接调 `startMotion` 或页面内部函数；② 在页面脚本执行前包住 `window.Audio`，断言新实例的 `src` **属于本皮肤档位**且 `currentTime` 在涨——**轮询到真的走秒**，固定等 1.5s 会把正常文件读成 `cur=0` 报假失败；③ 字幕**逐字**等于表里该槽位正文，且"谁在说"那行是中文类别名（内部键 `complete`/`touch_body` 等于把实现细节露给用户）；④ 开关类改动必须拿到**反向证据**：关 A ⇒ 只剩 B、关 B ⇒ 只剩 A，只验"开着时能用"不算；⑤ 挑一条"**有音频但游戏本来没写词**"的槽位做阴性对照（必须出声且**不弹空字幕框**，这同时挡住"字幕残留上一条"）；⑥ 探针不许依赖上一轮状态——无头 Chrome 被 kill 时不保证把 `localStorage` 落盘，下一轮开局开关可能是关的，**每轮先设基线**；⑦ 取不到页面状态要**硬失败**（顶层 `let` 不挂 `window`，用裸名取；返回非 JSON 直接 raise），绝不让"没测到"长得像"测过了"。
8. **"有正文、没有音频"要有独立一档，且绝对不许伪造播放器**（2026-09-27）：一批皮肤的语音主包没随资产下发、台词表里却齐全。
   三处一起改才通：词表要**多跑一趟**（这类皮肤不在语音表里 ⇒ 由语音表派生的键表收不到它们）、索引要有一个
   "只有文本"的计数位（`voiceText`，且**只在无音频条目上写**，别改动 `voiceCount` 的语义）、标签页的放行判据换成
   `有音频 || 有文本`。渲染时这类行**不生成 `<audio>`**——装了就是个点了不响的假控件；验收把这条当反向证据
   （页面 audio 数只允许等于"确实有文件"那一节的条数）。另：文本类内容要有一条**内容形状断言**（页面上不许出现
   `{namecode:NN}` 这类运行时占位符），结构判据全绿也拦不住"把占位符直接端给用户"。
9. **"这一格没声"有两种，别用一条推理打包回答**（2026-10-02）：**我们没接上**（权威表里有这一行、包也在，只是归属
   算错）vs **上游根本没给这个实体下发录音**（有自己的行但包号不在盘上）——修法完全相反，前者改代码、后者改了就是
   造假。分开它要用**两条互相独立的事实**：表里那一行的主键（→ 包号）逐号去源包目录与已解码目录各查一次。
   ⚠️ 两个代理指标都不许当证据：`voice_actor=-1` 在剧情/变体实体上是哨兵值（不等于无 CV）；"整个号段都不在"是
   按前缀归纳，同一个大段里往往有别的号是下发的 ⇒ 只能**逐包号**判。

## 10. 单模型目视页（l2d_visual.html）的 motion 播放 与 model3 资源重写（2026-10-16，version 1.7.0）

- **动画组来源**：model3 的 **`FileReferences.Motions`**（`{组名:[{url}]}`）**不在顶层 `motions`**；运行时读
  `motionManager.definitions`（键即组名）。
- **选组只认键集存在性**（`clip in definitions`）。⚠️ **`definitions[g].length` 懒加载前恒 0**，拿它当
  「组存在」判据会误杀真实组（`main_1`/`idle3`）→ fallback 播成 `idle6`/`idle2` → 表现成「动作不对应
  所请求 clip」。**切勿用 length/返回值判「组是否存在」，只看键在不在。**
- **播放直呼** `model.motion(group, idx)`（priority 默认 2）；不要遍历候选组 / 定时重试 / 自选 idx。
  **不要 FORCE(3)**：强制打断当前动作、整体换行为，常被用户拒。
- **资源 404 → 黑屏**：pixi 把 model3 **完整 URL（含文件名）当资源 base 目录**，请求
  `<dir>/<name>.model3.json/<res>`；server 需 rewrite 回 `<dir>/<res>` + 尾斜杠兜底（`scripts/diag/serve_live2d.py`）。
- **验证走页面启动路径**：`scripts/diag/vis_auto_l2d.py` 不手动调 play，只等页面 `setTimeout` 自动播、
  再轮询参数振幅；**headless 过 ≠ 实机过**，中间只差缓存（实机硬刷/无痕后再判）。
- 完整根因、排除假设与三链接验收见 `docs/TROUBLESHOOTING.md` §117、操作流程见 WORKFLOWS WF-30。

## 11. 画质：渲染分辨率（DPR）怎么提、怎么验（2026-10-17，version 1.8.0）

场景：Live2D/Spine 在高 DPI 屏糊了，要把渲染 buffer 从 1x 提到 ≥2x。判据量 **canvas buffer**，
不靠截图（headless DPR=1 看不出 2x）。

- **Live2D**：`new PIXI.Application({..., resolution:Math.max(2, dpr), autoDensity:true})`。
  vendored pixi `RESOLUTION` 默认 **1**，不显式传 resolution 就是 1x；`autoDensity` 必须成对
  （只加 resolution 会让 canvas CSS 尺寸撑垮布局）。P1440/4K 屏 dpr>2 时取 dpr 倍率。
- **Spine**：`resize()` 里 `cv.width = round(wrap.clientWidth*dpr)`；且帧循环**每帧**比对
  `buffer vs CSS×DPR` 偏差即重建（拖动跨 DPR 显示器、全屏进出会变，用事件监听会漏）。
- **命中/取景不受影响**：Live2D 命中走 `mdl.toLocal(clientX-rect.left, clientY-rect.top)`
  （pixi 官方坐标转换自动处理 resolution），取景用 CSS `clientWidth/Height`——跟渲染 buffer 解耦，
  所以 resolution/autoDensity **不会**破坏命中几何。Spine `fit()/pixelFit()` 用 `cv.width`
  自身乘 DPR 内部自洽，构图不变。
- **验收探针**：`scripts/diag/l2d_spine_dpr_verify.py`（真实点击路径读 `app.view.width` /
  `spcwrap canvas.width` 对比 CSS×DPR，4 样本：live2d=2x、spine=CSS×DPR 全 PASS）。
- **⚠️ 无头只验到「≥2x 成立」**（dpr=1 时 `want=max(2,1)=2`）；真实高 DPI 观感须用户真机确认。
- **踩坑**：本机可能没 Chrome（只有 Edge），项目多数无头脚本硬编码 Chrome 路径 →
  `FileNotFoundError [WinError 2]`（wf16 全挂）。**别当成产品缺陷**；自建探针带 Chrome/Edge 候选列表。
- 完整判据/步骤/排除假设见 `docs/TROUBLESHOOTING.md` §118、操作流程见 WORKFLOWS WF-31。

## 12. 动作回落语义：idle 变体判定与映射表（2026-10-17，version 1.9.0）

场景：非 idle 动作播完，想回落「最衔接的待机变体」（方案 B），而不是固定回落 idle。要点在三层回落语义 +
idle 变体判定。

- **idle 待机变体 = 只认 `^(idle\d*)$`**。home/main_*/login 是**场景长动画**（宿舍/主界面滑/登录），
  **不是**循环站姿变体——别把它们塞进 idleSet：用户实测播 home/main_1/2/3 会「无限自循环停不下来」。
  数据侧 `scripts/build_motion_chain_map.py` 的 `IDLE_RE` 决定此判定，写进 `motion_chain.json` 的
  `idle_groups`，前端 `idleSet = new Set(idle_groups)` 直接用。
- **三层回落语义**（在 `mm.startRandomMotion` 接管回调里，按 `lastGroup` 分类）：
  ① `touch_drag*` → 回落 drag 自身（配合 `createMotion` 对 idle/drag 组 `setIsLoop` 持续循环）；
  ② 长动画（`!idleSet.has(lg) && !/^touch_idle/`）→ 2026-10-19 前是固定回 `idleGroup`；**新语义见 §12.1**；
  ③ `touch_idle*` → 查 `chainModel.chain[lg].best`（末帧 vs 待机首帧差异度，口径见 WF-32）。
  回落目标确定后同步更新 bar 的 `#l2Curr` 动态标签（播动作显示动作名、回落后显示待机组名）。
- **回落必须直接 `mm.startMotion(best, idx, IDLE优先级)`**，**不能**调库 `startRandomMotion`：它只在
  「已加载进 motionGroups」的条目里筛（见 §3），变体组从未播过 → motionGroups 空 → 静默返回 false，
  回落永不触发，currentGroup 卡在动作组。
- **`.includes` 空数组恒 false**：全量启用闸若写成 `SAMPLE_ONLY.includes(sk.key)`，在 `SAMPLE_ONLY=[]`
  时**全库禁用**（`[].includes(x)` 恒 false → chainSrc=null → idleSet 只剩 idleGroup，所有 touch_idle
  退化成默认 idle）。正确写法 `SAMPLE_ONLY.length===0 || SAMPLE_ONLY.includes(sk.key)`。
- **启发式 best 会随候选集漂移**：idle_groups 候选数一变（如剔除 home/main_*/login），norm 重排后 best
  可能改变（aersasi_2 touch_idle1：idle3→idle）。因此**验证探针的 expected 必须从表动态读 best**，
  别手写一个会漂的值。
- **无头验证回落**：headless 软渲染帧率低（1~2fps），长动画墙钟播不完 → `isFinished` 永不 true →
  自然回落不触发（**非产品 bug**，真机 60fps 正常）。探针用 `mm.queueManager.stopAllMotions()` 模拟
  动作结束，触发与自然播完**完全一致**的 complete→shouldRequestIdleMotion→startRandomMotion 回调链。
- 完整判据/踩坑：docs/TROUBLESHOOTING.md §120、操作流程见 WORKFLOWS WF-33。

### 12.1 2026-10-19 追加：best 要加「明显更优」闸门；黑屏/无候选回默认（version 1.9.1）

只按 `chainModel.chain[lg].best` 无条件回落，会在两种情况下害人：best 只比默认 idle 好 1~2%（伪最优，
等于在两帧几乎一样的姿态里抛硬币）；或 best 组没加载/条目是 fallback（静默失败 ⇒ 画面停在空状态，
用户看到「黑屏」）。落成前端 `_pickFallback`：

1. 条目不存在 / `fallback:true`（无待机候选）→ 默认 `idleGroup`；
2. best 组不在 `definitions` 或长度为 0（懒加载前）→ 默认；
3. 默认 `idleGroup` 也在 `runners_up` 时，必须 `best_norm < 0.85 × default_norm`，否则回默认；
4. 默认组不在候选（没有共同驱动参数）→ 允许 best（如 `zhenzhuhao_2 touch_idle25` nb=0 → idle20）；
5. **`touch_idle*` 例外：即使只差 1% 也必须回 best**（用户 2026-10-19 判据：别把 `touch_idleN` 吞回 `idle`）。
   全库 1,945 个 touch_idle 条目，其中 148 个因此从默认 idle 切到对应变体（aersasi_2 touch_idle2→idle5、
   aersasi_3 touch_idle31→idle1）。

**判据/数据**：aersasi_2 touch_head 的 best=idle5 只比 idle 好 2% → 回 idle；jianye_4 mail 的 best=idle3
（nb 0.0145 vs idle 8866.9）→ 必须走 idle3；z46_4 mission 是 fallback → 回 idle。全库 3,688 个长动作、
810 个 best≠默认，只有明显更优的才采用。**探针 expected 必须用同一套闸门动态算**（旧版把「长动作=idle」
写死，14 条全 PASS 却掩盖了 810 个动作）。

**「黑屏」取证**：全库 8,051 个 motion3 中 0 条以「所有 PartOpacity 归零」结束、1,033 条 Model/Opacity
曲线也 0 条以 0 结束 ⇒ 数据层没有「淡出到黑」的 clip；黑屏更像回落到未加载组后 startRandomMotion
静默失败。无头 ~2fps 不足以判高频观感，需真机对照。

**回落竞态（2026-10-19 实修）**：目标变体未预加载时 `startMotion` 要 fetch，期间库每帧再请求随机待机，
默认 idle 会抢先（label 已是 idle2、currentGroup 仍是 idle）。三件套：回落前 `mm.state.complete()`；
`startMotion(..., NORMAL=2)` 压过正在播的 IDLE(1)；记 pending 目标、最多 10s 内拒绝后续 `startRandomMotion`。
探针 `forceEnd` 也要先 `state.complete()` 再 `stopAllMotions()`，否则优先级残留 = 假 FAIL。完整判据：§124 / WF-37。


## 13. MultiplyColor / ScreenColor：0.4.0 运行时会整层丢色（2026-10-19，version 1.9.2）

moc3 4.2+ 给每个 drawable 存了 `MultiplyColor` 与 `ScreenColor`。游戏里大量用它们做：
- **multiply=[0,0,0,1]**：阴影/描边/分屏遮罩层（应压黑）；
- **screen=[1,1,1,1]**：白色填充的剪影（本例倒酒的白瓶白杯）。

`pixi-live2d-display 0.4.0` 的 Cubism 渲染器**只认模型级 u_baseColor**，全文搜 `multiplyColor` 0 命中；颜色数组其实在 `coreModel._model.drawables.multiplyColors / .screenColors`（`Float32Array`）。丢弃的后果：该黑的层被画成原色 → **分割线虚影/白边**；该白填充的层被画成贴图 → **和游戏画面不一致**。

**修法（最小补丁，别换栈）**：三个 fragment shader 加 `u_multiplyColor/u_screenColor`，`setupShaderProgram` 按 `renderer._drawableIndex` 取色，`doDrawModel` 每次 `drawMesh` 前记索引。公式：

```
texColor.rgb = texColor.rgb * u_multiplyColor.rgb;
texColor.rgb = (texColor.rgb + u_screenColor.rgb * texColor.a) - (texColor.rgb * u_screenColor.rgb);
```

**红线**：颜色数组缺失时必须回落 `multiply=[1,1,1,1] / screen=[0,0,0,1]`，否则默认模型整块变黑（首版实测）。读色层级是 `renderer.getModel()._model.drawables`，不是 `renderer.getModel().drawables`。

**不要升 0.5.0-beta**：它支持颜色但要 Pixi 7；当前栈 6.5.2，换上后 `Live2DModel.from` 不 resolve。补丁版要入库（`gallery_src/vendor/live2d/...-patched.js`）+ MANIFEST `local` 源，否则换机器 fetch 会拉回原版。

**验收**：`ougen_8 idle8` 分割线虚影消失、`touch_idle17` 白瓶白杯出现；再抽 3 个默认色模型确认没变黑；`hit_verify.py --only ougen_8` WIRING=0。完整取证：§125 / WF-38。

## 14. 回落三层语义 / 看门狗 / 自动刷新 / login / 眼动（2026-10-19，version 1.9.4）

**回落（唯一定义）**：touch_idle* 用 `norm`、touch_drag* 用 `raw_sse` 查表 best；**不做覆盖度排除**（覆盖度会误杀 idle9 这种低覆盖但末帧完全重合的候选，反而选 idle11）。touch_drag* 按住时强制 loop、松手回表 best；其它长动作默认 idle；只有 idle* 自循环。不要给长动作加“最佳衔接”闸门/覆盖度排序（2026-10-19 试过，ougen 会从 idle9 变 idle13，用户判不衔接，已回退）。

**卡最后一帧**：库的 `shouldRequestIdleMotion` 不一定及时触发；在 `app.ticker` 检测 `currentGroup==null` 且不在回落中 → 下一帧 `startMotion(dst,0,NORMAL)`。

**自动更新**：索引重建（`build_gallery_index.py`）写 index 前跑 `build_motion_chain_map.py --write`，失败拒绝写 index。

**开场 login**：`OPT.login` 默认关；FORCE 启动（NORMAL 压不过初始 idle），用户切动作前 `state.complete()`。

**眼神**：`OPT.eye` 默认开；LOW 优先级 ticker 直接写 `ParamEyeBallX/Y`（写在 update 里会被 `loadParameters()` 覆盖）；判据指针右上 → +0.7/+0.6，关闭回 0。

**分屏阶梯**：mask 256→1024/2048 只变细；4x+4096+2D 降采样仍存在，是 artmesh 硬 alpha 露出 (0,0,0) 底色。CSS blur 0.55 可消但整体软；彻底修需改模型 mask/artmesh，运行时不要谎称已根治。

完整取证：§127/§128、WF-40。

**2026-10-19 追加**：mask 缓冲不能固定 1024/2048 —— Cubism 把多个 mask 铺在一张方 RT 上，N 必须 ≥ 画布长边 × √maskCount；按模型自动取 2 的幂（ougen_8 maskCount=9 → 8192）。拖拽互动：把 moc3 的 TouchDrag* 补成互动区（ougen 30+14=44），**Ctrl/⌘+左键拖拽**才触发（普通左键平移），松手按距离播 touch_drag*。

**HitAreas 完整性（2026-10-19）**：`fix_model3.py` 补 moc3 的 `Touch*` 时，动作组先查 `touch_<x>`，没有再退回 `<x>`（TouchIdle6→idle6 这种脱鞋/换装按钮就是被旧规则丢掉的）；TouchDragN 默认播 drag 动作：有 touch_dragN 用同名组，没有按编号轮转现有 drag 组；不能改播 idleN（~~脱鞋是 idle6~~ 误判已修正——见 §15，脱鞋是状态切换不是任何 motion）。

## 15. TouchDragN 不全是动作：状态开关的识别、接线与验证信源（2026-10-20，version 1.10.7）

**识别判据（缺一不可）**：某 TouchDragN 交互对应的参数 ① 在该模型全部 motion3.json 曲线里**零驱动** ② 零 physics3.json Output 驱动 ③ 0..1 值域开关 ④ 参数 Id 与区名同名或显示名是开关语义（「脱鞋」「墨镜」「××on/off」）。游戏里这类交互 = 播 motion（若有）+ **游戏代码直接 set 参数**，视觉过渡由 moc3 keyform 随参数渐变自然产生。碧蓝两种形态：区名→参数名不对应（ougen_8 TouchDrag17→ShoseOff，稀少）与**区名同名参数**（aersasi_2/3、antu_2 通用：点 TouchDragN = 播同名 motion + set 同名 `touch_dragN` 参数）。全库扫描器模式：join `CubismParameter`(GO 名=参数Id) + `CubismDisplayInfoParameterName`(显示名) + `CubismRaycastable`(区名)，三条判据过滤（实例 `scripts/diag/l2d_state_param_scan.py`）。

**接线（零 monkey-patch）**：配置表（模型→[{trigger,id,off,on,dur,label}]）+ `stateApply` 挂 `internalModel` 的 **`beforeModelUpdate`** 事件（vendor 在 physics/pose 之后、`model.update()` 渲染之前 emit）——帧末 `loadParameters()` 会把参数拉回 motion 末态，但下一帧事件里再写，**渲染永远读到状态值**，不与 motionManager 抢管线。切换动画 = tween 逐帧写中间值（easeInOutQuad 0.5s）。⚠️ 配置表是模块级常量时，运行态（`_on`/`_tw`）挂条目对象上会**跨模型实例残留**——每次进模型必须重置，否则重进皮肤带着上一场状态。

**验证信源的选择（截图法三层假阴性，按成本递增别走弯路）**：
1. 全图截图差分：idle 基线抖动（碧蓝大 idle 模型 21~44%）常常 ≥ 状态差异 → 假阴性；
2. 区域化裁剪：裁剪盒若取「点击标记」而非「形变 drawable」的盒照样漏；布局抖动还会让两张截图尺寸不一致；
3. 冻结 ticker + `core.update()` 手动步进：core.update 两帧对比自身不幂等，基线反而 45%，弃。
**两种干净信源**：① **顶点直读**——`setParameterValueById` + `core.update()` + `getDrawableVertexPositions()` 前后对比（形变 drawable 数即证据，配一条必驱动参数如 ParamAngleX 做阳性对照）；② **beforeModelUpdate 探针 listener**（排在产品 stateApply 之后注册）逐帧记录渲染前参数值——看到 tween 中间值与终态往复即闭环「渲染必读到」。形变大（换装/戴墨镜级别）时截图法才可直接用。

**探针时序坑**：算好点击坐标→等几秒→用旧坐标点击 = 假阴性（idle 演进让判定区移位，远超 2% 包围盒容差）。坐标计算与派发必须在**同一次 evaluate 里零间隔完成**。同理，读「参数当前值」要想到帧末 `loadParameters` 拉回——渲染前一刻才是真值。

**focus 区延迟门的时序坑（2026-12-06，version 1.10.125）**：测真源 `checkClickAction` 的 `focus=1 && 播同一动作 → 延迟 0.1s` 时，三条仪器陷阱会连出假阴性：① **focus 区只在特定动作姿态下可见**——待机时 `__l2LocalHitAll` 扫不到，必须在目标动作播放中重新扫；② **"播了动作"≠"动作还在播"**——`currentGroup` 很快回落到 idle，延迟门依赖 `isPlayingNonIdle(g)`，加长等待轮询反而把动作等完 ⇒ `deferred` 恒 0；正确时序是播完固定 ~2.5s 后**立即扫点立即点**（实测判据 `verify_click_confirm_window.py`：deferred +1 PASS）；③ **旧探针全 SKIP 是仪器失灵**——等 `__l2ModelRef` 就绪就开测，但此时 `cg` 还是 `login`、扫点用的是不存在的出口，必须等 `cg≠login` 且 hit 出口真存在。判据口的 `cg` 判据要读**载荷**（`__l2Deferred` 计数增量），不读"动作组名设了没"这种状态标签。

完整取证：§132；实例 ougen_8 脱鞋 + aersasi_2 墨镜；feiteliekaer_4/TouchDrag1 延迟门。

## 16. 残留复位竞态 + headless 时钟伪影（2026-10-20，version 1.10.8）

### 16.1 「消费型状态机 + async 登记」竞态（动作播完不复位的通型）

**通型**：页面侧有「播过什么 → 之后怎么处理」的消费型状态（如残留复位 restTick 的 `played` 集合）。`mm.startMotion` 是 **async**（未预载组先 fetch 再 createMotion，页面侧的登记（如 paramSets）在 resolve 后才发生）。若消费逻辑按帧跑且触发条件（currentGroup 回到 idleSet）在**加载窗口内就成立**（切组是 async、旧组还在），消费会读到**未登记的空集** → 按空集处理 → **这组动作被吞**，后续一切依赖该登记的逻辑静默失效。

**判据（日志形态）**：消费日志出现 `built ... 0`（want 为空）+ 随后 `empty`，而这组动作明明刚播过——不是没播，是被吞了。

**修法**：登记时刻用 `playedAt[g]=performance.now()` 之类的**独立时间戳**；消费前检查「登记未完成 && 加载占位（`motionGroups[g][0]===undefined`）&& 距 play < 超时」→ 本帧跳过不消费；超时按空集消费防死等。超时取网络加载上限量级（本地服务 5s 足够）。

### 16.2 headless 时钟伪影：动作「播不完/不回落」先查时钟再查逻辑

**机制**：vendored pixi-live2d-display 的动作时钟不是 `performance.now()`，是 `elapsedTime += Ticker.shared.deltaMS`（onTickerUpdate 累计、_render 时传 internalModel.update）。**PIXI Ticker 低帧率下 deltaMS 被 maxElapsedMS cap**（headless swiftshader ~1.2s/帧）→ 动作时钟慢于真实时间数倍 → entry 的 `endTime < userTime` finished 判定迟迟不达 → 动作不结束、不回落、与复位渐变交错的稳态残差。

**识别法（三个信号）**：
- entry 快照 `et` 固定、真实时间远超 `st+dur` 仍 `fin:0`；
- `queueManager._userTimeSeconds` 恒 0（该字段不走主时钟，别用它判推进）；
- fadeWeight 却正常推进（0→1）——updateParameters 在跑，只是时钟刻度慢。

**绕开法（验证时序敏感逻辑的标准姿势）**：不要等动作自然 finished——**直接切一个 idleSet 组**（`play('idleX')`）让消费逻辑的触发条件立即成立；开场 login 的 300ms 定时器竞态用 `localStorage.setItem('gallery.opt.v1', '{"login":false}')` + reload 排除。entry/state/调用流三层插桩模板见 `scripts/diag/l2d_motion_state_trace.py`（包 mm.startMotion/startRandomMotion/state.reserve/setCurrent/complete 记调用流 + queueManager._motions 快照）。

**已排除的假设（别重跑）**：restTick 写入被 loadParameters 覆盖（同帧写后读回即推翻——save→load 在同一调用栈，外部 ticker 插不进中间）；cm 实例不同/方法遮蔽（`cm===stage.children[0].internalModel.coreModel` + 原型方法 hasOwnProperty 判定）；FadeOutTime 过长导致对抗（全库缺省=-1 → endTime=ut-1 即时掐，对抗仅 1-2 帧）；物理/呼吸/focus 写 Angle 参数（物理输出不含、breath 已关、focus 写在 save 后被 load 撤销）。

完整取证：§133。

## 17. 状态开关的值域坑 / slider 模式 / restTick 开关豁免（2026-10-21，version 1.10.9）

### 17.1 on/off 不能硬编码——值域坑（墨镜只变深浅的根因）

状态开关参数的值域**不是统一的 0..1**：aersasi_2/touch_drag1 实测范围 **0..10**（`core.getParameterMaximumValue`），硬编码 `on:1` 只到 10% 渐变位 → 观感「只变深浅不是穿戴」。**配置表必须省略 on/off、运行时解析**（on=max、off=min，`getParameterIndex` 拿 ix 后读 min/max）。验证信源：产品逻辑态（`STATE_TOGGLES[key][i]._on` 从 off 变 max）+ 顶点直读形变数（墨镜 on 态 609 drawable 形变）。**帧末 evaluate 读参数值=假阴性**（loadParameters 拉回、stateApply 下一帧才重申）——别用参数直读验证状态切换。

### 17.2 slider 型 drag：拖动调值不是开关

需求形态：某些 TouchDragN 是**拖动位移连续调参数**（颜色深浅类），非穿戴开关。实现要点：条目加 `mode:'slider'`；onDown 时记 `参数初值+起点 x`；onMove 按 `(cx-x0)/240*(max-min)` 连续写值并同步更新 `_on` 快照（stateApply 的每帧重申消费它——闭环成立）；onUp 只结束拖动、值保持。点击（非拖动）slider 区走原 toggle 两端切换。**哪些模型哪些参数是 slider 语义要扫描+游戏对照确认，别拍脑袋接线**。

### 17.3 restTick 必须豁免「形态开关」参数（回落断崖真根因）

**通型**：残留复位逻辑（§21 restTick）把「播过的 clip 驱动、idle 不驱动的参数」拉回默认值。**两态装饰开关**（数据侧识别：≥5 组以定值出现且值集恰 {0, V}，如 antu_2/Param148 ∈{0,10}）也是「idle 不驱动」成员 → 切回 idle 被拉回 0 → **装饰瞬间消失 = 用户报的「回落完全不衔接」**。游戏语义是**状态保持**（拖完戴着）。修法：`build_motion_chain_map.py` 的 `find_switch_params` 把开关集写进表（v2 的 `switch_params`），前端 restTick 的 want 构造排除 `switchParams`。**注意与姿势参数的区分**：姿势基态参数（每个 idle 变体不同值、多态）不满足两态判据，仍正常复位。

### 17.4 回落选组的「漏参数断崖」盲区（计分口径）

只对「动作与 idle 共有参数」求差异的 metric，对**漏参数（idle 无曲线、被拉回 0）的断崖完全盲**——低覆盖候选（leak 84/293）赢过高覆盖（leak 4）。正确口径：**全参数计分**，漏参数按 `(end-0)²` 计入（开关参数例外：前端豁免保持，断崖=0 跳过）。**硬约束方案已否证**：把开关匹配当 idle 候选的硬排除——姿势组合参数混进开关集 → 全候选被排除 → 退回软分 = 约束白做；且排除路径返回占位分 0.0 会污染排序。

完整取证：§135；判据工具 `scripts/diag/l2d_pose_anchor_pick.py`（锚点）+ motion_chain.json v2。

## 18. 真实浏览器取证通路 + 渲染路径偏差（2026-10-23，version 1.10.10）

**为什么需要**：模型在 headless 全绿、用户真实浏览器却有部件缺失时，继续在 headless 里换参数只是空转。
缺的往往不是"更多假说"，而是**在用户那一层环境里取数**的能力。

### 18.1 页面侧三个取证参数（正本 `gallery_src/index.html` 末尾初始化段）
- `?ship=<id>`：打开即直达模型（+自动切 Live2D 标签）。
- `?motion=<组名>`：模型就绪后**走页面自己的 `window.__l2play`** 自动播该动作。
  ⚠️ 诊断脚本直接调 `motionManager.startMotion` 会绕过语音/标签/回落映射，是典型假阴性（本项目 AGENTS.md 明令禁止）。
- `?diagpost=<url>&diagframes=N&diagstep=ms`：把**全部 drawable** 的 `op/vis/ro/bbox` + WebGL
  vendor/renderer + Hand 参数值 POST 回本地接收端（`scripts/diag/hand_diag_sink.py`）。
  ⇒ 用户/默认 profile 环境**零操作**就能拿到与 headless 同格式的数据做逐一对照。
- 参数不支持时的表现：不带 `ship` 也要能执行 `diagpost`（把两者放在同一个 IIFE 里时，
  早退 `if(!sp) return;` 会让回传代码整段失效——本项目踩过）。

### 18.2 判据：headless 对账必须走真 GPU
`--use-angle=swiftshader`（软件渲染）与真 GPU（D3D11）在 **drawable 的 `vis` 上会不同**：
实测同一模型同一动作，`ArtMesh255~258`（op=1）在 SwiftShader 下 `vis=1`、真 GPU 下 `vis=0`，
真 GPU 与用户浏览器（ANGLE/NVIDIA D3D11）一致。
⇒ 凡是对账「可见性 / 像素」，headless 必须 `--gpu`；把 `WEBGL_debug_renderer_info` 的 renderer 字符串
随数据一起回传，当场就能核对两侧是否同一路径。**不要用软件渲染的绿旗去否证真实浏览器的问题。**

### 18.3 判据必须落在正确的 mesh 上（否则一直是盲的）
用手指/手掌这类无语义命名的 mesh 时，"猜一组 ArtMesh 编号当手部"会静默失效：本项目 §136 猜的
7 个 ArtMesh 全部不是皮肤部件，据此得出的"手部正常"结论无意义。
⇒ 用**逐 mesh 隔离渲染扫描**（patch `getDrawableOpacity` 只留目标 → render → 统计肤色占比）。
肤色占比 >0.9 的才是皮肤部件；再按 bbox 位置区分脸/手。
对"op=1 却 vis=0"的部件，用**叠加式强制显示**（只把目标 `getDrawableDynamicFlagIsVisible` patch 成 true，
其余保持原值，比较 patch 前后像素差异）定性：差异区就是该部件本身，避免把遮罩关系打乱。

### 18.4 坑：解构方法引用会丢 this，诊断 ticker 静默死亡
```js
const dvis = core.getDrawableDynamicFlagIsVisible;  // ✗ this 丢失，内部 this._model 报错
const dvis = (i) => core.getDrawableDynamicFlagIsVisible(i);  // ✓
```
外层再套 `try{...}catch(e){}` 空吞 → 诊断面板永远空白，看起来像"没有异常"。
⇒ 诊断/调试代码的 catch **必须把异常写进可读位置**（本项目把 `e.stack` 前两行写进诊断面板后一眼定位）。

### 18.5 用户环境复现失败时的正确交付
1. 先穷举**可自动化**的维度并逐条否证（DPR/有头/系统 DPI/全屏/动作切换残留/完整周期/数据版本/mask/model3），
   把否证结论连同"判据方法"一起入库——否证本身也是资产。
2. 打通 `?ship=&motion=&diagpost=` 后，剩下唯一一环是**人眼确认现象是否仍存在**；
   这时向用户要的不是"帮我跑脚本"，而是"打开这个链接看一眼，红框落在哪/数值板最后一行是多少"。

**涉及**：`gallery_src/index.html`（三个取证参数）、`scripts/diag/l2d_hand_probe.py`、
`scripts/diag/hand_diag_sink.py`、`scripts/diag/l2d_motion_curve_diff.py`、`scripts/diag/hand_skin_map.py`。

## 19. 部件「该显示却不显示」先找参数，不要先怀疑渲染（2026-10-23，version 1.10.11）

### 19.1 判据：`--findop` 直接点名控制参数
Cubism 高层 API 不暴露「哪个参数控制这个 drawable 的透明度」。做法是**逐参数试极值**：
对每个 `parameters.ids` 设 `min`/`max` → `core.update()` → 读 `getDrawableOpacity`，
`opacity` 或 `dynamicFlagIsVisible` 翻转的就是控制参数。一次扫描（582 参数）即可点名，
比逐帧截图差分快一个数量级。

实证（ougen_8 左腿）：`Param211=30 → 腿 op=1`；`=0 → op=0`。
再回 motion3.json 比对：`home`/`login` 把它钉在 30，idle 系列只写 `[0,8]` 残值
⇒ 「进模型少条腿、点某个区反而出现」的完整因果。

### 19.2 场景级姿势开关要「钉基线」，且只钉未驱动项
换装/场景类参数（腿、道具、装饰）的正确值常由**主界面动作**（home/login）决定，
在待机 idle 里只留接近 0 的残值。播放器从 idle 起步就会缺件。
修法：每帧在 `beforeModelUpdate`（motion 之后、渲染之前）钉回基线值，
**但必须跳过「当前动作组有曲线驱动」的参数**，否则会盖掉动作本身的曲线。

### 19.3 回落口径：raw_sse 与 norm 会背离，别假设归一化更合理
`norm = Σ(d/range)²/N`（range = 该参数在各待机候选首帧间的值域）会让
**实际几何差异最大的候选**拿到最小 norm：ougen_8/touch_idle14 的 idle5 raw 排名 11 / norm 排名 1，
而正确答案 idle9 raw 排名 1 / norm 排名 11。
判据：把两个口径的完整排行都打出来看是否背离（`l2d_fallback_rank.py`），
背离时**以用户/游戏观感为准**，不要拿 norm 值大小当正确性证据。
全库切换口径前先量影响面（`l2d_fallback_metric_ab.py`：本项目 1945 条里 363 条会变 = 18.7%），
影响面大就先用「手工修正表 + `__hold__`（播完不回落）」逐条兜，别一次全切。

### 19.4 `__hold__`：不是所有动作都该回落
`effect` 这类语义是「暂停当前动作」的组，回落反而打断它。回落表要能表达「保持不回落」，
而不只是「回落到哪个组」。

**涉及**：`scripts/diag/l2d_hand_probe.py`（--findop/--abparam/--params/--follow）、
`scripts/diag/l2d_fallback_rank.py`、`scripts/diag/l2d_fallback_metric_ab.py`、
`gallery_src/index.html`（BASE_PINS / FALLBACK_FIX）。

### 19.5 更正：`--findop` 的结论不足以判定「显示开关」（2026-10-23 实测翻车）
`--findop` 能证明「改参数 X 会让 mesh M 的 opacity 变化」，但**姿势参数同样会让 opacity 变化**
（换 keyform 改变形状/遮挡 → 可见性跟着变）。本项目据此把 `Param211` 当显示开关钉死 30，
结果**把 idle 的双腿动画直接改了**，而缺的部件仍未出现。

判据修正 —— 确认「显示开关」必须**同时**满足：
1. 改它能观察到目标部件出现；
2. **不破坏该动作自身其它部件的表现**（后者才是区分「开关」与「姿势」的关键）。

定量辅助：同帧 A/B（`--abparam`）看差异面。
- 差异面小且集中在局部（ougen_8 的 ShoseOff：0.64%）→ 局部开关/换装
- 差异面大、横跨整片肢体（Param211：4.6%）→ 姿势/形态参数，**不许钉值**

另：部件"不显示"还可能因为它**根本没有对应曲线**——ougen_8 的 idle9 是 12 个 idle 变体里
唯一不写 `Param211` 的那个，于是它保持上一个动作的残值。查「该组有没有这条曲线」比猜参数含义快。

### 19.6 回落表重算必须带 `--write`（否则静默不落盘）
`build_motion_chain_map.py` 不带 `--write` 只打印统计、**不写产物**；终端最后一行出现
`[chain] 已写 <path>` 才是真写了。同类坑：CDP 探针会命中 `http.server` 的 Last-Modified 缓存，
改完前端/数据后仍读到旧文件 → 假阴性。修法：探针 URL 加毫秒时间戳 + `Network.setCacheDisabled(true)`。


## 20. 互动区（Touch*）与换装参数：信号源选择与验收判据（2026-10-23，version 1.10.13）

### 20.1 找互动区要用 moc3 的 Touch* drawable，不要用参数曲线
**错误做法**：扫 motion3.json，按「参数在不同动作间有多档取值」筛互动项。
**为什么错**：换装开关（脱鞋/戴眼镜/戴手套）在游戏里是**运行时代码 `setParameterValueById` 写的**，
动作曲线里恒为常量。实测 `ShoseOff` 在 **46 个动作**里全部是 0 —— 从曲线看"只有 1 档"，
被"恒定值无可调空间"规则整类剔除。用硬编码个案（如 `touchdrag17 → ShoseOff`）补，
只能补到你发现的那一个。

**正确信号源**：**moc3 里的 `Touch*` drawable**（互动区本体，模型自带按钮部件）。
它与 model3.json 的 HitAreas 是否登记无关 —— 实测某模型 moc3 有 44 个 Touch drawable，
HitAreas 只登记 3 个，**1299/4085 个互动区存在但前端点不到**。
moc3 是二进制，但字符串池里 drawable id 可直接
`re.finditer(rb'Touch[A-Za-z0-9_]{0,24}', raw)` 捞出，不需要解析库。

### 20.2 三层信息要分开，别混为一谈
| 层 | 来源 | 回答什么 |
|---|---|---|
| 互动区存在 | moc3 的 Touch* | 有哪些按钮 |
| 能否点中 | model3.json HitAreas | 前端认不认 |
| 点了做什么 | **只在游戏代码里** | 效果语义 |

`--findop <TouchDrawable>` 只返回**该 drawable 自身的显隐参数**（实测 `TouchDrag17 → Param500`），
**与它触发的业务参数无数据关联**。⇒ 自动提取只能做到"发现 + 定位"，
效果语义必须目视确认或用户标注，别宣称能自动推导。

### 20.3 「这个参数改了有没有效果」的唯一可靠判据
三个假象（都踩过）：
1. **画布像素哈希**：headless(`--gpu`) 下 `drawImage(app.view,…)` 取到**全 0 缓冲**
   （哈希里可加非零像素计数自检，`nz0` = 0 个非零），此时"模型右移 40px"都判无变化。
2. **前后两次全量 drawable 快照直接比**：呼吸/眨眼会在两次采样间改变状态 → **假阳性**
   （曾让一个"改动 0 个 drawable"的参数显示"有变化"）。
3. **写入后立即回读**：前端 pin 由 ticker 下一帧才重申，立即读必然读到动作铺回的值 → **假阴性**。

**可靠判据**：把参数写到两端值 → 中间 `core.update()+render` →
**逐 drawable 对比 opacity / dynamicFlagIsVisible，并要求能点名出具体部件**（changed > 0）。
停动作能消除动画干扰；点名则排除假阳性。
实测产出：某参数改动 16 个 drawable、另一个改动 2 个，各自可复核。

### 20.4 参数「可写性」也要验，别把钉死参数当交互
部分参数的 `min == max == default`（moc3 把它们钉死），前端放个按钮点了也不生效。
上游筛选时必须跑一次运行时验证：写入后连推数帧再读，稳定保持才算可写。

**涉及**：`scripts/diag/l2d_touch_drawable_scan.py`、`l2d_toucharea_export.py`、
`l2d_toucharea_ui_verify.py`、`l2d_costume_writable_probe.py`、`l2d_canvas_hash_diag.py`。

## 21. 非循环动作播完不回 idle：库的回落通道可能整条失效，别改 vendor 库（2026-10-24，version 1.10.14）

**症状三连**（同一个根因的不同表现，容易被当成三个 bug）：
点动作后画面「定住」；开场 login 播完角色「逐渐走出画面只剩背景」；「当前动作」标签一直停在刚播的组名。

### 先分清三条通道，别混着查

| 想做的事 | 依赖什么 | 失效表现 |
|---|---|---|
| 动作播完自动回 idle | `MotionManager.update()` 里 `isFinished()` → `state.complete()` → `shouldRequestIdleMotion()` → `startRandomMotion(idle, IDLE)` | 停末帧、永不回落 |
| 「当前动作」标签正确 | 前端自己写 DOM（库回落**不**经过前端 `play()`） | 画面已回落但标签还是旧组名 |
| 用代码强制切动作 | `MotionState.start()` 的优先级规则 | `startMotion` 静默失败、`state` 纹丝不动 |

### 判「有没有回落」不能用 UI 标签

标签只在**前端主动播**时写入；库自己回落时不刷新它。据标签判「未回落」必然误判。
可靠判据只有两个：读 `mm.state.currentGroup`（回落成功后它会变成 idle 组），
或用参数直读看姿势定值是否回到 idle 组的值。截图像素比对**不可用于此**——
idle 有呼吸循环，同状态两张截图的差异本底就有 20~80，基准不稳时判据会给出任意结论。

### 别改 vendor 库，用时长自己安排

`isFinished()` 走 `queueManager` 条目的 `_finished` 标志；实测某些模型/库版本下
`getEndTime()` 恒为 `-1`、`_finished` 从不置位、`motionFinish` 从不 emit。
这时改库要动 vendor 文件（下次换版本全丢），而「按 `Meta.Duration` 定时回落」几行就够：

1. 索引侧把每个动作组的 `Meta.Duration` 带进 `motion_chain.json`（库的 `definitions` 里只有 `File`，
   取不到时长）。
2. `play()` 里 `setTimeout(duration + 0.6s)` 调回落；`play()` 每次先 `clearTimeout` 防叠加；
   语义上「播完停在末帧」的动作（如 `effect`）用白名单跳过。
3. 回落时 **`state.complete()` 之后必须把 `currentPriority` / `reservePriority` 归零**，
   否则上一动作的 FORCE(3) 会让回落请求被 `reserveMotion` 拒掉。

### `startMotion` 的优先级陷阱（最耗时的一条）

`MotionState.start()` 的真实规则：

```js
if (priority === 1) {                      // IDLE
  if (this.currentPriority !== 0) return false;
} else {                                    // NORMAL(2) / FORCE(3)
  if (group !== this.reservedGroup || index !== this.reservedIndex) return false;
}
```

**非 IDLE 优先级要求先 reserve**。没走 `reserve` 流程时传 2/3 必被拒，
而且 `startMotion` 是 async，返回的是 Promise，`sync` 读状态永远读到旧值 ——
现象就是「返回值看着正常、`state` 一点没变」。**代码里主动切动作时优先用 IDLE(1)。**

### 附带的两个坑

- **`#l2Curr` 的 DOM 引用会失效**：工具条用 `bar.innerHTML=...` 重建时，旧节点脱离文档；
  此前抓的引用写 `textContent` 写进孤儿节点，页面上看不见。每次 `getElementById` 重查。
- **旧产物可能是靠数据错误绕过问题的**：对照旧画廊发现它 41/55 个 clip 的 `Meta.Loop=True`，
  而 Unity `m_LoopTime` 真值是 `False`。旧版「从不回落」正是因为动作永不结束。
  **数据侧忠于源数据、功能侧自己补回落**，不要抄错误标记。

### 回落目标别写成默认组（2026-10-24 实测）

索引侧（motion_chain.json）会为每个动作算出 est = 「本动作末帧 vs 各待机变体首帧」
衔接最优的那个组，实测 42 组里 27 组的 best 指向**具体变体**而非默认 idle。
回落逻辑若图省事写死 idleGroup，这 27 组会全部跳回不衔接的待机
（用户可见症状：脱完鞋/摆好姿势后人物「跳一下」回到另一个姿势）。

优先级应为：手工覆盖表 > chain[组].best > idleGroup 兜底。
验证用 erify_touch14.py <模型> <组名>，它同时打印「索引期望」与「实际停留」。

### 「部件消失」先与基准逐 drawable 比，别数不可见数量

getDrawableOpacity 里「842 个 drawable 中 530 个透明度≈0」看着像严重故障，
其实是 Live2D 常态：模型同时准备正反面两套肢体（Zhengmian_* / Beimian_*），
同一时刻只有一面可见。**不可见部件数不是缺陷判据。**

正确判据是「同动作下，与可信基准逐 drawable 比不透明度」：一致则属源模型特性，
不一致才是回归。实测 ougen_8 新旧 842 个里 841 个一致、仅 1 个 0.034→0.019，
两边画面肉眼等同——用户报的「左腿缺失」在旧画廊里同样存在。
工具：scripts/diag/ab_part_opacity.py。

### 验证要点

- 播一个时长 T 的非循环动作，在 T+1~2s 时断言 `state.currentGroup` 已变成 idle 组、
  且标签同步更新；再对 2~3 个模型重复（不同模型组数/时长差异大）。
- 服务进程会静默消失，探测读到白屏会算出「完全一致」的假结论。
  **每次验证前先探活 + 渲染门禁**，不过就报 INVALID，不输出结论。
- 一次偶发的 `xhr.onabort` 不能定性为缺陷，重试 2~3 次再判。

## 22. 「回落成功却闪回默认待机」：先看目标 idle 的曲线数（2026-10-24，version 1.10.16）

**症状**：动作播完、`state.currentGroup` 确实变成了正确的 idle 变体，标签也对，
但回落那一瞬间姿势猛地塌回「直立正面」。用户会说「回落后立马闪回初始默认 idle」。

### 判据：末帧 vs idle 首帧的逐参数差值，不要看覆盖率

模型库里常见**分层 idle**：一个 idle 变体只负责一部分参数（呼吸），姿势由动作末帧提供。
判「衔接对不对」只看一件事：

```python
common = set(action_end) & set(idle_start)
sse = sum((action_end[p] - idle_start[p]) ** 2 for p in common)
```

**`sse == 0.0` 且共同参数只有几十个，就是正确答案**，不是错误。
两个独立 `.motion3.json` 的浮点值逐一精确相等，只可能是制作方刻意对齐。
附带判据：正确的目标 idle 往往**首尾闭合率极高**（呼吸层特征，实测 `idle9` 109 条里 108 条首尾相同）。

⚠️ **`best_coverage` 低不是缺陷**。实测 `touch_idle14 -> idle9` 覆盖率仅 26.2%，
一度据此提议「排除低覆盖候选」，被用户当场纠正。覆盖率低**恰恰说明**该 idle 只驱动
一小部分参数，剩下的 305 个靠动作末帧续着。选 100% 覆盖但 `sse=728` 的候选，
只是用「多比较了不该比较的参数」把正确答案挤掉。

### 缺口在哪里：`end_val` 有、目标 idle 无曲线的那些参数

```python
cliff = {p: v for p, v in action_end.items()
         if p not in idle_start and abs(v) > 0.5}
```

这批参数在回落瞬间会被 `model.loadParameters()` 按 moc3 默认值复位成 0。
`ParamAngleX = -18.367 -> 0` 就是「视角翻转」的直接来源。

### 修法：pose_keep + LOW ticker pin（两个执行者都要处理）

1. **索引侧**（建表脚本）给每个动作输出 `pose_keep`：
   `末值非零 且 目标 idle 无曲线 且 非开关参数 且 非运行时驱动参数`。
   - 必须排除 `ParamEyeL/R/BOpen` / `ParamEyeBallX/Y` / `ParamMouthOpenY` / `ParamMouthForm` /
     `ParamBreath` —— EyeBlink / LipSync / CubismBreath 每帧写，pin 住会让模型**永不眨眼**。
   - `ParamAngleX/Y/Z` **不能**排除：它们同时是真实姿态参数，pin 覆盖呼吸小偏移是预期行为。
2. **前端**：
   - 回落时把 `pose_keep` 写进 `__posePinsByModel[skinKey]`，key 另记一份 `__poseKeepKeys`。
   - ⚠️ **动作组名要在 `lastGroup = <回落目标>` 改写之前抓走**。回落函数末尾通常会把
     `lastGroup` 覆盖成目标组，用错变量就拿不到本动作的 pose_keep。
   - ⚠️ **参数残留复位（`restTick` 那类「拉回默认值」的逻辑）必须排除这批 key**，
     否则 pin 与复位渐变每帧互写，肉眼是姿势抖动。
   - pin ticker 挂 **LOW 优先级**（模型 `update()` 含 `loadParameters()` 之后、渲染之前），
     且**只在待机组生效** —— 动作播放中要让曲线自由驱动，不能把自己该动的参数钉住。

### 探针纪律：三个反复踩的陷阱，都会产出「参数恒 0」的假象

| 陷阱 | 表现 | 正解 |
|---|---|---|
| 读 `mm._motions` | 永远 0 条，误判「队列空」 | `mm.queueManager._motions` |
| 用 `qm._userTimeSeconds` 算 fadeIn | 恒 0 → `fin=0` → 误判「权重为 0」 | 该值**不参与** `Cubism4MotionManager.updateParameters(model, now)`，恒 0 是正常的 |
| `addChild` hook 抓到的模型 | 切皮肤会重建，旧实例 `destroyed=true` 仍占着 `window.__xxx` | 过滤 `destroyed !== true` |
| 在 `setParameterValueByIndex` 里抓 `Error().stack` | 主循环从 ~150 次/秒压到 4 次/2.6s → 假数据 | 只读采样，不改写路径 |

### 上游库 `curves.push` 冗余：确认无害，别改

某版本 `CubismMotion.parse()` 先 `Array.from({length: curveCount})` 预分配，
每轮循环末尾又 `curves.push(curve)`，导致 `curves.length == 2 * curveCount`，
且**前后两半是同一对象引用**。实测 `doUpdateParameters` 只走前 `curveCount` 条，
`baseSegmentIndex` / `segmentCount` 与 JSON 逐条一致、points 值正确，
**不影响求值**。看到 `length` 翻倍不要当成元凶去动 vendor 文件。

## 23. 参数型互动区（点局部换装）：命中判定的三个坑（2026-10-25，version 1.10.17）

> ⚠️ **坑一的结论已被部分推翻**（2026-10-28，见 §23.4）：包围盒口径本身是错的，
> 判定形状必须换成**真实三角形**；重叠裁决按**渲染序**而不是「面积最小者」。
> 坑二（几何中心 ≠ 命中点）与坑三（换装改顶点不是 opacity）仍然成立，继续用。

需求形态：点画面上的鞋/丝袜/衣角/戒指，切换对应 Cubism 参数两态，**不播 motion**
（播动作会把姿态一起改掉）。数据侧 = 「参数 → 驱动 drawable 索引」映射，
热区 = 这些 drawable 顶点包围盒的并集。

### 坑一：面积最小者的命中规则会被极小盒劫持

命中判定若实现成「落进盒子的候选里取 `area` 最小者」（最具体优先，这是对的），
则**只驱动 1 个 drawable 的参数**会成为灾难：它的包围盒极小，
于是任何落在大盒子里的点都被它以「面积最小」抢走。

实测：`Paramring`（1 个 drawable，`w=0.293 h=0.175 area=0.051`）
比第二名 `Cloth1`（area=1.68）小 33 倍 →
`__costumeScreenOf` 反解出的 ShoseOff / Stock1 / Cloth1 三个屏幕点**全部命中 Paramring**。

```js
// 错：只挡「严格退化成一点」
if(!(w>1e-3)||!(h>1e-3)) continue;
// 对：扩张到最小可点击尺寸，中心不变
const COS_MIN_SIDE=0.5;
if(w<COS_MIN_SIDE){ const c=(x0+x1)/2; x0=c-COS_MIN_SIDE/2; x1=c+COS_MIN_SIDE/2; w=COS_MIN_SIDE; }
if(h<COS_MIN_SIDE){ const c=(y0+y1)/2; y0=c-COS_MIN_SIDE/2; y1=c+COS_MIN_SIDE/2; h=COS_MIN_SIDE; }
```

**为什么扩张而不是丢弃**：丢弃会让戒指/项圈彻底点不到，等于砍功能。
扩张后它仍是最小者、优先级最高，但只在**自己周围**获胜，不再劫持远处的大热区。
阈值取「其余参数 min(w,h) 最小值的一半」（实测其余 ≥1.05 → 取 0.5）。

### 坑二：`__costumeScreenOf` 返回的是几何中心，不是真实命中点

判命中正确性是分两层的，混用会得出错误结论：

| 函数 | 返回 | 用途 |
|---|---|---|
| `boxOf(param)` | V 空间包围盒 | 搜索范围 |
| 屏幕中心 `(x0+x1)/2` | **几何中心** | **不能**直接当命中点用 |
| 区域内逐点 `hitAt(x,y)` | 真实命中者的 id | 这才是判据 |

实测：`ScreenOf('ShoseOff')` 报 `n=238`（区域内 238 点命中它），
但把返回的几何中心喂给 `hitAt` → 得到 `Paramring`。因为中心可能落在别的参数地盘。
**验收必须在区域内逐点扫、统计每个 id 被命中多少次**，再取一个真正命中的点。

```js
// 正确做法：区域内逐点扫，找第一个真正命中目标的点
for (let y = box[1]; y <= box[3]; y += 3)
  for (let x = box[0]; x <= box[2]; x += 3){
    const h = hitAt(x, y);
    if (h && h.id === want) { point = [x, y]; }
  }
```

### 坑三：换装改的是顶点，不是不透明度

判「参数写入有没有到达渲染」不能用不透明度：换装多是把部件**挪走/缩放**，
opacity 可能全程为 1。用顶点包围盒（`getDrawableVertexPositions` 求 w/h/x0/y0）
才看得见变化。

实测 ShoseOff `0→1`：drawable 460 `w 2.4017→2.4449`、`x0 -9.9973→-10.2100`、
`y0 -1.2680→-1.3589`；drawable 461 同步。变化集合与 `param_drawables` 的交集
正是 `[460,461]`。
之前"pins lo vs hi 逐 drawable 比对 0 差异"的矛盾就是这么来的——比的是透明度。

### 验收四层（缺一不可，全部走产品入口）

1. **数据层**：参数表与 drawable 映射能加载，条数与驱动数都 > 0
2. **热区**：能列出热区，每个都有可点面积
3. **写入到达渲染**：toggle 后驱动部件**顶点**确实变化（非 opacity）
4. **真实点击**：用 CDP `Input.dispatchMouseEvent` 派发 mousePressed + mouseReleased
   （**不调内部 toggle 函数**），断言参数 `lo→hi` 且 `state.currentGroup` 未变成
   动作组（否则说明点歪进了动作分支）

只在第 4 层才能发现「函数好用但用户点不到」——`onUp` 里的接续顺序
（命中判定 → 动作分支）写反了，前三层全绿而真实点击无效。

## 24. 跨动作持久状态 ≠ 回落姿势：分表、离开动作时捕获、唯一 LOW 出口（2026-10-27，version 1.10.19）

### 先分三类，混在一起必然误伤

| 类 | 例 | 生命周期 | 新动作能否接管 |
|---|---|---|---|
| 装扮状态 | 鞋/丝袜/衣服/戒指 | 直到用户再次互动 | 否（用户操作优先） |
| 动作产生的独立状态 | 吻痕/口红印/身体印记 | 直到动作明确改成另一非零态/显式清除 | 否 |
| 姿势/表情 | 手臂、身体角度、眨眼、口型 | 当前动作/回落阶段 | **是** |

`pose_keep` 只解决「动作末帧 → 呼吸 idle」的姿势塌陷，不能拿来做永久状态；
把 A 有、B 没有的所有非零参数都 pin 住，会把旧手臂/身体姿势拖进 B，造成部件错位。

### 数据判据：白名单，不按名称猜

- 装扮状态只认已验证的 `costume_params.json`，且 `n_drawables>0`；
- 动作状态只认逐动作实证后的显式白名单；**禁止**模糊匹配 `Eye* / Heart*`
  （会混入眨眼、眼球、物理参数）；
- 只把动作末值 `abs(v)>0.5` 记录进 `state_set_by_group`；普通动作填充的 0 曲线不清状态；
- `state_params/state_set_by_group` 与 `pose_keep` 分表，前端 `restTick` 豁免 `state_params`。

### 时机：不能在 play(A) 时预写末值

吻痕动作内部有自己的 0→非零过渡。若 `play(A)` 时直接把最终值 7 写进 pin，吻痕会瞬间出现，
局部过渡被绕掉。正确出口：**离开 A 的那一刻**（直接 A→B / A 回落 idle）从 coreModel
读取当时实际值，非零才写进 `__actionStatePinsByModel[skinKey]`。

### 唯一 LOW ticker

`loadParameters()` 在模型 update 末尾覆盖参数，所以状态重申必须在 app ticker 的 LOW 优先级
（update 后、render 前）。全模型只许一个 `app.__statePinTick`：

1. 先写 action-state pins；
2. 后写 costume pins（用户主动互动优先）；
3. `pose_keep` 仍走自己的回落姿势出口。

真实事故：同一页面曾有两份逐字相同的 costume ticker，参数面板又注册第三份——每帧写 3 遍，
不仅浪费，还让“谁最后写”变得依赖注册顺序。修法不是加 guard，而是合并成唯一出口。

### 验收（缺一不可）

- 动作开播早期状态仍低值（证明没有提前 pin 末值）；
- 动作完成捕获后，用户直接选普通动作，独立状态保持；
- 新动作 `ParamAngleX` 等姿势参数仍变化（证明没有把旧姿势锁死）；
- 真实点击装扮热区后连切两动作仍保持；
- 同一个 core 写 0 干扰做 A/B：stateTick 开→恢复，移除→保持 0（阴性对照有区分力）；
- 静态断言 `__statePinTick=true` 且旧 `__costumePinTick=false`。

⚠️ headless SwiftShader 下动作时间轴可能慢于 wall-clock 回落定时器，曲线未到状态段就被抢先回落。
探针可重播并打印 RETRY 做仪器稳定化，但不能据此断言真 GPU 用户环境也有同样低帧率缺陷。

## 25. 逐帧探针的仪器体检前置：十三条仪器 bug 与六条闸门(2026-10-28，version 1.10.20；2026-10-31 补第 11~12 条）

**背景**：同一轮里，逐帧验收读到"参数没到达渲染""中心点命中歪了""同一次点击一次命中一次不命中"，
每条都被当成产品缺陷查了一遍。查完发现**其中九条是探针或帧源自己的问题**。这类错误的代价是
"改产品越改越烂"——所以本节是**前置闸门**：判据出现红或飘，先过这一节，再怀疑产品。

### 硬闸门(缺一即不可信)

1. **先体检，再读结论**：任何"帧数/fps/衰减"读数前，先确认帧源当前状态
   （是否已衰减到 1 Hz、rAF 是否还活着、`core.update` 是否真被调用）。
   **"对照页稳定 60fps"这类断言必须写明观测时长**——本项目一轮里的十六条排除法全部建立在
   只观测 10–12 秒的对照上，而衰减潜伏期就在那个窗口之后，整套推理的地基是错的。

2. **帧源与 rAF 解耦，且速率用页内墙钟算**：不要靠 rAF 出帧。手动推帧时
   `step=1000/fps`、`due=floor((now-t0)/step)`、掉队 >10 帧**重锚不补**、
   `while(!(p.n>=due) && guard++<3)` 单次最多补 3 帧。
   ⚠️ 三个必踩：① `acc+=step` 的写法会推出 430–2078 帧/秒；② 用 Python 侧墙钟算速率会把
   CDP 往返时延算成帧率；③ **只推 `app.ticker` 会让画面正常但 `core.update` 零调用**
   （`PIXI.Application` 默认 `sharedTicker:false`），同时推 `tk` 与 `PIXI.Ticker.shared`。

3. **保活必须周期性重发**：`Emulation.setFocusEmulationEnabled` 只在一段时间内有效
   （实测约 27–48 秒后仍掉回 1 Hz，期间 `hasFocus` 恒 true、`visibilityState` 恒 visible）。
   要按周期重发 `Page.bringToFront`（本项目取 8 秒）。**只做一次等于没做**。

4. **采样点挂在 `coreModel.update` 入口**，不要挂 `requestAnimationFrame`。
   同一个采样器挂在 rAF 上时只拿到 0–1 帧/秒，而模型其实在正常渲染——因为出帧源已经不是 rAF 了。
   入口打桩要带幂等保护（`if(core.__wrapped) return; core.__wrapped=1;`）。

5. **模型引用必须走页面的只读出口，不要在 `PIXI.Container.prototype.addChild` 里快照**。
   快照会指向**已销毁的旧对象**，之后所有读参数都读到冻结值，表现为"参数写不进去"。
   正确做法是页面暴露一个每次返回当前活对象的出口（本项目 `__l2ModelRef()`）。

6. **坐标只许用页面自己算出来的点，探针不许自算**：`getDrawableVertexPositions` 出来
   已是画布像素坐标，再套一次"V→屏幕"换算等于乘两遍。实测一个自算点报 `cx=152050px`
   （画布只有 1400 宽），而**阴性对照照样是绿的**——自算偏差不产生报错，只产生错结论。

### 判据设计的三条

7. **阳性与阴性必须成对**：凡"修好了"的判据，都要有一条**预期失败**的对照，
   并验证那条对照**确实失败**。本项目每一轮"只验阳性侧"的结论后来都被推翻过。

8. **`JSON.stringify` 会丢弃 `undefined` 键**：页内采集的字段在没有值时整键消失，
   Python 侧 `row['pin']` 直接 `KeyError`。要么在页内归一成 `null`
   （`(v===undefined?null:+v)`），要么 Python 侧一律 `.get()`。

9. **判"参数写入有没有可见效果"必须在状态让渡之后比**：未让渡时状态机每帧无条件重写
   `_on`，覆盖值到不了渲染，pins 前后必然零差异——这是**正常行为，不是缺陷**。
   先确认 `owned=true`，再比。否则会得出"这个参数没有可见效果"的错误结论，
   进而把装备功能当成坏的。

### 一条真实产品缺陷(唯一一条真属于产品的)

10. **tween 起点要取"渲染真正读到的值"，不是取参数面板读到的值**：
    状态开关做 `0→1` / `1→0` 的过渡时，若起点读 `getParameterValueById`（最后一次写入），
    会读到 motion 末态；而渲染实际读的是状态覆盖值。两者不一致时，关方向 tween 会
    `0→0` 瞬间跳变。修法：维护每参数"最后写入值"记账（`t._last`），让 tween 从它起步，
    复位循环时清空记账。**判据**：过渡窗口中采样必须出现**中间值**，
    只看到 `{-1,0,1}` 这类端点值就说明 tween 没生效。

### 后补两条（2026-10-31，version 1.10.31）

11. **`im.update()` 手动步进 ≠ 页面在跑，绝不能拿它当"自然播放"的替身**。
    `im.update()` 只推 motion 那一层，**不推页面 `app.ticker` 上挂的其它写入者**
    （本项目 `restTick`、状态机、语音口型…）。判据对比：

    | 做法 | 结果 |
    |---|---|
    | `resetParams()` + 手动 `im.update(…, 90)` × 55 组动作 | 某暗红罩层 **55/55 全 `op=0`** ⇒ 误判成"本模型永远看不到该层" |
    | 同上，但手动推到 **1200 步** | **仍然 `op=0`** |
    | 只点下拉框、靠 ticker 跑 **200 ms 真实时间** | **`op=1`** |

    ⇒ **凡要回答"用户到底看不看得见"，只能走自然播放**（点 UI、真实时间、不手动推帧）。
    手动推帧只适合回答"某个已知姿势下渲染成什么样"，且必须**先把姿势冻住**。
    这条错误的代价很高：它让一整轮"该层恒不可见 ⇒ 本仓无法目视 ⇒ 只能记账"的结论作废。

12. **`ticker.stop()` 之后第一次 `extract.canvas()` 仍会让模型前进一次**，必须先丢弃一帧。
    `extract` 触发 render → `internalModel.update()`，按"距上次更新过了多久"推一次。
    实测冻结后：`poseSum -13.9217` →（第 1 次 extract）→ `-20.1907`（97 个参数被改写）
    →（再 3 次 extract）→ 全部 `-20.1907` 不变。

    ⇒ 若把 `ps0 = poseSum()` 取在丢弃帧**之前**，`ps0 !== psEnd` 恒成立，
    **每一行都会被判成「姿势未冻结、本行作废」**，而画面其实早就稳定了（闭环 A==C 也照常通过，
    所以闭环判据救不了这个错）。修法固定三步：`stop → shot() 丢弃 → ps0 → 采样 → psEnd`。

### 诊断工具落点

可复用探针放项目 `scripts/diag/`（必入库，`check_diag_hygiene.py` 会拦 `.diag/` 顶层散文件）；
一次性取证跑完就归档清掉。极小对照页（`glmin.html` / `glmin_size.html` / `gl_two_ctx.html`）
要跟着探针一起入库——探针以 `file:///.../scripts/diag/glmin_size.html` 引用它们，
放 `.diag/` 会在清理时静默断链。

## 26. 参数型热区最终形态：真实三角形 + 渲染序裁决 + 幽灵区第二遍 + 点击当天几何（2026-10-28，version 1.10.21）

§23 坑一的「包围盒 + 面积最小者」已被**整条替换**。这里是与 §23 不同的部分，重复的坑不再抄。

### 判定形状：真实三角形，不是包围盒

`ougen_8` 实测同一批热区，多边形覆盖 6233 个采样点 vs 仅盒覆盖 8916 点 = **盒把判定区放大 1.43 倍**。
斜置部件（四边形/盒面积比 0.49）最严重。这就是「点旁边空地也触发」。

```js
// 索引是 moc3 静态数据 ⇒ 永久缓存；顶点每帧变 ⇒ 每次重新拷贝
const triOf = i => _triCache[i] || (_triCache[i] = core.getDrawableVertexIndices(i));
function inTriV(x,y,pos,idx){
  const e = -0.004;                     // ← 接缝容差，缺了所有热区都点不到
  for (let k=0;k+2<idx.length;k+=3){
    const a=idx[k]*2,b=idx[k+1]*2,c=idx[k+2]*2;
    // 重心坐标；三条边同号即在内
    ...
  }
}
```

⚠️ **接缝容差 `e=-0.004` 是承重的**：相邻三角共边，浮点误差会让**边界点全落空**，
症状是「所有热区都点不到」，极易误判成「产品整体失效」。

### 重叠裁决：渲染序 > 不透明度 > 面积 > id

`getDrawableRenderOrders(i)` 返回**整张表**（`ougen_8` 长度 842），`ro[i]` 才是第 i 个的渲染序，
序号大 = 后画 = 在上。

**已否决两条**（都实测过，别再试）：
- 「面积最小者胜」→ NeckMoney 可达率 59.4%；
- 「只按部分重叠的 z 裁」→ NeckMoney 到 100% 但 Cloth1 100%→41.2%、Cloth3 100%→50%，
  净效果只是**把不公平转移给别的热区**。

### 隐藏件必须跑第二遍（幽灵区）

`partOpacity` 由动作控制，静止态很多热区的驱动部件**全部 `opacity=0`**
（`Paramring` drawable 796、`NeckMoney` drawable 502 都是）。只判可见件 = 它们彻底点不到。
第二遍只补隐藏件，且**仅在没有任何可见件被点到的位置**获胜（无隐藏件的热区直接跳过）。

### 兜底不能吃「盒内但多边形没覆盖」的边角

ShoseOff 盒 2.5×2.7 但鞋形斜置 ⇒ 兜底把 287 个边角点判给它，`own=287 / win=390 = 135.9%`。
**可达率超 100% 就是口径错的信号**，不是数据错。收窄成「该热区**所有**部件都没有可用三角形」
后才降到 100%。

### 点击链路：读的必须是**点击那一刻**的几何，且命中判在 `onDown`

两处真实产品缺陷，都会让「探针报参数没变」而实际是点空了：
1. 代码注释写「点击那一刻再算一次」，实现却是 ticker 每 4 帧（≈66–110 ms）重建快照。
   小部件面积仅 6.47（V 空间），80 ms 内就漂出点位。
2. 命中判在 `onUp`，而 `pointerdown`→`pointerup` 实测隔 **80–160 ms**。

修法：`pickGeo()` 分道（探针要求冻结时返回快照，产品走 `freshGeo()` 每次现建）+
**按下定命中、抬起执行**（`onDown` 存 `cosDown`，`onUp` 优先用它，空了才补算）。

铁证（仪器侧看着像产品坏了）：`__costumeScreenOf` 报 n=104 命中，
**紧接着**一次 `__costumeHit` 返回 None；事件探针显示 `pointerdown` 时 hit=null、
`pointerup`（80 ms 后）hit=ShoseOff。

### 做「参数影响哪些 drawable」的测量之前必须冻结姿态

不冻结时这个测量**完全不可用**：idle 每帧把参数写回曲线值，呼吸/物理让全身顶点逐帧漂 ⇒
实测逐档差值**非单调**（`#697` 在 want=-0.5 变 32.14、want=+0.25 只变 4.25），
会误报「47 个 drawable 随参数变化」，冻结后真相是 **5 个**，本底漂移 **0/842**。

冻住三件套（缺一不可）：`mm.groups.idle='__hz_frozen__'`（**最关键**，`stopAllMotions()`
挡不住库的自动重启）/ `im.updateNaturalMovements=function(){}` / `im.physics.reset()`。
判据要报「冻结后本底漂移 N/842」，不报这个数就没法区分「参数没效果」与「冻结没生效」。
⚠️ 冻结时机只能在需要它的判据**之前**：漂移对照判据需要 idle 在跑，提前冻结会让它恒为 0。

### 基线工具

`scripts/diag/l2d_hotzone_reachability.py`（多边形口径 + 幽灵统计 + 守恒/阴性对照/几何稳定三闸，
6–8 分钟，退出码 0=可信 / 2=环境 / 3=仪器红）；
`scripts/diag/l2d_param_effect_scan.py`（逐档 pin + 冻结闸，回答「参数到底驱动哪些部件」）；
`scripts/diag/l2d_action_state_audit.py`（逐动作曲线审计，回答「切这个动作会把参数写成什么」）。

## 27. 「模型少了一个部件」怎么定性：反查绑定 + 镜像配对 + 真实播放态（2026-10-28，version 1.10.22）

用户说「少了一只鞋 / 少半条腿 / 某部位消失」时，**默认答案不是「渲染丢件」，而是「素材侧关着」**。
但要证明它，必须走四步；只做像素差分是**得不出结论**的（本项目为此翻盘三次）。

### 第 0 步：先按观感分类

| 观感 | 第一假设 | 第一条判据 |
|---|---|---|
| 「少一半」「边缘被硬切一块」 | 某总开关参数缺省关闭 | ① 不透明度绑定反查 |
| 「整件不显示但点得到」 | `partOpacity=0` | `getPartOpacityByIndex` 全扫 |
| 「只有播某些动作时才有」 | 参数只在少数动作里被推高 | ② motion3 曲线全扫 |
| 「位置错 / 比例怪」 | 不是缺件，是坐标画框问题 | 换技能（painting restore / spine） |

### ① 反查绑定：**必须有阳性对照组，否则 0 命中不可信**

问题：「drawable `#411/#413` 恒 `op=0/vis=0`，是哪个参数在关它？」逐参数 `pin=1` 后读它的 `op/vis`。

四条硬约束（都踩过）：

1. **必须页内单次 JS 同步扫描**。串行 CDP 往返实测 582 参数 × 2 = 1164 次 ≈ **50 s**；
   按 0.3 s/次估 350 s 会超宿主超时被强杀，`atexit` 不执行 ⇒ Chrome 整棵树泄漏（一轮泄漏 10~12 个进程）。
   全塞进页面一次跑完，JS 单线程顺带挡住 rAF（否则 `loadParameters()` 会把值拉回曲线）。
2. **只调 `coreModel.update()`，不调 `internalModel.update()`**（后者会重跑动作/物理）。
3. **参数名只能从 `c._parameterIds` 取**（`csmVector`，`.at(i)` / `.getSize()`）。
   `CubismModel` **不存在** `getParameterId(i)` —— 按它写会实测 0 次并静默给出「没有参数控制它」的假结论。
   读写用 `getParameterValueByIndex` / `setParameterValueByIndex`。
4. `getParameterIndex(name)` 对**不存在的名字返回 `count`（不是 −1）** ⇒ 必须判 `>= count`。

**阳性对照组是承重的**：同一轮带一对已知被某参数控制的件（实测 `#184/#461 ↔ ShoseOff`），
阳性零命中就直接 `exit 3`，**不许**把主目标的零命中当结论。

`ougen_8` 实跑：目标件基线 `[[0,0],[0,0]]`、阳性 `[[1,1],[1,1]]`；
目标件唯一命中 **`Param233 = 1 → [[1,1],[1,1]]`**，阳性命中 `Stock2` / `Param326`。

### ② 几何镜像配对：区分「有件但关着」与「真的缺件」

左右两侧部件名不同、索引不同，唯一可靠的配对是**包围盒镜像**：

```
镜像盒 = [-bx1, bx0, by0, by1]      # x 取反、左右边换位、y 不变
在其余全部 drawable 里找 d ≤ 0.8 的候选，报它的 op/vis 与「是否跟随本参数」
```

`ougen_8`：`#411↔#461 d=0.50`、`#413↔#462 d=0.34`、`#408↔#183 d=0.94`、`#407↔#460 d=1.01`、
`#665↔#463 d=1.11` 等；16 件合并框镜像后与左鞋 5 件合并框**四边差 d4=1.33** ⇒ 是第二套鞋件 **且全 `vis=0`**。
⇒ 结论「有件但关着」。**配对不上**才可能是「真的缺件」。

### ③ 真实播放态审计（**不冻结**）：观感问题只能在播放态回答

冻结态只答「底座长什么样」，用户问的是「播 idle 时是不是少一只鞋」。另跑一遍**不冻结**的审计：
采样器挂 `requestAnimationFrame` **只读不写**，逐帧记参数取值 + 目标件 `op/vis`。
`ougen_8`：`def=0/min=0/max=1`；`idle`、`idle9` 各 220 帧参数**全程 0.0000**、16 件「曾可见」= 0。
⇒ 素材侧缺省关闭。它在 `touch_idle2/4/10/18` 的 1.08s→3.95s 之间 `0→1→0`（某些动作才补上）。

### 像素差分只能量「变化范围」，**不能**当「有没有件」的证据

`ShoseOff −1→+1`：changed 3146 px（0.353%）、`left 3146 / right 0`，曾被读成「该模型只有一条腿配鞋件」。
实际右侧 `V x[6,11] y[-2.3,2.6]` 区内有 **88 件 / 可见 44 件**，只是镜像件 `vis=0`。
⇒ **「差分右半 0 变化」≠「右半无件」**。凡是拿差分下「缺件」结论的，都必须先过镜像配对与反查。

### 坐标：区域框绝不许手写

- `document.querySelector('canvas')` 抓到的是背景画布 `#bgfx`（页面第一个 canvas）⇒ 必须 `#l2wrap canvas`。
- canvas rect 一律 `getBoundingClientRect()` **问页面**；不许按视口/dpr 硬编码（本项目差过 45 px）。
- **手写 V←canvas 逆映射是地雷**（一版把 `LEFT_OFF`/`TOP_OFF` 重复扣两次，给出负坐标框）。
  正解：canvas 相对坐标直接量，再**由实测变化簇反推 V 区间**，反推值要能对上某个 drawable 的包围盒才算校验通过。
- 区域框**必须由实测变化簇反推**，跨模型、跨姿态一律不复用。

### 性能与产物

- 反查类长任务用 `py -3 -u`：被强杀时 Python 重定向输出会留 **0 字节**（缓冲未 flush）。
- `scipy` 在本机**不可用** ⇒ 连通域自写 8 邻域 BFS。
- `param_drawables.json` 是手写映射、**会漏项**：实测 `Param233` 驱动 16 件却登记 0 件、
  `ShoseOff` 登记 `[460,461]` 实驱 `#183/184/460/461/615`（漏 3）⇒「表里没有」不能当证据。

### 工具

`scripts/diag/l2d_opacity_binding_hunt.py`（反查，内置阳性对照红闸 + `exit 3`）、
`scripts/diag/l2d_param_effect_scan.py`（正查 + `vis` 列 + 映射表缺口/漏项 + 镜像配对段）、
`scripts/diag/l2d_param233_visual.py`（冻结态两帧差分）、
`scripts/diag/l2d_param233_live_audit.py`（真实播放态逐帧审计）、
`scripts/diag/shot_regions.py`（像素模块 + 自写 BFS）。
离线省事：`.diag/all_draw.json`（842 件 `[i,name,op,vis,box]` 快照）能免开浏览器做全部几何分析。

## 28. 点击类探针：页内同步派发 + 取点必须避开 trigger 判定区（2026-10-29，version 1.10.23）

用户报「互动区点了没反应 / 被另一个互动区覆盖」时，**先证明探针自己没撒谎**。
本轮同一个脚本连翻两次，两次都是探针缺陷，产品在那一刻是正常的。

### 28.1 派发：down/up 必须在页内同一个 JS 任务里

`onDown` 用**按下那一刻**的新鲜几何定 `cosDown`，`onUp` 再算一次 —— 两个时刻两套几何。
CDP 拆成 `mousePressed` / `mouseReleased` 两条时实测间隔 **4.6–29.9 秒**（headless 上往返会逐条恶化）：

- up 那一刻命中判定可能已不认这个点 ⇒ `pin` 恒 `null`、参数 `0→0` ⇒「点了没效果」的假红；
- 「等 tween 走完」的 `sleep` 全落在这段延迟里 ⇒ 读到的 `after` 是**还没执行**的状态。

```js
var base={bubbles:false,cancelable:true,composed:true,clientX:cx,clientY:cy,
          button:0,buttons:1,pointerId:77,pointerType:'mouse',isPrimary:true,view:window};
var up={}; for(var a in base) up[a]=base[a]; up.buttons=0;
wrap.dispatchEvent(new PointerEvent('pointerdown', dn));  // #l2wrap —— 产品自己绑的 down 节点
window.dispatchEvent(new PointerEvent('pointerup', up));   // window  —— 产品自己绑的 up 节点
```

节点必须是**产品自己监听的那两个**，不许造中间层（否则验的是探针不是产品）。
一次调用顺带拿到同一时刻的 `__costumeLog` 增量与 pill 文本 —— 这是 CDP 两段式做不到的。
⚠️ 推帧泵（`setInterval(fn,4)` + 每 tick 3 次 `ticker.update()`）开着时主线程饱和，
点击前必须先 `detach_frames`。

### 28.2 取点：反解出的「离边缘最远」点**不保证避开 trigger 区**

`onUp` 顺序固定：① `stateFind(localHit)` 优先 → ② `costumeHitAt` → ③ `play`。
`__costumeScreenOf` 优化的是**几何抖动鲁棒性**，与「会不会被 trigger 抢走」正交。
实测 `ougen_8`：判定区 `touchdrag17` 盒 `[542,342,620,420]` 与鞋参数热区盒 `[482,287,608,449]`
**相交**，反解点 `(566,359)` 落在判定区内 ⇒ 走 ①、`__costumeLog` 不新增
⇒ 探针报「② 分支没进」，而产品④b 的 lo 端真实点击 pin `-1→1`、画面变 31 件（正常）。

**正解 `find2`**：在参数热区自盒内 5×5 网格（0.12…0.88）筛点，要求 ① `__costumeHit(x,y).id===目标`；
② 不在 trigger 盒 ±2 px 内。筛不到必须报 INVALID（「本几何下 ② 不可达」），
**不许硬用落区的点**。trigger 盒用 `__stateTogglesInfo()[id].trigger` → `__L2_SCREENOF(trigger).box`
（两者都是**屏幕坐标**，口径一致）。

### 28.3 判「参数没变」要分三类，不能一刀切红

读产品自己的 `__costumeLog`（`costumeToggle` 每次追加 `[id,from,to,Date.now()]`）：

| `dlog` / log 内容 | 定性 |
|---|---|
| `dlog<=0` | 点击没进 ② ⇒ **真缺陷**（但先排除 28.2 的取点问题） |
| `from==to` | **数据特性**（值域退化/已在该端），不判红 |
| `from!=to` 但读回仍是 `from` | tween 没到渲染 ⇒ **真缺陷** |

### 28.4 分支定性只能看产品 pill 文本

| pill | 分支 |
|---|---|
| `<label> ▸ on/off` | ① `toggleState` |
| `<label> · <id> → <to>` | ② `costumeToggle` |

⚠️ **不能用 pins 差分判 ②**：① 修复后会主动 `delete pins[id]`（收回让渡）⇒ `dpin=true`，
本轮实测这个写法把 ① 误判成 ②，直接毁掉 M2 判据。

### 28.5 真 bug M2：`toggleState` 收回让渡时没清 `pins`/`tweens`

`stateApply` 末尾**无条件**重放 pins，跑在 `_tw`/`_on` 写入之后、同一 `beforeModelUpdate` 内。
只要 `pins[id]` 存在（② 走过一次就建），之后 ① 的写入**当帧即被抹掉** ——
pill 报 `▸ off`（**谎报**）、像素 0 变化。**修法在 `toggleState`（连 pins/tweens 一起清），
不是改 `stateApply`**（那段重放对已让渡条目是承重的）。

**精确判据**：把 `pins[id]` 钉成**模型当前显示值**（`__stateTogglesInfo()` 的 `on`）**再点** ——
未修则画面恒不变、已修必变，与 `_on` 奇偶无关；并配正向对照（建 pin 立刻删，**必变**）。
⚠️ 不许用「随便什么旧 pin 值」：① 切到「当前值的反面」，旧 pin 恰好等于那个反面时画面本来就一样。

### 28.6 已否证的假设（别再重跑）

- **M1「`hitAt` 的 A3 随机抽取让同一点随机走 ①/②」不成立**：两类代表点各连点 5 轮，
  参数热区 5/5 全落 ②、判定区 5/5 全落 ①。旧结论真因是**反解点漂移**。
- **帧源闸门恒红 ≠ 渲染卡死**：产品里没有 `__rafc` 这个导出（应挂 ticker 活对象计数器）。
- **`lastTime` 不能当帧率**：节流到 1 Hz 时采样窗口里照样涨满 ⇒ 假绿灯。
- **停心跳不会让 CDP 变快**：反而 10.5–11.9 s 且逐条递增。

### 28.7 判据

`l2d_costume_hotzone_verify.py ougen_8 ShoseOff` ⇒ **7 PASS / 0 FAIL / exit 0**，
日志须含 `派发即读数: dlog=1  pill='鞋 · ShoseOff → 1'`；
`l2d_click_insync_diag.py ougen_8 ShoseOff 5` ⇒ 六阶段全绿。

### 工具

`scripts/diag/l2d_costume_hotzone_verify.py`（`SYNC_CLICK` / `FIND2` / `pick_safe_point`）、
`scripts/diag/l2d_click_insync_diag.py`（M2 精确判据 `SETPIN`/`SETPIN_DROP` + 六阶段）、
`scripts/diag/cdp_cmd_latency.py`（**先跑它再怀疑产品**）、
`scripts/diag/frame_gate_selftest.py`（帧源闸门四判据 + 阴性对照）、
`scripts/diag/ownership_entry_diag.py`（让渡态 `core.update` 入口采样）。

**项目侧对应**：`docs/WORKFLOWS.md` WF-54、`docs/TROUBLESHOOTING.md` §164。

## 29. 参数效果测量：**先冻眨眼**，再用「相对阈值 + 阳性对照」裁定（2026-10-29，version 1.10.24）

判「某参数驱动几件 / 到底可见不可见」时，本轮把同一条参数在四个仪器版本上读出了
**0 / 14 / 842 / 20 / 1 / 14** 六种数字，每一组都"跑通了"。仪器跑通 ≠ 数字可信。

### 29.1 冻结姿态是七件套，眨眼必须单独冻

```js
// 错：只冻 idle/motion/breath/phys —— 恰恰让 motionUpdated=false
// 对：替换 eyeBlink.updateParameters，把 ParamEye[LR]Open 写回 1
var eb=im.eyeBlink;
if(eb&&typeof eb.updateParameters==='function'){
  if(!eb.__hzBak) eb.__hzBak=eb.updateParameters;
  eb.updateParameters=function(model){
    var ids=(model&&model.parameters&&model.parameters.ids)||[];
    for(var i=0;i<ids.length;i++)
      if(/^ParamEye[LR]Open$/.test(String(ids[i]))) model.setParameterValueByIndex(i,1);
    return 1; };
  done.push('blinkOpen'); }
```

两条都容易错，且错法互不相同：

1. **方法名是 `updateParameters`，不是 `update`**（后者在这个类上不存在，改它等于没改）。
   `InternalModel.update()` 里写死的是
   `if(!motionUpdated) this.eyeBlink.updateParameters(model, dt)` ——
   冻住 idle/motion 恰好让 `motionUpdated=false` ⇒ **眨眼反而开始跑**。
2. **不能换成空函数**：眼睛会停在上一次眨眼值（可能半闭），整场测量都在半闭眼上做。

实测证据：未冻时连拍 6 张出现 `#2=334px (639,266,689,282)` / `#4=241px (639,266,689,281)`，
而当时被判成"参数效果"的 `BondEyes` 是 `348px (638,265,689,280)`、
`ParamEyeSmile` 是 `103px (640,270,681,280)` —— **四个包围盒几乎完全重合**。
冻住后连拍 5 张全等（0 px），重测 `BondEyes`/`HeartEyes` = 0 px、`ParamEyeSmile` = 89 px。

### 29.2 阈值必须按 drawable 自身尺寸归一化

绝对阈值 `0.5` 在整模（总宽约 602 V）上是 0.08%，但在眼睛 ArtMesh（`ext=0.1441`）上是
**自身尺寸的 3.5 倍**。`ParamEyeSmile` 的真位移 `0.0153 V` = 自身的 **10.62%** = 屏幕 89 px，
判 0 件。改 `ext × 0.005`（兜底 `1e-4`）后 0 → **14 件**。

判据口诀：**小部件上的小位移是真的**。看绝对量级会系统性漏判眼睛/嘴/手指。

### 29.3 三条读数纪律（每条都曾把结论带偏）

| 纪律 | 不做会怎样 |
|---|---|
| `why == ['ro']` 的行剔掉 | `getDrawableRenderOrders` 是**按可见性每帧重排**的结果，隐藏一件整表平移 ⇒ `ShoseOff` 报 842/842，实际 20 件 |
| **每条参数测前重取基线** | 冻结后没人复原，前一条残留下一条继承 ⇒ `NeckMoney` 单独 1 件、全量 14 件（10 件与 `Param233` 相同） |
| `settle()` 之后再 `require_frames(1.0)` | 读回的是参数值，drawable 顶点要等 `core.update()` ⇒ 拿到上一帧几何，真效果读成 0 件 |

另加**模型身份闸**：drawable 集合指纹（数量 + 前 16 件的 vis/tex/ro/首件包围盒）变了 ⇒
整模重建，API 读数全部判废（像素侧独立可信）。

### 29.4 结论要两条判据交叉才对得上

- 只跑 API：`ParamEyeSmile` 读 0 件（阈值口径）；
- 只跑像素：`ShoseOff` 读"驱动 842 件"（没有归属，其实是整模重建）；
- **交叉**：API 能点名 + 像素能定位区域 + 阳性对照有区分力 ⇒ 才敢写"驱动 N 件"。

阳性对照必须硬闸：阳性最大变化 = 0 ⇒ 判红，全表 0 值作废。

### 29.5 已否证的假设（别再重跑）

- **「13 路 API 报 0 件 ⇒ 参数真不可见」不成立**（本轮推翻）：`ParamEyeSmile` 有效，被阈值漏判。
- **「像素探针在眼部测到 348/103 px ⇒ 眼睛参数有效」不成立**：那是偶发眨眼被采样。
- **「`ShoseOff` 驱动全部 842 件」不成立**：822 件只是绘序号重排。
- **`BondEyes`/`HeartEyes` 在本模型当前姿态下确实 0 变化**（冻结后 0 px + 阳性对照有区分力
  ⇒ 可信）⇒ 降级面板控件，不做热区。

### 工具

`scripts/diag/l2d_param_map_batch.py`（API 全通道，端口 9412）、
`scripts/diag/l2d_param_effect_pixel.py`（像素判据 + 正确冻眨眼 + 模型身份闸，端口 9420）。

**项目侧对应**：`docs/WORKFLOWS.md` WF-56、`docs/TROUBLESHOOTING.md` §166。

## 30. 互动区「互相覆盖」：先剔点击标记，再按"更具体者"裁决 + 采样点必须不依赖 emit（2026-10-29，version 1.10.25）

### 三十·1 参数热区盒会被点击标记撑爆

`buildCosGeo()` 用「驱动件顶点并集」当热区盒。而 `Touch*` 是点击标记、不是可见件；
它进驱动清单只是"整张顶点表跟着动"的连带结果，且隐藏件顶点常是未初始化残值。

实测 `ougen_8`：`Stock1` 的 `#735 TouchDrag16` 读到 `(-293.09, 288.16)`，而整模顶点范围只有
`-448..154`、鞋在 `x≈-10.8..-0.4` ⇒ 本该 5×5 的热区变成 290×290，整块画布都成了"丝袜开关"。

**判据**：凡驱动集里出现 `/^touch/i` 的件，就必须在算盒前剔掉（保留 `nMark` 计数）。
剔除不改变任何可见几何，对其它模型零风险。

### 三十·2 参数热区不能无条件抢占动作判定区

`onUp` 的顺序是 `stateFind` → 参数热区 → 动作判定区，参数热区命中即 `return`
⇒ 它盖住的判定区永久失效。实测 11 条热区里 9 条与判定区重叠，`Cloth1`/`Paramring` 是 100%。

**判据（更具体者胜）**：比**可见多边形面积**，小者胜。

- 热区面积 ≤ 重叠判定区里最小的那个 ⇒ 热区胜
- 否则动作胜
- 幽灵区（`nVis=0`）不参与面积比较，直接让位

⚠️ 不能用包围盒面积：斜置件虚高 3–15 倍（`ShoseOff` 盒 82.4 / 真实 5.4）。

**A/B 效果（ougen_8，改前页由 `git show HEAD:gallery_src/index.html` 落盘）**：
HIT 19→26，WIRING 4→0，判定区中心可达 31/31 不变。

### 三十·3 探针侧三个必须记住的坑

1. **`plainWheelNoop` 偶发红不是产品缺陷**：产品的 `ResizeObserver(()=>refit(true))` 会按视口
   尺寸重算基准缩放，连跑多模型时它可能落在"滚轮前/后"之间。判据：`wrap.clientWidth×clientHeight`
   是否变了。修法是取基线前等尺寸稳定（不是放宽阈值）。
2. **重试循环只捕 `RuntimeError` 会漏 WebSocket 超时**：`WebSocketTimeoutException` 不是它的
   子类，会冒泡成 traceback + `exit 1`，把"全部通过"的一步记成失败。超时后必须**重连同一张 tab**。
3. **`WIRING` 要把产品的拖拽编号轮转算进期望集合**：`TouchDragN` 不一定有同名动作组，产品按
   `dragGroupOf` 轮转到现有 `touch_dragN`（实测 `touchdrag6/7 → touch_drag1`）。
   ❌ 已试过并**回退**的错法：给 `WIRING` 加"点击后再采一次候选集" —— 点击后的几何漂移会让
   更多部位进候选集，断言变松，`benningdun_2` 从 2 条红变 3 条。

### 三十·4 「参数跨动作保留」只能用渲染有效值判，且采样点不能依赖 emit

`beforeModelUpdate` 事件在本页**实测不稳定**（同一模型：限跑 3 个动作触发 65 帧，
跑全量一帧都不触发）⇒ 拿它当判据必然得到**空断言**（"0 个被拉走"其实一次比较都没做）。

**可用判据**：把 `coreModel.update` 包一层，**原函数返回之后**立刻读参数值 ——
`core.update()` 用当时的参数算完 drawable，之后 `loadParameters` 才复原成曲线值，
所以这一刻读到的就是**这一帧真正用于渲染的值**，且不依赖任何 emit。

⚠️ `coreModel` 会随换肤/重建换对象 ⇒ 一次性包旧对象会得 `fired=0`。必须周期性重新解析
当前模型的 `coreModel` 并补挂（用函数自身标记 `__retainWrapped` 防重包）。

实测结论（`ougen_8` / 55 个动作 × 12 条装扮参数）：**全部保持，0 偏差**。
（反面对照：直接读 `getParameterValueById` 会报 51/55 个动作"被拉走"，那是曲线值，非渲染值。）

### 工具

`scripts/diag/l2d_param_retain_verify.py`（渲染有效值 + 自愈挂钩 + 空断言红闸）、
`scripts/diag/hit_verify.py`、`scripts/diag/interact_verify.py`。

**项目侧对应**：`docs/WORKFLOWS.md` WF-57、`docs/TROUBLESHOOTING.md` §167。

### 三十·5 三态参数（min < def < max）：默认档是**独立语义**，必须参与两端定义

`ougen_8/ShoseOff` 值域 `-1 / 0 / 1`，三档语义完全不同（实测可见鞋件数）：
`0` = 穿鞋 7/15、`1` = 脱鞋（黑丝光脚）5/15、`-1` = 残缺档 3/15。

把它当两态会在**两条独立路径**上各掉一次进残缺档：

| 路径 | 错误写法 | 后果 |
|---|---|---|
| 启动归属 `stateCurOn` | `cur` 离哪端近就归哪端 | `cur=def` 到两端**等距** ⇒ 判成 `min` ⇒ 每帧把默认值改写掉 |
| 切换目标 `costumeTarget` | `to = 近hi ? lo : hi`（`lo=min`） | 循环 `def→max→min→max→min…` **永远回不到 def** |

**正确写法**：默认值严格落在 `(min,max)` 之间 ⇒ 关端取默认值。

```js
const dv = core.getParameterDefaultValue(ix);
if (typeof dv === 'number' && dv > lo && dv < hi) offV = dv;
```

**验收必须连点 4 次**看往返回切，序列应为 `def, max, def, max`。
只验启动值或只点一次都会漏掉这个 bug（本项目的真实事故就是这么漏过两轮的）。

### 三十·6 「两个参数各管一侧，应当联动」——这个直觉必须先证伪

同一件东西的左右两侧若各由一个参数控制，很容易想当然地写一张联动表。
本项目实测**这个直觉是错的**：`ShoseOff` 与 `Param233` 的驱动件
在 V-X 上分别落在 `-3.0..0.5` 与 `10.1..14.9`，**尺寸差 4–10 倍、逐件镜像配对 0 命中**，
根本不是同一件东西的两侧。

想写联动之前，必须先拿到**第一性证据**。本项目试过、**全部不成立**的渠道：

- ❌ `param_drawables` 的包围盒 X 范围 —— 只是间接推断，会把不相干的两件判成"两侧"。
- ❌ motion3.json 曲线 —— 装扮参数在动作里常为常值 0，导出器又规范成同一形态，
  "取值相等 + 段结构相同"对任意两条都成立（会产出 `[BondEyes, ShoseOff]`）。
  **常值相同不构成证据。**
- ❌ 离线快照（`.diag/all_draw.json`）做镜像配对 —— 快照若取在参数隐藏档，
  **隐藏件顶点是未初始化残值**，必然 0 命中。必须在运行时把参数拨到可见档再量。

结论：**没有第一性证据就不许写联动代码**。宁可只切一个参数（与素材行为一致），
也不要凭推断做出"点一只脚两只脚都变"的错误行为。

### 三十·7 「产品层干预数据」的两条边界（2026-10-29 用户实测纠错两次）

**① 动作里有定值的参数，产品层不许硬钉。**

曾用一张默认档表把 `Param233` 钉成 1，而 `idle` 的动作定值与 moc3 默认都是 0
⇒ 产品与数据打架，用户看到"idle 的默认参数被改错了"。

两条配套纪律：
- 要"默认打开某个装扮"，必须**连该动作的定值一起改**，否则不同动作表现不一致。
- **支撑这条干预的定性被推翻后，干预本身要跟着撤掉**。
  本项目实例：§163 的"少一只鞋 = 素材缺省关闭"被 §169 推翻（真根因是三态参数被钳到
  残缺档），但依据它写的那条 pin 一直留到用户实测反馈才被删。

**② 列表类 UI 必须过滤"无内容条目"，并把折叠量写进标题。**

部件区曾全量列出 310 个部件，其中 84 个挂 **0 个** drawable。
拖空部件零变化，用户会判定"功能没生效"——而通路是好的
（实测把挂 18 件的 `Part34` opacity 调到 0.05，画面变化 520470 px）。
⇒ 用 `parentPartIndices` 统计挂载数，只列 >0 的，标题写 `部件 226（有内容 / 全部 310）`。

**排查顺序（这条省了很多时间）**：用户说"X 没生效"时，**先证明通路本身有效**
——找一个必定有可见效果的样本（挂件最多的部件 / `ParamAngleX`）跑一次。
通路确认 OK 之后，"没生效"只剩两种可能：输入没到，或这个条目本来就没有效果。

**别急着删功能**：参数/部件区是定位"某参数/部件控制什么"的唯一入口，
本项目多次排查（§163 反查、§167 热区几何、§170 绑定反查）都靠它。
用户觉得多余，通常是**标签没说明用途**——先改标签 + 过滤空条目，再谈删。

### 三十·8 三态参数与输入修饰键（2026-10-29 第三轮用户实测纠错）

**① 值域含中间档 ⇒ 离散档位，面板不许用滑块。**
`min < def < max`（如 `ShoseOff` 的 `-1/0/1`）说明它是档位不是连续量。
给滑块会让用户滑进素材里未使用的档位。正确做法：按 switch 渲染，两档取「默认档 ↔ 最大档」，
与点击切换同一语义。判据一行：`dflt > lo && dflt < hi ⇒ switch`。

**② 输入修饰键必须成套定义。**
滚轮与拖拽要用同一套语义，否则用户只能靠记忆：

| 输入 | 裸操作 | Ctrl/⌘ + 操作 |
|---|---|---|
| 滚轮 | 滚页面 | 缩放模型 |
| 左键拖动 | 拖动互动 | 平移画面 |

实现关键：`panMode` 在 `pointerdown` 那一刻由修饰键**定死**，
不能在 `pointermove` 里逐帧判断（中途按/松 Ctrl 会让一次拖动语义漂移）。
同时保留「位移 <6px = 点击」的旧阈值，点击行为一点不改。

**③ 参数对照的像素差必须与 drawable 级差异量级一致。**
同一个 `-1` vs `0` 对照，没停 ticker 时报「34% 画布变化」，停了报「0.19%」——
前者是呼吸/物理在变，不是参数。**两者矛盾时先怀疑仪器，不要先下结论。**
正确做法：停 ticker → 手动 `core.update()+renderer.render()` → 截图前后各断言一次参数值。

## 31. 「点一处同时换两处」与「拖动型互动区」：先证参数归属，再谈联动（2026-10-30，version 1.10.29）

### 31.1 两个独立参数 ≠ 不能联动：否证别把可能性空间砍太窄

用户报「点一处能同时脱穿**双脚**」。上一轮的否证是「`ShoseOff` 与 `Param233` 逐件镜像配对 0 命中
⇒ 不是同一件东西的左右两侧，不能写联动」，据此把联动代码全删。

**那个否证只否掉了「同一批件被两个参数驱动」，没否掉「两批件分属左右脚」。**
改按几何分箱重测（冻结动作、全参数逐参数 min↔max、全件可见性）得到：

| 参数 | 驱动件数 | x 范围 | 归属 |
|---|---|---|---|
| `ShoseOff` | 15 | `-10.5 .. -0.3` | 全部左脚 |
| `Param233` | 16 | `+6.1 .. +10.8` | 全部右脚 |

交集为空，且**没有任何单一参数**能同时改两侧（582 个全扫 0 命中）⇒ 数据层无联动，
只能在产品层成组。**写否证结论时要问一句：我否掉的是哪一个具体命题？**

### 31.2 分箱不能用「模型包围盒中线」

第一版按 `(x0+x1)/2` 分左右，而包围盒被分屏大面板撑成 `x[-430..153]`，中线算到 **-138**，
左右分箱全错，报「同时改双脚的参数：0 个」。**改成按目标件自身的 x 中心分箱**才对。
模型包围盒只在「整模级参数」判定上有用，不能当左右分界。

### 31.3 写参数只走产品 pins 入口（这条写在别的脚本 docstring 里，本轮又踩一次）

为做「干净对照」，每次测量前复位 582 个参数再 `setParameterValueById` 写目标值，读到：

- `ShoseOff` 三档 `-1/0/1` 对 842 件可见性 **变化 0 件**、像素差 **0 px**；
- 而同模型另一探针报「4 件变化」——**两个探针自相矛盾时优先怀疑仪器**。

真因：页面每帧 `loadParameters` 会把参数拉回动作曲线值，直写当场被下一帧覆盖。
唯一可信入口是 `window.__costumePinsByModel[模型]`（由 `__statePinTick` 每帧重申）：

| 入口 | `ShoseOff` | `Param233` | 左右分布 |
|---|---|---|---|
| `setParameterValueById` | **0 px** | 16 件可见性翻转 | — |
| `__costumePinsByModel` | **5592 px** | **15806 px** | SO 左 5008/右 584；P233 左 0/右 15806 |

⚠️ 这条教训**早就写在** `scripts/diag/l2d_shoe_param_diff.py` 的模块文档里。
**动手前先 `Select-String` 一遍 `scripts/diag/l2d_*.py` 的 docstring，别自己发明对照法。**

### 31.4 拖动型互动区：线必须跟手，不能有固定 span

「在分屏线附近左右拖动改占比」这类互动，参数与屏幕位置的关系**取决于画布尺寸与模型缩放**
（实测 1145px 画布上 `Param373` 0..20 对应 **1622px** 行程）。用固定 `spanPx` 的后果：
「拖一点就跑到头」或「拖到底线才动一点」，且换分辨率完全失效。

正确做法 = **标定两端 + 反解**：
已知 `v=lo` 时线在 `xa`、`v=hi` 时线在 `xb`（同一屏幕 y 处），
求使 `x(v)=clientX` 的 `v` —— 与「参数→屏幕 x」的映射严格互逆。实测**误差 0 px**。

配套两条硬约束：

- **绝不每次 `core.update()`**：一次 update 要重算全部 842 件，拖动时每帧调会明显掉帧
  （实测探针扫 6 个值就卡到超时）。遮罩顶点对参数是**线性**的，两点标定 + 线性插值足够。
- **边界取「x 最小的两点」而不是写死顶点索引**：不同模型三角带起始点不同，
  写死会在换模型时静默取错边（装扮热区上已经吃过一次）。

### 31.5 「改动幅度最大」≠「最相关」

上一轮选 `Param149`（宽度变化 4 倍）而放弃 `Param373`，实测 `Param149` 驱动 **667 件**，
拖动它会**整模提亮**（三档两两像素差 51%–62%，包围盒覆盖几乎整幅画面）。
判据里必须含一条「**只影响目标、不影响别处**」：`Param373` 只驱动遮罩 `FanMeng` 一件。

### 31.6 两条仪器陷阱

- **`masks` 不是 `maskIndices`**：`drawables` 的真实字段是 `masks`（`masks[i]` = 第 i 件自己的
  遮罩索引数组，长度 = `maskCounts[i]`）。字段写错让反向统计恒空，打印「0 个」，
  差点被读成「模型里没有结构遮罩」。
- **整页截图判不了「分屏」**：页面左侧列表栏会造成「左亮右暗」的假象。
  必须按 canvas 元素的 `getBoundingClientRect` 裁剪后再做逐行「最强竖直边」检测。

### 31.7 判据清单（照抄）

| 项 | 判据 | 本轮实测 |
|---|---|---|
| 联动生效 | 点 1 次两参数**同档**、再点 1 次**同回** | `1/1` → `0/0` |
| 联动是真双脚 | 画面差分**左右两半都有**变化 | 左 76592 px + 右 74199 px |
| 分屏参数归属 | 该参数只驱动遮罩件、不驱动整模 | 只驱动 `FanMeng` 一件 |
| 拖动生效 | 拖完参数变化、松手保持 | 9.42 → 12.13，1.2 s 后不变 |
| 线跟手 | 反解出的线位置 vs 指针落点 | **误差 0 px** |
| 阴性对照 | 远离线处拖动参数不变 | 不变 |
| 同态复测 | 同参数值两次读数完全一致 | 一致 |

**涉及**：`gallery_src/index.html`（`COSTUME_LINK`、`COSTUME_DRAG`、`splitCalib`/`splitScreenX`/
`splitHitAt`/`splitMove`、`costumeToggle` 成组广播、`__splitInfo`/`__splitScreenX`/`__splitHitAt`）、
`scripts/diag/l2d_split_drag_verify.py`（六条判据验收）、
`docs/TROUBLESHOOTING.md` §173/§174、`docs/WORKFLOWS.md` WF-58。

## 32. 分屏拖动的「界限」与「画面跟随」：先证机制存在，再谈手感（2026-10-30，version 1.10.30）

### 32.1 只验「线会动」不够，必须验「内容会不会跟着动」

上一轮验收分屏拖动只跑了四条判据（线单调移动 / 拖动生效 / 松手保持 / 阴性对照），
**全绿**，但用户一眼看出「和游戏不一样」。缺的那一条是**内容位移**：

| 判据 | 方法 | 结论 |
|---|---|---|
| 线会动 | `__splitScreenX` 随参数单调 | ✅ |
| **内容会跟着动** | 一维互相关求右半 dx | **❌ dx 恒为 0（纯裁切）** |
| 内容件的可见性会变 | 842 件 `(vis, opacity)` 两态快照 | ❌ 变化 0 件 |
| 有"两份副本"所以能两半各自取景 | drawable / part 名去重 | ❌ 重名 0 |

⇒ **「线会动」与「画面跟随」是两件事**。用户说"跟随"时，验的必须是**内容位移**，
不是边界几何。这条要写进任何「拖动型互动区」的验收清单。

### 32.2 判「拖动界限」不能用「内容包围盒」

第一版用「遮罩 fan-out 件的包围盒」当内容范围，算出 `vMin=0 / vMax=19.0`（几乎等于值域，等于没夹）。
原因：fan-out 里包含**全屏背景**，它的包围盒就是整幅画布。

正确判据：**遮罩边界必须落在画布内部**。线跑出画布时被遮那一侧整块空
（实测 v=19.0 时左侧内容占比 **0.0%**）。把「边界 x ∈ 画布内」翻译成参数值区间即可
（边界 x 随参数线性，已两点标定）。

验证必须包含「两端各自的左右两侧内容占比」——只看参数值被夹住不算，要看画面真的两侧都有内容。

### 32.3 「整模级参数」不等于「干扰项」

`Param147/148/149/162` 各驱动 667 件，我上一轮把它们当「整模级干扰」排除了。
但**驱动全部件正是相机/整体变换的特征**。判它们的类型不能用互相关（整幅缩放/旋转下
不存在单一 dx，err 会到 70–200），要用**6×6 网格变化分布**：

- 整幅均匀变（80–89%）⇒ 整体变换
- 只少数格变 ⇒ 局部

### 32.4 探针关缓存是硬要求

`model3.json` 被浏览器缓存。改完判定区后新开探针仍读旧副本
（`hit_verify` 报 60 条，服务器已吐 120 条），差点把「改了不生效」当成产品缺陷。
`gallery_ui_shots.Page.__init__` 已加 `Network.enable` + `Network.setCacheDisabled(true)`。

### 32.5 判重只能按原样 Id（判定区补登记）

moc3 里 `TouchHead` 与 `Touch_Head` 是**两个真实、位置不同的 drawable**，指向同一动作组。
按归一化名去重会把 59 个真实区域整块丢掉（判定区 120→60）。
「共用动作组」是设计，不是缺陷。详见 TROUBLESHOOTING §175 / WF-59。

**涉及**：`gallery_src/index.html`（`splitCalib` 的 `vMin/vMax`、`splitMove` 夹取、
`__splitInfo` 导出）、`scripts/fix_model3.py`（下划线形态）、
`scripts/diag/hitarea_audit.py`、`hitarea_missing_cause.py`、`hitarea_underscore_check.py`（新增）、
`scripts/diag/gallery_ui_shots.py`（关缓存）。

## 33. 判定区找不到真源时：先问「游戏用什么判命中」，别从字节里推（2026-11-02，version 1.10.32）

**触发场景**：互动区「点了没反应 / 点了播错动作」反复修不好，且改法都是「补一条具体规则」
（补下划线形态、补编号映射、加覆盖度闸门……），每修完一处又冒出新一处。

**判死判据（本轮实测，262 模型全量对照）**：当你的判定区是**从 moc3 字节里正则截取
`Touch*` 字符串**得来的，去跟真源比一次，若同时出现下面两条，就说明**整个方向错了，
不该继续补规则**：

- **少登**：真源有、你没登记。典型成因 `if cand in gexact` ——「没有同名动作组就丢弃」。
  实测 **601 区**，几乎全是 `TouchDrag*`。
- **多登**：你登记了、真源没有。典型成因 `known` 只按**原样 Id** 判重，
  `TouchHead` 与 `Touch_Head` 被当成两个区。实测 **72 区**（`chaijun_6` 146 vs 真源 100）。

**两个方向同时错且全程静默 = 猜法的结构性缺陷**，继续打补丁只会把错误的覆盖面向不同方向挪。

**正确做法：去找游戏自己怎么判命中**

Unity/Cubism 项目的交互区通常是**挂在 GameObject 上的组件**，不是 model3.json 里的字段：

`python
# 关键：先建 MonoScript 类名索引，再按类名筛 MonoBehaviour。
# 不要去猜组件里有什么字段——字段名随插件版本变，类名稳定得多。
scripts = {o.path_id: o.read().m_ClassName
           for o in env.objects if o.type.name == 'MonoScript'}
for o in env.objects:
    if o.type.name != 'MonoBehaviour': continue
    d = o.read()
    if scripts.get(d.m_Script.path_id) != 'CubismRaycastable': continue
    yield 宿主 GameObject 名      # TouchHead / TouchIdle6 / TouchDrag17 ...
`

**三条配套判据（缺一条都会翻车）**：

1. **定序**：真源枚举顺序是按包里对象顺序来的、**是散的**（`aersasi_3` 第一个是 `TouchDrag10`）。
   直接落盘会让 `HitAreas[0]` 每次含义不同，而前端与探针普遍假定「第一个是头部」。
   ⇒ 必须把 `TouchHead/Body/Special` 固定在前三、其余按名排序。
2. **真源只给「有哪些区」，不给「播什么」**。区名→动作组的匹配层仍要自己留
   （`TouchIdle6 → touch_idle6 / idle6`），且**找不到组时回填区名本身**而不是丢弃——
   `Id` 能过 `getDrawableIndex` 就保证可点，`Name` 查不到组时 play 走 try/catch → no-op。
3. **真源缺失就硬失败**。不要留「猜法兜底」：缺真源时跑出来的产物是错的，
   **让它"能跑完"比让它失败危险得多**。实测硬失败信息比静默降级有用一个数量级。

**「区名与参数名同名」是个危险的假设**：实测 circle 类 252 条里 **67 条不同名**
（`TouchDrag17 → touch_drag30`、`TouchIdle15 → ParamLegLAngle`、`TouchDrag5 → xsqhpz3`）。
任何「`TouchDragN → touch_dragN`」式的编号映射，在这 67 条上都必然是错的。
⇒ 编号轮转只配当**兜底**，正确来源是配置表（本项目 `ship_l2d.json` 的
`draw_able_name → parameter` 字段）。

**已排除的假设（别再重走）**：
- ~~「交互逻辑在 libil2cpp.so，必须逆向」~~ → 业务逻辑多在 Lua 里（tolua 绑定），先查
  `CN/view/**` 与 `CN/controller/**` 再谈逆向。
- ~~「按归一化名去重能合并重复登记」~~ → 会**吞掉真实区域**（实测判定区 120→60）。
  `TouchHead` 与 `Touch_Head` 是两个真实、位置不同的 drawable，共用动作组是设计。

**涉及**：`scripts/extract_hitareas.py`（新）、`scripts/fix_model3.py`（两段猜法整段删除）、
`scripts/build_ship_l2d_map.py`（新）。
详见 TROUBLESHOOTING §182 / §183、WF-16。

## 34. 验收判据必须来自真源规格表，不能来自我们自己的探针（2026-11-06，version 1.10.33）

**症状（这次不是产品 bug，是验收方法本身的 bug）**：十几个用户反馈逐个修，每次都用新写的探针
证明「已修复」，但三次实测都是假绿 —— 探针与实现**共享同一个错误理解**，修错方向时一起错。

**做法（三段式，可复制到任何「产品 vs 真值」场景）**：

1. **生成器只读真源**：`gallery key → 配置表 prefab → ship_l2d_id 行清单 → 行字段 → motion3.json 曲线`，
   语义走反编译 lua；**每条规格带 `文件:行号`+原文引证**，行号在 build 时现查（写死的行号会静默指错）。
   生成器源码里**连被测前端文件名都不许出现**，用「拼装针 + grep 自己」做成运行时自查
   —— 否则「不读前端」这句注释过几轮就会被顺手绕开。
2. **每条规格必须带混淆分析**：算出「同时刻还有谁的曲线能产出同一个值」。真源自己会制造假绿
   （某动作组曲线把参数推到 12，而 `state_sets` 也写 12 ⇒ 观测到 12 无法归因）。
   区分力判据：`kind=none`（曲线完全不驱动该参数）最硬；`const` 且值 ≠ 期望 ⇒ 次硬；
   `explains=true` ⇒ 只能靠**动作前基线 ≠ 期望值**的差分才成立。
3. **裁判必须有自测与阴性对照**：仪器自测（一条**已知必过**的规格）+ 阴性对照
   （把期望值改成与真源相反，**必须判红**）。任何一条不过就退出码非零、**不输出通过率**。
   阴性对照要选「真值、空转值、曲线常量值三者都不等」的数：用 `0` 当对照，
   在「0 也是待机曲线值」的参数上会判成不可归因，测出来的不是裁判的区分力。

**判决四态**：`PASS`（值对且差分成立）/ `FAIL`（值错）/ `CONFOUNDED`（值对但无差异可判）/
`ERROR`（前置没建立）。**后两态单列，绝不许静默算成通过。**

**API 层的三条硬约束（会直接影响读数真假）**：
- `__l2CostumeById(id)` 是 **toggle、只收 1 个参数**；设值必须「读 → 不等才点 → 等收敛复读」。
- **不能 `sleep(smooth)` 读值**：`smooth=100` 的 toggle 实测 286 ms 才到位，等 180 ms 读到 0.27/0.75
  ⇒ 判成「没生效」的假红。判据是「收敛」，不是「等一个猜出来的毫秒数」。
- 反过来也**不能用「收敛到期望值」当读时机**：期望值 == 现状时会立刻返回、读到 tween 未起步的帧
  ⇒ 假绿。「等值稳定」才是与方向无关的读法。

**数据字段别混维度**：`listener_data.type` 是**订阅的事件通道**；`change[i][0]` 是**写入方式**
（1=相对累加、2=绝对赋值）。把后者当通道号会得出「这些行永不触发」的错误结论。

**涉及**：`scripts/diag/build_behavior_spec.py`、`scripts/diag/eval_behavior_spec.py`、
`docs/spec/behavior_spec.json`、`docs/WORKFLOWS.md` WF-60、`docs/TROUBLESHOOTING.md` §333。

## §26. 探针/仪器自检补充判据（2026-11-08，全部来自真实事故）

### 26.1 同一个对象不要在多个位置整对象赋值

```
症状（本轮 4 次）：`out.headClick={...}` 出现在 4 个不同位置
  S615 写 geom  → 被 S610 的 drift 覆盖
  S616 写 click → 连带把 geom 覆盖
⇒ 每次整对象赋值都丢掉前面写入的字段
⇒ 探针读不到诊断 ⇒ 排查时无从下手

正确做法（两种，选一，**混用就错**）：
  ① 单一写入口：先 `const HC={}`，各诊断写 `HC.xxx=`，最后
     `out.headClick = Object.assign({}, HC, { ...业务字段 });` 只赋一次
  ② 逐字段赋值：`out.headClick.geom = ...; out.headClick.drift = ...;`
     **不要**再出现 `out.headClick = {...}`

判据：`grep -c 'out.headClick='` 应 ≤ 1（若 >1 就是重复整对象赋值）
```

### 26.2 改 Python 内嵌 JS 块后必须用 `node --check`

```
事故（本轮 2 次）：
  改了 `JS = r"""..."""` 里的代码 ⇒ 括号失衡
  `py_compile` 通过 ⇒ **它只查 Python 语法，查不出内嵌 JS**
  运行时才报 `EVALERR Uncaught | SyntaxError: Missing catch or finally after try`
  ⇒ 5 个模型全挂，输出被巨型 JSON 淹没，看不出错误行

正确验法（唯一可靠）：
  ① 用正则从 .py 里抽出 `JS = r"""..."""` 的内容
  ② 写到临时 .js
  ③ `node --check <临时文件>`
  ⇒ 它会给出**精确行号与列号**（本轮定位到 L346 / L465）
  ⇒ 见 `scripts/diag/check_iv_js.py`
```

### 26.3 修「疑似回归」前先做零差异核对

```
事故（本轮）：WF-16 第 4 步红，我连续改了 5 轮探针（S610→S617）全失败
真正该做的第一步：
  `git diff <上次全绿commit> HEAD -- gallery_src/index.html`
  ⇒ 输出 **0 行** ⇒ 产品代码零差异 ⇒ **不是回归** ⇒ 不用再猜机制

⇒ 判据：任何「某步由绿变红」的排查，第一步永远是
   「产品目录与上次全绿 commit 是否有差异」
   有差异 ⇒ 查差异
   无差异 ⇒ 查**探针/环境**（几何、时序、漂移、坐标）
```

### 26.4 屏幕外顶点导致的「几何不可测」

```
事故（本轮 aersasi_3）：
  headClick 判据 FAIL（paramChanged=false），但产品 `__costumeToggle` 实测正常（v -7.6369 → 30）
  根因：`TouchHead` 顶点中心 px=**-384.2**，落在 rect.left(292.4) **之外**
        ⇒ pointerdown 不被 canvas 接收 ⇒ 参数不动
  而外部复刻（页面刚加载即点击）能生效（0.722 → 30）
        ⇒ 差别是探针在点击前做了 wheel/drag/空点测试，模型已被缩放/平移

⇒ 判据：几何点击类探针必须**在点击前判定坐标是否在 canvas 内**
   `g.x ∈ [0, rect.width]` 且 `g.y ∈ [0, rect.height]`
   否则标 `GEOM_OFFSCREEN`（**独立结论**，既不 PASS 也不 FAIL，
   不许静默算 PASS 也不要误判成产品缺陷）
```

### 26.5 参数自漂移会让「值是否变化」判据失效

```
事故（本轮 ParamNeckZ）：
  无任何操作时，20 采样 × 0.5s 实测轨迹：
    0.1926 → 1.928(峰) → -2.6548     幅度 **4.5828**
  ⇒ 判据 `|v - v0| > 0.5` 无法区分「点击引起的变化」与「自漂移」
  ⇒ paramChanged 无论 false/true 都不可信

⇒ 判据：任何「判某参数是否变化」的断言，必须先测**漂移基线**
   静置采样得 driftMin / driftMax
   · 生效 = `v > driftMax + margin` 或 `v < driftMin - margin`
   · margin = `max(0.35, span*1.5)`（自适应）
   · span > 3.0 ⇒ 该参数用绝对值判据**不可测**，标 `DRIFT_UNMEASURABLE`
```


### 26.6 本节的自检清单（每次改探针前过一遍）

| 检查项 | 判据 | 命令/方法 |
|---|---|---|
| 有无重复整对象赋值 | `out.xxx=` 出现 ≤1 次 | `grep -c` |
| 内嵌 JS 语法 | `node --check` 通过 | `check_iv_js.py` |
| 产品目录零差异 | `git diff <上次全绿> HEAD -- gallery_src/` = 0 | `git diff` |
| 几何可测 | 点击坐标在 canvas 内 | 探针内断言 |
| 参数可测 | 漂移 span ≤ margin*3 | 静置采样 |

## §27. 判定区点击行为对齐（2026-11-08，用户报「点判定区效果不对」）

### 27.1 真源只有一条链时，不要加「仲裁规则」——该复刻结构

```
我最初给 onUp 加了一条仲裁：「该区有 action ⇒ 动作优先」。
它修好了「有 action 被别的区装扮热区抢占」，
但修不了「无 action 被别的区抢」——costumeHitV(坐标) 命中的可能是**另一个区**的装扮。
⇒ 在错误的框架里打补丁。

读了真源 live2d.lua:585-604 onPointDown 才发现：
    slot2 = liveCom:GetDragPart()      -- 返回**一个下标**（下标最大者胜）
    slot3 = dragParts[slot2]           -- 下标 → **一个区名**
    for drags: if drawAbleName==slot3 then drag:startDrag() end
⇒ **真源只有一个命中区，只激活那一个区的 drag**，根本不存在两条链的竞争。

⇒ 我们的产品有两条**独立判定链**才是根源：
    costumeHitV(坐标)  —— 按坐标扫装扮热区
    hitAll(几何)       —— 按多边形扫判定区
⇒ 正确修法是**让装扮对象由命中区决定**，不由坐标独立算出：
    name = localHit(cx,cy)                    // = 真源 GetDragPart
    own  = 该区自己的装扮参数（__l2Rows 里 draw==name && kind==='circle'）
    cb.id == own  ⇒ 保留（同区双语义，真源如此）
    cb.id != own  ⇒ cb=null（跨区 ⇒ 让位，走动作）
```

**判据**：修法要引入新的仲裁规则时，先问「真源里是不是本来就没有这个冲突」。
有冲突 ⇒ 我们的结构错了，该复刻结构，而不是加仲裁。

### 27.2 `const` 变量被 `=null` 赋值会抛 TypeError，而外层 try/catch 会静默吞掉

```
事故（本轮浪费 5 轮 S651→S665）：
  L11551: `{ const cb=cd || costumeHitAt(...)`    ← const
  我的判据: `if(...){ cb=null; }`                ← 对 const 重新赋值
  ⇒ TypeError: Assignment to constant variable
  ⇒ onUp 外层 `try{...}catch(e){}` **静默吞掉**

现象极具迷惑性（三个信号同时出现，但**没有任何报错**）：
  · pill 文案不更新（停留在初始提示）
  · 动作不播
  · 诊断出口零调用（插桩记录 `__l2ActionFor` 调用数为 0）

⇒ 我先后查了"actionFor 拿不到 key""cb.owner 恒 null""行数据缺失"，
   全都是错方向 —— **真正原因是赋值抛错被吞**。
```

**判据**：
1. 改代码前先看目标是 `const` 还是 `let`；
2. 任何"改了但没生效"的排查，**第一件事是怀疑赋值抛错被吞**
   —— 给那个 `catch` 加一行 `window.__errLog.push(e.message)` 就能立刻看到。

### 27.3 探针取坐标与用坐标不能跨帧

```
事故：模型在呼吸/物理中持续摆动
  同一次会话两次采样 TouchHead：gx=688 → gx=657（**差 30px**）
⇒ 我"先一次性算全部坐标 → 再循环点击" ⇒ 坐标全部过期 ⇒ 点空 ⇒ 10/10 假红
⇒ 而用产品出口 __l2LocalHitAll(新鲜坐标) 测同一批点 ⇒ 9/10 命中
⇒ 两个结果矛盾 ⇒ 假红确认
```

**判据**：
1. 每区**当场算坐标 + 当场点击**（同一次 ev() 里原子完成，或至少 <1 帧）；
2. 出现"我的探针"与"产品出口"结论矛盾时，**优先信产品出口**，先查自己。

### 27.4 「真源没有配置行」≠「真源没有依据」

```
TouchBody / TouchSpecial 在 ship_l2d.json 里**没有行**（map 也没有）。
我倾向"没依据就不改（保持切参数）"，原则对 —— 但这里真源另有依据：
  Cubism SDK 的 HitArea 命名约定：TouchHead→touch_head / TouchBody→touch_body
                                  / TouchSpecial→touch_special
  产品 L11422-11435 的注释自己承认了这点，且已有 `_std` 兜底映射。
⇒ 前提必须先验：`ougen_8/motion/` 里 touch_body / touch_head / touch_special
   **三组都存在**（实测存在）⇒ 可以播。
⇒ 有组 ⇒ 播；没有 ⇒ 保持现状并在文档记「该模型无此组」。
```

### 27.5 本轮最终验收（`ougen_8`，真实 pointer 点击，每区当场算坐标）

| 区 | 真源 | 修复前 | 修复后 |
|---|---|---|---|
| TouchHead | SDK 标准三区 | touch_head | touch_head ✅ |
| TouchBody | SDK 标准三区 | 切 Stock1 ❌ | **touch_body** ✅ |
| TouchSpecial | SDK 标准三区 | 切 Param26 ❌ | **touch_special** ✅ |
| TouchDrag11 | 参数型 | idle | idle ✅ |
| TouchDrag15 | circle(Stock1) | 切 Stock1 | 切 Stock1 ✅ |
| TouchDrag17 | circle(ShoseOff) | 切 ShoseOff | 切 ShoseOff ✅ |
| TouchIdle1 | touch_idle1 | idle ❌ | **touch_idle1** ✅ |
| TouchIdle14 | touch_idle14 | idle ❌ | **touch_idle14** ✅ |
| TouchIdle20 | touch_idle20 | idle ❌ | **touch_idle20** ✅ |
| TouchIdle7 | **touch_idle8**（不是 7） | idle ❌ | **touch_idle8** ✅ |

```
⇒ 播对 4 / 播错 **0**
```

## §28. 判定区命中判据（2026-11-08，多模型验证后校正）

### 28.1 判定「播对」必须用命中集合的 idx 最大者，不能用「该区自己的 action」

```
真源 `GetDragPart` 反汇编（docs §217）：
  cmovg ecx, r13d          ; if (result > v) v = result
  cmovns r13d, ecx         ; if (idx >= 0) result = v
⇒ 遍历 hitResults，对每个在 DragParts 里找下标，**取最大值**
⇒ **下标最大者胜**（后注册的换装/互动区赢）

❌ 错误判据：点该区中心 ⇒ 必须播**该区自己的** action
✅ 正确判据：点该区中心 ⇒ 必须播 **hitAll(该点) 里 idx 最大者** 的 action

我在 4 条上各错一次（ougen_8 TouchIdle18/3/2、baifeng_2 TouchIdle15）：
  该点实际有 2~3 个候选区重叠，idx 最大者是**别的区** ⇒ 播那个区的动作是对的
  而我按"该区自己的 action"判 ⇒ 全判成"播错" ⇒ 4 条假红
```

### 28.2 「播错必须为 0」优于「播对率 ≥95%」，且必须分类计

```
A 类：真源有 action（该播动作）
B 类：真源无 action 但有 parameter（该切参数）
C 类：两者都无

判据：**A 类播错 == 0 且 B 类切错 == 0**，分类计不合并
⇒ 合并成"播对率"会让「B 类全错但 A 类全对」显示成 50%，掩盖系统性缺陷
⇒ ≥95% 的阈值在 300 个区时允许 15 个错，用户仍会大量遇到
```

### 28.3 覆盖率的分母必须区分「可测」与「结构性不可达」

```
事故背景：首轮 6 模型覆盖率只有 21%（78/365），我一度想"必须提到 ≥80%"。
实测（遍历全部动作组）后确认这是**数据事实**：
  aersasi_3      静止 1/67，试推进 12 个 → 只 1 个能进
  feiteliedadi_4 静止 4/68，试推进 12 个 → **0 个**能进
  典型顶点 vx：-15432 / -18472 / +67340 / +75986
⇒ 模型宽约 28 画布单位（约 880 px），这些区在 **15000+ 单位**外
⇒ 结构性停放值 ⇒ 视觉上无法点击 ⇒ 游戏里同样点不到

⇒ 判据：报「可测 X / 全部 Y」，并**明写不可达原因**；
   不能对探针提「覆盖率 ≥80%」这种数据本身不允许的硬指标
```

### 28.4 引用「真源依据」必须真的读真源，不能拿产品注释当二手证据

```
我的错：判 TouchBody/TouchSpecial 该播 touch_body/touch_special 时，
        依据来自产品 L11422-11435 的注释，不是真源。
审核指出后查 docs 才发现真源依据早已入库：
  docs/TROUBLESHOOTING.md:3136 / 3216
  `assistantTouchParts` = `{"TouchSpecial","TouchHead","TouchBody"}`
  来源 `live2d.lua:710` / `live2dpainting.lua:762` 的 `SetTouchParts(...)`

⇒ 判据：① 优先去 docs 检索已有取证（本项目有 600+ 条 §编号）；
        ② 若要用"代码注释说真源如此"当依据，必须再往前一步核实，
           或明确标注"二手证据，待核实"
```

### 28.5 判「某条播错」前必须隔离复测

```
必须做：① 强制回 idle 并**轮询到 currentGroup === 'idle'**；
        ② 当场重算坐标（模型在呼吸中摆动，跨帧即过期）；
        ③ 点击后**轮询到变化**，不固定时刻采样
⇒ 否则残留动作会污染读取 ⇒ 假红
```

### 28.6 判据本身可能不稳定 —— 要改成「过程性」而非「时刻性」

```
事故（WF-16 第 15 步，心形一开局就满）：
  旧判据：`samples[0] < 终值`     ← **时刻性**，依赖恰好某个采样时刻
  实测：同一产品行为下，2 次跑 1 红 1 绿
  ⇒ 不是产品不稳定，是**判据选错了物理量**

  页面内逐帧采样（requestAnimationFrame）证明产品完全正确：
    +164ms v=0 → +467ms v=0.1 → +765ms v=0.2 → 每帧 +0.1

  ✅ 新判据：`存在采样点 <= 终值一半`   ← **过程性**
     真正的"一开局就满" = 所有采样点都等于终值（无任何中间值）
     若 samples=[12,12,12,15] ⇒ 无 <=6 的点 ⇒ 红
  ⇒ 修后三连跑 rc=0/0/0
```

**判据**：
1. 某判据在**同一产品行为下时红时绿** ⇒ 是判据选错了物理量，不是产品不稳定；
2. 优先用「过程性」判据（存在中间态）而不是「时刻性」判据（某时刻等于什么）；
3. 「某步由绿变红」第一步是**页面内逐帧密采样**，先看原始行为，再谈回归。

### 28.7 探针「播前等稳定」要等两层

```
只 sleep 固定秒数不可靠（前一条 clip 可能长 12.5 秒）
⇒ ① 轮询 currentGroup 到目标组（上限 N×0.85s）
   ② 再轮询参数值连续 2 次相同（容差 0.01，上限 N×0.25s）
⇒ 才播目标动作并采样
```

### 28.8 平滑层（Cubism per-drag 参数平滑）的四条硬事实（2026-11-08）

```
① **算法是「固定起点 + 累计时间线性插值」，不是「每帧向目标逼近」**
   真源 `live2dextend.lua:156-164`：
     elapsed = clamp(elapsed + dt, 0, dur)
     value   = start + (target - start) * elapsed / dur
   ⇒ 在 T 时刻**精确到达**；与帧率无关
   ⇒ 指数逼近永不精确到达、且依赖帧率 ⇒ 两者不可混用

② **两个时长字段**：推进用 `smooth`，回弹用 `smoothRevert`
   `setTargetValue` 时**累加器清零**（parameterSmooth=0）
   ⇒ 用 `revert` 判断"是否回弹"，用 `smoothRevert` 做回弹时长

③ **起点 = 旧目标**（不是当前渲染值）⇒ **必然产生跳变**
   ⇒ 不许用"无跳变"当判据（我踩过：直觉判据与真源相反）

④ **smooth 单位是毫秒**（中位数 100）；同一 parameter 可能有多行不同 smooth
   （实测 48 个参数有多值，`touch_drag1` 有 12 个值 10~3000）
   ⇒ **必须按「行」配置，不能按「参数」**
```

**隔离做法（安全启用）**：默认关闭 + 白名单；影子模式先算不生效，验证零影响后再切 apply。

### 28.9 headless 验平滑的两条环境限制（务必先读）

```
① **帧间隔 ~285~313ms**（rAF ~3.2Hz）而真源 smooth 中位数 100ms
   ⇒ 帧间隔 > 平滑时长 ⇒ **采不到中间值**
   ⇒ 必须用「时长覆盖」把时效拉长（如 1500ms），或改用有头浏览器

② **高频 put 会与产品每帧自己的 put 竞态** ⇒ target 反复重置
   ⇒ 端到端测平滑不能靠高频外部驱动
```

### 28.10 纯函数验算法 + 交叉复算（防"验的和跑的不是一个"）

```
验算法用纯函数（不受产品干扰），但纯函数必须与生效路径**共用同一份实现**
⇒ 再加**交叉复算**：让两份独立实现逐点比对，必须零不一致
⇒ 若各写一份且不比对 ⇒ 假绿（验的那个不是跑的那个）
```

### 28.11 采样间隔必须 >= 2 x **实测**帧间隔（不许硬编码）

```
事故（S728/S732）：
  headless 实测 rAF 帧间隔中位数 **294.8ms**（~3.39Hz）
  （审核独立复测一致；它上轮引用的 `ticker.FPS 59.88` 是错的，已自认）
  而探针普遍用 `t(150)` / `t(200)` 做"连续 N 次相同"判据
  ⇒ **间隔 < 帧间隔** ⇒ 连续两次采样可能落在**同一帧**
  ⇒ "同帧两次相同"被误当"已稳定" ⇒ 判据不稳
⇒ 正确间隔必须 >= 2 x 帧间隔 = **600ms**（确保每次采样跨过至少一帧）

✅ 建可复用工具让探针**实测**：
   scripts/diag/frame_rate.py
     measure(ev, n=10)   -> {gapMs, hz, minMs, maxMs}
     settle_ms(ev)       -> 建议间隔（= 2 x 实测帧间隔，下限 600）
```

**同族三条判据**：
```
① **报性能数字前必须当场复测**：headless 帧率随负载变化，早前读数不可复用
② **修好行为后回头检查依赖旧行为的判据是否过期**：
   S661 单链修复让 aersasi_3 的 TouchHead 从"切装扮"变"播动作"（合法变化），
   而探针 EXPECT_COSTUME 是旧行为快照 ⇒ 造成假红
③ **产品自带诊断与探针读数矛盾时，先查探针**：
   pill 说播了 touch_head 而探针读 played=idle ⇒ 一定是读取时机问题
   （循环被 `!S0.costume` 短路跳过）
```

### 28.12 分母为 0 的"全部通过"是最危险的一类假绿

```
事故（S737）：
  我按 `{param: ...}` 假设解析 `listener_data.change`
  ⇒ 实际结构是 `[[op, [名字列表], 值], ...]` ⇒ **0 命中**
  ⇒ 脚本输出「全部单行 ⇒ 可以接 change 通道」
  ⇒ **用一个空集合得出了肯定结论**

⇒ 这类假绿不报错、不空转、不留痕，比"脚本崩溃"和"结果为空"都危险
```

**判据**：
```
① 任何"全部满足 X"的结论，必须先断言 **样本数 > 0**
② 统计脚本必须**打印分母**并显式检查非零
③ 解析任何真源结构前，**先 dump 一行原文**验证假设
   （我 S738 才做这一步，才发现真实结构完全不同）
```

**同族**：`live2ddrag.lua` 的 `change` entry = `[op, [动作组名], 值]`，
其中 op=1 相对 / op=2 绝对，而**名字是动作组名，不是参数名** ——
所以"平滑层白名单"应按「动作组播放时写哪些参数」定，不是按 change 的名字定。

### 28.13 本地服务器类故障的三条判据（2026-11-08）

```
① **"改成 X 就好"类建议，必须先实测 X 是否是当前瓶颈**
   审核判 `_gallery_server.py` 是单线程、建议改 `ThreadingHTTPServer`
   ⇒ 实测并发：大文件 0.11s + 小文件 0.0s，总耗时 **0.11s = max（非 sum）**
   ⇒ **已是多线程**（Python 3.15 的 `-m http.server` 默认 ThreadingHTTPServer）
   ⇒ 改它无效

② **"服务器莫名退出且 stderr 空" ⇒ 先查请求处理异常**
   真根因在服务器日志里：
     ConnectionResetError: [WinError 10054]
       shutil.copyfileobj → socketserver.write → self._sock.sendall(b)
   ⇒ **Chrome 传 38MB 大文件时断连 ⇒ 裸 http.server 未捕获 ⇒ 进程退出**
   ⇒ 后续步骤全部 chrome-error
   修法：自定义 Handler + Server，把 ConnectionReset/Aborted/BrokenPipe 忽略

③ **本地服务器必须与测试同生命周期**
   `Start-Process` 启的进程会**随父进程退出被带走**（特征是 stderr 为空）
   ⇒ 正确做法：让**被测框架自己 Popen 拉起依赖服务**并 atexit 关闭
   ⚠️ 调用位置必须**在任何服务器预检之前**（插错两次都会导致预检先失败）
```

**稳定性判据（审核给）**：`全绿` = **连续 3 次完整跑完且 rc=0**；
中断记 `INCOMPLETE`（不是通过也不是失败），且必须报「完整次数/尝试次数」。
**WF-16 实测 1/3**（第1次全绿 / 第2次第4步失败 / 第3次7步中断）⇒ 稳定性未达成。

### 28.14 本地服务器"莫名退出"的四层排查顺序（2026-11-08）

```
按此顺序逐层实测排除（我用了 10+ 轮才走完）：
  ① 请求处理异常：ConnectionReset / Aborted / BrokenPipe
     日志特征：`ConnectionResetError [WinError 10054]` + `sendall`
     ⇒ 裸 `python -m http.server` 未捕获 ⇒ 进程退出（Chrome 传大文件时断连）
  ② 父进程生命周期：`Start-Process` 启的会被带走（特征是 stderr 为空）
  ③ **Job Object 兜底**（最隐蔽）：
     探针框架（如 chrome_tree）用 `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`
     + `AssignProcessToJobObject` ⇒ 父进程一死，内核杀光 job 内**所有**进程
     ⇒ **DETACHED 不阻止**（它只脱离进程树/控制台，不脱离 Job）
     ⇒ 日志**为空**（内核杀，不执行任何代码）是这层的特征
     ⇒ 唯一解：让**外层进程立即退出**，服务器成**孤儿**（`start_server_once.py`）
  ④ 内存压力：跑到内存大户步骤时被杀（心跳日志能给出"活了多久"）
```

**判据**：`DETACHED` ≠ 脱离 Job。两者是**正交**的：
- `DETACHED_PROCESS` ⇒ 脱离**进程树/控制台**
- `BREAKAWAY_FROM_JOB` ⇒ 脱离 **Job**（被拒时用"孤儿"绕过）

### 28.15 平滑层的四个数值/量纲事实（2026-11-08）

```
① **固定步长是 20ms（50Hz），不是 16.667ms（60Hz）**
   真源依据链（实测闭合）：
     event.lua:223  FixedUpdate = function(slot0)   ← slot0 = FixedUpdate 参数
     event.lua:224      uv0:SetFixedDelta(slot0)
     time.lua:47        uv0.fixedDeltaTime = slot1
     time.lua:70    fixedDeltaTime = 0               ← 初始 0，未显式设过
   ⇒ = Unity Time.fixedDeltaTime 默认 **0.02s = 50Hz**
   ⚠️ 别拿 `Application.targetFrameRate`（live2ddrag.lua:15）推 ——
      该变量**全文件只赋值、从未被使用**，与固定步长无关

② **内部一律毫秒**（dur 来源 map.json 的 `smooth` 本就是毫秒）
   边界零转换；出口命名带 Ms（`__l2SmoothDurOverrideMs`）；
   dur<1 时置 `__l2SmoothWarnUnit='SUSPECT_SECONDS'`（抓"按秒传 0.1"）

③ **`CustomSmoothValue` 默认用 Time.deltaTime，但唯一调用点传 fixedDeltaTime**
   ⇒ "真源用固定步长"的依据是**调用点传了什么**，不是函数默认值
   ⇒ 若将来发现别的调用点没传 slot4 ⇒ 那个走真实时间 ⇒ **两种行为并存**

④ **改常量后必须扫所有断言该常量的地方**
   把 16.667 改成 20 后，验收脚本判据仍写 16.667 ⇒ 红（本项目第三次同类失误）
```

**同族判据**：「等某状态停止/稳定」的等待必须 **>= 2×帧间隔**（headless ~300ms ⇒ 700ms）。
`cancelStopsDrag`（300→700）与 `headClick`（200/150→650）是同一族缺陷。

### 28.16 「清理动作互杀」：清理只能有一个权威来源（2026-11-08）

```
事故（S766，审核定位 + 我 A/B 确认）：
  本项目有两层 Chrome 清理：
    · probe_guard.purge_residual（探针级，按 `[.]diag` 全杀）
    · wf16._reap_stale_chrome（回归级，每步前清）
  ⇒ 叠加时**互相杀死对方正在用的进程**

真凶代码（probe_guard.py L176-179，**无条件**路径）：
  if time.time() - t0 > timeout:
      purge_residual()          ← 不看是谁在跑，直接按 `[.]diag` 全杀
  而 acquire() L121-124 是**有条件**的（n > MAX_RESIDUAL 才 purge）
  ⇒ **只看函数体会改错地方**

触发链条：
  wf16 第 4 步 → interact_verify → ensure_single → wait_chrome_free
  → 前序残留 > 24 → 等 25s 不降 → 无条件 purge
  → 杀掉正在跑的 Chrome ⇒ Stop-Process = TerminateProcess ⇒ **rc=-1**

A/B 对照（决定性）：
  带 AL_NO_PURGE=1 跑第 4 步 ⇒ **rc=0**；不带 ⇒ rc=-1
```

**判据**：
```
① 任何「两处都能清理」的设计必须显式指定**一个权威来源**，
   另一处用开关关掉，并有 A/B 对照证明
② **「某函数会杀进程」≠「它在该场景下会被调用」**
   必须查出调用链与触发条件（acquire 有条件 / wait_chrome_free 无条件是关键区别）
③ 「串联时某步莫名 rc=-1 / 单独跑正常」→ 优先怀疑**清理互杀**
```

### 28.17 串联中断：先查「服务是否还活着」+「有没有恢复机制」（2026-11-08）

```
事故（S769，审核逐行读源码定位）：
  `wf16_regression.py` 的 `_ensure_server` **只在 main 开头被调用 1 次**
  ⇒ 服务器中途死 ⇒ 之后**没有任何代码再检查它**
  ⇒ 后续步骤全部 chrome-error ⇒ 表现为"神秘中断"

关键鉴别特征（三者同时出现即环境，不是回归）：
  · 失败项为空（无 `未通过: [...]`）
  · 探针输出**没有** `===== 模型` 标记
  · 服务器端口 = 0
```

**判据（三条）**：
```
① **任何"串联中断"类问题，第一个观测点必须是「被测服务是否还活着」**
   —— "服务死了"会伪装成"任意第 N 步失败"，看起来像 N 个独立问题
   （我花了 20 轮挖 ConnectionReset / Job Object / 内存，
     而每步记录服务器可达性会在第一轮就看到"服务器=0"）
② **「神秘的间歇失败」先查「失败后有没有恢复机制」，再查「谁杀死了它」**
   没有恢复机制时，任何一次偶发击杀都放大成"永久失败"
③ **失败必须三分归类**：
   · 有 `===== 模型` 标记 + 断言名 ⇒ 产品问题 ⇒ 必须修
   · 无标记 + chrome-error + 服务器=0 ⇒ 环境 ⇒ 记 rc=2（不判红）
   · 有真源行号 + 实测轨迹 + 已知根因 ⇒ KNOWN_UNIMPLEMENTED ⇒ 不判红
```

**修法**：每步前 re-check 服务；不可达则**孤儿方式拉起**（`start_server_once.py`）；
仍不可达 ⇒ 归 `rc=2`（env gap）。

### 28.18 逐帧曲线的三个判据必须分开：方向 / 速度 / 终点（2026-11-08）

```
我四轮判断全错的链条（S771→S779）：
  S771 看到"恒 12" ⇒ 贴 KNOWN_UNIMPLEMENTED（错：掩盖真实情况）
  S774 8 秒窗口  ⇒ "停在 3"  ⇒ 判"曲线部分生效"
  S775 20 秒窗口 ⇒ "停在 0.9" ⇒ 判"慢 5.4 倍"
  S777 **长窗口 + 干净起点** ⇒ 实测 **12 → 0（5.2 秒）** ⇒ **完全正常**
  S779 45 秒窗口 + 真实流程 ⇒ **12 → 0** ⇒ **9 条全绿**
```

**真因（两条，都不是产品缺陷）**：
```
① **窗口不足**：曲线声明 Duration=4.0s，但真实流程里前一条 clip（Duration 12.5s）
   未播完就切 ⇒ motionManager 的 **fadeIn 稀释**曲线 ⇒ 实际耗时远超 4 秒
   ⇒ 20 秒窗口不够（实测需 45 秒）
② **起点不干净**：从被稀释的中间值起算，速率自然偏慢
```

**三条判据**：
```
① **等待窗口 >= 理论值 × 5**，且必须打印「最后一次变化在窗口内的第几个采样点」
   —— 若它接近窗口末端 ⇒ 窗口不够 ⇒ **不能判红**
② **断言分三阶段，不要复合**：
   · 方向（是否单调朝目标动）  ← 先验这个，它证明"曲线在驱动"
   · 速度（速率是否合理）
   · 终点（是否到达）
③ **贴「已知缺口 / KNOWN_UNIMPLEMENTED」前，必须先试三种窗口/起点**
   —— 否则是用标签掩盖探针缺陷（我 S771 就是这么错的）
```

**同族**：多写入源（曲线 / change 通道 / pin）同时写一个参数时，
不能用「某源未实现」解释「值不对」——必须先证「其它源本应生效而没生效」。

### 28.19 CDP 求值的两个陷阱 + 三层等待判据（2026-11-09）

```
① **`ev()` 必须带 `awaitPromise: True`**
   否则 `return new Promise(...)` 被 `returnByValue` 序列化成 **`{}`**
   ⇒ 采样结果全丢 ⇒ 看起来像"采样 0 点/未观测到"
   （我 S796 因此误判成"曲线太快采不到中间值"）

② **报数值必须避开 `JSON.stringify` 的类型丢失**
   `JSON.stringify(Infinity) === null`、`JSON.stringify(undefined) === undefined`(缺键)
   ⇒ 我 S794 报 `_maxElapsedMS=null`，实测是 **Infinity**
   ⇒ 判据：报数值同时给 `typeof / String() / isFinite()`
```

**三层等待判据（缺一不可）**：
```
【层1】把"速度"变成显式断言，而不是隐含在固定 sleep 里
       `assert 到达时间 <= 真源Duration × 1.5`
【层2】轮询时记录耗时，把耗时纳入判据
       `while now-t0 < HARD_CAP(=真源×5): v=read(); if reached: break; sleep(2×帧间隔)`
       `assert elapsed <= 真源Duration × 1.5`
【层3】启动时量一次帧率并写进报告
       「本次帧率 X Hz ⇒ 采样间隔 Y ms ⇒ 覆盖 N 帧」
       若帧率太低导致无法测到（如 4 秒曲线在 3.5Hz 只有 14 帧）⇒ 标 **UNMEASURABLE** 而非 FAIL
```

**"单独跑绿、串联跑红" 的处置**：优先怀疑"固定等待不够"而非产品问题。
本项目已因此修过 5 处：`headClick` / `cancelStopsDrag` / 第9步 / 第13-14步 / 第12步。

### 28.20 三条「仪器可信度」判据 + 拆保护的铁律（2026-11-09）

**三条仪器可信度判据（缺一不可）**：
```
① **出口存在性**：探针不许调内部函数，必须走 `window.__l2*` 出口
② **「未观测到」≠「不存在」**：必须显式区分
   （我 4 次误判 S771/S783/S784/S796 全是这两者混同）
③ **读值必须三态 + why 枚举**：
   {ok:true, v:<值>}                        ← 读到了
   {ok:true, v:null, verified:true}         ← 确认不存在
   {ok:false, why:'EXCEPTION'|'TIMEOUT'|'WRONG_TYPE'|'PRECONDITION_MISSING'|'EMPTY_RESULT'}
   ⇒ **禁止返回裸 null / 裸 0**
   ⇒ `WRONG_TYPE` 必须打印实际类型（我 S796 就是 Promise 被序列化成 `{}`，若打印类型立刻定位）
```

**拆保护的铁律**：
```
拆掉一个保护（限速/钳制/上限）前，必须：
① 证明"该保护在本场景不必要"（不能只证明"通常不触发"）
② 换成**更宽的有限上限**，而不是无限
   （我把 PIXI 100ms 拆成 Infinity ⇒ 后台切回跳 600 秒，从"慢"变"跳"）
③ 验证"大输入是否有害"必须在**该输入会起作用的状态**下做
   （我在 idle 静止态喂大 delta ⇒ 参数没在动 ⇒ 空判据）
④ "数值不崩" ≠ "用户不觉察"（跳帧是视觉现象）
```

**同族**：`PIXI.Ticker.shared` 的 `minFPS=10 ⇒ _maxElapsedMS=100ms` 是 PIXI 出厂保护；
`minFPS=0` ⇒ `_maxElapsedMS = 1/0 = Infinity`（不是 16.67，TARGET_FPMS 卡的是 r 的上限）。
正确修法：Ticker 不限速 + **Live2D 自己钳 1000ms**（包装 `Live2DModel.update` 公开方法）。

### 28.21 事件通道类缺陷的四层排查顺序（`listener_data.change` 为例，2026-11-09）

```
症状：事件通道"看起来接了但从不生效"（计数恒 0 / 值不变）
⇒ 必须按这四层**逐层实测**，每层都能单独挡死

【层1｜执行点 API 误用】
  `execL(tgt, v, prio)` 而 `__l2ParamExecRef()` 返回**对象** {put,commit,...}
  ⇒ `TypeError: ... is not a function` ⇒ 被空 catch 吞 ⇒ 计数恒 0
  修：`execL.put(tgt, v, prio)` **并加 __l2ErrRec 留痕**
  ⚠️ 否则"修好了"与"仍静默失败"看起来一样

【层2｜键的空间不一致】（最隐蔽）
  `r.state_sets[hit]`：`hit` 是 **norm 后**名字（`touchidle8`），表键是**原始**（`touch_idle8`）
  ⇒ norm 键查原始表 ⇒ **永远 undefined** ⇒ 兜底静默失效
  修：**遍历键 + norm 比较**（凡用规范化名做索引，必须同时规范化两边）

【层3｜发送侧被无关条件包住】
  `_listenerApplyFor(1, ...)` 放在 `if(idleSet.has(g))` 内
  ⇒ 只有播待机组才发通道 1
  而真源 `ON_ACTION_PLAY = 1` 是「**每次 play 都发**」⇒ 42 行 type=1 全失效
  修：把通道 1 移到该判断**之外**；通道 3（CHANGE_IDLE）保留在内（真源只在待机变化时发）

【层4｜观测时机错】
  `listener_data.change` 是**事件驱动的一次性写入**
  ⇒ 只在「事件发生 → 被其它源覆盖之前」可见
  原评估器等"回落待机后"观测 ⇒ 值被 idle 曲线覆盖 ⇒ 观测到 0（假红）
  修：该类型改为**播放期间连续采样，取偏离基线最大的值**
  实测轨迹 `[2.999, 1.0, 1.0, ...]` ⇒ 取峰值 ⇒ PASS
    （这条轨迹恰好证明"写入 3 → 被 idle 覆盖成 1.0 → 最后 0"）
```

**配套判据**：**「匹配到了但没写」必须分两级查**
```
· 命中层 `hitsN` —— 名字是否匹配（norm 后比较）
· 写入层 `writesN` —— 目标参数名是否解析成功
⇒ `hitsN>0 && writesN==0` **一定指向"目标名解析失败"**，不是"没匹配"
```

**量化结果**：spec 真通过率 97.0% → **100.0%（33/33，FAIL 0）**，WF-16 无回归。

---

## §28.22 「值不对」类缺陷的定位顺序：先拦截写入，再谈时序（2026-11-09）

**触发**：某个参数"应该变成 X 却看到 Y/0/中间值"，且你已经开始怀疑"等得不够久""平滑没跑完""采样窗口不对"。

### 先做一个否定判断再动手

```
查 `window.__l2SmoothCfg`（或等价的产品平滑开关）。
若 `{on:false}` ⇒ 平滑层根本没启用 ⇒ **一切"平滑没跑完"的解释都不成立**，
   必须立刻放弃该假设，否则会去改评估器等待时长 ——
   既改坏判据，又把真 bug 永久掩盖（本项目真实踩过）。
```

### 正确的定位手段：拦截写入点，看「谁在写 / 写了什么 / 写了几次」

```js
// 包装产品唯一的写入口（本项目是 paramExec.put），记录实参
const pe = window.__l2ParamExecRef();
const _put = pe.put.bind(pe);
pe.put = function(pid, v, prio, blend, delayMs){
  log.push({t:+performance.now().toFixed(0), pid:String(pid), v:+v, prio});
  return _put(pid, v, prio, blend, delayMs);
};
```

一次拦截就能同时回答三个问题，且**直接判死候选假设**：

```
put 只被调用 1 次 + 值正确 + 最终值不对
  ⇒ 一次性写入被别的层覆盖（曲线 / 另一写者 / loadParameters 还原）

put 被调用 N 次且值全等于某个"原始配置值"
  ⇒ 另一个写者在**每帧重申**，压过了正确值
  ⇒ 去查"每帧从配置表重申"的那段（本项目是 `_truthStateFor` → pins）

put 被调用 N 次、值恒为 0 或 NaN 派生物
  ⇒ 计算链上游读错了（本项目：`getParameterValueByIndex(参数名)` 传名不传索引
     ⇒ 被转成 NaN ⇒ 读 0 ⇒ "相对写入"退化成"设为绝对值"）
  ⇒ 这类是**静默错值**：不抛错、日志干净，只有拦截实参才看得见
```

### 三个反面判据（本项目真实代价）

```
❌ 不要用"清空某个状态对象"来证明因果
   若写入发生在 `play()` 内部，清空后马上又被写回来 ⇒ A/B 两组结果相同
   ⇒ 该对照**没有区分力**，不能当证据（本项目 B 组就是这么失效的）

❌ 不要把"注释里写着等价"当成等价
   本项目导出脚本注释写"mode 1 和 2 在 setTargetValue 下等价"，实际真源是
   `parameterTargetValue + val`（相对）与 `val`（绝对）两个不同分支
   ⇒ 全库 33% 的条目语义错误。写这种注释前跑 3 行验证，成本极低

❌ 不要只看"抽样几个模型通过"就宣布整链闭环
   ⇒ 抽样外推是本项目反复栽的坑（至少 4 次）
```

### 结构性判据：同一参数被两个语义相反的写者管

```
本项目形态：`_listenerApplyFor`（事件那一刻，算对的绝对值）
          vs `_truthStateFor`（每帧，配置表原始增量）
⇒ 正确值活一帧，错误值活到最后（实测 put 213 次，正确值仅 1 次）

分工修法（通用）：
  绝对值语义（幂等）⇒ 允许每帧重申
  相对量语义        ⇒ **必须** 在事件那一刻解算成绝对值后存进持久层，
                      持久层只重申绝对值
  ⚠️ 不能"让每帧那边也解算相对量" —— 每帧「当前目标 + delta」= 冲量累加，比原来更错
```

### 验收必须四件齐（缺一不可）

```
A 目标行为     修好的那几条真的变对（本项目 4/4，且 put 实参全为正确值）
B 回归对照     同族但不同语义的条目不能被改坏（本项目 mode=2 绝对类）
C 阴性对照     不触发时该参数停在基线 ⇒ 证明不是"无脑写死"
D 结构不变式   key 集必须一一对应（本项目 state_sets ↔ state_modes 59/59，
                且条目分布 {1:83, 2:85}）
```

---

## §28.23 「取峰值」类判据在有动画曲线时必然假红/假绿（2026-11-09）

**症状**：某个 state 类规格，期望值 X，观测到 Y≠X，判 FAIL。你怀疑 pins 残留 / 采样太早 / 平滑没跑完。

### 30 秒判死法（零浏览器成本）

⚠️ **本项目跑在 Windows PowerShell，不支持 `<<EOF` heredoc** —— 用单行 `py -3 -c`
（先前版本写的是 bash heredoc，照抄会 ParserError，然后这条判据就没人用了）：

```powershell
py -3 -c "import json;d=json.load(open('Output/Live2D/MODEL/motion/TRIG.motion3.json',encoding='utf-8'));[print(c['Id'],c['Segments'][:12]) for c in d['Curves'] if c.get('Target')=='Parameter']"
```

Python 等价（需要跨项目复用时）：
```python
import json
d = json.load(open(f'Output/Live2D/{model}/motion/{trigger}.motion3.json'))
for c in d['Curves']:
    if c.get('Target') != 'Parameter':
        continue
    cid = c.get('Id')
    # ⚠️ `Id` 有**两种形态**：纯字符串 / {string: 'ParamX'}
    #    碧蓝这批数据全库抽查 400 个文件：**100% 纯字符串，0 例 dict** ⇒ 此兜底为跨项目兼容
    cid = cid.get('string') if isinstance(cid, dict) else cid
    if cid == param:
        print(cid, c['Segments'][:12])   # 看首值 / 末值 / 值域
```
```
观测值 == 曲线 t=0 首值   ⇒ 采到曲线初值，与 pin 无关
观测值 ∈ 曲线值域         ⇒ 曲线可解释，与 pin 无关
该组根本没有这条曲线      ⇒ 才轮到 pin / 曲线让路
```

**本项目实测**：7 条 FAIL **7/7** 全部能被触发组自己的曲线解释（5 条精确等于曲线首值）。
因此「清 pins」的 A/B 对照 80 条跑完**零迁移** —— 归因从一开始就是错的。

### 三条一般化判据
```
① 一个断言若其「期望值」落在被测驱动源（曲线）的值域内，它就**没有区分力**
② 「取峰值 / 取极值」类判据天然会被任何有变化的曲线满足
   ⇒ 只配用于「该组曲线不驱动该参数」或「曲线是 const」的参数
③ PASS 侧同样要查：本项目 35 条 PASS 里 6 条的期望值落在曲线值域内（假绿）
   ⇒ 只看通过率会漏掉一半问题
```

### 正确做法：按曲线性质三分流（数据都在离线表里）
```
nature == 'anim'      ⇒ NO_DISCRIMINATION（结构上不可判，单列，不进 PASS/FAIL）
nature == 'const'     ⇒ 判据有效（曲线是定值，pin 赢）
曲线不含该参数         ⇒ 判据最有效（观测只能来自 pin）
表里查不到             ⇒ **ERROR**（仪器问题），**不要**与 anim 混成一档
                         否则等于用可修的数据缺陷冒充"结构性不可判" ⇒ 新的分母造假
```
数据源：`Output/gallery_v2/motion_curve_sets.json`（`{模型:{组:[参数]}}`）+
`Output/gallery_v2/curve_nature.json`（`{models:{模型:{组:{参数:'anim'|'const'}}}}`，注意 `models` 包裹层）。

---

## §28.24 `rc` 非零且判据里出现「没看到 / 读不到 / 值不对」⇒ 先查观测方式，不是查产品（2026-11-09）

本项目一轮内 **5 次 `rc` 非零，5 次全是判据问题、0 次产品问题**：

```
现象                                     真因
三口径探针结论说"采样更早"                T1 等了 4s，而曲线 2.25s 早已播完（改了自己的会话状态）
清 pins 后 80 条判决零迁移                用已被否证的手段当修法
selftest 报 currentGroup='idle2'          瞬时轮询抓 1.5s 窗口，而 fallback_idle=2（**正确回落**）
阴性对照没判红                            取样挑到了 nature='anim' 的条目（尺子本身没刻度）
```

### 三条硬判据
```
① 短窗口事件一律用「页面内变化日志」，不读瞬时值
   动作时长 < 2s 的全部适用（本项目 action_trigger 218 条里 43 条 = 19.7%，
   最短 0.68s ⇒ 轮询 0.08s + CDP 往返只够采 3~5 点，大概率一个都撞不上）
```
```js
// play/fire 之前 arm
window.__l2GL=[]; const t0=performance.now();
window.__l2GLTimer=setInterval(()=>{
  try{
    const s=window.__l2StateData&&window.__l2StateData();
    const g=String((s&&s.actionName)||'');
    const L=window.__l2GL;
    if(!L.length || L[L.length-1].g!==g) L.push({g:g,t:Math.round(performance.now()-t0)});
  }catch(e){}
},16);
// 判据：日志里出现过目标组（帧率再低也不漏）
```
```
② 阴性对照的取样条件里必须含「该条判据有效」
   否则是用一把已知没刻度的尺子去校准尺子 ⇒ 必然报"裁判没有区分力"
   但**不要**因此放宽「阴性对照没判红 ⇒ 通过率作废」这条闸门，那是裁判自证的根
③ 「装好了没接线」比"写错了"更危险
   本项目实证：一个带完整注释、返回四态、看着很像用上了的判据函数，
   全文只有 `def` 那一行、**零调用点**，而文档已按它写了结论。
   ⇒ 落地检查必须 grep 调用次数，不是 grep 定义是否存在
```

### 一处改动治三处
`selftest` + `run_action` + 400 条的可复现性，都是同一个病：**用瞬时轮询抓短窗口事件**。
换成 recorder 一次解决，且顺带满足「'未观测到' ≠ '不存在'」。

---

## §28.25 表情层：**它不是 Live2D 参数，是 2D 贴图**（2026-11-12，version 1.10.52）

### 为什么单开一节
直觉设计是「表情面板 = 一组参数滑杆」。这个直觉是**错的**，按它做会得到一堆切了没反应的滑杆。

### 真源决定了实现形态（`view/helper/shipexpressionhelper.lua`）
```lua
:117  setImageSprite(..., GetSpriteFromAtlas("paintingface/" .. name, idx))
```
`GetSpriteFromATLAS` 取的是**图集里的 sprite**，不是写 core 参数
⇒ 页面上必须做成 **overlay 贴图**（绝对定位 `<img>` 覆盖在模型容器上）
⇒ **判据也必须落在「图片真的解码了」**（`naturalWidth > 0`），
  而不是「函数返回 true」——后者是状态标签，恒绿。

### `idx` 的语义（两处空白值，含义不同）
```lua
:101  idx 为空 **且** DefaultFaceless(name) ⇒ 用该皮肤的 default
:105  idx 仍为空 ⇒ setActive(false)          -- 隐藏
```
⇒ 实现里「空索引」不是异常，是**隐藏指令**，别当错误处理。

### 命名空间三层错位（实测踩到，清单恒空）
```
`curSkin.key`       = `dunkeerke_2`                （页面 skin key）
`expression` 表键   = `dunkeerke` / `dunkeerke_3`  ← **不是同一命名空间**
`paintingface` 文件 = `dunkeerke_1.png` / `dunkeerke_2.png` / `dunkeerke_3_1.png`

直接拿 key 查 ⇒ 清单恒空（实测 list=[]，看着像"这个皮肤没表情"）
```
**修法：三级回退（候选依次试，命中即停）**
```
① painting（真源字段，最权威）
② key
③ 去掉尾部 `_<数字>` 的前缀（dunkeerke_2 → dunkeerke）
图片文件名同样按候选试：`onerror` 里换下一个候选，全试完才移除元素
```

### 静态资源路径：注意页面所在的子目录
```
服务器根是 `Output/`，而页面在 `/gallery_v2/` 下
⇒ 相对路径 `paintingface/...` 会解析成 `/gallery_v2/paintingface/...` ⇒ **404**
⇒ 必须用绝对路径 `/Paintingface/...`（实测 HTTP 200）
```
判据：`GetSpriteFromAtlas` 的取法在网页里对应「绝对路径 + 候选回退」，
不是「相对路径直接拿」——页面挂载深度和资源根不一致时必然踩。

### 数据规模参考（碧蓝航线实测）
```
表情表：2094 条目（键 = painting 名）
贴图  ：13910 个 PNG / 1.5 GB，命名 `<painting>_<索引>.png`
命名验证：42312 命中 / 121 未命中 = **99.7%**（后者多为下架皮肤，正常）
```

### 附带一条判据方向性的教训
```
第一版探针把"阳性"写成 `ok = (返回值 == 'NO_IMG')` —— 方向反了，
「全无图」也会显示 ✅ ⇒ **判据恒绿**。
⇒ 任何判据写完先对**已知阳性样本**跑一遍确认它给 PASS，
  再对**已知阴性样本**跑一遍确认它给 FAIL。缺任一条 = 无区分力。
```

### §28.25.1 PartOpacity 通路落地与三个坑（2026-11-12，version 1.10.53）

**结论**：85774 条 PartOpacity 曲线（127/264 模型）的通路可以打通，
vendor 开关 `PIXI.live2d.CubismConfig.setOpacityFromMotion=true` 一行即生效
（实测 PartPoseStand=0/PartPoseDefault=1 互斥立即正确）。
但**开启前必须想清楚语义**（见 ③）。

**坑① createMotion 作用域没有 core**
```
在 `mm.createMotion=(json,group,def)=>{...}` 里收集 PartOpacity 的 partIndex 时，
`core` 不在该作用域 ⇒ ReferenceError 被 catch 吞 ⇒ 永远收集不到（静默）。
⇒ 收集点只存 **Id 字符串**；消费时（core 可及处）再 `getPartIndex` 转换。
```

**坑② 复位器会对抗曲线写入**
```
vendor 写 part opacity（doUpdateParameters）在 beforeModelUpdate **之前**；
若在 beforeModelUpdate 里挂"复位到 1.0"的逻辑 ⇒ 把曲线刚写的值抹掉（实测 po 恒 1）。
且"当前 motion 的 part 集合"只在 createMotion 时更新 ⇒ 动作复用缓存时不刷新 ⇒ 判据失真。
⇒ 复位与曲线写入**不能绑同一个开关**；复位是否该做取决于游戏语义
（Cubism part opacity = 保持上次值 ⇒ "保持"通常与游戏一致 ⇒ 复位默认关）。
```

**坑③ 注释里的 Markdown 强调 = 注入代码（必炸）**
```
在 /* */ 注释里写 `Stand=**0**/Default=**1**`
⇒ `**0**/` 的 `*/` 是注释终止符 ⇒ 注释提前结束 ⇒ 剩余文本变代码
⇒ `Unexpected token '**'` ⇒ **主脚本整块死亡**。
症状极难排查：页面出口全空 / PIXI 不可及 / readyState 卡 interactive——长度核对完全发现不了。
⇒ 两道防线：
  a. 注释内禁用 `**`（用【】强调）；
  b. **落盘后必跑逐块编译自检**：`scripts/diag/check_html_js_syntax.py`
     （逐内联 <script> 用 `new Function(code)` 编译，精确报块号+错误）。
     这是语法唯一终判——长度核对（S1083 证伪）与括号计数（本坑证伪）都不可靠。
```



## §29. 互动机制全覆盖：总账必须由 probe 实测驱动（2026-11-13）

**适用**：要回答「互动还会有其它吗」「哪些字段/形态没接」，或需要一份覆盖矩阵，
且要证明「已覆盖」不是靠字段名/注释猜的时候。

### 三段流程
1. **逐字段扫全库形态**：对每个字段统计值类型分布、对象键集、数组元素形态；
   同字段 ≥2 种值类型 / 对象 ≥2 种键集 ⇒ 标可疑。
   （本项目实测：51 字段 / 12 多形态 / `at` 子结构 32 种键集。）
2. **总账由 probe 实测驱动**：每个机制点注册 `probes`（源码正则，必须落在
   「真的读了该字段」的实现形态，如 `out[_tp]=ss[k]`、`_clickCdUntil`），
   `must_absent` 反向判缺口，`no_gap` 标「无宿主/无需实现」。
   **行数与状态都不写字面量**——手写队列会随代码漂移，而总账正是用来发现漂移的。
   本项目初版手写 `G1 265 行` 被数据侧逐行实测纠正为 54 行（真缺口仅 2 行）；
   `parts_data/relation.delayed/offset_circle` 被误列「未核实」但源码确有消费点。
3. **每项验证读载荷**：阳性 + 阴性 + 消融三对照，判据读返回值/参数值/播放组，
   不读「函数存在 / 字段有值」这类状态标签。

### 三个必记的坑
- **分次往同一函数插代码块会累积括号错位**（`Unexpected token 'catch'`）。
  增量修补越修越乱 ⇒ 按 HEAD 原文整段重建入口，再跑逐块编译自检。
- **语法自检器本身会假绿**：从 URL 取页面时服务没起 ⇒ `rows=[]` ⇒ `bad=[]` ⇒ 报「全部通过」。
  必须补闸门：读到的内联块数 < 期望值（本项目 5）即判 FAIL(rc=2)，且改前端前先 ensure server + deploy。
- **消融遇到 getter 会假绿**：`__MOC3_PARAMS` 是 `Object.defineProperty` 定义的 getter，
  直接 `window.__MOC3_PARAMS={}` 是无效赋值 ⇒ 「清表后回退仍生效」会被误读成硬放行。
  必须 `Object.defineProperty` 临时覆写成 `{}`，跑完恢复原 `get`。

### 回归时的并发假红
全量回归（六件套）在 Chrome 配额紧张时，`hit_verify` / type=1 / type=3 三步会假红：
日志特征 = 无汇总行 / `hitOK:0` 全 0 / `step:"playing"`（上一动作未播完）。
**不要据此改产品代码**：先脱离宿主隔离重跑该单脚本（本项目 20/21 步隔离重跑 8/8 + 5/5 全绿）。

### 极小面机制（1-2 行）
若真源消费语义无确凿摘录：只验「数据链可达」（导出器是否保留 action_trigger 全量、
页面出口是否透传 `at`），**不臆造消费实现**，在总账如实标注「消费层语义待真源摘录」。
本项目 `at.reset/const_fit/delta` 共 4 行按此处置。

**追加（2026-11-13 第二轮）：真源在项目外 + 出口顺序**
- 极小面机制（1-2 行）若「项目内文档查不到语义」，先找**真源反编译 Lua 全文**，
  它常在外部目录（本项目 `D:\AzurLaneLuaScripts\CN\view\ship\live2ddrag.lua`），
  来源写在 `docs/LUA_MECHANISMS_2026-11-04.md` 第 3 行。type=5/8 都是
  `updateTrigger` 每帧分支 ⇒ 挂 `stateApply` 的 `paramExec.commit` 之前，不是点击时一次性。
- 真源全文 `actionTrigger.reset` 零消费点 ⇒ 该字段是**死配置**，判 `no_gap`，接了也无行为。
- **出口检查顺序**：`renderLive2D` 内部定义的诊断出口，页面刚加载时 undefined；
  验证脚本必须在**打开模型之后**再查 `typeof`，否则假红。
- **消融用产品总开关**：`__l2Rows()` 返回副本、`KEY2ROWS_CACHE` 是闭包变量，
  探针改不到原数据；让产品自带 `__l2G5cDisable`，判据读「关掉后真的不再 put」。
  总开关的 `disabled` 要写进 dbg 对象本身，别另设一个出口（会被无条件出口覆盖）。

**涉及**：`scan_l2d_field_shapes.py` / `render_l2d_ledger.py` / `verify_g1_zone_state.py` /
`verify_g5c_constfit_delta.py` /
`verify_click_cd_target_focus.py` / `check_html_js_syntax.py`；项目档 WF-65、§574。


## §28 IL2CPP 接口语义查询：把「猜语义」变成「查语义」

### 问题形态
Lua 反编译产物里 `<obj>:Xxx()` **只有签名、实现不可见**（实现在 C#/IL2CPP 侧）。
按直觉猜语义 ⇒ 错误实现会**静默生效**（无报错、探针全绿），只在用户目视时暴露。

真实案例：`GetTouchPart()` 被实现成「三个部位 drawable 是否可见就返回下标」，
而真源是 **498 字节 / 16 次调用 / 13 次 `cmp`** 的遍历判定
⇒ 画布任意位置恒返回 1 ⇒ 空白分支恒被拦 ⇒ 「点空白播 main_*」失效数月。

### 判据：先查「有没有驱动源」，再谈实现
按这个顺序，**任何一步命中就停**：
```
① ship_l2d.json 配置里有没有对应字段
② Lua 全文有没有引用它（注意：真源可能跨 4 个目录）
③ IL2CPP metadata 字符串池（全部程序集名字）有没有
④ libil2cpp.so 全文（字节级）有没有
```
**③④ 都没有 ⇒ 不是"漏实现"，是"无可驱动源"**，不该写代码。
实例：`Param75`/`ParamBox`/`ParamBox2` 在 116 MB binary + 2.27 MB 字符串池里均不存在
⇒ 分屏线不是缺陷（只存在于 moc3，属 Cubism 运行时自管理族）。

### 有驱动源 ⇒ 查「形态」，形态能否掉大部分错误假设
```
il2cpp_api.py probe <类型> <方法>
```
判据表（实测标定）：
| 形态 | 典型尺寸 | call | 含义 |
|---|---|---|---|
| 纯访问器 | **19-85 B** | **0-2** | 只写字段，无逻辑 |
| 有逻辑（中） | 100-250 B | 4-9 | 单次判定/转发 |
| 遍历判定 | **430-800 B** | **15-29** | 数组遍历 + 多次比较 |

「看可见性」只可能是纯访问器形态（<100 B / ≤2 call）；
**看到 498 B / 16 call 就该立刻否掉「简单 getter」这个假设**。

### 坑
- **静态特征必须按指令精确统计，不能用字节模式粗判**
  （`\xf3\x0f` 判「含 comiss」是假阳性；实际 `comiss` = 0 次，只有 1 次 `movss`）
- 方法边界由「元数据顺序 + 相邻差值」推 ⇒ `bytes` 是**上限**；
  结论只能依赖**量级与 call 数**，不能依赖精确边界
- **先确认名字在哪一侧**：`Live2DPainting`/`Live2DExtend`/`Live2dConst`/`AssistantInfo`
  是**纯 Lua 类**，不在 C# 程序集里 ⇒ 那些要读 Lua，不用反汇编
- 搜文件范围没列全就下结论 = 没搜。本项目 IL2CPP 产物在 `files/il2cpp/`，
  一度只搜 `inputs/` 就断言「本机没有」⇒ 错了一整轮

### 涉及
`scripts/diag/il2cpp_api.py`（type/disasm/probe/find/buildmap/selftest）/
`scripts/diag/b2_api_semantics.py` / `scripts/diag/parse_il2cpp_meta.py`；
项目档 `docs/WORKFLOW_il2cpp_api_20261114.md`、`docs/TROUBLESHOOTING.md` §578。

### §28-补 「帧后写入」的时机判据（2026-11-14，分屏线 `TouchDrag28` 拖不动）

**症状**：某参数拖动后立即复原到 `defaultValue`，但计算、写入都正常（写后立刻读是新值）。

**根因**：`core.update()` 内部跑 `loadParameters()`，用 `_savedParameters` 覆盖参数。
写入若在 `beforeModelUpdate` 阶段（早于 `model.update`）⇒ 下一帧就被抹掉。

**时机实测（同一参数写 -20 后读）**
| 写入时机 | 结果 |
|---|---|
| 直接写 core（拖动路径原位置）| 0.05s 后复原 |
| 改 `_savedParameters` 再写 | 同样复原 |
| 包 `im.update`，在返回值处写 | 仍复原 |
| `requestAnimationFrame` 递归 flush | 仍复原（与 pixi ticker 同队列且**顺序在前**）|
| **`setTimeout(0)` + 每帧重申** | **保持** ✅ |

**三条判据**
1. 不能用 `afterModelUpdate` 事件 —— 本版 pixi-live2d-display(0.4.0) **该事件 0 次触发**
   （`beforeModelUpdate`/`beforeMotionUpdate`/`afterMotionUpdate` 各 90 次/1.5s，
   `afterModelUpdate` 0 次；`im.on()` 对任意名字静默接受，**注册成功 ≠ 会触发**）
2. flush **不能 delete 队列** —— `core.update()` 每帧复原，写一次不够，必须每帧重申
3. flush 里取 coreModel **必须走 `__l2ModelRef()`** —— 闭包捕获的 `im.coreModel`
   在换模型/重渲染后指向旧对象（写进旧 core，当前渲染读不到）

**为什么只有部分拖动区表现出症状**
参数在动作曲线里有真实关键帧的（如 `touch_drag1`），曲线每帧写值会盖住复原；
无有效曲线的（如 `touch_drag28` 的 `Segments:[0,0,0,10.667,0]`，首帧权重 0）
完全依赖外部写入 ⇒ 一复原就回默认值。

---

### §28-补二 「门存在」≠「门生效」—— 三条判据（2026-11-14 全量体检）

**症状**：加了一道守卫（如 `ignore_action` 门），代码在、调用在、`grep` 得到，
但行为完全没变。

**真实案例**：点击路径的 `ignore_action` 门第一版用 `dragForAll()` 取行：
```js
const rows = dragForAll(sk.key, name);   // 只索引 kind==='drag' && param
if(rows && rows.length){ ...拦... }
```
`dragForAll` 存在且正常返回，但带 `ignore_action` 的区大量落在 `kind='action'`
（实测 `TouchDrag20` 是 `global`+`action` 两行，**没有 drag 行**）
⇒ `rows` 恒空 ⇒ 门永不触发。

**三条判据（缺一不可）**
```
① 取数层：门读的数据源必须覆盖目标数据的全部形态
   （按 kind 建索引的函数会漏掉别的 kind —— 用 __l2Rows() 按名字筛最稳）
② 计数层：门必须先做可观测计数（window.__l2ClickBlockedByIgnore++），
   判据读"计数是否增加"，不读"代码里有没有这个字符串"
③ 阴性层：同条件下"不该被拦"的样本必须不被拦
   （只测"该拦的被拦"，无法排除"全都拦了"或"全都没拦"）
```

**同族陷阱（本轮另两个）**
```
__L2_HIT      → 指向旧闭包的空 hitAreas（真实路径用 __l2LocalHitAll）；
                排查时先用已知阳性点验证出口本身给出的是不是对的
真源有代码    ≠ 真源有数据
                GetL2dCvCalibrate 有实现有 7 处调用，但配置表 2887 行**全空**
                GetL2dSoundEffect 仅 3/2887 行有值
                ⇒ 判"该不该实现"必须先查数据分布
```

---

### §28-补三 「帧后写入」的正解：`afterMotionUpdate`，不是 `setTimeout`（2026-11-14 第三轮）

**上一版我做错了**：为了绕过"参数写了被复原"，加了 `setTimeout(0)` + 每帧重申的队列。
它能工作但是**补丁**：每帧全量重写、依赖浏览器调度顺序、队列永不清理。

**正确落点由 vendor 帧序决定**（`pixi-live2d-display-cubism4.min.js:5433-5453`）：
```
emit(afterMotionUpdate)     ← L5441  ★ 写这里
coreModel.saveParameters()  ← L5442  存快照（紧跟其后）
...expression/eyeBlink/focus/physics/pose...
emit(beforeModelUpdate)     ← L5451
coreModel.update()          ← L5452
coreModel.loadParameters()  ← L5453  恢复快照
```
⇒ 在 `afterMotionUpdate` 写 ⇒ 立刻进快照 ⇒ 恢复出来的就是我们的值 ⇒ **零补丁**。

**真源同构**：`live2ddrag.lua:576` 的 `parameterTargetValue` 是常驻字段，
`:820-830` 每帧朝它收敛；本页 `paramExec.cells` 就是那张表。

**三层缺陷链（逐层排除才找到）**
```
① 落点错：写在 commit 之后 ⇒ 被下一帧 loadParameters 复原
② 优先级被拒：改 paramExec.put(pid,v,P_REL=26) 仍无效
   —— cells 里该参数恒 prio:30（P_STATE）
   `put` 裁决 `if(!cur || prio>=cur.prio)`（:10528）⇒ 26<30 **静默拒绝**
③ 时序竞态：改 prio=31 后 putOk 增长、无异常，commit 采样仍 prio:30
   —— onMove 之后、commit 之前还有后写者
⇒ 解法：onMove 里照常 put(31) + 把值挂 `dragDown.curV`；
        stateApply 里**紧贴 commit 之前**用 999 最后压一次（只压当前拖动的那一个参数）
```

**判据坑**：有 `revert_idle_index` 的参数，**松手后会被钉回 start_value**
⇒ 判据必须读「拖动过程中」的值，读松手后永远看不到变化。

---

### §28-补九「写进去」≠「保得住」：一只鞋病例的完整因果（2026-11-20 整理）

**为什么单独记这个病例**：§28-补三讲了正解，但它是「怎么修」；
这里记「怎么快速判定你正在踩同一个坑」——因为这个坑很容易被误诊成别的东西。

**症状**
```
点「穿鞋」热区 ⇒ 只有一只鞋显示，另一只没跟上
切到待机变体（idle2/idle3/idle9）后更明显——因为那些组里有恒 0 定值曲线
```

**判定你在踩这个坑的两条硬指标**
```
① 参数读回值对、但视觉不对
   ⇒ 写入本身没问题，问题在写入**时机**
② 每帧硬写能看到一瞬，下一帧就回去
   ⇒ 诊断确定：被 loadParameters() 复原了
```

**为什么只有一只鞋**（容易被引向「素材缺失」的错方向）
```
模型里两只鞋都存在，但只有一只的可见性受 ShoseOff 参数控制，
另一只（ArtMesh843）的**顶点位置**被拉动。
⇒ 只看可见性永远只看到一只动，容易得出「素材只有一只鞋」的错结论
```

**判据必须落在顶点上，不能落在参数值上**
```
✗ 错：读 ShoseOff == 1 就算通过   —— 它确实等于 1，但下一帧就被抹
✓ 对：读 ArtMesh843 的顶点位移（dx=0.585 dy=0.881）
      阴性对照：不点时位移必须为 0.0
```

**这一类坑的通用形状**（与 G-31 黑幕同型）
```
一只鞋  ： loadParameters() 复原了「写太晚」的值
G-31 黑幕： 动作曲线覆盖了「只写一次」的初始值
⇒ 都不是「值算错了」，而是「写入时机 / 优先级被压过」
⇒ 遇到「设了没效」先问：这个值在帧序上位于什么时刻？谁在它之后写？
```

**当时的误判代价**（记录在案，提醒不要重走）
```
§311 明写：一天内在「一只鞋」上误判 4 次
   Param352 构图 / 曲线覆写 / ArtMesh838 在腰部 / 判成资产层缺陷
最后发现只是「落点错了」——一行改完
⇒ 教训：「设了不生效」时，先画帧序图，不要去猜模型数据
```

**同时要知道的一个连带坑**
```
saveParameters 钩子里把值设成「默认值」再保存 ≠ 「保住玩家的值」
玩家点的目标恰恰就是 1，设成默认 0 等于把存档覆盖成 0
⇒ 跳过集里的参数应让 orig() 看到**存档当前值**，不是默认值
```

---
### §28-补四 `ignore_action` 的真源语义：只管「不许起拖」，不管「不许改值」（2026-11-14 第四层）

**症状**：某可拖参数每帧被钉回 `start_value`，拖动怎么写都被覆盖，
而代码里明明"把优先级提到最高"也没用。

**真源铁证**：`ignoreAction` 全库**只有 2 处**
```lua
live2ddrag.lua:48   slot0.ignoreAction = slot1.ignore_action == 1
live2ddrag.lua:236  if slot0.ignoreAction and slot0.l2dIsPlaying then return end
                    ↑ 只拦「动作播放中不许起拖」
```
⇒ 它与「该参数能否被拖动改写」是**正交**的两件事。

**真实 bug**：初始化 Override 段按 `ignore_action` 二选一分类：
```js
if(ignore_action) → 每帧重申初值（P_STATE=30）   ← 把拖动一起压死了
else             → 只写一次
```
`ignore_action:1` **且** `kind:'drag'`（如 `TouchDrag28`）落在左边 ⇒ 拖动永远无效。

**正解：两类都重申，但分优先级**
```js
const _isDraggable = (kind==='drag'||kind==='circle'||有 offset_x/offset_y);
_initOvHold.set(pid, {v:sv, prio: _isDraggable ? P_BASE(10) : P_STATE(30)});
```
- **必须重申**：本页 `paramExec` 写 core 参数，动作曲线每帧覆盖；
  真源 `live2d.lua:506` 的 `AddParameterValue` 写的是 `liveCom` **组件级参数**，
  那条通道不受 motion 曲线管辖 —— 这是网页与真源的**结构性差异**，只能靠重申补偿。
- **可拖行用低优先级**：高于曲线、低于拖动/装扮 ⇒ 玩家操作永远是赢家。

**顺便得到一个结论：`commit` 前的覆盖层不是补丁**
消融实验（关掉它）：拖动**完全失效**（`-30` 纹丝不动）。
原因：`onMove` 的 `put` 在本帧 `commit` **之后**，下帧才生效，而下帧又被新写入覆盖。
⇒ 「本帧拖动值在 commit 前最后一刻写一次」是**事件回调与渲染帧固有错位**的结构性必需，
不是绕过 bug 的临时手段。

---

### §28-补五 判「参数要不要每帧重申」：真源有**两条**置 flag 的路径，必须取并集

**踩坑史**：这个问题我判错了三轮。
| 轮次 | 判据 | 结果 |
|---|---|---|
| 原代码 | `ignore_action ⇒ 每帧重申` | ❌ 臆造，压死拖动 |
| 第2轮 | `ignore_action` + 可拖性分两类都重申 | ❌ 仍然臆造 |
| **定稿** | **`type ∈ 集合` ∪ `有 offset_x/offset_y`** | ✅ 真源双路径 |

**真源两条路径（`live2ddrag.lua`）**
```
路径A :631-665  updateParameterUpdateFlag
        type ∈ {2,5,7,8,10,13,14,15} ⇒ _parameterUpdateFlag = true
        else（含 type=nil）          ⇒ false

路径B :688-712  updateDrag          ← **容易漏掉这条**
        :689  if not offsetX and not offsetY then return end
        :711  _parameterUpdateFlag = true        ← 无条件置 true
```
**执行顺序（`stepParameter` :608-622）**：
```
:612 updateParameterUpdateFlag()  ← A 先
:614 updateDrag()                 ← B 后 ⇒ 它的 true 覆盖 A
:617 updateParameterValue()       ← 消费 flag
```
⇒ **只要有 `offset_x`/`offset_y`，flag 恒 true ⇒ 每帧重申**。

**判据**
```js
const _needRepeat = [2,5,7,8,10,13,14,15].includes(Number(r.type))
                 || (typeof r.offset_x==='number' && r.offset_x!==0)
                 || (typeof r.offset_y==='number' && r.offset_y!==0);
```

**错判的代价（可观测）**：`type=nil` 但 `offset_x` 非 0 的行若不重申，
`start_value` 被动作曲线抹成 moc3 默认值 ⇒ **几何位置改变** ⇒ 连可点坐标都算不出来
（实测 `touch_drag28` 从 -30 变 0 后，原来能命中的坐标全部失效）。

**教训**：查"某字段是否影响行为"时，**必须搜该字段的全部消费点**，
不能只看到一个函数就下结论。`ignoreAction` 全库只有 2 处消费（`:48`/`:236`），
而真正决定 flag 的是 `updateDrag` 的**无条件赋值**——两者完全无关。

---

### §28-补六 参数写入必须**单一来源**：不要用优先级数字对抗（2026-11-14 第七轮）

**症状**：某参数有多个写入源（初始值重申 / 拖动 / 联动 / 装扮），
表现为"拖动无效"或"设了又弹回"，调优先级数字能暂时压住，但换个场景又坏。

**反模式（我走过两轮）**
```js
_initOvHold.forEach(... paramExec.put(pid, startValue, P_STATE=30));  // 源A
onMove: paramExec.put(pid, vOut, 31);                                  // 源B
// → 谁赢取决于数字，改到 999 "能用了"——但那是对抗，不是修复
```

**真源只有一个字段**
```lua
-- live2ddrag.lua:92
parameterTargetValue = startValue          -- 构造
-- :695-708 updateDrag（拖动中）
setTargetValue(fixParameterTargetValue(...))
-- :820-830 updateParameterValue（每帧，唯一写 core 的点）
if _parameterUpdateFlag and parameterValue ~= parameterTargetValue then
    setParameterValue(parameterTargetValue)
```
⇒ **拖动只是「改目标值」，写 core 永远只有一处。**

**正解：合并成一个消费点**
```js
// 事件侧只写目标值表（= parameterTargetValue）
window.__l2DragTarget[param] = vOut;

// ticker 侧唯一消费（原来"每帧重申初始值"的那段）
const dv  = __l2DragTarget[param];
const use = (typeof dv === 'number' && isFinite(dv));
paramExec.put(param, use ? dv : startValue, use ? P_REL : P_STATE);

// 松手：清掉目标值，自动回落 start_value
delete __l2DragTarget[param];
```

**判据**
- 全页对同一参数**只有一个** `paramExec.put` 消费点
- 优先级只表达"玩家 vs 系统"语义档位，**不承担"谁赢"的裁决**
- 删掉事件回调里的 `put`（它在本帧 `commit` 之后，本来就是冗余的第二写点）

**同族坑**：`http.server` 传大文件（38MB）时客户端断连会**让整个进程退出**
⇒ 后续所有探针报 `chrome-error`。用能捕获 `ConnectionResetError` 的服务器，
否则你会去查一个根本不存在的前端 bug。

---

### §28-补七 大文件手改的强制验证：`node --check` 逐块 + 先确认服务器活着

**症状一：手改大 HTML 里的 JS，项目语法脚本说通过，但页面白屏**
```
__l2ModelRef is not a function、#l2wrap 为 null
```
本轮踩到两次，形态不同：
```
① 删 `try{` 时把它一起吃掉了 → Unexpected token 'catch'
② 删注释行时留下孤立的 `*/`  → 后续整段代码被当成注释吞掉（不报语法错，但代码消失）
```
第 ② 种**语法合法**，只有运行才暴露 ⇒ **必须跑页面，不能只看语法**。

**症状二：`check_html_js_syntax.py` 报「读取失败」**
那不是语法问题，是**服务器挂了**（`http.server` 传大文件时客户端断连会让进程整体退出）。
本轮曾把「读取失败」误当「通过」，提交了带错的版本。

**强制流程**
```
① 先用 node --check 逐块验（比项目脚本更可靠）：
   python 导出每个 <script> 内联块 → node --check 逐个
② 再确认服务器活着：Invoke-WebRequest 拿 HTTP 200
   （挂了就起 scripts/diag/serve_robust.py，它捕获 ConnectionResetError 不退出）
③ 最后跑页面行为判据（读载荷，不读状态标签）
④ 大改后用「多处小替换 + 每次 node --check」，
   不要一次删一大段（注释块与括号最容易连坐）
```

**判读纪律**：「读取失败」≠「语法通过」≠「页面可用」，三者必须分别确认。

---

### §28-补八 三条「判真源同构」的硬判据（纯函数 / 轨迹 / 数据规模）

本轮把「某功能是否与真源一致」拆成三类可执行的判据，按**可靠性从高到低**：

**① 纯函数 ⇒ 穷举逐值（最可靠，能做到 100% 覆盖）**
`fixParameterTargetValue` 这类无副作用函数，直接穷举入参组合比对：
```python
# 真源转写成 python oracle
def truth(v, rg, range_abs, dd):
    if v < 0 and dd == 1: v = 0
    elif v > 0 and dd == 2: v = 0
    if range_abs: v = abs(v)
    if v < rg[0]: v = rg[0]
    elif rg[1] < v: v = rg[1]
    return v
# 页面侧调产品自己在用的出口（不是另写一遍），逐值比
got = page.ev("cases.map(c => __l2RelFix(c[0], c[1]))")
```
实测 273,504 用例（v×range×drag_direct×range_abs）0 不一致。
**必须配阴性对照**：故意漏一个分支的实现在 56,548 用例上应被抓到。

**② 时序行为 ⇒ 逐帧采样整条轨迹（不要只读几个固定时刻）**
`revert` 的「延迟 + 平滑」用 CDP 连续轮询（自然 5~10ms 间隔），记录 2500+ 采样点，
再分三段判：延迟窗口内不动 / 延迟后朝目标走 / 最终到位。

⚠️ **采样粒度坑**：`revert=1ms` 时"延迟后 1.5×revert = 1.5ms"这个点，
CDP 往返本身就是 5~10ms ⇒ **抓不到**，会误报 FAIL。
判据要用 `max(3×revert, revert+40ms)` 这种留出采样余量的时刻。

**③ 功能存在性 ⇒ 先查数据规模，再判要不要做**
```python
# 先数「有效」行（不是"有字段"，是"有实际内容"）
acts = [x for x in r['action_list'] if x.get('action')]
```
38 行有 `action_list`，但只有 **17 行**真的有动作 —— 直接按 38 判会高估影响面。

### 三个反模式（本轮都栽过）

```
1. 用行 id 当参数名：
   String(cfg.id||cfg.param)   ❌  cfg.id = 1990312（数字行 id）
   ⇒ paramExec.put('1990312', v) 落进不存在的槽 ⇒ 静默失效
   实测：__l2RevertTween 有值 5.701，core 恒 7.388 不动

2. 把清理逻辑插进带前置条件的函数：
   插进 CheckStopDrag（有 l2d_ignore_drag===1 前置）⇒ 一般拖动走不到 ⇒ 旧值永存

3. 让新机制"寄生"在旧机制的条件里：
   "消费拖动目标值"写进 _initOvHold.forEach（只登记 start_value!==0 的行）
   ⇒ start_value=0 的可拖参数全部失效
   ✅ 正解：独立遍历，与旧机制是否登记无关
```

### 判「是不是真缺陷」之前先查清真源触发条件

`action_list` 的游标重置只在 `type ∈ {DRAG_DOWN_ACTION(3)}` 时发生（`live2ddrag.lua:16-17`+`:248-250`）。
⇒ 单击式反复点击永远播第 1 格是**真源行为**。没查这个就动手会改出错误。

---

### §9-补 字幕时长 = `0.9s + audio.duration`（真源有量化约定，别当"没有这个概念"）

**真源三段**
```
maincvloader.lua:44       uv1(GetLength() * 0.001)              -- 播成功后回调真实时长(秒)
mainbasepainting.lua:372  slot4 = slot1 > 0 and slot1 or 3      -- 取不到 ⇒ 兜底 3 秒
mainbasepainting.lua:386  AddCharTimer(cb, slot3*3 + slot4)     -- slot3=0.3 ⇒ 0.9 + 时长
mainbasepainting.lua:389  AddCharTimer 先 RemoveChatTimer       -- 新说话 ⇒ 重排
```
⇒ 字幕展示 **0.9s + 语音真实时长**；无语音 **3.9s**。

**实现要点**
```js
// 1) 播放函数必须**返回 audio 元素**（只 return true 就拿不到 duration）
function playVoicePath(path){ ...; return el; }

// 2) 取时长：readyState>=1 直读，否则等 loadedmetadata；必须配超时守卫
if(el.readyState>=1 && isFinite(el.duration) && el.duration>0) grab();
else el.addEventListener('loadedmetadata', grab, {once:true});
setTimeout(()=>{ if(!armed) grab(); }, 1200);   // 守卫：否则"永不过期"会悄悄回来

// 3) 隐藏定时器（不是清 DOM）—— 截图取证在有效期内仍能读到文本
_subHideTimer = setTimeout(()=>el.classList.remove('on'), ms);   // 只去样式
```
**先 clear 再排 = 真源 `RemoveChatTimer`**，新说话必须重排而非沿用上次剩余。

### 🔴 基础设施坑：静态服务器不支持 HTTP Range ⇒ `audio.duration` 恒 null

**判死证据**
```
裸 Audio: readyState=4  但 duration=null
响应头  : Accept-Ranges 为空
⇒ Chromium 对 ogg/vorbis 无法 seek ⇒ 拿不到时长
```
`Python 3.15` 的 `SimpleHTTPRequestHandler` **本身不含 Range**（`inspect.getsource` 可核）。

**两个必踩的坑**
```
① 只在 send_head 里补 header 不管用：
   SimpleHTTPRequestHandler.send_head() 内部已经 end_headers()
   ⇒ 外部再 send_header 一律发不出去（实测 Accept-Ranges 恒空）
   ✅ 正解：覆写 end_headers，在父类 end_headers() 之前补

② 别用 `new URL(P+'...', location.href)` 自测——
   页面 URL 带 ?query 时会解析成畸形路径（实测得到 `/.1:8778/Audio/...`），
   要用页面自己的 vsrc() 出口
```

**这两条是同一个教训**：判"拿不到数据"前，先确认**传输层**给了没有（响应头/状态码），
再去怀疑业务代码。

---

### §29 判据体系要分三层，且「不做」不能混进「没做」

**背景（2026-11-14）**：字幕时长退化了一整天，业务判据全绿。复盘发现两个结构性问题。

#### 一、判据必须分**覆盖维度**

```
数据层     : 配置表完整性、字段分布、条数守恒
业务行为   : 点击能播、动作名对、字幕文本对
时序/优先级 : commit 落点、revert 延迟、优先级裁决
传输层     : 响应头（Accept-Ranges / Content-Type / Content-Length）、Range 语义、duration 可用
```
**141 个 verify_* 全在前两层。** 传输层一条都没有 ⇒ 服务器缺 `HTTP Range`、
`Content-Type` 为空这类缺陷**永远抓不到**，而它们的表现是「某能力静默退化到兜底值」。

做法：`rec()` 加 `layer` 参数，汇总时按层输出；**缺失的层要显式告警**，
不要让它安静地不存在。见 `scripts/diag/verify_transport.py`（T1–T6 + N1–N3）。

#### 二、`ok=None` 必须区分四种性质

```
FACT   事实读数  —— 报个数字（"可判区 3657 个"），本身不是判据
NODATA 判不了    —— 环境不满足（"该模型无待机组"），不是结论
DEFER  主动暂缓  —— 有真源依据+改法，但裁定不做   ← 最危险
GAP    真缺口    —— 该做没做
```
**`DEFER` 和 `GAP` 都是 `None`，在报告里长得一模一样。**
真实事故：字幕时长被标「已弃用」，等同于「未实现」，忘掉裁定背景就彻底消失；
半天后要再做时，得靠翻注释找回改法。

**规则**
```
· `DEFER` 不进判据列表（要么判、要么删整条 rec、要么改成 FACT/NODATA 并标明）
· 每条暂缓/缺口必须进 docs/GAPS.md：真源依据 / 改法 / 裁定人 / 日期 / 状态
· 关闭时保留记录不删行（回溯"为什么当初没做"）
```

**判据**：汇总输出应该是
```
通过 X / 失败 Y / 真缺口 Z / 事实读数 A / 判不了 B
按覆盖维度：数据层… 业务行为… 时序优先级… 传输层…
```
看不到「真缺口」这个独立数字，就说明分类没做对。

---

### §30 「定义存在」≠「游戏会加载它」—— 查引用关系，不是查定义

**真实误判（2026-11-14）**

`geliqiya_2 / TouchDrag2`（`id=6030612`）：
```
ship_l2d.json     : 有完整定义（parameter=touch_drag2, offset_y=100, range=[0,1]）
moc3              : 有该 drawable（字节里能搜到 "TouchDrag2"）
产物 ship_l2d_map : **没有这一行**
```
第一版判据据此判为「导出漏行 —— 真缺陷」。**错。**

真正决定加载的是**皮肤表的 `ship_l2d_id` 列表**：
```
皮肤 603061 的 ship_l2d_id = [6030611, 6030613, 6030614]    ← 不含 6030612
⇒ 游戏里这一行永远不会被加载 ⇒ 产物没有它是**正确**的
```
导出器也是这么关联的（`build_ship_l2d_map.py:593`）。

**规则**
```
判「产物漏了某行」必须过三关：
  ① 真源定义存在
  ② moc3 里真有该 drawable
  ③ **皮肤表 ship_l2d_id 引用了它**   ← 最容易被漏掉的一关
三关全过才是真缺陷。
```

**推论**：配置表里存在「孤儿行」是正常形态（有定义、无人引用）。
把它当缺陷会产出大量假阳性。

### 判据从「只报数字」升级为「真判据」的模板

旧：
```python
rec('D2-no-entry', 'M', None, '%d 区（%.1f%%）点了没反应 ⇒ 需分清真缺口 vs 游戏本来如此')
```
**报了个数字就结束，等于没判。** 没人会因为这个数字去做分析。

新：
```python
# 逐条核对，产出四类计数
rec('D2-no-entry', 'M', real_defect == 0,
    '%d 区 / 非缺陷 %d / 判不了 %d / **真缺陷 %d**' % (...))
```
**特征**：`ok` 是 `True/False`（有结论），`detail` 里带四类分解（可追溯）。
「需要分清真缺口」这种措辞本身就是判据未完成的信号。

**附带收获**：这轮 135 个 no-entry 里，130 个是「该皮肤本来就没这个 draw 名」、
4 个是「皮肤 `ship_l2d_id` 为空」（分类器把 moc3 所有 drawable 都当候选 ⇒ 假阳性）、
1 个孤儿行。**真缺陷 0。**

---

### §31 构图偏移 `l2d_shift`：每张皮肤的 localPosition，别用统一 fit 了事

**真源链**
```
sharecfg/ship_skin_newmainui_shift.lua          236 皮肤，每皮肤 4 个 4 元组
  skin_shift / l2d_shift / spine_shift          各 { x, y, ?, scale }

view/newmain/theme/mainpaintingshift.lua        拼成 9 元扁平数组
  l2dShift = Vector3(slot1[3], slot1[4], 0)     ← 下标 3,4（Lua 1-based）
  l2dScale = Vector3(slot1[8], slot1[8], 1)

view/newmain/theme/newmainmellowtheme.lua:107 GetConfigShift   ★ 用的是**差值**
  l2d x = l2d_shift[1] - skin_shift[1]
  l2d y = l2d_shift[2] - skin_shift[2]
  l2dScale = l2d_shift[4]

view/newmain/view/painting/mainlive2dpainting.lua:176/185
  live2dContainer.localPosition = l2dShift      ← 直接当 UI 像素偏移
```

**两个坑（都栽过）**
```
① 别假设 `l2d_shift = {x,y,z,scale}` 就直接用 l2d_shift[0..3]
   —— 真实是 4 元组但**只有 [1][2][4] 有用**，且要和 skin_shift 求差。
   按"直接用"口径算出 55/236 非默认；按"差值"口径是 **176/236**。

② `apply()` 里的 shift **必须实时求值**，不能 `const _sh=shiftOf(key)` 提到外面：
   提到外面 ⇒ 消融开关和运行时切皮肤都不生效（实测三次位置完全不变）。
```

**应用口径**
```js
const sh = shiftOf(sk.key);
const k  = baseK * (sh.scale||1) * z;
mdl.scale.set(k);
mdl.x = wrap.clientWidth/2 - fx*k + ox + sh.dx;
mdl.y = wrap.clientHeight/2 - fy*k + oy - sh.dy;   // Unity y 向上 ⇒ dy 取反
```

**消融对照的正确做法**
改窗口尺寸触发 ResizeObserver 会连带改 `baseK`，
把「shift 的影响」和「refit 的抖动」混在一起（实测默认模型也假性偏 28.4px）。
⇒ 必须加一个「只重算取景、不动视口」的出口（本项目 `window.__l2RefitNow()`）。

实测（差值口径）：
```
feiteliekaer_4 dx=380.8  开 x=410.49 / 关 x=29.69  差 380.80 ← 精确等于 dx
aerbien_3      默认      开=关=157.05              ← 不受影响
```
⇒ **`feiteliekaer_4` 此前一直偏 380 像素**；而 `aerbien_3` 恰好是默认值，
  这就是「只测一个模型看不出问题」的典型 —— 抽样必须覆盖「有非默认值的样本」。

---

### §32 交互提示层 `ship_l2d_tips`：游戏不是"点像素反查"，是「每个 drawable 一个可点框」

**真源三件套**
```
sharecfg/ship_l2d_tips.lua                62 皮肤
  tips_icon   = { {icon="l2dui", drawable={...}}, {icon="l2dui_6", drawable={"TouchDrag28"}} }
  tips_offset / tips_scale                  图标位置/缩放
  idle_black_list / anim_white_list         显示条件

view/ship/l2dboundsui.lua                 30fps（Timer 0.0333）
  for each drag drawable:
      MeshRenderer.bounds → 屏幕矩形 → 一个**带 EventTriggerListener 的 UI 框**
      图标 = getDragBoundUI(name) 按 tips_icon 分组选（默认 pg.gameset.l2d_tips_default_icon）
      可见性：isPlaying 且不在 anim_white → 隐藏；待机且在 idle_black → 隐藏；屏幕外 → 隐藏

live2d.lua:1308 GetDragBounds
  对每个 drag：liveCom:GetDrawablePart(name) 存在 ⇒ 取 MeshRenderer
```

**关键认知**
游戏里玩家点的是**框**，不是模型像素。没有这一层，用户只能乱点
（这就是"点了没反应/不知道点哪"的真实根源 —— 不是命中判错，是缺引导）。

**两个实现坑**
```
① `playing` 判据不能自算 `!idleSet.has(cg)`：
   idleSet 只含基础组 `idle`，不含 `idle17` 这类变体
   ⇒ 待机被误判成播动作 ⇒ 全走 anim_white 过滤 ⇒ 一个框都不画
   ✅ 用产品自己的 `isPlayingNonIdle(cg)`

② 框数少 != 坏：
   91 个 tips drawable 里，opacity<=0.01 的 20 个、画布外的 70 个、视口内 1 个
   —— TouchDragN 多为换装按钮，挂在会动的道具上，静止态停在画布外几万像素处，
     播对应动作才进画面。这是真源设计。
```

**数据口径**
全库 `anim_white` 非空仅 **7/62**、`idle_black` 非空 **13/62**
⇒ 绝大多数皮肤播动作时提示全隐藏，这是真源行为，不是 bug。

**实现建议**：复用页面已有的「判定区可视化」坐标系（`toStage`/`inView`），
只换数据源即可，不要另建一套变换（有两套就一定会不一致）。

---

### §33 「写进每帧清空的队列」= 必须回答「下一帧谁重申」（一天内连中 3 次）

**模式**
```
paramExec.cells 每帧 commit 后清空
⇒ 「值写进 cells」+「没有常驻驱动源」= 静默回落（不报错、不白屏）
```

**2026-11-14 一天内连中三次**
| # | 通道 | 症状 | 影响面 |
|---|---|---|---|
| 1 | `drag` 松手 | 无条件清 `__l2DragTarget` ⇒ 回落 `start_value` | 用户报的（分屏线）|
| 2 | `circle` 拖动 | 只写 `paramExec.put`，没写 `__l2DragTarget` | 全库 1 行 |
| 3 | `_smoothTw` 到位 | `delete` 后无人再写 ⇒ 点击链/档位切完回落 | **129/131 行** |

**判定方法（两条工具，都入库）**
```
① 运行时保持性判据  scripts/diag/verify_param_handoff.py
   H1 drag 不回弹：拖→松→3s→值必须仍在
   H2 click-chain ：__l2ClickMany 切档→3s→值必须仍是该档
   H3 回弹型（反向对照）：revert>0 拖→松→必须回到起始
   —— H3 是关键：只有两类都验，才证明「按 revert 分流」真的分流了

② 静态审查清单  scripts/diag/audit_param_writers.py
   扫出所有 paramExec.put 调用点，标注：
     在 stateApply 内 ⇒ 每帧，自身即驱动源 ✅
     在事件回调内  ⇒ 一次性写 ⇒ **必须**有常驻驱动源，否则回落 ⚠️
   每个 ⚠️ 人工回答「下一帧谁重申」
```

**新加任何写入通道时的强制自问**
```
这个值写进去之后，下一帧谁来重申它？
  · STOGS 条目（每帧遍历）              → 可以
  · relation 的 st.vx/st.vy（常驻状态）  → 可以
  · _initOvHold / __l2DragTarget（每帧消费）→ 可以
  · 只是 paramExec.put 一次            → **不可以**（cells 会清）
```

**同类根因（第三次了，必须记）**
```
用「看起来合理的语义」代替「真源逐字核对」，
而验证恰好只覆盖了「我想到的那一半」。
```
本次正确的做法是读 `live2ddrag.lua:256-280 stopDrag`：
```lua
setParameterRevert()                 -- 只有 revert>0 才排回弹
offsetDragTargetX = fix(offsetDragX) -- ★ revert<=0 ⇒ 目标值固化为松手位置
```

---

### §34 新增「提示/可视化」层之前，必须先与已有图层做集合对比

**真实教训（2026-11-14，本功能已撤回）**

看到 WIKI 提到「Live2D交互提示」→ 回真源查到数据表 + `L2dBoundsUI` + 62 皮肤 → 实现 `drawTips`。
取证链每一步都对，**但功能是重复的**：

```
model3.json HitAreas（已有 drawAreas 的数据源） = 103 个
ship_l2d_tips（新写的 drawTips 数据源）        =  91 个
交集 = 91 ← 新的 91 个**全部**在旧的中
只在旧 = 12（TouchHead/Body/Special + TouchDrag29,38-44,48）
只在新 =  0
```

**⇒ 新层是旧层的严格子集。**

**新层唯一能加的只有「图标分组」**（`l2dui` 点击类 / `l2dui_5` 拖拽类）。
而图标资源 `ui/l2dui*` 在 UI AssetBundle 里没导出 ⇒ 用颜色代 ⇒ **唯一差异也失效**。

**强制自问（新增任何可视化/提示层前）**
```
① 这个功能在真源里解决什么问题？（不是"它是什么"，是"它解决什么"）
② 画廊里是否已有等价物？把两者的集合算出来：交集 / 只在旧 / 只在新
③ 如果"只在新 = 0" ⇒ 不要写。如果"只在新 = 少数"，问：这几项是否值得一层新 UI？
④ 新层依赖的外部资源（图标、字体、预制体）拿到了吗？拿不到时它能提供什么独立价值？
```

**关于「部位类的判定区」**
```
TouchHead / TouchBody / TouchSpecial 在 HitAreas 里、**不**在 ship_l2d_tips 里
⇒ 因为它们是角色本体部位，玩家看得见，不需要提示图标
⇒ tips 表只覆盖「换装道具按钮」（TouchDragN 那批，静止态停在画布外）
⇒ **"没显示头/身/特殊"是设计如此，不是缺失**
```

**数据核对一行就够**：`set(hitAreas) & set(tips_drawables)` ——
如果实现前算过这行，本功能不会存在。

---

### §35 判据让「产品正确」表现成「完全坏掉」的五种形态（本轮全踩）

**一句话**：被测对象必须处在**可被观测、可被区分**的状态，否则判据会给出假失败 —— 而人（我）的第一反应永远是"产品有缺陷"。

**2026-11-15 一次调查里踩了 5 个，全部是探针/判据用法错**

| # | 形态 | 实例 | 正确做法 |
|---|---|---|---|
| ① | **懒执行出口观测不到** | `__l2DpRows` 恒 0 ⇒ 断言「索引从未建立」。实际 `dpIndexOf` 只在真走进 `hitAt` 时才设置它 | 先用真实输入触发一次，再读该出口 |
| ② | **坐标空间弄错** | `__L2_HIT(x,y)` 吃 **V 空间**（模型坐标 ±40），传屏幕坐标 (806,559) ⇒ 越界 ⇒ 立即 `return null` | 用 `__L2_HITINFO()` 拿 `canvas.cx/cy`，不要自己换算 |
| ③ | **业务门控被当成故障** | 页面在播 `login`，relation 行 `ignore_action=1` ⇒ 真源 `startDrag:236` 正确拒绝启动拖动 ⇒ 恒「拖不动」 | 先 `__l2play('idle')` 让门控放开 |
| ④ | **动作干扰被测对象** | 直接读参数 3 次，恰逢动作把它写成 `start_value` ⇒ 误判「被页面钉住」 | 先 `stopAllMotions()` 再验；或选手动置值后观察是否被拉回 |
| ⑤ | **判据要求产品违反真源** | `F2 可反复拖`要求「拖 120px 必改变参数值」，但 `parts=[-30,0,30]`+`offset_x=-50` ⇒ 120px 只改 2.4 单位 ⇒ 真源**正确地**吸附回原档 | 拖过中点（按 `parts`/`offset` 算出所需像素） |

**⑤ 最危险**：它不是"测法错"，而是「判据与真源冲突」。判据赢了就等于逼产品犯错。
发现信号：**产品行为恰好等于真源语义，而判据说它错** —— 此时先怀疑判据。

### 检查清单（写判据前逐条过）
```
□ 这个出口是懒执行的吗？先触发一次再读
□ 输入坐标/单位是哪个空间？屏幕 px / V 空间 / UI 单位
□ 目标行有 actionTrigger 门控吗？（ignore_action / focus / isPlaying）
□ 有没有 motion 正在写同一个参数？先停播
□ 判据期望的行为，在真源里逐字写的是什么？会不会冲突
□ 阴性对照真的会失败吗（改回旧实现必须变红）
```

### 本轮另一条：真源双路径必须取并集
```
updateParameterUpdateFlag（L612）先跑，可能置 false
updateDrag（L614）后跑，L711 **无条件置 true**
⇒ 只要该行有 offset_x/offset_y，flag 恒 true ⇒ 每帧重申
只读前者会得出「type=None 不写参数」的错结论（435 行 → 实际 171 行）
```
**任何「某函数决定 X」的判断，都要确认它后面有没有兄弟函数覆盖它。**

---

### §36 判据必须走「产品自己的出口」，否则产品缺陷永远藏着

**2026-11-15 实证**：`relation.map`（type=6 档位轮转）的判据一开始用产品出口
`__l2ClickMany(pid)`，第一次跑就抓到真缺陷：

```
dewenjun_2 / TouchDrag2：at.type=6 + hasMap=true，但 param = None
产品出口条件：if(r.type===6 && r.param===pid) return r;
            ⇒ param 为 None ⇒ 恒假 ⇒ 返回 NO_AM
            ⇒ 该行的 relation.map 永远走不到
实测：连 6 次全部 NO_AM，参数恒 0
```

**如果判据自己模拟点击（自己找点、自己 dispatchEvent），这个缺陷会永远绿。**

| 判据写法 | 能抓到什么 | 抓不到什么 |
|---|---|---|
| 自己模拟点击 | 数据/曲线/渲染 | **产品点击链自身的 bug** |
| 走产品出口 | 上面全部 + 出口路径 bug | 出口之外的路径（需另设） |

**判据**：凡是有产品只读出口的功能，判据**必须**经它调用一次并读返回值。
这与 AGENTS.md DoD 6.5「出口与判据必须调用一次并读返回值」是同一个原则，
但更严：不只是「出口能被调用」，而是**判据本身的执行路径要经过它**。

### §37 判据的三层可区分性（本轮十次踩坑的归纳）

```
① 值可区分     写 0 与「没写」无法区分 ⇒ 样本必须选 |value| > 0.05
② 通道可读     观测通道本身要能读到（__l2CommitLast 需 __l2CommitWatch 且不保证当帧）
               ⇒ 更可靠：直接劫持 paramExec.put 记录实参
③ 对象正确     测的对象必须是产品真正写的那个
               例：change[i]=[mode,[names],value] 里 names 是**触发条件**，
                   写入目标是**本行自己的 param**（真源 slot0:setTargetValue）
```

**① 的识别信号**：探针读到 `None` / `0` / 空数组，而无法判断是"没发生"还是"发生了但值是 0"。
**② 的识别信号**：同一个出口反复读到 `null`，但换一种观测方式就能看到值。
**③ 的识别信号**：`ret=true` 但目标没变 —— 说明写到了**别的地方**。

### §37.5 「X 没改它」这类结论，必须有**阳性对照**证明 X 真的在跑

**§37 的三层讲的是「判据能不能区分」，这一条讲的是「被观测的机制有没有在工作」—— 两者不是一回事。**

**2026-11-15 实证（我在同一条上错了两次）**：

```
先写：171 行里的 ParamBodyAngleZ 由 moc3 物理驱动          ← 错
再写：由 moc3 物理 + 页面视线跟随驱动                       ← 还是错
实测：由 Cubism vendor 的 focusController.update() 驱动
```

**排除链（每条都有实测，缺一条就定不了案）**：
```
① 不动鼠标 ⇒ BZ 恒 0                       排除物理与呼吸（二者与鼠标无关）
② 动鼠标   ⇒ BZ = ParamAngleX / 3（精确 1/3） 证明与视线输入强相关
③ 物理 58 次采样差值全 0 + H4 阳性 58/58      ⇒ **物理完全不改它**（决定性）
④ 全库 263 个 look 表，无一含 Z 轴参数        ⇒ 不是页面的 lookTable
```

**关键在 ③ 的两个半句必须同时成立**：
```
· 目标参数：58 次采样，非零差值 0 次        ← 「没改」
· 阳性对照：ParamQianFa1_1..4 全部 58/58 改变 ← 「物理确实在推」
```
**只有前半句 ⇒ 无法区分「真的没改」和「物理压根没跑」。**

### 做这一层时的两个具体坑

**坑① 阳性对照的参数名不能凭常识写**
```
第一版：CONTROLS = ['ParamHairFront','ParamHairBack','ParamSkirt', ...]
实际：  本作品头发参数叫 ParamQianFa1_1 / ParamQianFa2_3 ...
⇒ H4 恒空 ⇒ 判据红 ⇒ 我差点以为"物理没工作"
正解：  从该模型 physics3.json 的 PhysicsSettings[].Output[].Destination.Id 直接读
```
**通用名（ParamHair* / ParamSkirt）在不同作品里不通用；能从产物读就别猜。**

**坑② 「关掉被测机制」不能破坏整条链**
```
第一版关物理：im.physics._physicsRig.settings = []
⇒ 把整个 update 链打断了 ⇒ 输入参数 ParamAngleX 也停在 26.821 不动
⇒ 输出"不再跟随"根本不能归因于物理被关（输入都没了）
正解：只替换 im.physics.evaluate 为 no-op，保留 rig 结构
```

### 判定纪律
```
「某参数由 X 驱动」这个结论，必须能说出「为什么不是 Y、不是 Z」。
只观察到「它变了 / 它跟着变」不够 —— 相关性不等于归因。
排除法每一步都要有独立可复核的观测，不能靠「哪层看着像就归给哪层」。
```

### §38 超时必须落在能真正终止工作的层面

```
线程 + join(timeout)  ⇒ 只让调用方返回，被阻塞的线程仍占着资源
                         实测：verify_l1 跑 4.3 分钟、CPU 仅 6.3s、Chrome 计数 0
子进程 + kill         ⇒ 进程死 ⇒ 资源必然释放 ⇒ 唯一可靠
```

**判据**：写任何带超时的批量脚本前先问「超时发生时，被卡住的**工作**真的停了吗」。
只让「等待」结束，不等于让「工作」结束。

---

### §40 判据必须能「改一个自变量就翻转」（区分力的唯一硬标准）

**§37 讲判据能不能读到值，§37.5 讲被观测机制有没有在跑，这一条讲：
读到值、机制也在跑，判据仍可能什么都没测。**

**识别信号**：
```
· 判据对「已知应不同的两种配置」给出**相同结果**
· 判据跑出「全绿」或「全红」，但说不出改哪个变量会让它翻转
· 判据靠「等一个瞬态帧出现」而不是「改一个自变量」
```

**2026-11-15 三次实证**
```
① L4 触发门控：v1 用 `__l2PlayedN`（页面 0 次定义）恒 0；
   v2 比较两次点击的动作组 ⇒ 两种模式都 'touch_body|3' ⇒ 无区分力；
   v3 只切 gameMode 一个自变量 ⇒ blocked true/false 翻转 ⇒ 有效
② L4 type=10：v1 读会被复位的 applied；v2 用 0.12s 轮询抓瞬态帧；
   v3 只切「组是否匹配」⇒ fireN 0/1 翻转 ⇒ 有效
③ 开场动作 change_in：固定 sleep 3.5s 卡在动作寿命边界（4.06s 回落），
   加载快/慢结果不同 ⇒ 改为轮询到开场组出现即判定
```

**判据**：
```
写判据前先回答一句：「改哪一个自变量，结论会从绿变红？」
答不出来 ⇒ 这个判据没有区分力，不许入库。
```

**推论**：**瞬态帧不该用轮询抓**。触发类事件（play 后第一帧、
进度越阈值那一帧）用轮询必然漏采；改用「改一个自变量、看结论翻转」的对照。

### §41 判据选点前必须查参数值域（两次踩同一个坑）

```
① type=1 的 Y3：写 far = num + |num|*2 = 30，实测读回 10
   ⇒ 第一反应「动作每帧覆盖」，真相是 `Paramtouch_idle1` range=[0,10]
     core 自动 clamp。
② type=13 的 R1：写 1.2，实测读回 1（range=[-1,1]）⇒ 判定自然通过
   ⇒ 又误判成「参数裁决失效」。
```

**两者现象相同（写入无效），根因都是值域夹紧。**

**硬动作**：
```
写任何「设参数值为 X」的判据前，先读
  core.getParameterMinimumValue(i) / getParameterMaximumValue(i)
选点必须落在 [lo, hi] 内，且远离浮点边界
  （`1.1 - 1 = 0.10000000000000009 > 0.1`，IEEE754 会让边界点两次结果不同）
```

**附带**：把返回值写成 `String({cur, out})` 会得到 `"[object Object]"`，
判据恒 False —— 观测载荷必须直接返回产品出口的原始字符串。

### §42 数据管线：`0` 是合法值，不能被 truthy 过滤

**2026-11-15 实证（`build_ship_l2d_map.py`）**
```python
for k in (..., 'num', 'time', ...):
    if at.get(k) not in (None, '', 0):   # ← 数值 0 被丢
        extra[k] = at[k]
```
`num = 0` 是真源 `type=9` 的**合法判定值**（`|num - v| <= 0.05`），
被过滤后产物 `r.num=None` ⇒ 前端 `want===null` ⇒ 参数=0 时该区完全不响应。
全库只影响 2 行，但它是真缺陷。

**修法**：**逐字段判断，不要用统一 truthy 规则**。
```
只有确认「0 确实等于无设置」的字段才过滤 0；
数值型判定阈值（num / time / target…）必须放行 0。
```

**换入前必做 WF-15 零回退比对**：
```
内存构建新产物 → 与旧产物逐行逐字段 diff →
必须只有预期那几行变化、其余逐字段完全一致 → 再写盘。
（本次：4124 行里精确 2 行变化，模型数 153→153 无 lost/gained）
```

### §43 「出口/变量不存在」这个结论本身也要逐项核

**同一会话两次误判**
```
① 断言 `__l2LocalHitAll` 不存在
   ⇒ 实测 L14013 定义了它、L7262 定义 `__L2_LOCALHITALL`、
     L7235 定义 `__L2_HITALL`，三者都存在；
     区别是**坐标空间与返回结构**，不是存在性。
② 读 `window.KEY2ROWS_CACHE` 得 total=0，断言「type=8 行没装载」
   ⇒ 它是**闭包变量**，不是全局；用产品出口 `__l2Rows()` 读到 33 行含 1 行 type=8。
```

**判据**：
```
· `typeof 未声明标识符` 返回 'undefined' 且**不抛错**（§35 第 ⑥ 类）
  ⇒ 一次静默读空不能定案
· 要区分「全局不存在」「闭包内存在」「大小写不同」「坐标空间不同」
· 优先用产品自己提供的只读出口，而不是猜 window.X
```

### §61 `ignore_action` 必须参与参数写入判据（G-31 根治）

**病型**（不是加载竞态，也不是遮罩，是数据字段漏用）
```
部分模型自带「超界遮挡件」：顶点跳度达画布的 326x505 倍，UV 只采样一个像素
它们的 opacity 由某个参数控制：值 == start_value ⇒ 隐藏；值偏离 ⇒ 全屏渲染成单色矩形
而这些行在数据层标了 ignore_action=1（意为「动作不该动它」）
```

**为什么会出错**
```
页面把 ignore_action 只用在「输入门控」（动作播放中不响应点击），
参数写入径直（_needRepeat）不看它 ⇒ 初始值只写一次 ⇒ 动作第 1 帧就被曲线覆盖
⇒ opacity 被打开 ⇒ 全屏黑
```

**修法**（一处改动，全库生效）
```js
// 原：只看 type 与 offset
const _needRepeat = _T_REPEAT.includes(type) || _hasOffset;
// 新：加上 ignore_action
const _iaRepeat = (Number(_r.ignore_action) === 1) && !window.__l2NoIARepeat;
const _needRepeat = _T_REPEAT.includes(type) || _hasOffset || _iaRepeat;
```

**真源依据形式**
```
live2d.lua:506    AddParameterValue(name, startValue, mode)   -- 初始化时写入
live2ddrag.lua:48 ignoreAction = ignore_action == 1
live2ddrag.lua:236 if ignoreAction and l2dIsPlaying then return end
保护本身在 Unity Cubism native SDK 里，Lua 侧看不到
⇒ 判据不能只读 Lua，要用「游戏不出错」反证保护存在
```

**验收四项（缺一不可）**
```
① 黑块消失（实测 0.5593 → 0.0000）
② 动作仍推进（参数序列多个不同值，Loop 正常）
③ 其他模型无回退
④ 阴性对照：开关回退 ⇒ 黑块必须重现
```

---

### §62 黑块判据必须用「填充率」而非「面积占比」

**踩坑**（本项目为此多追了 2 小时）
```
错：黑占比 > 0.1 算缺陷
  ⇒ wuqi_3 0.346（黑板+拍立得场景）/ baifeng_3 0.248 全被误判
对：黑区外接框填充率 fill ≥ 0.85（规整矩形）才算缺陷
  ⇒ 同一批模型 fill = 0.654 / 0.775 / 0.480 / 0.284 ⇒ 全部正常
```

**三种判据的适用性**
```
黑占比        → 只能当「有没有深色区」，不能当缺陷判据
fill 填充率   → 判量「矩形 vs 分散」，矩形才是病态
隐藏对照     → 判量「是不是模型画的」，永远最可靠
```

**阴性对照用法**（固定步骤）
```python
b1 = black_ratio(screenshot)                 # 可见时
model.visible = False                        # 隐藏模型
b2 = black_ratio(screenshot)
# b2 << b1  ⇒ 黑区是模型画的（场景/角色）
# b2 == b1  ⇒ 黑区非模型来源（需查管线）
```

### §60 首帧全黑守卪：加载竞态的检测与自愈（G-28，7/7）

**病型**
```
部分模型（实测 4/40 ≈10%）加载后 WebGL 画布显示未初始化 GPU buffer（纯黑矩形）。
七项实验定性（见 GAPS G-28 第 99 轮）：
  tint 染红零像素 ⇒ 模型根本没画；ticker 60fps 正常 ⇒ 帧循环在跑但 draw 未输出；
  part 全 0/遮罩清空/顶点 UV 正常/动画 opacity 不变 ⇒ 与 Cubism 数据无关。
播任意动作即恢复 ⇒ 加载完成后补播一次 idle 可消除竞态窗口。
```

**守卪实现（插在 idleGroup 定义后）**
```js
// 加载完成后 1.2s / 3s 两次检测（覆盖慢加载）
const cv = [...document.querySelectorAll('canvas')]
  .find(c => c.parentElement && c.parentElement.id === 'l2wrap');
const t = document.createElement('canvas'); t.width = 64; t.height = 64;
const td = t.getContext('2d'); td.drawImage(cv, 0, 0, 64, 64);   // 同步可行
const px = td.getImageData(0, 0, 64, 64).data;
let dark = 0, n = 0;
for (let k = 0; k < px.length; k += 4) {
  n++; if (px[k] + px[k+1] + px[k+2] === 0) dark++;
}
if (n > 0 && dark / n > 0.9) window.__l2play(idleGroup);          // 补一次
```

**三个判据层的坑（实测都踩过）**
```
① 守卪标志是 JS boolean：`flag === 'true'` 拿字符串比布尔 ⇒ 永假
② 全黑时外接框退化成单点：fill = 1/(1×1) = 1.0 ⇒ 先按 ratio 分类（<0.02 = 无黑区）
③ 少量自然黑像素（瞳孔 2 个点）也会 fill=1.0 ⇒ 同上
```

**验收**：4 缺陷模型 black 0.34~0.67 → 全部 0.000；两正常模型无副作用。

### §59 回归提速：浏览器复用 + 快慢分档（实测 −37% / −41%）

**2026-11-16 实测（51 层）**
```
全量 · 每层开新浏览器   25.6 min
全量 · 复用           16.1 min   (−37%)
--fast · 每层新浏览器      7.0 min
--fast · 复用              4.1 min   (−41%)
```

**复用的正确做法**
```python
# 起点：每个判据脚本都调 open_page ⇒ 每次都启动新 Chrome（8~15s）
# 做法：池化 + Page.navigate，对调用方零改动
open_page(url) -> 取池里的 Page，直接 Page.navigate 到新 url
pg.close()     -> 归还池（不真关）
atexit         -> 进程退出时真关
```

**⚠️ 开发期间踩的坑（能把整跑卡死，耗了一小时）**
```
✗ 中转 `about:blank` + 用 `pg.ev` 轮询 `document.readyState`
  ⇒ 导航期间 `pg.ev` **阻塞在 CDP socket recv 上**
  ⇒ `CALL_TIMEOUT` 默认很大，`try/except` 救不了**阻塞的 socket 读**
  ⇒ 表现：整个回归 10+ 分钟不返回，也不报错
✓ 直接 `Page.navigate` 到目标 url，**不做任何轮询**，
  就绪判定交给判据脚本本来就有的 wait_ready
```
实测：首次 7.5s；同浏览器再导航 3.0s / 3.7s（三个不同模型都正确加载）。

**★ 复用会真实改变一部分判据的输入时序（必须自查）**
```
复用下 CDP 往返更快 ⇒ 鼠标事件落得更密
⇒ L4 type2抽样的 C6绕圈（8 次 dispatch）累计 held=1180ms（阈值 500ms）
⇒ 被「用例自证」判据拦下（held>=500 则它自己判失效），没变成假绿 ★★
⇒ 修法：绕圈 8 点 → 4 点（半径不变），两种模式均 5/5
```
**教训**：提速改动必须跑两边——
```
① 开启复用（看是否全绿）
② 关闭复用\uff08阴性对照，证明判据行为未被改变）
```

**快慢分档设计**
```
FAST_CORE = 六层各一个代表 + 全部零成本静态审计（性价比最高）
日常改动 -> --fast；发布前 -> 全量 --quick
```

### §58 常量编号必须取「定义处」，不能按「引用顺序」推断

**2026-11-16 实证（L4 16 分支审计）**
```
第一版按 `live2ddrag.lua` 里 `slot1 == Live2DPainting.XXX` 的**出现顺序**编号：
  1 TIME_ACTION, 2 CLICK_ACTION, 3 CLICK_RANGE, 4 DOWN_ACTION, 5 RELATION_XY,
  6 RELATION_IDLE, 7 CLICK_MANY, 8 LISTENER_EVENT, 9 DOWN_TOUCH ...
真源（`live2dpainting.lua` 常量表，逐字）：
  3 = **DOWN_ACTION**（不是 CLICK_RANGE）
  6 = **CLICK_MANY**（不是 RELATION_IDLE）
  8 = **DOWN_TOUCH**（不是 LISTENER_EVENT）
  9 = **CLICK_PARAMETER**（不是 DOWN_TOUCH）
  10 = **ANIMATION_PLAY**（不是 CLICK_PARAMETER）
  11 = **CLICK_RANGE**（不是 ANIMATION_PLAY）
⇒ 错了 5 个（16 个里错 5 个）
```
**怎么发现的**：统计出的行数分布与已知事实矛盾 ——
`type=7 只有 1 行`、`type=6 有 94 行`，而目标是 `LISTENER 94 / CLICK_MANY 24`。
⇒ **数据分布是最便宜的交叉校验**，映射错时行数会明显错位。

**判据**：
```
凡「枚举值 → 含义」的映射，必须从**定义处**（常量表）取；
引用处的出现顺序、字面顺序、字母顺序**都不是编号**。
校验手段：拿一份已知的行数/频次分布去对 —— 对不上就是映射错。
```

**附带（同轮第二个错）**：
```
审计断言「16 个类型的数据行数可统计」，把「数据层 0 行」当成「缺失」⇒ 假失败。
真源有 16 个分支 ≠ 全库必有 16 种数据；0 行是合法状态，应显式标注而非报错。
```

### §57 「逐格推进」类判据要判「构成循环」，不能假设从 index 0 开始

**2026-11-16 实证（`verify_l5_rel_map.py` M3）**
```
判据想证明：relation.map 每点一次沿 values 序列前进一格
首版写法：期望 `vals[(k+1)%n]`（假设第一次点击后到 vals[1]）
实测序列：[0, 3, 6, 10, 0]，断言 [3,6,10,0,3] ⇒ 判红
真相：进入页面时 `clickChainIndex[key]` 初值**可能不是 0**
      ⇒ 实际序列 [0,3,6,10,0] 正是 values 的**正确循环**
```

**正解**：
```
判「实际序列是否是 vals 的某个旋转，且逐项连续」
（先找首项在 vals 里的下标，再逐项核对），
而不是「是否等于从 0 开始的固定序列」。
```

**推广**：凡「轮转 / 循环 / 步进」类机制（点击链、档位推进、待机轮换），
其**起点由运行时状态决定**（存档、上次会话残留、初始化顺序）。
判据必须对起点不敏感：
```
✓ 构成循环 / 逐项连续 / 模 n 一致
✗ 等于某个固定起始序列
```

### §56 可观测面随层次加深而收窄 —— 验收能力有硬边界

**2026-11-16 三次连续「补不了」后的结构性结论**
```
第 61 轮  L2 不需重申 171 行多模型   → 判据无区分力（值恒定分不清「没写」与「写死」）
第 63 轮  L3 拖动吸附 102 行多模型   → 几何可触发样本极少（38 行里只 3 个 drawable 可点）
第 67 轮  L2 三字段独立性活体验证    → 平滑 tween 的 drawable 屏幕不可点
```

**规律（这是一个可复用的判断，不是个案）**
```
高层（构图/触发）：产品有 __l2ShiftOf / __l2ActionFor / __l2Type1Judge 等出口
                  ⇒ 可全量、可分层、可对照
低层（写入/时序）：只有「当前值」和「本帧写入名单」
                  ⇒ 缺「逐步依赖」「平滑中途态」「谁写的按参数归因」
⇒ 越想验「底层时序」，产品暴露的观测接口越少 ⇒ 验收能力有硬边界
```

**判据**：
```
当同一类「补样本量/补活体」连续 2 次以上失败时，
不要再逐个试，**改为归纳「哪一层缺什么观测能力」**，
把它记成一条结构性缺口（而非 N 个孤立的「做不到」）。
```

**这类缺口的正解只有两条，都要用户点头**：
```
① 产品侧加只读出口（如 __l2SmoothStep(pid) 暴露单帧 k/cur），属改产品
② 接受「机制在代表模型上成立」这一级证据，不再追求全库逐行
```

**⚠️ 不许用「N/A 很多但全绿」冒充通过** —— 三次尝试里每次都能凑出几个绿灯，
真正诚实的是把「拿不到活体样本」写清楚。


**★ 2026-11-16 第 68 轮修正：这条结论下得**太早**，需补一句。**
```
第 67 轮据此判定「三字段活体样本拿不到」。
第 68 轮发现：存在**另一条更主流的路径** `_smSt`（commit :11336-11362），
  每个参数都走，只要 __l2SmoothCfg.on=true 就有样本，无需几何触发
⇒ 判据 4/4 通过（含精确数值 val = start + k*(target-start)）
```
**修正后的判据（两级）**：
```
① 某一层「缺观测」时，先问：**是不是只查了一条窄路径？**
   本项目两次踩：_smoothTw（点击专用）vs _smSt（每参数都走）
② 确认多条路径都查过，才能下「验不了」的结论。
   「验不了」是最后手段，不是第一反应。
```
### §55 「逐条对照」类审计必须真从文本抽，手工对照表是假判据

**2026-11-16 实证（`audit_gate_operators.py`）**
```
第一版 G2：手工写一张对照表
  ("点击位移", "真源 <30(两轴)", "页面 <30(两轴)", True)
  ("type=1 时间", "真源 <(要求>)", "页面 <拒(要求>=)", False)  ← 已知差异
⇒ 跑出 3/3 全绿
但这是**假判据**：它只证明「我写的表前后一致」，
证明不了「真源文本与页面文本里的比较符真的一致」（§50 同族）。

第二版：每条门控给「真源正则(捕获比较符)」+「页面正则(捕获比较符)」，
        按语义等价规则判（真源 `< 通` ⇔ 页面 `>= 拒`）
⇒ 立刻报 type=9「真源读取失败」
⇒ 查真源发现是 `math.abs(uv0 - slot0)` 而正则写成 `uv0 - cur`
⇒ **审计脚本自己的 bug**，修正后 3/3
```

**判据**：
```
凡「A 与 B 是否一致」的审计，必须**两边都从原始文本抽取**再比，
不许在代码里手写「A 是 X、B 是 Y、所以一致」。
手写对照表连「我抄错了」都发现不了。

附带：审计报「读取失败」时，**先怀疑自己的正则**，
再怀疑被审对象（本次就是这样才发现正则写错的）。
```

**这个审计现在能抓什么**：清除白名单后它会报出 `type=1 时间`，
说明它对「新出现的比较符偏差」有区分力 —— 不是恒绿。

### §54 判断「边界差一个等号」必须扫相邻值，不能读符号下结论

**2026-11-16 实证（type=1 时间门）**
```
真源 live2ddrag.lua:1011  `slot3 < triggerActionTime`   要求 > needMs
页面 index.html:9853      `if (held < needMs) return 拒` ⇒ 要求 >= needMs
```
**第一反应（错的）**：页面写 `>=` 拒、真源写 `<` 通 ⇒ 符号相反 ⇒ 以为逻辑等价。
**第二反应（还是推理）**：算出「held=0 时两者不同」⇒ 但没说清可见性。

**正解：扫相邻值实测**
```
aijier_3 / TouchIdle1 (needMs=100)：
  held=0   ⇒ 拒
  held=50  ⇒ 拒
  held=99  ⇒ 拒
  held=100 ⇒ **通过**  ← 含等号，真源此时 100<100 为假，应拒
  held=150 ⇒ 通过
⇒ 确认差一个等号，差异方向：页面早 1ms 放行
```

**判据**：
```
凡「A 用 < 通 / B 用 >= 拒」这类符号相反的对照，
必须扫 **边界两侧相邻值**（99 / 100 / 101）才能定论；
只读符号会得出「等价」的假结论，只在纸上推演会得出「有差异」但说不清可见性。
```

**附带（边界差异的处置原则）**
```
确认差异后先评估可见性（实测真实输入落在边界上的概率），
再决定改不改。本例：真实点击 held=50~600ms，边界差异无可见影响
⇒ 记录 + 留一行修法（`<` → `<=`），不改产品（改动风险 > 收益）。
```

### §53 长链路回归必须把「环境容量耗尽」与「产品缺陷」分开

**2026-11-16 实证（同一轮两次）**
```
① L5 联动：跑满 388s 后 websocket ConnectionResetError
   单独重跑 19/19 通过 ⇒ 传输层抖动
② 附加 保持性：整套回归里连续两次传输层异常
   单独跑 3/3 通过 ⇒ 连跑 30+ 层后 Chrome 残留/占满
```
两者都被旧实现记成 FAIL，导致「环境问题」与「判据真红了」无法区分，
退出码 1（环境）与 2（真缺陷）的区分也随之失效。

**修法**
```
识别传输层异常关键字（ConnectionResetError / WebSocketConnectionClosedException …）
⇒ ① 先清本项目 Chrome 残留（按 --user-data-dir 匹配 Stop-Process）
   ② sleep 6s 后重试一次
   ③ 重试通过 ⇒ PASS 但打 [环境重试] 标记；仍失败 ⇒ 照常 FAIL
```

**铁律：重试必须留痕，不能静默。**
否则「重试才绿」与「真绿」无法区分 —— 这正是 §35 那类假绿的另一种形态。
清理残留再重试而不是单纯 sleep，是因为实测 `sleep 3s` 不够
（「保持性」连续两次失败，清残留后立刻通过）。

**触发条件**：单轮回归超过约 20 层 / 累计 20 分钟以上，
就必须预设「环境会耗尽」，把恢复逻辑写进框架而不是人手重跑。

### §52 「多找几个模型跑同一判据」往往做不到：取点逻辑是单样本定制的

**2026-11-16 两次连续实证**
```
① L2「不需重申 171 行」：分布在 60 个模型，原判据只测 1 个
   ⇒ 写多模型抽样，跑出 6/6 —— 然后自我否决（判据无区分力，§50）
② L3「拖动吸附 102 行 / 36 个模型」：原判据只测 1 个
   ⇒ 写多模型抽样，跑出 0 通过 / 1 失败 / 2 N/A —— 又否决
```

**L3 为什么失败（换模型就失效的具体机制）**
```
① 取点口径不一致：全屏 24px 网格能扫到可点位置，
   但判据里的 find_xy 用「中心列纵向扫描」⇒ 扫描说可点、find_xy 找不到
② 位移量写死：拖 300px 在 feiteliekaer_4 上跨档，
   在 aerbien_3（parts=[0,2.4,5,…]）上不跨档 ⇒ v0=v1
   ⇒ 正确做法是按「档位间距 × 灵敏度」算位移，不是固定像素
③ ★ 更根本：**有 parts_data 的 drawable 大多在屏幕上不可点**
   扫 8 个模型 38 行候选 ⇒ 只有 3 个 drawable 真能命中，5 个模型全部 0 命中
   ⇒ 原判据「只测 1 个」不是偷懒，是几何可触发样本本来就极少
```

**判据**：
```
扩样本量前先做三件事，缺一件就会白跑：
  ① 先扫「目标 drawable 在屏幕上到底能不能命中」，统计可用样本数
     —— 可用样本可能就是 1~3 个，那原判据的「1 个」已是极限
  ② 取点逻辑必须与扫描口径一致（同一套网格/扫描方式）
  ③ 位移量必须由数据算（档位间距），不能写死像素
```

**元教训**：判据的可复用性 ≠ 参数化。
把 `SHIP/DRAW/PARAM` 做成环境变量**不等于**能换模型 ——
真正绑死在实现里的是「怎么取点」和「拖多远」。

### §51 说「对象没暴露 X」之前，回到源码把 return 语句找全

**2026-11-16 实证（`paramExec.cells`）**
```
第 61 轮结论：「paramExec 未暴露 cells」⇒ 判定「读本帧写入名单」这条路不通
第 62 轮实核：return 是 `{put, commit, cells, snap, getLast:()=>lastSnap}`
             ⇒ cells 就在里面，且页面早有只读出口 __l2ExecDump()
为什么看错：只搜了 IIFE 里 `return` 之后 400 字 —— 那段是一大段注释，
           真正的 return 在 2 万字符的末尾
```

**这是 §43「出口/变量不存在的结论本身要核」的直接复发**，但形态更具体：
```
不是「没搜」，而是「搜到了注释里的 return，以为那就是全部」。
```

**硬动作**：
```
判断「某对象有没有暴露成员」时，不许用「return 之后 N 字」这种窗口，
必须：
  ① 定位 IIFE / 函数的**真实结束位置**（配对的 }); ），只看它之前的最后一段
  ② 或用 rfind('return') 取最后一个
  ③ 更直接：运行时真的去点一下那个成员（typeof pe.cells / pe.cells.size），
     一次调用胜过十次读源码
```

**附带**：成员存在 ≠ 成员可用。
`cells` 静置时是空的（`commit` 末尾 `cells.clear()`），
要在**每帧快照**里读 —— 页面已有 `__l2ExecDump()` 做这件事，
优先用它而不是自己去碰 `cells`。

### §50 「值恒定」类判据几乎总是没有区分力

**2026-11-16 实证（L2 不需重申 171 行的样本量补充）**
```
判据想证明：「这些参数没有被页面每帧写死」
判据做法：读参数值，看它在不同输入下是否恒定 ⇒ 恒定 = 通过
实测 6/6 通过 —— 然后自我否决：
  「值恒定」无法区分 a. 正确地没被写  与  b. 错误地每帧写死成固定 0
  两者在「读参数值」这个通道上完全等价 ⇒ §40 不成立
```

**试过但走不通的三条路（通用教训）**
```
① 全局写入计数（?census=1 的 byParam/byCaller）
   ⇒ 逐参数计数有，但 byCaller 是**全参数聚合** ⇒ 答不出「谁写了这个参数」
   ⇒ 记账工具若不分参数归因，就无法用于单参数结论
② 读写入队列内部（paramExec.cells）
   ⇒ 未对外暴露 ⇒ 拿不到「本帧将写哪些参数」
③ 强制写入偏离值看是否被覆盖
   ⇒ 「被每帧写的」和「不被写的」两个参数**表现相同**（都会回落）
   ⇒ 因为 core 只在 update 时读值，外部写入本就不持久
```

**判据**：
```
凡是「某个东西没发生」类断言（没被写 / 没被改 / 没被调用），
必须找到**能证明发生了的观测通道**，否则一律没有区分力。
写法：要么读「谁写的」按目标粒度归因，要么读「本帧待写名单」，
两者都拿不到时 —— **如实记「做不到」，不要用恒定值凑绿**。
```

**与 §40 的关系**：§40 说「必须能改一个自变量让结论翻转」；
本条是它的特例 —— 恒定性断言通常**找不到**那个自变量。

### §49 用例可能同时触发另一条判据，把目标维度掩盖掉

**2026-11-15 实证（`verify_l4_click.py` C6）**
```
C6 目的：证明点击判定用「单次位移」而非「累计路径」
做法：绕圈（每次位移小、累计 moved 大）⇒ 理应仍算点击
实测：held=533ms ⇒ 先被真源「时长<0.5s」拦掉 ⇒ isClick=False ⇒ 判红
真相：位移语义根本没被检验，用例自己撞上了另一条门
```

**修法两条一起**：
```
① 用例侧：把耗时压回门槛内（hold=0、减少绕圈次数、去掉 sleep）
   ⇒ held 533ms → 132ms，C6 才真正测到位移语义
② 判据侧：加**用例自证前置**
   期望「算点击」的用例若 held>=500ms ⇒ 判 N/A 并注明
   「测的是时长条件而非目标维度」，防止同样的假失败重演
```

**识别信号**：某用例失败，但它的实测值在**另一条判据的条件**上明显越界
（这里是 held 远超 500ms）。先问「它是不是被别的门拦了」，
再怀疑被测产品。

这是假失败的第五种来源（前四种见 §35）：**不是产品错、不是探针错，
而是用例设计让两条判据互相干扰**。

### §48 docstring 列了 N 条判据，要逐条 grep 每条是否真有独立计算

**2026-11-15 实证（`verify_l1_conformance.py`）**
```
docstring 从第 1 版就写三条判据：
  C1-1 渲染高度 == cuy × offsetScale × l2dScale
  C1-2 模型中心 == 三层嵌套构图公式
  C1-3 偏差分布 ≈ 0
但 CHILD_CODE 里**只算了 C1-1**（renderUI - exp），
全文没有 mdl.x / mdl.y / 中心坐标的任何读取或比较。
⇒ 历史「264/264 通过」只证明高度对，位置从未测过。
⇒ 那个很响的数字让人以为构图整体已被全库证实。
```

**这是 §43/§44 的第三个变体**：
```
§43 「出口/变量不存在」的结论本身要核（存在性误判）
§44 注释给的依据本身可能是错的（作用域误判）
§48 注释列的判据条数可能多于实际（覆盖度误判）
```

**硬动作**：
```
看到判据脚本 docstring 写「N 条判据（A/B/C）」时，
对每条判据 grep 它在代码里对应的**独立计算**：
  C1-1 → renderUI 与 exp 的差
  C1-2 → 必须出现坐标读取（mdl.x/mdl.y/center）
  C1-3 → 必须有独立统计，不能只是上一条的汇总
缺哪条就把结论口径收窄（「只验了高度」），不要沿用「N 条全过」。
```

**附带**：更正这类结论时必须在文档里**留痕**（原句照抄 + 标注已被推翻），
不能静默改成正确版本 —— 用户可能已经按旧结论做过决定。

### §47 阴性对照的指标必须落在「被测对象所在的区域」

**2026-11-15 实证（`verify_visual_smoke.py` V4）**
```
判据想证明「模型真的渲染出来了」。
v1 用全局 3×3 分块 distinct / bbox 做消融（隐藏模型）：
   隐藏后 distinct 仅 9→8、bbox 0.997→0.997 完全不变
   ⇒ 背景本身占满画布且颜色丰富，粗分块测不到模型 ⇒ 假绿风险
v2 改用**中心 1/2 区域**的像素哈希 + 平均色差：
   隐藏后中心均值 (171,130,143) → 背景色 (240,245,251)，差 292~605，
   像素哈希全变 ⇒ 强区分力
```

**判据**：做「关掉 X 看变化」的消融时，先问
**「指标覆盖的区域里，X 占多大比重？」**
若 X 只占中心一小块而指标被全屏背景主导，隐藏 X 也照样绿。

与 §40 互补：§40 管「改一个自变量看结论翻转」，
本条管「这个翻转要发生在能看见 X 的观测通道上」。

**附带**：截图类取证守看图预算 —— 图只落盘、用 PIL 算纯文字指标，
不进对话上下文（AGENTS.md 事故：一张 1.7MB PNG 占 76% 且每轮重发）。

### §46 同名文件按「内容」选，不要按「行数最多」选

**2026-11-15 实证（`audit_doc_paths.py` P4）**
```
TROUBLESHOOTING.md:10805 引用 `event.lua:224`，P4 报「区间全空」。
同名文件 3 个：
  framework/event/event.lua     13 行（无 224）
  framework/notify/event.lua   247 行（**行数最多**，但 L224 是空行）
  framework/tolua/event.lua    232 行（L224 = 'uv0:SetFixedDelta(slot0)'）
⇒ P3 旧口径「取行数最多的」选中 notify ⇒ 假报空。
  文档引用的是 tolua 那个，内容逐字一致。
```

**正解**：同名候选里，选**引用行区间有非空内容**的那个；
全部候选都空才报问题。

**这是 §43「出口/变量不存在这个结论本身也要逐项核」的新变体**：
§43 是「存在性」误判，本条是「同名文件选错」误判。

**附带**：文档在描述判据规则时用的**示例文本**（`xxx.lua`、`file.lua:NNN`）
不是真实引用，扫描器要加白名单，否则报假缺失。

### §45 自指计数：判据自己也是被数的对象

**2026-11-15 实证（`audit_spec_numbers.py` D7）**
```
第一版：「GAPS=26 且 quick 层=23」
⇒ 把这个判据自己纳入回归后层数变 24 ⇒ 恒红（假失败）
第二版：改成「quick层 == 总层数」⇒ 仍红（25 vs 24），
        因为 `L1 构图` 是 quick_ok=False（全量模式才跑）
第三版（正解）：断言**结构关系**
        `quick = 总层 - slow` 且 `slow >= 1`
        ⇒ 实测 总25 / quick24 / slow1 ✅，不含任何写死数字
```

**判据**：
```
写「集合有 N 个元素」这类断言前，先问：
  「这个判据自己属不属于这个集合？」
属于 ⇒ 断言结构关系/不变量，不要写死 N。
```

**识别信号**：判据核验「多少个 X」，而它自己也是 X；或写死了当前计数，
一新增同类项就红。与 §40（区分力）互补：本条管「判据不能因自身存在而失效」。


**第三次复发（2026-11-15，第 60 轮）**：加一条 G-27 就打红两层 ——
`audit_spec_numbers.py` D7 写死 `GAPS=26`、`audit_gaps_open.py` S1 写死 `n==26`；
另有一处**正则漏算**：层数只认 `verify_|audit_` 前缀，
新增的 `sample_l4_click_models.py` 不算 ⇒ quick(33) > 总(32) ⇒ 恒红。

**规则升级（三次复发后的硬约束）**：
```
凡断言「某集合有 N 个元素」，一律三选一：
  ① 断言结构关系（quick = 总 - slow）
  ② 断言数量级下限（>= 20）
  ③ 断言不变量（每条都有状态标记）
禁止写死精确 N。
附带：统计类正则要按**实际命名前缀**全覆盖（verify_/audit_/sample_/…），
漏一个前缀就会让计数自相矛盾。
```
### §44 页面注释给的「依据」本身可能是错的

**2026-11-15 实证**
```
gallery_src 注释：「seqAllOn@3785 / _dragging@3180，两者都在同一闭包，可直接读」
⇒ 实际定义行 6714 / 5470，且**三个不同函数作用域**
⇒ `if(... && !_dragging)` 抛 ReferenceError 被外层 `catch(e){}` 吞掉
⇒ `type=10` 整块从未执行（探针实测进入 0 次）
```

**这比「没有注释」更危险**：没有注释会去核，有了错误注释反而不核。

**修法**：`typeof x !== 'undefined' ? x : 默认值`，未定义时视为不屏蔽，
而不是让整块抛错消失。

**排查法**：空吞 catch 里的 `ReferenceError` 用**分离 try** 逐个变量探测：
```js
try{ o.i = !!_isIdleGrp; }catch(e){}
try{ o.s = !!seqAllOn;  }catch(e1){ o.s='UNDEF:'+String(e1); }
try{ o.d = !!_dragging; }catch(e2){ o.d='UNDEF:'+String(e2); }
// ⇒ {i:false, s:false, d:"UNDEF:ReferenceError: _dragging is not defined"}
```

### §39 读到真源码之后：先分类，再决定写不写（2026-11-15）

**核心问题**：通读真源时看到一段机制，**它要复刻吗？**

**答案不是「要」或「不要」，而是先归到四类之一**，每类需要的证据不同：

| 类 | 判定依据 | 证据类型 | 动作 |
|---|---|---|---|
| **A 真缺口** | 数据里有 + 页面确实做错了 | **双向实证**：数据计数 + 页面行为 | **实现** |
| **B 架构差异** | 本项目不存在该问题路径 | **路径不存在证明** | **不实现**，写清理由 |
| **C 输入方式不存在** | 该输入通道本身没有 | **通道缺失证明** | **不适用** |
| **D 语义已表达** | 已有等价机制 | **等价机制定位** | **不实现** |

### A 类（真缺口）——本轮实例

```
IsLimitYPos 构图/拖拽  : 264 模型里 10 个命中 + 页面关键词出现 0 次  ⇒ 实现
type=12 EXTEND        : 24 行且 ignore 非空 + 页面 0 个分支        ⇒ 实现
change_in 开场动作     : 7 个 model3 含该组 + 页面无条件播 login    ⇒ 实现
```
**共同证据形态**：数字上「有」+ 行为上「错」。两个都要有。

### B 类（架构差异）——本轮两个实例

```
① pretriggerEvent（语音未就绪暂存）
   真源把「播动作」和「播语音」绑在同一条回调链：
     TriggerAction(action, nil, nil, cb)  ⇒ 语音没好 ⇒ 整个函数 return ⇒ 动作也不播 ⇒ 事件丢失
   本项目：Web Audio 异步 decode，与动作播放是两条链
          实测 __l2play 在语音未就绪时仍返回 true（login → touch_idle1 正常）
   ⇒ 那条丢失路径不存在

② AddScreenChangeTimer（resize 后重算半身 Y，真源 0.5s 轮询）
   真源靠轮询因为 rect.height 变化没有回调
   本项目：ResizeObserver(()=>refit(true)) 事件驱动 ⇒ refit 内调 apply ⇒ 自然重算
          实测改视口后 applied 2→3→4 递增、y 113.76→129.28→152.84
   ⇒ 不需要另写定时器
```

**B 类的判据不是「难做」，而是「这个问题在本项目不存在」** —— 必须能指出**具体是哪条路径缺失**。

### C 类（输入方式不存在）——本轮实例

```
PinchZoom 禁用（真源：非 limit 模型才启用 PinchZoom）
   真源 PinchZoom 是移动端双指手势组件
   本项目用滚轮缩放（wheel 事件），不是双指捏合
   ⇒ 桌面浏览器没有 PinchZoom 这个概念，无对应物
```

**C 类 vs B 类的区别**：
```
B：机制的作用还在，只是本项目的实现方式绕开了它
C：机制依赖的**输入本身**不存在（手势 / 设备 / 外部服务）
```

### D 类（语义已表达）——本轮实例

```
actionWaiting（防重入，真源 if actionWaiting then return end）
   本项目：__l2play 内部判组存在 + _fallbackOnce 的 _fbFor 去重
   ⇒ 同一动作不会重复入队，语义已表达
```

**D 类的判据**：能指出**已有的那个机制**，并说明它覆盖了同样的场景。指不出来就是 A 类。

### ★ 为什么不能一律按 A 处理（硬写）

```
以 pretriggerEvent 为例，若硬写：
  ① 它在本项目永远不被触发（没有那条丢失路径）
  ② 多一条每帧判空的死代码
  ③ 后来人会以为「这里有机制」而去维护它
```

**「真源有这段代码」≠「本项目要复刻这段代码」。**

### 附带出来的两个危险信号

**① 目标/文档的路径写错 ⇒ 整块核对从未执行**
```
mainpaintingview.lua / mainlive2dpainting.lua 写在 view/ship/ 下（不存在）
实际在 view/newmain/view/（painting/）下
⇒ 这两个文件 28+30 个函数从未被读过，「已通读」是假的
```
**检查方法**：把文档里所有 `路径/文件名` 抽出来，逐个 `os.path.exists` 核一遍。

**② 注释里写「真源有 bug，所以我这样写更稳」⇒ 必须回真源核实**
```
原注释：「真源 math.random(0,N)+1 会取到 N+1（nil）⇒ 1/(N+1) 概率静默不播」
实核：真源用的是 math.Random（大写 R），定义在 mathssupport.lua:118
      = math.random()*(b-a)+a 返回**浮点** ⇒ Random(0,N)∈[0,N) ⇒ floor∈{0..N-1} ⇒ +1∈{1..N}
      ⇒ 没有越界
```
**这类注释是极危险的形态**：它把「偏离真源」正当化了，而它成立的前提根本不存在。
**检查方法**：看到「真源有 bug / 写错了」，必须回真源定位到具体行核实。

### ★★ 双副本结构下「改 A 检查 B」会让你查 40 分钟不存在的错误（2026-11-15）

**背景**：本项目 `gallery_src/index.html` 与 `Output/gallery_v2/index.html` 是**硬链接同 inode**，
服务器从 `Output/` 读。任何「写临时文件 + 改名」的保存都会**断链**（工具内部即如此）。

**事故经过**：
```
① 我用脚本改坏了 gallery_src/index.html
② 跑 git checkout -- gallery_src/index.html 恢复源码   ← 源码已干净
③ 跑 check_html_js_syntax.py ⇒ 报「Missing catch after try」
④ 但这份报错来自 **Output/ 里的旧副本**（839502 vs 844293 字节）
   —— 检查器通过 HTTP 读 Output/，不是读 gallery_src/
⑤ 于是我以为「源码有语法错误」，拿它去二分 git log
⑥ git show <commit>:gallery_src/index.html > gallery_src/index.html
   ⇒ 写的还是 gallery_src，服务器**仍读 Output**
   ⇒ **所有历史提交都报「语法错误」**
```
**整整 40 分钟在追一个已经不存在于源码里的错误。**

**判定与处置**：
```
任何「改文件 → 跑检查」的循环，第一步必须确认：
  · 检查器读的是哪个路径？（HTTP URL / 文件路径）
  · 那个路径与刚改的文件是同一份吗？（比 inode 或 md5）

本项目固定处置顺序（顺序是硬性的）：
  ① py -3 scripts/deploy_gallery.py          用正本刷平运行目录
  ② git commit
  ③ py -3 scripts/deploy_gallery.py --relink  重建硬链
  ④ py -3 scripts/deploy_gallery.py --check   要求 6/6 同 inode
```
**`--check` 不是形式主义**：它是唯一能发现「你看的和跑的不是一份」的判据。
曾因跳过它，把「改完没生效」误判成「改的逻辑有问题」。

**识别信号**：
```
· 一个「明显改对了」的修复，检查器仍报同样的错
· 同一份代码，git 历史里所有版本都报错（现实中不可能）
· 报错位置与你刚改的地方无关
⇒ 先查副本同步，再查代码
```

### 本轮归纳的检查清单（读真源前逐条过）
```
□ 文档里的文件路径都对吗？（os.path.exists 逐个核，别信"已通读"）
□ 这段机制解决的那个问题，本项目存在吗？
    - 存在且没做   → A 类，实现
    - 存在且做错   → A 类，修
    - 不存在       → B 类，写清哪条路径缺失
    - 输入都没有   → C 类，指出哪个通道
    - 已有等价机制 → D 类，指出是哪个
□ 判断「真源有 bug」之前，回真源看那行的完整原文（反编译会截断长行）
□ 实现后必须问：这段代码本项目会走到吗？走不到就是 D 类不是 A 类
```

---

## 63. 数据审计四连假阳性 + 真源参数≠Web 可消费参数（2026-11-18，version 1.10.97）

> **一条规则能省四轮返工**：审计脚本报的"缺陷"是**线索不是判决**，
> 必须在真实页面用产品自己的出口二次确认后才能动手改。

### 63.1 四个连续假阳性（全部是审计脚本自己的口径错）

| 假结论 | 真实原因 | 修正 |
|---|---|---|
| 参数没绑（1826 条） | 真源哨兵 `"empty"` 被当参数名 | 排除 empty |
| 5 个模型覆盖率 0%（94 行丢） | 模型名 `II` vs `ii` 大小写 | 一律 casefold 配对 |
| 参数绑错（BOUND_OTHER 55 条） | **按 draw 名配对，多行 drawable 只取到最后一行** | 按 id 配对 → 归零 |
| 分屏参数 `Param373` 是猜的、该换 `MoveCamera` | 真源逻辑层参数在 Web 不可消费 | 回退，见 63.2 |

**配对键自检（必做）**：任何按字段做 1:1 配对前先查唯一性——
```
产物 id: 4124 个 / 3888 唯一  ← 236 个重复
同模型 draw 名重复: 3596 组   ← draw 配对从根上不可靠
```
同一 drawable 有多行绑不同参数（本项目 152 组）是常态，不是异常。

### 63.2 真源参数 ≠ Web 可消费参数（ougen_8 分屏教训）

```
真源 ship_l2d.json: TouchDrag20 → MoveCamera (offset_x=200, range[-1,1])
官方 framework PoC: 设 MoveCamera=-1/+1 → 632 顶点移动 15.6，画面差异 75.2%
页面（pixi 0.4.0）: 设 MoveCamera=-1/+1 → 参数值进 core，但顶点纹丝不动
```

**原因**：`MoveCamera` 是**游戏逻辑层参数**，Unity C# 的 `Live2dChar` 组件把它
转换成对 moc3 的实际驱动；Web 运行时没有这个转换层。
真正直接驱动分屏遮罩边（632/633）的是 `Param373`，且 `idle8` 曲线静态驱动它。

**验证链**：写 `__l2DragTarget['Param373']=0/5/15/20` → core 参数稳定跟随；
在 `splitDbg` 给出的线位置 `sx≈737` 真实拖动 → 参数连续响应（10.577/11.150/11.723）。
⇒ 原配置完全可用，替换 MoveCamera 是错的。

**规则**：任何"从真源配置表取参数名"的结论，追加一步——
**在页面运行时验证该参数确实驱动了目标顶点/画面**。
做不到的，回归 moc3 直接渲染参数。判别方法：
```
设参数 lo/hi → 读目标 drawable 顶点：
  顶点变 → Web 可消费 ✅
  顶点不变但参数值变 → 逻辑层参数，Web 无转换层 ❌
```
⚠️ 写入必须走 `__l2DragTarget`（产品常驻写入源）；
直接 `setParameterValueByIndex` + `core.update()` 会被 vendor 的 `loadParameters` 复原，
造成"顶点不变"的**假阴性**（这就是 §25 仪器 bug 的同族）。

### 63.3 判据三档强度（涉及"这个参数是干什么的"必须到强）

```
弱  参数值变了       → 只证明写入成功，不证明语义对
中  顶点/不透明度变了 → 能证明参数有效，不证明是那个机制
强  画面呈现预期形态  → 唯一能证明语义的判据
```
`Param373` 和 `MoveCamera` 在"顶点单调线性"这个中档判据下**都通过**，
只有看图（画面真的分成左右两块 vs 只是遮住角色）才分得开。

### 63.4 官方 framework PoC 不是绝对真值

同一 moc3，官方 framework 5-r.3 与 pixi 0.4.0 的 keyform 求值行为不同
（MoveCamera 在前者驱动 600 件、后者 0 件）。PoC 只能做**参考**，
判"我们的渲染对不对"必须回到产品自己的运行时。
另外用它做参数扫描时必须先 freeze 更新链，否则动作曲线每帧覆盖写入 → 全假数据。

---

## 64. 参数选型先查历史；渲染改动验收必须含「功能完整性」（2026-11-19，version 1.10.98）

> **两次连错的实际代价**：`ougen_8` 分屏参数被改错两轮、各花数小时，
> 而正确答案从头到尾都写在 `git log -S` 就能翻到的那个提交注释里。

### 64.1 事故形态

| 轮 | 改法 | 误判依据 | 后果 |
|---|---|---|---|
| 1 | 分屏参数换成 `Param162` | 截图见斜线切分 ⇒ 以为是分屏 | 实为**整幅旋转** |
| 2 | 接官方 Cubism framework（iframe） | PoC 下该参数真能分屏 | 面板降级成**单一 idle8 查看器**：55 动作组 / 判定区 / 交互全丢 |

正确答案：`git show <最初实现提交>` 的注释里已写明正确参数，
且**已明确排除**了另一批参数（"整模级相机参数，拖动会整模提亮"）。
第二轮误改正是把已被排除的参数当成新发现。

### 64.2 规则 1：参数选型先查历史（30 秒，能省几小时）

```bash
git log --all --oneline -S"<参数名或配置片段>" -- <file>
git show <commit> -- <file>        # 读当时的取舍与排除理由
```
- 历史已定案 ⇒ 推翻必须**逐条反驳原理由**，不能只写"我这次测出不一样"
- 历史注释里的排除项是最贵的资产，**先读懂再动手**

### 64.3 规则 2：渲染类改动三维验收（缺一不可）

```
① 画面正确   截图对比（视觉判据）
② 功能完整   动作组数 ≥ 原值 / 判定区可点 / 面板控件在（量化对比改动前后）
③ 交互可用   拖动、点击有响应
```
**换渲染栈是最高危的一类改动**："画面变好、功能变少"极易发生且截图上完全看不出来。
验收必须显式列：`motionManager.definitions` 的键数、`#l2wrap canvas` 是否存在、
判定区按钮是否在、拖动是否改值。

### 64.4 规则 3：判"像不像"要用**对照**，不要用单图直觉

同一张"画面被斜线切开"的图：
- 真分屏 → 左右是**不同视角**（左俯视特写 / 右平视角色）
- 假分屏 → 同一视角 + 一条遮罩边
- 旋转   → 整幅转角度

判别方法：把候选参数的 lo/mid/hi 三档**并排**看，问"两边是不是在讲两件事"。
单看一档最容易把旋转或遮罩当成"分屏"。

---

## 65. 取景缩放会**静默削弱**参数驱动的视觉作用域（2026-11-19，version 1.10.99）

> **症状**：同一个参数、同一份数据、同一种写法，用户说「以前效果好，现在不对了」，
> 但代码 diff 里参数配置**一行都没改**。

### 65.1 事故形态

```
2026-10-30  分屏拖动：Param373 0→20 画面变化 65.4%（线扫过整幅画面）
2026-11-14  引入 16:9 虚拟画布取景
            ⇒ 模型 scale 0.21286 → 0.1163（-45%）
            ⇒ 线的屏幕行程同步缩短
            ⇒ 画面变化 65.4% → 6.8%
2026-11-19  用户反复说「之前明明做到过」，查配置/参数/求值链全是好的
```

**参数没变、机制没变、代码逻辑没变，只是"取景"这个构图层面的改动把它削弱了。**

### 65.2 判据：怀疑「视觉退化」时先做隔离 A/B

```python
# 每组用**全新页面**，只改一个变量（同页多次改会被累积污染）
cases = [
  ("A 默认",        None),
  ("B 关16:9",      "window.__l2Canvas16x9=0"),
  ("C pad=1.06",    "window.__l2FitPad=1.06"),
  ("D 两者都改",     "window.__l2Canvas16x9=0;window.__l2FitPad=1.06"),
]
# 每组测：① 模型 scale.x（确认变量真的生效）② 目标参数两端的画面差分%
```

**必须打印 `scale.x` 之类的中间量**——否则会把"设置没生效"误读成"设置无效"。
本次实测：`__l2FitPad` 对最终 scale **无影响**（C 组 scale 不变），
而 `__l2Canvas16x9=0` 让 scale 从 0.1163 → 0.21286。

### 65.3 修复策略：按模型开小口，不要全局回滚

```js
// subRect() 内：只让需要的模型走全幅
const _forceFull = (sk.key === 'ougen_8');
if(_forceFull || window.__l2Canvas16x9===0) return {w:cw,h:ch,ox:0,oy:0,cw,cw,ar:false};
```

验收必须同时证明：
```
① 目标模型 scale/subRect 变成期望值
② 目标模型拖动/交互正常（真实鼠标事件，不是直接写参数）
③ **其它模型 ar 仍为 true**（零回退）
```

### 65.4 通用教训

```
· 构图类改动（取景/缩放/letterbox/letterbox 比例）会改变所有
  依赖「屏幕空间行程」的交互手感（拖动距离、命中带宽度、参数→像素映射）
· 这类改动的验收不能只看「画面是否正确」，必须加一条
  「交互行程是否仍在合理范围」
· 用户说「以前能行/现在不对」而 diff 无相关改动时，
  优先查**同期改动的构图/缩放/坐标基准**，而不是继续调参数
```

---

## §30. CDP 交互验证的仪器体检：`visibilityState` 与 rAF 节流（2026-12-03，version 1.10.101）

> 与 §28.24 的区别：§28.24 是「采样窗口太短」，本节是「**整个渲染循环被浏览器节流**」——
> 后者更隐蔽，因为它让所有页面出口"看起来正常"，只是**全部空转**。

### 现象：功能被判死，实际完全正常

一轮内连续得出 5 个错误结论，全部指向"功能不存在"：
```
"drag20 永远在画布外，物理不可达"
"drag20 命中数 = 0"
"MoveCamera 设 -1/0/1 顶点不动"
"paramExec 对 MoveCamera 无效"
"HUD 的 drag20:MoveCamera 只是文字标签"
```
实际：功能完整可用，实测拖动后 `MoveCamera 0 → 0.804`、分屏线位移 187px。

### 真根因
```js
document.visibilityState === 'hidden'
// 1.5 秒内 requestAnimationFrame 只跑 1 次（正常 91~145 次）
```
后台标签页/被遮挡窗口 ⇒ 浏览器节流 rAF 与 setInterval ⇒
`paramExec.commit()` 不执行 ⇒ 拖动算出的 target 永远写不进 coreModel ⇒
`core.update()` 也是空转（改了参数立刻被帧末还原）。
**关键误导点**：所有 page 出口照常返回数值，不报错、不抛异常。

### 🔴 硬判据：任何 CDP 交互验证脚本开头必须写
```python
ins = json.loads(pg.ev("JSON.stringify({v:document.visibilityState,h:document.hidden})"))
assert ins['v'] == 'visible', '仪器不可用：窗口不可见'
pg.ev('window.__T=0;(function l(){window.__T++;requestAnimationFrame(l)})();1')
time.sleep(1.5)
assert int(pg.ev('String(window.__T)')) > 60, '仪器不可用：rAF 被节流'
```

### 修法：Win32 置前（`Page.bringToFront` 在窗口非前台时**无效**）
```powershell
Add-Type @"
using System; using System.Runtime.InteropServices;
public class WF {
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
}
"@
Get-CimInstance Win32_Process -Filter "Name='msedge.exe'" |
  Where-Object { $_.CommandLine -match 'edge_cdp' } | ForEach-Object {
    $p = Get-Process -Id $_.ProcessId -ErrorAction SilentlyContinue
    if ($p -and $p.MainWindowHandle -ne 0 -and $p.MainWindowTitle) {
      [WF]::ShowWindow($p.MainWindowHandle, 9) | Out-Null
      [WF]::SetForegroundWindow($p.MainWindowHandle) | Out-Null
    }
  }
```

### 三种"读不到用户操作"的通道（本项目全踩过）
```
① cdp_helper.open_page 起无头浏览器  → 用户操作在另一个实例，永远读不到
② DSH 侧边栏浏览器                  → 无对外 CDP；computer_use 拒绝 DSH 宿主窗口
                                      （HOST_INPUT_DENIED）
③ 外置 CDP Edge 但窗口 hidden        → rAF 节流，出口正常返回但全部空转（本节）
```
**正解**：外置带 `--remote-debugging-port` 的独立 Edge + Win32 置前 + 仪器断言。

### 涉及文件
```
scripts/diag/siren_cdp_ctl.py            CDP 控制外置 Edge
scripts/diag/verify_split_draggable.py   端到端对照（含置前 + 断言）
scripts/diag/compare_split_parity.py     两边机制并排对比
open_siren_cdp.bat                       启动带 CDP 的独立 Edge
docs/DIAG_split_final_20261203.md        定案文档
docs/TROUBLESHOOTING.md §622             仪器陷阱硬判据
```
## §31. 装扮 pin 必须校验归属表，否则会按最高优先级把动作参数摁死（2026-12-03，version 1.10.102）

### 现象
用户报「刷新后分屏线效果不对」，且两种情况交替：能拖但效果不对 / 不能拖。

### 真因
```js
window.__costumePinsByModel.ougen_8 = { Param373: 9.615 }
```
`Param373` 是「分屏占比」构图参数，被误塞进**装扮 pin 表**。
而装扮 pin 用 `P_COSTUME=40`（优先级最高：40 > P_REL 26 > P_BASE 10）
⇒ 每帧把它写回 9.615 ⇒ **压过 idle8 曲线的 9.42** ⇒ 分屏线卡在画布外。

### 定位手法（可复用）
```js
// ① 读优先级归属，一眼看出谁写的
window.__l2ExecDump().Param373   // → { val: 8.194, prio: 40 }  ← 40 = P_COSTUME
// ② 验证是否残留（清掉看是否自动重生成）
delete window.__costumePinsByModel['<model>']['Param373'];
// 清后 p373 立刻回 9.42；2 秒后仍 9.42 ⇒ 残留，不是自动生成
// ③ 刷新后 pins={} ⇒ 不持久化，来自本次会话某次操作
```

### 修法：写入前校验归属
```js
// 只允许「本模型 COSTUME / COSTUME_DEFAULT_ON / COSTUME_FOLLOW」里出现过的参数被 pin
let _allow=null;
const _rows=(COSTUME&&COSTUME[sk.key])||null;
if(_rows&&_rows.length){
  _allow=Object.create(null);
  for(const _it of _rows) if(_it&&_it.id) _allow[String(_it.id).toLowerCase()]=1;
  const _d=COSTUME_DEFAULT_ON&&COSTUME_DEFAULT_ON[sk.key];
  if(_d) for(const _k in _d) _allow[String(_k).toLowerCase()]=1;
  const _f=COSTUME_FOLLOW&&COSTUME_FOLLOW[sk.key];
  if(_f) for(const _k in _f) _allow[String(_k).toLowerCase()]=1;
}
for(const k in cs){
  if(_allow && !_allow[String(k).toLowerCase()]){ delete cs[k]; continue; }  // 拒绝并清残留
  paramExec.put(k, cs[k], P_COSTUME);
}
```
⚠️ `COSTUME===null`（表未加载）时**放行**，否则会误杀初始化阶段的真装扮参数。

### 判据（必须阴阳对照）
```
阳性（应拦）：塞 pins.Param373=15
  ⇒ pins 被清空、__l2CostumePinDropped +1、参数值未被污染
阴性（应放）：塞 pins.ShoseOff=1（真装扮参数）
  ⇒ 保留、dropped 不变、参数实际值 = 1
```

### 同类风险点（任何高优先级写入通道都要问一句）
```
P_COSTUME 40  装扮 pin        ← 本节
P_STATE   30  状态开关
P_REL     26  拖动目标
P_REVERT  25  回弹
P_SMOOTH  20
P_BASE    10  动作曲线
```
**优先级 > P_BASE 的通道都能摁死动作曲线** ⇒ 写入前必须校验「该参数是否属于本通道的合法集合」。

### 顺带修的崩溃
`ResizeObserver` 首次回调早于模型挂载 ⇒ `apply()` 里 `mdl.scale.set()` 抛
`TypeError: Cannot read properties of null (reading 'scale')` ⇒ 渲染链断、模型不出现。
⚠️ `mdl` 是 `const`（await 之后）⇒ 初始化前访问是 **TDZ ReferenceError 而非 null**，
守卫必须用 `try{}catch{return}`，写成 `if(!mdl)` 自己在 TDZ 阶段就会抛。
## §32. commit 写完 core 必须同步快照；每个高优先级通道都要校验参数归属（2026-12-03，version 1.10.103）

> 用户报「刷新后分屏线拖不动」。查到最后是**两个独立真 bug 叠加**，
> 而且当时窗口 visible、rAF=73 —— 不是仪器问题。这条覆盖两个最容易复发的位置。

### bug ①：commit 写入没同步 `_savedParameters` ⇒ 所有拖动值活不过一帧
```js
loadParameters: before=0.8 → after=0     // 每帧把拖出来的值抹回 0
saveParameters: valAtSave=0.8 → stored=0 // 存档里竟然是 0
```
**机制**：pixi-live2d-display 每帧顺序是
```
motionManager.update() → afterMotionUpdate(此处我们的 commit 写 core)
→ model.saveParameters()  ← 注意：快照在这一刻拍，写的是曲线值
→ ... → model.update() → model.loadParameters()  ← 帧末用快照复原
```
`saveParameters` 早于 `commit` 的**语义时刻**（commit 在 afterMotionUpdate 里，
但快照存的是 motion 曲线刚写完的值，不含 commit 的覆盖）
⇒ commit 只改了 core 当前值，没改快照 ⇒ 帧末被复原。

**为什么多数参数没暴露**：它们的曲线值接近拖动目标；`MoveCamera` 曲线恒 0
而目标任意，差得最明显。

**修法**：
```js
core.setParameterValueById(pid, v);
const _sp = core._savedParameters;
if(_sp){ const _ix = core.getParameterIndex(pid); if(_ix>=0 && _ix<_sp.length) _sp[_ix]=v; }
```
**判据**：手写一次目标值 + 快照，看能否跨帧保持（能 ⇒ 修对了；不能 ⇒ 还有别的写者）。

### bug ②：动作状态 pin 表混入构图参数，P_STATE(30) 压死拖动 P_REL(26)
```js
window.__actionStatePinsByModel.<model> = { MoveCamera: -0.0879 }   // 不该存在
```
**stateParams 的合法集合**（motion_chain.json 的 `state_params`）：
只有「跨动作保留的用户状态」——本项目 ougen_8 是
`BoobHeart / ButtHeart1 / ButtHeart2 / KissShow`（唇印/心形）。
构图参数（`MoveCamera` 分屏、`Param373` 占比）**一律不该进**。

**修法必须两处都做**：
1. **写入端过滤**：`captureActionState` / `_ownTruth` / `_truth` 三处写 pins 前
   `if(stateParams.size && !stateParams.has(k)) continue;`
2. **消费端清扫**：写入端过滤只管"以后不再写"，**已存在的残留照样每帧重申** ⇒
   stateApply 消费 `as` 之前主动删除不在 stateParams 里的键。
3. `stateParams.size===0`（数据缺失）时**两侧都放行**，避免误杀。

### 通用规则：优先级高于 P_BASE 的通道都要校验归属
```
P_COSTUME 40  装扮 pin     ← 必须校验参数在 COSTUME 表里（§31）
P_STATE   30  动作状态 pin ← 必须校验参数在 stateParams 里（本节）
P_REL     26  拖动目标
P_REVERT  25  回弹
P_SMOOTH  20
P_BASE    10  动作曲线     ← 唯一"什么都能写"的层
```
**凡是 > P_BASE 的通道，都能把动作曲线摁死** ⇒ 每个通道都必须回答
"这个参数凭什么属于我"。

### 定位手法（比读代码快得多，按顺序）
```js
// ① 读优先级归属，一眼看出哪个通道写的
window.__l2ExecDump().<Param>       // → { val: 0.8, prio: 30 }  30=P_STATE
// ② 拦截底层写入拿调用栈
const c = model.internalModel.coreModel;
const orig = c.setParameterValueById.bind(c);
c.setParameterValueById = (pid,v,w)=>{ if(pid===TARGET) console.log(new Error().stack); return orig(pid,v,w); };
// ③ 拦截 save/loadParameters 对比 before/after ⇒ 区分「没写进」vs「写进又被抹掉」
// ④ 手写目标值+快照 ⇒ 验证是否还有别的写者
```
## §33. 高优先级写入通道审计清单（2026-12-03，version 1.10.104）

> 用户问「还会有其它类似的问题吗」。按 §31/§32 的教训做了一次全量审计，
> **又找到 3 处**，其中一处是结构性的（整段代码从不执行）。
> 这份清单可直接复用：下次改任何 `paramExec.put` 都对照它。

### 审计方法（两步，缺一不可）
```
① 列出所有 paramExec.put(...) 带高优先级常量的调用点
   grep -n "paramExec\.put\([^)]*P_(COSTUME|STATE|REL|REVERT|SMOOTH)"
② 对每个调用点问两件事：
   a. 这个参数的「归属来源」是否受控？（表驱动 or 任意 key 遍历）
   b. 这段代码的「执行条件」是否会因为某个无关前提而为假？
```

### 审计结果（本项目全部 7 个通道）
| 通道 | 优先级 | 归属校验 | 执行条件风险 |
|---|---|---|---|
| `__costumePinsByModel` | 40 | ✅ COSTUME 表 | 无 |
| `__actionStatePinsByModel`（写入） | 30 | ✅ stateParams | 无 |
| `__actionStatePinsByModel`（消费） | 30 | ✅ 需主动清扫残留 | 无 |
| `__l2PendingTargets` | 30 | ✅ 参数存在性 | 无 |
| `__l2DragTarget` | 26 | ✅ 参数存在性 | ⚠️ **曾寄生在 `_initOvHold` 块内** |
| `__l2RevertTween` | 25 | 由 onUp 写入，来源受控 | 无 |
| `_smSt` 平滑影子 | 20 | 由裁决值派生 | 无 |
| 动作曲线 | 10 | —— | 基线 |

### 🔴 最容易漏的一类：**每帧循环寄生在无关的条件块里**
```js
if(_initOvHold.size){        // 这个 Map 只登记"有非零初值"的行
   ...
   for(const k in __l2DragTarget) paramExec.put(k, v, P_REL);   // ← 写死在这里面
}
```
**后果**：本模型没有非零初值行时，整段从不执行 ⇒ 拖动值永不消费 ⇒「拖了没反应」。
**为什么难发现**：多数模型恰好有非零初值行，块被执行，功能"碰巧"有效；
只有少数模型（`ougen_8` 的 `TouchDrag20` start_value=0）命中空洞。
**判据**：该段任何计数器恒 `undefined`（本项目 `__l2DragTargetTicks`）。
**规则**：**每帧都要执行的东西，绝不能寄生在"某个数据结构非空"的分支里。**

### 归属校验的三种强度（按需选择）
```js
// 最强：表驱动（只有表里声明过的才允许）
if(stateParams.size && !stateParams.has(k)) continue;      // 状态
if(!allowSet[k.toLowerCase()]) continue;                   // 装扮

// 中：参数存在于当前模型（挡跨模型串味 + 拼写错误）
if(core.getParameterIndex(k) < 0){ delete tbl[k]; continue; }

// 最弱：什么都不查（只在 P_BASE=10 的曲线层可接受）
```

### ⚠️ 判据本身的两个坑（本轮都踩了）
```
① 计数器 undefined 不代表代码没执行 —— 先断言 document.visibilityState==='visible'
   且 rAF 在 1.5 秒内 > 60 次（hidden ⇒ afterMotionUpdate 不触发，见 §30）
② 探针挂错位置 —— stateApply 是闭包函数注册在 internalModel.on('afterMotionUpdate')，
   不是原型/实例方法。挂原型上永远数不到。
```
## §34. 游戏 UI prefab 数据驱动复刻：把 prefab 当数据而非图片（2026-12-04，version 1.10.105）

> 场景：游戏里的提示图标是 UI prefab（层+动画+粒子），不是静态图。
> 需求：在网页端"行为等价"复刻。核心结论——**参数齐了就能精确复刻，不要预设"只能近似"**。

### 先别急着说"做不到"（本轮教训）
用户质疑"既然解读出机制，为什么 CSS 无法完全还原"——用户是对的。
先解析 ParticleSystem 全部参数再判断：
```
用 UnityPy 读 ParticleSystem 的大写模块字段：
  InitialModule / EmissionModule / ShapeModule / ColorModule / SizeModule / lengthInSec / looping
  （小写字段名 startLifetime 等是 InitialModule 的属性，直接 getattr(ps,'startLifetime') 恒 None）
坑：ShapeModule.radius 是 MultiModeParameter 对象，float() 会抛 ⇒ 取 .value 再转
坑：UnityPy 生成的类是 __slots__ 风格，没 __dict__ ⇒ 用 dir()+getattr，别用 __dict__
```
结论：这些粒子**无噪声/碰撞/力场**（模块全 disabled），只有 burst 数量 + size/color
over lifetime 曲线 ⇒ 属于"给定输入可逐帧重算"型，网页端能行为等价复刻。

### prefab → JSON 导出（scripts/diag/export_l2dui_prefabs.py 为范本）
必须导出四件套：
```
① GameObject + RectTransform（anchorMin/Max, anchoredPosition, sizeDelta, pivot, localScale）
② Image.m_Sprite → 贴图名：
   ⚠️ 关键坑：m_Sprite 是 **Sprite pathID**（在 atlas AB 里），
      而散图映射表按 **Texture2D pathID** 索引 ⇒ 两级映射：
      Sprite pathID → Sprite.m_Name → atlas[贴图名]
      直接拿 Sprite pathID 查 atlas 恒空（本轮踩过）
③ AnimationClip 曲线：path（绑定目标，如 "Image/Image_3"）+ attribute（m_SizeDelta.y 等）+ keyframe
④ ParticleSystem：duration/burstCount/sizeOverLifetime/colorOverLifetime
```

### 网页端播放器（行为等价，非近似）
```
- 层：按 RectTransform.anchoredPosition 绝对定位 <img>
  ⚠️ Unity y 向上、屏幕 y 向下 ⇒ ap.y 取反
  sizeDelta 决定层宽高；sprite name → ./l2dui/<name>.png
- 动画：requestAnimationFrame 按 keyframe 线性插值
  m_Alpha / m_Color.a → opacity；m_SizeDelta.y → scaleY（相对 baseH）
- 时间：t = (performance.now()/1000) % cycle（keyframe 时间是秒）
- 粒子：按 burstCount + sizeOverLifetime 生成 DOM 粒子（本轮未接，参数已备）
```

### 关键判据（读载荷，不读标签）
```
① 图标全部 prefab 化：querySelectorAll('.l2ico-prefab').length === iconCount
   且旧散图 .l2ico 数量 === 0
② 层构成与导出一致：首个 l2dui 应有 8 层（A.png + C×多条 + D.png）
③ 动画在跑：连续 3 次取样层的 opacity / scaleY 必须**不同**
   （本轮 A.png 0.87→0.93→0.98、C.png scaleY 0.52→0.97→0.45）
④ Position 精确：A=0px、C=+39.6/-38.5px、D=-0.7px（RectTransform 映射）
⑤ 窗口必须 visible + rAF 正常（§30/§33），否则动画取样恒相同是假阴性
```

### 数据文件位置
导出产物在 Output/（gitignore，可再生）；**导出脚本必须入库**，
否则换机器后无重建路径（回退成静态散图）。加载处加 fetch 失败回退，
但要有出口能读出"prefab 数据是否到齐"。
### §34 补充：粒子接入（2026-12-04）
```
粒子贴图来源链：ParticleSystemRenderer.m_Materials[0] → Material →
  m_SavedProperties.m_TexEnvs 是 [(key, UnityTexEnv)] 元组（不是 dict！）
  key='_MainTex' 的 m_Texture.m_PathID → atlas 贴图（本例 A1.png）
发射器位置：ParticleSystem.m_GameObject → GameObject → RectTransform.anchoredPosition
导出时必须把粒子和它的 GameObject/位置关联，否则网页端不知道往哪发射。

DOM 粒子播放（无物理系统时的确定性做法）：
- 每组一个 slot，按 emitterPos 摆位（y 取反）
- burstCount 个 <img>，Circle 发射器按角度均分
- 逐帧按 alphaKeys / sizeOverLifetime 线性插值 opacity/size
- loop 组按 duration 取模重新爆发，非 loop 播完清空
判据：连续两次取样粒子的 opacity/size/位置必须不同（读 DOM style，不读标签）。
```

### §34 补充 2：入场动画 vs 循环动画 + 数字标签的真源顺序（2026-12-04）
```
坑1：AnimationClip 名字带 "_in"（anim_L2D_in）⇒ 是入场动画，播一次即停，
     不要按 (now)%cycle 无限循环。真源 createDrags 里 prefab 创建时播一次。
     实现：el.__animT0 记录首次出现时刻，_t=min(now-__animT0, lastKeyTime) 钳终值。
     只有 ParticleSystem 的 loop 组才持续循环。
坑2：UI 上的数字标签（如光球上的 19/20/21）来自真源 createDrags 的
     setText("Image/Text", uv3)，uv3 = 遍历序号 slot4。
     序号 = GetDragBounds 里"有 drawable 的 ship_l2d 行"的顺序（按 shipL2dId），
     不是 Object.keys(iconMap) 的字母序，也不是 draw 名里的数字。
     必须先等配置表（KEY2ROWS_CACHE）就绪再建 UI，否则兜底成字母序 ⇒ 编号错。
坑3：验证"代码改了但没生效"时，先 Network.setCacheDisabled + URL 时间戳；
     浏览器缓存旧 index.html 会造成数字标签数=0 等假象。
```

### §34 补充 3：什么时候该删而不是继续修（2026-12-04，v1.10.108）
```
信号：同一个视觉功能连续 3 轮以上「位置/大小/形态都不对」，每轮都只是局部修正。
本轮光球（§630-§633）就是典型：数字对了、顺序对了、动画对了，但几何始终差一截。

根因诊断法：回到设置属性的那一行，看清 **设在哪个 Transform 上**。
l2dboundsui.lua:103-104
    slot0._dragsUI[slot9].position / .sizeDelta = 包围盒中心 / 包围盒尺寸-10
  `_dragsUI[slot9]` 是 Instantiate(bounds_tpl) 得到的**容器**；
  光球 prefab 是它的子对象（L139 SetParent），另有 GetOffset/GetScale（L189-218）。
  ⇒ 把容器尺寸当光球尺寸，几何永远对不上。这类"层级错位"靠调系数修不好。

删的决定性依据（不是"修不动"）：
  ① 功能对用户已无价值（用户主动裁定不要）
  ② 参考实现 SIREN 默认根本不显示（hints/index.js L127/L144 visible=false，
     且只画 radius 9 半透明圆点，不加载 prefab）
  ⇒ 删掉即"对齐"，不需要替代实现。

删除时的安全边界（本轮实测有效）：
  · 按「块注释首行 + 块尾特征」双重校验行号再删，别只按行号硬删
  · 从后往前删，避免行号漂移
  · DOM overlay 类功能（pointer-events:none、不进 PIXI）删除**不影响渲染与交互**，
    删完验证：模型 visible/alpha/scale/bounds、bootErr、按钮数、动作数
  · 数据/脚本一起删，但先扫「谁引用了它」——包括审计脚本里的**声明字典**
    （不是 import，但删了数据就成悬空条目）
```

## §35. motion3 曲线必须按 Target 分组排序，否则切换点之后的曲线全部失效（2026-12-04，version 1.10.109）

> **这是本技能里最隐蔽的一个缺口**：动作看起来在播、参数在动、结构校验全绿，
> 但**部分部件纹丝不动**，而且和"模型本身没这个部件"极难区分。

### 机制（来自 SIREN `l2d/motion/patches.js:13-40` 原文）

```
内核求值循环按曲线类型顺序遍历（Model→Parameter→PartOpacity 三段各一个循环），
遇类型切换即停。曲线数组里目标混排时，其后所有同型曲线整体失去求值。
```

举例 `Model + Parameter + PartOpacity` 混排：
```
[Model, Model, Parameter, Parameter, ..., Model, Parameter, PartOpacity]
                                    ↑ 再次遇到 Model ⇒ 之后的 Parameter/PartOpacity 全部不参与求值
```

### 全库实测规模（碧蓝 8270 个 motion3）

```
未按 Target 排序:     1808 (21.9%)
受影响模型:           167 / 264
其中 idle 类未排序:   79 个模型   ← 待机时就在丢曲线
最严重: gaoxiong_7 88 个 / gezi_2 57 个 / kebensi_2 49 个
组合分布: Model+Parameter 705
          Model+Parameter+PartOpacity 1037   ← PartOpacity 全在末尾，切换后全丢
          Parameter+PartOpacity 66
```

### 症状辨识（与其他故障的区分）

| 现象 | 是不是本缺口 |
|---|---|
| 动作在播、`state.currentGroup` 正常、参数有变化 | ✅ 可能，且**只有部分**部件不动 |
| 整只模型不动 | ❌ 不是（查动作是否真的播、breath 是否覆盖） |
| 某部件"消失了" | ✅ 高度可疑（PartOpacity 曲线被丢 → 不透明度停在默认） |
| 换装/显隐类功能失灵 | ✅ PartOpacity 是重灾区 |

### 修法（运行期兜底，三行核心）

```js
const TARGET_ORDER={Model:0,Parameter:1,PartOpacity:2};
const normalizeCurveTargetOrder=(data)=>{
  const curves=data&&data.Curves;
  if(!curves||!curves.length) return data;
  let lastRank=-1, needSort=false;
  for(const c of curves){
    const rank=TARGET_ORDER[c.Target]!==undefined?TARGET_ORDER[c.Target]:TARGET_ORDER.Parameter;
    if(rank<lastRank){ needSort=true; break; }
    lastRank=rank;
  }
  if(!needSort) return data;                     // 已分组 ⇒ 原样返回，不动数据
  const sorted=[...curves].sort((a,b)=>rank(a)-rank(b));
  data.Curves=sorted;
  if(Array.isArray(data.Meta&&data.Meta.Curves)) data.Meta.Curves=sorted;   // ⚠️ 镜像必须同步
  return data;
};
// 必须在交给 vendor 解析**之前**，即包在 createMotion 外层
const orig = mm.createMotion.bind(mm);
mm.createMotion=(json,g,d)=>orig(normalizeCurveTargetOrder(json), g, d);
```

⚠️ **`Meta.Curves` 是 `Curves` 的镜像数组**，只改一个会导致同一份文件里两张表不一致。

### 判据（必须读载荷，不能只读"函数被调用"）

```
① 计数出口：window.__l2CurveReorderCount() —— 首次加载未排序动作时 +1
② 按需触发：播"已知未排序"的动作 → 计数增加
            播"已知已排序"的动作 → 计数不变（阴性对照，证明不是每次都动）
③ 窗口 visible + rAF > 60/1.5s —— 否则 rAF 节流会让一切取样相同（§30）
④ state.currentGroup 确认动作真的在播（不是"以为在播"）
```

### 根治方向
运行期排序只是兜底（每次加载都要扫一遍数组）。**导出侧就排好序**才是根治：
在生成 motion3.json 时按 `Model→Parameter→PartOpacity` 分组写出。

### 顺带：一套可复用的"结构审计"手法
这个缺口能查出来，靠的是**不看代码、只看数据**：
```
扫全库 motion3 的 Curves 数组 → 检查 Target 秩单调性 → 统计违规文件与模型
```
同类可查的还有：曲线 Id 是否存在、Segments 长度与 op 是否自洽、
KeyCount 与数组长度是否匹配。**数据层审计往往比读代码更快发现系统性缺陷。**

---

## §36. 跨动作状态 state/carry：判据是「参数特性」而非「clip 内容」（2026-12-04）

### 问题
动作播完回待机，本应保留的状态（图层开关、道具摊开、整体位移）被复位掉；
或反过来，把每帧姿态量当状态钉死，导致画面僵住。

### 两个表要分清（SIREN `scripts/extract/motion.js:413-437`）

```
state（开关型，逐 clip 判）：
  moc 默认值贴 0/±1（容差 0.02）
  且 该 clip 全部采样值贴 0/±1（容差 0.02）
     或 首末贴 0/±1、全程不越量程、量程宽 ≤1.25（带过冲的开关）
  ⇒ state[pid] = [首值, 末值]
  ⚠️ 首末均为 0 也必须记（[0,0]）—— 那是有向图的回零边

carry（连续型）：
  state 不成立时，首值或末值残留非零（|v| > 1e-4）
  ⇒ carry[pid] = [首值, 末值]
```

跨 clip 聚合（`runtime.js:25-36`）：

```js
statePids   = { pid | 某 clip 的 state 表里该 pid 起播值 !== 0 }
carryPids   = { pid | 出现在任 clip 的 carry 表 }
preservePids = statePids ∪ carryPids      // ← 复位豁免全集
```

**复位豁免**（`beginSmoothReset`）：换动作时所有参数回 moc 默认，**跳过 `preservePids`**。

### 三个必踩的坑

```
① 只收 Target=='Parameter'，漏掉 PartOpacity
   SIREN 对「全部绑定」跑同一套判定（bindings 里既有 Parameters/ 也有 Parts/）。
   漏掉 PartOpacity ⇒ statePids 只剩 27%。

② 给「全采样值贴 0/1」再加「量程宽度 > 1.25 就排除」
   宽量程参数（span 60 的 Param31 / 面量程的 Hair_physics2）在 SIREN 里
   **确实归 state 表**（采样值恰好都贴 0/1），但起播值恒为 0
   ⇒ 跨 clip 聚合时进不了 statePids，对运行时无影响。
   量程保护加在第一级反而把分类搞乱（实测差 202 个参数）。

③ 直接用「起播值归一化 > 阈值」判 state，跳过第一级分类
   这会把「开关判定不成立 ⇒ 应归 carry」的参数，凭"起播值显著"收进 state。
   正确做法是**两级分开**：
     第一级（逐 clip）：这条曲线像不像开关 → state 表 or carry 表
     第二级（跨 clip）：state 表里起播 != 0 → statePids
```

### 判据（对 SIREN interaction.json 逐项比，必须三项全 100%）

```
state 表 / statePids / carry 三个集合分别比对，交集 == 并集
本项目实测 feiteliekaer_4: 681/681, 290/290, 272/272
```

### 接入前端
把 `carry` 的并集并入复位豁免集合（**不要**并入门控集合，见 §37）。

---

## §37. 参数前置门控 gatedPids：推导时必须排除每帧动画参数（2026-12-04）

### 机制
动作的 `state` 表里**起播值 = 1** 的参数表示"我需要这个图层/道具已经摊开"。
播放前若该参数协议态 ≠ 1，点击不响应。

### 推导（SIREN `runtime.js:54-65`，三步，顺序不能变）

```
① 存在 clip: state[pid] = [start, end] 且 end === 1 且 start !== 1  ⇒ 候选
② moc 默认值 === 1 的 statePids 也加入
③ 统一剔除 moc 默认值 !== 1 的
```

第 ③ 步理由：「默认值给不出的 '=1 起播' 是动作自己驱动的姿态，不是前置 ——
曲线起播即把它带到位，循环 idle 的回收段再把结束值吸收回去；
按前置处理会让该分支永远不可达。」

### 🔴 致命坑：不排除每帧动画参数

```
照搬后果：ParamEyeLOpen / ParamEyeROpen 被当门控前置（moc 默认 1）
且 idle / idle1 / idle10 ... 上百个 clip 全部带门控
⇒ eyeBlink 每帧把眼睛拉到 0 ⇒ 理论上眨一次眼就锁死所有待机动作
```

**为什么 SIREN 中招**：判据只看「moc 默认 == 1 且某 clip 里 end==1 && start!=1」，
不排除每帧姿态参数。眼睛/口型/头部角度恰好满足：默认 1、某些 clip 里从 0 收到 1。

**排除表**（与 `infer_state_params.py` 的 NEVER 表同源）：

```
ParamEyeLOpen, ParamEyeROpen, ParamEyeBallX, ParamEyeBallY,
ParamAngleX, ParamAngleY, ParamAngleZ, ParamMouthOpenY, ParamMouthForm,
ParamBreath, ParamBodyAngleX, ParamBodyAngleY, ParamBodyAngleZ,
ParamHairFront, ParamHairBack, ParamHairSide,
ParamEyeLSmile, ParamEyeRSmile
```

**双保险**：数据侧（构建脚本）剔一遍，前端再剔一遍。
实测：feiteliekaer_4 门控参数 6 → 2，全库 2468 → 1942。

### 与真源的关系（重要）
`gatedPids` 是**启发式**，真源里没有对应机制。真源的前置是
`action_trigger.num`（逐行显式配置）。

⇒ 两者不冲突（判的对象不同）：
- `num` 判「这一下点击该不该生效」（逐行）
- `gatedPids` 判「这个动作在当前状态下该不该播」（逐 clip）

### 与「播放中不响应」也不是一回事
后者是 `canPlay` 里的 `if (!(pending===null || pendingIdle)) return false`，
或真源 `live2dpainting.lua:240 if not isPlaying or slot2 then`。
那是**无条件**的时间窗门控，与参数值无关。

---

## §38. 点击门控有三层，别把它们合并成一层（2026-12-04）

真源里是**不同位置、各管一层**，合并会丢语义：

| 层 | 真源 | 判据 | 是否无条件 |
|---|---|---|---|
| ① 播放中必须等 | `live2dpainting.lua:240` `if not isPlaying or slot2` | 当前组 ∈ {空, idle, login} | ✅ 无条件 |
| ② 拖拽层 ignore_action | `live2ddrag.lua:48/235-238` `ignoreAction and l2dIsPlaying` | `ignore_action===1` 且非 idle 在播 | ⚠️ 有条件 |
| ③ 参数区间 num | `live2ddrag.lua:1401-1440` + `:1281-1314` | `num[0] < v <= num[1]`（type12）<br>`num[0] <= v < num[1]`（type11） | ⚠️ 逐行配置 |

**① 判据不能写成 `mm.state.isPlaying`** —— 它在 idle 循环里恒 true；
要写「当前组 ∈ {空, idle, login}」。

**③ 的两个区间开闭方向相反**（type12 左开右闭，type11 左闭右开），不能统一。

**type=12 的区间不满足 ≠ 拦**：该行规则**不适用**，不影响放行。
必须逐行判，不能把全库的 ignore 无条件并成一个大集合。

### 🔴 门控必须放在 `play()` 入口，不能放 `fireTrigger`（2026-12-04 实测）

```
TouchHead / TouchBody / TouchSpecial 这三个区在 ship_l2d.json 里根本没有条目
⇒ 它们在点击路径里用 play(hit) 直连（真源 SDK 契约：标准身体分区不靠配置表）
⇒ 加在 fireTrigger 的门控对这三个区完全无效
```
`play()` 是所有动作播放的唯一汇聚点 ⇒ 放这里才覆盖全部路径。

### 🔴 判「在播」不能手写待机组集合
本页（碧蓝项目）有 32 个待机组（`idle / idle1 / idle16 / idle50 …`）。
手写 `{idle, login}` 会把 `idle16` 等变体误判成"在播" ⇒ **停在变体上所有点击全失效**。
用 `/^idle\d*$/` 正则 + `main`/`home` 豁免（即项目里的 `isPlayingNonIdle`）。

### 🔴 「动作完整性」不要挂进「游戏限制」开关
「动作播到一半被打断」是**坏掉**（画面会跳），不是"更自由"，必须永远拦。
游戏模式开关该管的只有真源那些"不自由限制"（冷却 / 互斥 / 反应门控 / ignore_react）。

### 内部强制路径要豁免
`play()` 的第二参就是 MotionPriority（`MP.FORCE=3`）。
开场 login / 恢复存档 / 动作链都走 FORCE（真源 `slot2=force` 同义）。
判据里必须 `pr===MP.FORCE` 放行，否则开场动作起不来。

### 🔴 批量资产的「全库体检」优先于逐个修（2026-12-04 实战）

连续几轮「用户报一个、我查一个」之后发现自己一直在打地鼠。真正有效的做法是
**先建一道全量体检，让问题自己浮出来**，再按影响面排序修。

本项目的成品：7 道检查 / 264 模型 / 离线约 2 分钟，error 从 143 降到 0。

**可复用的检查项设计**（换任何数据驱动的前端资产都能套）：

| 类型 | 通用判据 |
|---|---|
| 配置对齐 | 权威表的外键链 ↔ 导出产物行 id（**必须用外键，不能用聚合 id**） |
| 可达性 | 磁盘产物 − (所有入口引用 ∪ 隐式入口)，差集就是「存在但点不到」 |
| 量程/默认值 | 与引擎元数据逐值比对，报不自洽而非缺失 |
| 污染 | 「实时写入型」字段不得出现在「跨状态保留」集合里 |

### 🔴 判据必须双向：已知阳性 + 已知阴性都要能给出正确结论

本轮体检初版报了 143 个 error，逐个核对后发现**其中 138 个是判据自己错**：

`
① A 用 ship_skin_id 分组 → 两个 painting 共享同一 skin_id，一个被判「缺 35 行」
   正解：用皮肤表 ship_l2d_id（外键），不用聚合 id
② _hx 派生变体无特殊处理 → 皮肤表查不到 ⇒ 兜底判据反而更严
   正解：_hx 回退到母版 lid
③ F 要求「曲线两端要变化」→ 但标定根本不读曲线，读的是 core 顶点
   反例：已知能拖的参数与报错参数，曲线形态完全相同 ⇒ 零区分力
④ B 判「配置指向的动作磁盘缺失」为 error → 实际是游戏侧没下发，与游戏一致
`

**共同模式**：只看过一种情况就下判断。凡是判据，都要问一句
「**已知好的样本，它会通过吗？已知坏的样本，它会失败吗？**」两条缺一，判据就没有区分力。

### 🔴 「内核行为」类假设必须做 A/B 实验否证，不能凭推测写进判据

本轮我写了一条「Cubism 内核遇 Target 切换即停」，并据此报了 167 个模型的 warn。
**那句话没有任何源码或文档依据，是凭感觉写的。**

A/B 实验设计（磁盘层，不改运行时）：
`
① 挑一个「乱序点之后还有大量参数」的动作（1086 条曲线，乱序点后 772 条 Parameter）
② 原文件复制一份 → 按 Model→Parameter→PartOpacity 重排
③ 把排序版注册成独立动作组（改 model3.json 的 Motions）
④ A/B 各播一次，同窗口密集采样（连采 9 次 × 0.12s，覆盖播放窗口）
⑤ 还原所有改动

结果：乱序版 307 个参数变化，排序版 305 个 ⇒ **内核不依赖排序**
`

**判据模板**：
- A 不动、B 动 ⇒ 假设成立
- A、B 都动（差异 < 5%）⇒ 假设被否证
- 两者都不动 ⇒ **实验无效**（不是假设成立），先查节流/加载

⚠️ 采样必须落在播放窗口内。本轮第一版「110 个动作全部不动」就是采样落在回落之后，
第二版改成连采 9 次才看到真实数据。

### 🔴 motion3 的 Curves **必须**按 Target 排序（Model→Parameter→PartOpacity）

**官方源码是唯一权威**（CubismWebFramework/src/motion/cubismmotion.ts L450-480）：

`	s
for (c = 0; c < curveCount && curves[c].type == Target_Model; ++c) { ... }
for (;    c < curveCount && curves[c].type == Target_Parameter; ++c) { ... }   // c 不重置
for (;    c < curveCount && curves[c].type == Target_PartOpacity; ++c) { ... } // c 不重置
`

三个循环**共用游标 c，以 type 匹配为继续条件** ⇒ 遇到类型切换立即终止，
其后的同型曲线全部失去求值。不排序不会报错，只会「动作在播但画面少动了」。

**全库规模**（8270 个 motion3）：未排序 1808 个（21.9%），
丢弃曲线 289508 / 523922（**55.3%**），其中 Parameter 占 257251。

**修法**：导出时稳定排序一次，运行时零成本。
`python
_TARGET_RANK = {"Model": 0, "Parameter": 1, "PartOpacity": 2}
curves.sort(key=lambda c: _TARGET_RANK.get(c.get("Target"), 1))  # Python sort 稳定
`

### 🔴 二值判据（「有没有变化」）会掩盖定量损失

本轮我做过一次 A/B 实验，判据是「变化参数数 > 0」，结论是「排序无害，可降为 info」。
**这个结论是错的**：

`
乱序版 变化 307 个参数   ← 判据给绿
排序版 变化 305 个参数
`

真相：乱序版仍有 312 条曲线被求值（33 Parameter + 279 PartOpacity），
所以「有变化」成立，但它**丢了 772 条 Parameter**。我看到了「动」，没看到「少动了」。

**正确判据**：直接按官方循环语义模拟，算「**预期被求值的曲线是否全部被求值**」：

`python
seq = [c['Target'] for c in curves]
c = m = p = o = 0
while c < len(seq) and seq[c] == 'Model': m += 1; c += 1
while c < len(seq) and seq[c] == 'Parameter': p += 1; c += 1
while c < len(seq) and seq[c] == 'PartOpacity': o += 1; c += 1
lost = len(seq) - (m + p + o)     # > 0 就是真损失
`

**通则**：凡是「有没有变化」这种二值判据，都要再问一句
**「变化量对得上吗？预期该变的东西全都变了吗？」**

### 🔴 重跑后文件「变小」先查设计性跳过，别当回退

全库重跑后有文件曲线数减少（如 1086 → 1077），我一度以为丢了数据。查证后全部是正确行为：

| 现象 | 真实原因 |
|---|---|
| 少几条 Parameter 曲线 | 进了 CONST_SKIP_PARAMS（跨动作状态参数不写定值，防「穿丝袜→播动作变光腿」） |
| 少 Model/Opacity | 该参数不在 moc3 	argets 里，从来提取不到 |
| 数值精度变长 | 旧文件被舍入过，新文件是 float32 原始精度 |
| FadeIn/OutTime 0→0.0 | 官方 motion3 恒为 0.0（硬切） |

### 🔴 自测锚点要跟着设计变更走

ButtHeart1 进 CONST_SKIP_PARAMS 后，以它为锚点的自测（ougen_8/idle/ButtHeart1 = const）
变成 got=None 报失败。**这不是数据坏了，是锚点过期**。
选新锚点时挑**物理形态等价且仍存在**的样本（ButtHeart2 / BoobHeart），并保留阴性对照。

### 🔴 「不是我们能修」必须先穷尽路径，且不能用产物证明产物

我曾把 3 个「配置引用的动作磁盘缺失」判为「游戏侧未下发，不是我们能修」。
**当时的证据是我们的 model3.json 里没有该组** —— 但那是我方产物，
等于「用自己写的东西证明自己不缺东西」，逻辑上不成立。

**正确顺序：逐条查证所有补齐路径，每条都要落到真源**

`
路径① 从 bundle 重提
  → 在 files/AssetBundles/<kind>/<model> 里枚举**全部** AnimationClip 名
  → 确认没有按资源拆分的子包（本例 264 个条目全是「一模型一 bundle」，无 dependencies 目录）
路径② 跨模型借用同名资源
  → 比「借用源参数集 ∩ 目标模型参数集」覆盖率
  → 实测只有 2%~37%（各模型参数名自成一套：Param10 / ArtMesh271_Skinning / …）
  → 覆盖不足时硬借 = 部位乱动，比「不播」更糟
路径③ 按配置合成
  → 检查配置里是否含轨迹/关键帧数据（多数只有「播哪个动作」的声明，无从合成）
`

三条都走不通，才能说「无法补齐」。且要在报告文案里**写清走不通的原因**，
否则下一个人（或下一轮的我）会重新查一遍。

### 🔴 区分「素材缺失」与「配置冗余」

同一个「动作磁盘缺失」有两类，处置完全不同：

`
参数在 moc3 里        → 素材缺失：动作本该属于这个模型，但我们没有素材
参数不在 moc3 里      → 配置冗余：这个动作本就不属于该模型，配置是从别处复制的
`

判据：读真源该行的 parameter，查 moc3_param_ranges.json 有没有它。
第一类判 warn（记着这笔账），第二类判 info（无需处理）。

### 🔴 「做不到」的结论必须落到真源的具体字段，间接推断不算

我曾用三条**间接推断**证明某个动作「无法补齐」：
① bundle 里枚举 AnimationClip 没有它 ② 跨模型参数覆盖只有 2~37% ③ 配置不含轨迹。
三条都对，但都不是直接证据。

**真正的答案在一个字段上**：读 bundle 的 `AnimatorController`，
看该 state 的 `m_BlendTreeConstantArray` 与 `m_NodeArray`：

```python
bt = state.m_BlendTreeConstantArray
nnode = len(bt[0].data.m_NodeArray) if bt else 0
```

```
正常动作 touch_idle1   : BlendTree=1, Node=1  -> 真有动作
空壳   touch_idle12    : BlendTree=0, Node=0  -> 游戏侧也是空的
```

**一条直接字段就能定论，三条间接推断仍然只是推测。**
凡是「我们这边没有 ⟹ 游戏那边也没有」这类跨边界结论，必须去对方的数据里取证。

⚠️ **读 bundle 必须先设 `UnityPy.config.FALLBACK_UNITY_VERSION`**（本项目 `2022.3.62f3`），
否则对无版本标记的 bundle 直接放弃解析、静默返回空结果 ——
**silent 退化成 unknown 是最容易漏的形态**，所以探针必须有 `unknown` 这一档显式报出来。

### 🔴 判据要分档，别把不同成因合并成一个 warn

同一现象（动作磁盘缺失）有不同成因，处置完全相反：

```
has_tree  -> error  我方提取漏了，必须补
empty     -> info   游戏侧空壳，与游戏一致，不用补
unknown   -> warn   读不到数据，人工核验
```

合并成一个 warn 的后果：真缺陷被淹没在噪音里，或假问题被当成待办反复琢磨。
**分档的检验方式**：人为制造一个 `has_tree` 但 clip 缺失的样本（如临时移走某个正常动作的
motion3），它必须落到 error —— 否则分档没有区分力。

### 🔴 「为了快而手搓单步」是批量管线事故的唯一成因

2026-12-05 实测踩到：全库重跑时我直接跑 `extract_motions.py --all` 省时间，
**绕过了上层管线**，漏掉后处理 `apply_motion_fades.py`
⇒ 1149/1149 个文件的 `Meta.FadeInTime/FadeOutTime` 被写成 0.0
⇒ 所有动作硬切，转场动画消失。

关键事实：**三个上层入口都正确调用了后处理**（`rebuild_live2d_full` / `bootstrap_rebuild` /
`update_pipeline`）。脚本没错，是「跳过流程」这个动作本身错了。

**判据**：动手前先问「有没有一个上层入口能一次做完？」
有就必须用它 —— 批量管线的价值不只是省事，更是**保证步骤不被漏掉**。
把步骤完整性从「系统保证」降级成「我的记性」，迟早失效。

真要单跑，先读该脚本顶部有没有「单跑会丢什么」的警告。

### 🔴 拿生产文件做否定对照是错的，应在内存里构造

验证「判据有没有区分力」时，我第一次的做法是「移走生产文件 → 改内容 → 还原」，
结果 `Move-Item` 顺序写错，把一个 `motion3.json` 删了、备份也丢了。

**正确做法：在内存里构造假数据，直接调检查函数**：

```python
ctx = {'anim_fades': 真源, 'motion_paths': {clip: 临时文件路径}}
ctx_bad = {...同上，但指向伪造了错误字段的临时文件...}
check_H_fades(model, ctx)      # 应该 0 个 issue
check_H_fades(model, ctx_bad)  # 应该报 error
```

零磁盘副作用，而且能精确控制「只破坏一个字段」。
`tempfile.mkdtemp()` 处理需要真实文件的情况，用完 `rmtree`。

### 🔴 参数累积（+= 类 listener）必须跨帧存活，否则只生效一次

「点一次有效、之后无效」是**生存期**问题，不是算术问题。

```
_listenerApplyFor 里 v = cur + val 算对了（含 getParameterValueByIndex(索引) 的修正）
但 execL.put 只活一帧：
  paramExec.commit 每帧清空 cells（"每帧重建，不复用上帧意图"）
而该参数若同时有 motion 曲线（本项目 touch_drag26 出现在 41 个动作里）
  ⇒ 下一帧曲线写回原样 ⇒ 累加被抹掉
```

真源 SIREN 用**持久对象字段** `parameterTargetValue`（`live2ddrag.lua:92`），
每帧朝它收敛。对应到本项目就是 `__l2DragTarget` 那张持久目标表
（`_initOvHold` 的消费段每帧读它）。

**判据**：连点 N 次必须逐次递增 `1→2→3`。只在最后读一次值**没有区分力**
——「只生效一次」与「累加到 3」在只读一次时都是非零。

### 🔴 函数级守卫会挡死旁路段 —— 守卫要放在段级

**实证（2026-12-05）**：
```js
const saveDragTargets=(cfg)=>{
  if(!cfg || !cfg.param) return false;   // ← 函数级守卫
  if(cfg.revert===-1 && ...) { ...主参数存档... }
  if(cfg.at && cfg.at.type===6) { ...连点下标... }
  if(cfg.relation && cfg.relation.xy) { ...relation 位移... }   // ← 被上面挡死
}
```
`TouchDrag11/12/20` 这类行 `parameter="empty"` 但**有 `relation.xy`**
⇒ 它们的 relation 存档**从未执行过**，实测 `save` 返回 `false`。

**真源结构**：`loadData` 是**三个平级 if**，各自只判自己需要的字段：
```lua
if revert == -1 and saveParameterFlag then ... end   -- 需要 id
if actionTrigger.type == CLICK_MANY then   ... end   -- 需要 id
if _relationFlag then                      ... end   -- 需要 id，不需要 param
```

**规则**：
```
函数里有多个互不依赖的段时，守卫必须放在段级。
函数开头只放「所有段都需要」的前置条件（如 !cfg）。
```

### 🔴 「用错常量」按常量名搜抓不到，只能逐函数比对条件

**实证（2026-12-05）**：`checkResetTriggerTime` 我们写 `_at.type===8`，
真源是 `DRAG_DOWN_ACTION = 3`（`DRAG_DOWN_TOUCH = 8` 是另一个常量）。

**为什么搜不到**：
```
audit_lua_constants.py 是「常量名 → 代码里的数字」
它命中 L6674/6882/7407 那些别处的 type===3 分支
⇒ 报「DRAG_DOWN_ACTION=3 已定位，数字正确」的绿灯
⇒ 但这里写成了 8，它管不到
```

**影响**：`type=3` 全库 14 行（4 行有 `last`）本应「按住可连按」，
因判据恒 false ⇒ 被 4 秒缺省冷却挡住。

**规则**：常量对照表只能证明「常量值没抄错」，
**证明不了「这个位置没用错常量」**。后者只能靠逐函数读真源原文 + 比对条件（对账表）。

### 🔴 跨重载验证必须在同一个 Tab 里 `Page.navigate`

**实证（2026-12-05）**：同一份代码，两个探针给出相反结论：
```
v3（每次 new Tab）：relKeysN=0   ← 假阴性（CDP 落到不同 profile，localStorage 隔离）
v4（同 Tab Page.navigate）：relKeysN=2, relLoaded=1   ← 真结果
```
⇒ 「键丢了」是自己造成的。**验证 localStorage 持久化必须同 Tab 重载。**

### 🔴 靠对账表（逐函数读原文 + 比对条件）才抓得到的缺陷类型

2026-12-05 一轮靠对账表抓出 3 个真缺陷，**全不是用户报的现象**：

| 缺陷 | 为什么别的方法抓不到 |
|---|---|
| 常量用错（`type===8` 应为 3） | 按常量名搜会命中别处，报绿灯 |
| 函数级守卫挡死旁路段 | 按字段名搜能搜到字段，但看不出守卫位置错 |
| TDZ + 早退让代码永不执行 | 代码存在、`typeof` 是 function，静态看一切正常 |

**共性**：这三类都是「代码存在、看着合理、运行时静默不走」。
⇒ **对账表的每一行都要真有「真源行号 + 我们的实现行号 + 验证方式」，
只写「已实现 ✅」等于没查。**

### 🔴 等待判据必须等「被测对象自己就绪」，不能等它的邻居

**本项目实证（2026-12-05，同一轮踩两次）**：

```
t+6s   __l2ModelRef        → function      ← 我拿它当"页面就绪"
t+10s  model               → ok
t+18s  __l2TargetSet 等    → function      ← 被测的语义层其实在这里才注册
```

⇒ 探针在 t+9s 开始测，读到「出口全 undefined」，判定「没注册」。
**实际是探针自己早了 9 秒。**

两个探针因此给出完全相反的结果（一次全 PASS、一次全 FAIL），
而代码一行没改。

**规则**：
```
等 __l2Xxx 就绪 ⇒ 直接 `typeof window.__l2Xxx === 'function'` 轮询
不要等 __l2ModelRef / 模型 / 页面 load 事件等"上游信号"
上游就绪 ≠ 下游就绪；两者可能差十几秒（本项目实测差 12 秒）
```

**为什么容易犯**：`__l2ModelRef` 看起来是最基础的出口，直觉上「它在就等于页面好了」。
但它只表示模型挂载完成，而业务层（语义层/联动层/存档层）是**后面各自注册**的。

**推广**：任何「等 A 就绪再测 B」的探针，判据都必须是 `typeof B`，不是 `typeof A`。

### 🔴 新建任何探针前，先过「判据三原则」

本项目历史上**大部分探针第一版都是失效的**，失效方式高度集中，只有三类：

| # | 原则 | 失效表现 | 隔离方法 |
|---|---|---|---|
| ① | **隔离时机** | 判据依赖点击时序，而点击有冷却 | 降为**纯函数级**穷举 |
| ② | **隔离噪声** | 被动画/呼吸污染，基线不可复现 | 加**阴性对照**（冻结组当分母） |
| ③ | **隔离框架** | 测到的是框架行为，不是自己那层 | **绕过框架自带钳制/缓存**测自己 |

#### ① 隔离时机：能与不能做行为级

**不能做行为级**（必须降为纯函数级）：
```
点击链路 —— 有 limit_time 冷却，第二次点击可能被拦
            ⇒ 基线连跑两遍都不同 ⇒ 任何「消融后行为变了」都不可信
实测：at.type（主分派器）用消融判，竟然判出「未被消费」
```

**做法**：抽出纯函数 → Python 侧逐字复刻真源公式 → 全参数空间穷举 → 与页面出口逐个比。
参考 `scripts/diag/audit_pure_functions.py`（`fixParameterTargetValue` 270 组全等价）。

#### ② 隔离噪声：必须有阴性对照

**反例（本项目真实踩过）**：
```
用「画面指纹变了」判「切台生效」
⇒ 呼吸动画每帧在变 ⇒ 4 个状态 4 个指纹，恒真
```

**做法**：同时间隔的**冻结组**当分母。
```
冻结组（只等不点）：全画面 1.94~2.90%，电视区 ~2%
切台组（点击后）  ：全画面 3.62~4.02%，电视区 30.51%
⇒ 15 倍差距才是判据；只看切台组数字没有区分力
```

#### ③ 隔离框架：测自己那层，不是框架的

**三重嵌套，必须逐层剥**：
```
① 正则审计 —— 命中的是「关键词出现在源码里」，不是「运行时被调用」
   反例：circle 在 L1910 命中，实际是 AudioContext 的单词
② Proxy 包对象 —— 只能抓**它包住的那个对象**
   反例：数据已从 rec 展平到 am，包 am 抓不到 am.at.x 的访问
③ Cubism Core setParameterValueById(pid, 4) 读回 3
   —— 那是**Core 的 moc3 钳制**，不是我们的钳制
   ⇒ 必须直写 _parameterValues 才能测出「我们自己有没有钳」
```

### 🔴 判断「我们有没有实现某机制」不能按真源字段名搜

本项目大量字段换了名字，按名搜会得出「零命中 ⇒ 未实现」的假阴性。

**实证（2026-12-05 一次批量核实）**：按真源字段名搜出 12 个「零命中」，
逐个读实现后 **9 个其实已完整实现**：

| 真源字段 | 我们的名字 | 按名搜 |
|---|---|---|
| `nextTriggerTime` | `_coolUntil` / `_coolTick` | 零命中 |
| `isTriggerAtion` | `_trigLock` | 零命中 |
| `limitTime` 缺省 4 | `L2D_DEFAULT_LIMIT` | 零命中 |
| `saveParameterFlag` | `save_parameter !== -1` | 零命中 |
| `reset_index_action` | `__l2ApplyResetIndexAction` | 部分命中 |

**正确做法**：给每个真源函数写**语义特征模式**（不是字段名），
命中后**读实现判断语义**，再定状态。参考 `scripts/diag/locate_pending_funcs.py`
+ `scripts/diag/verify_pending_funcs.py`。

**并且：状态必须落进 `docs/MECHANISM_PARITY.md`**，不许只在对话里说。

### 🔴 `uvN`/`slotN` 是反编译器槽位编号，不是变量名 —— 不能跨函数推广

反编译的 Lua 源码里到处是 `slot0`/`uv0`/`slot17`：

| 前缀 | 含义 |
|---|---|
| `slotN` | 函数内局部变量/寄存器，按 VM 栈槽位编号（`slot0` 通常是 self） |
| `uvN` | **当前闭包**捕获的外层 local（upvalue），按 upvalue 表**位置**编号 |

`uv` = upvalue。原名在编译成字节码时丢弃，反编译器只能按槽位起名。

**关键陷阱（实证）**：同一文件里 `uv0` 在不同闭包指向**不同**变量
```
onListenerEvent      slot16 == uv0  => parameterTargetValue + delta  （uv0 = kind 1）
updatePartsParameter slot2  == uv0  => 最近档                        （uv0 = 某 type 值）
```
=> **不能把「A 函数里 uv0=1」推广到 B 函数。**

**处理原则**：
1. `uvN` 参与**数值比较**（`x == uv0`）时，先假设**不可知**
2. 能靠**语义反推**的才用（如 `== uv0 => 加不是赋值 => 必是 kind 1`）
3. 反推不出的，**按真源的分支兜底语义实现**（如「落不进任何分支 => 不做该动作」），
   **不要按分支位置猜数值**

**为什么「猜」比「不实现」危险**：猜错时若该分支当天 0 行命中，程序跑得通、无报错，
一旦数据变化就**静默走错**。不实现至少有真源依据（第 3 条兜底语义）。

**查证优先级**（`uv` 真值的所有可行路径，按成本）：
```
1. 语义反推（0 成本，能定才定）
2. 反编译 Lua 字节码 .luac（本地仓库通常只有反编译源码，没有字节码）
3. Il2CppDumper（只覆盖 C#，Lua 层看不到）
4. 网络搜（社区只做资源提取，不做交互逻辑逆向 —— 实测 6 组查询 4 平台全空）
```

### 🔴 权威常量表在 live2dpainting.lua，用它反查代码里的魔法数字

`live2dpainting.lua` L44-66 是**权威常量表**（不是丢变量的地方）：
```
DRAG_TIME_ACTION=1 ... DRAG_GAME_XIAQI_RESULT=16
ON_ACTION_PLAY=1 ... ON_ACTION_DRAG_TRIGGER=7
```
工具 `scripts/diag/audit_lua_constants.py` **从 Lua 源码自动读表**（不硬编码），
再在代码里定位每个 type 数字的用法并比对。

⚠️ 「未定位」不等于「没实现」：很多常量走的是**字段路径**而非 type 数字分支
（如 `relation_parameter` 不按 type 数字分派），或数据里 0 行（如 `type=14`）。
逐个核实后再判，别把「未定位」当缺陷报。

### 🔴 累加基准必须读「持久目标值」，不是 core 现值；且 Cubism setter 会钳量程

现象：累加到某个值就饱和（如 	ouch_drag27 卡在 3/4），画面停在最后一档。

**两层原因，都要修：**

**① 基准读错了量。** 真源 live2ddrag.lua:147-148：
`lua
slot20 = slot0.parameterTargetValue + slot18   -- ★ parameterTargetValue（持久字段）
`
parameterTargetValue 只在 setTargetValue 时变，**不受 core 的 moc3 钳制影响**。
若读 core.getParameterValueByIndex(i) 当基准 ⇒ core 被钳在 moc3 上界 ⇒
每次读回同一个值 ⇒ 3+1=4 恒成立 ⇒ 累加饱和。
⇒ 基准要取持久目标表（本项目 window.__l2DragTarget[tgt]）。

**② Cubism Web 的 setter 会按 moc3 量程钳制，游戏不会。**
`
core.setParameterValueById('touch_drag27', 4) → 读回 3    ← Core 钳
core._parameterValues[idx] = 4                → 读回 4    ← 直写绕过
`
两处独立印证（docs/azurlane.md §12 + SIREN README L63）：
> 参数写入**不做量程钳制**：游戏把曲线原值直写核心参数数组，
> 越出 moc3 量程的值是**合法姿态**——内核关键形态求值对越界值有独立落点。

⇒ 裁决出口的落笔要直写 _parameterValues（保留 setter 兜底）；
只改自己的裁决出口，不动物理/眨眼/口型。

**判据**：改完 	arget 应能涨过 moc3 上界（到 config range 上界），
而 core 仍停在 moc3 上界 —— 两者分离才是对的。

⚠️ **别凭现象反推机制**：我曾在「config range 宽于 moc3」时给 _relFix 加 moc3 钳制，
方向完全反了（文档明写不钳位）。改行为前先翻真源文档。

### 🔴 SIREN 是实现参考，不是判据来源

实证（2026-12-05，feiteliekaer_4/idle1 电视换台）：
SIREN 在参数为 1 时点「左」**无反应**，而游戏有反应（1→3→2 回绕）。
⇒ SIREN 对游戏有自己的取舍与简化。

**判据优先级：真源 Lua > 游戏实测 > SIREN。**
SIREN 适合回答「这个机制大致怎么组织」「字段语义是什么」，
不适合回答「这个行为在游戏里到底是什么」。

### 🔴 点击后的 listener 广播是**无条件**的（对齐 SIREN notice 契约）

现象：某区「只能点一次」，参数停在 1 不动。

真源（SIREN machineTrigger.js L51-56）：
`js
const applied = await m.applyTrigger();       // 有无 action 都调
if (applied && at.type !== 6)
  m.orch.notice(2, { draw_able_name: m.drawAbleName });   // ★ 无条件扇出
`
orchestrator.notice = or (const m of machines) m.onListenerEvent(type, data)
⇒ **该区自己 + 所有其它机器**都收到 DRAG_CLICK(2)，载荷是被点分区名。

⇒ 广播**不依赖该区有没有 action**。circle/target 这类纯开关区（applyTrigger 的
else 分支：只 setTargetValue，不播动作）**同样要广播**。

**我们踩的坑**：把 circle 区并进自建的 STATE_TOGGLES（SIREN 没有这个概念），
	oggleState 后直接 
eturn，短路掉后面的广播 ⇒ listener 永不触发。
修法：**先做效果、再广播、最后 return**，顺序不能反（SIREN 是 applyTrigger 完成才 notice）。

判据（必须读载荷）：连点 N 次，listener 累加计数必须单调增长（如 2→4→6），
同时目标参数 1→2→3。只看一次点击有没有变，没有区分力。

⚠️ 嵌套字段审计：t 有 25 个子键（down/target/circle/num/time/focus…），
「t:r.at 有赋值」不等于内部子键被消费，必须逐子键查。
⚠️ 消融实验不适用于有点击冷却的被测对象（limit_time/click_cd 使基线不可复现），
那种情况要换「拿已知正确的实现逐行比」。

### 🔴 moc3 量程比配置表权威：两者冲突要取交集

```
feiteliekaer_4/touch_drag27「换台」
  配置 range = [-999, 999]     （ship_l2d_map.json，业务层写的，很宽）
  moc3 量程  = [0, 3]          （模型自带，正好 3 个电视画面）
```

只按配置钳 ⇒ 累加值涨到 4/5/6，而 moc3 里**没有任何 drawable 覆盖这些档位**
⇒ 画面停在最后一帧，表象「计数涨了但不切」。

修法：`fixL` 末尾叠一层 moc3 量程钳制，**放最后**因为要取交集
（配置是业务允许范围，moc3 是物理范围，物理后钳才不越界）。
数据源 `moc3_param_ranges.json`。**全库同类 19 行。**

⚠️ 另一个易漏点：**数据文件在盘上 ≠ 前端在用**。本项目一次就发现三个
（`moc3_param_ranges` / `motion_pool` / `face_slots`）都是「导出侧产出了、fetch 从没写过」。
盘点时应把「盘上有的数据文件」与「前端 fetch 的 URL」对账一遍。

### A/B 验证法（唯一能证明门控真生效的方式）
同一坐标、同一播放状态，只切换门控开关，观察 `currentGroup` 是否变化：

```
门控开：播放中点击 → 组不变
门控关：播放中点击 → 组变成回落目标（说明真的播完并回落了）
```

⚠️ 只在门控开的时候点一次、看到组没变，**不能算证据** —— 也可能是点击根本没命中。

## §39. 游戏有、但画廊刻意不启用的机制：默认关闭（2026-12-06，version 1.10.126）

**用户裁定**：这类机制先详细对齐真源，然后**默认关闭**；以后再发现同类，汇报后一律默认关闭。
权威清单见项目 `docs/INTENTIONAL_DISABLED_MECHANISMS.md`。本项目三个：
点空白播 `main_*`、放置 30 秒播 `main_*`、8 秒轮播池。

**标准五步（换项目通用）**：
1. **对齐真源完整触发链**——注意同名概念分散在多个场景类。本项目三次判定两次出错：
   先只看 `live2dpainting.lua:1016` 的 `idleActions`（助理场景死代码）误判"游戏无轮播"，
   其实主界面轮播在 `view/newmain/view/painting/mainbasepainting.lua:246-270`
   （`Timer.New(...,30,1,true)` + `CollectIdleEvents` 事件池 mail/mission/main_* + 台词）。
   **按单一关键词 grep 必漏分散场景**，要先列场景类再逐个读。
2. **写清差异**：真源触发/周期/池口径 vs 我们实现，逐条列，不模糊成"都差不多"。
3. **默认关闭**：加单一 flag 守卫 `if(!window.__l2EnableXxx) return`，放在**真实执行路径开头**
   （不是注释里）；flag 全文件不得有写入点，否则"默认关闭"是假的。
4. **保留消融开关**：`window.__l2EnableXxx=true` 恢复原行为供回归；不删实现（保留对照性）。
   手动单次出口（如 `__l2PoolRotate`）可临时置 flag 绕过再恢复，保留人工能力。
5. **真接线判据**：实测默认不生效 + 开关打开后生效（两条缺一不可），且读**载荷**
   （实际 `currentGroup`/动作名随时间的变化），不读"flag 存在""函数被调用"。
   本项目 `verify_pool_auto_off.py`：默认 24s group 恒定 / 手动出口 idle→idle2 /
   设 flag 后 24s 出现 4 个不同组（有区分力，证明不是改死）。

**历史教训**：8 秒轮播池曾被双录像实证否证（每 8 秒一个 84.8‰ 尖峰 vs 游戏全程平滑不换动作）
并在 `8a5b782` 撤销过，后来 `fa1cbd4` 又恢复——恢复时未查撤销证据。
⇒ **加回任何"默认关闭机制"前，先 `git log -S '<符号>'` 查它是否被裁定过**，别让历史重演。


## §40. 巨型函数渐进拆分五步法（2026-12-06，version 1.10.127）

**触发**：某个 `async function` 长到几千上万行（本项目实测 `renderLive2D` = 16070 行、239 个内部函数），
改一处要读完整个函数，且反复出 TDZ/作用域/串值 bug。想对照模块化实现（如 SIREN `hitTest.js`）拆开。

**为什么不能一次拆完**：函数内几百个已验收机制共享闭包作用域，物理搬移必然改变可见性
⇒ 大规模回归。本项目有「patch 脚本误删 3683 行」的前车之鉴。

### 五步

1. **括号计数测真实边界**（不要按缩进猜）
   ```
   ⚠️ 不能用「顶格 }」判函数结束：函数内部大量顶格书写的 if{...} 闭合会被误认。
      本项目实测：按顶格 } 判 = 1077 行；括号计数 = 16070 行（后者才对）。
   ```
   扫描时忽略行注释 `//`、块注释 `/* */`、单双引号串、模板串，再计 `{`/`}` 深度归零处。

2. **零依赖块起手**
   先抽**纯函数**（无闭包、无 window、无 core）：如 `triIn(x,y,a,b,c)` / `triArea(a,b,c)`。
   建独立模块文件 + `<script src>` 引入 + **同步注册进 `deploy_gallery.py` 的 FILES**
   （漏注册 ⇒ 部署检查少一个文件，线上缺件而本地正常）。

3. **保留同名局部绑定（零改动关键）**
   ```js
   const triIn = (window.L2DHit && window.L2DHit.triIn) || (原内联实现);
   ```
   ⇒ 函数内 200+ 调用点**一行不改**；模块缺失自动回落，不因漏部署白屏。

4. **数值等价判据（拆分的核心证据）**
   - 随机采样 N 组输入，**模块版 vs 内联旧版**逐结果比对，要求零差异。
   - **采样里必须有命中**才证明等价性有区分力 ——
     全不命中的"零差异"是假绿（两个都返回 false 也算相同）。
     本项目实测 500 组里 42~52 组命中，才敢说等价成立。

5. **端到端判据（阴阳都要出现）**
   走页面真实出口验证整链：全画布扫描统计命中点数与分区分布，
   要求「命中点数 > 0 且 < 总采样」（全是 0 = 链断；全命中 = 判据无区分力）。

### ⚠️ 判据失效时先查坐标系，再怀疑产品

本项目首版端到端判据报"全画布零命中"，误以为拆分坏了。真实原因：
```
__L2_HIT(x,y)       吃【模型坐标】（内部直接与 drawable 顶点比较）
__l2LocalHitAll(cx,cy) 才做【屏幕→模型】转换
```
把屏幕坐标喂给 `__L2_HIT` ⇒ 坐标量级差几十倍 ⇒ 零命中。
**同类陷阱**：`toLocal` / `P2V` / `ppu` 每层都在改坐标系，喂之前先确认目标函数要哪一种。

### 后续扩容顺序（按依赖从少到多）
`纯几何(triIn/triArea)` → `几何构造(geomOf/visOf)` → `命中聚合(hitAll/hitAt)` → `带缓存的(dpIndexOf)`。
每步都走上面五步，每步独立提交 + 独立判据。

### 第二批实测补充（2026-12-06）：五函数整段迁移的三道判据

抽 `geomOf/visOf/hitAll/dpIndexOf/hitAt` 五个有状态函数时的关键差异（相对第一批纯函数）：

**① 依赖必须用 getter 注入，不能传值**
```
createHitTester({ getCore: ()=>core, getHitAreas: ()=>hitAreas, ... })
```
`core`/`hitAreas` 每次换模型重建，传值会让工厂持有**已销毁的旧对象**
——这正是「换肤后点击失效」这类 bug 的经典成因。

**② 静态逐行等价（比运行时更能证明"没改逻辑"）**
```
git show <拆分前commit>:gallery_src/index.html  # 取旧版
→ 抽函数体 → 剥注释/空行 → 归一化注入点 → 与模块版逐字比对
```
归一化**必须先压缩空白再替换**：`const core = getCore();` 带空格，
`constcore=getCore();` 匹配不上（本项目因此连报两次假 FAIL）。
判据分两档：`[PASS]` 逐字相同 / `[EQUIV]` 差异段全落在取数注入或括号层级。
工具 `scripts/diag/verify_hittest_static_equiv.py`。

**③ 不要「顺手删死代码」**
旧实现里 `if(!cands.length) return null;` 出现在前面已 return 之后，是死代码。
删掉语义等价，但**会让静态比对 FAIL**。
⇒ 保留 + 注释标明「冗余死代码，保留以维持逐字等价」。**判据强度优先于整洁**。

**④ 端到端判据要比"逐项数字"而非"通过与否"**
拆分前后各跑一次全画布扫描，要求**命中点数、分区数、每个分区的命中计数全部相同**
（本项目 163 点 / 8 分区 / TouchDrag19:8 / TouchIdle43:16）。
只比"都 PASS"无法发现系统性偏移；数字逐项对齐才能。
若某次数字不同，**先连续跑两次**：两次不同 = 动画相位波动（正常），
两次相同但都与基线不同 = 真回退。

### 第三批实测补充（2026-12-06）：无取数注入的内聚块可做到**逐字等价**

迁 `_coolTick/_coolBlocked/_coolMark/_coolRelease/_coolClear`（冷却+互斥锁）时发现：
这个块**只依赖 `sk.key`**，没有第二、三批那种"行数据两级回落"的多形态取数
⇒ 静态等价判据能做到 **5/5 逐字相同**（不是 EQUIV，是 PASS）。

**判据选择规律**（挑下一个可拆块时用）：
```
块内依赖只有「一个 getter」     ⇒ 静态可比到逐字相同（最强）
块内有「多形态取数/多级回落」   ⇒ 只能到 EQUIV（差异段需落白名单）
块内有「多处 window 副作用」    ⇒ 建议先拆副作用再拆逻辑
```

**⚠️ 探针调不存在的方法 ⇒ 先查出口暴露，别先怀疑实现**
`_coolClear` 原来只有 Blocked/Mark/Release 三个验收出口，**没有 Clear**。
探针调 `window.__l2CoolClear` 得 undefined（不抛错）⇒ 报「clear 后仍残留」假 FAIL。
修法：**补纯诊断出口**（与原三个同性质），不动逻辑。
⇒ 本项目的「出口缺失」已重复出现多次，探针报"功能没生效"时**第一步查出口在不在**。

**两道闸要分别验**（冷却模块的核心语义）：
真源是 ①冷却倒计时 ②动作进行中互斥锁，两者独立。
验收必须构造「倒计时已清但锁仍在 ⇒ 仍 blocked」这一步，
再用 release 后「放行」做阴性对照 —— 只测"blocked/不 blocked"无法区分是哪道闸在生效。

### 第四批实测补充（2026-12-06）：门控 —— 状态所有权不能分裂

迁 `_gateSets/_gateFor/_gateBlocked`（enable/ignore 白黑名单 + type=12 区间扩展门）时：

**① 外部写过的状态不许搬进模块**
`_gateEnable` / `_gateIgnore` 在 `stateApply` 里被写（页面侧 let）。
迁进模块就要两个写入源 ⇒ 必然打架。正确做法：**只注入 getter 供模块读**，
状态所有权留在原处。判据是「谁写」而不是「谁读」。

**② 整段替换前，先列出区间内的所有独立副作用块**
原页面在 `_gateBlocked` 之后有一段「一次性初始化 `__l2GateDbg`」的 try 块
（因为待机组不调 `_gateSets`，出口仍须无条件存在）。
它落在替换区间内被一起删掉 ⇒ 播待机动作前 `__l2GateDbg` 不存在
⇒ 验收支架判"未就绪"，看起来像拆分坏了。
⇒ **替换前把区间逐行扫一遍，有个 try/IIFE 就判断：迁移？保留？删？**

**③ `--before-commit` 必须指向「该块尚未被拆」的提交**
块拆完后，更晚的提交里会出现 `const _coolTick=_coolApi._coolTick` 这样的**绑定行**，
它比原函数体更早出现 ⇒ `extract_fn` 先匹配到绑定行 ⇒ 比对的是绑定行
⇒ 报一串莫名其妙的字符级 FAIL（本项目因此白调半小时）。
⇒ 提交序号（HEAD~N）不可靠，**按"这个块在哪一次提交被拆走"回推**。

**④ 模块导出名与页面侧保持完全一致（含 `_` 前缀）**
这样静态比对不需要名字映射表，少一层正则就少一类假 FAIL。
（本项目先试了「模块去前缀 + 脚本补前缀」，被 `_coolTick` 里含 `coolTick`
 导致二次加前缀弄坏，最后靠统一命名收敛。）

### 第五批实测补充（2026-12-06）：整段替换三件套

迁点击特效（`L2CLICKFX` + `l2ClickFxInit` + `l2ClickFxBurst` + `_bindClickFx`）时踩了三个坑，
合成一条硬规则：

**① `brace_end` 把注释里的 `{` 计入深度 ⇒ 结束行算错**
本项目注释里有大量 `{...}` 示例（如 `` `{enable: [...], ignore: [...]}` ``），
配对脚本若无视字符串/注释区，会把区间截断在错误位置 ⇒ **吃掉后续注释块的开头**。
症状：页面 `SyntaxError: Invalid or unexpected token`，而静态比对全绿。

**② 静态比对通过 ≠ 页面能跑**
静态等价只比对的函数文本，**不管上下文完整性**。
⇒ 替换后必须：`deploy_gallery.py` → 打开页面读 `window.__l2BootErr` → 确认 null。

**③ 行数差必须与预期一致**
本轮把 `let _heldMsForFire=0;`（一句声明）连同注释一起吞掉 ⇒
无语法错、无静态差异，但**功能丢失**（type=1 按住时长恒 0）。
⇒ 替换后算「旧行数 − 新行数」，与"预期删除的函数体行数"对不上就逐行 diff。

**第四件套：`<script src>` 标签与 FILES 必须成对**
`deploy_gallery.py` 的 FILES 注册了模块、文件也复制了，
但 index.html 没加 `<script src>` ⇒ 模块 `undefined`、页面抛"未加载"。
⇒ 新增模块时**三处都要改**：模块文件 / index.html 的 `<script>` / deploy FILES。

**整段替换 SOP（可直接照做）**：
```
1. 备份源码到 TEMP
2. 扫区间：列出所有独立语句/注释块，逐个决定 迁移/保留/删除
3. 替换（brace_end 只用于定位，实际删除按"起点..下一个顶层标记"）
4. 部署 + 读 __l2BootErr（必须 null）
5. 核对行数差 == 预期
6. 静态等价（--before-commit 指向该块未拆的提交）
7. 运行时阴阳判据
```

### 第七批实测补充（2026-12-06）：会写 core 的子系统也能做到静态等价

迁分屏线 8 函数（`splitCfg/splitCalib/splitScreenX/splitMaskUsers/calibBoxOf/
splitMaskOf/splitHitAt/splitMove`）——这是本项目**第一个会写 core 的拆分块**：
`splitCalib` 用 `setParameterValueById` + `update()` 做两点标定，
`splitMaskOf` 兜底用动态验证（改参数看顶点位移），`splitMove` 落账写参数。

**结论：会写 core 不阻碍静态等价**——只要逻辑不改，`--before-commit` 指向拆分前即可。
实测 6/8 逐字相同（`splitCalib` 2472 字符、`splitMove` 1041 字符），2 个 EQUIV。

### 三个新坑

**① 注入粒度必须复刻「取值那一层」**
旧版：`COSTUME_DRAG[sk.key]`（按皮肤取）
错误注入：`getCostumeDrag: ()=>COSTUME_DRAG`（整张表）
⇒ `splitCfg()` 返回**对象**而非数组 ⇒ `(cfg||[]) is not iterable` 运行时炸。
```js
// 对：注入时就完成按 skin 取
getCostumeDrag: ()=>(COSTUME_DRAG&&COSTUME_DRAG[sk.key])||[],
```
⇒ 注入 getter 时**照抄旧版表达式到"返回值"为止**，不要只把外层变量暴露出去。

**② 探针并发会误报，收尾回归必须串行**
五个探针并发跑时 `verify_gate_module` 报 FAIL，单独/串行跑全 PASS
（多个 Chrome 实例争端口与页面就绪）。
⇒ 收尾回归用 `foreach { py -3 xxx.py; Start-Sleep 2 }` 串行；
  并发结果只能作参考，不能作判据。

**③「看起来不对」的数值，先用静态等价判定它是不是既有行为**
`verify_split_module` 报 `sx=-866.5`（负值、画布外），第一反应像回归。
但 `splitScreenX` 静态等价**逐字相同**（688 字符）⇒ 负值必然来自拆分前：
该模型 `cur=-30` 档的线本来就在画布外（`splitCalib` 注释里记录过 `v=-30 → -50.3`）。
⇒ 判据是「与拆分前一致」，不是「目测合理」。
   先跑静态等价，再谈是不是 bug。

### 第八批实测补充（2026-12-06）：拆分判据是「依赖面窄」，不是「在清单里」

计划里列了 hud 层 5 个函数，逐个查引用面后发现**只有 1 个该拆**：

| 函数 | 真实引用数 | 为什么 |
|---|---|---|
| `setParamSmooth` | 2 | ✅ 只依赖 coreModel |
| `paramExec` | **123** | ❌ 参数系统中枢（曲线/关系/玩家三层裁决） |
| `_getParam` | 4 | ❌ **全是同一函数内的局部引用**——它是嵌套局部 const，不是模块级 |
| `_ensureSaveParamsHook` | 1 | ❌ 依赖 3 个外层状态 + finally 恢复语义 |

**教训**：动手前必须**逐个统计真实引用面 + 确认作用域层级**。
「这个名字在我的计划清单里」不构成拆分理由；「它只依赖一个 getter」才是。

**⚠️ 局部函数识别**：`_getParam` 缩进 8、只在某函数体内被调 4 次——
若只看名字就当成模块级去替换，会得到一个"定义了但外面访问不到"的死代码位置。

### ⚠️ 判据"壳绿"：不能指望某个动作恰好经过被测逻辑

`verify_hud_module.py` 第一版报 PASS，但补间表 H1 为空——
因为选的 `touch_drag1` **恰好不走平滑链** ⇒ 被测代码一行没执行。
```js
// 错的判据：播某动作后看表
window.__l2play('touch_drag1'); /* 这个动作可能根本不调 setParamSmooth */
```
```js
// 对的判据：自建实例，主动构造调用
var api = window.L2DHud.createHudParams({getCore:function(){return cm;}});
api.setParamSmooth('ParamAngleX', 12.5, 50);
// 断言：tweenRef()['ParamAngleX'] 存在 且 to===12.5 且 dur===0.05
```
⇒ **被测函数必须有"确定性入口"**：能被判据直接调到，
   而不是靠"跑某个用户路径也许会经过它"。这是"检查内容不检查外壳"的具体落地。

### ⚠️ "是否已引入模块"要查 script 标签行，不要全文搜文件名

```python
if 'l2d_hud.js' not in s:   # ❌ 会被源码里的注释文本命中，误判"已引入"
```
结果：`<script src="./l2d_hud.js">` 从未插入，运行时 `__l2HudApiMissing=true`。
```python
if '<script src="./l2d_hud.js">' not in s:   # ✅
```
⇒ 判断"模块是否接入"查**标签行**；判断"文件是否存在"才查文件名。

### 第九批实测补充（2026-12-06）：纯函数层是拆分的最优形态

motion 曲线层 13 个函数里只有 4 个达标（引用数 1/2/1/1），全部**零注入、逐字等价**：

| 函数 | 引用 | 静态结果 |
|---|---|---|
| `curveId` | 2 | PASS 69 字符 |
| `normalizeCurveTargetOrder` | 1 | PASS 811 字符 |
| `_l2bez` | 1 | PASS 65 字符 |
| `_l2SampleCurve` | 1 | PASS 500 字符 |

**⇒ 4/4 全部 `[PASS]`（逐字相同），没有一个 EQUIV。**
这是九批里唯一做到 100% 逐字的一批——因为纯函数没有闭包、没有 getter 注入，
搬过去就是原样。

**⚠️ 写法差异也算差异**
```js
const _l2bez = (a,b,c,d,s) => {...};   // ❌ 报 FAIL（旧版是 function）
function _l2bez(a,b,c,d,s){...}        // ✅
```
静态比对是**逐字**的，`=>` 与 `function` 差一个 token 就红。
⇒ **纯函数保持 `function` 声明**，别为了风格统一改箭头。

**⚠️ "等价改写"会破坏逐字判据**
`_l2SampleCurve` 的线性分支我一开始写成：
```js
const dt = t1 - time;
return dt <= 1e-9 ? v1 : value + (v1-value) * ((t-time)/dt);   // 数学等价但不同构
```
改成逐字版才 PASS：
```js
if (type === 0) return (t1 === time) ? v1 : value + ((v1-value)*(t-time))/(t1-time);
```
⇒ **判据强度优先于代码洁癖**：先按原样搬，逐字通过后再考虑是否值得重构。

### 构造输入型判据是「确定性入口」的标准形态

第九批的运行时判据全部**自己造输入**，不依赖任何用户路径：
```js
api.curveId({Id:{string:'ParamB'}})            // ⇒ 'ParamB'
api.normalizeCurveTargetOrder({Curves:[...混排...]})   // ⇒ 排好序
api._l2bez(0,1,2,3,0.5)                        // ⇒ 1.5（端点/中点性质）
api._l2SampleCurve([0,0, 0,2,10], 1)           // ⇒ 5（线性中点）
api._l2SampleCurve([0,5, 2,2,99], 1)           // ⇒ 5（阶跃保持）
api._l2SampleCurve([0,5, 3,2,99], 1)           // ⇒ 99（反阶跃跳变）
```
每条都能对应一个数学性质或边界条件 ⇒ **有区分力，且与"某个动作是否经过它"无关**。
这是第八批"壳绿"教训的正面落地。

### 第十批实测补充（2026-12-06）：引用数少 ≠ 该拆

全量扫描 238 个内部函数，按「引用 ≤3 且 缩进 ≤6」筛出 **60 个候选**，
逐个查依赖后**只拆了 3 个**（纯计算 `_type3NeedMs`、纯几何 `rectOf`/`inView`）。

**四层筛选结果**（这是判断"该不该拆"的实用分层）：
```
✅ 真该拆            3 个   纯逻辑，不读任何闭包变量
⏸ 依赖共享表        ~12    可拆，但要像 _smoothTw 那样暴露引用
❌ UI 局部          ~30    依赖 DOM 上下文（slider*/_placeLabel/highlight）
❌ 深度耦合状态机    ~15    依赖 _relStates/_relStateOf 等多张表
```
⇒ **「引用 1 次但依赖 3 个闭包变量」和「引用 1 次的纯函数」是两回事。**
   判据是**依赖构成**，不是引用计数。

### ⚠️ 功能判据全 PASS，页面仍可能是坏的

本轮替换脚本拼出 `}),);`（多一个逗号）⇒ 页面 `SyntaxError: Unexpected token ')'`，
但**运行时 9 项功能判据全部 PASS**（因为 `L2DUtil` 模块本身加载正常，
错误在页面另一处）。
⇒ **"功能全 PASS" ≠ "页面没坏"**。部署后读 `__l2BootErr` 这一步**永远不能省**，
   尤其是整段替换之后。

### ⚠️ 纯格式差异应进归一化白名单，不要改源码

`rectOf` 对象末属性后我加了个尾逗号，静态比对报 FAIL（差 1 字符）。
正确做法：归一化加 `,}` → `}`；错误做法：为了比对去删源码里的逗号
（那会让"逐字等价"变成"为了通过测试而改代码"）。
**归一化白名单治的是"格式差异"，不是"逻辑差异"。**

### 第十三批实测补充（2026-12-06）：WeakMap 型状态只能暴露引用本体

迁 relation 拖拽状态机（9 个成员，含 `_relStates = new WeakMap()`）时，
遇到与前十二批都不同的一类共享状态：

**WeakMap 不可遍历 ⇒ 不能"暴露快照"，只能交引用本体**
```js
// 普通对象：可以给一份副本（但要小心两份不同步）
Object.assign({}, _store)
// WeakMap：不可遍历、不可复制 ⇒ 唯一选择是把引用交出去
const _relStates = _relApi._relStates;   // 页面侧同名绑定，3 处 get 零改动
```
判据必须验**对象同一性**，不能只验"有这个方法"：
```js
window.__l2RelStatesRef() instanceof WeakMap   // 只说明是个 WeakMap
// 真正要验的是：页面拿到的 == 模块内部的那个（写入后另一侧读得到）
```
为验这一点必须补一个纯诊断出口（`__l2RelStatesRef`），
与 `__l2SmoothTwRef` / `__l2CoolClear` 同一性质——**补出口不改逻辑**。

**「以对象为键」天然免疫切模型串值**
`_relStates` 用行对象身份做键（不用字符串），所以切模型时旧行对象被 GC、
状态自动失效 ⇒ **不需要写 reset**。
对比 `_smoothTw`（字符串键 ⇒ 必须 `_hudApi.reset()`）、
`_dpCache`（字符串键 + 显式 sk.key 校验）。
⇒ **选键类型时可顺手判断复位责任**：对象键 = 无复位，字符串键 = 必须显式复位。

**区间内启动期副作用块：第三次出现**
`_relStateOf` 之后紧跟 `__l2ConsumeRelLoad`（含"立刻消费一次"调用）。
按第四批 SOP（先扫区间再替换）保留下来。
这类块的特征：`try{ ... }catch(e){}` 包着的初始化/消费代码，**删了无语法错、无报错**。
⇒ 每批替换前扫一遍区间，见 `try{` 就问"这是函数体还是启动期副作用"。

### 第十四批（2026-12-07）：什么时候**不该**拆 —— 三条量化判据

拆了 13 批、迁出 51 个函数后，剩下的核心循环（`play` 470 行 / `stateApply` 1383 行 /
`paramExec` 580 行）**评估结论是不拆**。判据不是"感觉风险高"，是三条可复现的量。

| 判据 | 阈值 | 含义 |
|---|---|---|
| **C1 引用面** | ≥20 ⇒ 中枢 | 整体迁移要改几十上百个调用点 |
| **C2 编排密度** | 调用已拆模块数 / 行数 | 极低（<0.01）⇒ **逻辑层不是编排层**，拆了只是搬家 |
| **C3 可复用子块** | IIFE vs 真函数 | IIFE 占多数 ⇒ 无可安全抽出的子块 |

实测：`play` 106 引用 / 0.0021 / 1 IIFE；`paramExec` 123 / 0.0000 / 1 IIFE。
**"能拆"与"值得拆"是两件事**——前者看依赖能否注入，后者看拆完复杂度是否真的下降。

**⚠️ IIFE 不是子函数**
`(()=>{ ... })()` 捕获所在作用域的局部变量（`t`/`mm`/`cg`），
它是**就地求值的快照**，不能独立调用 ⇒ 不能当"可复用子块"。
判断一个内部 const 是否可抽：看它有没有参数、能否脱离上下文运行。

**⚠️ 判据必须双向对照（本批最大教训）**
新写的自动判定工具连踩三个缺陷，**每一个都是阴性对照暴露的**：
```
① let lastGroup=null 被当成函数 ⇒ 报出一堆"65 行的 lastGroup"
② 2 行的 sliderBegin(0 引用) 被判「不拆」，因为它"内部 0 个可复用函数"
   ——小函数压根不需要内部子函数
③ stateTick 内 9 个 const m2=… 被算成"可复用子函数" ⇒ 把每帧主循环判成可拆
```
⇒ **判据没有区分力就等于没有判据。**
   每条自动判定都要跑：阴性样本（该判"可拆"的）必须给出"可拆"，
   阳性样本（该判"不拆"的）必须给出"不拆"。**只有一边绿 = 恒真或恒假。**

工具：`scripts/diag/assess_split_candidate.py`（支持单函数 / 多函数 / `--all`）。

### 第十七批（2026-12-07）：短函数的判据还要看「外部状态依赖数」

拆分工程的最后一批评估：11 个短函数候选，拆了 7 个，剩下 4 个各有障碍。

**一个典型误判**
`stepSeqAll` 只有 **10 行**、**2 处引用**、无 IIFE —— 所有自动判据都通过，
工具判「可拆」。但它函数体里引用了 **8 个页面状态**：
```
seqAllOn / seqAllIdx(读写) / groups / play / sel(读写) / SEQ_ALL_MS / stopSeqAll / seqAllT(读写)
```
`l2SetPaused` 更极端：**13 行 / 3 引用 / 14 个状态**。
拆它们需要注入 8~14 个 getter/setter ⇒ **注入代码量远超被迁代码**，且每个注入点都是潜在串值源。

**判据补一条：外部状态依赖数 ≥5 ⇒ 不拆**
```
可拆 = 行数短 + 引用少 + 状态依赖少
只满足前两个，第三个不满足 ⇒ 拆了不划算
```
**「短」只看行数不够，还要看它从闭包里取了多少东西。**

**⚠️ 评估工具的第 4 个缺陷（本轮暴露）**
`assess_split_candidate.py` 的短函数判据是「行数<50 且 引用≤3 ⇒ 可拆」，
**没统计外部状态依赖** ⇒ 把上面两个判成「可拆」。
⇒ **工具判"可拆" ≠ 该拆。** 短函数还要过人工判据：数一遍函数体里引用的页面级标识符。
自动工具覆盖不了这条时，要么补 C4，要么人工复核后标注。

**拆分工程收口数据**
| 指标 | 数值 |
|---|---|
| 批次 | 16 批（第十七批为评估收口，无代码改动） |
| 迁出函数 | **55 个** |
| 独立模块 | **11 个** |
| 页面行数 | 19751 → **18726**（−1025） |
| 核心循环 | play/stateApply/paramExec/stateTick 经量化评估**不拆** |

**何时停止拆分的判据（三条全满足才该继续）**
1. 还有"引用少 + 状态依赖少 + 行数短"的函数没拆
2. 拆完能形成一条完整的功能链
3. 每批的三道判据（静态逐字 + 运行时阴阳 + 硬链）都能过
本工程到第十七批时，三条只剩"还有短函数"，但它们状态依赖数都 ≥5，且拆完形不成新链 ⇒ **自然边界**。

### 第十八批（2026-12-07）：高耦合短函数的拆法模板

`stepSeqAll`（10 行 / 8 个状态）与 `l2SetPaused`（13 行 / 14 个状态）拆入
`l2d_uictrl.js`。这是**"短函数但高耦合"**的拆法模板：

```
① 状态所有权留在页面（这些状态被 stopSeqAll / onclick / ticker 等多处读写）
② 模块只承逻辑，全部通过 getter/setter 注入（stepSeqAll 9 个、l2SetPaused 15 个）
③ 静态判据：差异全部落在注入点（EQUIV）
④ 运行时判据：用 spy 注入验证状态推进、文案、时序（构造输入型）
```
**代价**：页面行数**增加**（工厂注入代码比被迁函数长）。这是这类拆分的固有代价，
不是"拆错了"——换来的是逻辑独立可测、状态边界显式。

**⚠️ 迁移前先确认函数体引用的标识符是否真的存在**
`l2SetPaused` 里 `if(amb) ambT0+=held; if(rest) rest.t0+=held; if(snapHold) snapHold.t0+=held;`
—— 这四个标识符在 `renderLive2D` 作用域**只有使用点、没有声明点**（`rest` 在 L18228 的声明
属于另一个函数的作用域）⇒ **三行是死代码**（`if(undefined)` 恒 false）。
模块注入返回 `null/0` 的 getter，`if(null)` 同样恒 false ⇒ 行为一致。
⇒ 别把死代码当成"必须保留的行为"；但也**不要顺手删掉**——逐字等价优先，
   确认它是死代码后再决定处理方式。

**⚠️ async 但内部无 await ⇒ 函数体同步执行**
`l2SetPaused` 声明为 `async`，但函数体没有 `await`。
调用时**同步执行完**、状态已全部变更，返回的 Promise 只是包装。
⇒ **探针无需 await**（用 await 会让 CDP 同步求值报 `SyntaxError`）。
判断方法：函数体里有没有 `await` 关键字，而不是看声明。

**⚠️ 归一化锚点要带上下文**
追加 `allowed_tokens` 时，锚点 `'getEye()', 'eyeT')` 匹配到了
`c.replace('getEye()', 'eyeT')` 的**调用结尾**，而不是 allowed_tokens 定义行
⇒ 把 `replace()` 参数写坏，脚本抛 `TypeError`。
⇒ 锚点用行首上下文（如 `allowed_tokens = (`），别只匹配结尾片段。

**11 个短函数候选的最终处置**
| 类别 | 数量 | 处置 |
|---|---|---|
| 真函数已拆 | **9** | `_drawsOfGroup` `_idleNumOf` `prange` `_releaseGroup` `_lookWrite` `_lookValsNow` `_gyroValsNow` `stepSeqAll` `l2SetPaused` |
| 误报（变量非函数） | 2 | `_rowsD` `_rm`（`const _rowsD=…||[]`、`let _rm=0`） |

### 第十九批（2026-12-07）：整条链一起迁（氛围层 10 函数）

氛围层是**完整一条特效链**，一起迁才有价值：
```
effect 曲线(4) → 誓约戒指(1) → 调色板(3) → 连续摆位(2)
SIREN: l2d/fx/ambient.js + ring.js + palette.js + runtime.js(carry)
```
拆完形成"特效链"的完整闭环；单独拆其中一两个反而制造跨模块调用。

**⚠️ 状态对象不重新声明，只注入**
`L2AMBIENT` / `L2PALETTE` / `L2CARRY` 是页面 `const`，被看门狗、诊断出口、其它函数读写。
正确：所有权留页面，工厂 `getAmbient: ()=>L2AMBIENT` 注入。
错误：工厂里 `const L2AMBIENT = _api.ambientRef()` —— 同作用域**重复声明**（SyntaxError）。

**⚠️ TDZ 看「getter 是否在工厂创建时被调用」，不看变量定义顺序**
`L2PALETTE`(L13091)/`L2CARRY`(L13232) 都晚于工厂插入点（L12979 后），
但 `getPalette: ()=>L2PALETTE` 是闭包，**工厂创建时不执行**，调用时才求值 ⇒ 无 TDZ。
⇒ 这条把"依赖后定义"从障碍降级为"需要确认 getter 是延迟的"。

**⚠️ 归一化单字母前缀要按属性名精确替换**
模块为可读性写 `const P = getPalette()`，旧版直接用闭包变量。
处理：删中转（`constP=L2PALETTE;`）+ **按属性名**替换（`P.axes`→`L2PALETTE.axes`）。
**不要** `P.` → `L2PALETTE.` 全局替换——单字母前缀会误伤。

**⚠️ 探针构造输入要覆盖"能走通"的分支**
`l2PaletteCycle` 里 `(getModelRef()||{}).internalModel.coreModel`：
注入返回 `null` 时会抛错（原代码同样抛），`return next` 不执行 ⇒ 误判 `[null,null,null]`。
注入有效 coreModel 后才验到真正的三态循环。
⇒ **只注入 null 验的是错误路径，不是被测逻辑。**

### 第二十批（2026-12-07）：归一化规则会跨批抢锚点

类型判定 4 函数（`_rowUsable`/`_type3RowsOf`/`_type3DownEnd`/`_type1Judge`）
迁入 `l2d_typejudge.js`，静态 **4/4 全部逐字相同**。

**⚠️ 归一化规则跨批冲突（本批最大的坑）**
第十八批（`l2d_rows`）已有：
```python
c = c.replace('getRows()', '(KEY2ROWS_CACHE[sk.key])')          # 无 ||null
```
第二十批 `_type3RowsOf` 需要：
```python
c = c.replace('getRows()', '(KEY2ROWS_CACHE&&KEY2ROWS_CACHE[sk.key])||null')  # 有 ||null
```
两条规则**同一锚点** ⇒ 先执行的吃掉调用 ⇒ 后一条失效 ⇒ 报假 FAIL（"delete 旧: …||null"）。
**解法**：改用独立 getter 名 `getRowsOrNull()`，互不干扰。
⇒ **新增归一化规则前先 grep 现有规则锚点**，同名 getter 会被两批抢。

**⚠️ 改注入接口要同步所有使用点（含探针）**
`_type3RowsOf` 从 `getRows()` 改 `getRowsOrNull()` 后，探针实例仍只注入 `getRows`
⇒ 走默认 `()=>null` ⇒ 报"找不到 type=3 行"。
⇒ 接口变更时，**产品代码、探针、归一化规则三处一起改**。

**⚠️ 备份文件只用于比对/回滚，不能当"顺手恢复"用**
本批为"修正探针"误执行了一条 `copy index.before-tj.html index.html`，
把已完成的替换**回滚**了，事后要重跑替换+注册脚本恢复。
⇒ 备份文件的存在不等于"随时可以拿它覆盖"；执行前先确认目的。

### 第二十一批（2026-12-07）：归一化「单变量名四种形态」都要覆盖

迁点击响应链 6 函数，静态 6/6 通过。

**⚠️ 短变量名的归一化有四种形态**
模块写 `const TW = getReactTw()`，旧版直接用闭包 `_reactTw`。删中转后 `TW` 残留四种形态：
```
TW.xxx           → _reactTw.xxx
TW[p]            → _reactTw[p]
in TW)           → in _reactTw)
Object.keys(TW)  → Object.keys(_reactTw)
```
只替换 `TW.` 会剩三种 —— 本批是一步步撞出来的。
⇒ 删中转变量后**先 grep 该短名在归一化文本里的所有形态**，一次列全再替换。

**⚠️ 补丁脚本一次写干净**
本批为补归一化规则写了三次乱脚本（路径反复重算、同一变量多次覆盖赋值）。
⇒ `ROOT` 一次定义、路径一次 `os.path.join` 算完；不要反复覆盖同一个变量。

### 第二十二批（2026-12-07）：状态在行对象上 ⇒ 无需注入 setter

滑杆组（`stateIsSlider`/`sliderBegin`/`sliderMove`/`sliderEnd`）+ `normHit`
迁出，静态 **5/5 全部逐字相同**。

**核心判断：看状态存在哪，而不是看"标识符少"**
```
滑杆组  状态在 t 对象上（t._sl / t._on / t._offV / t._onV）⇒ 只需注入 getCore，0 个 setter
clampPan 状态是闭包变量 ox/oy                          ⇒ 需要 getter+setter
onWheel  状态是闭包 z/ox/oy/mdl.x                      ⇒ 需要 4 个访问器
```
⇒ **对象属性 ⇒ 无需注入；闭包变量 ⇒ 需要访问器。**
"行数少 + 外部标识符少" 只说明短，**不说明可拆**。

**剩余 15 个"真可拆"未拆的原因分层**
| 类型 | 障碍 |
|---|---|
| 写闭包变量 | `clampPan`/`onWheel`/`localHitAll` —— 注入代码 > 被迁代码 |
| 纯 DOM 工具 | `_placeLabel`/`fillSel`/`requestPanelRebuild`/`playVoice` —— 拆了调用点要传引用 |
| 已禁用死路径 | `_pickNext`/`_cosNd`/`freshGeo`/`costumeAreaOf`/`areaKind`/`ptsOf` —— 装扮热区点击已禁用(S1106)、轮播池默认关闭 |
| 链内一环 | `resetFraming`/`onDbl` —— 是别的调用方的一环，拆了拆不动整组 |

**⚠️ `deploy_gallery.py` 拼写**（本项目已犯两次）
`gallerty` 多一个 `r`。命令里打错 ⇒ `git add` 直接失败、`--relink` 报 file not found。
⇒ **提交前先 `git status --short` 确认文件确实进了暂存区**，别假设 add 成功。

### 第四轮（2026-12-07）：只数「引用」会漏「写入」

第四轮 16 个"真可拆"里只有 `areaKind` 真正达标。**根因是工具缺一个判据。**

**⚠️ 判据第 5 个洞：引用数 ≠ 依赖数**
`check_split_deps.py` 原只统计「外部标识符**引用**」，漏了「闭包变量**写入**」：
```
clampPan   旧判 真可拆(0依赖)   实际写 ox/oy 两个闭包变量      新判 不拆(写入3)
onWheel    旧判 真可拆(0依赖)   实际写 z/ox/oy/mdl.x           新判 不拆(写入5)
```
⇒ **引用是"读"，写入是"写"**。只数读，会把纯写型函数判成 0 依赖。
新阈值：`外部依赖 ≤2 且 闭包写入 ≤1` 才算真可拆。

**⚠️ 硬链 relink 会跳过未提交文件**
`deploy_gallery.py --relink` L79 有保护：正本有未提交改动 ⇒ 跳过换链（防踩别人在写的文件）。
而 `edit`/`write` 工具是"写临时文件再改名"⇒ 必然断 inode ⇒ `--check` 报红。
**正确顺序：先验证 → 再提交 → 最后 `--relink`。** 提前 relink 只会被跳过。
（删掉运行目录副本再 relink 也没用：副本缺失时直接报"运行目录缺件"。）

**第四轮边界结论**
| 类型 | 函数 | 障碍 |
|---|---|---|
| 伪候选 | `prange` | 已是 `__l2HudApiRef` 模块绑定层（前批产物） |
| 死路径 | `_cosNd` `freshGeo` `_pickNext` `ptsOf` `_placeLabel` | 装扮热区点击已禁用(S1106) |
| 间接转调 | `requestPanelRebuild` `fillSel` `playVoice` | 拆出去仍是转调 `_rebuildPanel`/`sel`/`arr` |
| 链内环 | `localHitAll` `onDbl` `resetFraming` | 依赖 `wrap`/`P2V`/`PIXI`/`refit`，拆不动整组 |

⇒ 剩下能动的只有"写闭包变量"组，需 2-5 个访问器注入，注入 > 被迁，**净收益为负**。

## §41 merge 是最高危的单行丢失点（2026-12-07 实例）

### 症状
参数·部件面板点开即 `面板构建失败：idName is not defined`。

### 根因
`5d9ac30`「merge 上游 277 提交 / 冲突 32 个全部解决」时，
`const idName=...`（Cubism id 取名字工具）**被整行吃掉**，而 `buildL2Panel` 里 4 处调用还在。

### 为什么四层检查全绿（最重要）
| 检查 | 为什么抓不到 |
|---|---|
| 语法检查 | **引用未定义标识符不是语法错误** |
| 静态等价（24 组） | 基线是「拆走前的快照」，**永远不覆盖 baseline 本身缺的东西** |
| 模块探针（19 个） | 各测各的模块，**没人点面板** |
| 硬链 31/31 | 只保证两份文件一致，不保证逻辑可用 |

⇒ **语法过 + 静态等价过 + 探针全绿 ≠ 功能正常。必须真点界面。**

### 定位四步（可复用）
1. 报错文案 grep → catch 位置 → 所属函数
2. 三种定义形态 grep（`const X=` / `function X` / `X:`）全空 ⇒ 定义真没了
3. `git log -S 'const X'` 只显引入不显删除 ⇒ **删除夹在 merge 里**
4. 逐 commit 比对 `'const X' in blob` ⇒ 精确定位；再算定义集差集

### 工具
```
check_merge_lost_defs.py                     # 该 merge 当时丢了什么
check_merge_lost_defs.py <a> <b> --worktree  # 当前工作区还有没有
verify_l2panel.py                            # 真点面板，断言无「构建失败」且控件>0
verify_ui_smoke.py                           # 点 8 个按钮，收 window.onerror + console.error
```
差集法（定义集差 ∩ 仍被调用）比启发式扫「未定义标识符」准得多：
后者把 `obj.mix(...)` 的方法名当调用，**251 个误报**，已弃用。

### 验证必须带阴性对照
临时把定义改名（`idNameDISABLED`）→ 部署 → 跑探针：
必须**精确复现**用户症状（0 控件、HTML 71 字符）才算探针有效。
只测「修好后 PASS」不能排除「探针本来就不看这个」。

### 教训
1. merge 冲突逐个手解时，**没有语法后果的定义最容易被漏**（少一行不报错，少个括号才报错）。
2. 改过/merge 过**共享作用域**（如 `renderLive2D`）之后，必须跑一次界面冒烟。
3. 拆分工程的静态等价只能证明「搬动没改语义」，**不能证明源头完整** ——
   源头完整性要靠「与更早的已知良好版本做定义集差集」。

### §41 补充：探针必须走真实交互路径（假 PASS 实例）

写跨 tab 冒烟时，第一版用 `?tab=painting` 切 tab，**6 个 tab 全停在「加载中…」也报 PASS**。
原因：tab **不是 URL 参数**（URL 只认 `ship`），页面没切，探针测的是同一个加载态。

正确路径：`document.getElementById('mTabs').children[i].click()`。

| | 猜参数版 | 真实点击版 |
|---|---|---|
| 静态立绘 | 348（加载中）假 PASS | 657 真内容 |
| Live2D | 348（加载中）假 PASS | 6482 真内容 |
| 语音 | 348（加载中）假 PASS | 7242 真内容 |

**⇒ 猜错参数时探针会给假绿灯 —— 比没有探针更危险。**
判据里要带上「视图不是加载态」「视图长度明显大于骨架」这类**内容断言**，
不能只断言「没抛异常」。

工具：`scripts/diag/verify_tabs_smoke.py`

## §42 Cubism 4.2 颜色补丁：改导出常量无效，必须拦 gl.shaderSource（2026-12-08）

### 症状
「部分 live2d 颜色错误」——不是全部，因为只有被 multiply/screen 驱动的部件才错。

### 三步定位法（每步排除一种可能，别跳）
```
① 纹理逐像素对比（画廊 vs 参照实现）
   3 张 4096² PNG：max diff=1、显著差异 0.00% ⇒ 不是纹理
② physics3.json 全文比对 ⇒ 完全一致 ⇒ 不是物理
③ model3.json 比对 ⇒ 只有路径前缀/Groups/HitAreas 差异
④ 数据侧 coreModel._model.drawables.multiplyColors / screenColors
   实测 1651 drawable / 629 个非默认色 ⇒ 颜色数据在，但没被渲染
```

### 根因
`pixi-live2d-display 0.4.0` 的渲染器是 **Cubism 4.0**，片元着色器没有
`u_multiplyColor` / `u_screenColor`。Cubism **4.2** 的按部件乘/滤色被完全忽略。

### ⚠️ 三个坑（必须知道，否则会白试两次）
```
坑1：改 PIXI.live2d.fragmentShaderSrcPremultipliedAlpha 无效
   看起来成功（exportN=3），但 program 里仍无 uniform（noLoc 47051/47051）。

坑2：为什么无效 —— vendor 的结构
   generateShaders(){
     this._shaderSets[1].shaderProgram = this.loadShaderProgram(Vt, Gt),  ← 读内部闭包 Gt
   }
   导出语句 `t.fragmentShaderSrcPremultipliedAlpha = Gt` 只是**再挂一份**到导出对象，
   改导出对象的属性不影响 generateShaders 实际读的 Gt。

坑3：inst.release() 也清不掉已编译 program
   release() 后 _shaderSets 仍 10 项，u_baseColor 有、u_multiplyColor 无。

⇒ 唯一可靠切入点：**gl.shaderSource**
   它在编译前被调用、按文本替换，与变量来自哪里无关。
   做法：包 CubismShader_WebGL.prototype.setGl，在拿到 gl 时猴补 shaderSource。
```

### 实现要点（`gallery_src/l2d_colorpatch.js`）
```
1. patchGlShaderSource  拦 gl.shaderSource，对含 u_baseColor 的源注入：
     texColor.rgb *= u_multiplyColor.rgb;
     texColor.rgb = texColor.rgb + u_screenColor.rgb*texColor.a - texColor.rgb*u_screenColor.rgb;
2. patchRenderer        复刻 doDrawModel 记当前 drawable 下标（加一行 this.__l2DrawableIndex=di）
                        + setupShaderProgram 收尾后补写两个 uniform（程序仍在用）
3. rebuildShaders       对"补丁装晚"的情况就地重链接已有 program
4. 无效色规则（照抄 SIREN）：multiply 与 screen 的 rgb 同时全 0 = 编辑器未设置残留
   ⇒ 回退 (1,1,1)/(0,0,0)，否则会渲成纯黑并显形
```

### 接入时序（vendor 是运行时动态加载时尤其容易漏）
```js
// loadLive2DRuntime() 两处都要调：
if (alreadyReady) { try{ __l2InstallColorPatch(); }catch(e){} return; }   // ← 早退分支
await loadScriptOnce('...pixi-live2d-display...');
try{ __l2InstallColorPatch(); }catch(e){}                                // ← 加载后立刻
```
只写一处的话，第二次进页面就漏了。

### 验收判据（双向，阴性必须真退化）
| 指标 | 开 | 关 |
|---|---|---|
| state | installed | disabled |
| shader 含 uniform | true | false |
| 源码注入次数 srcN | 6 | 0 |
| uniform 写入 writes | 50470 | 0 |

⚠️ **阴性开关必须走 URL 参数**（`?nocolorpatch=1`），不能用 `window.__l2NoColorPatch=1`：
脚本先跑、开关后设 ⇒ 拦截已装好 ⇒ 假阴性（实测踩到，writes 仍 36345）。

## §44 「用户点不到」的区：判据要分层，行为断言可能根本不存在（2026-12-12，两轮审核返工）

### 症状
普查报「11 行不可达」，逐行核对后认定 5 行是**真缺陷**（页面缺一条通道），
按真源补了通道、写了「真实点击」判据。审核两轮打回，最后浏览器实测才发现：

```
pizibao_2（722×828 画布，29 个 HitAreas）
  __L2_HITGEOM()            → 29 个，几何**全部可用**
  各区判定区宽度             → 0.02 ~ 4.5 V 单位（canvas 半宽仅 16 ⇒ 亚像素宽）
  1px 细扫全画布命中点       → 6452 个，只落在 **4 个区**上 ⇒ 目标区不在其中
  同一模型两次跑             → 几何差 3 倍（touchidle1 4.5 ↔ 1.5）、命中点 6452 ↔ 0
```
⇒ **那 5 行在当前模型上用户根本点不到** ⇒ 补通道**不产生任何可见行为差异**。
「通道缺失」是事实，「用户能点因此看不到效果」是**另一回事** —— 初版文档混成了一句。

### 判据分层（这次的核心教训）
```
第 1 层  通道存在性   —— 数据 + 源码可判（静态脚本，最可靠）
第 2 层  载荷正确性   —— 读 core 参数前后差（浏览器可判）
第 3 层  行为可观测性 —— 真实点击（**只有区真的点得到时才存在**）
```
⇒ 第 3 层**不总是能建**。当区在画面上不可点、或运行时几何不稳定时：
- ❌ 不要用「派发 pointerdown/up」当判据（走不到产品分支，或走到但读数是仪器噪声）
- ❌ 不要把「点不到」硬写成「ok(..., true)」（**fail-open**，审核必打回）
- ✅ 降级为**载荷级断言**（第 2 层）+ **静态接线核对**（第 1 层）
- ✅ 把「点不到」本身写进文档：它是**模型资源事实**，不是页面缺陷

### 静态接线核对脚本（可复用形态）
`scripts/diag/verify_click_target_wiring.js` 逐条读源码：
```
① 目标函数体内有该分支
② 分支调用了行筛选出口
③ 分支调用了执行出口
④ 执行出口调底层时**带上了第二个参数**（fromClick=true）
⑤ 底层导出转发第二个参数   ← 历史上这里丢过参数
⑥ 底层早退条件含 fromClick
⑦ 过滤器排除了不该命中的 kind
⑧ 分支里有**独立**的接线计数器
⑨ 该计数器**不**出现在出口里（否则自检自调也会增）
```
**必须自带阴性对照**：改坏一处 ⇒ EXIT≠0；还原 ⇒ EXIT=0（用字节级备份还原，
别用会改行尾的方式）。

### 三个「定义存在 ≠ 调用可达」的实例（本轮全踩到）
```
① 出口转发丢参数
   window.__l2ApplyDownTarget=(row)=>_applyDownTarget(row)      ← fromClick 丢了
   ⇒ 恒早退。症状：出口返回 false、core 0→0
② 跨作用域直接引用
   const _clickTargetApply 在 :19547，直接引用 :12672 的 _applyDownTarget
   ⇒ ReferenceError: _applyDownTarget is not defined（虽同缩进，闭包仍不可靠）
   ⇒ 改走**已注册的出口**
③ 自检用裸 document.querySelector('canvas')
   ⇒ 页面有多个 canvas（3D 宿舍页 / CG 页），拿到**别的那个**
   ⇒ 实测其矩形 0,0,1028,956 而 Live2D 是 297,79,686,787 ⇒ 相对坐标全错
   ⇒ 一律用 '#l2wrap canvas'（产品侧正确写法见 index.html:18258）
```

### 两个「读早了/读晚了」的诊断坑
```
✗ 读诊断变量在**调用之前** ⇒ 拿到上一轮旧值（全是 ? / -）
  ⇒ 一度误判「出口没注册」，其实只是读早了
✗ 同一段代码里 `R.info.d36 = {...}` **整体赋值**会冲掉前面累积的字段
  ⇒ 分次赋值或合并写
```

### 行数据未就绪 ⇒ 必须判红（fail-open 的标准形态）
```js
// ✗ 只看「目标行是否存在」：__l2Rows 没挂上 ⇒ 误判「该模型无此形态」⇒ ok(true)
// ✓ 先判就绪：
if (!(R.info.rowsN > 0) || R.info.rowsTimedOut) { ok(..., false, 'D36-ROWS-NA'); return; }
```
**判据**：把缺陷改回去，d36 必须变红；不改回去必须绿。两者都成立才算有区分力。

### 采样步长会吃掉细判定区
`__L2_SCREENIN` 的网格步长是 **4px**；当判定区宽只有 0.02~0.05 V 单位时，
它返回 `NO_INSIDE` —— 那是**采样太粗**，不是「区不在画面里」。
判「区在不在画面」要用几何盒（`__L2_HITGEOM` + `__L2_SCREENIN` 的 box），
不要用「某个采样器有没有找到点」。

### 涉及文件
`gallery_src/index.html`（`_clickTargetRows`/`_clickTargetApply`/onUp 分支）、
`gallery_src/l2d_selftest.js`（d36 族、canvas 选择器、诊断读取时机）、
`scripts/diag/verify_click_target_wiring.js`（静态接线 + 自带阴性对照）、
`scripts/diag/probe_hit_coverage.js`、`scripts/diag/judge_5_rows_reachability.js`

## §43 两个独立参数型交互：先数 listener 有几行（2026-12-08，踩了三轮）

### 症状
用户反复描述「点左边画面不变、但累计值+1；右边才切画面」，而在 `touch_drag27` 上怎么测都是
`deltas=[1,-1]` ——「左右都 +1」永远对不上，我连续三轮结论错。

### 真相
**同一对判定区上挂了两个独立的 listener 行，各自改一个参数**：
```
40314397  parameter="touch_drag26"  range=[0,5]        deltas=[23:+1, 24:+1]   ← 累计值
40314396  parameter="touch_drag27"  range=[-999,999]   deltas=[23:+1, 24:-1]   ← 画面位置
          (moc3 实际 [0,3] 四档)
```

### 判据（先做这一步，省三轮）
```
1. grep 数据里 parameter 相邻的 id：
   40314396 / 40314397 这种**连号**往往是一对（同一个交互的两个量）
2. 把每个 listener 行的 change 完整打出来，看 delta 符号：
   两个 +1 → 累计值（只增）
   +1/-1  → 状态量（双向）
3. 看 moc3 range：range 上限 5 的往往是「触发阈值」，上限 3 的往往是「状态档位」
```

### 真源配套事实（同一机制的全部环节）
```
kind 语义    live2ddrag.lua:147-151
             kind=1 → target = 当前值 + delta（相对增量）
             kind=2 → target = delta（绝对赋值）
钳位         live2ddrag.lua:907-925  fixParameterTargetValue
             :908 v<0 且 drag_direct==1 → v=0（负值归零，所以状态量永不为负）
画面运算     **不在 Lua**：全库无 %3/fmod（唯一 % 在 :729 角度归一）
             ⇒ 画面 = moc3 关键帧对状态量的插值
moc3 分档    状态量 [0,3] 四档 + 3 个画面 ⇒ 0 与 3 落在同一画面
             ★ 这解释了「走完一圈显示画面1、但还能继续左退到画面3」
阈值触发     累计值 [0,5]，上限 5 就是「点满 5 次」；视觉切换（大判定区）也在 moc3 关键帧里
type:7 空壳  依赖 _listenerTrigger（live2ddrag.lua:1109-1112），全库 0 处赋值
             ⇒ 这类行纯被动响应，不发事件
```

### 教训
- **数据里有几行 listener，就有几个量**。看到一个参数不符预期时，先找它**连号的兄弟**。
- 「画面编号」类判断不要在 Lua 里找 —— 有 moc3 关键帧的模型，状态→视觉是资产层的事。
- 用户的自然语言描述（「画面不变但计数涨」）本质是在说「有两个量」，不是「一个量有两种行为」。


## §45 先全局后单模型：症状驱动修复的反模式（2026-12-14，version 1.10.139）
### 规则
遇到「某个模型的某个动作有问题」（手部消失 / 动作冻住 / 越界 / 部位遮挡）：
```
✗ 反模式：针对该模型抓截图 → 加特判 → 改单模型逻辑 → 换个模型又犯
✓ 正解：
  ① 先判断这个机制是否**全局存在**（查其它模型、查真源、查取值链）
  ② 在全局层修（判据读载荷 + 阴性对照）
  ③ 修完再回头抽查原模型症状 —— 此时它应自动消失
     （这是回归验证，不是"从单模型入手修"）
```
### 判断"症状是否已解决"先查文档状态
本项目实例：`ougen_8:mail` 手掌消失（T5）、`wuqi_3:idle11` 都**早已解决**，
但当时没标注，后续又被当成"待验证症状"抓了一轮截图，浪费十几轮工具调用。
⇒ 动手前先查 `PROJECT_STATUS.md` / `TROUBLESHOOTING.md` 里该症状的状态；
标 ⏳/⚠️ 的才可能是未解决。已解决但没标注的，先纠正文档再干别的。

### 已被这条规则治对的案例
- T1 动作后半段冻住 → 真因是 `stateApply` 写在 `beforeModelUpdate`（全局裁决点），非 motion3 数据层
- look 越界 → 真因是 moc3 量程不对称而代码用 ±factor（全局口径），非某模型少钳制
- 配方切贝塞尔 → 全局导出配方，非某 clip 段类型错
- 符号链接目录对齐 → 统一布局常量 + 回链，非逐个脚本改路径

### 自检三问
1. 这个机制在别的模型上是否同样存在？（是 ⇒ 停手，转全局）
2. 我准备改的是"机制"还是"这一个模型"？（后者 ⇒ 停手）
3. 这个症状在文档里标的是 ✅ 还是 ⏳？（✅ ⇒ 别重开，它是回归项不是待修项）


## §28 复用产物「实播验收」判据 + 手机同 WiFi 验证（2026-12-16）

换任务也用得上的做法：把一批 Live2D 文件改成硬链/复用后，光验数据等价不够，要在真实浏览器里**按真实用户路径**播一遍。

### 实播验收四步（判据落在运行时载荷，不落在状态标签）
1. **按真实 UI 点选皮肤**：找含皮肤显示名的叶子节点 `.click()`，不要直接写 `activeId.value`——后者绕过框架的加载链（如 `onBaked`），是假绿灯。等加载完成后验 activeId 正确、canvas 存在、页面无「加载失败」字样。
2. **模型加载判据**：读 `internalModel.motionManager.definitions` 的组名/组数，配合截屏（压到 ≤200KB 再看）确认角色完整、贴图正常。
3. **动作播放判据**：对每个组调页面自己的播放入口（如 `app.playTrigger(g)`），随后读 `motionManager.state.currentGroup===g`。**必须真的跟随切换**才算播了；"函数存在""列表非空"都是状态标签，不算。
4. **阴性对照**：确认判据能区分好坏——把一个坏输入喂进去判据要变红。注意下面 vite 的坑。

### 踩坑
- **vite/SPA dev server 对不存在的路径也返回 200**（fallback 到 index.html）。⇒ **HTTP 200 不能当「资源存在」判据**。验资源存在要读 body 内容（真 motion3 是含 `Meta`/`Curves` 的 JSON），或直接用播放时的 `loadFail`/`currentGroup` 载荷判据。
- **本地服务默认绑 `127.0.0.1`，手机连不上**。要给同 WiFi 设备访问必须绑 `0.0.0.0` + 防火墙放行入站端口。页面内写死的 `http://127.0.0.1:<port>` 链接在手机上指向手机自己，需改成基于 `location.host` 的相对 URL 或让手机直连该端口的局域网 URL。
- **临时启动器要等端口探测通过再删**：进程读到脚本文件之前删掉会导致 `can't open file [Errno 2]`、端口拒连。先起进程 → `Start-Sleep` → 探测 200 → 再删。

## §29 用 CDP 验收 JS 内部出口：三条会让判据假红的前置（2026-12-16）

换任务也用得上的做法：当判据要读的是**页面 JS 内部变量/实例**（不是界面可见文本），而电脑控制插件只能看界面时，必须走 CDP。但 CDP 接通后还有三条能让「功能明明是好的」判据假红的前置，缺一不可。

### 三条前置（按执行顺序）
1. **确认 CDP target 归属**：别信固定端口。同一个端口可能是别的 WebView（本项目 9333 是 Nemesis 的 `msedgewebview2.exe`，不是画廊）。用动态端口 helper（如 `cdp_helper.open_page()`，走 `chrome_tree.launch` 内核级兜底）打开目标页，连上后先读一个只有目标页才有的出口确认身份。
2. **等被测 UI 就绪再操作**：页面加载后立刻切 tab/点击，DOM 可能还没渲染出目标项（本项目 `mTabs` 尚未生成 live2d tab，切 tab 返回 NO/NF，模型停在 login stub）。轮询到目标项出现且可用（非 disabled 类）再动手。
3. **绕开「播放中/初始化中」的前置拦截**：很多播放器有「当前动作没播完就不接受新动作」的门控。开场动作（本项目 `login`）常被判为「在播」，把被测动作拦掉 ⇒ 动作从没真正执行 ⇒ 读到的是初始态 ⇒ 假红。用页面自带的消融开关（本项目 `window.__l2PlayingGateOff=1`）只关这门拦截，**不动被验收的判据本身**。

### 判据设计
- **读载荷不读状态标签**：读实际播放组 / 参数实例值 / 集合大小，不读「函数存在」「字段非空」。
- **抓峰值不读稳态**：短动作播完自动回落，固定睡 N 秒读到的是回落后初态；播放后立即高频轮询抓峰值。
- **双向**：正向（null→Set）+ 反向（切回 idle→清空）都验，单向可能碰巧成立。
- **越界数字先分清通道**：同一参数在多套机制里量程不同（本项目 look 用 moc3 自身 min/max、react 用皮肤量程）。常态探针测到的越界可能是「预期通道」，别当回归判据。

**踩坑**：wincu 类电脑控制工具没有「执行 JS 读返回值」能力，遇到内部出口判据别在它上面耗；用户授权 CDP 后直接走。详见项目 TROUBLESHOOTING §697 / WF-239。

## §30 react 反应路径按皮肤量程钳制：同参数两套量程 + 三层判据（2026-12-16，version 1.10.142）

换任务也用得上的做法：同一个参数在不同交互通道里可能有**两套不同的合法量程**。鼠标跟随（look）用 moc3 自身 min/max——越界是常态、是游戏允许的姿态；点击反应（react）却要按皮肤 `l2d_para_range` 钳制（真源 C# `FixedReactRange`）。别把 look 的越界当回归，也别拿「同一探测越界数 24→0」当判据——两通道分开验。

### 实现落点
- 钳制走单一 helper（页面出口 `window.__l2ReactRangeClamp` + 诊断出口 `__l2ReactRangeDiag()`，后者保留最近 64 条 `{p,raw,lo,hi,out,clamped}`）。
- **每一处写 react 参数都要钳**：连续跟随 ticker 在写值前钳；tween 型反应算完 `to` 先钳再写 tween target，`step` 每帧 `setParameterValueById` 再钳一次（防 tween from 越界中途超标）。
- 无量程表 / 非 number / `rg.length<2` / 非有限 ⇒ 直通（对齐真源 `TryGetValue` 失败 skip）。
- look 写入通道一行都不动；不要给它套 react 量程。

### 三层判据（缺一层就是「装好了没接线」）
1. **动手前·静态取值链**：纯脚本逐行打印 模型/参数/轴/`raw`/`[lo,hi]`/钳后值 + 命中/未命中计数 + 样本断言；`--negate` 模拟量程表未加载=缺陷态，钳制数必须归零（6.6）。
2. **收尾·页面出口阴阳**：真调出口，阳性样本（超上界钳到 hi、超下界钳到 lo、未列参数直通）+ 阴性（清空量程表全直通）（6.5）。
3. **收尾·写入路径落钳**：出口对 ≠ 调用可达。驱动真实 ticker，读诊断日志载荷，确认 `clamped=true` 条目 >0 且参数集合正确。
4. **收尾·写入路径阴性对照**：加 `window.__l2ReactRangeBypass=1` 旁路开关（生产恒 0），把缺陷改回去——设 bypass=1 后同一驱动下 `clamped` 必须归 0。这一步才证明判据会变红、不是恒绿自证。

### 踩坑
- CDP `pg.ev()` 返回的是 JSON **字符串**：解包 `left,top,w,h=rect` 前先 `if isinstance(rect,str): rect=json.loads(rect)`，否则 `too many values to unpack`。
- rect 返回 `NOWRAP` = 没切到目标 tab；必须先点 tab（选 `dataset.k==='live2d'` 的项）。
- 切 tab 后模型仍要几十秒加载：`__l2ModelRef()` 要轮询等待（最多 60×0.5s），一出现就写会读到 null。
- bypass 开关只是判据的阴性对照，不是产品开关——收尾确认它保持 0。
- 相关判据脚本：`scripts/diag/react_range_valuechain_check.py`（静态取值链）、`scripts/diag/probe_react_range_clamp.py`（CDP 出口 + 写入路径 + bypass 阴性对照）。

## §46 跨动作状态钉住的授权要落在「真正开播的动作」上：owner 门取代代次门（2026-12-16，version 1.10.143）

### 症状与根因
- 模型动作播完后要让某些参数钉住末值（如符纸 Param162/163/164 = 1）。旧实现把授权判据放在 `_truthStateFor(g)` 里的 `hasOwnProperty(endValues, g)`：只要**传入的动作名**是 writer 就钉住（再配一个重置代次闸门）。
- 但 `play(newG)` 开头的 `captureActionState(lastGroup)` 传的是**上一个**动作名 —— 重置之后那个名字仍是 `touch_drag8` ⇒ writer 恒真 ⇒ 刷新代次、把 1 钉回去 ⇒ 「重置后播任意动作符纸复活」（5/5 复现）。
- 教训：授权判据绑在「谁被传进来」上，而不是「谁真的在被播放」上，就会被残留的 lastGroup 调用重新授权。

### 做法（三处，缺一不可）
1. **owner 表**：`window.__l2StateOwners[modelKey][param] = 值`。`_truthStateFor` 的 endValues 段只读 owner（不看 keyAct / 代次），值取 `endValues[动作]` 而不是全表最后一个。
2. **唯一授予点** `_grantStateOwnersFor(g)`：在 `play(g)` 里、`_ownTruth=_truthStateFor(g)` 之前调用；仅当 g 本身是某参数 `endValues` 的键才把 `endValues[g]`（非零）写入 owner。captureActionState / 回落路径不授予。
3. **重置清空** `_resetInter`：`window.__l2StateOwners[sk.key]=Object.create(null)`，并继续保留一次性 `__l2ResetSkipCapture` 跳过重置触发的第一次 capture；删除 gen 计数。

### 判据
- 复现脚本 `scripts/diag/repro_reset_then_play.py`：贴满 → 重置 → 逐个播 `touch_idle1 / idle2 / main_3 / idle1 / home`，五个都仍 0 才 PASS。
- 回退不丢：`verify_talisman_persist.py`（6 次采样全 1）；重置清空：`verify_reset_clears_talisman.py`；再贴能回到 1：`verify_talisman_retrigger.py`（replayN=1）。
- 重置与动作结束回退有竞态（点重置时动作还没结束，可能读到 currentGroup=''），探针里不要以单次读数定性，重跑复验。

## §47 跨动作状态从「补丁闸门」升级为「有主人的容器」三件套（2026-12-16，version 1.10.144）

### 适用判断
- §46 的 owner 门 + `__l2ResetSkipCapture` 只堵住授予点的一种误判，仍是**散落在计数器/一次性标记里的补丁**：同类「重置后复活」「动作结束回退」会换个入口重犯。
- 要**系统性**消除整类参数状态 bug（值 / 主人 / 归位语义统一），用本节三件套，不要再叠闸门。

### 三件套（各自独立、可单测）
1. **纯函数判 writer**（`l2d_param_flag.js`）：把 `updateParameterUpdateFlag` 按真源 `live2dpainting.lua` 抽成 8 分支纯函数；`writesParam(row)` = type 白名单 + 数据回退（`origin==='motion_curve'` / 非空 `endValues` / 非空 `writtenBy`）；`isWriterAction(endValues, action)` 判 owner 授予。
   ⚠️ **`writesParam` 只能接在 grant 阶段，不能接写回层按参数名过滤** —— zone toggle 参数（Stock1/Stock2/ShoseOff/Cloth*）不在 `stateParams`，按名查会被误杀（§216 已否证）。
2. **有主人的状态容器**（`l2d_state_store.js`）：每条 = `{value, startValue, owner, src}`；`grant` 写值+主人并同步 `window.__l2StateOwners` 镜像；`reset = value归位 + owner清空`；**没有 owner 的值不参与写回**。`reset` 后只 `set()` 不复活，必须重新 `grant()`。
3. **页面六处接线**：script 标签 → store 实例 → owner 读值改走 `getOwned` → grant 用真 writer + `writesParam` → 删掉 `__l2ResetSkipCapture`/`__l2StateHoldGen` 两道闸门 → 写回保持单一 `paramExec.put`（靠 pins 无主人不进写回，新增 put 会造成双写、破坏 census「distinct callers=1」）。

### 判据（比 §46 更严：必须带负面对照）
- 单测：`test_param_flag.py` 11/11、`test_state_store.py` 6/6；取值链 `writes_param_valuechain_check.js <skin>` 打印每级实际值（AGENTS 6.6「先跑取值链再写页面」）。
- 活体：`verify_state_store_talisman.py` 五步 —— 贴满→重置→播 idle21 **不复活**→重贴恢复→**负面对照**（reset 后手动 grant owner，播 idle21 应复活=1）。阴性必须复活才证明前四步的绿不是恒绿（AGENTS 6.5）。
- **可见外置 Edge**：判据脚本设 `AL_HEADED=1`，`gallery_ui_shots.Page` 据此去掉 `--headless=new`（chrome_tree 的 Job Object 强杀兜底照旧生效）；既符合用户「真实浏览器验证」长期要求，又保持 CDP 读 core 内部值的能力。屏幕坐标命中（`__L2_LOCALHITALL`）在无头固定分辨率才准，可见窗口下改用**页面出口 `__l2play(group)`** 直接播 writer 动作，绕开坐标且仍走产品真实 play 链。
- 残留自检：`Get-CimInstance Win32_Process -Filter "Name='msedge.exe'" | Where-Object { $_.CommandLine -match 'azur\\.diag' }` 必须为空。
