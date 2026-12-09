# Live2D 回归 FAIL 成因分析

> 由 `scripts/diag/analyze_regress_fails.py` 自动生成。
> 基线：PASS 103 / FAIL 15 / SKIP 378（136 个画廊模型）

## 为什么必须先分类再修

15 个 FAIL 来自三种完全不同的原因，修法相反：

| 类别 | 特征 | 修法 |
|---|---|---|
| **A. 生成器 bug** | 真源同 draw 多行，生成器只保留最后一行 | 修 `build_l2d_behavior.py` 聚合并发 |
| **B. 页面写不进** | `v0==v1==0`（点击完全无效） | 查 `_initOvHold` / `stateApply` 优先级 |
| **C. 期望值语义错** | `v1` 有值但 ≠ `exp` | 修判据（真源 target 与实际写入语义不符） |

**不分类就逐个修 = 重蹈「逐个 Live2D 逐个问题修」的覆辙。**

## A. 生成器 bug：真源同 draw 多行未聚合（2 条）

真源同一 (skin, draw) 有多行，生成器只保留了最后一行 ⇒ 丢了前面的 param。

| 模型 | draw | param | v0→v1 | exp | 真源行数 | 真源 param | behavior toggles |
|---|---|---|---|---|---|---|---|
| `buleisite_2` | `TouchDrag1` | `touch_drag1` | 0→0 | 1 | 2 | `touch_drag1`, `touch_drag1` | touch_drag1=1 |
| `qiershazhi_2` | `TouchDrag9` | `touch_drag9` | 0→0 | 1 | 2 | `touch_drag9`, `touch_drag3` | touch_drag9=1 |

## B. 页面写不进：点击完全无效（10 条）

`v0==v1==0`：点击后参数没变。可能是 `_initOvHold` 优先级覆盖，或该区的 `_on` 未建立。

| 模型 | draw | param | v0→v1 | exp | 真源行数 | 真源 param | behavior toggles |
|---|---|---|---|---|---|---|---|
| `aijier_4` | `TouchDrag1` | `jlkg3` | 0→0 | 10 | 2 | `touch_drag1`, `jlkg3` | touch_drag1=10, jlkg3=10 |
| `aijier_4` | `TouchDrag8` | `touch_drag8` | 0→0 | 1 | 1 | `touch_drag8` | touch_drag8=1 |
| `beianpudunii_2` | `TouchDrag1` | `touch_drag1` | 0→0 | 1 | 0 |  | touch_drag1=1 |
| `fulici_2` | `TouchDrag1` | `touch_drag1` | 0→0 | 1 | 1 | `touch_drag1` | touch_drag1=1 |
| `fulici_2` | `TouchDrag2` | `touch_drag2` | 0→0 | 1 | 1 | `touch_drag2` | touch_drag2=1 |
| `guanghui_9` | `TouchDrag2` | `touch_drag2` | 0→0 | 1 | 1 | `touch_drag2` | touch_drag2=1 |
| `liekexingdunii_2` | `TouchDrag1` | `touch_drag1` | 0→0 | 1 | 0 |  | touch_drag1=1 |
| `liekexingdunii_2` | `TouchDrag2` | `touch_drag2` | 0→0 | 1 | 0 |  | touch_drag2=1 |
| `liekexingdunii_2` | `TouchDrag3` | `touch_drag3` | 0→0 | 1 | 0 |  | touch_drag3=1 |
| `suweiaitongmeng_2` | `TouchDrag1` | `touch_drag1` | 0→0 | 1 | 1 | `touch_drag1` | touch_drag1=1 |

## C. 期望值语义错：有值但不等（3 条）

`v1≠0` 但 `≠exp`：点击生效了，但真源 target 与实际写入语义不符（如 offValue 不是 range[0]）。

| 模型 | draw | param | v0→v1 | exp | 真源行数 | 真源 param | behavior toggles |
|---|---|---|---|---|---|---|---|
| `aersasi_3` | `TouchDrag6` | `touch_drag4` | 1→0 | 1 | 1 | `touch_drag4` | touch_drag4=1 |
| `suweiaitongmeng_2` | `TouchDrag5` | `touch_drag5` | 0→1 | 30 | 1 | `touch_drag5` | touch_drag5=30 |
| `z13_2` | `TouchIdle18` | `Paramtouch_idle18` | 1→0 | 1 | 1 | `Paramtouch_idle18` | Paramtouch_idle18=1 |

