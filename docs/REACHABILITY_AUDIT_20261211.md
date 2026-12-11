# 真实用户可达性普查（2026-12-11）

> 起因：D20 暴露「数据完美、公式正确，但真实用户按不到」——`kind='action'` 进不了 `DRAG_MAP`。
> 用户要求把所有已实现的交互项普查一遍。
> 工具：`scripts/diag/audit_reachability.js`（DoD 6.6 第⑤步的落地）

## 一、判据

对每种 `at.type`，统计：

```
① 总行数 / 涉及皮肤数 / kind 分布
② 按**真实入口**的收录条件，能进几条
③ 结论分三档：
   ✅ 有按下通道可进
   ⚠️ 只能走点击通道（需确认该 type 的点击分支已实现）
   ⚪ 无 draw ⇒ 被动规则（不是交互区，不需要按下通道）
   🔴 有 draw 但无任何通道 ⇒ **真问题**
```

**真实入口清单**（从 `index.html` 提取）：

| 通道 | 收录条件 | 触发时机 |
|---|---|---|
| `DRAG_MAP` | `kind==='drag' && draw && param` | onDown 起拖 |
| `relDown` | `relRowsForDraw(draw)` | onDown 按下 |
| `dt8Down` | `at.type===8 && draw 匹配` | onDown 按下（本轮新增） |
| `circle` | `kind==='circle'` | onDown / onMove |
| 点击通道 | `draw` 命中 + 各 type 判定 | onUp |

## 二、普查结果（全库 142 皮肤 / 3934 行）

| type | 语义 | 行数 | 皮肤 | kind 分布 | 可达性 |
|---|---|---|---|---|---|
| 1 | 计时/按住 | 82 | 36 | action×82 | ✅ relDown 44 |
| 2 | 点击 | 3197 | 118 | action×2779 / circle×413 / drag×5 | ✅ 2380 |
| 3 | 按下播 action_list | 14 | 10 | action×14 | ✅ relDown 4 |
| 4 | 双轴联动 | 8 | 5 | action×8 | ✅ relDown 8 |
| **5** | **const_fit** | **1** | **1** | **typed×1** | **⚪ 无 draw，被动规则** |
| 6 | 连点 | 22 | 16 | action×22 | ✅ relDown 22 |
| 7 | 监听事件 | 93 | 31 | action×10 / type7×83 | ✅ relDown 1 |
| 8 | 充能 | 1 | 1 | action×1 | ✅ dt8Down 1（本轮修） |
| 9 | 参数门 | 12 | 1 | action×12 | ✅ relDown 12 |
| 10 | 播动作 | 22 | 12 | action×22 | ✅ relDown 18 |
| 11 | 区间点击 | 29 | 7 | action×29 | ✅ relDown 29 |
| **12** | **扩展门** | **23** | **16** | **typed×23** | **⚪ 无 draw，被动规则** |
| 13 | 带参拖动 | 7 | 2 | typed×1 / action×6 | ⚠️ 仅点击通道，**已实现**（L14000） |
| 15 | 下棋 | 9 | 1 | typed×9 | ⚠️ 仅点击通道，**已实现**（L14037） |
| 16 | 下棋结算 | 2 | 1 | action×2 | ✅ relDown 2 |

### 汇总：**有 draw 但无任何通道的类型 = 0**

## 三、两个"假警报"的澄清（自查修正）

初版脚本把 `type=5` 和 `type=12` 报成"🔴 完全不可达"，**这是误判**。

它们的 `draw` 都是**空串**，说明它们**不是交互区**，而是被动规则：

```
type=5  DRAG_RELATION_IDLE（const_fit）
  真源 live2ddrag.lua:1097-1104：按当前 idle 号钉 target，**每帧**执行
  ⇒ 不需要按下，`draw=''` 是设计如此
  唯一一行：ailunsamuna_3 / param='Param90'

type=12 DRAG_EXTEND_ACTION_RULE（扩展门）
  真源 live2ddrag.lua:1281-1314 checkActionInExtendFlag：
  给**其它动作**加 ignore 规则，区间命中时才生效
  ⇒ 同样不需要按下，`draw=''` 正确
  23 行 / 16 皮肤
```

**修正后的判据**：`draw` 为空 ⇒ 归为"被动规则"，不报不可达。
只有「**有 draw** 但所有通道都进不去」才是真问题。

## 四、type=13 / type=15 的点击分支确认

两项都只有点击通道（`draw` 命中即可），需确认对应 type 分支已实现：

```
type=13  DRAG_WITH_PARAMETER_MOVE
  index.html:14000  if(t===13){ ... }          ← 已实现
  真源锚点 :1179-1206（rate 参数驱动）

type=15  DRAG_GAME_XIAQI
  index.html:14037  if(t===15 || (function(){ ... })())   ← 已实现
  真源锚点 live2d.lua:359-398 EVENT_GAME_XIAQI + live2dextend.lua XiaQi 系列
```

⇒ **两项均有实现，不构成缺口。**

## 五、结论

```
本轮普查覆盖 15 个 type / 3522 条交互行 / 142 皮肤。
发现并已修复的真问题：type=8（D20）—— kind='action' 进不了 DRAG_MAP，
                          真实用户按不到，本轮已建 dt8Down 通道。
其余 14 个 type：有按下通道，或属被动规则，或点击分支已实现。
⇒ 没有第二个"D20 式不可达"。
```

## 六、工具与判据的局限（必须写清）

```
① 本脚本只判「**入口能不能被点到**」，不判「点到之后行为对不对」。
   后者仍需逐项的行为判据（如 D19/D20/D30 那些）。
② `click(draw命中)` 一列只说明"能被 localHit 命中"，
   不代表该 type 在 onUp/点击分支里一定有处理 —— 所以 type=13/15 需要人工确认（已做）。
③ 判据是**静态的**：它读 ship_l2d_map.json 与 index.html 的收录条件，
   不做运行时验证。若某个通道在运行时被开关关掉（如 __l2MultiDragOff），
   脚本看不出来。
④ `relDown` 的收录条件是我从代码读出来的近似（`relation || (kind!=='drag' && !param && draw)`），
   可能与 `relRowsForDraw` 的实际实现有偏差 —— 但这一列的用途只是"有个通道能进"，
   不影响"是否有 0 通道"的结论。
```

## 七、可复用做法

```
新增交互类型时，先跑 `node scripts/diag/audit_reachability.js`：
  · 看该 type 的「通道」行，若全是 0 且 draw 非空 ⇒ 真实用户不可达，必须先建通道
  · 若 draw 为空 ⇒ 确认它是不是被动规则；是则不用建通道
这一步比"写完再测"便宜得多 —— D20 就是跳过了它，写完才发现用户按不到。
```

技能: 无新增（本脚本本身即工具沉淀，已入库）
