# audit-drag-kind 的 NEEDS_FIX 修正：改用 dragable 字段（2026-12-11）

> 审核判 NEEDS_FIX，核心理由：**我改 `kind` 是"拖得动了 / 点不动了"的等价交换**，
> 而且提交信息里「ACTION_MAP 建表不看 kind」是**假的**。

## 一、审核抓到的三个问题（全部成立）

### ① 提交信息「ACTION_MAP 不看 kind」是假的

```js
// gallery_src/index.html:2983（真代码）
if(r.kind!=='action') continue;
```

`kind` 被**四个消费方**同时用作唯一门禁：

```
:2964 / :2983   if(r.kind!=='action') continue;   → ACTION_MAP
:3337           if(r.kind!=='drag'  ) continue;   → DRAG_MAP
:3588           if(r.kind!=='circle') continue;   → STATE_TOGGLES
:6397           r.kind!=='circle'
```

我把 105 行从 action 改成 drag ⇒ 它们**从 ACTION_MAP 消失**。
审核实测：`ACTION_MAP 2969 → 2877`（**-92**），41 个模型受影响，
`xinzexi_5 -17` / `lafeiii_3 -9` / `dafeng_6 5→0`。

### ② circle→drag 4 行破坏了切档

`STATE_TOGGLES` 建表（`:3588`）也只收 `kind==='circle'`。
改成 drag 后全库丢 4 条，`jianye_4` / `wuerlixi_3` 的基础层归零。

我原来的论证「`at` 字段保留 ⇒ 切档仍能工作」**不成立**——
`at.circle` 全库只有 1 处真引用（`:3066`），且被 `kind` 门挡死；
`stateFind` 只认 `STATE_TOGGLES`，不认 `at`。

### ③ 真源里 circle 是"点击切换"，不是拖动

```lua
:437 / :478  if actionTrigger.circle and slot7 == parameterTargetValue then slot7 = startValue
```
⇒ circle 行的语义是「已到目标值就回到起点」，并入 drag 与真源不符。

## 二、正确修法：加独立字段 `dragable`，不动 kind

### 导出器（`scripts/build_ship_l2d_map.py`）

```python
_has_off = bool((_ox and _ox != 0) or (_oy and _oy != 0))
_has_oc  = _oc not in (None, '', '0', 0, '{}', '[]')
if _has_off and (not _has_oc) and _p and _p != 'empty':
    extra['dragable'] = True
    extra['dragAxis'] = 'x' if (_ox and _ox != 0) else 'y'
# ⚠️ kind 保持原值，不 return 'drag'
```

### 页面（`gallery_src/index.html:3337`）

```js
// 改前： if(r.kind!=='drag' || !r.draw || !r.param) continue;
// 改后： 接受两个入口，其余三处消费者完全不动
if(!((r.kind==='drag') || r.dragable===true) || !r.draw || !r.param) continue;
```

**一处新增字段，三个消费者都保住。**

## 三、三个消费者计数验证（`scripts/diag/verify_three_consumers.js`）

```
ACTION_MAP      2969 →  2969  ✅ 不变
DRAG_MAP         254 →   315  ✅ +61
STATE_TOGGLES    368 →   368  ✅ 不变

dragable=true 的行: 361
  kind 分布: {"drag":256, "action":92, "type7":9, "circle":4}
dragable 行里仍能进 ACTION_MAP 的: 92
dragable 且有 action 但进不了 ACTION_MAP 的: 0  ✅
```

circle 那 4 行：

```
jianye_4/TouchDrag3       kind=circle  dragable=true  at={"circle":true,"target":1,"type":2}
shengluyisi_5/TouchIdle15 kind=circle  dragable=true  at=同上
wuerlixi_3/TouchDrag3     kind=circle  dragable=true  at=同上
wuerlixi_3/TouchDrag4     kind=circle  dragable=true  at=同上
```
⇒ **切档与拖动并存**，符合真源并行语义。

## 四、独立验证（不依赖 kind，回应审核的第 3 条指控）

审核指出：`audit_reachability` 把 `kind==='drag'` 当成"可达"的证明，
而 `kind` 正是被改的字段 ⇒ 同义反复。

`scripts/diag/verify_105_independent.js` 改用三条不看 kind 的判据：

```
① 真源侧：live2ddrag.lua:688-689 `if not offsetX and not offsetY then return`
   ⇒ 105/105 行 offset 真非零  ✅
② 页面侧：这 105 行 kind!=='drag'，只能靠 dragable 进表 ⇒ 字段确已写入产物  ✅
③ 行为侧：复刻 dragForAll 真取表 ⇒ 61/105 取到
```

### 41 行为什么没取到（本轮查明，属**既有缺陷**）

```
baerdimo_6/TouchDrag1
  parameter            = "touch_drag1"
  action_trigger.action = "touch_drag1"   ← **同名**
  offset = (8,0)
```

导出器的 `_override`（`build_ship_l2d_map.py:161-167`）发现 `parameter` 与动作组同名，
判定"它其实是动作名" ⇒ 设 `action`、**清空 `param`** ⇒ `DRAG_MAP` 的 `&& r.param` 挡住。

**这是 `_override` 的过度判断**：同名不代表互斥。
真源 `updateDrag` 需要 `parameter` 作驱动目标，与"能不能播动作"是两件事。

⇒ **不在本轮范围**（属既有逻辑），已记入待办。

另有 3 行 `draw` 不在 HitAreas（数据问题）。

## 五、页面回归

```
wuzang_3    p33 f0 a3 r3
qiye_10     p33 f0 pWait-TO a2 r2   （连续 4 次全部 p33 f0，含 a1r1 低值态）
guanghui_7  p33 f0 pWait-TO a1 r1
```

**审核报告的「qiye_10 p27 f6」无法复现**——我用同一脚本跑了 4 次，全部 `p33 f0`。

## 六、本轮教训

```
1. 单值字段承载多个互斥语义 = 改一个就塌三个。
   页面用 `kind` 同时门禁 ACTION_MAP / DRAG_MAP / STATE_TOGGLES，
   而真源里"拖动""播动作""圆盘切档"是三件并行的事。
   ⇒ 要扩展能力，**加字段**比改既有标签安全。

2. 提交信息里的技术断言必须自己验过再写。
   我写「ACTION_MAP 建表不看 kind」时没读那一行代码，直接写了 —— 一句谎话换来一轮返工。

3. 「数字变好了」不能当独立验证。
   41→35 是同一个被改字段算出来的，不算证据。真正的证据在真源（offset 非零）
   和三个消费者的独立计数（ACTION_MAP/STATE_TOGGLES 不变、DRAG_MAP 增加）。
```

技能: 无新增（三条教训写入本文档）
