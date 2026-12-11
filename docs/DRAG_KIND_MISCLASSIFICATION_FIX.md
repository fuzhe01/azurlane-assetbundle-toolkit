# 105 行拖动被标错类：真源核对 + 导出器修复（2026-12-11）

> 用户要求先修「23 行名字不在模型」再重写普查；这两个做完后暴露的**新真缺陷**：
> 105 行「真源有拖动偏移量、但导出 kind 不是 drag」⇒ 进不了 `DRAG_MAP` ⇒ **拖不动**。

## 一、先跑取值链（DoD 6.6）

`scripts/diag/verify_offset_drag_semantics.js`：

```
105 行按 type 分组：
  type=1 kind=action (75)  → offset 非零 75/75
  type=2 kind=action (14)  → 14/14
  type=2 kind=circle ( 4)  → 4/4
  type=3 kind=action ( 2)  → 2/2
  type=6 kind=action ( 1)  → 1/1
  type=7 kind=type7  ( 9)  → 9/9
⇒ offset 全部非零
```

## 二、真源核对（决定性）

### `live2ddrag.lua:688-712 updateDrag`（逐字）

```lua
688: slot0.updateDrag = function(slot0)
689:     if not slot0.offsetX and not slot0.offsetY then
690:         return                                    -- ← offset 是拖动的**前提**
691:     end
692:
695:     if slot0._active then
696:         slot2 = Input.mousePosition
698:         if slot0.offsetX and slot0.offsetX ~= 0 then
699:             slot0.offsetDragX = slot0.offsetDragTargetX
700:                 + (slot2.x - slot0.mouseInputDown.x) / slot0.offsetX   -- ← 分母
703:         if slot0.offsetY and slot0.offsetY ~= 0 then
704:             slot0.offsetDragY = slot0.offsetDragTargetY + (slot2.y - ...) / slot0.offsetY
```

⇒ **`offset_x/y` 非零 ⇔ 这一行能拖**。

### `live2ddrag.lua:235-254 startDrag`

```lua
235: slot0.startDrag = function(slot0, slot1)
236:     if slot0.ignoreAction and slot0.l2dIsPlaying then
237:         return                                    -- 只拦这一条
238:     end
242:     if not slot0._active then
243:         slot0._active = true
249:             slot0.actionListIndex = 1
```

⇒ **完全不看 `action_trigger.type`**，也**没有 `kind` 概念**（`kind` 是本项目导出的派生标签）。

### `live2ddrag.lua:30-31`

```lua
28: slot0.offsetX = slot1.offset_x
30: if slot0.offsetX == 0 then
31:     slot0.offsetX = nil                          -- 全 0 等价于没有
```

### 与「动作触发」的关系

真源里 `updateDrag` 与 `triggerAction` 是**两个并行分支**——同一个 `Live2dDrag` 对象
既拖参数也按 type 触发动作，**不互斥**。

## 三、缺陷定位

`scripts/build_ship_l2d_map.py` 的 `classify()` 里，拖动判定原在派生链**末端**，
前面有三道更早的 `return` 会抢走它：

```python
L470  if at.get('action'):        -> return 'action'   (L504)   # 抢走 92 行
L505  if at.get('action_list'):   -> return 'action'   (L507)   # 抢走 0 行
L522  if _override:               -> return 'action'   (L533)   # 抢走 0 行
L535  if t == 7:                  -> return 'type7'    (L536)   # 抢走  9 行
L465  if not _override and at.get('circle'): -> return 'circle'  # 抢走  4 行
...
L567  if offset_x or offset_y and param: -> return 'drag'       # 永远轮不到
```

## 四、修法

把「非零 offset + 绑参数」判定**提到整条链最前**（在 `at.circle` 之前）：

```python
# 例外保持不抢：
#  · offset_circle 非空 ⇒ 圆盘交互（真源 :714 updateCircleDrag 前置独立）
#  · offset 全为 0     ⇒ 真源 :30-31 置 nil，不算拖动
#  · parameter 为空/empty ⇒ 没有可驱动的参数
_has_off = bool((_ox and _ox != 0) or (_oy and _oy != 0))
if _has_off and (not _has_oc) and _p and _p != 'empty':
    extra['dragAxis'] = 'x' if (_ox and _ox != 0) else 'y'
    return 'drag', extra
```

**为什么不会破坏动作触发**：页面 `ACTION_MAP` 建表**不看 kind**
（`index.html:3065-3067` 只看 `action/action_list/relation.map` 或 `at.down|circle + target`）
⇒ 标成 `drag` 后动作仍能被收录并触发。

## 五、重建与对照

```
行数: 3934 → 3934   ✅ 无增减
kind 变化（共 105 行）:
  action → drag   92 行
  type7  → drag    9 行
  circle → drag    4 行
原本 drag 被改成别的: 无 ✅
新产物里 kind=drag 但真源无 offset: 0 ✅
```

**最终分布**：`action 2895 / circle 410 / drag 361 / global 124 / type7 74 / none 36 / typed 34`
（`drag` 从 256 → 361，+105）

## 六、效果验证

`scripts/diag/verify_105_drag_fixed.js`：

```
非零 offset + 绑参数 + 无 offset_circle 的行: 361
能进 DRAG_MAP（kind=drag && draw && param）: 356 / 361
未通过 5 行:
  gaoxiong_7/TouchDrag21    draw 不在 HitAreas（模型没这个区，点不到）
  yilishabai_6/ArtMesh297/298/299  同上（draw 被填成 artMesh 名）
  + 1 行缺 draw
```

⇒ **356/361 修复**；剩 5 行是数据本身问题（模型没这个区），非分类错误。

## 七、circle 那 4 行的说明

```
jianye_4/TouchDrag3       at={"circle":true,"target":1,"type":2}  offset=(0,150)
shengluyisi_5/TouchIdle15 同上                                    offset=(14,0)
wuerlixi_3/TouchDrag3     同上                                    offset=(9999999,0)
wuerlixi_3/TouchDrag4     同上                                    offset=(9999999,0)
```

它们**同时**有 `at.circle=true`（参数切档）**和**非零 offset（位移拖动）。
按真源两件事并行 ⇒ `kind=drag`（可拖），且 `at` 完整保留
⇒ `ACTION_MAP` 仍会收录（实测这 4 行都在 `at.circle|down + target 数字` 名单里）。

## 八、页面回归

```
wuzang_3 → p33 f0 a1 r1
qiye_10  → p33 f0 pWait-TO a1 r1
```

重建产物后页面自检全绿，未被破坏。

普查连带改善：不可达 **41 → 35**（105 行改对后，6 行从"无入口"变可达）。

## 九、教训

```
1. 「kind 字段」是本项目**导出时派生的标签**，不是游戏数据。
   判断"这行能不能拖"必须回到真源（offset_x/y 非零 ⇔ updateDrag 不早退），
   而不是看我们自己的派生标签。

2. 派生逻辑的**分支顺序**决定结果。
   拖动判定写在链末端 ⇒ 被三道更早的 return 抢走 105 行，
   而每一道单独看都"有理由"（有 action 就该播动作 / type7 是事件行）。

3. 一个行可以同时属于多种交互。
   `at.circle` + offset 并存时，不该二选一 —— 真源里它们是并行分支。
```

技能: 无新增（三条教训写入本文档）
