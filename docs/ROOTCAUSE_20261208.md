# 全局根因报告：feiteliekaer_4 三个交互 bug（2026-12-08）

## 用户报告（游戏正确，画廊错误）

1. **TV 换台**：idle1 点 TouchDrag23 右切，游戏画面 `1-2-3-1-2-3` 循环，画廊 `1-2-3-1-1-1`
2. **符纸**：idle21 的 touch_drag6/7/8 各贴一张；6+7 点快时第二张在点击 7 时立即出现；8 贴第三张，但动作结束后第三张被自动去掉（应保留）
3. **判定区**：idle21 的 touch_idle23 有时无效，其它判定区也不对

## 用户的明确要求

> 不该就这么单独一个个修，说不定还有其它问题。你先尽可能从各个层面列出这些 bug 出现的原因，我们逐个从全局解决。

---

## 层面 1：真源数据（ship_l2d.lua）——✅ 完整，无缺失

来源：`.diag/ref_siren/SIREN-main/.tmp/lua/CN/sharecfg/ship_l2d.lua`，skin 403143，99 行。

### 判定区语义分三类

| 类型 | 代表 | parameter | action_trigger | 语义 |
|---|---|---|---|---|
| **A 播动作型** | TouchDrag6/7/8、TouchIdleN | `empty` | `{action="touch_drag6", type=2}`，6/7 `ignore_action=1`、8 `focus=1,down=1,ignore_action=0` | 点击播一个动作 |
| **B 状态开关型** | TouchDrag16/23/24/25 | `touch_drag23` 等 | `{circle=true,target=1,type=2}` | 点击 0↔1 切换，不播动作 |
| **C 全局累加状态量** | 40314396/7/8/9 | `touch_drag27/26/29/30` | `{type=7}`（空handler）+ `listener_data.change` | 由 B 类点击广播驱动，跨动作持久 |

### TV 换台的真源设计

```
TouchDrag23 (B类): parameter=touch_drag23, circle,target=1
TouchDrag24 (B类): parameter=touch_drag24, circle,target=1
touch_drag27 (C类): listener = {TouchDrag23:+1, TouchDrag24:-1}, range[-999,999], revert=-1
touch_drag26 (C类): listener = {TouchDrag23:+1, TouchDrag24:+1, TouchIdle2/5/8/12:0}, range[0,5]
```

**关键**：真源里**没有** `%3` 选画面代码（已全库 grep）。画面周期 3 是 **moc3 关键帧数据**的属性（2026-12-06 已目视定案：`d27=0..11` → 3 档循环）。

⇒ 游戏行为 `1-2-3-1-2-3` 的实现 = 让 d27 逻辑值**单调增长** 0→1→2→3→4→5，moc3 自己按周期 3 映射到画面。

### 符纸的真源设计

```
touch_drag6.motion3: Param163 0→1（第一张）
touch_drag7.motion3: Param162 0→1，且 Param163 全程=1（第二张，含第一张）
touch_drag8.motion3: Param164 0→1，且 Param162=1 Param163=1（第三张，含前两张）
```
⇒ "6+7 点快时第二张立即出现"**是数据设计**（touch_drag7 明确写 Param163=1），不是 bug。

### TouchIdle23 的真源设计

```
40314364 TouchIdle23: action_trigger = {target=0, action="idle", type=2}
                       action_trigger_active = {idle_focus=1, idle=23, ignore=12项}
```
⇒ 它播的动作名是 **`idle`**（目标 idle23），不是 `touch_idle23`；且带 **active 条件**（idle_focus + 12 项 ignore）。"有时无效"是条件门控的设计行为。

---

## 层面 2：motion3 产物（Output/Live2D/.../motion/）——✅ 动作曲线完整

- `idle1.motion3.json`：461 曲线，`touch_drag27` 无曲线、`touch_drag26` 常量 0；电视画面由 Param68/28/200 + DIANHU4/5/10/11 + JLF13/14/15 的**时间轴组合**驱动
- 符纸三张的状态曲线 `Param163/162/164` **完整存在**
- `touch_drag23/24/26/27`、`touch_idle23` 没有独立 motion 文件是**正确现象**（它们是状态量/条件型切换，不是动作）

⇒ 动作曲线层不是 bug 来源。

---

## 层面 3：interaction 产物（feiteliekaer_4.interaction.json）——❌ 交互语义全丢

实测顶层只有 `clips`，每 clip 只有 `duration/events/state/carry`，**所有 events=[]**。

丢失的真源字段：
```
areas（判定区）、listener_data（累加规则）、action_trigger（播动作/状态开关）
action_trigger_active（idle_focus/ignore 条件）、parameter、range、drag_direct、revert
```

⇒ 画廊侧**拿不到** `TouchDrag23→touch_drag27+1` 的累加规则，也拿不到 `TouchIdle23` 的 active 条件。

---

## 层面 4：motion_chain 产物（motion_chain.json）——❌ 状态属主配置错误

实测 `models["feiteliekaer_4"]`：

| 配置 | 现状 | 应为 |
|---|---|---|
| `state_params` | 有 touch_drag26/27/29...，但**没有** touch_drag23/24、Param163/162/164 | 状态源区 + 符纸状态都应注册 |
| `switch_params` | 有 Param163/162，**没有 Param164**；符纸被当"切换参数" | 符纸是持久状态，不是切换参数 |
| `chain` | `touch_drag6/7/8` 全部 → `idle18`；`touch_idle21` → `idle18` | 回落不应清掉符纸状态 |
| `state_set_by_group` / `state_sets` | 只有 touch_idle41/touch_idle1，**无 idle21/TouchIdle23** | 需含 idle21 状态集 |

⇒ 动作结束后回落 idle18，idle18 把 Param163/162/164 写成常量 0 → 第三张符纸被清掉。

---

## 层面 5：运行时（gallery_src/index.html）——⚠️ 部分修复已落盘，但状态属主仍分裂

SIREN 的正确设计（单一属主）：
```
DragMachine.parameterTargetValue（谁写谁负责）
InteractionRuntime.node（动作终态落账）
preserveIdx ∪ drivenIdxOf(clip)（双重豁免）
```

画廊历史缺陷（页面注释已自述）：
```
20 处各自 setParameterValueById
_writeDefaults 与 stateParams 两套互不相通的豁免
state_sets 键按动作名查却存区名 —— 每修一处撞另一处
```

已落盘的修复（核实过在盘上）：
- `carry` 豁免 10→281 项（WF-113，本轮真正写回 264 模型）
- listener 读持久值 `__l2DragTarget`（L5009）
- 直写 `_parameterValues` 绕过 moc3 钳位（L13442）
- 轮转索引消费后推进

**但**：这些修复分散在页面各处，没有统一状态属主，叠加产物层语义缺失 → 仍出问题。

---

## 层面 6：SIREN 参照——⚠️ 不能盲从

审核发现：用户亲自纠正过"SIREN 不是判据来源"——`d27=1` 时点左，SIREN 无反应、游戏有反应（SIREN 少了"1 时向左回绕"）。

SIREN 源码确认：
- 没有 `%3` 选画面代码（画面靠 moc3）
- 判定区点击必发 DRAG_CLICK 通知（无 action 也发）
- listener kind1 读持久 `parameterTargetValue`
- 参数写值不钳、轮转索引消费后推进（这四条画廊已照抄）

⇒ 电视换台这一条**必须以游戏实测为准**，SIREN 只作参考。

---

## 层面 5 补：运行时实测（audit_tv_runtime_state.py，2026-12-08）

```
初始: d26=0 d27=0 p163=0 p162=0 p164=0 group=idle

d27 右切 6 次（__l2ListenerApply(2,{draw:TouchDrag23})）：
  第1次: core=1 target=1 d26=1
  第2次: core=2 target=2 d26=2
  第3次: core=3 target=3 d26=3
  第4次: core=3 target=4 d26=4    ← core 被 moc3 钳在 3，target 继续涨
  第5次: core=3 target=5 d26=5
  第6次: core=3 target=6 d26=5

符纸（idle21 起，点 TouchDrag6/7/8）：
  点 6/7/8 后 p163=0 p162=0 p164=0 group=idle21  ← 全没贴上（listener 通道）
  等 12 秒后仍全 0

TouchIdle23：点击前后 group 都是 idle21 → 无效
```

**关键结论**：
- TV 换台：逻辑值 target 正确单调（1→6），但 **core 被 Cubism moc3 钳在 3**；
  画面只读 core ⇒ `1-2-3-1-1-1`。页面虽有"直写 _parameterValues 绕过钳位"
  的代码（L13442），但 **listener 累加路径没走它**，仍写 setter 被钳。
- 符纸：通过 listener 通道点击完全不触发动作（p163/162/164 恒 0）⇒
  TouchDrag6/7/8 是 A 类"播动作型"，必须走 `play(touch_drag6/7/8)`，
  不是 listener 通道。这是"区名 vs 动作名"路径分裂的直接证据。
- TouchIdle23：真实点击无效，与真源 active 条件丢失一致。

**运行时审核员 audit-tv-runtime 独立复核（三审核到齐，2026-12-08）**：

纠正/补充我的实测：
- 豁免集实测 **271 项**（我报 281，差异来自测试时机；关键结论一致）
- **7 个目标参数全部不在豁免集**：touch_drag6/7/8（drag_direct=0 被排除）、
  touch_drag23/24（circle 状态开关）、touch_drag27（`ship_l2d.json` 里 param=null，
  三个来源全漏）、touch_idle23（条件型切换）
- 符纸复位硬证据：设 Param163/162/164=1 → 播 idle21 → **t+3s 全清零** → 保持 0
- d27 点 6 次：target 涨到 8，core 恒钳在 3；**不在豁免集 + moc3 钳位 = 双原因**
- touch_idle23 连点 3 次全 `noAm`，冷却表始终空 ⇒ **不是冷却挡的，是压根没动作可播**

三审核一致结论：
```
三个 bug 共性是「状态量的属主+生命周期在运行时层没有统一，
                且交互语义在产物层就丢了」。
真源分三类（动作型/状态开关型/全局累加状态量），
由单一 parameterTargetValue + preserveIdx 豁免统一管；
画廊拆成四套互不相通的机制（_writeDefaults 豁免 / stateParams-carry /
__l2DragTarget / actionStatePinsByModel）。
⇒ 该持久的没进豁免集（bug1/2）、该按条件播动作的退化成空点击（bug3）
```

**~~待运行时审核员独立复核后补充。~~ 已完成**：上方「运行时审核员 audit-tv-runtime 独立复核（三审核到齐，2026-12-08）」即本占位句的补记（2026-12-12 接管标注）。

---

## 全局根因（一句话）

**真源数据完整，但导出链把"交互语义"和"状态属主"丢掉了：**

```
真源 ship_l2d.lua     ✅ 完整（listener / circle / active / Param163/162/164）
    ↓ 导出
interaction.json      ❌ 交互语义全丢（events 全空，无 listener/area/active）
motion_chain.json     ❌ 状态属主错（符纸未注册持久状态、回落 idle18 清零、TouchIdle23 无配置）
    ↓ 运行时
gallery index.html    ⚠️ 多处补丁分散、两套豁免不通、无单一属主
```

三个 bug 是**同一个结构性根因的三种表现**：
- bug1（TV）：C 类累加状态量没被持久属主维护 → 被钳/被清零
- bug2（符纸）：A 类播动作后的终态没进 preserve/持久化 → 回落 idle 清掉
- bug3（判定区）：B/A 类的 active 条件与 action 语义在导出层丢失 → 门控失效

## 建议的全局修法（不是逐条打补丁）

1. **补 interaction 导出的交互语义**：把 `ship_l2d.lua` 的 listener_data / action_trigger / action_trigger_active / circle / target / ignore_action / drag_direct 导出进 `interaction.json` 的 areas/events
2. **统一状态属主**：在页面建一个统一的"参数属主表"（谁写谁负责），替代分散的 `_writeDefaults`/`stateParams`/`__l2DragTarget` 三套
3. **修 motion_chain 状态属主配置**：符纸 Param163/162/164 注册为持久状态，回落 idle 不清；touch_drag6/7/8 chain 不落 idle18
4. **以游戏实测为准验证 TV 换台**：d27 逻辑值能单调到 4/5，画面按 moc3 周期 3 自动循环

**待运行时审核员回报后补充层面 5 的实测数据。**
