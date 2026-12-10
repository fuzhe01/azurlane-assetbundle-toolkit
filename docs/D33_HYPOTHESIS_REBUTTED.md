# D33 "没进视图"假设被反证（2026-12-10）

> 复现：`py -3 scripts/diag/verify_d33_ready_hypothesis.py`
> 复现条件：`{model: aerbien_3, draw: n/a, idleGroup: n/a, paramState: n/a}`

## 决定性实测（切 tab 前后对比）

```
切 tab 之前（verify_stopdrag.py 的就绪状态）：
  tab=painting, modelRef=undefined, applyModel=false, play=undefined
  __l2Rows=undefined, __l2DragState=undefined, __l2StopDragApplied=undefined

切 tab 12 次 + 等 __l2play 之后：
  tab=live2d, modelRef=function, applyModel=true, play=function
  __l2Rows=undefined, __l2DragState=undefined, __l2StopDragApplied=undefined  ← 仍 undefined
```

## 结论：我上一轮的假设错了

```
❌ 假设「没进视图导致 total=0」—— 被反证：
   进了视图（tab=live2d, play=function），__l2Rows 仍是 undefined

✅ 事实：这三个出口即使 renderLive2D 执行了也没被定义
   —— 与批17 那 7 个 undefined 出口**完全同类**
   —— 极可能：定义语句所在 try 块抛错被空 catch 吞
```

## 我连续猜错的顺序（全部如实记录）

```
1. "找有 type14 数据的模型" → 错（真源 stopDrag 无条件，type14=0正常）
2. "注入闭包变量 dragDown" → 错（外部根本访问不到闭包）
3. "没进视图导致 total=0" → 错（本轮反证：进了视图仍 undefined）
⇒ 共同病根：我一直在猜，没有一次性做"切前后对比 + 读真实返回值"
```

## 当前真实状态

```
D33 stopDrag 的运行时判据**无法执行**，因为三个必需出口都 undefined：
  __l2Rows / __l2DragState / __l2StopDragApplied
这与批17 的 7 个诊断出口 undefined 是同一个未解根因
（定义在 renderLive2D 内，但执行了仍未注册）

⇒ D33 归入"与批17出口根因同源"，不再单独猜
⇒ 真正的下一步仍是：在定义行插标记/下断点看被哪步吞（修改步骤，需审核）
```

技能: 无新增（反证写入本文件，停止再猜 D33 的局部原因）