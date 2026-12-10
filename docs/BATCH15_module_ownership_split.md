批 15 完成：P1 模块归属 22/22 + P2 分屏线修复（实测 PASS）

## P1 模块归属文档（MODULE_OWNERSHIP.md）

### 补齐缺的两个 L2D 模块
```
修前：20 个条目 / 实际 22 个 l2d_*.js
缺：l2d_drag_types.js / l2d_selftest.js
修后：22/22 全覆盖
```

**新增条目**：
```
21. l2d_drag_types.js
    Q1 真源  live2d.lua:31-46 DRAG_*(1-16) / :47-53 ON_ACTION_*(1-7) / :81-84 relation_type_*(101-104)
    Q2 消费  设计上供各模块取常量名替换魔法数字；当前只提供对照表
    Q3 归属  TRUE_SOURCE（逐条对 lua 行号，零自创）
    ⚠️ 限定：常量表的投影，不保证使用处已改成常量名

22. l2d_selftest.js
    Q1 真源  无（验证工具，不是还原实现）
    Q2 消费  scripts/diag/run_selftest_multi.py 读 document.title 的 [SELFTEST] pN fM
    Q3 归属  PRESENTATION（只观测与断言）
    12 条断言分组已逐条列出
```

待办表新增 2 条（常量逐步替换 / selftest 扩样验证）。

## P2 分屏线决断 + 修复

### 实测定性（载荷级，不是推理）
```
ougen_8:  ppu=280  imW=8000  imH=4610  cux=28.571  mdl.x=-290.93  s=0.21286
画布:     left=0  w=1570  h=905
遮罩顶点: x≈18.26~25.34（**像素**级，不是 V 单位）

旧公式  r.left + mdl.x + (vx + cux/2) * ppu * s
      = 0 + (-290.93) + (25.34 + 14.29) * 280 * 0.21286
      = 2367.17   ← **超出画布右边界 1570 有 1504px**

⇒ band=26 的命中判定 |cx - 2367| <= 26 在画布内永远不成立
⇒ 这就是「游戏能拖、SIREN 能拖、我们拖不动」的载荷级根因
```

### 根因
```
顶点坐标是**模型本地像素**（CanvasWidth=8000 那套）
PIXI 的 mdl.scale 已经把 ppu 折进去了（scale.x = factor/ppu）
旧式却又乘了一次 ppu ⇒ 单位混用 ⇒ 线跑到画布外
```

### 修法（两处统一）
```js
旧：const V2S = (vx) => r.left + mdl.x + (vx + cux / 2) * ppu * s;
新：const V2S = (vx) => r.left + mdl.x + (vx + _imW / 2) * s;

旧：const Y2V = (cy) => cuy / 2 - ((cy - r.top) - mdl.y) / (ppu * s);
新：const Y2V = (cy) => _imH / 2 - ((cy - r.top) - mdl.y) / s;
```
- `splitScreenX`（L226-227）
- `splitMove`（L265-266）

旧式残留：**0**

### 验证（DoD 6.5：读载荷不读标签）
```
新增出口 __l2SplitSX(cy) —— 不依赖 core 内部结构、永不抛
（原 __l2SplitDbg 在 try 块内，抛错时整个赋值被跳过 ⇒ 实测 undefined）

实测（画布宽 1570）：
  val=0  → sx=862.70  ✅ 画布内
  val=5  → sx=860.08  ✅
  val=10 → sx=857.46  ✅
  val=15 → sx=854.83  ✅
  val=20 → sx=852.21  ✅
  单调性（5 个值给 5 个不同 sx）: ✅
  param 恢复: origVal=0 → restored=0 ✅

VERDICT: PASS
```

## 本轮新增脚本

```
scripts/diag/diag_split_line.py      分屏线诊断（读 ppu/imW/cux/mdl/画布/公式对比）
scripts/diag/verify_split_fixed.py   分屏线验证（扫描 val 0..20，判画布内 + 单调性）
```

技能: 无新增（分屏线口径判据写入本文档；「顶点是模型本地像素，PIXI scale 已含 ppu」这条
可作为通用判据，但先留在项目文档观察一轮）