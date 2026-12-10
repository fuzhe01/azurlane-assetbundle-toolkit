盘点全部历史未修项：13/13 已修（3 个 ❌ 是我正则误判）

## 盘点方法
```
扫 docs/*.md 的「未修/待办/遗留/⏳/❌」段 + 源码 TODO/FIXME
⇒ 提取 13 项，逐项读代码实测（scripts/diag/verify_all_unfixed.py）
```

## 结果：13/13 已修

| 项 | 证据 |
|---|---|
| palette①②③ 重言式 → 载荷判据 | cycle/reset 载荷判据在 |
| palette fail-open | coreReadableForWait + palette⓪ 前置 |
| 断言集固定 | 16 个断言点 + paletteSkip |
| .bak 可 HTTP 下载 | BLOCK_SUFFIX + do_HEAD + do_GET 调用 |
| __l2PaletteState 双份定义 + TDZ | 定义 1 处 + __L2PALETTE_REF 桥接 |
| 孤儿生成器接入 | 3 个真孤儿在 L1911/1912/1913 |
| build_cg_slots 产物路径 | 已改 index.json |
| execL 对象当函数调用 | S810 已改 execL.put（2 处活代码） |
| getModelRef 注入缺 () | L12371/L15233 两处都已补 () |
| getParameterIndex 越界语义 | 裸 >=0 全部带 getParameterCount 上界 |
| summaryFn 缺类型检查 | typeof 检查 + try/catch |
| 分屏线 V2S 口径 | 已改 (vx+_imW/2)*s，旧式 0 处 |
| view.set 渲染侧 TDZ | _uvZ L4591 < _k L4661 |

## 关键教训：我自己写的验证脚本误报了 3 项

`verify_all_unfixed.py` 报了 3 个 ❌：
```
execL 旧调用 / getModelRef 裸引用 / getParameterIndex 裸 >=0
```

精确核实（`verify_unfixed_precise.py`，排除注释行）后全部是**假阳性**：
```
execL：唯一命中是 L5860 注释「原代码：execL(tgt,v,prio) ← 把对象当函数调」
getModelRef：命中是 L12356/L15228 注释「原：getModelRef: ()=>window.__l2ModelRef, ← 少了 ()」
getParameterIndex：L167/L388 的 >=0 下一行就有 && idx < getParameterCount()
```

**⇒ 这正是 AGENTS.md 反复强调的「判据必须读载荷」的又一实例**：
我写的正则把**注释里的文字**当成了活代码，差点让我去「修」一个已经修好的东西。
如果当时直接动手，就会在已经正确的代码上再改一遍，引入新回归。

## 方法论沉淀（下次写验证脚本时）

```
判「活代码里还有没有旧模式」时，必须先过滤：
  · 行首 // * /* # 的注释
  · 含「原代码：」「原：」「←」「上一版」「旧：」的历史说明
然后才做正则匹配 —— 否则注释里的「反面教材」会全部命中
```

## 新增脚本

```
scripts/diag/survey_unfixed.py         盘点文档里的未修项 + 源码 TODO
scripts/diag/verify_all_unfixed.py     逐项粗查（有 3 个正则误报，保留作为反例）
scripts/diag/verify_unfixed_precise.py 精确核实（排除注释后 13/13 全绿）
```

技能: 无新增（该判据写入本文档，暂不上升为技能——先观察是否复现）