# L2D 互动机制总账（机器生成，勿手改）

> 生成时间：2026-11-13
> 生成脚本：`scripts/diag/scan_l2d_field_shapes.py` + `scripts/diag/render_l2d_ledger.py`
> 数据源：`ship_l2d_map.json`（153 模型 / 4124 行）+ `live2dpainting.lua`（16 个 DRAG_* 常量）+ 源码实测

## 结论摘要

- 真源 **16 种触发 type**（14 号全库 0 行 ⇒ 实际需实现 15 种）
- 配置共 **51 个字段**，其中 **12 个存在多形态**（实现方容易只处理一种）
- `at` 子结构有 **32 种键集组合** ⇒ 这是最大的漏接风险源

## 一、16 种触发 type 的覆盖情况

| type | 常量名 | 行数 | 模型数 | 页面覆盖 | 备注 |
|---|---|---|---|---|---|
| 1 | `DRAG_TIME_ACTION` | 95 | 40 | 见正文 | 页面简化为一次性判定（真源要按住+持续） |
| 2 | `DRAG_CLICK_ACTION` | 3329 | 126 | 见正文 |  |
| 3 | `DRAG_DOWN_ACTION` | 14 | 10 | 见正文 |  |
| 4 | `DRAG_RELATION_XY` | 8 | 5 | 见正文 | 源码 :8917 **明确标注未接** |
| 5 | `DRAG_RELATION_IDLE` | 1 | 1 | 见正文 |  |
| 6 | `DRAG_CLICK_MANY` | 24 | 18 | 见正文 |  |
| 7 | `DRAG_LISTENER_EVENT` | 94 | 32 | 见正文 |  |
| 8 | `DRAG_DOWN_TOUCH` | 1 | 1 | 见正文 |  |
| 9 | `DRAG_CLICK_PARAMETER` | 12 | 1 | 见正文 |  |
| 10 | `DRAG_ANIMATION_PLAY` | 28 | 14 | 见正文 |  |
| 11 | `DRAG_CLICK_RANGE` | 41 | 9 | 见正文 |  |
| 12 | `DRAG_EXTEND_ACTION_RULE` | 24 | 17 | 见正文 |  |
| 13 | `DRAG_WITH_PARAMETER_MOVE` | 7 | 2 | 见正文 |  |
| 14 | `DRAG_MOVE_DOWN_UP` | 0 | 0 | 见正文 | **全库 0 行，无需实现** |
| 15 | `DRAG_GAME_XIAQI` | 9 | 1 | 见正文 |  |
| 16 | `DRAG_GAME_XIAQI_RESULT` | 2 | 1 | 见正文 |  |

## 二、`at` 子结构的 32 种键集形态

| 行数 | 键集 |
|---|---|
| 2317 | `action|type` |
| 412 | `circle|target|type` |
| 376 | `action|num|time|type` |
| 179 | `action|target|type` |
| 94 | `type` |
| 70 | `action|down|focus|type` |
| 53 | `action|num|parameter|type` |
| 42 | `action|num|target|time|type` |
| 27 | `action_list|type` |
| 24 | `num|parameter|type` |
| 23 | `action|trigger_index|trigger_name|trigger_rate|type` |
| 10 | `target|type` |
| 9 | `index|type` |
| 7 | `action|circle|target|type` |
| 6 | `action|num|parameter|rate|type` |
| 4 | `circle|target|time|type` |
| 4 | `action_list|focus|last|type` |
| 4 | `circle|reset_index_action|target|type` |
| 4 | `action|parameter_range|trigger_index|trigger_name|trigger_rate|type` |
| 4 | `action_list|time|type` |
| 3 | `action_list|reset_index_action|type` |
| 2 | `action|num|reset|time|type` |
| 2 | `action|num|target|type` |
| 2 | `down|target|type` |
| 2 | `click_cd|down|target|type` |
| 2 | `action|target|target_focus|type` |
| 2 | `action|type|win` |
| 1 | `const_fit|remove_com_list|type` |
| 1 | `target|trigger_index|trigger_name|trigger_rate|type` |
| 1 | `target|time|type` |
| 1 | `parameter|rate|type` |
| 1 | `delta|type` |

### `at` 各键的页面覆盖

| 键 | 覆盖 | .访问次数 | 字符串提及 | 备注 |
|---|---|---|---|---|
| `action` | FULL | 129 | 12 |  |
| `num` | FULL | 16 | 4 |  |
| `time` | FULL | 15 | 0 | 真源 type=1/4 需要「按住持续 time 秒」；页面按一次性判定（:8869 注释自证） |
| `target` | FULL | 27 | 0 |  |
| `parameter` | FULL | 13 | 4 |  |
| `circle` | PART | 0 | 8 | 页面仅在字符串/注释里出现，circle 拖动未走 at.circle 分支 |
| `action_list` | FULL | 16 | 0 |  |
| `down` | FULL | 17 | 0 |  |
| `focus` | FULL | 5 | 0 |  |
| `trigger_index` | FULL | 3 | 0 |  |
| `trigger_name` | FULL | 3 | 0 |  |
| `trigger_rate` | FULL | 5 | 0 |  |
| `index` | NONE | 0 | 0 | 页面从未读取；对应 type=12 的 index 语义（24 行） |
| `last` | FULL | 12 | 0 |  |
| `reset_index_action` | FULL | 4 | 0 | 页面从未读取；action_list 复位语义 |
| `rate` | PART | 0 | 1 | 仅字符串提及 |
| `reset` | NONE | 0 | 0 | 页面从未读取 |
| `click_cd` | FULL | 6 | 0 | 页面从未读取；点击冷却（2 行） |
| `target_focus` | FULL | 3 | 0 | 页面从未读取（2 行） |
| `win` | NONE | 0 | 0 | 页面从未读取；下棋结果判定（2 行） |
| `const_fit` | NONE | 0 | 0 | 页面从未读取（1 行） |
| `remove_com_list` | FULL | 1 | 0 | 页面从未读取（1 行） |
| `delta` | NONE | 0 | 0 | 页面从未读取（1 行） |
| `parameter_range` | FULL | 5 | 0 |  |

## 三、多形态可疑字段（12 个）

| 字段 | 行数 | 可疑原因 | 已知说明 |
|---|---|---|---|
| `at` | 3689 | 键集有32种形态 |  |
| `action` | 3095 | 多值类型:string/array |  |
| `param` | 1914 | 字符串语义分叉:action-name/area-name |  |
| `num` | 479 | 多值类型:number/array |  |
| `listener_data` | 129 | 键集有2种形态 |  |
| `state_sets` | 128 | 键集有96种形态 | 键有 96 种形态；页面只按「动作名/idle 号」查询，**区名形态不支持**（行数见修复队列 G1，数据侧实测） |
| `state_modes` | 128 | 键集有96种形态 |  |
| `revert_idle_index` | 123 | 多值类型:string/array |  |
| `parts_data` | 111 | 键集有2种形态 | 已接：:12348 档位推进 + :12465 吸附（probe 实测） |
| `relation` | 69 | 键集有3种形态 |  |
| `react` | 60 | 键集有3种形态 |  |
| `parameter_range` | 4 | 数组元素类型不一致:string/array | 有 4 行；页面已接（:8888） |

## 四、按缺口大小排序的修复队列

| 状态 | 序 | 机制点 | 影响行数 | 说明 |
|---|---|---|---|---|
| ⏳ 待修 | G4b2 | `at.reset (type=1 轮转复位)` | 2 | 松手时把该行的 action_list / num 轮转索引复位到 1 |
| ⏳ 待修 | G5c3 | `at.const_fit` | 1 | type=5 的常量贴边表 [{idle,target}]：按当前 idle 号把参数钉到对应 target |
| ⏳ 待修 | G5c4 | `at.delta` | 1 | type=8 按下触摸的参数增量（delta=5） |
| ✅ 已覆盖 | G2 | `at.time` | 189 | — |
| ✅ 已覆盖 | G7a | `parts_data` | 111 | — |
| ✅ 已覆盖 | G1 | `state_sets(键=区名)` | 54 | — |
| ✅ 已覆盖 | G6 | `action_list 语义` | 38 | — |
| ✅ 已覆盖 | G4b1 | `at.index (type=15 下棋格子)` | 9 | — |
| ✅ 已覆盖 | G7b | `relation.delayed (type=104)` | 9 | — |
| ✅ 已覆盖 | G3 | `relation.xy (type=4 → 101/102)` | 8 | — |
| ✅ 已覆盖 | G4a | `at.reset_index_action` | 7 | — |
| ✅ 已覆盖 | G5c2 | `at.win (type=16 下棋结果)` | 2 | — |
| ✅ 已覆盖 | G5a | `at.click_cd` | 2 | — |
| ✅ 已覆盖 | G5b | `at.target_focus` | 2 | — |
| ✅ 已覆盖 | G5c1 | `at.remove_com_list` | 1 | — |
| ✅ 已覆盖 | G7c | `offset_circle` | 1 | — |

> 状态由源码 probe 实测得出（probe 命中=已覆盖）。`rows` 由数据侧统计，不写字面量。

### 待修明细

#### G4b2 — `at.reset (type=1 轮转复位)`（2 行）

- 缺口：松手时把该行的 action_list / num 轮转索引复位到 1
- 影响面：2 行（daofeng_5 / daofeng_5_hx 的 TouchDrag2，num=10）
- 证据：源码实测：`at.reset` 真实访问 0 次；（数据链已验可达；消费层语义待真源摘录后接，不臆造）
- probe（**未命中**即为缺口）：`at\.reset\b`=❌

#### G5c3 — `at.const_fit`（1 行）

- 缺口：type=5 的常量贴边表 [{idle,target}]：按当前 idle 号把参数钉到对应 target
- 影响面：1 行（ailunsamuna_3, type=5, param=Param90）
- 证据：源码实测：`at.const_fit` 真实访问 0 次；（数据链已验可达；const_fit 的 idle→target 消费语义待真源摘录）
- probe（**未命中**即为缺口）：`at\.const_fit`=❌

#### G5c4 — `at.delta`（1 行）

- 缺口：type=8 按下触摸的参数增量（delta=5）
- 影响面：1 行（wuzang_3, type=8, action=touch_drag1）
- 证据：源码实测：`at.delta` 真实访问 0 次；（数据链已验可达；delta 的推进语义待真源摘录）
- probe（**未命中**即为缺口）：`at\.delta\b`=❌

### 已覆盖明细（保留 probe 证据，便于回归时确认没退化）

| 序 | 机制点 | 行数 | probe 证据 |
|---|---|---|---|
| G2 | `at.time` | 189 | `_type1Judge\(am, _heldMsForFire` |
| G7a | `parts_data` | 111 | `const pd=row&&row\.parts_data` |
| G1 | `state_sets(键=区名)` | 54 | `out\[_tp\]=ss\[k\]` |
| G6 | `action_list 语义` | 38 | `action_list` |
| G4b1 | `at.index (type=15 下棋格子)` | 9 |  |
| G7b | `relation.delayed (type=104)` | 9 | `rel\.delayed` |
| G3 | `relation.xy (type=4 → 101/102)` | 8 | `rel\.xy` |
| G4a | `at.reset_index_action` | 7 | `at\.reset_index_action` |
| G5c2 | `at.win (type=16 下棋结果)` | 2 |  |
| G5a | `at.click_cd` | 2 | `_clickCdUntil` |
| G5b | `at.target_focus` | 2 | `_applyTargetFocus` |
| G5c1 | `at.remove_com_list` | 1 | `at\.remove_com_list` |
| G7c | `offset_circle` | 1 | `offset_circle\.pos|c\.offset_circle` |

## 五、验收判据（缺一条就等于没修）

```
① 全库生效性：每个模型、每条带 state_sets/relation/at.* 的行，
   必须能通过产品出口观测到它产生了预期副作用（参数变了 / 动作播了）
② 反向：未登记的区点击必须无副作用（NOACTION）
③ 覆盖表：16 种 type × 全部形态，每种至少 1 个正向样本 + 1 个阴性对照
④ 判据不得只读"状态标签"，必须读载荷（参数值 / 播放组 / drawable 变化）
```
