# 出口 undefined 疑难终结：双时点统计证实"读早了"（2026-12-10）

> 复现：`py -3 scripts/diag/verify_exits_twopoint.py`
> 复现条件：`{model: aerbien_3, draw: n/a, idleGroup: n/a, paramState: n/a}`

## 决定性实测（每时点 5 次统计）

```
出口                       T0(READY)  T1(__l2play后)  T2(+3秒)
__l2Rows                    0/5        5/5              5/5
__l2DragState               0/5        5/5              5/5
__l2ClickCdState            0/5        5/5              5/5
__l2TJBridge                0/5        5/5(object)      5/5
__l2Type3HoldTest           0/5        5/5              5/5
__l2ActionListState         0/5        5/5              5/5
__l2StopDragApplied         0/5        0/5              0/5  ← 事件计数器
__l2XiaqiMoves              0/5        0/5              0/5  ← 事件计数器
```

## 结论（audit-exit-map 的统一解释被完整证实）

```
① 6 个出口随 renderLive2D 同步注册 —— __l2play 后 5/5 稳定存在
   ⇒ 之前所有"undefined"结论都是在 T0 读早了造成的
② 2 个是事件计数器（__l2StopDragApplied / __l2XiaqiMoves）
   —— 未触发前 undefined 是正确语义（同 __l2AccumBase 先例）
③ 不存在"try 提前 return"/"模块加载失败"/"定义域没进"等问题
   —— 那些都是我读早了 + 把事件出口当常驻全局的误判
```

## 我连续猜错的完整清单（全部被这轮数据终结）

```
1. "8项功能受阻"          → 错：诊断出口，产品代码引用=0
2. "_crApi为null"         → 错：模块全加载
3. "L12426截断"           → 错：出口分散
4. "定义域未进入"          → 错：__l2play 后都在
5. "type14数据缺失"       → 错：stopDrag 无条件
6. "闭包注入"             → 错：外部访问不到闭包
7. "没进视图"             → 错（半对：确实要切tab，但不是全部原因）
8. "单个try提前return"    → 错：存在性交错
⇒ 真相：T0 读早了 + 2个事件出口误当常驻

教训：我该在第一次遇到 undefined 时就做"双时点对比"，而不是猜了8轮。
```

## 正确的探针就绪判据（最终定稿）

```
① 等 GALLERY object
② 反复切 live2d tab（不检查 dis）
③ 等 __l2play === 'function'   ← 关键，不是 __l2ApplyModel
④ 再读同步出口 ⇒ 稳定存在
⑤ 事件出口（StopDragApplied/XiaqiMoves）只在触发后读增量，不判存在
```

技能: 无新增（双时点判据写入本文件与 verify_exits_twopoint.py，这是本会话最通用的一条方法论）