# SIREN vs 我们：Live2D「命中检测 + 拖拽」全量源码差异

日期：2026-11-30
性质：只读审计（除本文件外未改任何文件，未 git commit）
对照对象：
- SIREN：`.diag/ref_siren/SIREN-main/src/`（7 个必读文件逐行读完）
- 我们：`gallery_src/index.html`（18191 行单文件，命中/拖拽/相机相关段落逐段读完）
- 坐标判定基准：`Output/gallery_v2/vendor/live2d/pixi-live2d-display-cubism4.min.js`（5726 行，逐实现读）

> 判据口径：每个结论都给「文件:行号 + 代码片段」。需要额外运行证据的地方明确写 **未判定 + 所需证据**，不写推测。

---

## 0. 先给结论（四个问题）

| # | 一句话答案 |
|---|---|
| 1 | 两个 API **确实是两个坐标系**（`core.getDrawableVertexPositions` = Cubism 原生 V 坐标；`internal.getDrawableVertices` = 本地像素坐标），但我们**没有混用**：`geomOf` 用前者、命中点用 `P2V` 转到同一 V 空间，SIREN 用后者、`toModelPosition` 转到同一本地像素空间——**两边各自自洽、几何等价，用户怀疑的「我用错坐标系」不成立**。 |
| 2 | SIREN **必须命中 drawable 才开机器**，画布任意处按下不会开机器；名单 = `meshHitTest` 命中集 ∩ `internal.hitAreas` ∩ `ship_l2d.entries` 的 `draw_able_name`，取 `zoneOrder` 最大者胜。 |
| 3 | 基础集合**相同**（两份 `ougen_8.model3.json` 的 HitArea Id 集合逐项一致，44 个），但机制不同：我们是 `settings.hitAreas ∪ 补充的 TouchDrag*（排除19/20）`、Name 为驼峰，SIREN 仅 `settings.hitAreas`、Name 为小写；当前数据下实际命中集合相同。 |
| 4 | 相机「任意处接管」是 **SIREN 源码里不存在的路径**，以此声称「对齐 SIREN」是错的；它是否功能上错取决于 SIREN 运行时 `TouchDrag20` 是否落在画布内——**未判定，需 SIREN 运行时证据**。 |

---

## 1. 逐项对比表

| 功能 | SIREN 怎么做（文件:行号 + 关键代码） | 我们怎么做（行号 + 关键代码） | 差异 | 谁对（依据） |
|---|---|---|---|---|
| 命中几何的顶点来源 | `interaction/hitTest.js:38` `const positions = internal.getDrawableVertices(index);` → vendor `min.js:5417-5429` = 原生坐标 ×ppu + 原点平移 + y 翻转 = **本地像素坐标** | `gallery_src/index.html:7583` `const p=core.getDrawableVertexPositions(ha.idx);` → vendor `min.js:1114-1116` = `_model.drawables.vertexPositions[idx]` = **Cubism 原生 V 坐标** | 坐标空间不同（差 ppu 缩放+y翻转+原点平移），但各自与命中点同空间 | **两边都对**。vendor `min.js:5423-5427` 给出两空间的显式互逆公式；见 §2.1 |
| 屏幕点→命中空间 | `hitTest.js:32-33` `const point={x,y}; model.toModelPosition(point,point);` → vendor `min.js:4932-4946` `worldTransform.applyInverse` + `localTransform.applyInverse` = **本地像素** | `index.html:15162-15164` `const lp=mdl.toLocal(...); const pv=P2V(lp.x/ppu, lp.y/ppu);` → `P2V` 定义在 `:7464-7465` `({x:px-cux/2,y:cuy/2-py})` = **V 坐标** | 转换目标空间不同 | **两边都对**。SIREN 与 vendor `hitTest`(min.js:4926-4930) 同空间；我们与 `core.getDrawableVertexPositions` 同空间；两者由 `min.js:5425-5426` 互逆，点变换与顶点变换匹配 |
| 命中形状 | `hitTest.js:39-56` 用 `core.getDrawableVertexIndices(index)` 真实三角形索引，逐三角 `pointInTriangle`（`:10-20`） | `index.html:7586-7588` 仅当 `p.length===8` 构造 quad，`hitAll:7750-7752` 用固定 strip `(v0,v1,v2)+(v1,v3,v2)`；非 4 顶点退包围盒（`:7753-7754`） | SIREN 支持任意多边形；我们只对 4 顶点 quad 精确 | **SIREN 更通用**；但对本项目 `hitAreas` 全是 4 顶点 `Touch*` 判定区，两者几何等价（strip 序=凸包已在本项目 5 模型实测）。非 `Touch*` 的任意网格 diff 属潜在差异 |
| 多命中排序 | `hitTest.js:57-60` `order:core.getDrawableRenderOrders()[index]`；`hits.sort((p,q)=>q.order-p.order)` = **渲染序降序（最上层在前）** | `hitAt:7857-7863` 用 `_dp=dpIndexOf()`，`if(p>bestP){bestP=p;best=c;}` = **dragParts 名单下标最大者胜** | 排序键不同（渲染序 vs 名单序） | **不直接可比**：SIREN 分两段（机器路由用名单序、反应路径用渲染序），见 `gestures.js:54` 与 `actions.js:173-184`；我们只有名单序一套。SIREN 分层更清晰 |
| 可见性过滤 | `hitTest.js:24` 明示「不过滤不透明度」，纯几何；`runtime.js:293-302 firstVisibleHit` 按手势挑族不查 vis | `hitAll:7718-7755` 不判 vis（`:7719-7745` 有反编译铁证）；`visOf:7684-7699` 只做诊断不参与裁决 | 一致（都不按 vis 一票否决） | **一致**。SIREN `gestures.js:35` 与我们的 `:7720-7743` 都基于 `renderer.enabled` 恒 true 的同一反汇编结论 |
| 机器触发前提 | `gestures.js:88-98` `const zones=machineZonesAt(x,y); if(zones.length) machineConsumed=ctx.orch?.onDown(zones[0],...)`；`machineZonesAt:38-55` 要求 `meshHitTest` 命中且 `areas[name]?.index!==undefined` 且 `zoneOrder(name)>=0` | `index.html:15475-15563` `const nm=localHit(...); const dgs=dragForAll(sk.key,nm); if(dg && !stateFind(nm)){...dragDown={...}}` | 都要命中 drawable；我们多了 `stateFind` 前置 | **一致**：均为命中驱动，无任意处开机器（相机块例外，见下行） |
| 机器名单来源 | `machineZonesAt:44-54`：`areas=model.internalModel.hitAreas`（vendor `min.js:4343-4347` = `settings.hitAreas`）；过滤用 `orch.zoneOrder(name)` → `orchestrator.js:92-96` → `machines`（`:48` `config.entries.map(...)` = `<id>.l2d.json` 的 `draw_able_name`，`machine.js:32`） | `index.html:2130-2148` `DRAG_MAP` 来自 `ship_l2d_map.json` 的 `kind==='drag'` 行；`dragForAll:2160-2166`；`hitAreas:7466-7469` + 补全 `:7473-7501` | 数据源同为 ship_l2d，但我们多补 `TouchDrag*`；SIREN 名字匹配去掉非字母数字（`orchestrator.js:76-84`），我们统一 `toLowerCase`（`:2140`） | **SIREN 的归一化更稳**（`touch_drag20` vs `TouchDrag20` 用 `replace(/[^a-z0-9]/g,'')`）；我们靠两侧数据都是驼峰规避了 |
| 同点多机器 | `orchestrator.js:148-154` `for(const m of ms) m.onDown(...)` —— **全部机器同时 startDrag**；`gestures.js:47-54` 仅决定 zone 赢家用于分类 | `index.html:2159-2166 dragForAll` 返回全部条目，但 `:15523-15528` 只挑**一条** `_pick` 建单个 `dragDown` | **真实差异**：SIREN 同区多台机器并行按压（wuzang_3 TouchDrag2 四台协同），我们只驱动一条 | **SIREN 对**。依据 `orchestrator.js:148-152` 注释与 `machinePointer.js:10-11` 每台各自 `_active` |
| 坐标缩放系数 | `camera.js:27-28` `DRAG_REF_WIDTH=1920`；`:82` `ctx.dragScale=DRAG_REF_WIDTH/(viewW*ctx.fill())`；`gestures.js:29-31` `dragPos(p)=p*ctx.dragScale` | `index.html:15684` `const dx=e.clientX-dragDown.startX`；`:15828-15831` `off/off0` 直接除 `offset_x` | SIREN 把 CSS px 换算成游戏 1080p 屏幕 px；我们直接用 CSS px | **依赖数据口径**：SIREN 的 `offset_x` 以游戏屏幕 px 计，必须缩放；我们的 `ship_l2d_map.json` 的 `offset_x` 也源自同一张表 ⇒ 我们**缺这层缩放**，是真实差异（手感随视口宽变化） |
| 点击/拖拽阈值 | `math.js:4-7` `CLICK_RADIUS=30, CLICK_TIME=0.5, CLICK_CONFIRM=0.1`；`machinePointer.js:66-87` 双条件+0.1s 确认窗 | `index.html:16444-16445` `const isClick=_cdx<30&&_cdy<30&&heldMs<500` | 我们无 0.1s 确认窗（直接播放）；SIREN 有 | **SIREN 更完整**。数值 30px/0.5s 已对齐（`:16419-16445`） |
| 回弹/固化 | `machinePointer.js:53-56 commitDragBase`；`:62-65` revert>0 排回弹；`machineStep.js:42-51` 到点回 startValue | `index.html:16170-16187` 按 revert 分流保留/清 target；`:16335-16373` 吸附后 `l2dRevertStart` | 语义一致（revert=延迟ms、目标恒 startValue、-1 不回弹） | **一致** |
| 相机任意处接管 | **无此路径**。`gestures.js:88-98` 唯一开机器入口，要求 `zones.length>0`；`:35` 明示「泊位在画布外的仍物理不可达」 | `index.html:15565-15612` `if(!panMode && !dragDown && window.__l2CameraDragOn!==false){...}` 扫 `/camera/i` 行，`if(!stateDown&&!cosDown&&!splitDown&&!relDown)` 就建 `dragDown` | **SIREN 完全没有的额外路径** | **与 SIREN 不一致（确定）**；功能对错需 SIREN 运行时证据，见 §2.4 |
| 松手反应路径 | `gestures.js:125-146` 机器未消费时 `meshHitTest` → `handleHitAreas(hits)`；`actions.js:173-184` 过滤掉机器注册区再播 | `index.html:16526-16559` 命中即触发，无面积裁决；机器区与反应区共用 `hitAt` | 我们无「机器区不落反应路径」过滤 | **SIREN 更严谨**（`actions.js:176` 注释：避免绕开机器状态直播动作） |

---

## 2. 四个问题的逐条判定

### 2.1 问题 1：`getDrawableVertices` vs `getDrawableVertexPositions`，坐标是否相同？`toModelPosition` 转成什么空间？

**判定：两个 API 不是同一坐标空间。用户怀疑的「我用错坐标系」不成立——两边各自自洽。**

#### 证据 A：vendor 里 coreModel 层的两个 API 是同一个函数的别名，返回 Cubism 原生坐标

`Output/gallery_v2/vendor/live2d/pixi-live2d-display-cubism4.min.js:1102-1116`：

```js
getDrawableVertexIndexCount(drawableIndex) {
  return this._model.drawables.indexCounts[drawableIndex];
}
getDrawableVertices(drawableIndex) {
  return this.getDrawableVertexPositions(drawableIndex);   // ← 完全等价别名
}
getDrawableVertexIndices(drawableIndex) {
  return this._model.drawables.indices[drawableIndex];
}
getDrawableVertexPositions(drawableIndex) {
  return this._model.drawables.vertexPositions[drawableIndex]; // ← Cubism 原生数组
}
```

#### 证据 B：vendor 里 internalModel 层的 `getDrawableVertices` 做了坐标变换

同文件 `min.js:5417-5429`：

```js
getDrawableVertices(drawIndex) {
  if (typeof drawIndex === "string") {
    drawIndex = this.coreModel.getDrawableIndex(drawIndex);
    ...
  }
  const arr = this.coreModel.getDrawableVertices(drawIndex).slice();
  for (let i = 0; i < arr.length; i += 2) {
    arr[i]     = arr[i]     * this.pixelsPerUnit + this.originalWidth / 2;
    arr[i + 1] = -arr[i + 1] * this.pixelsPerUnit + this.originalHeight / 2;
  }
  return arr;
}
```

⇒ `internal.getDrawableVertices(idx) = (Vx·ppu + W/2, −Vy·ppu + H/2)` = **本地像素坐标**（左上原点、y 向下、单位 = ppu×模型单位）。
⇒ `core.getDrawableVertexPositions(idx)` = 上式括号里的 `(Vx, Vy)` = **Cubism 原生 V 坐标**（画布中心原点、y 向上、单位 = 模型单位）。

**结论：两者相差 `×ppu + 原点平移 + y 翻转`，不是同一空间。**

#### 证据 C：`toModelPosition` 把屏幕点转成「本地像素坐标」，不是 V 坐标

同文件 `min.js:4926-4946`：

```js
hitTest(x, y) {
  tempPoint.x = x; tempPoint.y = y;
  this.toModelPosition(tempPoint, tempPoint);
  return this.internalModel.hitTest(tempPoint.x, tempPoint.y);
}
toModelPosition(position, result = position.clone(), skipUpdate) {
  if (!skipUpdate) { ... this.displayObjectUpdateTransform(); }
  this.transform.worldTransform.applyInverse(position, result);
  this.internalModel.localTransform.applyInverse(result, result);
  return result;
}
```

再看 `min.js:4352-4361`（internalModel 的命中判定）：

```js
isHit(hitAreaName, x, y) {
  const drawIndex = this.hitAreas[hitAreaName].index;
  const bounds = this.getDrawableBounds(drawIndex, tempBounds);
  return bounds.x <= x && x <= bounds.x+bounds.width && bounds.y <= y && y <= bounds.y+bounds.height;
}
getDrawableBounds(index, bounds) {
  const vertices = this.getDrawableVertices(index);   // ← 本地像素坐标
```

⇒ SIREN `hitTest.js:33 model.toModelPosition(point,point)` 得到的点与 `internal.getDrawableVertices`(`:38`) 是**同一本地像素空间**。这正是 vendor 自带 `hitTest` 的空间，SIREN 只是把包围盒判定换成三角形判定（`hitTest.js:3-4` 原注释）。

#### 证据 D：我们的做法是另一套自洽空间

`gallery_src/index.html:7459-7465`：

```js
/* 两套坐标系：getDrawableVertexPositions 返回 V=Cubism 原生坐标（画布中心为原点、y 向上），
   而 toLocal()/ppu 得 P=左上角原点、y 向下。换算：Vx=Px-cux/2，Vy=cuy/2-Py。 */
const cux=im.width/ppu, cuy=im.height/ppu;
const P2V=(px,py)=>({x:px-cux/2, y:cuy/2-py});
```

`index.html:15162-15164`：

```js
const localHit=(cx,cy)=>{ const r=wrap.getBoundingClientRect();
  const lp=mdl.toLocal(new PIXI.Point(cx-r.left, cy-r.top));
  const pv=P2V(lp.x/ppu, lp.y/ppu); return hitAt(pv.x, pv.y); };
```

`hitAll` 的几何来源 `index.html:7583`：`const p=core.getDrawableVertexPositions(ha.idx);` = V 坐标。
⇒ 我们的点（P2V 输出）与顶点（`core.getDrawableVertexPositions`）**都是 V 坐标，同一空间**。

#### 由证据 B 推出的互逆关系（证明两边几何等价）

`min.js:5425-5426` 给出 `localPx = (Vx+cux/2)·ppu, localPy = (cuy/2−Vy)·ppu`。
我们的 `P2V(lp.x/ppu, lp.y/ppu)` 展开即 `(Vx, Vy)`。
⇒ **在 `layout` 缺省（当前 ougen_8 两份 model3 都 `layout=null`，已只读核对）的前提下，两个实现是同一个点集的同一个仿射变换下的表示，三角形内点判定结果必然相同。**

⚠️ 非缺省 `layout` 的限定：vendor `min.js:4332-4341` 还会对 internal 施加 `localTransform`（按 `layout.width/2` 缩放 + 偏移）。我们的 `P2V` 只做了 `/ppu + 原点平移`（`:7464-7465`），没有消掉 `localTransform`；SIREN 的 `toModelPosition`（`min.js:4944`）则显式 `localTransform.applyInverse`。⇒ 若某模型带 `HitAreas` 以外还有显式 `Layout`，两套判据会分叉，SIREN 正确、我们需补 `internal.localTransform.applyInverse`。当前样本未触发，**判定：未触发的潜在风险，非现行 bug**。

**最终判定：用户怀疑的「我用了 core.getDrawableVertexPositions 导致坐标系错」不成立。SIREN 与本实现各自正确，差异属于坐标基准选择（本地像素 vs 原生 V），不是 bug。**

---

### 2.2 问题 2：SIREN 拖拽是命中 drawable 才开机器，还是画布任意处？名单从哪来？

**判定：必须命中 drawable 才开机器，画布任意处不会开机器。**

`src/l2d/gestures.js:88-99`：

```js
const zones = machineZonesAt(x, y);
...
if (zones.length)
  machineConsumed = ctx.orch?.onDown(zones[0], dragPos({ x, y })) ?? false;
```

`src/l2d/gestures.js:38-55`：

```js
function machineZonesAt(x, y) {
  const model = ctx.model;
  const orch = ctx.orch;
  if (!orch || !model || !model.visible) return [];
  const hits = meshHitTest(model, x, y);          // ← 命中 drawable
  const areas = model.internalModel.hitAreas ?? {};
  const zones = [];
  for (const name of hits) {
    const order = orch.zoneOrder(name);
    if (order < 0) continue;                       // ← 不在 ship_l2d 名单 ⇒ 排除
    if (areas[name]?.index !== undefined) {
      zones.push({ name, order });
    }
  }
  return zones.sort((a, b) => b.order - a.order).map((z) => z.name);
}
```

**名单来源（两条）**：
1. 命中集合：`model.internalModel.hitAreas` —— vendor `min.js:4343-4347` `setupHitAreas()` 从 `settings.hitAreas`（model3.json 的 `HitAreas`）用 `getDrawableIndex>=0` 过滤构造；
2. 过滤/排序键：`orch.zoneOrder` —— `src/dragmachine/orchestrator.js:92-96`：

```js
zoneOrder(zoneName) {
  const first = this.machinesForZone(zoneName)[0];
  return first ? this.machines.indexOf(first) : -1;
}
```

`this.machines` 来自 `orchestrator.js:48` `config.entries.map((e)=>new DragMachine(e,this))`，即 `<id>.l2d.json`（ship_l2d 烘焙产物）的 entries；`machine.js:32` `this.drawAbleName = entry.draw_able_name || ""`。
名字归一化 `orchestrator.js:76-84`：小写 + 去非字母数字，因为 `HitAreas.Name` 是 `touch_drag20`、`draw_able_name` 是 `TouchDrag20`。

**「泊位在画布外不可达」是 SIREN 明说的**：`gestures.js:35`：

> 隐藏但在位的标记与可见标记同等路由，泊位在画布外的仍物理不可达。

**最终判定：SIREN 无「任意处开机器」入口；所有机器启动都必须先通过 `meshHitTest` 命中 drawable。**

---

### 2.3 问题 3：我们的 `localHit` 命中集合与 SIREN 的 `hitAreas` 是不是同一批？

**判定：基础集合相同（44 个 Id 逐项一致），但构造机制不同；当前数据下实际命中集合相同。**

#### 证据：两份 model3 的 HitArea Id 集合逐项一致

只读比对（PowerShell `ConvertFrom-Json`）：

```
ours  = D:\azurlane-assetbundle-toolkit\Output\Live2D\ougen_8\ougen_8.model3.json
siren = D:\azurlane-assetbundle-toolkit\.diag\ref_siren\SIREN-main\models\ougen\ougen_8\ougen_8.model3.json
ours=44 siren=44
ID集合逐项完全一致
```

#### 差异 1：我们额外补了 moc3 未登记的 `TouchDrag*`

`index.html:7466-7469`（基础，与 SIREN 同源）：

```js
const hitAreas=(mdl.internalModel.settings.hitAreas||[]).map(a=>{
  let idx=-1; try{ idx=core.getDrawableIndex(a.Id); }catch(e){}
  return idx<0 ? null : {name:a.Name, idx};
}).filter(Boolean);
```

`index.html:7488-7500`（SIREN 没有这一层）：

```js
const _knownIdx=new Set(hitAreas.map(h=>h.idx));
for(let i=0;i<_ids.length;i++){
  const id=String(_ids[i]);
  if(!/^TouchDrag(\d+)$/i.test(id)) continue;
  const _dn=parseInt(id.match(/(\d+)$/)[1],10);
  if(_dn===19 || _dn===20) continue;   // 场景外拖拽标记，不计入可见互动区
  ...
  if(_knownIdx.has(ix)) continue;      // 同一个 drawable 已登记过 ⇒ 不重复补
  hitAreas.push({name:nm, idx:ix});
  _knownIdx.add(ix);
}
```

SIREN 侧只有 vendor `min.js:4343-4347` 的 `setupHitAreas()`，无补充逻辑。

#### 差异 2：Name 大小写语义不同

只读比对同一批 44 项：

```
Name差异数=44
TouchIdle12 ours=TouchIdle12 siren=touch_idle12
TouchDrag6  ours=TouchDrag6  siren=touch_drag6
...
```

- ours：`Id=Name`（驼峰），所以 `dpIndexOf:7805-7823` 的 `idx[String(d).toLowerCase()]` 与 `dragForAll:2163` 能对上；
- SIREN：`Name=小写下划线`，`orchestrator.js:76-84` 用去分隔符归一化来对齐 `draw_able_name`。

#### 判定

- **当前 ougen_8 数据下实际命中 drawable 集合相同**：两份 model3 的 44 个 Id 完全一致、都是 `Touch*`（4 顶点 quad）；ours 的 `hitAreas` 已含全部 44，补充循环在 `_knownIdx` 已覆盖时不再添加（`:7496`），`TouchDrag19/20` 本就在 HitAreas 里（跳过不影响其存在）。
- **机制不是同一批**：ours = `settings.hitAreas ∪ moc3 未登记 TouchDrag*（排除19/20）`；SIREN = 仅 `settings.hitAreas`。
- **未判定项**：moc3 内是否存在未被 model3 HitAreas 登记的 `TouchDrag5/8/9/10` 等 drawable。判据：在页面读 `core.getDrawableIds()` 与 `hitAreas.map(h=>h.idx)` 求差集；若非空，ours 会比 SIREN 多命中这些 drawable。此项不影响上述 44 个 HitArea 的结论。

---

### 2.4 问题 4：相机「任意处接管」是不是错的？

**判定分两层。**

#### 层 1（确定）：这是 SIREN 源码里不存在的路径，声称「对齐 SIREN」是错的

SIREN 唯一开机器入口 `gestures.js:88-98` 要求 `zones.length>0`；`machineZonesAt:38-55` 要求 `meshHitTest` 命中 drawable；`gestures.js:35` 明说「泊位在画布外的仍物理不可达」。

我们的额外路径 `index.html:15565-15612`：

```js
/* ===== 相机类参数的「画面级拖拽」（2026-11-30，对照 SIREN 定案）=====
   实测 SIREN 的「分屏可拖」就是拖 MoveCamera（整幅画面平移）... */
if(!panMode && !dragDown && window.__l2CameraDragOn !== false){
  ...
  for(var _ri=0;_ri<_rowsAll.length;_ri++){
    var _rr2=_rowsAll[_ri];
    if(_rr2 && _rr2.kind==='drag' && _rr2.param
       && /camera/i.test(String(_rr2.param))){ _camCfg=_rr2; break; }
  }
  ...
  if(!stateDown && !cosDown && !splitDown && !relDown){
    dragDown={cfg:_camCfg, startX:e.clientX, startY:e.clientY, ...};
    ...
  }
}
```

⇒ SIREN 中画布任意处按下必然 `zones.length===0` ⇒ 不会 `orch.onDown` ⇒ MoveCamera 不会被驱动。我们的块在任何未命中点建 `dragDown(MoveCamera)`，**与 SIREN 行为不同，这是确定的源码事实**。

#### 层 2（未判定）：注释里的依据「实测 SIREN 的分屏可拖就是拖 MoveCamera」是否成立

- `ougen_8` 的 `l2d.json` 唯一有 `offset_x` 的行确实是 `TouchDrag20 → MoveCamera, offset_x=200`（只读核对 `.diag/ref_siren/SIREN-main/models/ougen/ougen_8/ougen_8.l2d.json`，47 行里唯一 `offset_x≠0`），与注释一致；
- 但 SIREN 的 `TouchDrag20` 走的是 `machineZonesAt` 命中路径，同样受「泊位在画布外不可达」约束（`gestures.js:35`）。`docs/DIAG_ougen8_split_driver_20261130.md:57-66` 实测的是**我们页面**里 `TouchDrag20` 屏幕位置 `x=-231,y=-97`（画布外），未提供 SIREN 侧数据；注释里的 `x≈-15274` 同样是我们口径的数。

**未判定**：SIREN 运行时 `TouchDrag20` 的 drawable 是否落在画布内、`meshHitTest` 能否命中 `touch_drag20`。
**所需证据（二选一）**：
1. 在 SIREN 页面读 `internal.getDrawableVertices(index_of_TouchDrag20)` 经 `model.toGlobal` 得屏幕坐标，与画布 rect 比对；
2. 在 SIREN 页面对画布网格逐点调 `meshHitTest(model,x,y)`，看结果是否包含 `touch_drag20`。

**若证据显示 SIREN 里 TouchDrag20 也在画布外**，则 SIREN 同样拖不动相机，「对齐 SIREN」理由不成立，该块属于**有意的功能扩展而非对齐**；
**若能命中**，则该块仍是「任意处接管」的额外路径（SIREN 只在命中时开机器），对齐说法依旧不成立，但至少目标参数一致。

---

## 3. 必须回答的判据复核（防止「定义存在≠调用可达」）

- `internal.getDrawableVertices` 被调用：SIREN `hitTest.js:38`（已读）、`camera.js:156`、`interaction/hints/route.js`（grep 命中）。
- `core.getDrawableVertexPositions` 被调用：我们 `index.html:7583`（`geomOf` 内）、`:15044`（`calibBoxOf`）。
- `meshHitTest` 出口可达：`interaction/index.js:13` 导出 → `gestures.js:2` 导入 → `gestures.js:43/135` 调用。
- `machineZonesAt` → `orch.onDown` → `DragMachine.onDown`：`gestures.js:98` → `orchestrator.js:149-154` → `machine.js:261-263` → `machinePointer.js:4`。链路完整。
- 相机块开关 `window.__l2CameraDragOn`：`index.html:15575/15577` 定义与使用同处，默认 `!==false` ⇒ 默认开启。

---

## 4. 与旧调研文档的关系

- `docs/PLAN_split_unify_20261130.md`、`docs/DIAG_ougen8_split_driver_20261130.md` 的**载荷级结论**（`Param373` 无 drag 行、`TouchDrag20→MoveCamera` 是唯一 offset 行、44 行对 44 行）与本报告一致，可继续作为数据事实使用。
- 其**方向性猜测**「SIREN 的『分屏可拖』就是拖 MoveCamera」未获 SIREN 源码支持：SIREN 无任意处接管、且受「画布外不可达」约束。本报告把它降级为 **未判定**，见 §2.4。
- `PLAN_split_unify_20261130.md` 里「屏幕换算口径错、命中带在画布外」一节（§2.2）讨论的是 `splitScreenX` 的窄带路径，与本报告 §2.1 的 `hitAll/hitAt` 判定区几何不是同一条路径；不要混为一谈。

---

## 5. 差异优先级（供后续决策，非本轮改动）

1. **P0 语义差异**：相机任意处接管 —— SIREN 无此路径；先补 §2.4 的 SIREN 运行时证据再决定是否保留。
2. **P1 真实差异**：同点多机器 SIREN 并行 startDrag（我们只挑一条）；`dragScale` 缩放缺失（我们直接用 CSS px）。
3. **P2 结构差异**：排序键（渲染序 vs 名单序）、三角形索引（真实 index buffer vs strip 假设）、反应路径未过滤机器区、无 0.1s 点击确认窗。
4. **非缺陷**：坐标基准选择（本地像素 vs 原生 V）——两边各自自洽，等价。
