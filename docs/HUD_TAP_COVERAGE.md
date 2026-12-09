# HUD 判定区覆盖率核对（TAP_COVERAGE）

> 生成时间：2026-12-10
> 复现条件：`{model: aerbien_3, draw: 见下表, idleGroup: idle, paramState: 默认}`

## 结论：`onScreen=false` 的 16 个区全部是「真在画布外」，不是检测漏洞

| 判据 | 结果 |
|---|---|
| 与画布**相交**但报 NO_INSIDE（= 检测漏洞） | **0** |
| 与画布**完全不相交**（= 数据事实） | **16** |

## 明细（aerbien_3，canvas 坐标）

| draw | why | box (x0, y0, x1, y1) | 判定 |
|---|---|---|---|
| TouchDrag7 | NO_INSIDE | (2.06, -13.99, 4.05, -12.20) | 完全在外 |
| TouchDrag8 | NO_INSIDE | (-3.27, -13.90, 0.58, -12.94) | 完全在外 |
| TouchDrag9 | NO_INSIDE | (-2.81, -16.08, -0.54, -13.89) | 完全在外 |
| TouchDrag13 | NO_INSIDE | (-1.17, -15.41, 0.74, -13.99) | 完全在外 |
| TouchDrag14 | NO_INSIDE | (-4.56, -21.88, 2.59, -17.55) | 完全在外 |
| TouchDrag18 | NO_INSIDE | (16.47, -2.89, 18.69, -0.81) | 完全在外 |
| TouchIdle1 | NO_INSIDE | (-3.34, -20.36, 3.06, -17.22) | 完全在外 |
| TouchIdle2 | NO_INSIDE | (2.72, -16.84, 5.11, -14.57) | 完全在外 |
| TouchIdle3 | NO_INSIDE | (-3.34, -20.36, 3.06, -17.22) | 完全在外 |
| TouchIdle4 | NO_INSIDE | (-5.16, -22.18, 1.24, -19.04) | 完全在外 |
| TouchIdle5 | NO_INSIDE | (-3.34, -20.36, 3.06, -17.22) | 完全在外 |
| TouchIdle6 | NO_INSIDE | (-3.34, -20.36, 3.06, -17.22) | 完全在外 |
| TouchIdle7 | NO_INSIDE | (-3.34, -20.36, 3.06, -17.22) | 完全在外 |
| TouchIdle8 | NO_INSIDE | (-3.34, -20.36, 3.06, -17.22) | 完全在外 |
| TouchIdle9 | NO_INSIDE | (-3.34, -20.36, 3.06, -17.22) | 完全在外 |
| TouchIdle10 | NO_INSIDE | (-3.34, -20.36, 3.06, -17.22) | 完全在外 |

> 所有 box 的 y 都在 -12 以下，画布 y 范围约 ±9（720/80 ppu）
> ⇒ 这批区是给**全身构图**准备的，当前半身构图下不可达，符合预期。

## 共享 geom 的疑点已排除

```
TouchIdle1/3/5/6/7/8/9/10 的 box 完全相同 → 疑为取错对象
实测 __L2_HITINFO：
  TouchIdle1  idx=814
  TouchIdle3  idx=812
  TouchIdle10 idx=813
⇒ 三个**不同的 drawable 索引**，但 canvas 三元组完全一致
⇒ 几何真的相同（model3 把它们映射到同一片区域），不是取错对象
```

## 复现命令

```powershell
# 1. 起服务（若未起）
py -3 Output/gallery_v2/_gallery_server.py    # 8777

# 2. 跑核对（自动开 Edge / CDP）
$env:AL_REUSE_BROWSER="0"
py -3 scripts/diag/verify_no_inside.py
```

判据输出必须包含：

```
完全在画布外（数据事实）: 16
与画布相交（需复查）    : 0  []
```

## 对面板的影响

`onScreen=false` **不影响** HUD 面板使用：

- 面板用 `draw` 名列表展示全部区，`onScreen` 只作为「能否在画面上直接点击」的辅助标记
- 点击触发走模型的真实命中判定（`l2d_hittest.js`），不依赖 `onScreen`

## 同批修的另一个问题：`__L2_SCREENOF` 恒 null 的真根因

**不是性能问题，是 TDZ 异常被 `safe()` 吞掉**：

```
index.html L10153  window.__L2_SCREENOF = (name) => {...}
            L10114  函数体里调 localHit(...)
index.html L17539  const localHit = (cx,cy) => {...}   ← renderLive2D 内部
⇒ L10153 早于 L17539 ⇒ 在 L17539 执行前调用必抛 ReferenceError
⇒ readTap 外层 safe(fn,null) 静默吞成 null
⇒ onScreen 恒 false
```

改用 `__L2_SCREENIN`（不用 `localHit`，用 `geomOf`）后覆盖率：

| 模型 | 修复前 | 修复后 |
|---|---|---|
| aerbien_3 | 0/25 (0%) | 9/25 (36%) |
| lafeier_2 | 0/16 (0%) | 3/16 (19%) |
| ankele iqi_2 | 0/3 (0%) | 3/3 (100%) |

且 `readTap` 不再用 `safe()` 包装，改为自己 `try`，把异常写进 `areas[].err`。
