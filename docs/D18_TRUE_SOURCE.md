# D18 真源逐字核对（2026-12-10）

> 复现：`py -3 scripts/diag/read_true_source_d18.py`
> 真源：`D:\AzurLaneLuaScripts\CN\view\ship\live2ddrag.lua`（1547 行）

## 逐字真源

```
L1401  slot0.checkClickAction = function(slot0)
L1413  slot1 = math.abs(slot0.mouseInputUp.x - slot0.mouseInputDown.x) < 30
              and math.abs(slot0.mouseInputUp.y - slot0.mouseInputDown.y) < 30
L1414  slot2 = slot0.mouseInputUpTime - slot0.mouseInputDownTime < 0.5
L1416  if not slot0.actionTrigger.down and slot1 and slot2 then
         ... 触发点击 ...
```

## 精确语义

```
点击成立条件（三条同时）：
  ① |Δx| < 30   —— x 轴位移（分别判断）
  ② |Δy| < 30   —— y 轴位移（分别判断）
  ③ Δt < 0.5s
④ 且 actionTrigger.down 为假

⚠️ 不是欧氏距离 < 30 —— 是两个轴**各自** < 30
⚠️ 30 是**开区间**上界（< 30，等于 30 就不算）
```

## 与我们的实现对比

```
我们（index.html）：
  L2869  abs(dx)>6 || abs(dy)>6 → return（两个轴分别，这点对）
  L19377/19391/19409/19416  moved>=6（单值 moved，语义不同）
  阈值 6 ≠ 30
  且 moved 的来源需确认是欧氏距离还是单轴 ⇒ 待查

⇒ 双重不符：阈值 6 vs 30；部分路径用单值 moved 而非双轴
```

## 对修改方向的约束

```
① 阈值必须改成 30（引用 L2DGameConst.CLICK_RADIUS，不再硬编码）
② 判定必须双轴分别 |Δx|<30 && |Δy|<30，不是欧氏距离
③ 时间条件 < 0.5s 也要核对（我们有 CLICK_TIME=0.5 常量，看是否消费）
④ 边界值：恰好 30px 必须判为**非点击**（开区间）

判据（功能载荷，不是常量断言）：
  阳性：Δx=25, Δy=25, Δt=0.3 → 点击触发
  阴性A：Δx=35, Δy=10         → 不触发
  阴性B：Δx=10, Δy=35         → 不触发（证明是双轴不是欧氏：欧氏√200≈14<30 会误判为点击）
  阴性C：Δx=25, Δy=25, Δt=0.6 → 不触发（超时）
  边界：Δx=30                 → 不触发（开区间）
```

技能: 无新增（真源逐字行号写入本文件，修改需先审核）