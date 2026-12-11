# D30 listenerApply 二次修复（2026-12-11，audit-d30 NEEDS_FIX）

> 承接 [D30_listenerApply_true_source.md](D30_listenerApply_true_source.md)。
> 前一轮声称修好三处，审核判 **NEEDS_FIX**：三处**都没真正生效**。本文记录实测与重修。

## 一、审核指出的三个真缺陷（全部核实成立）

### ① `_cur3idle` 未声明 —— 抛错被吞，永远走不到切组

```js
// index.html:6089（修前）
const curIdle=(typeof _idleNumOf==='function')? _idleNumOf(String(_cur3idle||'')) : null;
```

`_cur3idle` **全仓库只被引用 1 次，0 处定义** ⇒ `ReferenceError`
⇒ 被外层 `catch(e){ ... return false }` 吞掉 ⇒ `window.__l2play(grp)` 永远执行不到。

**修**：改用 `window.__l2IdleIdx`（`play()` 里写入的数字待机号，即真源 `l2dIdleIndex` 的等价量）。

### ② 通道写死 3，与数据不符 —— 恒 continue

```js
// 修前调用点
if(_idleChange && typeof _idleApplyFor==='function') _idleApplyFor(3, _ctxP);
```

而 `_idleApplyFor` 内部有两道通道校验：

```js
if(Number(ld.type)!==chN) continue;   // ld.type = 1
if(Number(ap[0])!==chN)  continue;    // ap[0]  = 1
```

全库唯一那条 `apply = [1, [[-1,0,8],[0,1,0],[1,2,9]]]` ⇒ 通道是 **1**（= `ON_ACTION_PLAY`）。
传 3 ⇒ 两道校验都不过 ⇒ **永远 continue**。审核实测「三通道连调，ret 全 false、计数 0→0」。

**修**：从数据读 `apply[0]`，不写死。

### ③ `_selfName` 取不到值 —— 补丁无效

修前回退链：

```js
const _selfName=(typeof r.param==='string'&&r.param)?r.param
                :((r.at&&r.at.parameter)||null);
```

`guanghui_7/TouchDrag8` 实测：

```
param 键      : 不存在（不是 null，是 JSON 里根本没这个键）
at            : {"type":7}          ← 没有 parameter
⇒ _selfName   = null
⇒ state_sets[null] 不存在
⇒ v = null ⇒ continue（与原实现同归）
```

**修**：回退链补 `r.action` —— `state_sets["touch_drag8"] = -1`，正是这台 drag 自身参数值。

## 二、静态验证（`scripts/diag/d30_valuechain_check.js`）

```
draw        = TouchDrag8
action      = touch_drag8
has param键 = false
at          = {"type":7}
apply       = [1,[[-1,0,8],[0,1,0],[1,2,9]]]
apply[0]    = 1
state_sets  = {..., "touch_drag8": -1}

_selfName   = touch_drag8
v           = -1          （修前是 null ⇒ continue）
idle 命中   = 8           （左闭右开 -1 <= -1 < 0）
通道        = 1           （修前传 3 ⇒ 与 apply[0]=1 不符 ⇒ 恒 continue）

VERDICT: PASS
```

⇒ 三处修完后取值链打通：`v=-1 ⇒ idle 8`，通道 1 匹配。

## 三、判据重做（审核指出 d30③ 恒真）

修前：

```js
ok('d30③ apply 数据识别正确（有则能命中，无则明确记为无）',
   (!!apRow ? true : true),          // ← 恒真，两个分支都绿
   ...);
```

`typeof === 'function'`（①）与 `(? true : true)`（③）都是**状态标签**，正是 DoD 6.5 反复禁止的形态。

**重做为三层，带阴性对照**：

```
① 出口可调用（前置）
② 有 apply 数据的皮肤：通道必须与 apply[0] 一致 **且 v 非 null**
   —— 这条正是抓出缺陷 ③ 的判据（修前 v=null）
③ 无 apply 数据的皮肤：调用必须返回 false，且 __l2IdleApplied 不增
   —— 阴性对照，堵住"恒真蒙过去"
阳性组还复算期望 idle 号，与实际计数增量对照
```

## 四、审计工具口径修正（审核指出 27≠21）

`selftest_static_audit.js` 原来只数 `ok()` 的**文本调用点**，直接与 `assertTotal` 比
⇒ 27 ≠ 21，恒报不自洽（工具 exit 0，等于没校验）。

**为什么不能这么比**：自检有大量**互斥分支**：

```js
if(!fn){ ok('...②(缺失)'); ok('...③(缺失)'); return; }
...
ok('...② 真调用');  ok('...③ ...');
```

这类位置有 **4 个调用点**，但每次运行只产生 **2 条**断言。

**重做**：按族核定「一次运行执行几条」求和：

```
view 7 + d35 3 + d27 3 + d30 3 + d19 3 + palette 4..5  =  23 .. 24
```

判据：`assertTotal` 必须落在 `[23,24]`，且 `other` 族必须为 0（有未归类断言就会红）。

实测：`assertTotal=24` ✅，无未归类 ✅。

## 五、实测（一次一个 Edge，起→等36s→读标题→杀→删 profile→等3s）

```
guanghui_7（有 apply 数据）→ [SELFTEST] p24 f0
aerbien_3 （无 apply 数据）→ [SELFTEST] p24 f0
```

## 六、`waitReady` 死锁修复（本轮自查发现，非审核指出）

新增的行数据 gate 里：

```js
var _rN = _rNow ? _rNow.length : -1;
if(hasHud && hasRef && _rN === 0 && ...) return;   // ← -1 不满足
```

`__l2Rows` **未定义**时 `_rN=-1` ⇒ 不拦 ⇒ 放行 ⇒ 判据永远拿不到 rows，
而 rows 拿不到又让 gate 永不触发 —— **死锁**。

实测：`aerbien_3` 与 `xiafei_4` 双双 `rows=-1`、`wait=2`（第 2 秒就放行）。

**修**：`_rMissing`（接口不存在）与 `_rN===0`（返回空）**同等对待**，都视为未就绪。

修后实测：`aerbien_3 → rows=30, hasT3=true, exit=true`；
`xiafei_4 → rows=34, hasT3=true, exit=true`。

## 七、本轮教训

```
1. 「加了调用点」≠「接通」。本次 §一 三条全是「调用了但取不到值/通道不对」。
   ⇒ 补调用之后必须再验：参数取得到吗？通道对得上吗？返回路径有没有被 catch 吞？
2. `typeof x === 'function'` 与 `(cond ? true : true)` 都是状态标签。
   判据必须读「调用后的返回值 + 计数增量 + 与期望值对照」。
3. 就绪门写成 `_rN === 0` 而取值可以是 -1 ⇒ 死锁（不拦→放行→拿不到→永不拦）。
   凡是哨兵值（-1 / null / NaN）参与判断，先问它会不会绕过拦截条件。
4. 静态审计工具本身也要防「口径错误」：调用点数 ≠ 运行时条数。
```

技能: 无新增（四条均属既有 DoD 6.5 与"哨兵值"检查的实例）
