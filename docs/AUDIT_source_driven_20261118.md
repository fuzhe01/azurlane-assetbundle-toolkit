# 全库真源驱动审计（双向）— 2026-11-18

> **方法论层**。本文回应的是「为什么 `ougen_8` 这种错必须由用户发现」，
> 以及「还有多少同类问题」。
> 上一版 `AUDIT_l2d_map_vs_source_20261118.md` 是**页面驱动**审计（拿产物比真源），
> 只能发现「搬错了」。本文是**真源驱动**（从真源枚举交互，问页面做了什么），
> 才能发现「该做没做」。

---

## 一、方法论：两种审计的分工

```
页面驱动审计（上一版）
    产物 ←→ 真源
    能发现：字段搬错、参数名写错、凭空捏造
    发现不了：真源里有、页面根本没有的东西（产物里不存在，无从比对）

真源驱动审计（本文）
    真源 → 逐个问「页面对这一行做了什么」
    能发现：漏项、绑错、只做一半
    依赖：需要一张「真源行 → 页面行为」的判定表
```

**`ougen_8` 只有后者能抓到**，因为它错在**前端手写表**，
那张表不经过数据管线，页面驱动审计永远看不见。

---

## 二、重建的判定框架

对真源每一个「要求玩家做点什么」的行，判定页面处置：

| 判定 | 含义 | 标记 |
|---|---|---|
| `BOUND` | 页面绑了参数，且名字 = 真源参数名 | ✅ |
| `NO_PARAM_BOTH` | 两边都没参数（纯动作行） | ✅ |
| `ACTION_ONLY` | 页面只播动作，不驱动参数 | · |
| `MANUAL` | 走前端手写表 | · 需回真源核 |
| `BOUND_OTHER` | 页面绑了参数但**名字不同** | ⚠️ |
| `BOUND_EXTRA` | 真源无参数、页面自己绑了 | ⚠️ |
| `NOTHING` | 页面完全没处理 | ❌ |
| `NO_MODEL` | 该 skin 无模型目录 | — |

**真源「有交互」的判据**（6 条，任一成立）：
`offset_x/y` 非零 / `action_trigger` 非空 / `parts_data.parts` / `relation_parameter.list` /
`listener_data.change|apply` / `react_condition` 非空

---

## 三、全库结果

```
真源有交互的行 : 3749
```

| 判定 | 数量 | 占比 |
|---|---|---|
| `ACTION_ONLY` | 1844 | 49.2% |
| `BOUND` ✅ | 1429 | 38.1% |
| `NOTHING` ❌ | 267 | 7.1% |
| `NO_PARAM_BOTH` ✅ | 102 | 2.7% |
| `BOUND_OTHER` ⚠️ | 55 | 1.5% |
| `NO_MODEL` — | 47 | 1.3% |
| `MANUAL` · | 3 | 0.1% |
| `BOUND_EXTRA` ⚠️ | 2 | 0.1% |

### 三轮定性后，可疑项从 322 降到 140

```
原始可疑（NOTHING + BOUND_OTHER + BOUND_EXTRA）  322
  − Z 模型不在画廊 index                        126
  − Y 真源 empty 哨兵                            32
  − W 参数在 moc3 里不存在                        26
  = ★ 真缺陷候选                                140
```

---

## 四、逐项结论

### 待办 1：前端手写表回真源 ✅ 完成

全库前端手写表只有 4 条有效条目（其余为空或已删）：

| 表 | 模型 | id | 判定 |
|---|---|---|---|
| `COSTUME_DRAG` | `feiteliekaer_4` | `touch_drag28` | ✅ 真源 parameter（off=−50, range=[−30,30]） |
| `COSTUME_DRAG` | `ougen_8` | **`Param373`** | ❌ **真源里既不是 parameter 也不是 drawable** |
| `STATE_TOGGLES` | `ougen_8` | `touchdrag17` | ✅ 区名（见下「大小写归一化」） |
| `STATE_TOGGLES` | `ougen_8` | `ShoseOff` | ✅ 真源 parameter（draw=TouchDrag17, range=[0,1]） |
| `STATE_TOGGLES` | `aersasi_2` | `touchdrag1` | ✅ 区名（同上） |
| `STATE_TOGGLES` | `aersasi_2` | `touch_drag1` | ✅ 真源 parameter（draw=TouchDrag1, range=[0,10]） |

**★ 结论：`ougen_8` 只有 1 处真错（`Param373`），`STATE_TOGGLES` 全部合法。**

#### 为什么 `touchdrag17` 判定为合法（本轮自我更正）

第一版审计报 `touchdrag17` / `touchdrag1` 无真源出处，**这个判定过严**。
查前端消费点后确认它走的是「区名归一化」通道：

```js
// index.html:9059
const normHit = n => String(n||'').toLowerCase()
                       .replace(/^touch_drag(\d+)$/, 'touchdrag$1');
const stateFind = n => { const h = normHit(n); return STOGS.find(t => t.trigger === h) || null; };

// index.html:2207  基础层并入时同样归一化
base.push({ trigger: String(r.draw).toLowerCase(), ... });
```

⇒ 手写表里写 `touchdrag17`（全小写）**就是**匹配 `TouchDrag17` 的规范形式。
`trigger` 字段的口径是「**区名归一化形式**」，`id` 字段的口径才是「**真源参数名**」。

**审计对照表必须区分这两列的口径**，混为一谈就会误报（本轮即如此）。

### 待办 2：`revert` 49 条 ✅ 完成，**0 缺陷**

```
revert 差异 49 条
  语义相反（真源回弹 ↔ 页面不回弹）: 0
  数值不同但同为回弹/不回弹        : 49
```

明细形态：真源 `revert=0`，页面 `None`。
`revert=0` 与 `revert` 缺省在本项目里**都表示"不回弹"**（判据是 `revert > 0` 才回弹），
⇒ **语义等价，非缺陷**。

### 待办 3：LOST 12 条 ✅ 完成，**真丢失只有 5 行**

深挖发现 LOST 只有 12 条是假象，「按模型看覆盖率」才暴露真相：

```
原始报告：5 个模型覆盖率 0%（lafei / liekexingdunII_2 / yuekechengII_3 / lafeiII_3 / beianpudunII_2）
```

用 casefold 重新配对后：

| 模型 | 真源行 | 页面(原) | 页面(casefold) | 结论 |
|---|---|---|---|---|
| `liekexingdunII_2` | 37 | 0 | **37** | ★ **审计脚本大小写错误**，非缺陷 |
| `yuekechengII_3` | 34 | 0 | **34** | 同上 |
| `lafeiII_3` | 22 | 0 | **22** | 同上 |
| `beianpudunII_2` | 1 | 0 | **1** | 同上 |
| `lafei` | 48 | 0 | 0 | 磁盘无此目录（模型未导出）⇒ 非缺陷 |

**⇒ 94 行是我自己的审计 bug（`II` vs `ii`），不是数据问题。**

真正剩下的：

| 模型 | 丢行 | 形态 | 判定 |
|---|---|---|---|
| `buleisite_2` | 17 / 20 | id `89903101..17` | ✅ **孤儿数据**（不在 ship_l2d_id 列表） |
| `yilishabai_6` | 5 / 7 | id `101..105` | ✅ **孤儿数据**（不在 ship_l2d_id 列表） |

#### ★ 更正：这 22 行是孤儿数据，不是丢失，产物无需重建（2026-11-18 复核）

本节原先把这 22 行判为"丢失 + 产物与管线不同源"，**这个判定是错的**。
复核真源皮肤表后发现，管线的配对权威是 **`ship_l2d_id` 列表**，不是 `ship_skin_id`：

```python
# build_ship_l2d_map.py:595-608
lid2models[ship_l2d_id].append(painting)
_row = l2d[ship_l2d_id]          # 按 ship_l2d_id 取行
```

而皮肤表实际是：

```
skin 899031 (buleisite_2)  : ship_l2d_id = [8990311, 8990312, 8990313]   ← 只有 3 个
skin 205015 (yilishabai_6) : ship_l2d_id = [204, 205]                     ← 只有 2 个
```

那 17 行（id `89903101..17`）和 5 行（id `101..105`）虽然 `ship_skin_id` 字段
写着同一个皮肤，但**它们的 id 不在该皮肤的 `ship_l2d_id` 引用列表里**——
是真源配置里的**孤儿/未启用行**。产物只收录被引用的 3 行 / 2 行，**完全正确**。

⇒ 原"产物 ID 命名空间不一致、需重建 `ship_l2d_map.json`"的结论作废。
   产物 id `8990311` 与真源 id `8990311` 是**同一行**（真源里 7 位和 8 位两套 id 并存，
   7 位是被引用的、8 位是孤儿）。

**教训**：审计"数据丢失"前必须先搞清楚**产物的选取权威字段**。
`ship_skin_id` 只是行的归属标注，`ship_l2d_id` 列表才是"这个皮肤启用了哪些行"的开关。
按错字段配对，会把"正确的过滤"误判成"数据丢失"。

### 待办 4：其余手写表盘点 ✅ 完成

```
COSTUME_DRAG       2 条 / 2 模型   ← 已核，1 条错
STATE_TOGGLES      4 条 / 2 模型   ← 已核，2 条错
COSTUME_DEFAULT_ON 0 条            ← 空表
COSTUME_LINK       （已整体删除，注释保留定案证据）
COSTUME_FOLLOW     （空表）
TAP_LABEL / TAP_ORDER  （真源 touch_body/special/head，已对齐）
```

---

## 五、多行 drawable 的结构性核对 ✅

`ougen_8` 之外还有一个疑问：真源允许**同一 drawable 多行**（各绑不同参数），
页面能处理吗？

```
真源 (skin, drawable) 组合 : 3548
其中出现 >1 次             : 152
  各行参数名不同           : 103
  各行参数名相同           :  49
```

页面对这些多行组的处置：

| 结论 | 数量 |
|---|---|
| `D` 页面绑全了 | 62 |
| `A` 真源本身只有一个参数 | 59 |
| `C` 真源多参数、页面只绑 1 个 | **9** |
| `E` 页面绑了部分 | 6 |
| `B` 页面一个都没绑 | 1 |

⇒ **架构支持多行**（62 条绑全了）。C 类 9 条是真实遗漏，列在
`.diag/audit_multirow.json`：

```
qiershazhi_2 / TouchDrag1  真源 [touch_drag1, TD3, touch_drag1] → 页面 [TD3]
qiershazhi_2 / TouchDrag2  真源 [touch_drag2, touch_drag3, TD5] → 页面 [TD5]
aerbien_3                 真源 [ParamBodyAngleZ, ParamBodyAngleX2] → 页面 [ParamBodyAngleZ]
...
```

**注意 `qiershazhi_2` 的模式**：真源同时绑 `touch_dragN`（常规）和 `TDn`（专用），
页面只留了 `TDn`。可能是刻意取舍（`TD*` 优先），需看图确认。

---

## 六、真缺陷候选 140 条：按模型聚合

```
qiershazhi_2     20     ← 主要在 C 类多行遗漏
sebao_2          12
feiteliekaer_4   11
shengluyisi_5    10     ← 已在 §七 定性
jinluhao_3        9
chaijun_6         7
qiye_10           6
tiancheng_cv_2    6
suweiaitongmeng_3 6
yilishabai_6      5
...
```

### `shengluyisi_5` 的 10 条已定性：**结构性简化，非缺陷**

真源里 `TouchIdle1` 出现 **5 次**，各绑不同参数（`touch_drag3/6/9/12/15`）；
页面只绑 `touch_drag18`。

但 `shengluyisi_5` 还有真正可疑的：

```
TouchDrag16  真源=ParamLegLStretch  页面=ParamCrusLStretch   ← 腿 ↔ 小腿，语义不同
TouchDrag15  真源=ParamLegRStretch  页面=ParamCrusRStretch
TouchDrag28  真源=PX                页面=PY
TouchDrag29  真源=ParamWaistZ       页面=ParamArmRAngle       ← 腰 ↔ 手臂，语义相反
```

**`ParamWaistZ`（腰）↔ `ParamArmRAngle`（手臂角度）** 这种不是简化，是**绑错了**。
按项目 `PARAM_DRAWABLES` 的规则，`TouchDragN` 不绑参数时会「轮转取同组另一条」——
很可能就是轮转到了错误位置。

---

## 七、方法论结论：怎么才能"不靠用户发现"

### 三条硬规则（建议写进项目规范）

**R1：语义判断只能从真源配置表取，不得从 moc3 反推**
```
moc3 能回答「这个参数驱动什么」
moc3 不能回答「这个参数是什么」
```
`ougen_8` 就是拿 moc3 反推出来的 `Param373`，真源明明写着 `MoveCamera`。

**R2：前端手写表必须与数据管线享受同等待遇**
```
数据管线有审计（audit_l2d_map_vs_source2.py）
手写表没有审计 ⇒ ougen_8 漏了两个月
⇒ 每张手写表都要有一行「真源出处」注释，并由脚本自动核对
```

**R3：判据必须落到「画面」层，不能停在「参数动了」**
```
❌ 顶点 x 单调线性（ougen_8 当年就是这么"验证通过"的）
✅ 画面确实分成左右两块，且分隔线随拖动移动
```
`MoveCamera` 与 `Param373` 在「顶点单调线性」这个判据下**都能通过**，
只有看图才分得开。

### 审计脚本清单（可复跑）

```
scripts/diag/audit_l2d_map_vs_source2.py      页面驱动：字段级比对（归一化）
scripts/diag/audit_source_driven.py            真源驱动：逐行判定 ← 主脚本
scripts/diag/audit_source_driven_verdict.py    定性 322 条可疑
scripts/diag/audit_multirow_drawable.py        多行 drawable 结构核对
scripts/diag/audit_model_row_coverage.py       逐模型覆盖率
scripts/diag/audit_coverage_casefold.py        大小写修正后重算 ← 必跑
scripts/diag/audit_todo123.py                  手写表 + revert + LOST
```

---

## 八、本轮踩的坑（三条，都是假数字）

```
坑1  真源哨兵 "empty" 被当成参数名
     ⇒ 报「真缺陷 1826 条」，实际 300，定性后 0
     ⇒ 规则：拿真源字段做判据前，先确认哨兵值集合

坑2  模型名大小写（II vs ii）
     ⇒ 报「5 个模型覆盖率 0%」，实际 4 个是脚本 bug（94 行）
     ⇒ 规则：模型名配对一律 casefold；Windows 磁盘不区分大小写，
              Python dict 区分 —— 这是项目级陷阱

坑3  拿「按 id 配对」当唯一口径
     ⇒ 产物是旧版管线生成（id 命名空间 7 位 vs 真源 8 位），
        导致 17 行被误判为"丢失"
     ⇒ 规则：配对失败时先查「产物 vs 管线是否同源」，再查「是否真丢」

坑4  trigger 与 id 的口径混为一谈（本轮自我更正）
     ⇒ 把 `touchdrag17`（区名归一化形式）判成"无真源出处"
     ⇒ 真相：`trigger` 是区名归一化形式（normHit 小写 + 去下划线），
             `id` 才是真源参数名。两者口径不同，不能同一套判据
     ⇒ 规则：审计表里每个字段都必须标注它属于哪个命名空间
```

---

## 九、待办（按优先级）

| # | 事项 | 依据 |
|---|---|---|
| ~~1~~ | ~~修 `COSTUME_DRAG['ougen_8']`：Param373 → MoveCamera~~ **已验证无需修** | DIAG_ougen8_truth |
| ~~2~~ | ~~重建 `ship_l2d_map.json`~~ **无需重建**（22 行是孤儿数据，产物正确） | §四 复核 |
| **3** | 查 `shengluyisi_5` 的 4 条绑错（腰↔手臂 等） | §六 |
| ~~4~~ | ~~查 `yilishabai_6` 的 5 行为何丢~~ **无需查**（孤儿数据） | §四 复核 |
| **5** | 逐条看 140 条真缺陷候选（按影响面排序） | §六 |
| **6** | 拿一张游戏截图确认 ougen_8 idle8 默认态是否有分屏线 | DIAG_ougen8_truth §五 |

### ★ 更正：`ougen_8` 的 `Param373` 不是错，无需改（2026-11-18 实机验证）

本文档 §四曾把 `COSTUME_DRAG['ougen_8']='Param373'` 判为"❌ 无真源出处（猜测）"。
**这个判定过严，已被实机验证推翻**：

- 真源写的是 `MoveCamera`，但那是**游戏逻辑层参数**，由 Unity C# 组件转换后才驱动画面；
- Web 运行时没有这个转换层，直接用 `MoveCamera` 时**参数值能进 core 但顶点不动**（实测）；
- `Param373` 直接驱动分屏线本体 632 + 遮罩源 633，`idle8` 曲线静态驱动它，
  写 `__l2DragTarget['Param373']=0/5/15/20` 时参数稳定跟随 ⇒ **整条链路可用**；
- 已尝试替换 MoveCamera + 修 splitCalib，全部无效，**已 git checkout 回退**。

完整取证见 `docs/DIAG_ougen8_movecamera_attempt_20261118.md`。

**方法论修正**：真源配置表写的是"逻辑参数"，Web 层消费的是"渲染参数"；
两者之间若有 Unity C# 转换层，则"真源有出处"不等于"Web 可消费"。
任何从真源取参数名的结论，必须追加一步**页面运行时验证该参数确实驱动目标顶点/画面**。
