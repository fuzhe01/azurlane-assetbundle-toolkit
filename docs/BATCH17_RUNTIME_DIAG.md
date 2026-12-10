# 批 17 运行时诊断：8 项受阻出口的共同现象（2026-12-10）

> 复现：`py -3 scripts/diag/probe_batch17_exits_runtime.py`
> 复现条件：`{model: aerbien_3, draw: n/a, idleGroup: n/a, paramState: n/a}`

## 实测（真页面，aerbien_3）

```
__l2TJBridge                 undefined    ← L12597 有赋值
__l2Type3HoldTest            undefined    ← L12580
__l2T3Dbg                    undefined
__l2ClickCdState             undefined    ← L12427
__l2ApplyDownTarget          undefined    ← L12502
__l2TypeJudgeApiMissing      undefined    ← L12549/12552（条件性，见下）
__l2TypeJudgeErr             undefined
__l2ActionListState          undefined
__l2XiaqiMoves               undefined
__l2ChangeIn                 undefined
__l2HasAbsChangeFor          function     ✅
__l2ApplyStopDrag            undefined
__l2DragState                function     ✅
__l2BootErr                  null         ← 页面无错误
```

## 二分结论

```
在 L12426 之前的出口：__l2HasAbsChangeFor / __l2DragState → function ✅
在 L12426 之后的出口：__l2ClickCdState / __l2ApplyDownTarget /
                     __l2TJBridge / __l2Type3HoldTest / __l2T3Dbg → undefined ❌
⇒ renderLive2D 的执行流在 L12378~L12426 之间**没有继续往下走**
⇒ 但 __l2BootErr=null（没有未捕获错误）⇒ 是**被 catch 吞掉的异常**或**提前 return/条件分支**
```

## 重要澄清：两个出口的 undefined 是**正确的**

```
__l2TypeJudgeApiMissing / __l2TypeJudgeErr
  → 赋值在 `if(!_tjApi){ ... }` 块内（L12551-12561）
  → l2d_typejudge.js 正常加载时 _tjApi 非 null ⇒ 这两条不执行 ⇒ undefined 正确
⇒ 不能把它们当缺陷（与 __l2AccumBase 的 undefined 同类：条件性出口）
```

## 已排除

```
✗ 页面加载错误       __l2BootErr=null
✗ 模型未加载         __l2ApplyModel / __l2DragState 正常
✗ 全局语法错误       6 个 selftest 全过、页面功能正常
✗ 顶层 return        L12000-12430 只有函数内部的 return，无 renderLive2D 级提前返回
```

## 行号漂移（重要）

```
docs/BATCH17_EXIT_SURVEY.md 记的行号已过时：
  __l2ClickCdState    文档 L12287 → 实际 L12427（+140）
  __l2ApplyDownTarget 文档 L12362 → 实际 L12502（+140）
  __l2Type3HoldTest   文档 L12532 → 实际 L12580（+48）
原因：本会话多次插入代码（view.set TDZ 注释、palette 修复等）
⇒ 以后引用行号必须重新 grep，不能信旧文档
```

## 下一步（必须审核后执行）

```
按 docs/BATCH17_EXIT_SURVEY.md 的建议：
在 L12420 / L12426 / L12596 前插 window.__markN=1，
真页面读 __markN 看执行到哪 —— 不靠读缩进猜。

⚠️ 这是修改步骤 ⇒ 按用户硬要求必须先开审核子代理，
   审核通过后才插标记、再读返回值、再定位。
```

## 新增脚本

```
scripts/diag/probe_batch17_exits_runtime.py   出口运行时全量探测
scripts/diag/diag_batch17_undefined_exits.py  静态定位三个出口
scripts/diag/diag_batch17_t3_block.py         t3 出口所在块
scripts/diag/diag_batch17_tryentry.py         大 try 入口
scripts/diag/diag_batch17_earlyreturn.py      提前 return 扫描
```
