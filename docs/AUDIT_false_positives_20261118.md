# 审计脚本自检：四轮假缺陷的根因（2026-11-18）

> **一句话**：今天我四次得出"项目有缺陷/有漏项"的结论，四次都是审计脚本自己的错。
> 修正后，**真源驱动审计 = 0 真缺陷**。本文记录四个坑，作为"判据必须先自检"的教材。

---

## 一、四轮假缺陷（按发现顺序）

| # | 假结论 | 真实原因 | 修正 |
|---|---|---|---|
| 1 | `MoveCamera` 分屏参数被写成 `Param373`（真缺陷） | 真源逻辑层参数在 Web 不可消费；Param373 实测可用 | 回退代码；补方法 5 |
| 2 | 真缺陷 1826 条（参数没绑） | `"empty"` 是真源哨兵，被当参数名 | 排除 empty → 300 → 定性后 0 |
| 3 | 5 个模型覆盖率 0%（94 行丢失） | 模型名 `II` vs `ii` 大小写 | casefold 配对 → 全部恢复 |
| 4 | 真缺陷候选 140 条 / BOUND_OTHER 55 | **按 draw 名配对多行 drawable，只取到最后一行** | 改按 id 配对 → BOUND_OTHER **0** |

### 第 4 个坑的详情（最隐蔽）

`audit_source_driven.py` 原先这样配对页面行：

```python
page[model][draw.lower()] = row     # 同一 draw 多行时，后写覆盖前写
pr = page[model][draw.lower()]      # 只拿到最后一行
```

而真源里 152 组 `(skin, drawable)` 有**多行绑不同参数**，例如：

```
shengluyisi_5 / TouchDrag29:
  真源行1 → ParamWaistZ        (id=10213430)
  真源行2 → ParamArmRAngle     (id=10213431)
页面产物两行都有，且都正确。
但按 draw 配对时两行都被映射成"最后一行 ParamArmRAngle"
⇒ 行1 被误判成"绑错"（BOUND_OTHER）
```

修正为按 id 配对后：

```
修正前：BOUND_OTHER 55、NOTHING 267、真缺陷候选 140
修正后：BOUND_OTHER 0 、NOTHING 6（全是 yilishabai_6 孤儿行）、真缺陷 0
```

---

## 二、最终结论

**真源驱动审计（修正后）**：

```
3749 个有交互的真源行
  BOUND ✅              1645
  ACTION_ONLY ·         1916
  NO_PARAM_BOTH ✅       132
  NO_MODEL —              47
  MANUAL ·                 3
  NOTHING ❌               6  ← yilishabai_6 孤儿数据（不在 ship_l2d_id 列表）
  BOUND_OTHER ⚠️           0
```

**项目数据层没有任何"该做没做"的缺陷。**

---

## 三、为什么连续四次都错（方法论）

四个坑有共同结构：

```
"审计脚本"自己引入了一个口径假设，然后拿这个假设去判产品，
产品"不符合假设" ⇒ 报缺陷。
但错的是假设，不是产品。
```

| 坑 | 隐藏假设 |
|---|---|
| 1 | "真源配置表的参数 = Web 可消费的参数"（错：中间有 Unity C# 转换层） |
| 2 | "parameter 字段的值都是参数名"（错：empty 是哨兵） |
| 3 | "模型名字母大小写敏感"（错：Windows 磁盘不敏感） |
| 4 | "同一 drawable 只有一行"（错：152 组有多行） |

### 防再犯规则

**R-A：判据必须做阴阳对照**
新增审计的判据，先拿一个**已知正确的样本**跑，必须是绿；
再拿一个**已知错误的样本**跑，必须是红。做不到就没有区分力。

**R-B：配对键必须验证唯一性**
按任何字段配对前，先统计该字段的重复率：
```python
keys = [row.get(key) for row in rows]
assert len(keys) == len(set(keys)), "配对键不唯一，不能做 1:1 配对"
```
不唯一就必须用复合键（如 `(model, id)`）或改成多对多比对。

**R-C：缺陷结论必须有"产品侧二次确认"**
审计报缺陷后，必须在**真实页面**用产品自己的出口验证一次：
- `ougen_8`：审计说 Param373 无出处 → 页面实测能拖 ⇒ 撤销结论
- `shengluyisi_5`：审计说绑错 → 按 id 复核 8/8 全对 ⇒ 撤销结论
- `buleisite_2`：审计说丢 17 行 → 查 ship_l2d_id 只有 3 个 ⇒ 撤销结论

**审计脚本的结论是"线索"，不是"判决"。**

---

## 四、本轮最终状态

```
代码        gallery_src/index.html 已回退，无残留改动
文档        AUDIT_source_driven（含更正）/ DIAG_ougen8_truth / DIAG_ougen8_movecamera_attempt
脚本        audit_source_driven.py 已修（按 id 配对）；其余 11 个审计脚本可复跑
结论        数据层 0 真缺陷；ougen_8 分屏可用（默认线在画布外，非 bug）
```

### 仍未决的唯一外部输入

`ougen_8` 游戏截图（idle8 默认态是否有分屏线）——
这决定"默认看不到线"是否符合游戏。代码侧已无法进一步判定。
