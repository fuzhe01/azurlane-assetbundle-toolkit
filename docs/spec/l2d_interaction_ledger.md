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
| `action` | FULL | 110 | 12 |  |
| `num` | FULL | 18 | 4 |  |
| `time` | NONE | 0 | 0 | 真源 type=1/4 需要「按住持续 time 秒」；页面按一次性判定（:8869 注释自证） |
| `target` | FULL | 11 | 0 |  |
| `parameter` | FULL | 11 | 4 |  |
| `circle` | PART | 0 | 8 | 页面仅在字符串/注释里出现，circle 拖动未走 at.circle 分支 |
| `action_list` | FULL | 9 | 0 |  |
| `down` | FULL | 7 | 0 |  |
| `focus` | FULL | 5 | 0 |  |
| `trigger_index` | FULL | 3 | 0 |  |
| `trigger_name` | FULL | 3 | 0 |  |
| `trigger_rate` | FULL | 5 | 0 |  |
| `index` | NONE | 0 | 0 | 页面从未读取；对应 type=12 的 index 语义（24 行） |
| `last` | FULL | 6 | 0 |  |
| `reset_index_action` | NONE | 0 | 0 | 页面从未读取；action_list 复位语义 |
| `rate` | PART | 0 | 1 | 仅字符串提及 |
| `reset` | NONE | 0 | 0 | 页面从未读取 |
| `click_cd` | NONE | 0 | 0 | 页面从未读取；点击冷却（2 行） |
| `target_focus` | NONE | 0 | 0 | 页面从未读取（2 行） |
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
| `state_sets` | 128 | 键集有96种形态 | 键有 96 种形态；页面只按「动作名/idle 号」查询，**区名形态（265 条/20 模型）不支持** |
| `state_modes` | 128 | 键集有96种形态 |  |
| `revert_idle_index` | 123 | 多值类型:string/array |  |
| `parts_data` | 111 | 键集有2种形态 | 有 111 行；页面处理情况待核 |
| `relation` | 69 | 键集有3种形态 |  |
| `react` | 60 | 键集有3种形态 |  |
| `parameter_range` | 4 | 数组元素类型不一致:string/array | 有 4 行；页面已接（:8888） |

## 四、按缺口大小排序的修复队列

| 序 | 缺口 | 影响行数 | 说明 |
|---|---|---|---|
| 1 | `state_sets(键=区名)` | 265 | 页面只支持「动作名/idle 号」查询键，不支持**区名**形态 ⇒ 265 条从未生效 |
| 2 | `at.time` | 189 | type=1/4 需「按住 + 参数到位 + 持续 time 秒」；页面按一次性判定 |
| 3 | `parts_data` / `relation.delayed` / `offset_circle` | ~~121~~ | **✅ 已核实：三个都已实现**（见第六节核验记录） |
| 4 | `action_list 逐格推进` | 38 | S1115 已查清：真源是「多实例并发、isPlaying 只让第一个播」，非轮转 |
| 5 | `at.index / at.reset_index_action / at.reset` | 18 | 三个键页面完全未读取 |
| 6 | `at.click_cd / at.target_focus / at.win / at.const_fit / at.remove_com_list / at.delta` | 9 | 六个键页面完全未读取（量小但都是独立语义） |
| 7 | `relation.xy (type=4)` | 8 | 源码 :8917 明确标注未接；TD20/21 就属这条路 |

### 队列明细

#### G1 — `state_sets(键=区名)`（265 行）

- 缺口：页面只支持「动作名/idle 号」查询键，不支持**区名**形态 ⇒ 265 条从未生效
- 影响面：chaijun_6(76) / feiteliekaer_4(46) / jinluhao_3(28) / sebao_2(24) …
- 证据：feiteliekaer_4 的 110 个动作组里无 TouchDrag23/TouchIdle2 ⇒ 键是区名

#### G2 — `at.time`（189 行）

- 缺口：type=1/4 需「按住 + 参数到位 + 持续 time 秒」；页面按一次性判定
- 影响面：type=1 有 95 行 / 40 模型
- 证据：真源 live2ddrag.lua:1006-1021 / :1077-1096

#### G7 — `parts_data(111) / relation.delayed(9) / offset_circle(1)`（121 行）

- 缺口：覆盖情况未核实（本轮只做了形态统计）
- 影响面：需逐个核对源码是否真的消费
- 证据：本轮未查

#### G6 — `action_list 逐格推进`（38 行）

- 缺口：S1115 已查清：真源是「多实例并发、isPlaying 只让第一个播」，非轮转
- 影响面：38 行
- 证据：TROUBLESHOOTING S1115

#### G4 — `at.index / at.reset_index_action / at.reset`（18 行）

- 缺口：三个键页面完全未读取
- 影响面：type=12 扩展动作规则 24 行
- 证据：源码 grep 结果：`.index` / `.reset_index_action` / `.reset` 访问次数均为 0

#### G5 — `at.click_cd / at.target_focus / at.win / at.const_fit / at.remove_com_list / at.delta`（9 行）

- 缺口：六个键页面完全未读取（量小但都是独立语义）
- 影响面：共 9 行
- 证据：源码 grep：访问次数全为 0

#### G3 — `relation.xy (type=4)`（8 行）

- 缺口：源码 :8917 明确标注未接；TD20/21 就属这条路
- 影响面：type=4 共 8 行 / 5 模型
- 证据：用户实测「idle 下 TD20/21 会随机播动作」⇒ 游戏里确实会触发

## 五、验收判据（缺一条就等于没修）

```
① 全库生效性：每个模型、每条带 state_sets/relation/at.* 的行，
   必须能通过产品出口观测到它产生了预期副作用（参数变了 / 动作播了）
② 反向：未登记的区点击必须无副作用（NOACTION）
③ 覆盖表：16 种 type × 全部形态，每种至少 1 个正向样本 + 1 个阴性对照
④ 判据不得只读"状态标签"，必须读载荷（参数值 / 播放组 / drawable 变化）
```


---

## 六、G7 核验记录（2026-11-13）

本轮逐个读源码确认，**这三个字段都已实现**，不是缺口：

| 字段 | 行数 | 实现位置 | 证据 |
|---|---|---|---|
| `parts_data` | 111 | `index.html:8735` `firePartStep` | `const prs=_partStepRows(name); for(const r of prs){ firePartStep(r, name); }` |
| `relation.delayed`（type=104） | 9 | `index.html:10954` | 注释写明「补 relation.delayed（type=104 延时联动）」，并引真源 `live2ddrag.lua:857-879` |
| `offset_circle` | 1 | `index.html:9404` 导出 + `:12657` 消费 | 出口透出 + `offsetCircle` 分支 |

⇒ **修复队列从 7 项缩减为 6 项，总缺口行数从 648 降为 527。**

### 更新后的队列（按影响行数）
| 序 | 缺口 | 影响行数 |
|---|---|---|
| 1 | `state_sets`(键=区名) | 265 |
| 2 | `at.time` | 189 |
| 3 | `action_list` 逐格推进 | 38 |
| 4 | `at.index` / `at.reset_index_action` / `at.reset` | 18 |
| 5 | `at.click_cd` / `target_focus` / `win` / `const_fit` / `remove_com_list` / `delta` | 9 |
| 6 | `relation.xy`（type=4） | 8 |
