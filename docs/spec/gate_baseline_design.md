# -*- coding: utf-8 -*-
"""gate_baseline_design.md — 基线判据分层设计（为什么不能逐值比对全部参数）。

## 事故

A4 自检（同代码跑两次比基线）：
```
PASS 4 / FAIL 102
drawOps 差异 2 / params 差异 55（差异在第 3~4 位小数）
```

## 逐层排查结果

| 层 | 是否确定 | 证据 |
|---|---|---|
| 动作曲线（`_currentTime`/`weight`/`group`） | ✅ 确定 | 3 会话全部相同 |
| 呼吸 `im.breath` | ❌ 不确定 | 相位依赖 `performance.now()`；关掉后 Param5/6 仍差 |
| 眨眼 `eyeBlink` | 已关 | — |
| 视线 `focusController` | 已关 | — |
| **物理 `im.physics`** | ❌ **不确定** | 关掉呼吸后，残差集中在 `Param343/344/349/394/379/380`（物理输出参数） |
| drawable opacity | ✅ 基本确定 | `touch_drag1` 关呼吸后 drawOps 差异 **0** |

## 结论：不能「逐值比对全部参数」

物理/呼吸的输出参数有**跨会话累积状态**（物理时间是连续的，两次加载耗时不同 ⇒ 相位不同）。
强行要求它们逐值一致 = 基线永远不稳定 = 闸门永远红 = 闸门会被绕过（这是项目历史上
「常亮的闸门必然被绕过」的同一个坑，§71）。

## 正确的基线分层

### L1 严格层（必须逐值一致，容差 0）

```
· drawable opacity（842~874 个）—— 用户真正看到的东西
· Part opacity（310 个）
· 动作决定的关键参数（ActionId/Trigger/idle/Param352 等触发类）
· 动作进度（_currentTime / group）
```

**判据**：任何差异 ⇒ 闸门红。这是「视觉是否变坏」的核心。

### L2 宽容层（容差放宽，或只比趋势）

```
· 物理输出参数（Param343/344/349/394/379/380…）
· 呼吸参数（Param5/Param6）
· 视线参数（ParamAngleX/Y/Z、ParamBodyAngleX…）
```

**判据**：容差 1e-2（相对值域的 1%），或干脆**只比「是否在值域内」**。
理由：这些是「动画的自然摆动」，两次跑差千分之一**不是 bug**。

### L3 不比对层

```
· 时间戳、内部计数器、buffer 索引
```

## 实现要点

`gate_l2d.py --base` 增加 `--strict-params` 开关：

```
默认（推荐）：只严格比 drawOps + partOps + 动作进度；参数按层宽容比
--strict-params：全部参数严格比（只用于调试，不作验收）
```

参数分层清单放在 `docs/spec/l2d_param_layers.json`，由真源生成（不手写）：
```
{
  "physics_out": ["Param343", "Param344", ...],   ← 从 physics3.json 的 Outputs 读
  "breath":      ["Param5", "Param6", ...],        ← 从 motion 曲线里的呼吸通道推断
  "look":        ["ParamAngleX", ...],             ← 从 CubismLookParameter 读
  "strict":      ["ActionId", "Trigger", "idle", ...] ← 其余 + 触发类
}
```

## 教训（写进 R4）

**阴性对照必须跨会话**，不能只在同一冻结态重复读。
我第一版阴性对照「通过」是因为只读了 3 次同一个冻结态 —— 那只证明「读数稳定」，
不证明「重放稳定」。跨会话才暴露呼吸/物理的不确定性。
"""
