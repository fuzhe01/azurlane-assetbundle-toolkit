<!-- PROJECT_STATUS §2.23~§2.25 原文（注意：文件里是倒序）| 原第 105-235 行 | 外迁于 2026-12-11 -->
<!-- 外迁原因：PROJECT_STATUS 超 460 行预算（480），按 WF-39 合并三节为一张表 -->
<!-- 原文 md5: 3a27be13f5f0630bf95dd5eed0838d5f -->

## 2.25 修 41 行 param 被清空 + d30 取值优先级（2026-12-11）✅

### 真源核实（纠正上一轮归因）

```lua
live2ddrag.lua:688-712 updateDrag:
693:     slot1 = nil                    ← 全程无赋值
706:     if slot1 then                   ← 恒假
```

⇒ **`updateDrag` 从不读 `parameter`**。
所以「parameter 是该行能拖的前提」在真源里不成立；
需要 `param` 的是**页面的 DRAG_MAP 门禁**
（`dragDown.base = core.getParameterValueById(_pick.param)`，index.html:18876）。

⇒ 41 行是**页面侧设计**的缺口，不是 `_override` 的判断错误。
但「同名不代表互斥」仍成立：40/41 行的 `parameter` 既在动作组、又在模型参数表里。

### 修法

```
classify()：parameter 命中动作组名时，若它也在 moc3_param_ranges/<model>.json 里
           ⇒ extra['param']=pname0（保留）+ extra['param_also_action']=True
build()  ：清空条件改为 `param_was_action and not param_also_action`
           ⇒ 只有「纯动作名」才清空
```

### 结果

```
dragForAll 取到：61 → 101 / 105
ACTION_MAP  2969 → 2969  ✅ 不变
DRAG_MAP     254 →  355  ✅ +101
STATE_TOGGLES 368 → 368  ✅ 不变
剩 1 行 jinluhao_3/TouchDrag2（参数不在模型表里 ⇒ 只当动作名正确）
剩 3 行 draw 不在 HitAreas（数据问题）
```

### 由此引出的真实回归（已修）

加 `param` 后 `guanghui_7` 从 `p33 f0` 变 `p31 f2`（稳定 3/3），
失败项 `d30真调用后__l` / `d30命中时__l2`。

```
机制：_idleApplyFor 原为「param 有值就读 core 当前值」，param 无值才回退 state_sets。
     加 param 后走进 core 分支，而 core 是**正在渲染的值**（多半 0），
     state_sets 记的目标值是 -1 ⇒ v 从 -1 变 0 ⇒ expIdle 从 8 变 0 ⇒ 判据失配。
真源：live2ddrag.lua:175-201 判定用 parameterTargetValue（**目标值**），不是 core 渲染值。
修法：取值顺序改为 **state_sets 优先 → core 次选**。
修后 guanghui_7 恢复 p33 f0（2/2）。
```

### 页面回归

```
wuzang_3 / qiye_10 / suweiaitongmeng_3 / guanghui_7(×2) → 全部 p33 f0
```

### 顺带修

`gallery_src/index.html:12216` 的过期行号注释（原写「`:1678`」，
现 `:3349` 且条件已含 `dragable`）。

## 2.24 改用 dragable 字段（修正 §2.23 的过度修改）2026-12-11 ✅

### 审核抓到的三点（全部成立）

```
① 提交信息「ACTION_MAP 不看 kind」是假的 —— index.html:2983 就是
   if(r.kind!=='action') continue;
   kind 被**四个**消费方同时当唯一门禁：
     :2964/:2983 ACTION_MAP · :3337 DRAG_MAP · :3588 STATE_TOGGLES · :6397
   直接改 kind ⇒ ACTION_MAP 2969→2877（-92），41 模型受影响
② circle→drag 4 行使 STATE_TOGGLES 丢 4 条（jianye_4/wuerlixi_3 基础层归零）
   「at 字段保留 ⇒ 切档仍工作」不成立：at.circle 全库只 1 处真引用且被 kind 门挡死
③ 真源 :437/:478 circle 是「点击切换（target→startValue）」，不是拖动
```

### 修法：加独立字段，不动 kind

```
导出器  _has_off and not _has_oc and param → extra['dragable']=True（不 return 'drag'）
页面    :3337  (r.kind==='drag' || r.dragable===true) && draw && param
```

### 结果

```
ACTION_MAP    2969 → 2969  ✅ 不变
DRAG_MAP       254 →  315  ✅ +61
STATE_TOGGLES  368 →  368  ✅ 不变
dragable=true 361 行（drag 256 / action 92 / type7 9 / circle 4）
circle 4 行 kind 保持 circle 且 dragable=true ⇒ 切档与拖动并存
```

### 独立验证（不看 kind）

```
① 真源 offset 非零：105/105 ✅
② 105 行 kind!=='drag'，只能靠 dragable 进表 ⇒ 字段确已写入 ✅
③ 复刻 dragForAll 真取表：61/105 取到
   剩 41 行 param 为空（_override 把 parameter 与动作组同名时清空了 param）—— 既有缺陷
   另 3 行 draw 不在 HitAreas（数据问题）
```

### 页面回归

```
wuzang_3 / qiye_10（连续 4 次含 a1r1）/ guanghui_7 → 全部 p33 f0
```

详见 `docs/DRAGABLE_FIELD_FIX.md`

### 新遗留：`_override` 清空 param 的过度判断（41 行）

```
baerdimo_6/TouchDrag1  parameter="touch_drag1"  action_trigger.action="touch_drag1"（同名）
导出器的 _override 判定"它其实是动作名" ⇒ 设 action、清空 param
⇒ DRAG_MAP 的 `&& r.param` 挡住 ⇒ 这 41 行拖不动
真源 updateDrag 需要 parameter 作驱动目标，与"能不能播动作"是两件事
```

## 2.23 105 行拖动被标错类：**初版修法过度，已被 §2.24 取代**（2026-12-11）

真源确认（`live2ddrag.lua:688-704`）：`offset_x/y` 非零 ⇔ 能拖（offset 是分母），
`startDrag` 只看 `ignoreAction+l2dIsPlaying`，与 `type` 无关 —— 这一结论**成立并保留**。

但初版把 105 行的 `kind` 从 `action/type7/circle` 直接改成 `drag`：
`kind` 被页面**四个消费方**当唯一门禁（`ACTION_MAP` / `DRAG_MAP` / `STATE_TOGGLES` / `:6397`），
一改就塌三个 ⇒ ACTION_MAP -92 条、circle 4 行丢切档。**已回滚，改用 §2.24 的 `dragable` 字段。**

