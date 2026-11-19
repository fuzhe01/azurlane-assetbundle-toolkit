# ougen_8 双视角分屏：历史考古的最终结论（2026-11-19）

> 用户反复指出「之前修改成功过」。本轮把全历史翻了一遍，包括
> reflog / stash / 全部分支 / 全部含"分屏/视角/头部/平移/跟随"的提交 /
> 全部 ougen 相关截图产物。结论如下。

---

## 一、历史里到底"成功"的是什么

### 唯一一次 ougen_8 分屏的落地：`c47cf59`

提交原文（`git show c47cf59`）：

```
需求②（idle8 分屏线可左右拖动改占比）新增拖动型互动区 COSTUME_DRAG：
- 分屏线唯一驱动参数是 Param373（只驱动遮罩 FanMeng 一件；上一轮误选的
  Param149 驱动 667 件，是整模级参数，拖动会整模提亮）
- 拖动用「标定两端 + 反解」，线跟手误差 0 px；固定 span 会在换分辨率后失效
- 两点标定 + 线性插值，避免拖动时每帧 core.update() 掉帧
- 边界取 x 最小的两点，不写死顶点索引
```

配套验收脚本 `scripts/diag/l2d_split_drag_verify.py` 开头自述：

```
分屏线拖动互动区验收：`Param373` 是否真的能拖动、线是否跟手（2026-10-30）
判据（缺一不可，任一条红即未达标）
```

**验收的是「能拖动、线跟手、误差 0px」，没有「右侧是否换成第二视角」这一项。**

### 全历史搜索（均 0 命中）

```
git log --all -S"双视角"        → 只有本轮我写的提交
git log --all -S"第二视角"      → 0
git log --all -S"secondModel"   → 0
git log --all -S"dualView"      → 0
git log --all -S"两个模型"      → 0
git stash list                  → 空
git reflog --all                → 无相关被删提交
全部分支的 ougen_8 配置          → 全部是 Param373 / lo:0 / hi:20 / band:26
```

配置从 `c47cf59` 至今**从未变过**；`splitCfg / splitCalib / splitMove` 的实现
在各版本间也一致。

---

## 二、为什么"看起来成功过"

`Param373` 的拖动确实有**很强的视觉反馈**：
- 一条斜线扫过画面（截图 `.diag/ougen8_right_check/compare.jpg` 可见）
- 线的位置精确跟手

单看"有条线在动、能拖"，很容易认为分屏成功了。
但细看右侧内容：它是**同一视角被切掉**，不是换成第二视角。
（用户这次明确指出了差异，判断准确。）

---

## 三、双视角在技术上需要什么——已证

```
PoC（官方 Cubism framework 5-r.3，freeze 态）实测：
  MoveCamera -1 → 632 顶点 x = -3.46
  MoveCamera  0 → 632 顶点 x =  5.33
  MoveCamera +1 → 632 顶点 x = 12.17
  ⇒ 驱动 600 个 drawable，画面真的分成两种视角
  Param373      → 只驱动 4 个（632/633/816/817），是 600 件的子集
```

**页面（pixi vendor）里 MoveCamera 驱动 0 件**，9 项假设全部排除（见
`DIAG_ougen8_dualview_conclusion_20261119.md`）。

---

## 四、如果确实要双视角，只有一条路

**把 ougen_8 变成独立页面**（不是 iframe 替换原面板）：

```
新页面（单开标签）：官方 Cubism framework 渲染
  · 动作列表（55 组，从 model3.json 读）
  · 判定区（HitAreas）
  · 分屏拖动（MoveCamera ∈ [-1,1]，PoC 已验证有效）
  · 语音（skin_voice.json）
主画廊：ougen_8 加一个「双视角渲染器」按钮，原面板不动
```

上一轮 iframe 方案的失败点已经明确：**它替换了整个面板**，
导致 55 动作组/判定区/语音全丢。独立页面不会有这个问题。

---

## 五、需要你确认

如果这条路可以，我就开工；如果不行，那 `Param373`（现有）是 pixi 架构下
能做到的最好效果——它能拖、线跟手，只是右侧不是第二视角。

---
