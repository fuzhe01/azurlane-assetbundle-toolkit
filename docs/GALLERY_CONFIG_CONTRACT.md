# 画廊运行时配置契约（15 个 JSON）

> 建立于 2026-12-09。用途：**每个配置的生成器 / 消费者 / 字段语义 / 依赖 / 何时过期**。
>
> 背景：`gallery_src/index.html` 运行时 fetch **15 个 JSON**，
> 但 `update_pipeline.py` 只覆盖 4 个 ⇒ 重建会断链。
> 本文件是「补管道」的依据。

---

## 一、总览表

| # | 配置 | 大小 | 生成器 | 在管道 | 必需性 |
> ⚠️ **2026-12-10 审核更正：「在管道」列是建立时快照，已 12 处失准**
> ```
> 判据：py -3 scripts/diag/check_config_contract.py
>     （从 --plan + STEPS 源码抽产物名，与本文档表格逐项比对）
>
> 修正前：不一致 12 / 15
>   11 个标 ❌ 但**实际在 l2d_configs 阶段**：
>     ship_l2d_map / ship_l2d_shift / costume_params / moc3_params /
>     motion_chain / motion_curve_sets / param_drawables / curve_nature /
>     hitarea_order / l2d_runtime_meta / touchareas
>     ⇒ 依据 `update_pipeline.py --plan`：
>       l2d_configs live  L2D 运行时配置派生（11 个）
>         写到: Output/gallery_v2（moc3_params / ship_l2d_shift /
>               l2d_runtime_meta / param_drawables / curve_nature /
>               motion_curve_sets / motion_chain / costume_params /
>               ship_l2d_map / l2d_behavior / hitarea_order / touchareas）
>   1 个标 ✅ 但**不在任何阶段**：skin_voice.json
>     （由 extract_cv_voice.py 独立产出，需手动跑，未接管道）
>
> ⇒ 覆盖率不是 27%，而是 14/15（只有 skin_voice 没接）。
> ```

|---|---|---|---|---|---|
| 1 | `index.json` | 1.9 MB | `build_gallery_index.py` | ✅ | **核心**（全部索引） |
| 2 | `anim_state.json` | 3.4 MB | `extract_anim_state.py` | ✅ | L2D 动作状态 |
| 3 | `skin_voice.json` | 5.5 MB | `extract_cv_voice.py` | ⚠️ | 语音清单 |
| 4 | `skin_words.json` | 5.9 MB | `build_skin_words.py` | ✅ | 台词正文 |

> ⚠️ **2026-12-10 审核更正（AST 级核实）**
> ```
> 原文这两行都写 `build_gallery_index.py`，是错的。
> 实际（用 ast 找 open(...,w) + 读源码确认）：
>   skin_voice.json ← extract_cv_voice.py:43  DEF_MAP = .../skin_voice.json
>   skin_words.json ← build_skin_words.py:45 DEF_VOICE = .../skin_voice.json（读）
>                     （它另有 --out，默认写 skin_words.json）
>   build_gallery_index.py **只读**：
>     L34 _sv_path = os.path.join(OUT, "gallery_v2", "skin_voice.json")
>     L36 SKIN_VOICE = json.load(open(_sv_path, ...))
>     且它自己的注释 L30 就写着真来源：
>       「语音/台词权威源：skin_voice.json（scripts/extract_cv_voice.py 从 cue/cv-*.b 导出）」
> ⇒ 文档比代码注释还不准，这是"没读代码就写文档"的典型
> ```

| 5 | `ship_l2d_map.json` | 1.7 MB | `build_ship_l2d_map.py` | ✅ | **L2D 行为核心** |
| 6 | `ship_l2d_shift.json` | 418 KB | `build_l2d_shift.py` | ✅ | **L2D 构图** |
| 7 | `costume_params.json` | 848 KB | `build_costume_params.py` | ✅ | 装扮参数 |
| 8 | `moc3_params.json` | 1.3 MB | `build_moc3_params.py` | ✅ | moc3 参数清单 |
| 9 | `motion_chain.json` | 5.1 MB | `build_motion_chain_map.py` | ✅ | 动作链/回落 |
| 10 | `motion_curve_sets.json` | 37 MB | `build_motion_curve_sets.py` | ✅ | 曲线末值集合 |
| 11 | `param_drawables.json` | 6.5 MB | `build_param_drawables.py` | ✅ | 参数↔drawable |
| 12 | `curve_nature.json` | 64 MB | `build_curve_nature.py` | ✅ | 曲线性质 |
| 13 | `hitarea_order.json` | 82 KB | `diag/extract_raycast_order.py` | ✅ | 命中优先级 |
| 14 | `l2d_runtime_meta.json` | 1.6 MB | `extract_l2d_runtime_meta.py` | ✅ | L2D 运行时元数据 |
| 15 | `touchareas.json` | 327 KB | `diag/l2d_toucharea_export.py` | ✅ | 互动区清单 |

**管道覆盖率 15/15（2026-12-10 更正：原写 4/15 = 27% 是建立时快照，已过时）**

---

## 二、逐个契约

### 1. `index.json` — 全局索引

```
生成器：scripts/build_gallery_index.py
输入：  files/AssetBundles/painting/  +  ship_skin_template.json
结构：  { ships: [{ id, name, faction, type, rarity,
                    skins: [{ key, painting, image, cg, spine,
                              live2d, faces[], bgVariants[], voiceCount, ... }] }] }
消费者：index.html 首屏（皮肤列表、筛选、搜索）
过期条件：新增/删除皮肤、皮肤表改名
在管道：✅ derive 阶段
```

### 2. `anim_state.json` — L2D 动作状态机

```
生成器：scripts/extract_anim_state.py
输入：  files/AssetBundles/live2d/<model>/ 的 AnimatorController
结构：  { <model>: { states: {...}, fades: {<clip>: {fadeIn, fadeOut}} } }
消费者：动作回落、转场时长（apply_motion_fades 的输入）
过期条件：L2D 资产更新
在管道：✅ live2d 阶段
⚠️ 缺口：apply_motion_fades 必须读它，否则动作全硬切（已在管道里）
```

### 3-4. `skin_voice.json` / `skin_words.json` — 语音与台词

```
生成器：scripts/build_gallery_index.py（同一次产出）
输入：  files/AssetBundles/audio/  +  inputs/gamecfg/
结构：  skin_voice: { <skinKey>: [{key, file, ...}] }
        skin_words: { <skinKey>: { <voiceKey>: "正文" } }
消费者：语音标签页、台词字幕
过期条件：CV 包更新
在管道：✅ derive 阶段
```

### 5. `ship_l2d_map.json` — **L2D 行为核心**

```
生成器：scripts/build_ship_l2d_map.py
输入：  inputs/azdata/ship_l2d.json
        inputs/azdata/ship_skin_template.json
        Output/Live2D/<model>/motion/*.motion3.json（判"parameter 是不是动作名"）
结构：  { <model>: [{ draw, kind, param, action, type, range,
                      smooth, revert, ignore_action, limit_time,
                      start_value, mode, state_sets, ... }] }
        kind ∈ {action, circle, drag, global, type7, typed, none}
消费者：loadActionMap / ensureStateToggles / ACTION_MAP / STATE_TOGGLES
过期条件：ship_l2d.json 更新、归属判据变更
在管道：❌ **需挂 derive.l2d_configs**
⚠️ 归属判据（2026-12-09 确立）：
   前缀优先 → sid 兜底 → lid 列表最后
   三处代码必须同步：build_l2d_behavior.py / build_ship_l2d_map.py / compare_chains.py
```

### 6. `ship_l2d_shift.json` — **L2D 构图位移**

```
生成器：scripts/build_l2d_shift.py
输入：  inputs/azdata/ship_skin_newmainui_shift.json
结构：  { by_model: { <model>: { l2d_shift: [x,y,?,scale], skin_shift: [x,y] } } }
消费者：renderLive2D 的构图计算（L1 层）
过期条件：皮肤表更新
在管道：❌ 需挂
⚠️ 与 SIREN S1-S4 的构图公式配套使用
```

### 7. `costume_params.json` — 装扮参数

```
生成器：scripts/build_costume_params.py
输入：  inputs/azdata/ship_l2d.json（parameter + range）+ moc3
结构：  { <model>: { <param>: {min, max, default, label?} } }
消费者：装扮面板、parameterPins 的默认值
过期条件：L2D 资产更新
在管道：❌ 需挂
⚠️ ougen_8 的 Param233（鞋件开关）依赖它
```

### 8. `moc3_params.json` — moc3 参数清单

```
生成器：scripts/build_moc3_params.py
输入：  Output/Live2D/<model>/<model>.moc3
结构：  { <model>: { <param>: {min, max, default} } }   ← 注意：与 moc3_param_ranges 不同！
消费者：参数面板、参数存在性判断
过期条件：L2D 资产更新
在管道：❌ 需挂
⚠️ 命名混淆：moc3_params.json vs moc3_param_ranges.json（后者 4.5MB，用途待查）
```

### 9. `motion_chain.json` — 动作链/回落

```
生成器：scripts/build_motion_chain_map.py (33.8KB)
输入：  ship_l2d.json（action_trigger_active.idle）
        Output/Live2D/<model>/motion/*.motion3.json
        anim_state.json
结构：  { <model>: { <group>: { best: <回落组>, ... } } }
消费者：动作播完的回落决策
过期条件：动作资产更新
在管道：❌ 需挂
⚠️ 文档记着：`action_trigger_active.idle` 才是权威回落目标，
   `motion_chain.best`（raw_sse 打分）实测把 touch_idle25 判到 idle2（游戏是 idle）
```

### 10. `motion_curve_sets.json` — 曲线末值集合（37 MB）

```
生成器：scripts/build_motion_curve_sets.py
输入：  Output/Live2D/<model>/motion/*.motion3.json
结构：  { <model>: { <group>: { <param>: <末值> } } }
消费者：state_sets 推断、clip_state_carry
过期条件：动作资产更新
在管道：❌ 需挂
⚠️ **37 MB 太大** ⇒ 应改成按模型拆（batch 11）
```

### 11. `param_drawables.json` — 参数↔drawable（6.5 MB）

```
生成器：scripts/build_param_drawables.py
输入：  moc3（drawable 列表）+ motion3（曲线驱动的参数）
结构：  { <model>: { <param>: [drawable...] } }
消费者：命中判定（哪些 drawable 受某参数影响）
过期条件：L2D 资产更新
在管道：❌ 需挂
```

### 12. `curve_nature.json` — 曲线性质（64 MB）

```
生成器：scripts/build_curve_nature.py
输入：  Output/Live2D/<model>/motion/*.motion3.json
结构：  待查（64 MB，可能是每条曲线的 segment 类型统计）
消费者：待查
过期条件：动作资产更新
在管道：❌ 需挂
⚠️ **64 MB 是全库最大配置** ⇒ 必须按模型拆
```

### 13. `hitarea_order.json` — 命中优先级

```
生成器：scripts/diag/extract_raycast_order.py
输入：  files/AssetBundles/live2d/<model>/（drawable 绘制顺序）
结构：  { <model>: [drawable...] }  ← 顺序 = 命中优先级（上层优先）
消费者：__L2_HIT 的候选排序
过期条件：L2D 资产更新
在管道：❌ 需挂（脚本在 diag/，需升格）
```

### 14. `l2d_runtime_meta.json` — 运行时元数据

```
生成器：scripts/extract_l2d_runtime_meta.py
输入：  Output/Live2D/<model>/model3.json
结构：  待查
消费者：待查
过期条件：L2D 资产更新
在管道：❌ 需挂
```

### 15. `touchareas.json` — 互动区清单（**断链点**）

```
生成器：scripts/diag/l2d_toucharea_export.py
上游：  scripts/diag/l2d_touch_drawable_scan.py
        → .diag/touch_drawables.json   ← ❌ **在 .gitignore 里！**
结构：  { <model>: { drag: [{drawable, registered, group}],
                     idle: [...], hitarea_names: [...] } }
消费者：判定区可视化、互动区发现
过期条件：L2D 资产更新
在管道：❌ 需挂

⚠️⚠️ **最大断链**：中间产物落在 .diag/（不进版本库）
⇒ 换机器时 l2d_toucharea_export.py 直接 SystemExit("缺 .diag/touch_drawables.json")
⇒ 必须把中间产物改写到 Output/.work/
```

---

## 三、依赖关系图

```
资产层（files/AssetBundles/）
  │
  ├─ moc3 ──────┬→ moc3_params.json
  │             ├→ moc3_param_ranges.json
  │             └→ param_drawables.json
  │
  ├─ motion3 ───┬→ motion_curve_sets.json  (37MB)
  │             ├→ curve_nature.json        (64MB)
  │             ├→ motion_chain.json
  │             └→ anim_state.json
  │
  ├─ model3 ────┬→ hitarea_order.json
  │             └→ l2d_runtime_meta.json
  │
  └─ drawable ──→ touchareas.json  ← 经 .diag/ 中转（❌ 断链）

配置层（inputs/azdata/）
  │
  ├─ ship_l2d.json ──┬→ ship_l2d_map.json   ★核心
  │                  ├→ costume_params.json
  │                  └→ l2d_behavior/       （2026-12-09 新建）
  │
  └─ ship_skin_template.json ─┬→ index.json
                              ├→ ship_l2d_map.json（归属判据）
                              └→ ship_l2d_shift.json
```

---

## 四、大配置拆分计划（batch 11）

| 配置 | 现状 | 拆分后 |
|---|---|---|
| `curve_nature.json` | 64 MB 单文件 | `curve_nature/<model>.json` + `_index.json` |
| `motion_curve_sets.json` | 37 MB 单文件 | `motion_curve_sets/<model>.json` + `_index.json` |
| `param_drawables.json` | 6.5 MB 单文件 | 同模式 |
| `moc3_param_ranges.json` | 4.5 MB 单文件 | 同模式 |

**收益**：
```
画廊只 fetch 当前模型的（约 0.3 MB）
⇒ 首屏加载从 "解析 64MB" 降到 "解析 0.3MB"
⇒ 重建时也只写变化的模型（配合一模型一指纹）
```

**代价**：
```
画廊加载逻辑要改（fetch 从 1 次变 2 次：index + model）
⇒ 需回归验证
```

---

## 五、管道补齐清单（batch 4）

按依赖顺序挂到 `derive.l2d_configs` 子阶段：

```
① 基础层（读资产，无依赖）
   build_moc3_params.py          → moc3_params.json
   build_moc3_param_ranges.py    → moc3_param_ranges.json
   build_l2d_shift.py            → ship_l2d_shift.json
   extract_l2d_runtime_meta.py   → l2d_runtime_meta.json

② 从 ① 派生
   build_param_drawables.py      → param_drawables.json
   build_curve_nature.py         → curve_nature.json
   build_motion_curve_sets.py    → motion_curve_sets.json
   build_motion_chain_map.py     → motion_chain.json

③ 行为层（读 ship_l2d + ①②）
   build_costume_params.py       → costume_params.json
   build_ship_l2d_map.py         → ship_l2d_map.json
   build_l2d_behavior.py         → l2d_behavior/
   build_asset_manifest.py       → asset_manifest.json      （新）
   build_ownership.py            → ownership.json           （新）

④ 命中与互动区
   diag/extract_raycast_order.py → hitarea_order.json       （升格）
   diag/l2d_touch_drawable_scan.py → Output/.work/touch_drawables.json（改落点）
   diag/l2d_toucharea_export.py  → touchareas.json          （升格）
```

**每步 judge（不依赖退出码）**：
```
产物存在 + 大小 > 阈值 + 关键字段非空
```

---

## 六、维护规则

```
① 新增配置必须同时更新本文件
② 任何配置的生成器必须入库，且确定性
③ 生成器改动必须检查依赖它的下游配置
④ 配置格式变更必须在画廊端同步改（否则静默失败）
⑤ 本文件列出的「在管道 ❌」项，逐项补齐后改为 ✅
```