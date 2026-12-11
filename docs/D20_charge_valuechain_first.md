# D20 type=8 充能：按 DoD 6.6 先跑取值链（2026-12-11）

> 真源：`D:\AzurLaneLuaScripts\CN\view\ship\live2ddrag.lua:1113-1118`
> 本文是 **DoD 6.6 立规后的第一个实操案例**。

## 一、真源

```lua
1113: elseif slot1 == Live2DPainting.DRAG_DOWN_TOUCH then
1114:     slot0:setAbleWithFlag(slot0._active)
1115:
1116:     if slot0._active then
1117:         slot0:setTargetValue(slot0:fixParameterTargetValue(
1118:             slot0.parameterTargetValue + Time.deltaTime / slot0.actionTrigger.delta,
1119:             slot0.range, slot0.rangeAbs, slot0.dragDirect))
```

一句话：**按住期间每帧把目标值加上 `deltaTime / delta`**，再夹到 range 内。

## 二、先把取值链跑通（DoD 6.6）

`scripts/diag/d20_valuechain_check.js` 输出：

```
① 产物 ship_l2d_map.json 里 type=8 行数: 1
   真源 ship_l2d.json 里 type=8 行数: 1

② 字段存在性（wuzang_3 / TouchDrag2）:
   at.delta:      hasOwn=true   value=5
   at.num:        hasOwn=false  value=undefined
   at.parameter:  hasOwn=false  value=undefined
   at.type:       hasOwn=true   value=8
   row.range:     hasOwn=true   value=[0,1]
   row.range_abs: hasOwn=true   value=1
   row.drag_direct: hasOwn=true value=0
   row.start_value: hasOwn=true value=0
   row.param:     hasOwn=false  value=undefined      ← 注意

③ delta 可用的行: 1 / 1

④ 代入公式（60fps ⇒ dt≈0.01667）:
   wuzang_3/TouchDrag2  每帧 +0.00333  range=[0,1]  约 300 帧（5.00s）到顶
```

**这一步直接给出了三条后续要用的结论**：

```
· type=8 全库只有 1 行（wuzang_3 / TouchDrag2）⇒ 判据必须能处理"只有一行"的情况
· at.delta = 5 存在且 > 0 ⇒ 可用，不需要回退
· row.param 键**不存在** —— 与 D30 那次踩的是同一个坑，
  页面必须走 param_was_action → action 名 的回退
```

## 三、页面实现（已存在，本轮只核对不修改）

`index.html:17341-17369`：

```js
const _d=(_r.at&&_r.at.delta)||_r.delta;
if(!(typeof _d==='number' && _d>0)) continue;
const _pn=_r.param||(_r.param_was_action&&_r.action)||null;   // ← 正是 param 缺失的回退
if(!_pn||_pn==='empty') continue;
if(!(dragging && dragDown)){ _g5cDbg.dl.why='not-active'; continue; }   // _active
const _next=_relFix(_cur+_dt/_d, _r);                         // 真源 fixParameterTargetValue
paramExec.put(_pn, _next, P_STATE);
```

对照真源：

| 真源 | 页面 | 一致 |
|---|---|---|
| `_active` 期间每帧 | `dragging && dragDown` | ✅ |
| `parameterTargetValue + dt/delta` | `_cur + _dt/_d` | ✅ |
| `fixParameterTargetValue(..., range, rangeAbs, dragDirect)` | `_relFix(..., _r)` | ✅ |
| `actionTrigger.delta` | `at.delta \|\| delta` | ✅ |
| —— | `_dt > 0.25` 截断（防切后台跳变） | 页面附加保护，**不影响正常帧** |

⇒ **实现已正确，本轮只补判据。**

## 四、判据（`l2d_selftest.js`，3 条，总数 24→27）

```
d20① 充能诊断出口可调用（__l2G5cDbg）
d20② 有 type=8 行 ⇒ at.delta 取得到且 >0
     无 type=8 行 ⇒ dl 不得 hit（阴性对照）
d20③ dl 形状合法：hit 时带 put.val / 未 hit 时带 why
```

读的是 `__l2G5cDbg()` 返回的 **put 载荷**（`{pid, val, dt, delta}`），不是状态标签。

## 五、实测

```
wuzang_3  （唯一有 type=8 的皮肤）→ [SELFTEST] p27 f0
aerbien_3 （无 type=8，阴性对照）  → [SELFTEST] p27 f0
```

两条都 27/0。阴性侧走的是「无 type=8 ⇒ dl 不得 hit」分支，正确通过。

## 六、顺带修的审计工具

`selftest_static_audit.js` 的 `EXPECT` 表与分组判断都加了 `d20`，
并把头部注释的合计从 `23..24` 更新为 `26..27`。

第一次跑它报了 `❌ 存在未归类断言 7 条`——**这正是它该有的行为**（d20 加了断言但没归类）。
补上分类后才 PASS。这条验证了「工具本身有区分力」。

## 七、DoD 6.6 的实际收益（本案例）

```
如果没有先跑取值链，我会：
  ① 不知道 type=8 全库只有 1 行 ⇒ 判据可能写成"遍历多行取第一条"，在这份数据上是空转
  ② 不知道 row.param 缺失 ⇒ 可能又写出一个"回退到 null"的死代码（与 D30 同款错误）
  ③ 不知道 at.delta=5 ⇒ 无法预先算出"5 秒到顶"，也就无法判断这个值是否合理

有了取值链，这三条在写第一行页面代码之前就知道了。
```

技能: 无新增（本案例是 WF-232 的首个实例，已写入 WORKFLOWS.md）
