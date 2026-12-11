# D20 二次修复：触发路径不可达 + 判据零区分力（2026-12-11，audit-d20）

> 承接 [D20_charge_valuechain_first.md](D20_charge_valuechain_first.md)。
> 前一轮"实现已正确、只补判据"的结论**被审核推翻**。本文记录两个 high 级缺陷与修法。

## 一、审核推翻的两个结论

### ① 「页面实现已正确」——只对注入路径成立，真实用户不可达

真源 `live2ddrag.lua:235-253 startDrag`：

```lua
if not slot0._active then
    slot0._active = true
    ...
```

**不分 kind**：任何 Live2dDrag 对象按下即 `_active=true`。

而页面 `dragDown` 只由 `DRAG_MAP` 构造，收录条件是 `kind==='drag' && draw && param`（`index.html:3317`）。

实测 `wuzang_3/TouchDrag2` 的 4 行：

```
kind=action   type=8    param=None   action='touch_drag1'   ← 全库唯一 type=8 行
kind=global   type=None param=None
kind=global   type=None param=None
kind=action   type=3    param='empty2'

wuzang_3 能被 DRAG_MAP 收录的行：TouchDrag5/6/13/14/17
⇒ TouchDrag2 一行都进不去
```

⇒ 真实鼠标按上去 `dragDown=null` ⇒ 充能循环的 `not-active` 恒成立 ⇒ **功能一次都不会执行**。
只有 `__l2DragInject`（验收专用）能触发。

页面自己在 `:17955` 就写着「实测 `wuzang_3` 的 5 个 `kind=drag` 区全部取不到点」。

**修法**：照 `relDown` 的既有先例单独建按下通道。

```
relation 联动区（:18686-18708）早就因为同一个原因（kind='action' 进不了 dragForAll）
单独建了 relDown。这里照同样模式建 dt8Down：
  · onDown 里收集「本区名匹配 且 行带 at.type===8」的行（含 ignore_action 门）
  · 充能循环的 _active 判据从「只认 dragDown」放宽到「dragDown 或 dt8Down」
  · 松手时一并清 dt8Down
```

### ② 「判据读载荷」——但删掉整段实现仍 p27 全绿

审核做了消融：把 `:17349` 起的 type=8 循环整段替换为 `continue`，判据**全绿**。

根因三条：

```
· d20② 读 `__l2Rows()` 的行数据 at.delta —— 自检自己把静态取值链又算了一遍，
        与被测的页面循环零耦合
· d20③ 未 hit 时只要求 `typeof dl.why === 'string'`，而 dl.why 平时就是 ''（空串）
        ⇒ 恒真；`!dl` 时也恒真
· 阴性分支有一条字面量 `ok(..., true, ...)`
```

**修法（本轮的关键工程）**：把每帧逻辑抽成**可重入函数** `_g5cRun`，
ticker 与测试出口调**同一份代码**：

```js
const _g5cRun = ()=>{ ...原内联体... };
try{ _g5cRun(); }catch(e){}                     // 每帧一次
window.__l2Dt8Step=(n)=>{                       // 测试出口：同步推进 n 次
  for(let i=0;i<cnt;i++){ try{ _g5cRun(); }catch(e){} }
  return window.__l2G5cDbg();
};
window.__l2Dt8Press=(draw)=>{ /* 只置 dt8Down，不自己算充能 */ };
```

判据改为：**注入按下 → `__l2Dt8Step(30)` 同步推进 → 读 `dlN` 必须增长**。
`dlN` 只在 `paramExec.put` 之后自增 ⇒ 删掉循环必为 0。

## 二、区分力实证（本轮决定性证据）

```
修复态   → [SELFTEST] p27 f0
消融态   → [SELFTEST] p26 f1  <d20注入按下后dl>   ← ✅ 红的正是这条
恢复后   → [SELFTEST] p27 f0
```

## 三、顺带修的 medium 级问题

真源累加基准是 `parameterTargetValue`（**持久字段**，`live2ddrag.lua:573-577`），
而页面从 `core.getParameterValueByIndex` 读 ⇒ 不同源。

`index.html:5846-5856` 已记录过同款坑：读 core 当基准会被 Cubism 钳到 moc3 上界 ⇒ **累加饱和**。
本模型（moc3 range 与 config range 都是 `[0,1]`）未发散，但换一条更窄的就会重演。

**修**：优先取持久层 `__l2DragTarget[_pn]`（= 本页的 `parameterTargetValue`），没有才回退 core；
并在 put 之后同步写回持久层。

## 四、遗留（未修，记录）

```
· `_dt > 0.25` 截断 vs Unity `maximumDeltaTime = 1/3`（framework/tolua/unityengine/time.lua:67）
  ⇒ 切后台后游戏按 0.333 补、页面按 0.25 补，尾行为差 25%。正常帧零影响。
· selftest_static_audit.js 的 EXPECT.palette=4 低估（两个分支都发 5 条）
  ⇒ 下界 26 是"永不可达的幻影"；且"与各族一次执行数之和相等"未实现。
```

## 五、本轮教训

```
1. 「实现已正确」必须限定**触发路径**。D20 数据完美、公式正确，
   但真实用户按不到 —— 四步取值链全绿也照样漏。
   ⇒ 6.6 该补第 ⑤ 步：打印「触发入口的选择条件 + 本行能否通过该条件」。

2. 判据必须能**主动驱动**被测逻辑。
   自检在静止态跑，所有「需要用户操作」的功能都测不到。
   ⇒ 把每帧/事件逻辑抽成命名函数，让测试出口调同一份代码（不是复刻一遍）。

3. 消融验证的对象要选对：删**实现**（不是删出口）。
   删出口当然会红，但那证明不了实现对不对。
```

技能: 无新增（第 1、2 条建议补进 6.6，待下一轮统一改规则时一并落）
