# 批17 渐进注册实验：更靠后的出口反而出现，顺序执行假设被否证

> 复现：`py -3 scripts/diag/probe_batch17_correct_path.py`
> 复现条件：`{model: aerbien_3, draw: n/a, idleGroup: n/a, paramState: n/a}`

## 实验（等 __l2ApplyModel + __l2play 都就绪后读出口）

```
切 tab 12 次 → __l2ApplyModel=True → __l2play=True

__l2play               function  ✅
__l2ApplyModel         object    ✅
__l2ActionListState    function  ✅ ← L14217（**更靠后**）
__l2ClickCdState       undefined ❌ ← L12427
__l2ApplyDownTarget    undefined ❌ ← L12502
__l2TJBridge           undefined ❌ ← L12597
__l2Type3HoldTest      undefined ❌ ← L12696
__l2T3Dbg              undefined ❌ ← L12642
__l2ApplyStopDrag      undefined ❌ ← L17902
__l2XiaqiMoves         undefined ❌ ← L13955
```

## 决定性推论

```
__l2ActionListState 在 **L14217**（更靠后）却成功注册
__l2ClickCdState 在 L12427（更靠前）反而 undefined

⇒ 否证「执行流按顺序没走到」——更靠后的都走到了
⇒ 这些出口的定义语句必然被**条件块包裹且条件不满足**，
   或者定义它们的 try 块因内部异常被跳过
```

## 只读插桩的补充证据（probe_batch17_instrument.py）

```
在页面直接 eval 简单定义 → defined:function, 回读 42
⇒ 页面本身能定义 window 出口，不是环境限制

所有闭包依赖从页面访问全是 undefined：
  DRAG_CLICK_CD / _tjApi / actionListIdx / _applyDownTarget /
  _rowUsable / clickChainIndex  全部 undefined
唯一全局：KEY2ROWS_CACHE = object

⇒ 这些出口依赖 renderLive2D 闭包内的变量
⇒ 若定义语句所在的 try 块因某闭包引用抛错被 catch 吞，出口就不会注册
```

## 当前根因（仍未完全查明，但已大幅收窄）

```
✅ 不是模块加载失败
✅ 不是执行流没进入 renderLive2D
✅ 不是顺序执行没走到（更靠后的出口都出现了）
✅ 不是环境不能定义 window 出口
⇒ 最可能：定义语句所在 try 块内部抛异常被空 catch 吞
   —— 与 view.set 的 TDZ、getModelRef 缺括号同一族

下一步：在这些定义行的 try 块内插标记（window.__b17mark_N=1），
       看执行到哪一步被 catch 吞。这是修改步骤，需先审核批准。
```

技能: 无新增（实验推论写入本文件）
