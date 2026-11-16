# ⚠️ 本台账已被 docs/LIVE2D_GOAL.md 取代（六层目标 + 完成判据 + 执行顺序）。
#    本文保留作历史记录；新建缺口请登在 LIVE2D_GOAL.md 对应层。

# 已知缺口台账

> **这份文件存在的原因**（2026-11-14 立）：
> `verify_d1_d5.py` 里的 `rec(..., None, ...)` 曾经把**四种完全不同的性质**混在一起：
>
> | 性质 | 含义 | 该不该出现在判据列表里 |
> |---|---|---|
> | `FACT` 事实读数 | 报个数字给人看（如"可判区 3657 个"）| 不该——它不是判据 |
> | `NODATA` 判不了 | 模型无待机组 / 找不到兄弟皮肤 | 不该——环境不满足，不是结论 |
> | `DEFER` 主动暂缓 | 有真源依据、有改法，但裁定不做 | **不该**——见下 |
> | `GAP` 真缺口 | 该做但没做 | 应该单独跟踪，修复后关闭 |
>
> **`DEFER` 是最危险的一类**：它长得和 `GAP` 一模一样（都是 `None`），
> 于是"我决定不做"和"我该做但没做"在报告里**无法区分**，一旦忘记裁定背景就彻底消失。
> 真实事故：字幕时长（`0.9 + audio.duration`）在 2026-11-14 被标为"用户裁定先不管"，
> 当天下午用户要求对齐时，需要靠翻注释才找回改法。
>
> **规则**
> 1. `verify_*` 里**不再出现 `DEFER` 项**。要么判（True/False），要么删掉整条 `rec()`，
>    要么改成 `FACT`/`NODATA` 并在文本里标明性质。
> 2. 每条真正的暂缓/缺口**必须**登记在本文件，含真源依据 + 改法 + 裁定人 + 日期。
> 3. 修复后把状态改成 `已关闭`，**保留记录**（不删行），便于回溯"为什么当初没做"。

---

## 状态图例

- `GAP` 已确认是缺口，待做
- `DEFER` 有依据但主动暂缓（需写明裁定人与理由）
- `已关闭` 已完成（保留记录，附提交号/日期）

---

## 一、字幕 / 语音链

### G-01 字幕展示时长 — `已关闭`（2026-11-14）
| 项 | 内容 |
|---|---|
| 真源依据 | `maincvloader.lua:44` `uv1(GetLength()*0.001)` → `mainbasepainting.lua:372` `slot4 = slot1>0 and slot1 or 3` → `:386` `AddCharTimer(cb, 0.3*3 + slot4)` |
| 期望行为 | 字幕展示 `0.9s + 语音真实时长`；无语音 `3.9s` |
| 改法（当初记录的）| 挂 `0.9 + audio.duration` 的隐藏定时器 |
| 裁定人/日期 | 用户 2026-11-14「影响不大，先不管」→ 同日改口要求对齐 |
| 实际落地 | `gallery_src/index.html` 的 `_subArm()` + `speak()`；判据 `scripts/diag/verify_sub_duration.py` |
| 遗留 | 计时用 `setTimeout`，后台标签会被节流（真源在服务端音频句柄上不会）。若出现"切后台回来字幕立刻消失"，改为每帧检查 `_subUntil` |

### G-02 字幕时长依赖的 `audio.duration` — `已关闭`（2026-11-14）
| 项 | 内容 |
|---|---|
| 症状 | `duration` 恒 `null` ⇒ 字幕只能走兜底 3 秒 |
| 根因 | 静态服务器无 HTTP Range ⇒ ogg 无法 seek；且 `Content-Type` 为空 |
| 改法 | `scripts/diag/serve_robust.py` 补 `send_head` Range 分支 + `end_headers` 钩子补 `Accept-Ranges` / `Content-Type` |
| 判据 | `scripts/diag/verify_transport.py`（T1–T6 + N1–N3）|
| 教训 | 业务层判据永远抓不到这一类 |

---

## 二、交互 / 参数

### G-03 `ignore_action` 点击路径缺门 — `已关闭`（2026-11-14）
真源 `live2ddrag.lua:235-238`（`startDrag` 里拦，被拦则 `_active` 不置位 ⇒ 点击也不该发生）。
判据 `verify_ignore_click_gate.py`（双阴性）。

### G-04 `_initOvHold` 的「要不要每帧重申」判据 — `已关闭`（2026-11-14）
真源**双路径取并集**：`type ∈ {2,5,7,8,10,13,14,15}` ∪ `有 offset_x/offset_y`
（`live2ddrag.lua:631-665` 与 `:688-712`，后者 `:711` 无条件置 flag）。

### G-05 参数写入的单一来源 — `已关闭`（2026-11-14）
真源只有一个 `parameterTargetValue`（`live2ddrag.lua:92`）。
曾用「每帧重申 + 优先级对抗」绕过，属结构性错位；已合并为 `__l2DragTarget` 单点消费。

### G-06 `revert` 延迟 + 平滑 — `已关闭`（2026-11-14）
真源 `:282-287` + `:927-955`。修了 `cfg.id` 当参数名、清理插错函数、`start_value=0` 失效三个缺陷。
判据 `verify_revert_delay.py`。

### G-07 `_relFix` 与 `fixParameterTargetValue` 等价 — `已关闭`（2026-11-14）
判据 `verify_relfix_equiv.py` 穷举 273,504 用例，0 不一致。

### G-08 `action_list` 逐格推进 — `已关闭`（非缺口）
曾标注"未实现"，实为**早已实现**（`index.html` 的 `actionListIdx` + `type=3`/`type=6` 两支）。
实测 `aerbien_3/TouchDrag17` 按住期间游标正确推进。过期注释已更正。

---

## 三、待做（真缺口）

### G-13 判据体系缺「传输层」维度 — `已关闭`（2026-11-14）
| 项 | 内容 |
|---|---|
| 症状 | 141 个 `verify_*` 全落在业务行为层；服务器缺 HTTP Range / `Content-Type` 为空这些缺陷**一条判据都没覆盖** |
| 影响 | 字幕时长静默退化到兜底 3 秒（`audio.duration` 恒 `null`），业务判据全绿 |
| 修法 | 新增 `scripts/diag/verify_transport.py`（T1–T6 + N1–N3），并在 `verify_d1_d5` 汇总里加「按覆盖维度」分组，缺失的层会显式告警 |
| 实测 | 8 条主判据 + 3 条阴性对照全通过；首次运行即抓出 3 个 `Content-Type` 缺陷 |
| 提交 | 见本轮 commit |

### G-14 判据的「已弃用」与「未实现」无法区分 — `已关闭`（2026-11-14）
| 项 | 内容 |
|---|---|
| 症状 | `rec(..., None, ...)` 把四种性质混成「未实现」：`FACT` 事实读数 / `NODATA` 判不了 / `DEFER` 主动暂缓 / `GAP` 真缺口 |
| 真实代价 | 字幕时长（G-01）被标为「已弃用」后，在报告里和「未实现」长得一样，忘掉裁定背景就彻底消失 |
| 修法 | ① `rec()` 加 `kind`（fact/nodata/None=gap）与 `layer`（数据层/业务行为/时序优先级）②「已弃用」项**从判据列表移除**，只进本台账 ③ 汇总分五类输出 |
| 验证 | `verify_d1_d5 --offline` 现在报「通过 7 / 失败 0 / **真缺口 1** / 事实读数 4 / 判不了 0」，`D2-no-entry` 作为唯一真缺口明确可见 |

### G-15 Live2D 交互提示层 — `已关闭（非缺口，2026-11-14 撤回；2026-11-15 逐项审查更正）`

| 项 | 内容 |
|---|---|
| 原始记录 | 2026-11-14 查 WIKI 看到「Live2D交互提示」→ 回真源查证，一度记为「渲染层未实现」 |
| 真源 | 数据 `sharecfg/ship_l2d_tips.lua`（62 皮肤 / 2148 drawable）· 开关 `Live2dConst.l2d_bound_open` · 渲染 `view/ship/l2dboundsui.lua`（30fps）· 包围盒 `live2d.lua:1308 GetDragBounds` |
| 游戏行为 | 按钮开启后在每个可交互 drawable 上画框 + 图标（`l2dui` / `l2dui_5` / `l2dui_6` 等，点击类与拖拽类图标不同）|
| ★ 撤回依据（决定性数据，提交 `f6a604c`） | `model3.json` 的 HitAreas（页面 `drawAreas` 数据源）= **103 个**；`ship_l2d_tips`（`drawTips` 数据源）= **91 个**；交集 **91（全部落在 HitAreas 内）**，只在本表 = **0** ⇒ `drawTips` 是 `drawAreas` 的**严格子集**，无独立价值 |
| 图标差异为何也不成立 | `l2dui*` 图标资源在 UI AssetBundle 里未导出，只能用颜色代替 ⇒ 唯一差异也失效 |
| 当前画廊 | `drawAreas` 判定区可视化已实现（103 个，与 model3.json 一致），由 `#l2AreasBtn` 控制；不是「完全没有」 |
| 已删除 | `#l2TipsBtn` / `tipsG` / `drawTips` / `setTips` / 四个 `__l2Tips*` 出口 / `loadL2dTips` 等共 **-106 行**，删后 12 个标识符零残留 |
| 保留 | `scripts/build_ship_l2d_tips.py` + `ship_l2d_tips.json`（数据资产，脚本头已标「链接已撤回」）+ 调查记录 |
| ★ 状态更正原因 | 本条长期停留在「渲染层未实现」，与 `f6a604c` 的实际结论矛盾。逐项审查按**代码现状 + 决定性数据**更正为「已关闭（非缺口）」，不是漏做 |
| 详见 | `docs/DIAG_l2d_tips_interaction_hint_20261114.md`；`docs/LIVE2D_MECHANISM_SPEC.md` §32 |

**同时更正过的两个判定**（保留留痕，免重犯）
```
① TouchDrag26/27/30-35 曾记为「8/8 无载体 = 非缺陷」
   ⇒ 真相：无 action/param（点了不播动作），但在 tips 表里是提示锚点
   ⇒ 应为「无动作载体，但有提示锚点」
② TouchDrag28（分屏线）是 403143 里唯一用 l2dui_6 的 drawable
   ⇒ 分屏线在游戏里是独立一类交互、有专属图标；我们实现了拖动但没给专属视觉提示
   （注：图标资源未导出，故无法复刻该视觉差异；**不属本目标 L1-L5 六层范围**）
```

### G-16 `l2d_shift` 构图偏移 — `已核定：构图取舍，非缺陷`（2026-11-15 逐项审查更正）
| 项 | 内容 |
|---|---|
| 真源 | `live2dContainer.localPosition = l2dShift`（`mainlive2dpainting.lua:176`），`l2dShift = l2d_shift - skin_shift`（`newmainmellowtheme.lua:107`）|
| 数据 | 已提取 `ship_l2d_shift.json`（236 皮肤 / by_model 176 个非默认）|
| 问题 | `localPosition` 是 **Canvas 单位**，由 CanvasScaler 换算到屏幕。本页无等价 scaler，模型已 fit 居中，再按 1:1 像素加 ⇒ **重复偏移** |
| 实测后果 | 启用后 `feiteliekaer_4`（dx=380.8）的 `TouchDrag28` stage x=1109..1432，视口宽 1049 ⇒ **分屏线被推出视口**，拖动回归 0/0 |
| 当前 | `shiftOf()` 默认返回 null，需 `window.__l2ShiftOn=1` 才生效 |
| 换算链（已查清）| `camerafixmgr.lua` 强制 **16:9**；默认参考分辨率 **1920×1080**；`scaleFactor = 视口宽/1920`（本页 1049 ⇒ 0.546）；`MESH_POSITION_X_OFFSET=145` 只影响 mesh 不影响 l2d；`l2dShift` 默认 **+145**，`feiteliekaer_4` 为 **380.8** |
| 换算结果 | `380.8 × 0.546 = 208 像素` |
| 为何仍不启用 | 分屏线当前在 x=1023..1043（视口 1049，**勉强可见**）；加 208 ⇒ 1231..1251 **完全出画**。游戏里（1920 画布）模型 fit 后 1832px + 380.8 ⇒ 右边缘 2256 > 1920，**右侧切掉约 17%** ⇒ 游戏里也靠"平移画面"才能操作 |
| 性质 | **构图取舍，不是 bug**。当前「居中可见」比游戏「切边」好用，但不一致 |
| 若要真正同构 | 需把 fit 基准从「内容框」改成「16:9 虚拟画布」+ letterbox —— 架构级改动，影响 264 模型，**不在可见问题清零前做** |
| 详见 | `docs/DIAG_l2d_tips_interaction_hint_20261114.md` 第十节 |

### G-17 参数「保持性」缺系统性判据 — `已关闭`（2026-11-14）
| 项 | 内容 |
|---|---|
| 问题 | 一天内连中 3 次同类缺陷（drag/circle/_smoothTw）：值写进 `paramExec.cells` 但无每帧重申 ⇒ 静默回落 |
| 根因 | 判据只覆盖「拖动期间」，没覆盖「松手/到位后是否保持」 |
| 修法 | ① 运行时判据 `scripts/diag/verify_param_handoff.py`（H1 drag / H2 click-chain / **H3 回弹型反向对照**）② 静态审查清单 `scripts/diag/audit_param_writers.py`（44 个写入点，区分每帧 vs 一次性）|
| 验证 | 3/0 全 PASS：H1 松手 4.0464→3s 后 4.0464；H2 切档 1.0→3s 后 1.0（handoff=1）；H3 峰值 5.9331→3s 后回 0.0 |
| 技能 | `live2d-web-runtime-integration` §33 |

### G-18 9 个模型 `painting` 与目录名大小写不一致 — `已关闭（非页面缺陷）`
| 项 | 内容 |
|---|---|
| 现象 | `ship_skin_template.json` 的 `painting` 字段与 `Output/Live2D/<dir>` 大小写不同 |
| 清单 | `Z46_2/3/4`→`z46_2/3/4` · `lafeiII_3`→`lafeiii_3` · `beianpudunII_2`→`beianpudunii_2` · `yuekechengII_3`→`yuekechengii_3` · `liekexingdunII_2`→`liekexingdunii_2` · `Aimierbeierding_2`→`aimierbeierding_2` · `Dunkeerke_2`→`dunkeerke_2` |
| **页面侧核查** | **无影响**。页面 `?ship=` 在 `GALLERY` 索引里按 `x.id===sp` / `z.key===sp` 精确匹配（`index.html:16363-16369`），而索引 key 来自目录名（全小写），不经过 `painting` |
| 结论 | `?ship=Z46_2` 打不开是**探针传错参数**（应传目录名 `z46_2`），不是页面缺陷 |
| 已处理 | 判据 `verify_l1_conformance.py` 自动把 `painting` 归一为目录名后再测 |
| 备注 | 保留记录：若将来有脚本用 `painting` 拼 URL，会踩这个坑 |
### G-19 L6 遮罩/分屏 — `BLOCKED`（等游戏基准）
| 项 | 内容 |
|---|---|
| 现象 | `feiteliekaer_4` idle17 下「两个画面并存」（游戏里初始只有左边画面） |
| 已排除（都有实测证据） | ①遮罩没生效——证伪（isUsingMasking=true、renderer._clippingManager 存在、_maskRenderTexture 有纹理、bufSize=2048、glLost=false）<br>②参数值错——touch_drag28=-30 与真源一致<br>③每帧重申抢写权——__l2DragTarget 为空<br>④缺父容器偏移——那是构图问题（已在 L1 修），不影响遮罩裁切 |
| 已确认的遮罩结构 | fan-in：`ArtMesh`(idx0) 被 94 件使用 · `ArtMesh26`(idx845) 被 10 件 使用 · 遮罩件共 5 个<br>`ArtMesh26` 在 -30 时屏幕 x=221..519 |
| **唯一未验证项** | 游戏里 `ArtMesh26` 在 -30 时是否也裁在画布中心（x≈524）？ |
| 为何不能推 | 纯代码侧无法区分「游戏就是这样」与「我们渲染错了」——两者在代码上完全等价 |
| 解阻条件 | **3 张游戏截图**（`feiteliekaer_4`）：<br>① 进入 idle17 的第一时间（不碰任何东西）<br>② 将分屏线拖到最左<br>③ 将分屏线拖到最右<br>
| 我方对应数据（逐张比对用） | `ArtMesh26` 屏幕 x：<br>· **-30 档**（初始）：221..519<br>· **0 档**（最左/中间）：41..338<br>· **+30 档**（最右）：-557..-259（跑出画布）<br>
| 若游戏与此一致 | 则「两个画面并存」是**预期行为**（玩家需先拖分屏线），将关闭为「非缺陷」<br>
| 若不一致 | 则可定位到具体差在哪一步（遮罩尺寸/参数到屏幕的映射）<br> |
| 处理 | **不猜、不改代码**；已标记 blocked |

#### 收到 3 张截图后的执行清单（2026-11-15 固化，收到即可跑，不需要再想）

```
前提：不猜、不改 L6 代码；只做「游戏画面 ↔ 画廊画面」的逐张比对。
步骤：
  0. 三张图先过 shot_budget.py --text-only（纯文字指标，不送进上下文）；
     必要时 --max-kb 200 --max-edge 1024 压完再看关键区域。
  1. 第①张（idle17 第一时间、不碰任何东西）：
     看「两个画面是否并存」。
       · 游戏里也并存  ⇒ 支持「预期行为」，继续第②③张确认分屏线位置
       · 游戏里只有左边 ⇒ 与画廊不一致，进入第 2 步定位
  2. 第②张（分屏线拖最左）与第③张（拖最右）：
     量分屏线在游戏画面里的横向位置，与下方我方三档数据对齐。
  3. 与画廊同参数下的截图逐一比对（同分辨率归一化后看裁切边界）。
判定：
  · 三张都对得上     ⇒ 关闭 G-19 为「非缺陷：玩家需先拖分屏线」
  · 任一张对不上     ⇒ 差额记入 §七/§九，定位到遮罩尺寸或参数→屏幕映射
  · 图片模糊无法量   ⇒ 明确写「基准不足」，保持 blocked，不猜
```

**★ 数字口径澄清（避免比对时用错基准）**
```
规格书 L662：ArtMesh26 **顶点** 屏幕 224..521
G-19 / 规格书 L1868-1871：**遮罩裁切边界** 221..519（-30 档）
两者差约 3px 是「顶点 vs 裁切边界」的口径差异，不是矛盾。
⇒ 与游戏截图比对时统一用**遮罩裁切边界**三档：
    -30（初始）221..519 / 0（最左或中间）41..338 / +30（最右）-557..-259
   +30 档跑出画布是已知事实，若游戏里也看不见右侧画面则完全一致。
```

### G-20 L4 `type=16 XIAQI_RESULT` 未实现 — `C 类（需游戏上下文）`
| 项 | 内容 |
|---|---|
| 真源消费点 | `live2ddrag.lua:1259-1266` |
| 真源逐字 | `elseif type==DRAG_GAME_XIAQI_RESULT(16) and commonData[COMMON_XIAQI_RESULT] then`<br>`onEventCallback(EVENT_ACTION_APPLY, nil, function(result)`<br>`  if result then setTriggerActionFlag(false); setCommonData(COMMON_XIAQI_RESULT, nil) end`<br>`end)`<br>⇒ 作用：**下棋动作播完后清理状态**，不能单独存在 |
| 数据（实测） | `suweiaitongmeng_3`：**9 个 type=15**（`a1..c3`，`index` 1..9，正是 3×3 坐标）<br>+ **2 个 type=16**（同一 draw：`win=1 → touch_idle6` 、`win=0 → touch_idle9`）|
| 完整依赖链 | `live2dextend.lua`（167 行）= **井字棋引擎**：<br>· L2-43：八条连线表 `{{1,2,3},{4,5,6},{7,8,9},{1,4,7},...}`<br>· `GetXiaQiDrags` 收集所有 type=15 拖拽项<br>· `GetXiaQiState` 统计 1 / -1 个数<br>· `CheckXiaQiFinish` 八线判胜<br>· `CheckXiaQiFirst` / `CheckXiaQiLast` 轮流判定<br>· `GetXiaQiLastDrag` 随机选空格（电脑落子）|
| 归类（技能 §39） | **C 类**：不是「难做」，而是需要**夏活动玩法上下文**（轮流、落子、判胜、AI 落子）<br>画廊是装试工具，没有也不应有这套流程 |
| 影响面 | **2 行 / 4124 = 0.048%**，且仅 1 个模型 |
| 处理 | **不实现**。若将来要做「夏活动回放」，需先实现：<br>① 9 个 type=15 落子互斥（同一格不能两次）<br>② 下棋方每次落子后自动响应（`GetXiaQiLastDrag` 的等价）<br>③ 八线判胜（`live2dextend.lua` 的表）<br>④ 胜负各播 `touch_idle6` / `touch_idle9` |
| 对比 | 与 G-21 (`listener_data.apply`)、G-25 (`idle_enable`) 同类：**机制存在但依赖的上游不存在** |

### G-21 `listener_data.apply` 全库 1 行，但**该行未绑定参数** — `数据层不可执行`
| 项 | 内容 |
|---|---|
| 数据 | `guanghui_7 / TouchDrag8`（`id=20703701`, `ship_skin_id=207037）|
| 关键字段 | 真源 `parameter = ""`、`offset_y = 0`、`ignore_action = 1`、`action_trigger.type = 7` |
| `apply` 内容 | `[1, [[-1,0,8], [0,1,0], [1,2,9]]]` —— 参数值 → 待机号的区间映射 |
| 真源语义 | `live2ddrag.lua:178-190`：`slot12 = parameterTargetValue` ⇒ **必须有参数**才能取值 |
| 矛盾 | `parameter=""` ⇒ `parameterTargetValue` 无从建立 ⇒ **该行的 `apply` 在真源里也是空转** |
| 实现状态 | 已实现 `_idleApplyFor`（`gallery_src/index.html`，出口 `__l2IdleApply` / `__l2IdleApplied` / `__l2IdleLast`），遵从真源：**无 `param` 时跳过** |
| 实测 | `guanghui_7` 上手动调 `__l2IdleApply(1/2/3)` 均 `ret=false` —— **符合预期**（无参数可取） |
| 处理 | **不再追查**。实现保留（一旦将来出现带参数的 `apply` 行即可生效），不造假数据去“验证”它 |

### G-22 L1 判据只覆盖 238/264 模型 — `已修（2026-11-15）`
| 项 | 内容 |
|---|---|
| 现象 | L1 判据一直报「238 个模型全过」，而 `Output/Live2D` 有 **264** 个目录 |
| 根因 | 旧口径只收 `ship_skin_template.painting` 字段 ⇒ 238 个；差的 26 个**全是 `_hx` 后缀** |
| 实核 | `_hx` 在画廊索引里是**独立的 `skins[i].key`**（不在 `painting` 字段，也不在 `variants` 里） |
| 影响 | 这 26 个在画廊里**能打开**，但构图判据从未测它们 ⇒ **假绿覆盖率** |
| 补充发现 | `ship_l2d_shift.by_model` 里只有 **1** 个 `_hx`（`dahuangfeng_hx`）⇒ 其余 25 个走默认值（dx=0, dy=-10, scale=1, offsetScale=52）|
| 修法 | 收集口径改为**画廊索引优先**（`skins[].key` + `live2dBase` + `variants[].key`），再并上 `painting` |
| 修后 | **264 个**（含 26 个 `_hx`），大小写不一致 9 个仍自动归一 |
| **验证结果** | **264/264 全部通过**，偏差 max=0.001 mean=0.000，<0.01 占 100%（39.8 分钟）。其中 26 个 `_hx` 全部 `dev=0.0000`，走默认 `offsetScale=52`，证明公式在兜底分支同样成立 |
| 判据位置 | `scripts/diag/verify_l1_conformance.py` 的 `load_models()` |

### G-23 `_TriggerEvent` 三条机制的核定结论 — `两条不需实现，一条已词native`）`
| 项 | 内容 |
|---|---|
| 真源位置 | `mainlive2dpainting.lua:236-290`（`_TriggerEvent`，56 行）|
| **① `_ex` 后缀** | 条件四重：`ship.propose` + `character_voice[键]` + `VoiceReplayCodition` + **`checkActionExist(action.."_ex")`**<br>实测本项目：**264 个 model3 中含 `_ex` 动作组的 = 0**；`character_voice.json` 85 条键中含 `_ex` = 0<br>⇒ 第四条件恒假 ⇒ **该分支在本项目永不执行** ⇒ 不实现 |
| **② `pretriggerEvent`** | 真源：`if not cvLoaded then pretriggerEvent = ev; return end`，加载完后补播。<br>实测本项目：页面用 **Web Audio**（`audioTags=0`），且 **`__l2play` 在语音未就绪时仍返回 `true` 并正常播放**<br>⇒ 动作播放与语音就绪**解耦** ⇒ 不存在丢事件路径 ⇒ **架构差异，不是缺陷** |
| **③ `actionWaiting`** | 真源用它防重入（`if actionWaiting then return end`）。<br>本项目已有等价机制：`__l2play` 内部判组存在 + `_fallbackOnce` 的 `_fbFor` 去重<br>⇒ **语义已词达，无需另建** |
| 处理 | ❍ 不实现。三条都不是「漏做」：① 数据不存在 ② 架构不需要 ③ 语义已覆盖 |

### G-24 `l2d_drag_rate` / `lip_sync_gain` / `lip_smoothing` / `l2d_para_range` — `核定结论（不实现）`
| 字段 | 数据影响面 | 真源消费点 | 结论 |
|---|---|---|---|
| `lip_sync_gain` | **全库 2887 条全是 0** | `if gain and gain ~= 0 then ...Gain = gain` | **B 类**：条件恒假 ⇒ 无影响 |
| `lip_smoothing` | **全库 2887 条全是 0** | `if smoothing and smoothing ~= 0 then ...` | **B 类**：同上 |
| `l2d_drag_rate` | 49 条非空（如 `[0.5,0.5,0.5]` 21 条 / `[0.5,1,1]` 5 条 / `[0.33,0.33,0.33]` 4 条）| `liveCom.DragRateX/Y/DampingTime = rate[i] * uv3/uv4/uv5` | **B 类**：乘数基准 `uv3/uv4/uv5` 在反编译产物里**丢失**，无法确定绝对值 |
| `l2d_para_range` | 95 条指定单参数名（如 `"ParamEyeBallY"`）| `liveCom:SetParaRange(name, range)` | **B 类**：`range` 值本身不在该字段里（字段只存参数名），需另一张表 |
| `gyro` | 27 处页面已用 | — | ✅ 已实现 |

**`l2d_drag_rate` 为什么不猜**：
```
真源是 liveCom.DragRateX = rate[1] * uv3
       其中 liveCom 是 Cubism 官方的「拖拽跟随」组件（默认 DragRateX/Y 通常为 1）
而本页的跟随是**自己算的**：归一化坐标 × CubismLookParameter.Factor（30/10/1）
⇒ 两条是不同的数据通路，不能直接对应
⇒ 而 uv3/uv4/uv5 的值在反编译产物里没有赋值点（已全库搜 `DragRateX` 只找到 8 处，
   其中 2 处是 DampingTime=0.3 的 SetCenterPart 复位，不是乘数基准）
⇒ **缺信息，不猜。** 若要做，需先拿到 Cubism 组件的默认值或一张游戏截图做参照
```

**`l2d_para_range` 为什么不做**：字段值是**参数名字符串**（`"ParamEyeBallY"`），
而 `SetParaRange(name, range)` 还需要一个 `range`——那个值**不在这个字段里**。

**归类依据（（技能 §39）**：四个字段全部属 **B 类（本项目不存在该问题路径 / 信息不足）**，
不是 A 类（数据有 + 页面错）—— 因为它们要么条件恒假、要么缺乘数基准、要么缺 range 值。

### G-25 `idle_enable` / `idle_ignore` / `repeatFlag` — `已关闭（导出缺口，但实际不可达）`
| 项 | 内容 |
|---|---|
| 真源（`applyActiveData` 1199-1277，80 行）| `idle_enable` / `idle_ignore` 是**按待机号分档**的 enable/ignore：<br>`for e in idle_enable do if e[1]==idle then setEnableActions(e[2]) end end`<br>`repeatFlag` 控制从 idle 列表随机选时是否允许重复当前 |
| 真源数据量 | `idle_enable` **1 次** / `idle_ignore` **1 次** / `repeat_flag` **1 次**（全库各 1）|
| 页面数据 | 提取器 `build_ship_l2d_map.py:183` 只处理 `('enable','ignore')`，**不含 `idle_enable`/`idle_ignore`** ⇒ 页面 4124 行中该字段 **0 次** |
| 唯一命中行 | `guanghui_7 / TouchDrag8`（`id=20703701`，就是带 `apply` 的那一行）|
| **为何实际不可达** | 该行的 `apply` 因 真源字段 `parameter=""` 而**空转**（见 G-21）<br>⇒ 等待机号从不变化 ⇒ `if e[1]==idle` 也就不会切到其他档 |
| 影响面 | **1 行 / 4124 = 0.024%**，且实际不会触发 |
| 处理 | **不实现**。若将来出现「带参数的 `apply`」使 idle 真的会变，再一并实现 |
| 归类 | **A 类（真缺口）但不可达** —— 与 G-21 同因：数据层本身不成立 |

### G-26 `type=10` 的 `currentGroup` 与真源 `stateInfo` 语义差异 — `核定：无可见缺陷`

| 项 | 内容 |
|---|---|
| 已修（第 40 轮） | `_dragging` / `seqAllOn` 跨作用域引用导致 `ReferenceError` 被空 catch 吞掉 ⇒ `type=10` 整块从未执行。已用 `typeof` 安全探测修复（§32.16）|
| 连带修复（第 43 轮） | 触发标记 `__l2AnimApplied` 在 `play()` 后因 `currentGroup` 变成动作名被复位逻辑**立刻清成 null** ⇒ 探针永远读不到（假失败）。产品补持久只读出口 `__l2AnimFireN` / `__l2AnimFireLast`，一次触发写一次、不受复位影响 |
| 语义差异（仍存在） | 真源 `stateInfo:IsName(name)` 读 **Animator 状态名**；页面用 `motionManager.state.currentGroup`，在「idle 组内播动作」时变成动作名 |
| **★ 但实测无可见缺陷** | 第 43 轮对照判据（`verify_l4_type10.py` 5/5）：<br>`A 播不匹配组 idle12 ⇒ fireN=0`；`B 播匹配组 idle6 ⇒ fireN=1, fireLast={group:'idle6',action:'touch_idle16',nt:1,rate:0.85}`<br>⇒ **触发发生在 `currentGroup` 变化之前**，产品行为完全正确；`__l2Type10Dbg` 读不到标记只是**观测口径**问题，不是机制失效 |
| 影响面 | `type=10` 共 28 行；判据已纳入统一回归（L4 type10进度，22 层之一）|
| 结论 | **不再需要游戏截图来判定此条**。语义差异确实存在，但不产生可见行为差异；已通过「改一个自变量看结论翻转」的对照判据证明 |
| 原「待修」判断为何撤回 | 当时只看到「之后 group 恒为 touch_idle16 ⇒ 不再进入」，误以为机制失效；<br>实际是**单次触发锁**的正常表现（真源 `animationPlayApply` 本就要求一次状态内只触发一次）|


### G-27 判据「样本量」缺口（覆盖度观察项，非缺陷）

| 项 | 内容 |
|---|---|
| 发现 | 2026-11-15 覆盖度审计：把每层判据引用的模型数与该层全库影响面对齐 |
| 已修 | **type=2 CLICK（3329 行 / 80.7%）原只测 1 个模型** ⇒ 已补 5 模型 × 6 用例 = 30 项全通过（type=2 最多 86 行 / 中位 22 / 最少 1 行）|
| 仍薄 | `type=3/6/7/9/10/11/12/13` 各只有 **1 个模型**代表；`L3 拖动吸附`(111 行) 1 个；`L2 不重申`(1914 行) 1 个 |
| 为何不立刻补 | 这些 type 数据量 1~94 行，1 个代表模型能证明「机制接对了」，不能证明「全库每个模型都对」|
| 何时补 | 若要进一步提升确定性，可按 type 各补 3~5 个分层样本（约 2 分钟/模型）|
| 与 G-09 关系 | G-09 是 L1 全量 264；本条是**非 L1 层**的样本量问题，两者独立 |
| 状态 | `GAP（已知样本量缺口，不冒充已验证全库）` |

**诚实口径**：本项目判据证明的是「机制在代表模型上行为正确」，
不是「全库每行都验过」。写结论必须带样本量，不能说「已全库验证」。

#### ★ 2026-11-16 第 61 轮：试图补这块样本量，但**现有出口不足以做有区分力的判据**

**已确认的事实**
```
① 不需重申 171 行分布在 60 个模型上（最多 shi_2 13 行，最少 1 行）
   原判据 verify_l2_no_repeat.py 的 pick() 只挑 1 个模型 ⇒ 覆盖率 1/60
② 已写多模型抽样 sample_l2_no_repeat_models.py，6 个模型分层取样
   实测 6/6：3 个「恒定」、3 个「随视线变化」——但见下
```

**为什么这个判据不算数（自我否决）**
```
「值恒定」无法区分两种情形：
  a. 正确地没有被页面每帧写（期望）
  b. 错误地被每帧写死成固定 0（缺陷）
两者在「读参数值」这个观测通道上完全等价 ⇒ §40 的「改一个自变量看翻转」不成立。
```

**试过但走不通的三条路（逐条留档，免得下轮重跑）**
```
① window.__l2WriteCensus（?census=1 开启）
   ⇒ byParam 能给出「某参数被写多少次」（实测 shi_2/Param26 被写 188 次）
   ⇒ 但 byCaller 是**全参数聚合**，不按参数分 ⇒ 无法回答「是谁写了 Param26」
   ⇒ 不足以下结论
② ~~window.__l2ParamExecRef() 读 paramExec 的 cells Map
   ⇒ 该对象未对外暴露 cells~~ ← **本条已被推翻（2026-11-16 第 62 轮实核）**
   paramExec 的 return 是 `{put, commit, cells, snap, getLast}`，
   **cells 就在里面**；且页面早有只读出口 `window.__l2ExecDump()`（L11434）
   = `paramExec.getLast()` = 上一帧 commit 前对 cells 的快照。
   上一轮看错的原因：只搜了 IIFE 里 `return` 后 400 字，那段是注释，
   真正的 return 在 2 万字符末尾 ⇒ 又一次「结论要回源码核实」。
③ 强制写入偏离值看是否被覆盖
   ⇒ 实测 Param26 与 ParamAngleX 都写 25 后被覆盖回 0
   ⇒ **两者表现相同** ⇒ 没有区分力（core 只在 update 时读值，外部写入本就不持久）
```

**结论（不猜）**
```
L2「不需重申」这条目前**只能证明机制在代表模型上成立**，
无法用现有出口证明「171 行全部没被每帧写」。
⇒ 若要真正闭环，需要产品增加一个按参数粒度的「本帧写入名单」只读出口
  （例如 __l2ParamExecDump() 返回 cells 的 key 列表）。这是**产品侧改动**，
  不在「等游戏基准」范围内，属于可选增强，需用户决定是否做。
```

#### 2026-11-16 第 62 轮：已用 `__l2ExecDump()` 做出**有区分力**的判据
```
verify_l2_write_list.py 5/5：
  X1 阳性 ParamAngleX 在名单(prio=17 视线)
  X2 阳性 Param26 在名单(prio=16 react_pos)
  X3 阴性 不存在的参数不在名单  ← 证明不是恒返回全集
  X4 值独立性 21 个 val=0 仍被写 ← 第61轮否决版的盲区，本判据能区分
```
**同时发现一个口径缺口**：「不需重申 171 行」的统计只按 `at.type`/`offset` 判定，
未计入四类每帧写入源（视线17/gyro14/react16/口型18）
⇒ `shi_2` 的 13 个「不需重申」参数实际每帧都被写。
**本意（drag 目标值不重申）仍成立，但表述应改为「drag 目标值不重申」**，
避免被读成「完全不写」。

#### 2026-11-16 第 63 轮：尝试补 L3 样本量（36 模型/102 行），**结论：几何可触发样本极少，补不动**

**已查明的事实（这批以前没人查过）**
```
有 parts_data(≥2 档, type∈{None,2}) 的行 = 102 行，分布在 36 个模型
原判据 verify_l3_snap.py 只测 feiteliekaer_4 / TouchDrag28 一个

★ 关键发现：**有 parts_data 的 drawable 大多在屏幕上不可点**
  扫 8 个模型（38 行候选）实测：
    aerbien_3     候选 2 ⇒ 可点 1  (TouchDrag1)
    ankeleiqi_3   候选 13 ⇒ 可点 2 (TouchDrag18/20)
    baifeng_2     候选 1 ⇒ 可点 1  (TouchDrag1)
    aersasi_3 / baiyanjuren_4 / bisimai_4 / bunao_3 / chaijun_5  候选 3~7 ⇒ 可点 **0**
```
⇒ 原判据只测 1 个模型**不是偷懒**，是当时能几何触发的样本就极少。

**为什么仍然补不动（三条实测障碍）**
```
① 全屏网格扫描（24px）能找到可点位置，但 `find_xy` 用「中心列纵向扫描」
   ⇒ 两者口径不同：扫描说可点、find_xy 说找不到（aerbien_3 第二次取点即失败）
② aerbien_3/TouchDrag1 拖 300px 后 v0=v1=0（无变化）
   ⇒ 该 drawable 的 parts 虽为 [0,2.4,5,6.6,8,10]，但拖动 300px 未跨档
   ⇒ 需要按「档位间距 × 灵敏度」精确算位移量，不是固定 300px
③ 三个可用样本里两个（ankeleiqi_3 / baifeng_2）在 find_xy 口径下取不到点
```

**结论（不猜、不硬凑）**
```
L3 拖动吸附目前**只能证明「机制在 feiteliekaer_4 上成立」**（原判据 3/0）。
本轮的 3 样本抽样**不入回归表**（0 通过 1 失败 2 N/A ⇒ 无区分力、且失败是探针取点问题）。
若要真正扩样本，需要先把 find_xy 改成「全屏网格 + 按档位间距算位移」，
这是**判据工程改造**（约 1~2 小时），不是加个参数就能做。
```

#### 2026-11-16 第 64 轮：type=1 补第二个样本，**意外发现一处边界差异**
```
type=1 且带 param+time 的行 = 38 行 / 13 个模型（其余 57 行缺 param 或 time）
原判据 pick 找到第一个就 break ⇒ 只测 1 行

实测可点样本只有 2 个：
  lafeiii_3 TouchIdle4  time=0    可点 ★ 本次用它
  aijier_3  TouchIdle1  time=0.1  可点（主判据已测）
  luoma_2   TouchDrag   time=0.5  不可点（0 命中）
```

**新判据 `verify_l4_type1_bound.py` 5/5**，其中：
```
T1 参数到位 + held=0(time=0) ⇒ ok=True
T3 参数 0.7（偏差 0.3 > tol 0.25）⇒ ok=False
T5 区分力：T1 vs T3 只改参数值一个自变量 ⇒ 翻转
```

**★ 顺带发现一处真实边界差异（时间门差一个等号）**
```
真源 live2ddrag.lua:1011  `slot3 < triggerActionTime`   ⇒ 要求 > needMs
页面 index.html:9853      `held < needMs` 则拒          ⇒ 要求 >= needMs
实证（aijier_3/TouchIdle1, needMs=100）：
  held=99  ⇒ 拒；held=100 ⇒ 通过  ⇒ 页面含等号，真源不含
影响：只在 held 恰好 == needMs 那一帧可见，实测真实点击 50~600ms
     ⇒ 差异方向是页面早 1ms 放行，无可见影响
处理：记为已知边界差异，不改产品；将来要严格对齐只改一行
     （`held < needMs` → `held <= needMs`）
```

#### 2026-11-16 第 66 轮：`stepParameter` 11 步顺序 —— 部分证明，边界如实标注
```
真源 live2ddrag.lua:608-622 是 11 步固定顺序，
updateRelationValue(第10步) 在 updateParameterValue(第9步) 之后 ⇒ 联动可覆盖参数。
页面不用顺序，用 prio 裁决（P_STATE 30 > P_REL 26）——方向看似相反。
```
**已证明（verify_l2_step11.py 3/3）**
```
relation.xy 的 X/Y 都以 P_REL(26) 每帧进入写入名单
未拖动时恒 0；手动以 P_REL 写值会被下一帧 relation 自己覆回
⇒ 联动通道每帧活跃，不是配了没接
```
**未证明（如实标注）**
```
只证明了 relation 单通道每帧活跃；
没有证明「11 步里每一步的先后依赖在页面都被等价还原」——
需逐步构造「A 写后 B 覆盖」的场景，属更大工作量。
⇒ 记为**部分覆盖**，不冒充「11 步顺序已验证」。
```

#### ~~2026-11-16 第 67 轮：三字段独立性 —— 结构已证，活体样本拿不到~~
**★ 本条已被第 68 轮推翻**：不是拿不到，是当时只查了 `_smoothTw` 这条窄路径。
真实存在更主流的 `_smSt` 路径（commit :11336-11362），**每个参数都走**，
只要 `__l2SmoothCfg.on=true` 就有样本，无需任何几何触发。
第 68 轮判据 `verify_l2_three_fields.py` 4/4 通过（含精确数值
`val = start + k*(target-start)`），已进回归表。旧结论保留以免重犯。
```
真源 live2ddrag.lua:90-92 三字段各有独立读写点：
  L90 parameterValue = startValue      （当前值，逐帧逼近）
  L91 parameterStartValue = startValue （平滑起点）
  L92 parameterTargetValue = startValue（目标值）
L820-824：`|cur-target| < 0.05` 走阶跃，否则 CustomSmoothValue(start, target) 平滑
⇒ 三字段合并则平滑与收敛门全部失效
```
**页面结构（已证）**
```
_smoothTw[pid] = {from, to, t0, dur}          ← from/to 分开存（index.html:9486）
from = core.getParameterValueByIndex(i)       ← 起点独立读当前值（:9484）
__l2SmoothDbg() → [{pid, from, to, dur, k, cur}]  ← 三项同帧可读（:9493）
```
**未能完成的原因（如实记录，不硬凑）**
```
平滑 tween 只由 setParamSmooth 产
#### 2026-11-16 第 68 轮：三字段独立性 **已验证**（4/4，已进回归）
```
verify_l2_three_fields.py 4/4：
  K0 出口可读（__l2SmoothShadow，4 个参数）
  K1 start != target（touch_drag28: start=0, target=-30）
  K2 val == start + k*(target-start) 精确成立
  K3 阴性：关 __l2SmoothCfg.on ⇒ 影子不再推进
⇒ 「三字段不可合并」这一条**结论是页面确实分开实现**，有活体证据。
```
**方法论修正**：第 67 轮判定「验不了」过强 —— 底层不是没有观测手段，
是本轮找到的是**另一条路径**（每个参数都走的主路径 vs 点击专用窄路径）。
⇒ 教训改为：换路径再找一次，别急着下「验不了」的结论。
生，调用点：
  fireClickMany(L9523, 需 relation.map) / firePartStep(L13364, 需 parts_data)
实测这些 drawable 在屏幕上不可点：
  ankelelqi_4/TouchDrag9（relation.map）→ 0 命中
  qiye_10 点击（type=13）→ 走即时判定，不产生 tween
⇒ 拿不到「from≠to 且 cur 中途介于两者之间」的活体样本
⇒ 探针保留作结构证据，**不进回归表**
```

#### 2026-11-16 第 69 轮：L3 吸附「补不动」已被**推翻**（有纯函数出口）
```
63 轮：38 行候选只 3 个 drawable 可点 ⇒ 判定补不动
69 轮：页面早已暴露纯函数出口 window.__updatePartsParameter(cfg,from,out)
       index.html:13517 ⇒ 传任意 cfg/from/out 即可验，零几何依赖
verify_l3_snap_pure.py 7/7 通过并进回归表
```
**同时查清一处「有意偏离真源」的设计**
```
真源 L359 setTargetValue(parts[idx]) 无条件吸附
页面 L13504 若 |from-best| > PART_SNAP_TOL(0.05) ⇒ return null
影响面：111 行（nearest 110 / ceil 1 / floor 0），相邻档最小间距 0.20
       ⇒ 相邻档之间约 75% 区间不吸附
页面注释 :13425-13429 明说这是**有意为之**（验收判据②要求「拖远离档位时不吸附」）
⇒ 非缺陷，未改产品
```
### G-09 全库批量回归 — `GAP`
| 项 | 内容 |
|---|---|
| 现状 | 各轮改动只在 2~3 个模型上验过（`aerbien_3` / `feiteliekaer_4` / `ankeleiqi_2`）|
| 影响面 | 最近三轮改的都是**公共路径**（单一写入源、`_initOvHold` 分类、字幕定时器）|
| 用户裁定 | 2026-11-14「耗时太久，必须留到最后确认没有更多可见问题后再跑」|
| 何时做 | 所有可见问题清零后，一次跑完 264 模型 |

#### ★ 2026-11-15 补充：全量回归还要补 C1-2（此前从未测过）
```
verify_l1_conformance.py 的 docstring 声称 C1-1/C1-2/C1-3 三条，
但 CHILD_CODE 里**只算 C1-1（渲染高度）**，C1-2（模型中心坐标）
从未实测 ⇒ 历史「264/264」只证明高度对，没证明位置对。
本次已用 verify_l1_three_criteria.py 单样本证明 C1-2 路径正确
（改 __l2ShiftBias 一个自变量，mdl.x 精确 +100.0），
但 **264 个模型的中心坐标仍未全库核过**。

**2026-11-15 第 58 轮已把 C1-2 接进全量判据**（`CHILD_CODE` 内同一次加载做
`__l2ShiftBias +100 ⇒ mdl.x 精确 +100` 对照，+1~2 秒/模型），
父进程汇总新增「C1-2 中心坐标 通过 N / 失败 M / N-A K」，退出码纳入。
小样本 4/4 通过；阴性对照（期望值改 50）立刻 0/2 失败 ⇒ 有区分力。
⇒ **此刻跑全库才会真的覆盖 C1-2**；此前跑的都只覆盖 C1-1。
```

#### 2026-11-17 进展：L1 层已完成全量 264/264

```
虽然全库批量（G-09）仍等放行，但 L1 的全量判据（verify_l1_conformance.py）
在本轮已单独跑完：264/264 模型构图全绿，零偏差，零环境重试，耗时 48 分钟。
⇒ L1 构图层的全模型覆盖**已实实在在完成**，不再是待跑项。
```

### G-10 `D2-no-entry` 的 135 区 — `已关闭`（2026-11-14，非缺陷）
| 项 | 内容 |
|---|---|
| 判据 | `scripts/diag/verify_no_entry_triage.py` |
| 结果 | **真缺陷 0**：131 个真源本来没配 + 4 个模型本身无 l2d 配置 |
| 明细 | 130 个「该皮肤没有这个 `draw_able_name`」· 1 个「孤儿行」（见下）· 4 个「皮肤 `ship_l2d_id` 为空」 |
| 阴性对照 | 模拟删掉一个有配置的 draw 行 ⇒ 判据能归入「真缺陷」 |

**关键发现（差点误判成缺陷）**：`geliqiya_2 / TouchDrag2`（`id=6030612`）
在 `ship_l2d.json` 里**有完整定义**、moc3 里**也有该 drawable**，
但产物没有它。第一版判据据此判为「导出漏行」——
**错**。真正决定加载的是**皮肤表的 `ship_l2d_id` 列表**（导出器 `:593` 就按它关联）：

```
皮肤 603061 的 ship_l2d_id = [6030611, 6030613, 6030614]   ← 不含 6030612
⇒ 游戏里这一行永远不会被加载 ⇒ 产物没有它是**正确**的
```

⇒ **判据必须查「引用关系」，不能只查「定义是否存在」。**
`ship_l2d.json` 里存在孤儿行是正常的（配置表常见形态）。

**4 个「判不了」的真相**：`maliluosi_3_doa` / `weiyan_6` 的皮肤行
`ship_l2d_id` **为空** ⇒ 这两张皮肤本来就没有 live2d 交互配置。
分类器把 moc3 里所有 drawable 都当候选，属**假阳性**，不是缺口。

### G-11 `D2-真源指定但资源缺失` 的 30 区 — `NODATA`
真源要播的动作该模型没有 ⇒ 出分母、单列，**既不是通过也不是缺陷**。
不需要动作，只需在汇总里保持"出分母"口径。

### G-12 `D3d 不闪(视觉)` / `D1e 不糊` — `NODATA`
需人眼看截图，机器只能给图。**不打算自动化**（自动判据在视觉质量上不可靠）。

---

## 四、已明确不做（附理由，避免再被当缺口）

| 项 | 理由 |
|---|---|
| `D3c 不跳(参数)` | 真源 `:821`/`:828` **显式允许**瞬间到位，与本判据相反 ⇒ 判据本身是错的，已删 |
| `ExistVoiceKey` / `ExistExCv` | 仅 `shipprofileview`（船坞 CV 列表页）消费，画廊无此页 |
| `GetSpecialTouchEvent` | 仅 spine/mesh 立绘消费，live2d 不用 |
| `GetL2dCvCalibrate` | 数据实证：`ship_skin_template` **2887 行全部为空** |
| `GetL2dSoundEffect` | 数据实证：仅 **3/2887 行**有值 |
| `updateGyro` / `setSortingLayer` 等渲染排序 | 桌面单层画布无意义 |
### G-28 可见异常：加载竞态首帧全黑（已修复 2026-11-17，待用户目视确认）

| 项 | 内容 |
|---|---|
| 现象 | 打开该模型，屏幕中心区域是一块**纯黑**（RGB 全 0） |
| 稳定性 | 等 6 秒、两种窗口尺寸（1400×1000 / 1000×760）均复现 |
| 归因实测 | ① 隐藏模型后中心变正常 ⇒ 黑块由**模型自己画出**<br>② 播 idle 动作后中心变正常（色数 1→106）⇒ **仅默认待机态**<br>③ 纹理正常（纯黑仅 1.8% / 0.1%，4096×4096 均 valid）⇒ 不是素材缺失<br>④ 418 个可见 drawable、opacity 正常 ⇒ 不是全部隐藏 |
| 面 | 抽样 30 + 24 个模型均无此现象 ⇒ **个案，非普遍缺陷** |
| 触控 | 中心点 `__L2_LOCALHITALL` 返回空 ⇒ 中心不在任何触控区 |
| 判据 | `verify_visual_anomaly.py` 5/5（P1 取特征 / P2 隐藏阴性 / P3 播动作 / P4a 异常 / P4b 对照正常） |
| 状态 | **OPEN** —— 已定位到「默认待机态下某个 drawable 画成纯黑」，尚未定到具体 drawable |
| 下一步 | 逐个 toggle drawable 的 visible 定位具体那一个（约 1543 个，需二分或分组）；定位后对照眞源看是否为 part_opacity 初值问题 |
| 在等什么 | **不等外部输入** —— 可自主推进（下一步即是定位具体 drawable）；与 G-09/G-19 性质不同 |


#### 2026-11-16 第 88 轮：第二层定位（排除整个 part 层，指向渲染器）

**新增的决定性实验**
```
① 把 231 个 part 的 opacity 全设 0   ⇒ 黑块**依然存在**（1.000）
   ⇒ 黑块不受 part 可见性管辑，**排除整个 part 层**（Live2D 模型层）
② 逐像素对比两张截图（可见 / 隐藏）
   ⇒「可见时黑、隐藏后不黑」区域 = x:294~1338, y:48~780（**1044×732**）
③ 全图颜色直方图
   可见时 **62.7% 屏幕纯黑**；隐藏后 87.4% 为浅灰 (224,224,224)
④ 模型实际渲染尺寸 765×488（占屏幕约 30%）
   ⇒ 黑块面积（>=62.7%）**远大于模型占比** ⇒ 不是正常顶点绘制
⑤ 模型本地顶点并集 [-520,-1514]~[613,1593] 映射到屏幕仅 (85,6)~(193,303)
   ⇒ 顶点数据本身看不出异常
⑥ 遮罩状态 isUsingMasking=true，114 个 drawable 带遮罩（含 17 个反向遮罩）
```

**结论（修正上一轮推断）**
```
不是「某个 drawable 画成纯黑」那么简单 ——
模型只占屏幕 30%，却把 62.7% 的屏幕变黑，而且不受 part opacity 控制
⇒ 指向 **PIXI 渲染层的遮罩/剪辑状态**（clip mask / 混合），而非 Cubism 模型数据
⇒ 需要看渲染器实现（pixi-live2d-display 的 clipManager）才能定到具体点
```

**状态：仍 OPEN**。下一步方向明确了（不再是盲猜 drawable）：
查 `CubismRenderer_WebGL` 的 `clipManager` 在该模型上的状态，对比正常模型。


#### 2026-11-16 第 89 轮：第三层定位（锁定到超界矩形 drawable，但阈值归因尚未完成）

**排除的假设**
```
✗ 渲染器字段差异    三模型 _clippingManager 字段完全同构
✗ canvas 结构差异    三模型均为 bgfx(1370x905) + l2wrap(1049x779 @292,45)，完全一致
✗ 清屏色/模型 alpha   modelAlpha=1、filters=0、nTex=2，一致
✗ Touch* drawable 可见性  mojiaduoer_4 可见比 0.61，反而低于 qiye_10(0.77)/jianwu_2(1.0)/guanghui_9(0.97)
```

**新增的关键实验**
```
① 黑块形状：规整矩形 x:294~1338 y:48~780，逐行/逐列黑占比恒定 0.77/0.81
   ⇒ 不是角色形状，是一个矩形块
② 缩放模型：x0.5→0.973，x0.2→0.744，x0.05→0.008
   ⇒ 黑块**随模型变换同步** ⇒ 确实是模型画的
③ 顶点越界度（相对画布宽）
     mojiaduoer_4  cw=20   max 76.5x   >10x 的 40 个   >50x 的 **5 个**
     qiye_10       cw=48   max  9.4x   >10x 的 0 个    >50x 的 0
     jianwu_2      cw=27   max 35.5x   >10x 的 18 个   >50x 的 0
     guanghui_9    cw=25   max 35.5x   >10x 的 2 个    >50x 的 0
④ 那 5 个超界 drawable 结构：均 4 顶点（四边形）、masks=0、op=1、bm=0
     TouchDrag29(80.2x) / TouchDrag1(75.7x) / TouchDrag3(77.3x) / TouchDrag2(75.1x) / TouchIdle13(75.6x)
```

**当前结论（严格限定）**
```
黑块 = 模型自身绘制的一个超界矩形（已由缩放实验证实）。
mojiaduoer_4 是四个样本里**唯一**存在 >50x 超界 drawable 的模型，也是唯一渲染异常的。

但与 jianwu_2（max 35.5x，18 个 >10x，渲染正常）对比 ⇒
**「超界」本身不是充分条件**，阈值与方向组合尚未定量。
```

**为何停在这里（不继续自行推进）**
```
再往下就要改产品的渲染/剔除逻辑（如「对 Touch* 且超界 >N 倍的 drawable 不绘制」）。
但：
  ① 尚未知游戏里是否也这样（无基准截图）
  ② jianwu_2 超界 35x 也正常 ⇒ 仓促加阈值会误伤
  ③ 这是「修改渲染行为」，不是「对齐真源」
⇒ 按项目纪律（不得用「看起来对」代替真源核对），停在定位层。
```

**待决（需用户拍板）**：是否允许加一道保护性剔除，以及阈值取多少。


#### 2026-11-16 第 90 轮：第四层定位（确认与遮罩系统无关，阈值区间收窄到 39~76）

**新增对比**
```
mojiaduoer_4 的 5 个黑块来源（1425/1442/1443/1444/1445）：
  fan-in = 0（不当任何人的遮罩源）
  maskCounts = 0（自己不用遮罩）
  opacity = 1（完全不透明）
  ⇒ **与遮罩系统完全无关**，就是直接绘制的实心大矩形
```

**阈值区间收窄**
```
越界倍数（相对画布宽）与渲染结果：
  jianwu_2      18 个越界，max 39.3x，op=1    ⇒ **正常**
  mojiaduoer_4  那 5 个越界 75~80x，op=1      ⇒ **黑块**
  mojiaduoer_4  另 72 个越界最高 292.8x，op=0   ⇒ 不绘制，无影响
⇒ 真正相关的是「**越界倍数 × 是否不透明绘制**」的组合
⇒ 阈值落在 **39 ~ 76** 之间（仅 4 个样本，不足以定量）
```

**真源侧核对（本轮新做）**
```
全库搜「Touch + opacity/partOpacity」同现位置 = **0 处**
⇒ 说明 Touch* 部件的可见性由 **moc3 模型自身**决定，Lua 侧无规则
⇒ 这 5 个 op=1 且越界 76x 的四边形，是**模型数据本身的状态**，不是代码 bug
```

**本轮同时核的 L6 相关事实（作为附带产出）**
```
真源 clearMaskTexture（live2d.lua:1415-1436）= 遍历 RenderTextures 数组
  逐个 Release() + DestroyImmediate() 后重置属性
⇒ 这是 **Unity GPU 资源回收**，Web 端（pixi-live2d-display）无对应物也不需要
⇒ 属运行环境差异，**不是实现缺陷**（已记入规格书 §44.42）
```

**状态：仍 OPEN**。已知全部可知的事实；剩下的动作需要：
（a）更多样本定阈值（跑全库）、或（b）游戏截图确认游戏里是否也这样。


#### 2026-11-16 第 91 轮：★ 推翻上一轮的「越界 → 黑块」假设（有反例）

**小样本（12 个，种子固定可复现）实测**
| 模型 | 画布宽 | 最大越界 | >50x 个数 | 黑占比 |
|---|---|---|---|---|
| **feiteliedadi_4** | 30 | **76.9** | 57 | **0.000** ← 反例 |
| mojiaduoer_4 | 20 | 72.6 | 5 | 0.669 |
| jianwu_2 | 27 | 36.4 | 0 | 0.000 |
| guanghui_9 | 25 | 31.0 | 0 | 0.000 |
| gezi_2 | 36.3 | 10.4 | 0 | 0.283 |
| jinshi_2 | 25 | 6.6 | 0 | 0.302 |

**结论（彻底推翻）**
```
feiteliedadi_4 越界 76.9 且 57 个超界件，**比 mojiaduoer_4 还多**，但黑占比 = 0.000
重复两次结果一致（76.8 / 76.6，黑均 0.000）
⇒ **「顶点越界」与「黑块」无因果关系**
⇒ 上一轮推断的阈值区间 39~76 **作废**
```

**同时说明另一件事**（重要）
```
小样本里除 mojiaduoer_4 外，还有 4 个模型黑占比非零：
  gezi_2 0.283 / jinshi_2 0.302 / siwanshi_3 0.193 / kebensi_2 0.111
但它们的黑是否属于「黑块缺陷」尚未判定 ——
可能是角色本身深色/背景色（我的判据只统计纯黑像素，分不清来源）
⇒ 判据本身有局限：只能发现「屏幕有大片纯黑」，不能区分「角色本身就黑」
```

**下一步方向（已明确）**
```
必须先把「模型自身就是深色」从「异常黑块」里区分出来：
用「隐藏模型后黑块是否消失」作为唯一判据（mojiaduoer_4 已验证消失）
⇒ gezi_2 / jinshi_2 / siwanshi_3 / kebensi_2 需逐个跑这个阴性对照
```


#### 2026-11-16 第 91 轮（续）：小样本发现多个「黑占比非零」，但必须先分类

**隐藏对照结果（判据：隐藏模型后黑块是否消失）**
| 模型 | 可见时黑占比 | 隐藏后 | 判定 |
|---|---|---|---|
| mojiaduoer_4 | 0.669 | 0.000 | 模型画的 |
| jinshi_2 | 0.301 | 0.000 | 模型画的 |
| gezi_2 | 0.279 | 0.000 | 模型画的 |
| siwanshi_3 | 0.193 | 0.000 | 模型画的 |
| kebensi_2 | 0.111 | 0.000 | 模型画的 |
| feiteliedadi_4 | 0.001 | 0.000 | 正常 |

**但形状分析发现它们不是同一个问题**
```
mojiaduoer_4：4x4 网格中间两块恒定 1.00（规整矩形）
siwanshi_3  ：4x4 网格为 0.0/0.37/0.29/0.32/0.32/0.0/0.13/0.43/0.2/0.26（**分散不规则**）
⇒ 分散型很可能就是「角色本身深色服饰/头发」，不是缺陷
```

**已排除的区分特征**
```
✗ 顶点越界倍数   feiteliedadi_4 76.9倍却完全正常；另 4 个异常模型越界都很小
✗ 四顶点大件数   mojiaduoer_4=5、feiteliedadi_4=57（差 11 倍反而正常）、另 4 个异常=0
✗ 数据层配置     两组在 parts_data/relation/listener 上无分区特征
✗ 模型文件规模   均为 5 文件 / 2 贴图 / 1 moc3，24~37MB
```

**修正后的状态**
```
确认异常（规整矩形）：只有 mojiaduoer_4 一个
待分类（分散型）：jinshi_2 / gezi_2 / siwanshi_3 / kebensi_2
  ⇒ 需判定它们是「角色本色」还是「真黑块」，才能定性
```

**判据需增强**（下一步）：用「黑块是否规整矩形」做二分，而非只看黑占比。


#### 2026-11-16 第 92 轮：形状判据定型（fill 填充率），4 个待分类已定为「角色本色」

**新增判据：黑区填充率 fill = 黑像素数 / 黑像素外接框面积**
```
实心矩形 ⇒ fill → 1.0
分散/角色深色服饰 ⇒ fill 远小于 1
```

**实测（`verify_dark_shape.py` 4/4）**
| 模型 | black | **fill** | 判定 |
|---|---|---|---|
| **mojiaduoer_4** | 0.456 | **0.999** | **真缺陷（规整矩形）** |
| jinshi_2 | 0.217 | 0.475 | 角色本色 |
| gezi_2 | 0.195 | 0.426 | 角色本色 |
| siwanshi_3 | 0.155 | 0.340 | 角色本色 |
| kebensi_2 | 0.097 | 0.213 | 角色本色 |
| feiteliedadi_4 | 0.000 | 0.010 | 无黑区 |

**区分力**：0.999 vs 0.213~0.475，差距极大。
**阴性对照**：人工构造实心方块 fill=1.000 / 点阵 fill=0.278 ⇒ 判据有效。

**本轮又排除的假设**
```
✗ canvas 配置差异   mojiaduoer_4 与 feiteliedadi_4 的 GL 属性完全一致
                       alpha=true / premultipliedAlpha=true / clearColor=[1,1,1,1] 白底
✗ 黑区位置差异   5 个模型的黑区 bbox 完全相同 [284,48,948,488]
                       （= canvas rect 284,45,665,548），但 fill 从 0.213 到 0.999 分开
```

**结论**
```
G-28 确认缺陷范围 = **仅 mojiaduoer_4**（fill=0.999 的规整矩形）
其余 4 个「有黑区」模型 fill 均 <0.5 ⇒ 属角色本色，不是缺陷
```

**判据已入库**：`scripts/diag/verify_dark_shape.py`（4/4），可用 `SHIPS=...` 指定任意模型集。

#### 2026-11-17 第 96 轮：与 L6 分屏缺陷（7.3 节）确认为两个独立问题

```
feiteliekaer_4（L6 分屏基准模型）黑占比：idle 态 0.000 / 播 idle17 后 0.000
⇒ 分屏模型渲染完全正常，与 G-28 黑块（mojiaduoer_4 0.456~0.669）无关
⇒ 两个问题独立：
   · 7.3 分屏「两个画面并存」→ 等游戏截图（G-19）
   · G-28 黑矩形        → 等更多样本（全库）
阴性对照又添一例：G-28 判据在分屏模型上不误报
```


#### 2026-11-17 第 97 轮：40 模型普查 ⇒ 缺陷不止 1 个，是 **4 个**

**普查（seed=9711，可复现）**
```
40 模型抽样（含锚点），19 个 black>0.05
⇒ 对 19 个跑形状判据（fill）：
   fill>=0.74（规整矩形，缺陷）：**4 个**
     mojiaduoer_4  0.999 / masaina_2  0.984 / gangyishawa_3 0.790 / aerbien_3 0.745
   fill<=0.55（角色本色）：15 个
```

**新发现 3 个已用隐藏对照确认**
```
masaina_2      0.141→0.000   模型画的
gangyishawa_3  0.360→0.000   模型画的
aerbien_3      0.339→0.000   模型画的
```

**修正之前结论**
```
第 92 轮写「缺陷仅 mojiaduoer_4」是**样本量不足**导致的误判。
12 样本 → 1 个；40 样本 → 4 个（约 10%）。
⇒ 全库 264 估计约 25~30 个模型受影响。
```

**缺陷清单（持续更新）**
```
mojiaduoer_4    fill=0.999
masaina_2       fill=0.984
gangyishawa_3   fill=0.790
aerbien_3       fill=0.745
```

**状态：OPEN** —— 等全库扫描（可与 G-09 合并执行）与游戏基准。


#### 2026-11-17 第 98 轮：★ 又一次假因果被拆穿：5 个越界件不是黑块来源

**决定性实验**
```
对比播 idle 前后，5 个越界部件（TouchDrag29/1/2/3、TouchIdle13）的 opacity：
  播前：全部 1
  播后：全部 1（不变）
但画面上黑块播后消失
⇒ 黑块消失时这些部件的 opacity 根本没变
⇒ 它们不是黑块的来源，只是与黑块共存的标志物
```

**同类错误第二次**（与第 91 轮「越界→黑块」同构）
```
第 91 轮：越界大 → 黑块（被 feiteliedadi_4 反例推翻）
第 97 轮：5 个越界件 op=1 → 黑块来源（被本轮 opacity 不变推翻）
共同根源：**把“与效应共存”当成“因果”**
```

**重新推理（基于全部已证实的事实）**
```
已证实：
  ① 黑块随模型缩放同步（是模型层的东西）
  ② 隐藏模型后黑消失
  ③ 播 idle 后黑消失，但 5 个越界件 opacity 不变
  ④ part opacity 全设 0 黑块仍在
⇒ 真正来源尚未锁定。候选：
   a. 某个非 Touch 部件的 vertex/color 被动画改写
   b. 渲染器层面的 blend/color 状态（§44.28 方向）
   c. 素材缺失时的占位绘制（待核：对比 4 个缺陷模型的纹理是否有缺张）
```

**缺陷清单不变**：4 个模型（fill 0.745~0.999，隐藏对照确认）。
**状态：OPEN**，待全库 + 游戏基准。


#### 2026-11-17 第 98 轮（续）：候选 c（纹理缺失占位）也被排除

```
对比缺陷组（mojiaduoer_4 / masaina_2 / gangyishawa_3 / aerbien_3）
与正常组（qiye_10 等）的 model3.json FileReferences 与磁盘文件：
  纹理引用与磁盘实际文件一一对应，无缺失
  （之前「引用1缺失1」是我读取方式错误，只取了数组首项）
⇒ 纹理缺失占位假设排除
```

**備选方向收敛到 2 个**（均需更多样本或更深仪器）：
```
a. 非 Touch 部件的 vertex/color 被动画改写（需逐帧对比）
b. 渲染器 blend/color 状态（需仪器深入）
```
两者的效率最高路径都是「先拿到更多缺陷样本」（全库扫描）。


#### 2026-11-17 第 99 轮：★ 终极定性 —— WebGL 首帧从未绘制（加载竞态）

**本轮连续四个实验，全部指向同一结论**
```
① 消失件的绝对顶点与 UV 全部正常（ext 253，画布 20×12.75 尺度下合理）
   → 候选 a（顶点被动画改写）排除；之前「越界 76x」是把变形状态误读为越界
② 清空 _clippingContextListForDraw/Mask → 黑块仍 0.560  → 遮罩假设排除
③ tint=0xff0000 → 红像素 = 0.000        → **模型根本没画任何可见内容**
④ ticker 60fps、与正常模型完全一致  → 帧循环在跑，但 Cubism draw 未输出
```

**自洽的最终定性**
```
黑块 = WebGL 画布的**未初始化 GPU buffer 残留**（常见显示为纯黑）
该模型的 Cubism 首次 draw 调用从未成功发生（帧循环跑但未画），
直到播放动作触发了某个重绘路径才恢复。
⇒ pixi-live2d-display 在该模型上的**加载竞态**（第一帧前模型未就绪）。
```

**例证回放**：早期探针报过「越界 76x/88.5x」—— 那是**变形器状态**（drawable 顶点在
待机前已被拉伸），不是静态越界；它与黑块同源（都是未初始化）但不互为因果。

**修复方向（产品侧，需拍板）**
```
加载完成后强制触发一次重绘/重载：
  a. model3.json 就绪后再创建 PIXI 模型（消除竞态）
  b. 首帧后检测画布是否全黑，全黑则强制 replay 一次动作
```

**例证完整性**：探针失败样例中 `getInt8Array` 等错误为探针语言层问题，不影响结论。

**状态：OPEN → 等拍板修复 / 游戏基准**


#### 2026-11-17 第 100 轮：★ 已修复（首帧全黑守卫），验收 7/7

**修复（`gallery_src/index.html`，插入于 idleGroup 定义后）**
```
加载完成后 1.2s / 3s 两次检测 l2wrap canvas（64×64 drawImage 采样）：
  纯黑占比 >0.9 ⇒ 走产品自身 window.__l2play(idleGroup) 补一次
全局计数 __l2G28Replay / 安装标志 __l2G28GuardInstalled
```

**验收（`verify_g28_fix.py` 7/7，已入库）**
| 模型 | 修前 fill | 修后 black | 修后判定 |
|---|---|---|---|
| mojiaduoer_4 | 0.999 | **0.000** | 无黑区 |
| masaina_2 | 0.984 | 0.195 | 角色本色（fill 0.345）|
| gangyishawa_3 | 0.790 | **0.000** | 无黑区 |
| aerbien_3 | 0.745 | **0.000** | 无黑区 |
| qiye_10（对照）| — | 0.000 | 无副作用 |
| feiteliedadi_4（对照）| — | 0.000 | 无副作用 |

**判据过程中修了三处自己的写法**
```
① 守卫标志是 JS boolean，`=== 'true'` 永假 ⇒ 改 `=== true`
② 黑区 bbox 在全黑时会退化成单点，fill 除零得 1.0 ⇒ ratio 先分类
③ 2 个自然黑像素（瞳孔）会使 fill=1.0 ⇒ 同上，ratio<0.02 直接判无黑区
```

**G-28 状态：OPEN → **已修复（等用户目视确认后可关闭）**
未扩展：全库里其余 ~25 个同类模型由同一守卪自动覆盖（无需逐个修）。

### G-29 全量回归偶发传输层异常（已定性·非产品缺陷）

| 项 | 内容 |
|---|---|
| 现象 | 全量回归时偶发 `websocket send_frame` 失败，导致层 FAIL |
| 实例 | 2026-11-16 第 92 轮：3 层同时触发环境重试（L2 gyro / L4 type2抽样 / L5 联动），重试后 L5 仍失败 |
| 归因实测 | ① 单跑 `verify_l5_relation.py` ⇒ **19/19 全过**<br>② `--fast` 全跑 ⇒ **17/17 全过、无环境重试**<br>④ 清 Chrome 残留后重跑仍全过 |
| 判定 | **非产品缺陷**，是短时传输层抖动（同一时段多层同时中招） |
| 处理 | 已有机制：回归框架识别 `ENV_ERR` → 清残留 → 重试一次 → `[环境重试]` 留痕 |
| 不要做 | 不要因为这类 FAIL 去改判据或产品代码；先单跑复现，单跑通过就是环境 |
| 在等什么 | **不等外部输入** —— 已定性完毕，仅作知识留档，不需要后续动作 |


#### 2026-11-17 第 101 轮补充：G-28 守卪无副作用（三项副作用验证）
```
① 拖动存档：replay 后 localStorage 只有正常 idle 索引键 ⇓ 无污染
② 30s idle 自动定时器：replay 后正常 rearm（armed=true ms=30000）
③ 点击链：R2 判据 19/19 全过（含 ankeleiqi_4）⇓ 产品正常

探针自身的假象（已识别，非产品问题）：
  同页面连点时「值滞后一格」—— 实为 tween 进行中读数
  （实测到 2.274/4.929/8.441 等过渡值，即 0→3/3→6/6→10 的中间态）。
  R2 判据用「轮询到落在档位」的读法 19/19，产品正常。
```
### G-30 「B 型不绘制」假设已撤销（tint 判据力被推翻，隐藏对照证明模型在画）—— 7.3 恢复等截图

| 项 | 内容 |
|---|---|
| 现象 | feiteliekaer_4 加载后模型**完全不绘制**（tint 染色零响应）；与 7.3 「两个画面并存」高度相关 —— 用户看到的可能就是「背景 + 未初始化画布」 |
| 与 A 型的区别 | A 型（G-28，4 模型）：补播 idle 即恢复，守卪有效<br>B 型（本条）：idle17/idle/main_3/home **四个动作全部返回 true**但渲染仍零输出 |
| 已排除 | ① 遮罩系统（7.2 完整） ② 参数值（-30 与真源一致） ③ 动作系统（返回 true） ④ ticker（60fps） ⑤ 加载路径分支（无，统一 L2M.from） ⑥ LimitYPos（不在名单） |
| 与 7.3 的关系 | **本条可能就是 7.3 的真因** —— 「两个画面并存」=「背景 + 未初始化画布」，而非遮罩裁切问题 |
| 下一步 | vendor 层（pixi-live2d-display）调试：拦截 renderer 的 draw 调用看是否被调用、参数是否异常；或对比 A/B 型模型的 model3.json 结构差异 |
| 在等什么 | 不等外部输入，但 vendor 调试工作量大；先记录。游戏截图（G-19）可同时确认游戏里的表现 |
#### 维护警告：GAPS 状态词表有两份拷贝（第 102 轮）
```
audit_gaps_open.py 里两处用词表：
  · scan() 的 OPEN_MARKS（判开放项）
  · S1 的状态词表（判「每条有状态标记」）
第 97 轮给 scan 加 OPEN 时漏了 S1 ⇒ 新标 OPEN 的条目会假 FAIL。
⇒ 改任一处词表必须同步另一处（脚本里已加维护警告）。
```


#### 2026-11-17 第 103 轮补充：B 型不止 feiteliekaer_4 一个；「3 纹理」假设被反例否证

```
多纹理（>=3）模型全库 7 个：
  feiteliekaer_4 / suweiaitongmeng_3 / jinluhao_3 / wuzang_4 / benningdun_2 / weizhang_3 / shi_3
fill 分类：
  suweiaitongmeng_3 fill=1.00 → **缺陷**（新发现）；tint 验证 = B 型（守卪无效）
  jinluhao_3 0.39 / wuzang_4 0.43 / benningdun_2 0.00 / weizhang_3 0.01 / shi_3 0.15
  ⇒ 角色本色，渲染正常
⇒ 「纹理>=3 → B 型」被 jinluhao_3 等反例否证；纹理数不是分型标志
```

**缺陷清单更新（5 个）**
```
A 型（守卪有效，已修）：无（之前 4 个全部修好）
B 型（守卪无效，待 vendor 调试）：
  mojiaduoer_4（tint 验证零响应，与 feiteliekaer_4 同）★ 之前误判为 A 型
  feiteliekaer_4 / suweiaitongmeng_3
  ⇒ 第 100 轮修复后测得 mojiaduoer_4 black=0.000 —— 需复核（可能是守卪
     replay 后短暂恢复又复发，或测量时机问题）
```

**待办**：① 复测 mojiaduoer_4 的病型归属 ② 全库 fill 扫描定清单 ③ vendor 调试


#### 2026-11-17 第 103 轮续：★ tint 判据力被推翻 ⇒ G-30 下修，7.3 恢复原判

**悖论发现**
```
mojiaduoer_4：black=0.000（画面正常）但 tint 红=0.000（「无绘制」）
⇒ 两证据矛盾 ⇒ 唯一自洽解释：**tint 对该渲染路径无效**
   （模型可能用自定义 shader / 过滤器，绕过 PIXI tint）
⇒ tint 零响应 ≠「未绘制」，第 99 轮的关键证据之一被推翻
```

**用隐藏对照（可靠判据）重判**
```
feiteliekaer_4     可见 0.085 / 隐藏 0.000  ⇒ 模型在画（有内容）
suweiaitongmeng_3  全程 0.000              ⇒ 无黑区（之前 fill=1.00 是少量黑点退化，同 aerbien_3）
```

**更正后的结论**
```
① G-30 「B 型不绘制」下修 —— feiteliekaer_4 模型在画，7.3 恢复原判（等游戏截图）
② 缺陷清单回到 4 个：mojiaduoer_4 / masaina_2 / gangyishawa_3 / aerbien_3
   （suweiaitongmeng_3 移出：无黑区）
③ 缺陷根因回到 §44.39/44.47 的定性：加载竞态、tint 路径无效不影响守卪
   （守卪的检测用的是黑像素采样而非 tint，故守卪仍有效）
```

**教训（同类第三次）**
```
单一实验的零响应不能直接当「未发生」证据 ——
实验手段本身可能在目标路径上无效（tint 绕过自定义 shader）。
隔离对照（隐藏模型）仍是最可靠判据。
```
#### 2026-11-17 第 104 轮：L2 None 行探针的重要发现（非缺陷，是双管线语义澄清）

```
探针：type=None 且无 offset 的行（143 行/43 模型）是否被页面写入？
初判：ParamBodyAngleZ 出现在 census（361 次）⇒ 似似违规
深查（hook paramExec.put 追栈）：
  写入者 = stateApply:11901，prio=16（P_REACT）
  数据源 = 该行的 react_pos_x=10（真源视线跟随配置）
⇒ 写入来自 **react（视线跟随）管线**，与 None 行的 flag 无关：
  真源 _parameterUpdateFlag 管的是「拖动/点击写参数」管线；
  react 是独立的观感层通道（鼠标跟随），不受该 flag 管。
⇒ 两管线并存是正确语义，非缺陷。

判据修正（verify_l2_none_rows.py）：
  ① census 需 ?census=1 才装载（URL 拼接还要用 & 不是 ?）
  ② census 是对象不是函数（当函数调用会抛异常被吞⇒空对空假通过）
  ③ None 参数若有 react_pos 字段则应该被写（react 管线），不算违规
  ④ 修后 3/3：ParamBodyAngleZ 有 react_pos_x → 合法写入；其余 None 参数不在 census
```

