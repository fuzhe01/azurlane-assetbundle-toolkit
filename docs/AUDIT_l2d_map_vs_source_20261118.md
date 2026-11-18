# 全库审计：页面 `ship_l2d_map.json` 与真源 `ship_l2d.json` 的逐行比对

> **2026-11-18**。起因：`ougen_8` 的分屏参数页面用了 `Param373`（moc3 里猜的），
> 而真源配置表写的是 `MoveCamera`。用户追问「其它设置有没有可能也漏了」。
> 本文是 3900 行真源 × 4124 行页面产物的全量比对结果。

---

## 一、结论（先说结论）

| 项 | 结果 | 判定 |
|---|---|---|
| 真源行数 | 3900 | — |
| 页面行数 | 4124（153 模型） | 含 236 条派生行（非 1:1） |
| **LOST**（真源有、页面无） | **12** | 需逐条看 |
| **GAINED**（页面有、真源无） | **0** | ✅ 无凭空捏造 |
| `offset_x/y` 语义差异 | **0** | ✅ |
| `range` 语义差异 | **0** | ✅ |
| `parts_data` 语义差异 | **0** | ✅ |
| `start_value` 语义差异 | **0** | ✅ |
| `ignore_action` 语义差异 | **0** | ✅ |
| `parameter` 名差异 | 1955 | 其中 **300 条 moc3 里真实存在** |
| `revert` 差异 | 49 | 需逐条看 |

**核心判定：数据管线的字段搬运是干净的**（offset/range/parts/start/ignore 五项零差异）。
可疑的只有 `parameter` 和 `revert` 两处。

---

## 二、`parameter` 1955 条的定性：**全部不算缺陷**

### 2.1 分类

```
页面空 / 真源有   1955
真源空 / 页面有      0      ← 无凭空捏造
两边都有但不同        0      ← 无改名错误
```

### 2.2 这 1955 条里，moc3 是否真有该参数

```
moc3 有该参数  → 300 条   ← 唯一需要定性的
moc3 无该参数  → 1655 条  ← 页面丢弃是**正确**的（绑了也写不进 core）
```

### 2.3 那 300 条的定性：**全部是管线故意的规则**

管线 `scripts/build_ship_l2d_map.py:643-646`：

```python
if kind == 'action' and extra.get('param_was_action'):
    param = None     # 判为 action 时，原参数名（其实是动作名）不能当 param 导出
```

注释给的理由：**否则前端会照参数名去找 drawable（就是那个「点了没反应」的成因）**。

按 `kind` × `param_was_action` 分类这 300 条：

```
A. kind=action 且 param_was_action=True    300   ← 管线故意置空，正确
B. kind=action 但 param_was_action=False     0
C. kind≠action（真缺陷）                     0
```

⇒ **C 类 = 0，没有任何一条「该绑却没绑」的缺陷。**

### 2.4 但 A 类里有 33 条值得记录

这 33 条同时满足「真源有参数 + 有 offset（可拖动）+ 页面判为 action」：

```
xinzexi_3        TouchDrag1   touch_drag1   offx=125
xinzexi_3        TouchDrag2   touch_drag2   offx=300
qiye_9           TouchDrag3   touch_drag3   offy=150
guanghui_7       TouchDrag10  touch_drag10  offx=-150
guanghui_7       TouchDrag13  touch_drag13  offx=150
...
```

**它们的语义是**：真源这一行既绑了同名参数（`touch_drag1` 等驱动部件的参数），
**又**配了 `action_trigger.action = touch_drag1`（播同名动作）。

页面的处置是「只播动作，不驱动参数」。这是**有意的取舍**，
因为参数名与动作组名恰好同名时，若两边都做，前端会把同名参数当动作名去找 drawable ⇒ 点了没反应。

**风险点（留档，不算缺陷）**：如果某个模型真的靠这个参数做「拖动位移」，
那么「只播动作」会丢掉那部分位移。当前无证据表明存在这种情况，
若将来有人报「某模型拖动没反应」，先查这张表（`.diag/audit_param_verdict.json`）。

---

## 三、`revert` 49 条：待查

```
两侧都有、关键字段不同 : revert 49
```

`revert` 是「松手后多久回弹」的毫秒数。49 条不一致可能是：
- 真源 `revert:""`（空）vs 页面 `revert:-1`（不回弹）—— 语义等价，非缺陷
- 真源 `revert:100` vs 页面 `revert:-1` —— **语义相反**，真缺陷

**本轮未定性**，需逐条看。列为待办。

---

## 四、LOST 12 条：待查

```
id=3060722  skin=306072  draw=TouchIdle1   param=Paramtouch_idle1
id=3070758  skin=307075  draw=ParamDragX1  param=ParamDragX1
id=3070759  skin=307075  draw=ParamDragY1  param=ParamDragY1
id=6030612  skin=603061  draw=TouchDrag2   param=touch_drag2
id=20138114 skin=101170  draw=（空）        param=ParamBodyAngleX
id=20138115 skin=101170  draw=（空）        param=ParamBodyAngleY
...
```

两种可能：
1. 该 skin 对应的模型不在画廊里（未导出 / 无 L2D 资源）⇒ 非缺陷
2. 分组建模型时被漏掉 ⇒ 真缺陷

**本轮未定性**，列为待办。

---

## 五、这次审计回答了什么、没回答什么

### ✅ 已经能确认的

```
1. 管线没有「凭空捏造」——GAINED = 0
2. 决定交互行为的五个字段（offset/range/parts/start/ignore）**零差异**
3. parameter 名的 1955 条差异，**全部**可由两条已知规则解释：
     · moc3 里没这个参数（1655 条，正确丢弃）
     · 判为 action 时故意不绑参数（300 条，防「点了没反应」）
4. 页面没有把任何一行绑到错误的名字上（两边都有但不同 = 0）
```

### ⚠️ 这次审计**不能**发现的（ougen_8 就属于这一类）

```
ougen_8 的错**不在数据管线**，而在**语义判断**：
    真源行 TouchDrag20 → MoveCamera          ← 管线正确导出了 offset/range
    页面 COSTUME_DRAG 手写配置 → Param373    ← 前端硬编码，不来自管线
```

⇒ **`COSTUME_DRAG` 是一张前端手写表，不经过数据管线，所以任何管线的审计都看不见它。**

这才是「为什么读遍真源还会漏」的真正机制：
- 数据管线有审计（本文就是）
- **前端手写配置没有审计**

---

## 六、下一步该审计的地方（按风险排序）

| # | 目标 | 为什么 | 方法 |
|---|---|---|---|
| 1 | **`COSTUME_DRAG` 表**（`index.html:2368` 起） | `ougen_8` 就栽在这里。手写、无真源对照 | 逐项核每个 `id` 是否为该皮肤真源行里的 `parameter` |
| 2 | `revert` 49 条 | 可能是语义相反 | 逐条比空值 vs -1 vs 正数 |
| 3 | LOST 12 条 | 可能漏模型 | 核 skin→模型映射 |
| 4 | 其它前端手写表（`COSTUME_LINK` / 状态开关等） | 同类风险 | 先列出所有手写常量表，再逐个找真源出处 |

**审计脚本**（本轮新增，可复跑）：
```
scripts/diag/audit_l2d_map_vs_source.py       # v1 粗比（有格式噪声，勿单独用）
scripts/diag/audit_l2d_map_vs_source2.py      # v2 归一化比对 ← 主脚本
scripts/diag/audit_param_missing.py           # param 差异全量分类
scripts/diag/audit_param_missing_moc3.py      # 对照 moc3 判真伪（含 empty 哨兵修正）
scripts/diag/audit_param_verdict.py           # 按 kind × param_was_action 定性
```

⚠️ **本轮踩的坑**：`audit_param_missing_moc3.py` 第一版把真源哨兵值 `"empty"`
当成了参数名，导致「真缺陷 1826 条」的假数字（其中 `feiteliekaer_4` 一个模型 86 条全是它）。
修正后真实值 300。**凡是拿真源字段做判据，先确认它的哨兵值集合。**
