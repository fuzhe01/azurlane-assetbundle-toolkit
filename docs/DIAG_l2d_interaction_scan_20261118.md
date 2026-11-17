# DIAG_l2d 互动配置横向对账 + 渲染异常静态扫描 2026-11-18

> 两个**离线**扫描器的说明与首次全库结果。
> 都是零浏览器依赖、3 秒扫完全库，已接入 `run_live2d_regression.py`。

---

## 一、为什么做这两个扫描器

用户原话：「互动存在的问题都是一个个角色 live2d 上分散的小问题，很难全部解决」。

实际情况是：**有一部分"分散的小问题"其实是可批量枚举的配置层缺陷**，
它们不需要开浏览器、不需要人眼比对，只要把三份数据对账就能数清。
本轮的贡献就是把它们从"234 个模型逐个排查"变成"两张有边界的清单"。

---

## 二、`l2d_interaction_scan.py` — 互动配置三方对账

数据源：`ship_l2d_map.json`（真源 `ship_l2d` 表）× `moc3_params.json` × `model3.json`

### 首次全库结果（3962 行 / 153 个可解析模型）

| 分类 | 行数 | 模型数 | 性质 |
|---|---|---|---|
| **A1 动作组缺失** | **3** | 3 | 🔴 真缺陷：`startMotion` 静默失败 |
| **A3 死区**（动作与参数皆无） | **14** | 8 | 🔴 真缺陷：点了完全没反应 |
| A2 参数名写不进 moc3 | 207 | 26 | ⚪ 见下：**游戏侧同样失效** |
| Z0 磁盘无 model3 | 162 | 9 | ⚪ 源包已删，不可恢复 |

**真缺陷合计 17 行 / 11 个模型。**

### A2 为什么不是缺陷（有反汇编依据）

`Live2dChar.GetCubismParameter` 反汇编（`scripts/diag/il2cpp_api.py disasm Live2dChar GetCubismParameter`）：
```
0x3b839ca  mov rdi, rbx        ; 参数对象
0x3b839d7  mov rsi, r15        ; 查询名
0x3b839da  xor edx, edx        ; ← StringComparison.Ordinal（精确匹配）
0x3b839dc  call 0x5bca04f      ; string.Equals(a, b, Ordinal)
```
游戏侧用**逐字节精确匹配**，不做大小写归一、不补 `Param` 前缀。实证：
```
baifeng_2    moc3 里只有 Paramtouch_idle1..20，数据要写 touchIdle1   → 游戏也查不到
rangbaer_5   moc3 里没有 Paramtouch_*，只有 TouchIdle1wy1..10        → 12 行全部失效
```
⇒ **这 207 行是游戏数据里本就失效的字段**，我们照实还原是正确的。
**强行做名字归一化会偏离游戏**（那 64 条"可救"的 `touchIdleN → Paramtouch_idleN` 在游戏里也失效）。

### A1 / A3 的 17 行清单

```
A1 动作组缺失（3）
  feiteliedadi_3  TouchDrag12 → touch_idle12   （模型无此组）
  shuixinghao_2   TouchIdle21 → touch_idle21   （模型无此组）
  tianlangxing_5  TouchDrag10 → touch_drag10   （模型无此组）

A3 死区（14，其中 jianye_4 两条最值得看）
  jianye_4        ParanShoulderLStretch   ← 源表笔误，moc3 里是 ParamShoulderLStretch（仅差 m→n）
  jianye_4        ParanShoulderRStretch   ← 同上
  fengyun_4       touchX / touchY
  mojiaduoer_4    TouchDrag12~15（circle 型）
  sailimiye_2     TouchDrag1（circle）、Paramtouch_idle54
  jinluhao_3      ny1
  feiteliekaer_4  touch_drag29
  baifeng_2       TouchIdle19
  shuixinghao_2   TouchIdle21
```
`jianye_4` 的笔误已在源表核实：`ship_l2d.json` 第 3190143/3190144 行确为 `ParanShoulder*Stretch`。
**修它 = 偏离游戏；不修 = 忠于游戏。这是需要拍板的取舍，不是 bug 修复。**

---

## 三、`scan_render_anomaly.py` — 渲染异常静态扫描（R1/R2/R3）

### 首次全库结果

| 分类 | 行数 | 模型数 | 说明 |
|---|---|---|---|
| R1a 超界遮挡（G-31 口径） | 13 | 10 | `ignore_action=1` + `mode=1` + `start!=0` |
| R1b 同族观察（全量） | 1630 | 114 | `ignore_action=1` 且有参数名 |
| R2i 参数名仅归一化可中 | 64 | 5 | 游戏侧 Ordinal 亦失效 → 不计缺陷 |
| **R2d-dead 真死区** | **12** | 6 | ★ 既无动作、参数也无效 |
| R2d-act 参数无效但有动作 | 131 | 19 | 点了会播动作，仅参数状态不生效 |
| **R3 动作组缺失** | **3** | 3 | `startMotion` 静默失败 |
| Z0 磁盘无 model3 | 162 | 9 | 源包已删 |

**真缺陷 = R2d-dead(12) + R3(3) = 15 行。**

### R2d 的关键区分（这是本轮修正的一处口径）

第一版把 143 行全算"真缺陷"，但其中 **131 行有可播的 action** ——
点了会播动作，只是"参数状态"不生效。这与「既无动作又无参数」的死区不是一回事。
分开之后真缺陷从 143 降到 12，**误报率 92%**。
⇒ 任何"参数无效"类统计，必须同时看该行是否有可播动作。

---

## 四、接入回归（关键：用基线而非恒红）

两个扫描器都有已知真缺陷（17 / 15），若直接接入回归会**永久报红**——
那是噪声，不是新缺陷，会让人习惯性忽略。

做法：加 `--baseline N`（也支持 `BASELINE` 环境变量），**只有超过基线才非零退出**。
```python
# run_live2d_regression.py 新增两层
('附加 互动对账','l2d_interaction_scan.py', {'BASELINE':'17'},  True),
('附加 渲染静态','scan_render_anomaly.py',   {'BASELINE':'15'},  True),
```

### 验收（含阴性对照，缺一不可）
```
BASELINE=17  l2d_interaction_scan.py  → exit 0        ✅
BASELINE=15  scan_render_anomaly.py   → exit 0        ✅
BASELINE=1   scan_render_anomaly.py   → exit 14       ✅ 阴性对照：压低基线必须拦截
BASELINE=3   scan_render_anomaly.py   → exit 12       ✅
```
⇒ 判据有区分力（能因一个自变量翻转），不是恒绿。

---

## 五、用法

```bash
py -3 scripts/diag/l2d_interaction_scan.py                    # 汇总
py -3 scripts/diag/l2d_interaction_scan.py --model baifeng_2 --verbose
py -3 scripts/diag/l2d_interaction_scan.py --json out.json

py -3 scripts/diag/scan_render_anomaly.py                     # 汇总
py -3 scripts/diag/scan_render_anomaly.py --verbose           # 含 R1a/R2i 明细
py -3 scripts/diag/scan_render_anomaly.py --baseline 15       # 回归模式
```

---

## 六、明确没做的（如实标注）

```
· R2（异常几何）离线做不了 —— moc3_drawables.json 只存计数（drawables/parameters/parts/deformers），
  不存顶点。要判"超界件"必须开浏览器读 getDrawableVertexPositions。
· R3（异常遮挡）同理，必须要有画面。
· 上面两项本轮尝试过浏览器版，但因相位漂移/坐标系换算反复出错，
  结论不可用，留档在 docs/DIAG_feiteliekaer_4_ghost_20261118.md。
```
