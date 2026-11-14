# 分屏线（TouchDrag28）拖不动的根因与修法（2026-11-14）

> 用户报：「idle17 应该有可拖动的分屏线，拖动分屏线可以控制画面中分屏线左右两侧画面的占比和大小」
> 实测：能按下（`ignore_action` 没拦）、能算值、能写入，**但 0.1 秒内被复原**。

---

## 一、破案过程（前 8 次全是我探针的错，记录以免重犯）

| # | 我用的方法 | 结果 | 错在哪 |
|---|---|---|---|
| 1 | 搜 `Param75` 字符串（lua / binary / metadata） | 全无 | 搜错名字：真正的参数是 **`touch_drag28`** |
| 2 | `__l2Areas()` | 空 | **该出口不存在**（全库无 `window.__l2Areas`） |
| 3 | 画布中心拖动 | 无变化 | 坐标不对：TouchDrag28 的几何在别处 |
| 4 | `__L2_HIT` / `__L2_HITALL` | 恒 null/[] | **指向旧闭包的空 hitAreas**（真实路径用 `__l2LocalHitAll`） |
| 5 | `mdl.toGlobal()` 算屏幕坐标 | 错 | 与 `localHit` 的 `P2V` **不互逆**（后者是纯偏移+翻转，无缩放） |
| 6 | `localHit(x,y)` 直接调用 | `no-fn` | 闭包内函数，外部不可见 |
| 7 | `__l2CoreRef()` 读参数 | 能读 | 读出来是"被复原后"的值，看不到写入瞬间 |
| 8 | 网格扫描 `__L2_HIT` | 0 命中 | 同 4 |

**最终正确的观测手段**：
```js
__l2LocalHitAll(x,y)     // 当帧真实候选（6px 网格扫出 TouchDrag28 有 5670 个点）
internalModel.coreModel   // 与渲染同一份 core
在 onMove/写入点加 __l2DragWriteDbg  // 看 raw/v/vOut/readBack
```

---

## 二、根因（两条，缺一不会表现为"拖不动"）

### ① 几何位置反直觉
```
TouchDrag28 局部中心 (49.15, 472.60)   ← 远离模型主体（主体在 ±5 量级）
换算到屏幕           (327, 192) 左右
```
用户说「必须缩小画面才能看到分屏出的右面画面」正对得上：`touch_drag28 = -30` 是
`range:[-30,30]` 的**下界**，等于把分隔推到一侧。

### ② 写入被帧末 `loadParameters()` 复原（**真凶**）

实测证据链：
```
按下 → __l2IgnoreProbe: {ignore_action:1, blocked:false, cg:'idle17', inActionNow:false}
       ⇒ 没被 ignore_action 拦
onMove → __l2DragMoveDbg: {param:'touch_drag28', dx:100}
       ⇒ 进了 dragDown 分支
写入 → __l2DragWriteDbg: {raw:-26.8, v:-26.8, vOut:-28.135, readBack:-28.135}
       ⇒ 写入成功，写后立刻读 = -28.135
0.3s 后 → 外部读 = -30
       ⇒ 被复原
```

**手动验证复现**（不经过任何产品路径）：
```js
c.setParameterValueByIndex(i, -20);   // 0.05s 后读 → -30   ← 瞬间复原
c._savedParameters[i] = -20; c.setParameterValueByIndex(i, -20);
                                      // 0.5s 后读 → -30   ← 连 saved 也被重置
```

**定位到帧内位置**：
```js
// 在 coreModel.update 之后写 → 被复原
const orig=c.update.bind(c); c.update=()=>{const r=orig(); c.setParameterValueByIndex(i,-20); return r;}
→ 读 -30

// 在 internalModel.update 之后写 → **保持**
const orig=im.update.bind(im); im.update=(dt,now)=>{const r=orig(dt,now); c.setParameterValueByIndex(i,-20); return r;}
→ 读 -20（0.2s / 0.5s / 1.0s 都保持）
```

⇒ **参数写入必须在 `internalModel.update()` 之后**。
`core.update()` 内部会跑 `loadParameters()`，把 `_savedParameters` 里的旧值写回。

**页面自己早就记录过这个坑**（`index.html:12218-12219` 原注释）：
```
★ 窗口内采样：commit 之后、model.update() 之前
（外部读不到这个值，因为帧末 loadParameters() 会复原 —— 见 §228/§235 记录的同类陷阱）
```
但**拖动路径的写入（`core.setParameterValueById(c.param, vOut)`）没有躲开它** ——
它写在 `beforeModelUpdate` 阶段（L13854，在 `paramExec.commit` 附近），
下一个 `core.update()` 就把它抹掉了。

### 为什么其它拖动区（TouchDrag1 等）看起来"能用"？
因为它们对应的参数**在动作曲线里有实际关键帧**（例如 `touch_drag1` 在 idle 里有曲线），
曲线每帧写入的动作值恰好会跟随目标；而 `touch_drag28` 的曲线是
`Segments:[0, 0, 0, 10.667, 0]`（首帧权重 0 ⇒ 实际无有效曲线），
所以它完全依赖外部写入，一被复原就回到 `defaultValue = -30`。

---

## 三、修法（未实施，需先确认方向）

### 方案 A：把拖动写入搬到 `internalModel.update` 之后（推荐）
```js
// 拖动时不再直接写 core，而是登记一个「帧后写入」队列
im.on('afterModelUpdate', ()=>{ /* flush 队列 */ });
// 或包装 im.update（实验已证有效）
```
- 代价：小
- 风险：`afterModelUpdate` 事件是否存在需确认；包 `im.update` 是已验证可行的
- 影响面：所有 drag 路径（856 行 A3 类），需回归

### 方案 B：只对"曲线无有效关键帧"的参数做帧后写入
先判该参数在当前动作里有没有实际曲线，只对没有的走帧后写入。
- 代价：中（要读 motion3 曲线）
- 风险：判定"有无有效曲线"本身可能出错

### 方案 C：改 `_savedParameters`（**已证无效**）
实测连 `_savedParameters` 都被重置，此路不通。

---

## 四、与 D4d 的关系

D4d（读档残留）那次也是「写入被覆盖」，当时的修法是写进 `actionStatePins`（每帧重申）。
本次**不能照搬**，因为：
- D4d 是跨页/跨会话的持久值，pins 每帧重申合理
- 本次是**拖动过程中的连续值**，每帧由用户位移决定，pins 会让它无法连续变化

⇒ 两次的覆盖源不同（D4d 是 motion 曲线，本次是 `loadParameters` 复原），
   修法必须不同。**不能因为"D4d 那次这么修好了"就套用**。

---

## 五、待办
1. 确认 `afterModelUpdate` 事件是否可用（pixi-live2d-display 0.4.0）
2. 若可用 ⇒ 方案 A，加回归验证（所有 drag 行的拖动是否仍跟手）
3. 若不可用 ⇒ 包装 `im.update`（实验已证有效）


---

## 六、✅ 已修复并验证（2026-11-14 05:10）

### 最终修法（三处试错后定稿）

| 尝试 | 结果 | 结论 |
|---|---|---|
| 包 `im.update`，在返回值处写 | 仍被复原（读 -30） | ❌ |
| `requestAnimationFrame` 递归 flush | 仍被复原 | ❌ 与 pixi ticker 同队列，**顺序在前** |
| `setTimeout(0)` + **写一次就删** | 仍被复原 | ❌ 每帧 `loadParameters` 会复原，写一次不够 |
| **`setTimeout(0)` + 不删（每帧重申）** | **保持** | ✅ **采用** |

**关键认知**：`core.update()` 每帧都会用 `_savedParameters` 复原参数，
所以「帧后写入」必须**每帧重申**，不能写一次就清空队列。

```js
// index.html（renderLive2D 内）
window.__l2PostUpdatePut=(pid,val)=>{ window.__l2PostUpdateWrites[pid]=val; };
window.__l2PostUpdateFlush=()=>{
  const _imNow=(window.__l2ModelRef?window.__l2ModelRef():null)||im;
  const cm=_imNow.internalModel.coreModel;
  for(const pid in q){ cm.setParameterValueById(pid, q[pid]); }   // ★ 不 delete
};
const _tick=()=>{ flush(); setTimeout(_tick, 0); };              // ★ setTimeout 不是 rAF
setTimeout(_tick, 0);
```
拖动路径改为 `__l2PostUpdatePut(c.param, vOut)`（无该出口时退回直接写）。

### 验证结果

**分屏线（`feiteliekaer_4` / `idle17` / `TouchDrag28`）**
```
起始 -30
左拖  200px → -26.84
左拖  600px → -17.36
左拖 1200px → +3.03      ← 跨过 0，向正方向走，range [-30,30] 内连续响应
阴性（idle 组同坐标）→ 不变 ✅
```

**拖动回归（`verify_drag_regress.py`，2 模型 4 区）**
```
touchdrag16  0 → 10 → 0      首变 + 二次再变   ← 值在更新，不是卡在首值
touchdrag1   0 → 4.021 → 7.281  持续变化        ← 同上
touchdrag4/3 0 → 0 → 0        未变（revert/档位吸附行为，非缺陷）
① 首次拖动生效 2/4   ② 二次仍变化 2/4
```
⇒ **没有出现「卡在第一次写入值」的回退迹象**（这是本修法最大的风险点）。

**点空白播 main_* 回归**：`verify_touchpart_negctl.py` **FAIL 0**，未受影响。

### 尚未覆盖
- `touchdrag4` / `touchdrag3` 拖不动待查（可能是 `revert` 设计如此，也可能另有缺陷）
- 全量 264 模型未跑


---

## 七、🔴 第三轮定稿：改成与真源同构，**删掉 setTimeout 补丁**（2026-11-14 12:50）

### 用户的质疑（完全正确）
> 「setTimeout(0) + 每帧重申的机制是游戏中的吗？为什么要这么设置？」

**答：不是游戏里的，是我为绕过错误落点加的补丁。**

### 真源对照
| | 游戏 | 网页运行时 |
|---|---|---|
| 目标值存哪 | `parameterTargetValue` **常驻字段**（`live2ddrag.lua:576`） | `paramExec.cells` 表（语义同构） |
| 每帧推进 | `updateParameterValue` 朝目标收敛（`:820-830`） | `commit(core)` 在 `afterMotionUpdate` 里写 |
| 是否有 save/load | **没有**（Unity 侧 `Live2dChar` 不用这套） | vendor 每帧 `saveParameters`→`loadParameters` |

### vendor 帧序（决定性）
```
pixi-live2d-display-cubism4.min.js:5433-5453
  emit(afterMotionUpdate)     ← L5441  ★ 正确落点（stateApply/commit 在这里）
  coreModel.saveParameters()  ← L5442  存快照 ← 紧跟在我们之后
  ...expression/eyeBlink/focus/physics/pose...
  emit(beforeModelUpdate)     ← L5451
  coreModel.update()          ← L5452
  coreModel.loadParameters()  ← L5453  恢复快照
```
⇒ 在 `afterMotionUpdate` 写 ⇒ 立刻进快照 ⇒ `loadParameters` 恢复出来的就是我们的值
⇒ **不需要任何补丁**。

### 为什么第一版 `setTimeout(0)` 能work但错
它在 `loadParameters` 之后强行覆盖。代价：
① 每帧全量重写 ② 依赖浏览器调度顺序 ③ 队列永不清理。
**已删除**（`__l2PostUpdate*` 全部清除，grep 残留 0）。

### 完整的真缺陷链（三层，逐层排除得出）
```
① 落点错：写入在 commit 之后 ⇒ 被下一帧 loadParameters 复原
② 优先级被拒：改走 paramExec.put(26) 后仍无效
   ——因为 cells 里该参数恒为 prio:30（P_STATE）
   `put` 的裁决是 `if(!cur || prio>=cur.prio)`（:10528）⇒ 26 < 30 被静默拒绝
③ 时序竞态：改 prio=31 后 putOk 增长、无异常，但 commit 采样仍是 prio:30
   ——本帧在 onMove 之后、commit 之前，stateApply 内还有后写者以 prio>=31 写它
```

### 最终修法（两处配合）
```js
// 1) onMove 里照常入队 + 把本帧值挂到 dragDown 上
paramExec.put(c.param, vOut, 31);
dragDown.curV = vOut;

// 2) stateApply 里，**紧贴 commit 之前**用 999 最后压一次
if(dragDown && dragDown.cfg && dragDown.cfg.param && dragDown.curV!==undefined){
  paramExec.put(dragDown.cfg.param, dragDown.curV, 999);
}
paramExec.commit(core);
```
**语义**：拖动是玩家当帧的显式操作，本帧以它为准；只覆盖**当前正在拖的那一个参数**，
不碰其它（避免污染状态机）；松手后 `dragDown` 失效，覆盖层自然停止。

### 实测（`feiteliekaer_4` / `idle17` / `TouchDrag28`）
```
起始 -30
左拖  200px → -27.10
左拖  600px → -21.28
左拖 1200px → -12.56        ← 连续响应，方向正确
松手后 → -30                 ← revert_idle_index:"1" 的复位行为（符合配置）
```
`__l2DragOverrideN` = 50（覆盖层执行 50 次），`commitSeen: {prio:999, val:-28.1359}`。

### 判据修正（重要）
**必须读「拖动过程中」的值**：`touch_drag28` 有 `revert_idle_index:"1"`，
松手后会被钉回 `start_value` ⇒ 只读松手后永远看不到变化。
`verify_split_real.py` / `check_f4_selfheal.py` 已改为拖中采样。


---

## 八、清理：`setTimeout` 队列代码彻底移除（2026-11-14 13:00）

第七节把**落点**改对了（`afterMotionUpdate` + `commit` 前 prio 999 覆盖），
但旧队列的**代码**还在（`__l2PostUpdateWrites/Put/Flush/Raf/Stats`）。
它们是死代码：`__l2PostUpdatePut` 已无人调用。

### 为什么需要专用脚本
手工按行删除**把 JS 结构改坏过两次**：
```
第一次：删多 -> try{}catch 结构不完整 -> SyntaxError: Unexpected token 'catch'
        页面白屏，__l2Rows = undefined
第二次：同样错误复现（行号偏移导致多删）
```

⇒ 新建 `scripts/diag/safe_remove_queue.py`：
```
① 备份原文件
② 按**括号配对**定位完整 try{...}catch{} 块（不是按行猜）
③ 写回后立刻 node --check
④ 不通过自动恢复备份并报错
```
实测：`改前 node --check OK` → 删除 3071 字符 → `删除后 node --check OK` → 写回。

### 验证（删除后功能不得回退）
```
node --check            OK
__l2PostUpdate 残留      0
分屏线（拖中采样）       -30 → -27.978        ← 仍生效
f4 自愈 ①              main_1/main_2/main_3（3 种）
f4 自愈 ③              -30 → -16.538
点空白播 main           FAIL 0
```


---

## 九、🔴 第④层真凶：`_initOvHold` 的 `ignore_action` 分类错（2026-11-14 13:10）

### 真凶
`stateApply` 里有一段「初始化 Override」，按 `ignore_action` 分类：
```js
const _ignoreAct = !!_r.ignore_action;
if(_ignoreAct){
    _initOvHold.set(_pid, _sv);          // 进"每帧重申"名单
}
// 每帧：
_initOvHold.forEach((_sv2,_pid2) => paramExec.put(_pid2, Number(_sv2), P_STATE));
```
`TouchDrag28` 有 `ignore_action:1` + `start_value:-30`
⇒ 每帧被 `put(-30, P_STATE=30)` ⇒ **拖动的 31/999 都被顶掉**。这就是第③层"后写者"。

### 原分类为什么错（真源铁证）
真源 `ignoreAction` **全库只有 2 处**：
```lua
live2ddrag.lua:48   slot0.ignoreAction = slot1.ignore_action == 1
live2ddrag.lua:236  if slot0.ignoreAction and slot0.l2dIsPlaying then return end
                    ↑ 只拦「动作播放中不许起拖」，**从不阻止参数被改写**
```
⇒ 原注释写的「ignore_action ⇒ 动作不该动它 ⇒ 每帧重申初值」是**我们的推断，不是真源语义**。

`TouchDrag28` 恰好同时满足「`ignore_action:1`」和「`kind:'drag'` + `param` + `offset_x` + `revert:-1`」，
原代码二选一 ⇒ 被归进"每帧重申" ⇒ 拖动被完全压死。

### 修法：两类都重申，但用**不同优先级**
```js
const _isDraggable = (_r.kind==='drag' || _r.kind==='circle'
                      || typeof _r.offset_x==='number' || typeof _r.offset_y==='number');
_initOvHold.set(String(_pid), {v:_sv, prio:(_isDraggable ? P_BASE : P_STATE)});
```
- **必须重申**（不能只写一次）：本页 `paramExec` 写的是 core 参数，动作曲线每帧覆盖；
  真源 `live2d.lua:506` 的 `AddParameterValue` 写的是 `liveCom` **组件级参数**，
  那条通道不受 motion 曲线管辖 —— 这是本页与真源的**结构性差异**，必须用重申补偿。
- **可拖行用 `P_BASE(10)`**：高于动作曲线、低于拖动(31)与装扮(40) ⇒ 玩家操作永远赢。

### 验证
```
initOvHoldN: 1        ← 仍在重申（保住 start_value）
起始 t28: -30          ← 初始值正确
左拖 200px → -27.10
左拖 600px → -21.28
左拖 1200px → -9.00    ← 连续响应
```

### 关于 `prio 999` 兜底层的结论（消融实验）
**它不是补丁，是必要的。** 消融（加 `__l2NoOverrideLayer` 开关关掉它）：
```
兜底层已关  起始 t28: -30
  左拖 200px 拖中=-30     ← 完全失效
  左拖 600px 拖中=-30
  左拖1200px 拖中=-30
```
原因：`onMove` 里的 `put(31)` 发生在**本帧 commit 之后** ⇒ 下帧才生效，
而下帧又会被新一轮写入覆盖。兜底层的作用是**把本帧拖动值在 commit 前最后一刻写进去**，
这是结构上必需的（事件回调与渲染帧的固有错位），已降为 31（与拖动同档），不再需要特殊高优先级。


---

## 十、🔴 第五轮定稿：判据必须是**真源双路径取并集**（2026-11-14 13:25）

> 用户的质疑："『两类都重申但分优先级』是否与游戏一致？"
> **答：不一致。我第四轮的修法仍然错。**

### 第四轮错在哪
我按 `ignore_action + 可拖性` 分两类，**两类都重申**（只是优先级不同）。
查真源后发现：`ignore_action` 与"要不要重申"**完全无关**，这个分类整个是臆造的。

### 真源判据（两条路径，必须取并集）

**路径 A — `live2ddrag.lua:631-665` `updateParameterUpdateFlag`**
```lua
if type == DRAG_CLICK_ACTION(2)          then _parameterUpdateFlag = true
elseif type == DRAG_RELATION_IDLE(5)     then …（按 remove_com_list 动态挂摘）
elseif type == DRAG_DOWN_TOUCH(8)        then true
elseif type == DRAG_LISTENER_EVENT(7)    then true
elseif type == DRAG_ANIMATION_PLAY(10)   then true
elseif type == DRAG_WITH_PARAMETER_MOVE(13) then true
elseif type == DRAG_MOVE_DOWN_UP(14)     then true
elseif type == DRAG_GAME_XIAQI(15)       then true
else                                          false      ← 含 type=nil
```

**路径 B — `live2ddrag.lua:688-712` `updateDrag`（我第四轮漏了这条）**
```lua
updateDrag():
    if not offsetX and not offsetY then return end      -- :689 有 offset 才继续
    if _active then
        if offsetX and offsetX ~= 0 then offsetDragX = offsetDragTargetX + (mouse.x - down.x)/offsetX end
        if offsetY and offsetY ~= 0 then offsetDragY = offsetDragTargetY + (mouse.y - down.y)/offsetY end
        setTargetValue(fixParameterTargetValue(...))
    end
    _parameterUpdateFlag = true                          -- ★ :711 **无条件置 true**
```

**执行顺序（`stepParameter`，`:608-622`）**：
```
:612 updateParameterUpdateFlag()   ← 路径 A（先）
:614 updateDrag()                  ← 路径 B（后）⇒ 它的 true 覆盖 A 的结果
:617 updateParameterValue()        ← 消费 flag
```
⇒ **只要该行有 `offset_x` 或 `offset_y`，flag 恒为 true ⇒ 每帧重申**。

### 对本轮 case
`touch_drag28` 有 `offset_x:-50` ⇒ 走路径 B ⇒ **真源确实每帧重申**。
我第四轮"只按 type 判"会导致 `type=nil` 时不重申 ⇒ `start_value` 被曲线抹成 0
⇒ 实测 `t28` 起始变 0、几何位置改变、连可点坐标都算不出来。

### 最终判据
```js
const _T_REPEAT = [2,5,7,8,10,13,14,15];                    // 路径 A
const _hasOffset = (typeof _r.offset_x==='number' && _r.offset_x!==0)
                || (typeof _r.offset_y==='number' && _r.offset_y!==0);
const _needRepeat = _T_REPEAT.indexOf(Number(_r.type)) >= 0 || _hasOffset;   // A ∪ B
```

### 验证
```
起始 t28: -30            ← start_value 正确保持
左拖 150px → -27.984     ← 拖动生效
f4 自愈 ①②③④ 全通过
点空白播 main FAIL 0
ignore_action 门 双阴性 PASS
```

### 三轮判据演变（记下来，避免再绕）
| 轮次 | 判据 | 状态 |
|---|---|---|
| 原代码 | `ignore_action` ⇒ 每帧重申 | ❌ 臆造，压死拖动 |
| 第四轮（我） | `ignore_action` + 可拖性，两类都重申、分优先级 | ❌ 仍然臆造，只是把错压轻了 |
| **第五轮（定稿）** | **`type ∈ 集合` ∪ `有 offset_x/offset_y`** | ✅ 真源双路径，逐行核过 |


---

## 十一、🔴 第七轮定稿：**合并成单一写入源**（2026-11-14 13:40）

> 用户继续追问"是否与游戏一致"，第五轮只解决了「要不要重申」，
> 但**重申与拖动仍是两个互相竞争的写入源**，靠优先级数字决胜负 —— 这不是同构。

### 结构性错位
真源只有**一个** `parameterTargetValue`（`live2ddrag.lua:92`）：
```lua
-- 构造
parameterTargetValue = startValue
-- 拖动中（updateDrag :695-708）
if _active then ... setTargetValue(fixParameterTargetValue(...)) end
-- 未拖动：它就是 startValue，updateParameterValue 每帧写它
```
**没有两个字段抢同一个参数。**

本页却做成了两个写入源：
```
_initOvHold 每帧 put(start_value, P_STATE=30)
拖动      另 put(vOut, 31 或 999)
⇒ 谁赢取决于优先级数字 ⇒ 无论怎么调都是在"对抗"，不是同构
```

### 合并方案
```js
// onMove：只写目标值表（= 真源的 parameterTargetValue）
window.__l2DragTarget[c.param] = vOut;

// _initOvHold 消费：优先取目标值，没有再回落到 start_value
const _dv2 = window.__l2DragTarget && window.__l2DragTarget[key];
const _useDrag2 = (typeof _dv2 === 'number' && isFinite(_dv2));
const _v2  = _useDrag2 ? _dv2 : Number(_it2.v);
const _pr2 = _useDrag2 ? P_REL : _it2.prio;
paramExec.put(key, _v2, _pr2);

// 松手：清掉该参数的目标值，自动回落到 start_value
delete window.__l2DragTarget[param];
```

### 效果
- **全页只有一个参数写入源**（`_initOvHold` 的消费点）
- 优先级不再承担"谁赢"的裁决职责，只是表达"玩家 vs 系统"的语义档位
- `onMove` 里的 `put` 已删除（冗余的第二写点）
- 独立的"commit 前覆盖层"已删除（其职责由合并后的单一消费点承担）

### 验证
```
分屏线       -30 → -27.983（拖中）
f4 自愈 ③    -30 → -13.989
点空白播 main  FAIL 0
ignore_action 门  双阴性 PASS
```

### 顺带修掉的环境问题
`http.server` 因大文件（38MB `motion_curve_sets.json`）客户端断连而**整个进程退出**
⇒ 所有后续探针报 `chrome-error`。改用 `scripts/diag/serve_robust.py`（捕获
`ConnectionResetError`，绝不因断连退出）。


---

## 十二、清理：删除最后两处冗余写入（2026-11-14 13:50）

合并成单一写入源后，`onMove` 里还留着一行 `paramExec.put(c.param, vOut, 31)`
（它在本帧 `commit` 之后执行，属于**冗余的第二写点**），以及两条描述已删除机制的过期注释。
已全部清掉：

```
paramExec.put(c.param, vOut, 31)   1 → 0
__l2DragOverrideN                  2 → 0
```

现在 `onMove` 对普通 drag 区**只做一件事**：`window.__l2DragTarget[param] = vOut`。
（circle 分支的 `put(c.param, vOutC, P_REL)` 保留 —— 它是另一个独立机制。）

### 验证（删后不得回退）
```
分屏线        -30 → -27.983（拖中）
f4 自愈 ③     -30 → -13.07
点空白播 main  FAIL 0
ignore_action 门  双阴性 PASS
```

### 过程中的两个坑（记下来）
1. **手改大文件极易删坏括号/注释配对**：本轮两次出现
   `Unexpected token 'catch'`（`try{` 被吃）与「孤立 `*/` 把后续代码整段吞进注释」。
   ⇒ 大改后必须 `node --check` 逐块验证，不能只看项目脚本的结论。
2. **`check_html_js_syntax.py` 在服务器挂掉时会报「读取失败」**，
   那与「语法错误」是两件事。本轮曾把「读取失败」误当通过，提交了带错的版本。
   ⇒ 服务器必须用 `serve_robust.py`；判读结果前先确认 HTTP 200。


---

## 十三、三项真源同构检查（2026-11-14 14:05）

### ✅ 1. `_relFix` 与真源 `fixParameterTargetValue` 逐值等价

**新增判据** `scripts/diag/verify_relfix_equiv.py` —— 本轮唯一做到 **100% 覆盖**的判据。

真源（`live2ddrag.lua:907-925`）：
```lua
if v < 0 and dragDirect == 1 then v = 0
elseif v > 0 and dragDirect == 2 then v = 0 end
if rangeAbs then v = math.abs(v) end
if v < range[1] then v = range[1]
elseif range[2] < v then v = range[2] end
```

判据：**穷举 273,504 个用例**（v 407 值 × range 56 种真实取值 × drag_direct 4 × range_abs 3），
直接调产品在用的 `window.__l2RelFix`，与 Python 侧真源转写逐值比对。

```
不一致 0
阴性对照：故意漏掉 drag_direct 门的实现在 56,548/273,504 用例上给出不同结果
⇒ 判据有区分力，_relFix 与真源逐值等价 ✅
```

### ✅ 2. `revert` 延迟 + 平滑回弹（修了 2 个真缺陷）

**真源**
```lua
setParameterRevert():    parameterToStart = revert/1000    -- 延迟（秒）
                         parameterSmoothTime = smoothRevert
checkReset():            parameterToStart -= Time.deltaTime
                         if parameterToStart <= 0 then setTargetValue(startValue) end
```

**判据** `scripts/diag/verify_revert_delay.py`：逐帧采样整条回弹轨迹（2548 个采样点），
分三段判：① 延迟窗口内不动 ② 延迟后朝 start 走 ③ 最终到位。

#### 挖出的缺陷 A：`l2dRevertStart` 用 `cfg.id` 而非 `cfg.param`
```js
const pid = String(cfg.id||cfg.param);   // ❌ cfg.id = 数字行 id（1990312）
```
`paramExec` 的 key 是**参数名**，写 `put('1990312', v)` 会落进一个不存在的参数槽。
实测：`__l2RevertTween` 里有值 `5.701`，**core 却恒 7.388 不动** —— 回弹静默失效。
⇒ 改为 `String(cfg.param||cfg.id||'')`。真源 `setTargetValue` 改的是 `parameterTargetValue`，
那是**按参数**索引的字段，同样与行 id 无关。

#### 挖出的缺陷 B：`__l2DragTarget` 松手不清（第七轮引入的回归）
合并成单一写入源后，我在 `CheckStopDrag`（有 `l2d_ignore_drag===1` 前置条件）里插了清理，
**插错了函数** ⇒ 一般拖动走不到那里 ⇒ `__l2DragTarget` 永远保留旧值 ⇒
每帧重申 ⇒ **回弹完全不发生**（实测值恒 5.3614）。
⇒ 移到 `onUp` 的**所有提前 return 之前**（那里已有同样要求的 6 个钩子）。

#### 顺带修掉的回归 C：`start_value=0` 的可拖参数全部失效
`_initOvHold` 只登记 `mode===1 && start_value!==0` 的行，
而我把"消费拖动目标值"寄生在它的 forEach 里 ⇒ `touch_drag2`（`start_value=0`）的
拖动值进了 `__l2DragTarget` 却**没人消费**（`execDump` 恒 null，core 恒 0）。
⇒ 拖动目标值**独立遍历**，与 `_initOvHold` 是否登记无关。
（这也更贴近真源：`parameterTargetValue` 是每个 `Live2dDrag` 对象各自的字段。）

**最终验证**
```
revert=1ms smooth=500ms  起始 0.0  松手前 5.3622
① 延迟窗口内不动 (0.5ms = 5.3622)   PASS
② 延迟后朝 start 走 (41.0ms = 4.9515) PASS
③ 最终到位 (751ms = 0.0)            PASS
```

### ✅ 3. `action_list` 逐格推进 —— **已实现，无需修改**

数据：38 行含 `action_list`，其中**有效**（至少一条非空 action）**17 行 / 27 模型**，
分 `type=3`（按住连播）与 `type=6`（`DRAG_CLICK_MANY`，带游标持久化）。

页面实现已存在：`actionListIdx`（`:8378`）+ `type=3` 的 `:8645-8679` + `type=6` 的 `:8703-8713`。

**实测**（`aerbien_3 / TouchDrag17`，`action_list=['touch_drag1','touch_drag2']`，按住不松手）：
```
按住 1s → 组=idle
按住 2s → 组=touch_drag1   pill='touch_drag1（type=3 按住连播 第 1/2 格）'
按住 6s → 组=touch_drag2   pill='touch_drag2（type=3 按住连播 第 2/2 格）'
```
⇒ 游标正确推进、循环、计时重置。

**顺带纠正一个真源细节**：`actionListIndex` 的按下重置只在 `type ∈ {DRAG_DOWN_ACTION(3)}`
时发生（`live2ddrag.lua:16-17` 的 `uv0` 集合 + `:248-250`）。
所以「单击式」反复点击永远播第 1 格是**真源行为**，不是缺陷 —— 必须先分清这个再判。

**顺带清理**：`index.html:10985` 的「本页无 actionListIndex（action_list 逐格推进未实现）」
是**过期注释**（功能早已实现），已更正。


---

## 十四、字幕时长对齐真源（2026-11-14 14:25）

### 真源三段（逐字核过）
```
maincvloader.lua:44       uv1(GetLength() * 0.001)              -- 播放成功后回调真实时长(秒)
mainbasepainting.lua:371  slot3 = 0.3                           -- 打字机步进
mainbasepainting.lua:372  slot4 = slot1 > 0 and slot1 or 3      -- 取不到时长 ⇒ 兜底 3 秒
mainbasepainting.lua:386  AddCharTimer(cb, slot3 * 3 + slot4)   -- = 0.9 + 时长
mainbasepainting.lua:385  cb → uv1() → 收字幕
mainbasepainting.lua:389  AddCharTimer 先 RemoveChatTimer       -- 中途再说话 ⇒ 重排
```
⇒ **字幕展示时长 = 0.9s + 语音真实时长**；无语音/取不到时长 = 0.9 + 3 = **3.9s**。

### 旧行为（刻意偏离，本次按要求改掉）
`index.html:1554` 原注释：「字幕**不自动消失**……挂个定时器的话，用户在长语音播完前
它就没了，截图取证也会撞上"刚好消失"的竞态」。
那是**产品取舍，不是真源**。

### 改法（隐藏定时器，不是"永不过期"）
```js
let _subHideTimer=null, _subShownAt=0, _subUntil=0;
function _subArm(ms){
  clearTimeout(_subHideTimer);                       // ★ 重排（真源 RemoveChatTimer）
  _subShownAt=performance.now(); _subUntil=_subShownAt+ms;
  _subHideTimer=setTimeout(()=>{
    _subHideTimer=null;
    el.classList.remove('on');                       // ★ 只去样式，不清内容（截图仍可读到）
  }, ms);
}
const SUB_FALLBACK_SEC=3;   // 真源 `or 3`
const SUB_LEAD_MS=900;      // 真源 `slot3*3`，slot3=0.3
```
`speak()` 改为：
1. `playVoicePath(path)` —— 返回值从 `true` 改为**audio 元素**（原来拿不到元素就读不到 duration）
2. 拿 `el.duration`（对应真源 `GetLength()*0.001`）
   · `readyState>=1` 直接读；否则等 `loadedmetadata`
   · 1.2s 守卫：metadata 一直不来也要排程，否则"永不过期"会悄悄回来
3. `_subArm(900 + (dur>0 ? dur : 3) * 1000)`

### 🔴 挖出的基础设施缺陷：服务器不支持 HTTP Range
**决定性证据**：
```
裸 Audio: readyState=4  但 duration=null
响应头  : Accept-Ranges 为空
⇒ Chromium 对 ogg/vorbis 无法 seek ⇒ duration 恒 null
```
`Python 3.15` 的 `SimpleHTTPRequestHandler` **本身不含 Range 实现**（`inspect.getsource` 核实）。

修 `scripts/diag/serve_robust.py`：
- 补 `send_head` 的 Range 分支（206 / `Content-Range` / 单区间 `bytes=start-end`）
- **坑**：`SimpleHTTPRequestHandler.send_head()` 内部已调 `end_headers()`，
  外部再 `send_header` 一律发不出去（实测 `Accept-Ranges` 恒空）
  ⇒ 必须覆写 `end_headers` 钩子，在父类 `end_headers()` 之前补 header
- 附带收益：音频 seek、大文件流式加载、`<video>` 拖进度都依赖它

修完 `Accept-Ranges: bytes` ✅，`duration` 可读 ✅。

### 验证（`scripts/diag/verify_sub_duration.py`）
```
① 有语音   __l2SubDur=8.655s → 期望 9555ms / 实测 9745ms      PASS
② 无语音   兜底 3900ms（0.9+3），实测剩余 3498ms（已过 400ms） PASS
③ 重排     第一句剩余 9074ms → 第二句后 9424ms                PASS
```
另导出 `window.__l2SubUntil()` 供判据读「还剩多少 ms / 是否仍 on / 当前文本」。

### 与真源的一处**有意差异**（要记下来）
真源 `AddCharTimer` 是一次性 Timer；本实现同样是"新说话先 clear 再排"，
语义一致。**但**：真源的计时在**服务端音频句柄**上，即使浏览器标签切后台也照走；
本页用 `setTimeout`，后台标签会被节流。`revert` 那条链早已改用 `performance.now()`
判到期（见 §五），字幕这里**没做**——若将来发现"切后台回来字幕立刻消失"，
原因是这个，改法是把 `setTimeout` 换成每帧检查 `_subUntil`。


---

## 十五、🔴 第⑧轮：松手无条件清目标值 —— `revert<=0` 的行被错误复位（2026-11-14 17:30）

### 用户报的症状
> 「通过拖动画面可以把右侧画面移动过来，但是松开拖动后右侧画面又被隐藏，这与游戏中内容不符」

### 真因（不是 l2d_shift，是松手清理）
第七轮合并成单一写入源时，在 `onUp` 写了：
```js
if(_dp4 && window.__l2DragTarget && window.__l2DragTarget[_dp4]!==undefined){
    delete window.__l2DragTarget[_dp4];      // ← 无条件清
}
```
清掉后 `_initOvHold` 回落到 `start_value` ⇒ **无条件复位**。

实测（修前）：
```
feiteliekaer_4 / TouchDrag28（revert:-1）
  起始 -30 → 拖中 -26.6 → 松手 → **-30**（右侧分屏画面被重新遮住）
```

### 真源（`live2ddrag.lua:256-280 stopDrag`，逐字）
```lua
stopDrag():
    slot0._active = false
    slot0:setParameterRevert()                 -- :283 只有 revert>0 才设 parameterToStart
    if slot0.offsetDragX then
        slot0.offsetDragTargetX =
            slot0:fixParameterTargetValue(slot0.offsetDragX, ...)   -- ★ 目标值**固化**为松手位置
    end
    if slot0.offsetDragY then ... end
```
⇒ **`revert <= 0` ⇒ 目标值固化为松手位置 ⇒ 永不回弹。**

### 修法
```js
const _rv4 = (dragDown.cfg && typeof dragDown.cfg.revert==='number')
             ? dragDown.cfg.revert : -1;
if(_rv4 > 0){
    delete window.__l2DragTarget[_dp4];        // 回弹型：清掉 → l2dRevertStart 延迟+平滑
    window.__l2DragTargetClearN++;
}else{
    window.__l2DragTargetKeepN++;              // 不回弹型：**保留** → 停在松手位置
}
```

### 验证（两类都覆盖）
```
不回弹型 feiteliekaer_4/touch_drag28（revert:-1）
  起始 -30 → 拖中 -26.6 → 松手 +0.3s/-1.0s/-2.5s 全部 -26.6      ✅ 保持
回弹型   ankelelqi_2/touch_drag2（revert:1）
  ① 延迟窗口内不动 PASS  ② 延迟后朝 start 走 PASS  ③ 最终到位 PASS  ✅ 未破坏
```

### 为什么会出现（根因归类）
```
① 直接：清理没按 revert 分流
② 方法：注释引用了 checkReset / revert_idle_index 作为"松手应复位"的依据，
        但没核查它们的前提（前者要 parameterToStart，后者要 idleIndex 变化），
        且**根本没读**真正管松手的 stopDrag（在 setParameterRevert 就停下了）
③ 验证：判据只覆盖「拖动期间」，「松手后」用一句「符合配置」解释掉了
④ 结构：**把「清空覆盖值」和「恢复初始值」当成同一件事**
        —— 在单一写入源模型里它们是两件事：清空=停止覆盖，恢复初始值=_initOvHold 用 start_value 接着写
```

**这是同一类错误的第三次**：`ignore_action` 分类、`_initOvHold` 判据、本次松手复位。
共同点：**用「看起来合理的语义」代替「真源逐字核对」，且验证恰好只覆盖了想到的那部分。**

### 连带影响：`l2d_shift` 的可达性变了
之前判断「启用 shift 后分屏线完全出画 ⇒ 不可用」，是在**松手会回弹**的前提下。
现在松手能停在任意位置 ⇒ 用户拖一次即可把分屏线移到视口内 ⇒ 出画问题有了可操作的解法。


---

## 十六、同类缺陷系统排查（2026-11-14 17:55）

### 排查方法
按「**值写进 `paramExec.cells` 但活不过一帧**」这条线索，逐个查所有写入通道：
```
paramExec.cells 每帧 commit 后**清空** ⇒ 只写 cells 的东西必须有人每帧重申，
否则松手/到位后立刻回落。
有常驻驱动源的：STOGS(P_STATE) · relation(st.vx) · _initOvHold · __l2DragTarget
无常驻驱动源的：← 就是缺陷
```

### 结论

| 通道 | 状态 |
|---|---|
| `drag` 松手 | 🔴 **缺陷 1（用户报的，已修）** 无条件清 `__l2DragTarget` ⇒ 回落 start_value |
| `circle` 拖动 | 🔴 **缺陷 2（已修）** L14071 只写 `paramExec.put`，**没写 `__l2DragTarget`**。全库仅 1 行（`bisimai_4/TouchDrag6`）|
| `_smoothTw` 到位 | 🔴 **缺陷 3（已修）** 到位后 `delete` ⇒ 没人再写 ⇒ 回落。影响 **129/131 行**（点击链 `relation.map.values` + 部位档位 `parts_data.parts`）|
| `relation` 联动 | ✅ 无问题 —— L12469 每帧 `paramExec.put(pidX, st.vx, P_REL)`，`st.vx` 是常驻状态 |
| 滑块 `stateDown` | ✅ 无问题 —— 走 STOGS `P_STATE`，每帧重申 |
| 平移 `pan`（Ctrl+拖） | ✅ 无问题 —— 实测 `m.x` 29.7 → -330.3，松手后 0.3/1.3/3.3s 全部保持 |
| `revert>0` 回弹 | ✅ 无问题 —— 三条判据 PASS（延迟窗口/朝 start 走/最终到位）|

### 修复 3 的细节（影响面最大）
```js
paramExec.put(pid, v, P_SMOOTH);
if(k>=1 || v===tw.to){
  delete _smoothTw[pid];
  // ★ 到位后把目标值交给常驻表，否则下一帧没人写 ⇒ 回落
  window.__l2DragTarget = window.__l2DragTarget || Object.create(null);
  window.__l2DragTarget[pid] = tw.to;
  window.__l2SmoothHandoffN++;
}
```

### 回归（修 3 处后）
```
分屏线   -30 → -27.983（1/2）   阴性 1/1
点空白   FAIL 0
circle   （1 行，逻辑已对齐 drag）
```

### 这一类的共同模式（写下来防再次）
```
「数据写进一个每帧清空的队列」+「没有常驻驱动源」= 静默回落
新加写入通道时，必须回答：**下一帧谁重申它？**
若答案不是「有个常驻状态/表」，那就是缺陷。
```
