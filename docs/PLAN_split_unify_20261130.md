# ougen_8 分屏线可拖动 —— 方案 + 单样本验证

日期：2026-11-30
目标页：`http://127.0.0.1:8777/gallery_v2/index.html?ship=ougen_8`
任务：让 ougen_8 的分屏线可拖动（游戏内可拖、SIREN 可拖、我们不行）

> **状态摘要（先看这段）**
> - 真源语义：已逐条取全（含行号），见 §1。
> - 我们为什么拖不动：**根因已定位到载荷级**，且是两层阻断，见 §2。
> - 方案：见 §3（迁到通用拖拽机 + 一条等价 drag 行），可直接抄的补丁见 §6.5。
> - 单样本验证：**阳性判据当前 FAIL（可复现）**；实现与部署验证被宿主 shell 故障
>   （`spawn D:\DSH NEXT\DSH NEXT.exe EACCES`）中断，见 §4 / §6。
> - 一个方向性发现：**`Param373` 在权威配置里根本没有 drag 行**，见 §2.4 ——
>   建议 parent 先决定是否继续沿 Param373 走。
> - **本文件是本轮唯一交付物；`gallery_src/index.html` 一行未改。**（原因见 §6）

---

## 1. 真源语义（`D:\AzurLaneLuaScripts\CN\view\ship\live2ddrag.lua`）

逐条，行号对应该文件。

### 1.1 构造与字段（`:11-60`）

| 行 | 语义 |
|---|---|
| `:21` | `parameterName = slot1.parameter` |
| `:23` | `startValue = slot1.start_value or 0` |
| `:24-27` | `range = slot1.range`，缺省 `{0,0}` |
| `:28-32` | `offsetX = slot1.offset_x`；**`if offsetX == 0 then offsetX = nil`** |
| `:34-38` | `offsetY = slot1.offset_y`；同样为 0 时置 nil |
| `:40` | `smooth = slot1.smooth / 1000`（毫秒→秒） |
| `:41` | `smoothRevert = slot1.revert_smooth / 1000` |
| `:42` | `revert = slot1.revert`（**>0 = 松手等这么多 ms 后回 startValue**；-1/缺省 = 不回弹） |
| `:43` | `ignoreReact = slot1.ignore_react == 1` |
| `:48` | `ignoreAction = slot1.ignore_action == 1` |
| `:49` | `dragDirect = slot1.drag_direct`（**只做符号约束，不选轴**） |
| `:50` | `rangeAbs = slot1.range_abs == 1` |
| `:51` | `partsData = slot1.parts_data`（松手吸附档位） |

### 1.2 初始化（`:88-118`）

```
:90-92   parameterValue / parameterStartValue / parameterTargetValue = startValue
:103-107 offsetDragX / offsetDragY / offsetDragTargetX / offsetDragTargetY = startValue
:105     rangeOffset = range[2] - range[1]
```

⇒ 三个「值」都从 `startValue` 起，`offsetDrag*` 是**绝对参数值**，不是位移量。

### 1.3 按下 `startDrag`（`:235-254`）

```lua
:236-238  if slot0.ignoreAction and slot0.l2dIsPlaying then return end   -- 播动作期间不启动
:242-243  if not _active then _active = true
:244-245      mouseInputDown = Input.mousePosition ; mouseInputDownTime = Time.time
:248-250      if table.contains({DRAG_DOWN_ACTION}, actionTrigger.type) then actionListIndex = 1
:252          parameterSmoothTime = smooth
```

### 1.4 拖动 `updateDrag`（`:688-712`）★ 命门

```lua
:689-691  if not slot0.offsetX and not slot0.offsetY then return end   -- ★★ 没有灵敏度就完全不动
:695      if slot0._active then
:698-700      if offsetX and offsetX ~= 0 then
:699              offsetDragX = offsetDragTargetX + (mouse.x - mouseInputDown.x) / offsetX
:702-704      if offsetY and offsetY ~= 0 then
:703              offsetDragY = offsetDragTargetY + (mouse.y - mouseInputDown.y) / offsetY
:711      _parameterUpdateFlag = true
```

**语义要点（与我们的实现根本不同）**
1. 位移是**相对按下点**的差，除以 `offset_x`（灵敏度，单位 px/参数单位）。
2. 累加的基是 `offsetDragTargetX`（上一次松手固化的值），所以可以反复拖、可续拖。
3. **`offset_x` 为 0 或缺失 ⇒ `updateDrag` 第一行就 return**，参数一个像素都不会动。
4. 真源这里**不写参数**，只更新 `offsetDragX`；真正落值在别处（见 1.6）。

### 1.5 松手 `stopDrag`（`:256-280`）

```lua
:258          _active = false
:260          setParameterRevert()        -- revert>0 才排回弹
:262-264      if offsetDragX then offsetDragTargetX = fix(offsetDragX, range, rangeAbs, dragDirect)
:270          checkResetTriggerTime()
:277          updatePartsParameter()       -- ★ 吸附档位
:278          saveData()
```

`setParameterRevert`（`:282-287`）：`parameterToStart = revert/1000`，`parameterSmoothTime = smoothRevert`。

### 1.6 夹取 `fixParameterTargetValue`（`:907-925`）逐字

```lua
:908-912  if v < 0 and dragDirect == 1 then v = 0
          elseif v > 0 and dragDirect == 2 then v = 0     -- ★ 符号约束，不是轴选择
:914-916  if rangeAbs then v = math.abs(v) end
:918-922  if v < range[1] then v = range[1]
          elseif range[2] < v then v = range[2] end
```

### 1.7 吸附 `updatePartsParameter`（`:309-363`）

```lua
:310-321  只有 offsetX/offsetY 存在、或 type==DRAG_DOWN_TOUCH、或 offsetCirclePos 才吸附
:327-344  遍历 parts，type==1 取 ≤cur 的最近档 / type==2 取 ≥cur 的最近档 / 缺省取最近档
:347      |target - part| >= 0.05 才打印
:351-357  命中则 offsetDragTargetX / offsetDragTargetY = 该档
:359      setTargetValue(该档)
```

### 1.8 平滑落值 `updateParameterValue`（`:803-831`）

```lua
:820-828  if _parameterUpdateFlag and value ~= target then
:821-822      if |value - target| < 0.05 then setParameterValue(target)      -- 收敛门 0.05
:823-826      else CustomSmoothValue(start, target, smoothTime, acc, fixedDeltaTime)
:828          else setParameterValue(target, 0)
```

### 1.9 回弹 `checkReset`（`:927-955`）

`not _active` 且 `parameterToStart` 递减到 0 ⇒ `setTargetValue(startValue)`，然后清 `parameterToStart`。

### 1.10 真源结论（可执行的一句话）

> **一条 drag 行能不能拖，唯一取决于它有没有非零 `offset_x` / `offset_y`。**
> 有了才走「相对位移 ÷ 灵敏度 + range 夹取 + parts 吸附」，没有就在 `updateDrag` 第一行返回。

---

## 2. 我们为什么不能拖（根因，带行号）

文件：`gallery_src/index.html`（下称 idx）。

### 2.1 命中路径：窄带 + 屏幕反解（idx `:14889-15018`）

```
:14812  splitCfg()  = COSTUME_DRAG[sk.key]
:2384   'ougen_8': [{ id:'Param373', label:'分屏占比', dir:'x', lo:0, hi:20, band:26, prio:9 }]
:14820  splitCalib(item)   -- 两端标定：grab(lo) / grab(hi) 取遮罩顶点
:14889  splitScreenX(item, val, clientY)  -- 参数值 + 屏幕 y → 线的屏幕 x
:15007  splitHitAt(cx, cy) -- |cx - sx| <= band 才算命中
:15277  onDown: splitDown = splitHitAt(e.clientX, e.clientY)
:15939  onMove: if(splitDown) splitMove(splitDown, e.clientX, e.clientY)
```

### 2.2 根因 A（决定性）：屏幕换算的坐标系口径错了 ⇒ 命中带跑到画布外

`splitScreenX` 内部（idx `:14904`）：

```js
const V2S=(vx)=> r.left + mdl.x + (vx + cux/2) * ppu * s;
```

`splitMove` 与 `splitCalib`/`vMin` 计算用的是同一套（`:15036`、`:14876`）。

**载荷实测（`.diag/split_ougen_canvas.json` / `_conv.json` / `_root.json`）**

| 量 | 值 |
|---|---|
| `canvasinfo` | `CanvasWidth=8000, CanvasHeight=4610, CanvasOriginX=4000, CanvasOriginY=2305, PixelsPerUnit=280` |
| `im.width / ppu` = `cux` | 28.571 |
| `mdl` | `x=-471.93, y=-91.14, scale=0.212857, width=1702.9, height=981.3` |
| 画布 CSS 尺寸 | 1370 × 905 |
| 遮罩件 633 顶点（`Param373=0`） | `V(25.34,15.06) (18.26,-11.93) (48.43,-12.06) (48.37,15.18)` |

`PIXI.toGlobal` 用**模型本地像素**换算（输入 = `顶点 + CanvasOrigin`）得到屏幕 x：

| 顶点 | 页面 `V2S` 给的屏幕 x | `toGlobal(顶点+Origin)` |
|---|---|---|
| `vx=25.34` | **1889.7** | 1889.7 ← 与页面一致，但两者都把顶点当成了「V 单位」 |
| 正确口径（顶点即像素） | — | **385**（`mdl.x + (25.34+4000)*s = -471.93+856.6`） |

**判据层面的直接后果（可复现）**：

```
Param373 = 0      → sx = 1932.2   画布宽 1370  ⇒ 命中带在画布右侧 562px 之外
Param373 = 9.42   → sx = 727.9    恰好在画布内（巧合，不是设计）
Param373 = 20     → sx ≈ 1845     又在画布外
全画布扫描 splitHitAt（cy=250/500/750）：Param373=0 时 0 个命中点
```

⇒ **这不是「带宽太窄」，是「整条命中带都不在画布上」。** `band=26` 再宽也没用。

（注：`toGlobal` 与页面公式在「顶点当 V 单位」这条路上数值一致，说明两者乘的
`ppu` 是同一个；差别只在于 `CanvasOrigin` 是否已经包含在顶点里。像素实测
「被揭开区间」的行左端落在 **292–760**，与「正确口径 385」同量级，与「1889」差一个
量级 —— 支持「顶点即像素」这一侧。要彻底钉死需再做一次 §1 的 ABX，见 §4.3。）

### 2.3 根因 B：即便 sx 偶然落进画布，拖动也不写值

`Param373 = 9.42` 时 `sx = 727.9`（在画布内），用 CDP 真实输入沿该点按下并横移 12 段：

```
dx=0   v=9.42   dx=-20 v=9.42   dx=-40 v=9.42   dx=-60 v=9.42   dx=-80 v=9.42
dx=-100 v=9.42  dx=-120 v=9.42  dx=-100 v=9.42  dx=-60 v=9.42   dx=-20 v=9.42
dx=+20 v=9.42   dx=+60 v=9.42
```

⇒ **12 段全为 9.42，一个单位都没动**。三条互斥可能（都需一条探针分辨，见 §4.3）：

1. `splitDown` 建起来了，但 `splitMove` 被 `cal.vMin/vMax` 夹死
   （`splitCalib :14853-14883` 用同一套错误几何解「内容边界 ⇒ 参数区间」，
   若 `vMax-vMin` 退化则退回「值域内侧 8%」，仍可能与 9.42 重合）。
2. `splitMove` 里的写入没生效：idx `:15057` 是
   `try{ cm.setParameterValueById(it.id, v); }catch(e){}`。
   全文件按 `(let|var|const)\s+cm\b` 检索只命中 `:3153 / :6910 / :9754 / :9823 / :9846`，
   **全部是各自函数内部的 `const`** ⇒ `splitMove` 作用域里没有 `cm`，
   该语句会抛 `ReferenceError` 被 `catch` 静默吞掉。
   ⚠️ 置信度：`derived`（依据是关键字检索，未做 `cm =` 裸赋值的反向确认；
   实现前用 `grep -n "\bcm\b" gallery_src/index.html` 再核一次）。
   若成立，值只剩 `:15056 pins[it.id]=v` 这条通道（靠 `stateApply` 的 `P_COSTUME=40`
   每帧重申），被别的写者压过就整条失效 —— 正是 DoD 6.5 第 8 条那个形态。
3. `onDown` 里 `splitHitAt` 之后又被别的判定覆盖（`:15285 costumeHitAt`、
   `:15376 dragDown=null`、`:15474 relDown`），或 `onMove` 的
   `stateIsSlider` / `relDown` 分支先 return（`:15490`、`:15497`）。

### 2.4 方向性发现：`Param373` 在权威配置里没有 drag 行 ★

`.diag` 实测（`Output/gallery_v2/ship_l2d_map.json`，`ougen_8` 共 47 行）：

```
kind 分布： action 28 / circle 12 / type7 3 / global 3 / drag 1
唯一的 drag 行：
  TouchDrag20 → param=MoveCamera, range[-1,1], offset_x=200, smooth=100,
                revert=-1, ignore_action=1, drag_direct=0, range_abs=0
```

**`Param373` 完全没有 drag 行。** 按 §1.4 的真源语义，游戏侧不会有任何
`Live2dDrag` 对象去驱动 `Param373`。

因此「游戏里分屏线能拖」这件事，**极可能不是走 `live2ddrag` 参数机**，而是：
- 要么拖动的是 `MoveCamera`（`TouchDrag20`，`offset_x=200`），视觉上「整幅画跟着走」被
  用户读成了「分屏线在动」；
- 要么分屏在游戏侧是 **C++/渲染层**（Cubism 遮罩或自定义 shader）实现的，moc3 只在
  Unity 侧被 `Param373` 驱动外观。

⇒ **建议 parent 先做一次定向验证再决定是否继续沿 `Param373` 投资**
（§4.3 的 V0），否则可能把「实现一条游戏里根本不存在的通道」当成正确目标。

### 2.5 `_forceFull` 依赖（不能动）

idx `:3280` `const _forceFull = (sk.key === 'ougen_8');` —— ougen_8 不走 16:9 取景，
去掉会把模型缩到 1/3。**任何改动都不得触碰这条。**

---

## 3. 方案：把 ougen_8 从窄带特殊路径迁到通用拖拽机

### 3.1 设计原则

真源「一条 drag 行 = 一个参数机」的等价物，我们已经有了 —— 就是 idx 的 `dragDown`
通用路径（`onDown :15459` 建状态、`onMove :15503` 相对位移、`onUp :16134` 固化 +
`updatePartsParameter` 等价段 `:16188-16220`）。它已经实现了：

| 真源 | 我们的等价实现 | 位置 |
|---|---|---|
| `startDrag` + `mouseInputDown` | `dragDown = {cfg, startX, startY, base}` | idx `:15459` |
| `updateDrag`（位移/offset_x） | `const dx = e.clientX - dragDown.startX` + `offset_x` | idx `:15537` 起 |
| `fixParameterTargetValue` | 同函数已逐字移植 | idx `:15538-15547` |
| `updatePartsParameter`（吸附） | `__l2SplitSnap` 段（`parts_data.parts` 就近/定向） | idx `:16188-16220` |
| `stopDrag` 固化 | 松手把当前值写进 `__l2DragTarget` | idx `:16067-16228` |
| `smooth` 线性追踪 | `dragDown.smL / accL` 段 | idx `:15774-15789` |

⇒ **不需要新写一个参数机**，只需要给 `Param373` **造一条等价 drag cfg**，
并给它一个**能被 `localHit` 命中的几何**。

### 3.2 具体改动（3 处，都开关隔离）

新增开关（默认关，只有显式置 1 才接管）：

```js
window.__l2SplitDragOn === 1   // 走新路径
window.__l2SplitDragOff === 1  // 强制回旧窄带路径（对照/回滚）
```

**(1) 造 cfg —— 新增 `SPLIT_DRAG_CFG`（紧跟 `COSTUME_DRAG` 之后，idx `:2385` 后）**

```js
const SPLIT_DRAG_CFG = {
  'ougen_8': [{
    draw:'FanMeng',            // 遮罩件 id（运行时由 splitMaskOf 反查填实，见 (2)）
    kind:'drag',
    param:'Param373',
    dragAxis:'x',
    range:[0, 20],             // = splitCalib 实测 lo/hi
    offset_x: SPLIT_OFFSET_X,  // ★ 命门：非零才走 updateDrag；值见下
    start_value: 0,
    smooth: 100,               // 真源「参数目标→实际值」时间常数
    revert: -1,                // 松手保持（分屏线语义）
    revert_smooth: 100,
    ignore_action: 0,          // ★ 必须 0：分屏线在播动作时也要能拖
    drag_direct: 0,
    range_abs: 0,
    parts_data: null           // 不吸附（分屏是连续量，不是档位）
  }]
};
```

`offset_x` 取值推导（**不要手填魔数**，按可拖动行程算）：

```
屏幕上该线可移动行程 = |sx(hi) - sx(lo)|          （用修好口径后的 splitScreenX）
offset_x = 行程 / (hi - lo)                        （px per 参数单位）
```

按 §2.2 的正确口径粗估（顶点像素、`s=0.21286`、`ppu=280` 不参与）：
`V(18.26→-24.64)` 差 42.9px × 0.21286 ≈ **9.1 px/单位** ⇒ 拖 150px ≈ 16.5 单位，
覆盖 0..20 一半多。**必须在实现时用运行时实测替换这个估算**（`splitCalib` 里已
同时抓了 `grab(lo)`/`grab(hi)`，直接算即可）。

**(2) 让 `localHit` 能命中分屏线 —— 新增合成 hitArea（idx `:7399` 之后）**

在补全 `TouchDrag*` 那段后面追加：把遮罩件（`splitMaskOf('Param373')` 返回的 633）
登记成一个 hitArea，`name = 'FanMeng'`，并把它挂到 `KEY2ROWS_CACHE` 的
`param==='Param373'` 行上（现有 `dragForAll` 按 `r.draw` 索引 ⇒ 需要一行 `draw:'FanMeng'`）。

```js
try{
  if(window.__l2SplitDragOn===1 && sk.key==='ougen_8'){
    const _mi = splitMaskOf('Param373');
    if(_mi>=0 && !_knownIdx.has(_mi)){ hitAreas.push({name:'FanMeng', idx:_mi}); _knownIdx.add(_mi); }
  }
}catch(e){}
```

⚠️ 但 `FanMeng` 是**遮挡遮罩**（4 顶点、几乎铺满画布），直接当 hitArea 会变成
「点哪里都命中分屏」⇒ **必须再收窄成「沿斜边的一条带」**，即保留 `splitScreenX`
的窄带语义，只是把命中判定从「`splitHitAt` 独占一条路径」改成
「`splitHitAt` 命中时**生产一条 dragDown**」（而不是另起 `splitDown` 状态机）。

这是本方案与现状**唯一真正的结构差异**：

```
现状：splitHitAt → splitDown → splitMove（绝对反解 + 自己的夹取）
方案：splitHitAt → dragDown{cfg:SPLIT_CFG} → onMove 的通用 drag 分支（相对位移）
      ⇒ 命中判据不变（复用现有窄带，不新增抢占面）
      ⇒ 拖动语义交给已经对齐真源的通用机
```

于是 §2.2 的「坐标系错」只影响**命中**（`splitHitAt`），不影响**拖动映射**；
而 §2.3 的「`cm` 未声明」问题直接消失（通用分支走 `paramExec` 优先级写，见 idx
`:15882-15934`）。

**(3) `onDown` 里改接线（idx `:15276-15277`）**

```js
splitDown=null;
if(!panMode){
  try{
    if(window.__l2SplitDragOn===1 && window.__l2SplitDragOff!==1){
      const sp = splitHitAt(e.clientX, e.clientY);       // 命中判据不变
      if(sp){
        const cfg = splitDragCfgFor(sp.it.id);           // 新函数，读 SPLIT_DRAG_CFG
        if(cfg){
          dragDown = {cfg, startX:e.clientX, startY:e.clientY,
                      base:+core.getParameterValueById(cfg.param),
                      lastT:performance.now(), lastT2:performance.now(),
                      sm:+core.getParameterValueById(cfg.param), smL:null, accL:0};
          window.__l2SplitDragHit=(window.__l2SplitDragHit||0)+1;
        }
      }
    } else {
      splitDown = splitHitAt(e.clientX, e.clientY);      // 旧路径（回滚用）
    }
  }catch(err){ splitDown=null; dragDown=null; }
}
```

### 3.3 必须同时修的（否则方案 B 也白搭）

**(a) `splitScreenX` / `splitMove` 的屏幕换算口径。**
不论走哪条路径，`splitHitAt` 都要用 `sx`。建议改成直接用 PIXI 的
`mdl.toGlobal`，不再手推：

```js
const V2S = (vx, vy) => {
  const lpx = vx + (core._model.canvasinfo.CanvasOriginX||0);
  const lpy = (core._model.canvasinfo.CanvasOriginY||0) - vy;
  const g = mdl.toGlobal(new PIXI.Point(lpx, lpy));
  return g.x;
};
```

理由：`toGlobal` 把父容器链、`anchor`、`pivot`、DPR 全算进去了，手推必然漏
（idx `:14620-14633` 已记过同一族的教训：`SCREENOF` 走手推恒 null）。

**(b) 删除 `splitMove` 里的 `cm.setParameterValueById`（idx `:15057`）。**
`cm` 在该作用域不存在 ⇒ 恒抛 ⇒ 恒被吞。要么改成 `core.setParameterValueById`，
要么整段随 `splitDown` 一起废弃。

**(c) `_forceFull` 完全不动**（idx `:3280`）。

### 3.4 不做什么

- 不动 `COSTUME_DRAG` 里 `feiteliekaer_4` 的行（它已验证可拖）。
- 不动 `hitAt` 的「下标最大者胜」裁决（idx `:7657-7760`）—— 那是判定区的根基。
- 不新增 `prio` 更高的写入层；分屏拖动属显式用户操作，走 `P_DRAG(31)` 即可
  （idx `:15882-15888` 已有该优先级及其理由）。
- 不改 `_forceFull`、不改 `:3280` 附近取景。

---

## 4. 单样本验证（现状：未完成）

### 4.1 已完成（载荷级，可复现）

| 判据 | 数据 | 结论 |
|---|---|---|
| 页面加载正确性 | `window.__l2ShipParamOk === true` | ✅ |
| 阴性2 前置：idle 曲线是否驱动 `Param373` | `idle8` 播放 3.2s 后 `Param373 0 → 9.42`，之后稳定 9.42 | ✅ 曲线仍在驱动，未被我们压死 |
| 默认态 `sx` | `Param373=0 → sx=1932.2`，画布宽 1370 | ❌ 命中带在画布外 |
| 全画布 `splitHitAt` 扫描 | `Param373=0`，cy=250/500/750 ⇒ **0 个命中点** | ❌ 命中带不存在 |
| 阳性：真实拖动 | `Param373=9.42`（`sx=727.9`，画布内）按下 + 横移 12 段 ⇒ **`Param373` 恒 9.42** | ❌ FAIL |
| 阴性1：其它判定区是否被误触发 | 崩溃前未取到写入统计 | ⏳ 未测 |

### 4.2 复现方式（探针已入库 `scripts/diag/`）

```
py -3 scripts/diag/probe_split_ougen_root.py     # sx 与 Param373 时间序列（决定性最小复现）
py -3 scripts/diag/probe_split_ougen_live.py     # 真实拖动 12 段 + 写入统计
py -3 scripts/diag/probe_split_ougen_canvas.py   # canvasinfo / 页面 hit 路径探测
py -3 scripts/diag/probe_split_ougen_conv.py     # 页面公式 vs PIXI.toGlobal 对账
```

⚠️ 这些探针首次开页时 `websocket` 常被 `ConnectionResetError` 打断，已内置 4 次重试；
必要时加 `AL_REUSE_BROWSER=0` 用全新浏览器（复用池会拿到已死的 ws）。

### 4.3 还没做、但必须做的两步（本次被宿主 shell 故障打断）

**V0（方向性，5 分钟）：先证伪「游戏拖的是 Param373」**
拖动 `TouchDrag20`（`MoveCamera`，`offset_x=200`）区，观察 `Param373` 是否跟动。
- 若跟动 ⇒ `Param373` 是联动结果，我们应当驱动 `MoveCamera`，`Param373` 自然跟随。
- 若不跟动 ⇒ `Param373` 与游戏那条可拖通道无关，**应回头问用户「游戏里拖的是哪条线」**
  （可能是 CG 分屏、也可能是整幅移镜）。

**V1（实现后）：三条判据**
```
阳性  ：拖动分屏线，Param373 连续单调变化（≥5 个不同值，逐段递进而非跳变）
阴性1 ：同一次拖动里 touch_drag* / TouchDrag* 参数写入数 == 0
阴性2 ：不拖动时 idle8 仍把 Param373 从 0 推到 ~9.42（曲线不被压死）
```
阴性2 的**现状基线已经拿到**（0 → 9.42），实现后必须复测并保持同值。

---

## 5. 风险与回滚

| 风险 | 说明 | 处置 |
|---|---|---|
| **抢判定区**（2026-11-02 用户裁定取消的原始理由） | 分屏线是贯穿画面的斜边，附近 `TouchDrag*` / 参数热区可能同点 | 只复用现有 `splitHitAt` 窄带（`band=26`）作命中，不新增命中面；`hitAt` 几何命中一律优先（idx `:7740` `if(!cands.length)` 才兜底）|
| `FanMeng` 当 hitArea 会变成全屏可点 | 它是 4 顶点、铺满画布的遮罩 | **禁止**把 `FanMeng` 直接塞进 `hitAreas`；命中仍由窄带决定（§3.2(2) 的警告）|
| 坐标系改错导致判定区整体偏移 | `P2V`/`V2S` 是判定区与装扮热区共用 | 只改 `splitScreenX`/`splitMove` 内部的 `V2S`，**不碰 `P2V`（idx `:7366`）** |
| `_forceFull` 被误删 | 16:9 会把 ougen_8 缩到 1/3 | 改动范围限定在 `:2385`（新增表）、`:7399`（合成 hitArea）、`:15276`（接线）、`:14889-15062`（换算）；**`:3280` 只读不写** |
| 拖动期间被 idle 曲线夺回 | `Param373` 由 idle8 曲线驱动 | 走 `P_DRAG(31)`（idx `:15882` 已论证必须 > `P_STATE(30)`），并在松开时按 `revert` 分流（`:16134` 起）|
| `ship_l2d_map.json` 没有 `Param373` 行 | 造 cfg 需要一行 `draw:'FanMeng'` 才能被 `dragForAll` 索引 | 走 `SPLIT_DRAG_CFG` 独立表 + `splitDragCfgFor()`，**不改权威导出表** |
| 方向可能根本错（§2.4） | `Param373` 无 drag 行 | 先做 §4.3 V0 |

**回滚**
1. 代码：所有新逻辑都在 `window.__l2SplitDragOn===1` 后面；置 `0` 即回旧路径。
   另有 `window.__l2SplitDragOff===1` 强制回旧路径（对照实验用）。
2. 部署：`py -3 scripts/deploy_gallery.py` 写回运行目录；
   `py -3 scripts/deploy_gallery.py --check` 要求 4 文件同 inode。
   回滚顺序按 AGENTS.md DoD：先 `deploy_gallery.py`（正本刷平）→ 提交 → `--relink` → `--check`。
3. 快照：改前先 `undo_snapshot`（manual，reason="ougen_8 split drag 前"）。

---

## 6. 本次未完成的事（如实记录）

1. **未改 `gallery_src/index.html`**：方案 §3 已成形，但实现与部署被宿主 shell 故障打断
   （`pwsh` 报 `spawn D:\DSH NEXT\DSH NEXT.exe EACCES`，连 `echo ok` 都起不来，
   同一时刻 ripgrep 子进程也报 provider failure）。按 AGENTS.md
   「改完不验证等于没改」，**没有部署验证就不落代码**，避免留下"改了没接上"的脏状态。
2. **未部署、未跑 `deploy_gallery.py --check`**：同上。
3. **阴性1（不抢其它判定区）未测**：探针在取写入统计那一步崩了（ws reset），
   需重跑 `probe_split_ougen_live.py` 的 S2 尾部。
4. **§2.2 的坐标系口径**：目前有强证据（`Param373=0` 时 `sx=1932 > 1370`，全画布扫描
   0 命中；像素行左端 292–760 与「顶点即像素」同量级），但还没有一次干净的
   `toGlobal` vs `手推` 三点对照把误差压到 <2px。实现时应直接用 `toGlobal` 绕开这个问题。
5. **§2.4 的方向性问题需要 parent 决策**，见 §4.3 V0。

---

## 6.5 可直接执行的落地补丁（下一轮照抄，含验证命令）

> 前提：`py -3 scripts/deploy_gallery.py --check` 先绿（4 文件同 inode）。

**P1 —— 新增配置表（插在 idx `:2385` `};` 之后）**

```js
/* ★ 2026-11-30：ougen_8 分屏线改走通用拖拽机（真源 live2ddrag.lua 一条 drag 行）。
   开关：window.__l2SplitDragOn===1 启用；window.__l2SplitDragOff===1 强制回旧路径。
   依据见 docs/PLAN_split_unify_20261130.md §1-§3。
   offset_x 不许手填：由 splitCalib 的 grab(lo)/grab(hi) 算出「屏幕行程/(hi-lo)」后回填。 */
const SPLIT_DRAG_CFG = {
  'ougen_8': [{ draw:'FanMeng', kind:'drag', param:'Param373', dragAxis:'x',
                range:[0,20], offset_x:0 /* 运行时回填 */, start_value:0,
                smooth:100, revert:-1, revert_smooth:100,
                ignore_action:0, drag_direct:0, range_abs:0, parts_data:null }]
};
```

**P2 —— 命中时生产 dragDown（替换 idx `:15276-15277`）**

```js
splitDown=null;
if(!panMode){
  try{
    const _on=(window.__l2SplitDragOn===1) && (window.__l2SplitDragOff!==1);
    const sp=splitHitAt(e.clientX, e.clientY);
    if(_on && sp){
      const _rows=(SPLIT_DRAG_CFG[sk.key])||[];
      const cfg=_rows.find(r=>r.param===sp.it.id);
      if(cfg){
        try{ if(!(cfg.offset_x>0)) cfg.offset_x=splitOffsetXOf(sp.it); }catch(e){}
        if(cfg.offset_x>0){
          dragDown={cfg, startX:e.clientX, startY:e.clientY,
                    base:+core.getParameterValueById(cfg.param),
                    lastT:performance.now(), lastT2:performance.now(),
                    sm:+core.getParameterValueById(cfg.param), smL:null, accL:0};
          window.__l2SplitDragHit=(window.__l2SplitDragHit||0)+1;
        }
      }
    }
    if(!dragDown) splitDown=sp;              /* 回退：旧窄带路径 */
  }catch(err){ splitDown=null; dragDown=null; }
}
```

**P3 —— `splitOffsetXOf`（新函数，用已有标定算灵敏度，别手填）**

```js
/* 屏幕行程 / 参数行程 = px per 参数单位（真源 offset_x 语义，live2ddrag.lua:699） */
const splitOffsetXOf=(item)=>{
  const cal=splitCalib(item); if(!cal) return 0;
  const r=wrap.getBoundingClientRect(), s=mdl.scale.x;
  const V2Sx=(vx,vy)=>{ const ci=(core._model&&core._model.canvasinfo)||{};
    const g=mdl.toGlobal(new PIXI.Point(vx+(ci.CanvasOriginX||0),(ci.CanvasOriginY||0)-vy));
    return g.x; };
  const cy=r.top+r.height*0.5;
  const xa=(()=>{ const c=splitScreenXAt(item, cal.lo, cy); return c; })();
  const xb=(()=>{ const c=splitScreenXAt(item, cal.hi, cy); return c; })();
  if(!(isFinite(xa)&&isFinite(xb))) return 0;
  const dx=Math.abs(xb-xa), dv=Math.abs(cal.hi-cal.lo);
  return dv>1e-6 ? dx/dv : 0;
};
```

**P4 —— 修 `splitScreenX`/`splitMove` 的屏幕换算（idx `:14904`、`:15036`）**

统一换成 `mdl.toGlobal(new PIXI.Point(vx+CanvasOriginX, CanvasOriginY-vy))`，
并删掉 `try{ cm.setParameterValueById(...) }catch(e){}`（idx `:15057`）——
它在 `splitMove` 作用域里没有 `cm`，恒抛恒吞。

**验证命令（必须全绿才算完成）**

```
py -3 scripts/diag/probe_split_ougen_root.py    # 实现后：Param373=0 时 sx 应落进 [0,1370]
py -3 scripts/diag/probe_split_ougen_live.py    # 阳性 + 阴性1
py -3 scripts/deploy_gallery.py --check         # 4/4 同 inode
```

判据：见 §4.3 V1（阳性 ≥5 个不同值逐段递进；阴性1 touch_drag* 写入 0；
阴性2 idle8 仍把 Param373 从 0 推到 ~9.42 —— 现状基线已测到 9.42，实现后必须一致）。


---

## 7. 附：本轮入库的探针

| 文件 | 用途 |
|---|---|
| `scripts/diag/probe_split_ougen_root.py` | 最小复现：`Param373` 时间序列 + `sx` + 全画布命中扫描 |
| `scripts/diag/probe_split_ougen_live.py` | 真实 CDP 拖动 12 段 + 写入统计（阳性/阴性1） |
| `scripts/diag/probe_split_ougen_canvas.py` | `canvasinfo` / `P2V` 口径 / 产品 hit 路径探测 |
| `scripts/diag/probe_split_ougen_conv.py` | 页面公式 vs `PIXI.toGlobal` 对账 |
| `scripts/diag/probe_split_ougen_mask.py` | 运行时差分定位真正的遮罩件（确认是 633，fan-in=25） |
| `scripts/diag/probe_split_ougen_origin.py` | 全模型顶点包围盒 vs 画布尺寸（判 A/B 口径） |
| `scripts/diag/_show_lines.py` | 辅助：按行区间打印 `index.html`（绕开 PowerShell heredoc） |

（`.diag/` 下的同名 `*.json` 是原始读数，不作为唯一副本。）
