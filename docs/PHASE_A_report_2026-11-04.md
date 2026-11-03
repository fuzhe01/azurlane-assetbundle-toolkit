# 阶段 A 完成报告（2026-11-04）

## 目标

建立「回归闸门」，让任何改动都能立刻判断**有没有变坏**。
这是 v2 方案的第 0 阶段，也是今天 3 次回归的直接解药。

## 交付物

| 文件 | 作用 | 状态 |
|---|---|---|
| `docs/spec/l2d_spec_v1.json` | 17 个机制的**可机读规格**（每条 = 一条可证伪断言） | ✅ |
| `scripts/diag/gate_baseline.py` | A3：建立/复跑回归基线快照 | ✅ |
| `scripts/diag/gate_l2d.py` | A2：闸门（规格检查 + 基线比对 + 影响面双读数） | ✅ |
| `scripts/diag/gate_negative_control.py` | A4：阴性对照（同状态重复读必须一致） | ✅ |
| `scripts/diag/gate_freeze_leak.py` | 冻结泄漏定位工具 | ✅ |
| `.diag/gate/base_v1.json` | **回归基线**：3 模型 × 106 状态 × 全量读数 | ✅ 2.31 MB |

## 基线内容（每个状态的快照）

```
drawOps    842~874 个 drawable 的 opacity
drawParts  每个 drawable 所属部件名
partOps    310 个 Part 的 opacity
params     323~582 个参数值（4 位小数）
paramNames 参数名（对齐用）
partIds    部件名索引
pxHash     画布像素哈希（发现「值没变但画面变了」）
static     静置自检差异率（必须 <0.2%）
```

**实测结果**：106 个状态，**0 个不稳定**，全部 `static=0.0%`。

## 三道闸的判据

### 闸1 规格检查（`--spec`）

跑 `docs/spec/l2d_spec_v1.json` 里能自动化的断言。当前 **15 项，13 PASS / 2 FAIL**：

```
✅ M01.a  look 参数存在            ✅ M02.a  DampingTime 覆盖
✅ M05.b  COSTUME_FOLLOW 为空      ✅ M10.a  COSTUME_LINK 存在
✅ M09.c  WriteDefaultValues 无模型特判
✅ M11.a  model3 HitAreas 与真源一致  ✅ M11.b  前三个区定序正确
✅ M16.a  ignore_action=1 全区 2318
✅ DATA.costume 90 个   ✅ DATA.meta 264 个
🔴 DATA.curve  只有 3 个（应 264）
🔴 DATA.pdraw  只有 3 个（应 264）
```

**这 2 红是真实缺口，不是判据过严**——它们正是 B 阶段（真源补全）要解决的目标。

### 闸2 基线比对（`--base A --cur B`）

逐模型逐动作组比对 `drawOps` / `params`，输出**具体哪一项变了**：
```
模型/动作组 | 参数变 N 个: ParamX(1.0→0.0), ... | drawable 变 M 个: d733(Part264) 1→0
```

### 闸3 影响面双读数（`--impact BEFORE AFTER`，对应规则 R1）

```
可用项数变化 N_before → N_after (Δ±d, ±x%)
|Δ| > 10% ⇒ 🔴 必须先论证
```

## 本阶段的自我修正（2 次）

### 修正 1：阴性对照「假红」

初版 `gate_negative_control.py` 每次 freeze 都**重新播放** `idle → touch_drag1`，
动作从不同起点重播 ⇒ 到达帧进度不同 ⇒ 报「params 差异 64 个」。

**这是测法错误，不是仪器泄漏。** `gate_freeze_leak.py` 证明：
```
ticker stopped: true
停后 400ms 内参数变化: 0 个
core.update() 后: 0 个
```

改为「只冻结一次，在同一冻结态重复读 3 次」⇒ **通过（0/0 差异）**。

### 修正 2：闸门判据太松（假绿）

初版 `DATA.curve` / `DATA.pdraw` 只判 `>0`，于是「3 个模型」也算 PASS。
但这俩的正确值是 **264**。已收紧为 `>=264`，立刻判红。

**这正是今天「判定区 44→10 却报告绿」的同款错误**——判据不严，闸门形同虚设。

## A 阶段退出判据核对

| 判据 | 状态 |
|---|---|
| A1 17 份规格存在 | ✅ `docs/spec/l2d_spec_v1.json`（17 个 mechanism） |
| A2 能跑出 17 项结论 | ✅ 15 项可自动化（余 2 项需运行时探针） |
| A3 基线生成且可复现 | ✅ 106 状态 / 0 不稳定 |
| A4 闸门自身自检 | ⏳ 进行中（复跑快照 vs 基线） |

## 下一步（B 阶段）

闸门已经指出 2 个真实缺口：

1. **`param_drawables.json` 只有 3/264** —— 这是判定区「该播什么/该改什么参数」的**唯一权威入口**
2. **`motion_curve_sets.json` 只有 3/264** —— WriteDefaultValues 判据的输入

两者都**依赖 Live2D 产物**（而产物只有 3 个模型）。
⇒ **B 阶段必须先解决「产物扩量」，才能补数据**。

⚠️ 但方案规定 E（全库重导）在 A–D 之后。**这里的顺序需要修正**：
`PARAM_DRAWABLES` 的补齐依赖产物 ⇒ 它是 B 的前置，而产物扩量原本被排在 E。

**修正建议**：把「产物扩量」从 E 提到 B 之前，作为 **B0**。
理由：没有产物就没有 `PARAM_DRAWABLES`，没有它就无法验证判定区机制（C 阶段）。
