---
name: live2d-motion-extraction-audit
name_en: Live2D Motion Extraction Audit
name_zh: Live2D 动作提取完整性与保真审计
description: Integrity and fidelity audit for re-exporting Live2D motions from Unity AssetBundles (AnimationClip to motion3.json). Covers enumerating all three clip containers (m_StreamedClip / m_DenseClip / m_ConstantClip) with a binding-count assertion, constant-curve emission checks against moc3 defaults with audio-driven exemptions, unfalsifiable-anchor tests for key field layout, diffing against an external authoritative motion3.json baseline with ceiling-calibrated thresholds, and an env-switch plus byte-identical control-group protocol for removing legacy guardrails. Use when extracting or re-exporting Live2D motion data, when curves go missing, or when users report parts moving independently, unnatural transitions, jittering limbs, wrong easing. Trigger words include motion3.json audit, ConstantClip, genericBindings, bezier control point, tangent field layout, guardrail removal. Not for browser runtime playback (live2d-web-runtime-integration) or static painting restoration (unity-assetbundle-painting-restore).
description_en: Integrity and fidelity audit for re-exporting Live2D motions from Unity AssetBundles (AnimationClip to motion3.json), covering three-container curve enumeration, constant-curve decisions, field-layout anchor tests, authoritative baseline diffing, and byte-identical control-group guardrail removal.
description_zh: 从 Unity AssetBundle 重导 Live2D 动作（AnimationClip → motion3.json）时的完整性与保真审计流程。覆盖三容器曲线枚举（m_StreamedClip / m_DenseClip / m_ConstantClip，只读 streamed 会丢 60%+ 绑定）+ 绑定数求和断言、定值曲线可否补入（逐条比 moc3 默认值，音频驱动参数一律豁免）、键记录字段布局的不可钻空子锚点自证（附两个已被推翻的无效判据）、外部权威 motion3.json 基准比对与天花板校准阈值、以及拆历史护栏的 env 开关 + 逐字节对照组协议。当需要重导/校验 Live2D 动作数据、或用户反馈"部件各动各的/过渡像刚学建模的/小臂乱摆/动作太快/曲线少了/像抽一帧"时使用。触发词：Live2D 动作重导、motion3.json 审计、AnimationClip 丢曲线、ConstantClip、DenseClip、genericBindings、贝塞尔控制点、切线字段、参考版比对、拆护栏、A/B 逐字节、空壳动作。不适用：网页侧运行时播放集成（live2d-web-runtime-integration）、静态立绘/Spine 还原（unity-assetbundle-painting-restore）、通用管线安全落地方法论（safe-pipeline-fix-targeted-rerun，本技能第 5 步是它在动作数据场景的特化）。
version: 1.3.7
argument-hint: Point at the model/motion output directory and the clips to audit
argument-hint-en: Point at the model/motion output directory and the clips to audit
argument-hint-zh: 给出模型/动作产物目录与要审计的 clip 名
user-invocable: true
---

# Live2D 动作提取完整性与保真审计

## Overview

从 Unity AssetBundle 反解 Live2D 动作时，**完整性**和**保真**是两个独立失败面，判据完全不同，必须分开审计：

- **完整性**：这个 clip 的绑定里，我该导出的曲线有没有一条都不少？（少曲线的典型症状是"部件回不到静止位、各动各的"）
- **保真**：导出的曲线，关键帧和插值形状是否还原了源数据的意图？（形状错的典型症状是"乱摆/抽一帧/像刚学建模的人做的"）

顺序不能颠倒：先做完整性，因为丢曲线会让所有保真比对的分母都错；再做保真，因为曲线齐了才能判定"剩余差异是不是天花板"。

## 适用判断

- 从游戏 Unity 包重导 `.motion3.json`，或用户反馈"动作少了 / 不动 / 乱动 / 过渡不自然 / 太快" → 用本流程
- 只是网页里动作播不出来、点击不触发、idle 冻结 → 走 `live2d-web-runtime-integration`（运行时侧）
- 已经拿到官方原始 `.motion3.json`（不必反解）→ 不需要本流程，直接核对文件

## 第 1 步：完整性——三容器必须枚举 + 绑定数求和断言

Unity `AnimationClip` 把曲线**分装在三个容器**里，只读 `m_StreamedClip` 是最常见的系统性丢数据来源：

| 容器 | 内容 | 取数量字段 |
|---|---|---|
| `m_StreamedClip` | 多关键帧动画曲线（packed uint32 流） | `.curveCount` |
| `m_DenseClip` | 等间隔采样曲线 | `.m_CurveCount` |
| `m_ConstantClip` | 整段保持定值的曲线 | `len(.data)` |

**硬断言（每个 clip 都跑，不过就报错，绝不静默继续）**：

```
streamed.curveCount + dense.m_CurveCount + len(constant.data) == len(genericBindings)
```

三条曲线的字节布局与索引偏移推导见 [reference.md](reference.md) §1。关键点：`m_ClipBindingConstant.genericBindings` 的**分段顺序 = [streamed][dense][constant]**，所以定值曲线的目标名要从下标 `streamed.curveCount + dense.m_CurveCount` 开始数（实测某样本 `98 + 0 + 180 = 278`，且三段的绑定名零冲突）。

**定值曲线不是惰性的**：Cubism 只对"本 clip 有曲线的"参数施加权重，缺曲线的参数在切换动作时**停在上一个动作留下的值上**。于是被交互动作（`touch_*` 类）动过的手臂/身体参数，在回到 `idle` 时没有任何曲线把它写回静止位 → 观感就是"部件错位、各动各的"。丢弃前必须量化影响：某样本只读 streamed 时 `idle` 只导出 98/278 条，整模型 104 个动作曲线总数 9441 → 补全后 29945（丢 68%）。

⚠️ 该样本 dense 曲线数为 0，**不代表通用**：遇到 `dense.m_CurveCount > 0` 而管线没解 dense 时，必须显式告警并报数，不得当成 0 略过。

## 第 2 步：定值曲线可否补入——两级判定

补定值曲线本身有风险（可能把参数钉死在错误值上），所以逐条判：

1. **与 moc3 默认值比对**。从运行时导出全参数 `(min, max, default)` 表（Cubism Core 的 `getParameterMinimumValue / getParameterMaximumValue / getParameterDefaultValue`，CDP 片段见 reference.md §2），逐条比"定值 == 默认值"。实测某样本 **179/180 条等于默认值** → 补入无损且必要（作用正是复位）。
2. **例外清单来自组件清单，不靠猜**。不等默认值的那条必须单独审：查 bundle 里的 MonoBehaviour 组件清单，找出**所有由外部驱动的参数**并一律豁免。典型：口型 `ParamMouthOpenY` 的定值是 1，但游戏侧由 `CubismMouthController` + 音频输入组件驱动——补成常量会让嘴一直张着。同理 `ParamEyeLOpen/ROpen`（眨眼）、`ParamAngle*`/`ParamBreath`（若运行时挂了呼吸层）。

写进口径："补进来的每一条定值曲线，要么等于 moc3 默认值，要么在显式豁免清单里并写明驱动方"。豁免清单为 0 也要打印，否则下一位不知道你有没有查过。

## 第 3 步：字段布局自证——只认不可钻空子的锚点

StreamedClip 的每条键记录是 `index(int32) + 4×float`。**谁是值、谁是入/出切线**只能由数据自证，猜错一个字段，整段贝塞尔全飞。

✅ **唯一可用的锚点**：帧 `time ≈ -3.4e38`（`-FLT_MAX`）是 Unity 的**参考姿态帧**，它一帧合法写完全部曲线的静止值。取"参考姿态帧字段 X 的值"与"该曲线第一个真实键字段 X 的值"做**同字段一致率**。静止值应当等于起始值：

- 实测值字段 **98/98 命中**，斜率字段仅 **46/98** → 值字段钉死，其余两个为入/出切线。
- 用钉死后的三元组反算 Hermite，与已导出文件里的贝塞尔控制点应能**精确互推**（自洽旁证）。

❌ **两个已被推翻的无效判据，别再走**：

1. **"重建曲线越出参数合法量程"不能证伪字段解释**。Cubism 给参数赋值时本就钳进 `[min, max]`，游戏侧同样会越界再被钳——越界只说明"会被钳"，不说明"解错了"。
2. **在密集 plateau 键上用差分导数比切线无效**。游戏动作常有 1/60 秒间隔的等值键，此时 `dv ≈ 0`，差分斜率是噪声主导的垃圾数，拿它当"正确答案"会把对的解释判成错的。

补充：也别把"某个字段恒为 0"当判据——零字段能被任何候选解释平凡命中，是空判据。

⚠️ **字段解释自洽 ≠ 拿它算 Hermite 就保真**。Unity 密集键的切线字段本就不该直接当 Hermite 切线用（算出的控制点会飞出段外）。切线该不该用，交第 4 步的外部基准裁决。

### 补充（2026-10-16 实测）：第 3 个非值字段决定「段类型」，别只读两个切线

上面"其余两个为入/出切线"少算了一个——`index(int32) + 4×float` 里除 `value` 外有**三个**非值字段，
历史上只读了两条。**判据**（来自源侧字节本身，不是照抄参照给的答案）：

> 段 i（键 i → 键 i+1）是 **Stepped**（motion3 `type=2`）⟺ 键 i 的 **(c1, c2, c3) 三个非值字段同时 ≈ 0**。

等价性实测（与第 4 步的外部参照**逐段**对齐，不是抽样）：4 个 clip / **618 条曲线 0 误差**，且**漏判 0 次**
（只有少量"贝塞尔被误判成步进"，方向上安全）。

### 补充（2026-12-16 实测）：写 `type=2` 有两处判据，早退会让第二处「看起来没命中」

`extract_motions.py` 里有**两处**可能写 `type=2` 阶梯段，优先级不同：

| 位置 | 判据 | 何时生效 |
|---|---|---|
| `:462` | 段起点键 `(ins0, outs0, t3_0)` 三个浮点字段同时 ≈0（`STEP_EPS=1e-6`） | **最优先**，命中即 `continue` |
| `:534` | 多项式 `A·dt³` / `B·dt²` / `C` 三者皆 0（相对容差 `SEG_TOL`），内层 `abs(dv) > SEG_TOL*scale*dt` 才判阶梯 | **仅当 `:462` 未命中**才走 |

⚠️ **「第二处判据没命中」多半是早退造成的假象，不是判据失效**。`:472 if USE_LINEAR or by1 is None or clipped:`
写在 `:534` **之前**——`USE_LINEAR=True` 时所有段都到不了 `:534`。本项目 §670 记过一条
「阶梯判据为什么没命中」，真相就是这条早退（配方 B `USE_LINEAR=False` 后绕开）。
**排查顺序：先确认执行流真的走到了判据，再怀疑判据本身。**

全库基线（生产配方，判据读**产物载荷**不看状态标签）：18,986,119 段 /
线性 56.09% / 贝塞尔 24.24% / **阶梯 19.67%（3,734,421 段，242/266 模型）**；
「贝塞尔控制点退化成阶梯」的漏判候选 **0**。工具 `scripts/diag/audit_motion_segtype.py`。

**为什么必须查这条**：缺了 Stepped，状态选择器参数（多状态值如 `{0,0.3,0.4,0.5,0.7}`）会被线性插值
滑过作者从没写过的中间值，落进变体的交叉淡入淡出带 ⇒ 部件"虚影/半透明/手势做错"。这类故障的
**键时间与参照完全一致、第 1/2/3 步的审计全绿**，第 4 步的"偏差>0.5 占比"也被贝塞尔天花板主导而
**对它不敏感** ⇒ **判定必须落到「逐段类型对齐」**，不能只看关键帧值或总偏差。

⚠️ 旧结论更正：曾有"阶跃性未必能从 Unity 侧推出"的判定（本项目 §26 item 4）。它被**多读一个字段**推翻，
本技能第 3 步的"只读两个切线"就是那条误判的来源——**字段数本身要先数对**。

## 第 4 步：外部权威基准——找、比、按天花板校准阈值

**触发条件**：本地推断穷尽（第 3 步之后仍有"该不该贝塞尔"这类两难）且**手上没有任何权威数据文件** → 向用户要游戏内实录或参考查看器的录屏。真实成本账：本轮在此之前的两次根因误判都靠本地推演收场，全部作废。

### 4.0 基准自审（**最容易被跳过、代价最大的一步**）

**任何「拿 A 当 gt 判 B」的比对，先独立证明 A 自己忠实，再用于裁决。**

真实事故（2026-10-25~27，两次裁决方向 180° 反）：把第三方参考查看器的 `motion3.json` 当真值，
判出「F 组更忠实、E 组在过度插值」。而那个参考库本身就是**有损降级版** —— 它把 Unity 的
smoothstep 段统一写成 `type=0` Linear。于是「也降级成 Linear」的 F 组自动高分（99.75%），
「忠实还原曲率」的 E 组被判成不一致（62.98%）。

改用**源包 `m_StreamedClip` 的三次多项式**作真值后结论完全反转：

| 组 | 采样点 | 平均偏差 | 最大偏差 | 超 0.5 曲线 |
|---|---|---|---|---|
| **E（忠实还原多项式）** | 181961 | **2.68786e-07** | 3.67162e-05 | **0** |
| F（零切线贝塞尔→Linear） | 181961 | 0.294278 | 8.65986 | 1359 |
| 官方参考导出 | 181961 | 0.289905 | 8.65985 | 1353 |

**F 与官方偏差几乎逐位相同 ⇒ 它们是同一类降级产物，不能互为真值。**

**基准自审的做法**：不拿「另一个导出」当基准，直接回源。Unity 键 = `(index, v, inSlope, outSlope)`，
段内真值是 `τ = t − t_起点键` 的三次多项式 `v(τ) = Aτ³ + Bτ² + Cτ + D`；在段内多个点（至少 frac = 1/8, 1/4, 3/8, 1/2, 3/4）求值，
与待判组逐点比。参考实现：`scripts/diag/l2d_poly_truth_verdict.py`。

**一段原始字节就足够定性**（该样本 `benningdun_2/wedding` → `ParamForearmRAngleY8`，
起点键 `A=725.46875 B=-435.28128 C=0 D=-0.017`，段 [0.0330, 0.4330]）：

| frac | 多项式真值 | 官方线性 | 差 |
|---|---|---|---|
| 0.250 | **-3.644344** | **-5.820750** | **+2.176**（最大分歧） |
| 0.500 | -11.624501 | -11.624500 | -0.000001（**对称恒等点**） |

`B/dt²=3` 且 `A/dt³=-2` ⇒ 该多项式就是 smoothstep。官方 Linear 丢了曲率；
**段中点恒等**正说明「拿段中点做判据」看不见这件事（见下方空判据）。

### 4.1 比对项，按重要性排序（前三项必须 100%，否则不是"精度差异"而是解析 bug）

1. 动作组集合 —— 参考有我们没有 = 漏登记
2. 曲线 `Id` 集合 —— 少了就是丢曲线（回到第 1 步）
3. 关键帧时间与值 —— 逐条必须一致，不一致 = 解析错位
4. 逐曲线采样偏差 —— **必须按运行时真实语义求值**（如 `Meta.AreBeziersRestricted` 决定贝塞尔走朴素参数化还是解出横向控制点），否则你在拿自己的错误求值判自己对
5. 段类型分布（linear / bezier / stepped 三方对比）—— **只作描述，不作裁决**（见下方）

**⚠️ 「段类型一致率」不是保真指标**：它衡量的是**写法偏好**，不是曲线形状。smoothstep 与 Linear
在段中点、段两端恒等，只在 1/4 点分歧 —— 必须逐点求值才能看见差异。用它当裁决依据会得出与真实保真度无关的排名。

### 4.2 阈值按实测天花板校准，不要拍脑袋

本轮把 WARN 线从直觉的 5% 改成实测可达上限对应的 12%（实测落 3.8%~9.6%）。两个已被证伪的「天花板」：

- ~~"阶梯段缺失"不是缺陷~~ —— 仍成立（参考版 1070 条阶梯段里 1067 条两端值相同），但**不要用它解释偏差**
- ~~"源数据里的 1 帧硬翻"不是我们的偏差~~ —— 仍成立（游戏也做这一下）
- **✅ 已推翻：「贝塞尔控制点推不出来就是天花板」**。旧结论是「四种候选切线公式拟合参考控制点，最高命中 16.7%，所以是天花板，别再攻」。它错在**目标是参考库的控制点，而参考库已被降级**。改以源包多项式为准后，**系数挂在段起点键上，c1/c2 双 100.00% 精确可复现**（τ = t − 起点时间）：
  ```
  m0 = C ,  m1 = 3A·dt² + 2B·dt + C
  c1y = v0 + m0·dt/3 ,  c2y = v1 − m1·dt/3
  ```
  ❌ 已证伪的两种口径：终点键系数（c1 74.15% / c2 74.64%，几何偏差最高 2e10）、
  `c2y = v1 − C(终点键)·dt/3`（91.32%）。**这一项现在可攻，而且已经攻下，别再当天花板。**

### 4.3 「贴弦贝塞尔 = 线性」的等价判据（读别人产物时必用）

第三方产物的贝塞尔控制点常「恰好贴在弦的 1/3、2/3 处」，数学上精确等价于线性。判：

```
|c1y − (v0 + (v1−v0)/3)| ≤ tol  且  |c2y − (v0 + 2(v1−v0)/3)| ≤ tol
```
（对零切线的 smoothstep 则是 `c1y=v0, c2y=v1` —— **两者必须分开判**，混一起就会把 smoothstep 误判成 Linear，
这正是 F 组降级器干的事。）实测例（`benningdun_2/idle/Circulation5`）：
```
E   : Linear [0, 0, 0, 4.983, 1.661]
OFF : Bezier [0, 0, 1, 1.661, 0.554, 3.322, 1.107, 4.983, 1.661]
      0.554 = 1.661/3 ,  1.107 = 2×1.661/3 ,  3.322 = 2×4.983/3   ⇒ 精确等价线性
```

### 4.4 判据自标定（写任何审计工具前必做，见 `docs/WORKFLOWS.md` WF-43）

| # | 闸门 | 为什么 |
|---|---|---|
| 1 | **恒等检测**：构造已知不同的一对样本，必须判红 | 防判据退化成恒等式 |
| 2 | **检查集大小**：PASS 必须打印 `checked=N`，N=0 报 `NO_DISCRIMINATION` | 防单向判据空转 |
| 3 | **双向覆盖**：A→B 与 B→A 各自建桶报数 | 单向判据只证明一个方向 |
| 4 | **基准自审**：见 4.0 | 基准错则结论 180° 反 |

### 4.5 「某组尚未换入 / 尚未部署」是必须被证伪的任务前提（**别先动手覆盖**）

任务清单里出现「把 X 组换入生产」「生产还是旧版」时，**第一步不是跑换入脚本，而是做一次
全量文件级对账**。实测（2026-10-27）：清单写着「E 组尚未换入」，而
`Output/Live2D/` 与 `Output/_ab/E/` **367/367 个 `motion3.json` md5 逐字节相同** ——
换入早已完成。若照清单执行，会拿一个未必更对的版本把已正确的产物覆盖掉。

- **判据只能用文件内容，不能用 mtime**：硬链换入不改 mtime（同 inode），
  `Output/Live2D/..home.motion3.json` 的 mtime 比源目录 `_ab/E` 还早，看时间戳会得出反向结论。
- **三档递进**：① 逐文件 md5（`diff=0 且 only=0`）→ ② 曲线 `Id` 集合 → ③ 逐点采样偏差。
  前两档不过就别看第三档。
- **纯本地就够，别联网**：各组产物在 `Output/_ab/*`、生产在 `Output/Live2D/`、
  官方库在 `D:\Azur Lane Assets\Output\Live2D\`，`json.load` 10 秒跑完全量。
  走 HTTP 的长尾会与「服务器在不在线」耦合，诊断结论不可信。

### 4.6 复用共享求值器时的 API 陷阱（会静默产出虚假偏差）

正本求值器 `l2d_motion_fidelity_audit.py`：

1. `Curve.__init__(self, segs)` **只收一个参数** —— `Curve(segs, fadeIn, fadeOut)` 直接 TypeError。
2. **没有 `.t0` / `.t1` 属性** —— 时间范围自己取 `segs[0][1]` 与 `segs[-1][3]`；
   且记住 `parse_segments` 返回序 `(T,t0,v0,t1,v1,c1v,c2v)` ⇒ **`t1=b[3]`、`v1=b[4]`，索引写反不报错**。
3. **两条曲线长度不等时必须采样公共交集 `[max(t0), min(t1)]`** —— 否则 `Curve.at(t)`
   对越界点钳到末值，把「比长度」混进「比形状」（官方导出会做关键帧简化而更短）。

⚠️ **手写 Segments 段长表前必须先与正本对拍**：正本 `SEG_LEN={0:3,1:7,2:3,3:3}` 是
「类型码之后」的长度，`extract_motions.py` 自产表是 `{0:2,1:7,2:1,3:3}`，两套不可混用。
把 Bezier 段长写成 7（应为类型码后 6 个数）会切片错位并产出误导结论。


### 补充（2026-10-30，§196 修订）：精确配对只取得临时 A/B 资格，不等于可换入

同模型参考库的 motion3 可用于定位缓动差异，但**精确配对、零曲线偏差都不证明适配本地 moc3**。
`touch_idle18` 的参考文件在 2–3 秒造成严重腿/髋错位，旧反解版反而正常；即使它与参考源逐曲线一致，
仍必须判换入失败。参考文件只能先放临时模型，逐 clip、逐关键时段走真实入口验收；
任何一条错位都整批退回，不能用其他 clip 的收益外推。

获准换入后才检查目标 `st_nlink==1`、备份 before sha256、复制并断言 after sha256，
再复跑真实入口、互动链与点击回归。`paired=closest` 只能用于分析，更不能当替换源。
A/B 必须等 `currentGroup==clip` 后才计时，否则“参考版尚未起播”会被误判成“原版更慢”。
原版本身的黑屏、出画和快速镜头不属于解析 bug；但明显错位不是“官方镜头”，不得用这句掩护。
手工原版会被下一次 Unity 重导覆盖，交接必须写明恢复方式或正式接入同版本参考源。

若 `l2d_motion_audit` 已证明源/盘绑定与时长一致，且环境层、snap 钉值、硬切、可推前置状态链
逐层关闭都不改变异常姿态，本地证据已耗尽。此时不要再提出新的本地根因，也不要拿 closest
参考文件硬比；向用户要**游戏内同动作、同时段**录屏/截图作为外部基准，再决定是否继续。

## 第 5 步：拆历史护栏——env 开关 + 逐字节对照组

历史护栏（如"控制点纵向偏出 3.0 就把该段降级成线性"）常常在**掩盖另一个格式错误**，而不是在做优化。看到"护栏牺牲了 48% 的段"就直接拆，是本轮第二大坑。安全拆法：

1. **加 env 开关，默认保持旧行为**——保证不带任何 env 的一跑能复现现产出。开关示例：`MOTION_BEZIER_CLIP`（阈值）、`MOTION_ABSOLUTE_CP`（按规范写绝对坐标控制点）、`MOTION_LINEAR`（强制线性）、`MOTION_EMIT_CONST`（补定值曲线）、以及一个输出目录开关把产物写到临时目录。
2. **临时目录分别跑对照组与实验组**，绝不直接写正式产物目录。
3. **对照组必须与现产出逐字节一致**（实测 104/104 文件 sha256 全等）。不一致说明有别的改动混进来了，本次 A/B 作废，先清理变量再来。
4. **逐曲线采样算偏差分布**再判收益。实测拆掉阈值护栏后 **63% 曲线偏差 > 0.15、最甚 205 个参数单位** → 立即回退，不得全量换入。
5. 结论口径固定为三选一：**收益为正**（可换入）／**收益为负**（回退，且去查它在掩盖什么）／**收益不可判**（判据本身有缺陷，回第 3/4 步补判据）。

通用的"定位受影响子集 → 证零回退 → 备份换入"流程见 `safe-pipeline-fix-targeted-rerun`，本步只补动作数据特有的偏差度量。

## 第 6 步：结论归档与交接口径

审计产出必须四分类，**每类分开写，混在一起下一位就会去攻天花板**：

1. **根因（已修）** —— 附修前/修后量化数字（某样本：偏差中位 1.376 → 0.0；92/98 条曲线偏差 > 0.5 → 11/278）。
2. **已排除假设** —— 逐条写"查过、判据是什么、为什么排除"，防止下一位重走。
3. **天花板** —— 明确"不是 bug，别再去攻"，并给出可达上限的百分比构成。⚠️ **写这一节前先确认基准是对的**：本轮曾把一个「有损参考导出」写进天花板，导致真正的可行项（贝塞尔系数还原）被误封三天。
4. **未决（交接）** —— 现象 + 已量化数据 + 候选修法（列 2~3 条，注明各自代价）。

⚠️ **交接命令里的 env 配方必须是"实际通过验收的那一条"**，不是"格式上更正确的那一条"。真实返工案例：交接文档写的是绝对坐标贝塞尔开关（符合 Cubism 规范但未过基准验收，对参考版偏差最甚 296），而实际换入并验收通过的是"关键帧 + 线性 + 补定值曲线"。按错的命令重跑 = 全量返工。

## Pitfalls

- **只查「控制点退化成阶梯」抓不到「丢失」形态（2026-12-16 阴性对照逼出）**：把 `:462` 判据改成 `if False:` 后，那批瞬切段退化成 `type=0` 线性"滑过"——**控制点根本不存在**，形态判据一律查不到，探针照样 PASS。实测单模型 `feiteliekaer_4`：type=2 从 **50081 掉到 5800**，形态判据仍绿。⇒ 段类型审计**必须双判据**：① 形态（贝塞尔实为阶梯）＋ ② **占比下限**（`--min-step-ratio`，从实测基线反推，丢了判据会让占比骤降从而变红）。判据 ① 只能证明「没有误分类」，不能证明「没有丢失」。
- **单行 JSON 禁用按行 grep（2026-12-16 实锤）**：`Output/gallery_v2/ship_l2d_map.json` 1.76 MB 但**全文只有 1 个换行**，`Select-String` / `grep -c` 永远只算 1 行 ⇒ 必误判「字段没导出」。跨 JSON 产物的字段统计一律 `json.load` + 遍历，禁用行工具。
- **`docs/TROUBLESHOOTING.md` 里混进 1 个 NUL 字节会让编辑工具把整份当二进制拒绝改**：症状是 `edit`/`apply_patch` 报 `binary file`，而 `Get-Content`/读取一切正常。定位 `[Array]::IndexOf(bytes, 0)` 后把该字节改回 `0x30`（`'0'`）即可，别重写整份文件。
- **「全库合计」不能当判据，必须逐个模型与官方基线对拍（2026-12-16 实锤）**：逐模型烘焙 ⇒ 每个模型只由自己的 clip 决定，不存在跨模型污染；但**合计占比**会把「源数据本来就是 0 阶梯」的模型摊进分母，看起来像判据在某个子集上失效。实测：我方 266 模型中 24 个阶梯为 0，全部是 `_hx`，而与 `third_party/siren/models/`（官方基线，8298 motion3，数量与产物一致）逐模型对拍后「官方有阶梯 / 我方为 0」= **0 例**、「官方为 0 / 我方有阶梯」= **0 例**，两批零阶梯模型集合 24=24 完全相等。⇒ 判据失效的唯一正确读法是「官方该模型 > 0 而我方 = 0」，不是「合计占比偏低」。⚠️ 对拍前先确认两批**文件数倍率**（我方常为官方 2 倍，`motion/` 与 `motions/` 硬链接镜像各算一遍），按比例比而不是按绝对值比。
- **只读 `m_StreamedClip`**：本技能针对的头号系统性错误，一次丢掉 60%+ 绑定，且症状（部件不复位）极易被误判成"插值不对"。
- **把定值曲线当惰性噪声丢掉**：它是切动作时的复位指令。
- **给音频/外部驱动参数补常量**：口型补成 1 = 嘴永久张开。豁免清单必须来自 MonoBehaviour 组件清单。
- **用无效判据自证**：越量程判据、密集 plateau 差分斜率判据、恒零字段判据——三者都会把正确解释判成错误。
- **护栏未验先拆 / 拆了就全量换入**：护栏可能在掩盖格式错误；跳过逐字节对照组 = 拿全量产物赌运气。
- **权威基准首选 `AssetStudioModCLI -m live2d`**（本地可复现，比社区录屏可靠）：`AssetStudioModCLI.exe <live2d bundle 文件> -m live2d -o <目录> --log-level warning`（合法值是 `warning` 不是 `warn`）。四物证判据：① `.moc3` 应**逐字节一致**（md5 全等，不一致才怀疑 moc3 抠取）；② `.physics3.json` 应**逐字段/逐值/组级一致**（文件大小差一两成通常只是浮点 JSON 格式位数，别当内容差异）；③ `.model3.json` 是运行时接线，**必须**有 `FileReferences.Physics`、`Groups` 含 `EyeBlink`/`LipSync`、真实 `HitAreas`——裸 reconstruct 常缺这三样，靠管线里 `fix_model3.py` 补（不动 moc3/physics3）；④ `motion3.json` 曲线数：rec 只出"该 clip 真动画到的参数"，AS 会给每个 moc3 参数都铺一条 ⇒ **仅凭数量定不了谁对**，要按绑定数 + 绑定集 vs moc3 参数集断言。配套工具 `scripts/diag/l2d_rec_vs_assetstudio_diff.py`。
- **别默认漏读的是 `m_DenseClip`**：碧蓝 Live2D（实测 aersasi_2 28 clip / ougen_8 55 clip）`m_DenseClip.m_CurveCount` **全部为 0**，动画数据在 **StreamedClip + ConstantClip**。所以曲线数差距优先怀疑两处：AS **铺全量参数** vs rec 只出真动画参数；以及 `extract_motions.py` **默认丢 `m_ConstantClip` 复位曲线**（`L2D_MOTION_EMIT_CONST=1` 才导出）。dense 是否真存在，先用 `scripts/diag/l2d_dense_audit.py`（只读）实测三容器曲线数，别直接动刀。
- **拿自己的求值器判自己的保真度**：采样求值必须复刻运行时语义（`AreBeziersRestricted` 等）。
- **把天花板当 bug 长期攻**：阶梯段、源数据硬翻这两项确实无收益。⚠️ **「贝塞尔控制点推不出来」已不在这一列**——它曾被误当天花板，实际是 100% 可还原（见第 4 步 4.2）。
- **拿「另一个导出」当基准**：第三方参考库 / 官方参考导出都可能是有损降级版。真值只在源包 `m_StreamedClip` 的多项式里。**基准自己要先被审。**
- **判据给出近 100% 一致率就当数据干净**：先构造一对已知不同的样本喂进去，必须判红，否则判据退化成恒等（例：段中点偏离对零切线 smoothstep **恒为 0**，因为 `0.125v0+0.375v0+0.375v1+0.125v1 ≡ 0.5(v0+v1)`）。
- **单向判据的空转 PASS**：只查 `Linear→Bezier` 方向的审计，遇到「已全写成 Bezier」的组会零违例 ⇒ 那是**检查集为空**，不是正确。PASS 行必须同时打 `checked=N`，N=0 报 `NO_DISCRIMINATION`。
- **两组独立数据给出同一个怪数**：先怀疑测量端（求值器/索引序），不是被测端。实测 E/F 两侧最大偏差都恰好 35.4、最差曲线同名 ⇒ Stepped 段取了 `v0` 而应取 `v1`（`type=3` InverseStepped）。
- **手写 motion3 求值器**：正本在 `scripts/diag/l2d_motion_fidelity_audit.py`。`SEG_LEN={0:3,1:7,2:3,3:3}`（**类型码之后**的数据长度），指针从 **2** 起，`type==1` 取 `seg[i+1:i+7]` 六个数且**返回序 `t1=b[3]、v1=b[4]`**（写反会让统计荒谬却不报错：56968 段只命中 111 段）。⚠️ `extract_motions.py` 自产 motion3 的段长表是 `{0:2,1:7,2:1,3:3}`，两套不可混用。
- **运行时扫描窗口不跟 clip 时长**：固定「前 5 秒」会让长动作（`mail` 的手掌消失在中后段）漏检。判据要打印实际覆盖窗口与截断 clip 数，截断数必须为 0。
- **阈值拍脑袋**：判据阈值要从实测可达上限反推，不要默认 5%。
- **本地一直猜而不要基准**：第 3 步之后仍两难就该向用户要实录，别连开第三条猜想。
- **"列表少了"往往是排序不是缺失**：动作组集合 104 vs 104 零差异，只因参考版按字母排而 bundle 里是乱序，主动作沉在下面。先比集合再谈缺失，前端排序即可，不要动数据。
- **无头验证偶发 `Execution context was destroyed`**：多为无头实例冲突的假失败，重跑一次再下结论（同批次探针已通过时尤其可疑）。
- **「文件级对账通过」放得过「曲线级缺失」——对账维度必须是 binding 数（2026-10-20 实锤）**：`源 clip=磁盘=model3 引用、空曲线 0` 的全量对账全部通过，仍放过了每组合法但内容缺 **81%** 的曲线（ougen_8 全 55 组 bindings 23326 / 已导 4487，丢失全在 ConstantClip）。**用户可见症状映射**：「播 idle9 卡在初始默认待机」= 该组姿势定值（9 条与默认 idle 不同，如 Param345=-1.28）未导出 → 姿势参数停在上个动作值 → 姿势切不过去。比「部件不复位」更隐蔽——文件在、组在、能播，只是姿势不对。对账断言必须落到 `genericBindings 数 == 磁盘曲线数`（逐组）。
- **`--models <单个>` 的映射表工具是整表覆盖写不是合并**：`build_motion_chain_map.py --models X --write` 会把 motion_chain.json 清成只剩 X（其它模型的回落映射静默蒸发，前端兜底回默认 idle，不炸但劣化）。判据：跑完看打印的「模型数=N」，N≠预期即覆盖事故，立即用全模型列表重算恢复。换入 EMIT_CONST 产物后 motion_chain 必须重算（曲线集变了，best 目标可能变——实测 touch_idle7 从 idle6→idle）。
- **EMIT_CONST 换入的「收益为正」判例（2026-10-20）**：审计四件套 = ①目标组曲线数=bindings ②共有曲线 Segments 零差异+Meta 不变 ③constant 段格式 `[0,v,0,duration,v]` ④总数=bindings 求和；运行时验证用参数直读（play 后姿势参数**精确等于**定值、切回 idle 归零），截图差分只做佐证（54% 远超 idle 基线抖动 21~44% 才算姿势级切换）。源包在旧机拷贝时用 `AL_ASSETS_ROOT` 环境变量接管。
- **常量曲线没有「idle 循环内」疗效 —— 轴选错会否证误杀**：定值曲线只在「**切动作/切段复位**」轴生效；idle 单次循环内部不触发任何复位，所以加常量曲线**不会改变 idle 循环内的波形**。2026-10-16 A/B 实测 aersasi_2/ougen_8 用 `L2D_MOTION_EMIT_CONST=1` 重建后 idle 内波形几乎不变（`dirFlips` 仅 10.4→9.1），在 idle 轴上看着像「常量曲线无用=否证」——**不是**，是测错轴。要验收常量曲线必须按**切换轴**（idle→touch→idle 后部件是否回到该 clip 未驱动的静止断言位）测；要定位「真抖动（振荡）」则跟常量无关，往贝塞尔控制点/参数错位查。判定工具 `scripts/diag/l2d_jitter_probe.py`。
- **解析失败时留占位空壳**：结构合法的 `"Curves": []` 会让下游"能播但不动"，且能通过一切外壳检查。失败必须显式报错 + 非零退出（见 `safe-pipeline-fix-targeted-rerun` 分支 C）。
- **把「读首末帧」复杂化成解析贝塞尔**：不必。Segments 首帧=`seg[1]`、末帧=`seg[-1]`（布局决定：首对 `(time,value)` 2 元素、各段类型码后终点在最后）。要算「动作 A 末帧 vs 待机 B 首帧」的衔接差异度直接取这两个值即可，不用碰控制点。
- **姿势参数直读的三类假阴性（2026-10-21 实测踩全）**：① **fade 混合中间态**——固定 sleep 采样落在 FadeIn 窗口内，实测=期望×权重（-45 实测 -35.286 恰 0.784），必须 settle 轮询收敛（每 2.5s 采一次直到达标）；② **超范围定值被 clamp**——定值 280 而参数范围 0..10 → 实测 10 是**正确**值（游戏引擎内同样被 CubismCore clamp），期望值取 `min(max(定值,min),max)`，锚点挑选时用 `core.getParameterIndex/MinimumValue/MaximumValue` 查范围；③ **姿势基态随组**——每个 idle 变体的 constant 定值就是该组姿势基态（aersasi_3 idle8 Param25=30、idle 组=15，切回后逐参数吻合 idle 组定值），回零判据必须「切回后实测 ≈ 切回组的磁盘 constant 定值」数据闭环，切回组无该参数曲线（无复位指令）则豁免——保持上组值是数据语义不是 bug。
- **段 id=0 是 InverseStepped（后 2 元素）**：自产 motion3.json 段长表是 `{0:2, 1:7, 2:1, 3:3}`；审计/解析脚本漏了 id=0 会把每条 constant 段误报格式错（`[0,v,0,dur,v]` 恰 5 元素）。
- **验证探针的画廊 URL 别写死**：连 8777 的可能是**另一份画廊**（如旧机拷贝的 262 模型全库），在那上面 PASS 不证明本项目换入有效。探针必须支持 env 指 URL（`INTV_URL`/`POSE_URL` → 本项目 8778），模型清单同样（`INTV_MODELS`/`POSE_SKIN`）。`extract_motions.py --out` 给到共同父目录（extract 自建 `<模型>/motion/` 单层）；给到 `<模型>` 级成双层，`apply` 的模型发现扫不到 → 干跑只报 1 个模型时先查目录层级。

## Verification

复制这份清单，逐项给数字，不接受"看起来对了"：

```
完整性
- [ ] 每个 clip：streamed + dense + constant == len(genericBindings)（列出违例数，须为 0）
- [ ] dense.m_CurveCount > 0 的 clip 数量已报出并处理（不得静默为 0）
- [ ] 补入的定值曲线：等于 moc3 默认值的条数 / 总条数，豁免清单逐条附驱动方
保真
- [ ] 字段布局锚点：值字段一致率（实测应为 100%）；斜率字段不作为判据
- [ ] **基准自审**：真值取自源包 `m_StreamedClip` 三次多项式（不是另一个导出），文中给出至少一段原始系数 + 逐点对照表
- [ ] 权威基准：动作组集合零差异；曲线 Id 集合零缺失；关键帧时间/值零不一致
- [ ] 采样偏差：中位 ≤ 阈值、超阈曲线占比 ≤ WARN 线（阈值注明"按实测天花板校准"）
- [ ] 每个判据已过四条闸门：恒等检测（已知不同必判红）/ `checked=N` 非零 / 双向覆盖 / 基准自审
- [ ] 求值器已标定：已知 Linear 段取中点 == 两端均值；smoothstep 取 1/4 点必须偏离线性
拆护栏
- [ ] 对照组与现产出逐字节一致（sha256 全等，报 N/N）
- [ ] 实验组逐曲线偏差分布已给出，结论明示收益正/负/不可判
交付
- [ ] 根因 / 已排除假设 / 天花板 / 未决 四类分开归档（天花板一节须注明「基准已验证」）
- [ ] 交接命令里的 env 配方 == 实际换入并通过验收的配方
- [ ] 「未提交的脚本改动 == 产出该产物的代码」已证死：同配方重跑到临时目录，逐文件 sha256 比对（实测 5 模型 367/367 `motion3.json` 全等）
```

**本项目当前的 E 组配方（终态，2026-10-27 定稿；逐字节复现 367/367）**：
```
L2D_MOTION_SEGTYPE=1 L2D_MOTION_BEZIER=1 L2D_MOTION_LINEAR=0 L2D_MOTION_EMIT_CONST=1
```
含义：Stepped 段写真阶梯、其余一律 Bezier（对有曲率的段按 `m0=C, m1=3A·dt²+2B·dt+C` 写绝对控制点）、
不强制线性、补 ConstantClip 复位定值曲线。**不再降级零切线段为 Linear**（那一版是 F 组，已否证）。

## 读取 Segments 的首末帧（衔接选组 / 复位目标）

不用解析贝塞尔控制点，就能拿到一条曲线的首末帧值——规则由 Segments 布局直接保证（见 reference.md §3）：

- 首对 `(time, value)` = 2 元素（无类型码）⇒ **首帧值 = `seg[1]`**
- 其后每段先一个类型码：`0=Linear/2=Stepped` 3 元素、`1=Bezier` 7 元素（终点在最后）⇒ **末帧值 = `seg[-1]`**（任何段型）

用途：比较「动作 A 播完的末帧姿态」与「待机变体 B 播起来时的首帧姿态」，即可两两算衔接差异度，
给「动作播完回落哪个待机组」选最平滑的目标。差异度口径 + 待机候选判定见 WF-32 与 `scripts/build_motion_chain_map.py`。
实测（2026-10-17，aersasi_2/3）：touch_*/complete 类动作都能对应到唯一合理的待机变体（aersasi_3 的
touch_idleN→idleN 一一对应）。

## Additional Resources

- 三容器字节布局与索引偏移、参数默认值导出 CDP 片段、锚点打分脚本骨架、A/B 命令序列、实测数据表：[reference.md](reference.md)
