# D33 stopDrag 阳性判据 PASS（2026-12-10）

> 复现：`py -3 scripts/diag/verify_d33_positive.py`
> 复现条件：`{model: aerbien_3, draw: n/a, idleGroup: n/a, paramState: n/a}`
> 方法：CDP 真实 pointer 事件（不注入闭包变量）

## 真源
```
live2ddrag.lua:256  stopDrag：拖动中播动作 ⇒ 清空 dragDown
```

## 实测（全链路）

```
就绪：__l2play=function，行表 30 行
① drag 判定区：TouchDrag1(touch_drag1) 等 11 行
② 屏幕坐标：(785,479)，画布 1570×871
③ 阴性（未拖动直接播 idle）：
     dragging=false → 播动作 → 计数 0  ✅
④ 阳性（真实 pointerdown + move）：
     dragging=true（拖动态已建立）
     → 播动作 → __l2StopDragApplied=1，dragging=false  ✅
VERDICT: PASS
```

## 判据质量（DoD 6.5）

```
✅ 读载荷：__l2DragState().dragging（布尔真值）+ __l2StopDragApplied 计数增量
✅ 真实事件：CDP Input.dispatchMouseEvent（pressed/moved/released）
✅ 阴性对照有区分力：未拖动时计数恒 0
✅ 阳性真触发：拖动态建立 + 播动作后计数 1 且 dragging 变 false
✅ 复现条件锁定：model=aerbien_3
```

## 这一项推翻了我之前所有的错判

```
❌ "8 项功能受阻"       → D33 功能本身正常
❌ "type14 数据缺失"     → 真源无条件，type14=0 正常
❌ "闭包注入不可行"      → 改用真实 pointer 即可
❌ "没进视图 / 读早了"    → 都只是前置条件，补上即可
❌ "端口错配"           → 8778→8777 后 total 0→30

⇒ 真正让 D33 "测不出来"的是三层前置全错：
   端口(8778) + 时机(T0) + 手段(注入闭包)
   三层都修正后，功能本身一次通过
```

技能: 无新增（判据写入本文件与 verify_d33_positive.py）