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
| 2 | `at.time`(type=1 的 75 行) | ~~189~~ → **75** | ✅ **已修**（type2 的 106 行是冗余字段；type4 的 8 行并入 G6） |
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
| 3 | `action_list`(type=3 的 14 行) | ~~38~~ → **14** | ✅ **已修**（type=6 的 24 行走 relation.map，本就正确） |
| 4 | `reset_index_action`（7 行）| ~~18~~ → **7** | ✅ **已修**（`at.reset` 真源 0 处读取=冗余；`at.index` 属整块下棋小游戏未实现） |
| 5 | `at.click_cd` / `target_focus` / `win` / `const_fit` / `remove_com_list` / `delta` | 9 |
| 6 | `relation.xy`（type=4） | 8 |


---

## 七、G2 完成记录（2026-11-13）—— `at.time` / type=1 按住累积

### 精确核算（修正了总账原来的 189 行口径）
```
真源只有三处消费 time（slot3）：
  :1011  type=1 DRAG_TIME_ACTION   → 页面未用 time（简化为一次性判定）  **真缺口 75 行 / 37 模型**
  :1049  type=3 DRAG_DOWN_ACTION   → 页面 :8909 已用 action_list[i].time  ✅ 已实现
  :1086  type=4 DRAG_RELATION_XY   → 整段未接（并入 G6）                **8 行**
⇒ type=2 的 106 行 time **不参与任何判定**（真源 DRAG_CLICK_ACTION 分支不读 slot3）
⇒ 真实缺口 = 75 + 8 = **83 行**，其中 type=1 的 75 行本轮已修
```

### 修复内容（两处，缺一不可）
```
① 语义层：type=1 分支补 ③④「按住时长 >= time」
   gallery_src/index.html 的 t===1 分支
   新增闭包变量 _heldMsForFire（onUp 写、fireTrigger 读）

② 出口层（**与 S915 完全同类的坑**）：
   ACTION_MAP 的 rec 早就该带 time，但 onUp 优先走 __l2ActionFor(:8460)，
   它构造的对象**没有 time** ⇒ am.time 恒 undefined ⇒ 判据退化成 `>= 0ms`
   ⇒ 两处都补：rec(:1688) 与 __l2ActionFor(:8460)
```

### 验证（DoD 6.5：已知阳性 + 已知阴性两条都要贴）
```
样本：aersasi_2 / TouchIdle1（type=1, num=10, time=0.1, param=Paramtouch_idle1）
前置：把 Paramtouch_idle1 注入到 10（否则会先被「参数偏离」判据拦掉，测不到 time）

阴性（快击 33ms < 100ms）：
  cur='idle'  pill='type=1 参数 Paramtouch_idle1 已到位，但按住 33ms < 需要 100ms，不播'
  ⇒ 判据① PASS（新行为；旧实现会播）

阳性（按住 401ms >= 100ms）：
  cur='touch_idle1'  pill='... 近 10 ±2.50，按住 401ms >= 100ms'
  ⇒ 判据② PASS
```

### 出口直读（DoD 6.5 第二种证据）
```
__l2ActionFor('TouchIdle1') → {"action":"touch_idle1","type":1,"num":10,...,"time":0.1}
hasTime: true   timeVal: 0.1
```


---

## 八、G2 出口层修复 + 回归判据（2026-11-13）

### 两条防线，缺一即失效
```
① 语义层：type=1 的 `t===1` 分支补 ③④「按住时长 >= time」
② 出口层：`__l2ActionFor`（:8460）构造的对象**必须带 `time`**
   ## 这是与 S915 `ignore_action` 完全同类的坑（本项目第 N 次）
   ```
   ACTION_MAP 的 rec(:1688) 已带 time，
   但 onUp 优先走 __l2ActionFor(:8460)，它构造的对象没有 time
   ⇒ am.time 恒 undefined ⇒ 判据退化成 `>= 0ms` ⇒ 一点就播
   判据：__l2ActionFor('TouchIdle1').time 必须能读到 0.1（修复前 hasTime=false）
   ```
```

### 抽成共用纯函数 + 只读出口
```
`_type1Judge(am2, heldMs, getParam)` —— 判定逻辑只有一份
  · 产品路径（fireTrigger 内）传 `_getParam`
  · 只读出口 `__l2Type1Judge(name, heldMs)` 自己传一个读同一 core 的最小读取器
⇒ 回归测出口 == 测产品判据（不会分叉）
```

### 踩到的三个作用域/时序坑
```
① 出口写在 `fireTrigger` **函数体内** ⇒ 只有第一次触发后才注册
   ⇒ 回归在页面刚加载时读到 `missing:true`
   ⇒ 修：把 `_type1Judge` + 出口一起搬到 `fireTrigger` 之前

② 搬出来后 `_getParam` 取不到（它定义在另一个 `try{}` 块内）
   ⇒ 修：判定函数接受读取器参数，两个调用方各自传

③ `Assert.finish()` 全通过时返回 **True**，`sys.exit(True)` 等价 `sys.exit(1)`
   ⇒ 7 条判据全 ✅ 但 exit=1（假红）
   ⇒ 修：`sys.exit(0 if main() is True else 1)`
```

### 回归判据（WF-16 第 20 步）
```
样本动态挑（不写死模型名，§298 教训）
T1 出口 __l2ActionFor(区).time 必须是 number
T2 阴性：参数注入到 num + 按住 30ms < time 100ms ⇒ ok=false, why='按住时长不足'
T3 阳性：参数注入到 num + 按住 400ms >= time 100ms ⇒ ok=true
T4 反向：参数推到 far=0（值域 0..10，num=10）+ 按住 400ms ⇒ ok=false, why='参数偏离超过容差'
         —— 防「只要按住就播」的退化实现
实测：7/7 通过，exit=0
```

### T4 的两条实测教训
```
① **不能只写一次**：页面 paramExec / 曲线 / pin 每帧覆盖
   单写 far 后立刻读回仍是 num ⇒ 必须持续 pin（setInterval 16ms）
② **far 必须落在参数值域内**：Paramtouch_idle1 值域 [0,10]，num=10 正好上限
   往大处推会被 clamp 回 10（永远在容差内）⇒ 往小处推（min=0）
```

### 探针层遗留缺陷（已记录，未修）
```
`__L2_SCREENOF` 与 `__l2LocalHitAll` 给出的**屏幕坐标点不中任何判定区**：
  · 试过 CDP `Input.dispatchMouseEvent`（mousePressed/Released）
  · 试过 DOM `PointerEvent` 派发（与 interact_verify.py 同一路径）
  · pill 恒为初始文案「点击角色部位可触发对应动作」
对照：`__L2_HIT` 在**模型空间**完全正常（TouchIdle1 有 609 个命中采样点）
⇒ 坐标换算环节有系统性偏移，属探针层缺陷，与 type=1 / state_sets 语义无关。
  影响：任何依赖「模拟点击某个判定区」的回归步骤都会假红。
  处置：本步骤改用只读出口；其余步骤若也遇到，按同样方式处理。
```

### 附带核实
```
`mView` 与 `l2wrap`/`canvas` 的 rect **不一致**：
  mView   [292, 45, 1049, 823]
  l2wrap  [292, 45, 1049, 779]     ← 高度差 44px
`localHit` 内部用 `wrap.getBoundingClientRect()`（=l2wrap），
而探针若用 mView 的 rect 换算 y 就会被拉伸 5.6% ⇒ 这是偏移的一个已知来源。
（但改用 l2wrap rect 后仍未点中，说明还有其它环节，未查完。）
```


---

## 九、G3 完成记录（2026-11-13）—— `type=3` 的 `action_list` 环推进

### 缺口界定（精确到行为差异）
```
type=6（24 行）：action_list 里 21/24 全空，且 24/24 都带 relation.map
⇒ 走 fireClickMany（relation.map 环式取值）是**正确的**，不是缺口

type=3（14 行 / 10 模型）：action_list 里 14/14 有非空 action，0 带 relation.map
⇒ 页面实现成「一次点击用 setTimeout 把整条 time 轴播完」
   真源是「每次按压播一格，索引跨点击保留、到头回 1」
⇒ **语义完全不同，是真缺口**
```

### 真源（live2ddrag.lua）
```lua
-- :1045-1065  DRAG_DOWN_ACTION
if slot3 <= Time.time - slot0.mouseInputDownTime and not l2dIsPlaying then
    → onEventNotice(ON_ACTION_DOWN)        -- 播 action_list[actionListIndex]
    mouseInputDownTime = Time.time          -- 重置计时
-- :445-467  triggerAction 对 action_list 的推进
slot5 = fillterAction(action_list[actionListIndex].action)
if slot5 and #slot5 > 0 then triggerAction() end
if actionListIndex == #action_list then actionListIndex = 1   -- 环
else actionListIndex = actionListIndex + 1 end
```

### 实现
```
· 新增 actionListIdx[draw]（0-based 环索引，与 type=6 的 clickChainIndex 同构）
· t===3 分支重写：只播**一格**，播完 +1，末格回 0
· action_list[i].time 作为按住门槛，复用 `_heldMsForFire`（与 type=1 同一判据源）
· 彻底删除 setTimeout/forEach 批量播放
· 只读出口 __l2ActionListState(draw) 返回 {idx,n,next,acts,times} 供回归读载荷
· __l2FireTrigger 增加可选 heldMs 参数（不传 = 沿用当前值，与既有调用点等价）
```

### 判据（WF-16 第 21、22 步）
```
21 动态：L1 出口可用 / L2 一次一格（播 acts[i0] 且 idx 前进）/ L3 环推进（n 次后回起点）
        / L3b 播出序列 == acts 循环 / L4 按住门槛由第 20 步覆盖（显式委派，不重复计数）
        实测 6/6 通过，exit=0
        证据：idx 0→1→0→1；pill 记录 touch_drag1 / touch_drag2；reserved 同
22 静态：S1 t===3 分支不得出现 setTimeout / S2 必须用 actionListIdx / S3 必须用 _heldMsForFire
        实测 4/4 通过
        阴性对照（用 git show 1bf7908 的旧版）：setTimeout=1 / actionListIdx=0 /
        _heldMsForFire=0 ⇒ 三条全红 ⇒ **判据有区分力**
```

### 本轮踩到的 4 个测量陷阱（都是我自己造的，不是产品缺陷）
```
① 没传 heldMs ⇒ _heldMsForFire=0 ⇒ 被 time 门槛拦住 ⇒ 一次都播不出来
② `!!r` 测 __l2FireTrigger 返回值 —— 它返回 **JSON 字符串**（恒真）⇒ 无区分力
   修：解析内层 JSON 取 `ok`
③ 样本 `ignore_action=1`，页面打开时 currentGroup='login'（登录动画）
   ⇒ 被真源同款门控（:235-238）**正确**拦住 ⇒ ok=false 且 say() 一次不调
   ⇒ 探针误判"type=3 没实现"
   修：触发前先 __l2play('idle')
④ 用 `currentGroup` 当播放记录 —— 它是**异步滞后量**，被下一次 play 覆盖会假红
   修：读 pill（产品 say() 输出）+ reservedGroup
```

### 顺带修掉的小瑕疵
```
pill 曾出现重复前缀「部位 TouchDrag17 → 部位 TouchDrag17 → touch_drag1」
原因：`fireTrigger` 进来的 name 已有前缀，type=3 的 say 里又拼了一次
⇒ 去掉重复拼接
```


---

## 十、G4 完成记录（2026-11-13）—— `reset_index_action` + 两个"不是缺口"的澄清

### G4 拆成三件事，只有一件是真缺口
| 字段 | 行数 | 结论 |
|---|---|---|
| `at.reset` | 2 | **不是缺口**：真源全文 **0 处读取**，是冗余字段 |
| `at.index` | 9 | **不是字段缺口**：属 type=15/16 下棋小游戏（`live2dextend.lua:150` 收集），**整个小游戏页面未实现** |
| `reset_index_action` | 7 | **真缺口**，本轮已修 |

### 真源（live2ddrag.lua:1373-1377）
```lua
slot0.lastActionIndex = slot0.actionListIndex
if slot1.isPlaying and slot0.actionTrigger.reset_index_action
   and slot1.actionName
   and table.contains(slot0.actionTrigger.reset_index_action, slot1.actionName) then
    slot0.actionListIndex = 1        -- ★ 指定动作正在播放 ⇒ 重置到第 1 格
end
```

### 关键细节：一个索引被拆成两个
真源里 `actionListIndex` 是**一个**索引，被三处共用：
```
:446   action_list[actionListIndex]          -- type=3 的 action_list 环
:855   slot10 = slot8[actionListIndex] or 0  -- ★ type=6 的 relation.map 档位
:1376  actionListIndex = 1                   -- reset
```
页面把它拆成 `actionListIdx`（type=3，G3 新加）与 `clickChainIndex`（type=6，既有）
⇒ `reset_index_action` 必须**两个都重置**。7 行里 3 行是 type=6，
只重置一个等于**一条都不生效**。

### 实现（复用 play() 里已验证的延迟出口模式）
```
① 在 actionListIdx 定义处注册 window.__l2ApplyResetIndexAction(actionName)
   （不能直接在 play() 里引用 —— TDZ，本项目踩过一次且被 typeof 守卫变成静默空转）
② play() 成功后紧跟 __l2ApplyStopDrag 之后调该出口
③ 只读出口 __l2IdxState() 同时暴露两个索引，供回归读载荷
```

### 判据（WF-16 第 23 步，4/4 exit=0）
```
R1 出口可用：__l2IdxState() 返回两个索引对象
R4 前置：先把 clickChainIndex 推到非 0（3）—— **0→0 看不出重置**
R2 正向：对 reset 列表里的 touch_idle44 调出口 ⇒ n==1，索引 3 → **0**
R3 反向：对不在列表的动作调出口 ⇒ n==0，索引 3 → **3**（前置重新推到非 0，保证独立性）
```

### 本轮踩到的 2 个自造陷阱
```
① 出口先读 `ACTION_MAP` 的 rec —— 但 rec 构造里**没有 `at` 字段**
   ⇒ `r.at.reset_index_action` 恒 undefined ⇒ n=0（假阴性，看着像"没实现"）
   修：改读 `KEY2ROWS_CACHE[sk.key]`（原始行表）
   （这是本项目第 N 次「字段只补一处、另一处没有」）
② R3 反向对照最初与 R2 共享前置（索引已被重置为 0）
   ⇒ 「0→0」既可能是"正确未重置"也可能是"根本没读到"，丧失独立性
   修：R3 前重新推 3 次，并断言 before 必须非 0
```

### 遗留（明确记录，不在本轮范围）
```
type=15/16（下棋小游戏）：9 + 2 行，1 个模型（suweiaitongmeng_3）
  真源在 `live2dextend.lua`（GetXiaQiDrags / CheckXiaQiFirst / CheckXiaQiFinish /
  GetXiaQiMatchsIndex …）+ `live2d.lua:359-390`
  页面**完全没有实现**（只在注释 :8280 提了一句「15/16 小游戏」）
  实现它需要：棋盘状态机、落子判定、胜负判定 —— 是一个独立功能，不是"字段接线"
```


---

## 十一、审核打回后的更正（2026-11-13）

本轮两个独立审核子代理各打回一处实质问题，均已修复。**保留原始错误结论以免下轮重犯。**

### 🔴 更正 1：G1 覆盖数虚高 —— 265 → 实际 **247**
```
文档与 commit 此前都写「265 条全部生效」，实测**只有 247 条可应用**，18 条落空：
  · param 为空：17 条   ← `_zoneStateFor` 的 `!e.param` 前置把它们挡掉
    分布：feiteliekaer_4 8 条、sailimiye_2 9 条
    ⚠️ sailimiye_2 的那 9 条 = **该模型全部 state_sets**，一条都用不上
  · state_type != 2：1 条（feiteliedadi_4 键 Touchdrag30，state_type=1）
⇒ 正确表述：「state_sets 键=区名共 265 条，其中 **247 条已生效**，
   18 条受上游 `param`/`state_type` 缺口限制（不是本项目能单方面修的）」
```

### 🔴 更正 2（严重）：G3 的 `type=3` 语义**做反了**
```
## 我原来写的（错）
「每次按压播一格，**索引跨点击保留**，到头回 1」
影响面：n>=2 的 10 行 / 6 模型

## 真源（live2ddrag.lua）
```lua
:16-18   uv0 = { Live2DPainting.DRAG_DOWN_ACTION }        -- 只含 type=3
:242-250 startDrag:
         if not _active then
             _active = true; mouseInputDownTime = Time.time; triggerActionTime = 0
             if table.contains(uv0, actionTrigger.type) then
                 actionListIndex = 1                       -- ★ 每次按下回第 1 格
             end
:1049    if slot3 <= Time.time - mouseInputDownTime and not l2dIsPlaying then
:1052        → 播当前格
:1064        mouseInputDownTime = Time.time                 -- 重置计时 ⇒ 按住可连播多格
:1066    elseif actionTrigger.last and actionListIndex ~= 1 then  -- last 特例：跳末格
:1074    else setAbleWithFlag(false)                         -- 松手不播
:1451/1484  Set/GetDragActionIndex 只对 type=6 ⇒ type=3 索引**不持久化**
```
⇒ 真行为：**每次按下回第 1 格** + **按住期间每 time 秒连播一格** + **松手不播**。
   玩家连点两次：游戏播 1、1；我原来的实现播 1、2 —— 正好相反。

## 为什么初版判据没发现
初版只测「连续触发时索引推进」，**没有测「第二次按下又从第 1 格起」**；
样本筛选 `all(isinstance(t,(int,float)))` 又把 `at.time` 优先的 4 行结构性排除。
```

### 🔴 更正 3：`at.time` 优先级（真源 :992-996）
```
顶层 `at.time` **优先**，`action_list[i].time` 只是兜底。
实测 4 行受影响：xiafei_4 的 TouchIdle5/10/15/20（`at.time=0.5`、元素 `time=null`）
⇒ 原实现只读元素 time ⇒ needMs=0 ⇒ 一点就播（真源要 500ms）。
```

### 修复后的实现结构
```
按下  onDown → _type3DownStart(nm)：actionListIdx[draw]=0 + 记起点（真源 :242-250）
按住  每帧   _type3HoldTick()：elapsed >= 当前格 need ⇒ 播一格 + 推进 + 重置计时
                              need = at.time 优先，cell.time 兜底（:990-996）
松手  onUp → _type3DownEnd()：清状态
      t===3 分支：普通松手**不播**（真源 :1074），只处理 `at.last` 特例（:1066）
```

### 判据（WF-16 第 21/22 步，重写后）
```
21 动态 5/5：L1 出口 / L2 门槛阴性(heldMs=0 不播) / L3 阳性(播第1格且idx→1)
             / **L4 ★ 第二次按下必须又从第 1 格起**（初版漏掉的那条）
             / L5 顶层 time 优先（needMs == at.time*1000，用 xiafei_4 样本）
22 静态 9/9：全部改成**语句形态断言**（初版 S2/S3 只数标识符，把写入换成注释仍 PASS）
             S1 松手分支无 setTimeout / S2 按起重置写入 / S3 门槛比较
             / S4 索引推进写入 / S5 顶层 time 优先（位置比较）
```

### 🟡 编号更正
```
原「G3」既指 `action_list(type=3)` 又指 `relation.xy(type=4)` ⇒ 下轮会误以为 type=4 已完成。
现约定：G3 = relation.xy(type=4)；本轮做的 type=3 记作 **G8**。
```

### 🟡 其他更正
```
· `ledger` 旧文写「type=3 → ✅ 已实现」被本轮推翻，见更正 2
· `docs/TROUBLESHOOTING.md` 里 `DRAG_DOWN_ACTION(8)` 应为 **(3)**
  （8 是 DRAG_DOWN_TOUCH，见 live2dpainting.lua:46/51）
· `__l2FireTrigger(name, heldMs)` 原先会**改写产品闭包变量** `_heldMsForFire` 且不恢复
  ⇒ 已改为调用前存原值、返回后恢复（诊断出口不留副作用）
```
