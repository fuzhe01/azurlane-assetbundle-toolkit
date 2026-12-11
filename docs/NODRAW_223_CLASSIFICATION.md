# 223 行逐类定性 + 56 行最终结论（2026-12-11）

> 用户要求：把普查报出的 223 行「无 draw 但 kind 不在已知被动清单」逐个查清楚。

## 一、223 行的三分类定性

`scripts/diag/classify_nodraw_rows.js`：

```
总数 223
  A. 有 at.type 91 行（kind: action 13 / type7 73 / circle 5；type: 2→5 / 7→82 / 10→4）
  B. 全空 11 行
  C. 无 type 121 行（kind: global 99 / none 20 / drag 2）
```

### C 组 121 行 = 全局参数驱动行（不是缺口）

`scripts/diag/verify_nodraw_param_is_param.js`：

```
param 出现在该模型 moc3 名字表里: 116 / 121
param 不在 moc3: 5
  aersasi_3  "Param153 "        ← 尾随空格，trim 后**存在**
  fengyun_4  touchX / touchY    ← 该模型没有这两个参数
  jinluhao_3 ParamLowerBodyY    ← 该模型没有
  sailimiye_2 Paramtouch_idle54 ← 该模型没有
```

**116 行是该模型真实存在的参数名** ⇒ 这些是「全局参数驱动」（视线/呼吸/物理每帧写），
没有 draw 是设计如此，**本来就不可点击**。

剩下 5 行：1 行是数据带空格（trim 后存在），4 行的参数该模型根本没有
⇒ **游戏里同样写不进去**，属数据与模型不匹配，非实现缺口。

### A 组 91 行 = 三类被动规则

```
type=7  82 行：其中 81 行带 state_sets ⇒ listener 状态设置行
               （由**别的区点击时广播 listener 通道 2** 消费，不需要自己可点）
type=10  4 行：mojiaduoer_3 的 DRAG_ANIMATION_PLAY
               ⇒ **每帧自动通道**（真源 :1137-1174 纯自动，无 checkClickAction / 无 _active）
               页面实现 index.html:17219-17250，注释明确写
               「fireTrigger 只有 1 个点击调用点 ⇒ 挂它上面等于没实现 ⇒ 正确位置=每帧」
               且已针对 mojiaduoer_3 实现 parameter_range 组内二次分诊
type=2   5 行：circle 行（at.circle=true, target=1），由 circle 通道处理
```

### B 组 11 行 = 配置骨架占位

无 type、无 action、无 param、无 state_sets，只有 `range/mode/smooth/revert_smooth/...`
这些默认骨架字段 ⇒ 无实际行为。

## 二、56 行最终结论（普查 v2 修正判据后）

`scripts/diag/classify_56_rows.js`：

```
A. draw 不在 HitAreas  30 行
B. 有 draw 但无入口    20 行
C. 无 draw 且非被动     6 行
```

### A 类 30 行 = 数据多余项（同前 24 行的性质）

```
buleisite_2 14 / gezi_2 3 / yilishabai_6 3 / dafeng_6 2 /
bunao_3 1 / gaoxiong_7 1 / guanghui_7 1 / mingji_2 1 /
nabulesi_2 1 / sailimiye_2 1 / shuixinghao_2 1 / tianlangxing_5 1
```

draw 名不在 moc3、也不在 HitAreas ⇒ `localHit` 取不到 ⇒ 不会成为 `am` ⇒ 不误播
⇒ 模型里本就没这个区 ⇒ **与原版游戏一致**。

### C 类 6 行 = circle 行（at.circle=true），circle 通道处理

```
sailimiye_2 ×2 / wuqi_3 / wuqi_3_hx / z13_2 / ougen_8(type7)
```
`at.circle=true, target=1` ⇒ 由 `at.circle` 分支处理（index.html:3051-3066 已实现）。

### B 类 20 行 = **发现真缺陷**（见下节）

## 三、发现真缺陷：拖动行被 `type7` 分支抢走

`scripts/diag/audit_drag_misclassified.js`：

```
=== 真源有 offset_x/y 且绑参数、但导出 kind != 'drag' 的行 ===
总数: 105
按 (kind, type) 分布:
  kind=action type=1 : 75 行
  kind=action type=2 : 14 行
  kind=type7  type=7 : 9 行
  kind=circle type=2 : 4 行
  kind=action type=3 : 2 行
  kind=action type=6 : 1 行
```

### 根因

`scripts/build_ship_l2d_map.py`：

```python
534:    # type 7 = DRAG_LISTENER_EVENT（无 action 的纯事件）
535:    if t == 7:
536:        return 'type7', extra        # ← 排在拖动判定之前
...
567:    if (row.get('offset_x') or row.get('offset_y')) and param and param != 'empty':
568:        extra['dragAxis'] = 'x' if row.get('offset_x') else 'y'
569:        return 'drag', extra         # ← 永远轮不到 type=7 的行
```

⇒ type=7 且有 offset 的行**进不了 `drag`** ⇒ 进不了 `DRAG_MAP` ⇒ **拖不动**。

实测样本：

```
bunao_3/TouchDrag26    type=7  offset_y=100   param=L2D_D
bunao_3/TouchDrag27    type=7  offset_x=75    param=L2D_T2
chaijun_6/TouchDrag31  type=7  offset_x=-100  param=touch_drag31
gaoxiong_7/TouchDrag16 type=7  offset_y=-250  param=Touch_drag30
gaoxiong_7/TouchDrag18 type=7  offset_y=-250  param=Touch_drag31
yuekechengii_3 ×2 / zhangwu_2 ×1 ...
```

### ⚠️ 但**不能贸然全改**（本轮未修，理由是证据不足）

`offset_x/y` 在真源里**不唯一表示"位移拖动"**：

```
live2ddrag.lua:28-31   offsetX = slot1.offset_x；==0 时置 nil
live2ddrag.lua:315     if slot0.offsetX or slot0.offsetY then slot3 = true
                       —— 这是 **partsData 分段吸附**的开关，不是拖动判定
live2ddrag.lua:262-267 offsetDragX/Y —— 才是拖动位移
```

而 105 行里 `type=1`（75 行）是「参数接近 num 时累计时间触发」、
`type=2`（14 行）是「点击播动作」——它们的 `offset` 用途需逐个查真源分支才能定。

⇒ **本轮只记录，不改。**需要先按 type 逐类核对 `offset` 在各自分支里的语义，
再决定哪些该改成 `drag`。

## 四、另一个发现：32 行跨皮肤混入（独立缺陷，未修）

`scripts/diag/audit_skin_crossmix.js`：

```
ankeleiqi_3 ← skin 199041 : 18 行
aersasi_2   ← skin 805031 : 5 行
jinluhao_2  ← skin 9600031 : 3 行
wuerlixi_3  ← skin 399052 : 2 行
...
混入总数: 32 / 总行数 3934
```

导出时把别的皮肤的行混进了当前皮肤。
（注：`beilaosenlin_2` 的 31 行**全部**来自 skin 806011 是**正确**的——
`beilaosenlin_2` 这个 key 对应的数字 id 就是 806011，不是混入。）

## 五、普查 v2 的最终数字

```
3934 行 / 56 行不可达
  A. draw-not-in-HitAreas    30（数据多余项）
  B. draw-ok-but-no-entry    20（← 其中 9 行是上节的真缺陷）
  C. no-draw-and-not-passive  6（circle 行，有通道）
```

阴性对照仍有效：`--negate-d20` 关掉 dt8Down 后 type=8 报 1 行不可达。

## 六、待办

```
① 105 行「有 offset 但 kind 非 drag」：需按 type 逐类核对 offset 语义后决定改哪些
② 32 行跨皮肤混入：导出器皮肤归属缺陷
③ B 类 20 行里剩余 11 行（非 type7 的）待定性
```

技能: 无新增（本轮核心教训：**检测方法要先自检阳性+阴性**，已属 DoD 6.6 延伸）
