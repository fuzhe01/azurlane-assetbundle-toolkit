# D18 修复方案（audit-d18-fix 审核后定稿，2026-12-10）

## 审核判定：NEEDS_FIX（我的初版方案有缺口）
审核员独立读源码，给出决定性发现：

## 关键事实（逐处结论）

| 位置 | 处置 | 理由 |
|---|---|---|
| **L19468-19475** 通用点击主路径 | **已正确**，只需常量化 | 已是 `_cdx<30 && _cdy<30 && heldMs<500`，经 `window.__l2ClickRule={dx,dy,moved,heldMs,isClick}` 出口可验 |
| **L2869** 语音点击 | **改** | `mountSkinVoice` 的 pointerup，`>6 → >=CLICK_RADIUS`（开区间）；补时间戳接 CLICK_TIME（目前只有 px/py，无 downAt ⇒ 缺 0.5s 语义） |
| L19377 普通 drag 结束 | **不改** | `moved` 是 Σ(|dx|+|dy|) 曼哈顿累计（L19072），属拖拽手感 |
| L19391 type13 门槛 | **不改（显式豁免）** | `moved<6` 判"微调才落 fireTrigger"，改 30 会放宽大幅拖动、误伤手感 |
| L19409 分屏线 | **不改** | 注释明写"没有点击语义" |
| L19416 Ctrl 平移 | **不改** | 注释明写"抬起时不做互动判定" |

## 真源三条语义与网页对应

```
真源 live2ddrag.lua:1413-1416：
  |Δx|<30 AND |Δy|<30 AND Δt<0.5 AND not down

网页主路径 L19468-19475（已正确）：
  _cdx<30 && _cdy<30 && heldMs<500
  window.__l2ClickRule 出口暴露

网页语音路径 L2869（缺陷）：
  only abs(dx)>6 || abs(dy)>6，无时间维度
```

## 定稿修复方案

```
① 常量化 L19475：30 → L2DGameConst.CLICK_RADIUS，500 → CLICK_TIME*1000
   —— 不改行为，只消除硬编码（已正确，保持）

② 改 L2869（语音点击）：
   - 补 downAt：pointerdown 记 performance.now()
   - pointerup 判：abs(dx)>=CLICK_RADIUS || abs(dy)>=CLICK_RADIUS
                  || (now-downAt)>=CLICK_TIME*1000 → return
   - 用开区间（>= 才拒，=30 不触发，同真源）

③ 判据（载荷，经 __l2ClickRule + 语音 tap 计数出口）：
   阳性：Δ25/25/0.3s → isClick=true / 语音触发
   阴性A：Δ35/10     → false（双轴）
   阴性B：Δ10/35     → false（双轴）
   阴性C：Δ25/25/0.6s → false（超时）
   边界：Δ30         → false（开区间）
   守护：单次<30但绕圈累计 moved=40 → 仍触发（守 L19468-19475 的累计修复）
   消融：改小 CLICK_RADIUS → L2869 与 L19475 **都**跟着变才算有效

④ 不改 L19377/19391/19409/19416（审核员明确豁免）
```

技能: 无新增（定稿方案写入本文件，执行需再审核）