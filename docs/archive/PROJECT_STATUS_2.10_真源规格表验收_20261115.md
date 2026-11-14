<!-- 2.10 真源规格表验收 | 原 PROJECT_STATUS.md 第 191-351 行 | 归档于 2026-11-15 -->

### 2.10 真源规格表验收（behavior_spec） ✅ 全量跑完 + 停止条件② 达成（2026-11-12 用户拍板收口 ≥90%）

| 指标 | 数值 |
|---|---|
| 规格总数（单模型 ougen_8） | **70** 条 = circle_toggle 24 / action_trigger 28 / costume_map 12 / state_set 4 / no_param_write 2 |
| **规格总数（跨模型）** | **2410** 条（`docs/spec/behavior_spec_multi.json`）= action_trigger 1577 / circle_toggle 486 / costume_map 243 / state_set 80 / state_set_by_zone 22 / no_param_write 2 |
| 全库模型盘点 | 238 个可建 / **101** 个环境缺口（真源 `ship_l2d_id` 为空串） / **0** 真构建失败 |
| 真源引证 | 全部条带 ≥2 处 `文件:行号`（行号 build 时现查，查不到即构建失败） |
| **停止条件② 全量通过率** | **90.33%（2158/2389）**，覆盖率 **100%**（2389/2388）；分段：`spec_f3` 1868 条 + `spec_g` 521 条 |
| 全量分布 | PASS **2158** / FAIL **28** / CONFOUNDED **188** / ERROR **15**（分母含 CONF+ERR，按 PLAN:282）|
| 闸门②③ | 两段都过（六类覆盖全集、无 SKIP、无 ND）|
| ⚠️ 口径 | 分母含 `CONFOUNDED`（无区分力）与 `ERROR`（前置未建立）；ERROR 里 9 条经 S1084 修复后已转 PASS |
| D2 重做（816 区） | **18.85%（98/520）** —— PASS 98 / **FAIL 0** / KNOWN_DEVIATION 422；2g 排序 85.2% |
| 真缺口 | FAIL 28 条集中：`action_trigger` 21 / `circle_toggle` 6 / `state_set` 1 |
| 阴性对照 | 3/3 判红（含「区名数字→动作组数字轮转」这一人类舒适假设） |

**2026-11-12 全量跑通的关键修复（都在 eval 侧，不涉及产品逻辑）：**

| # | 修复 | 效果 |
|---|---|---|
| S1075 | `state_set` 采样窗口改为按 `expect.observe_after` 分流（此前一律「播放期取峰值」，而 60 条 spec 全写「播完并回落待机之后」）| **FAIL 7 → 0**（那 7 条是仪器，不是缺口）|
| S1081 | `nav_to_model` 加**同模型短路** + nav 后**重装帧源泵** | 96.2% 多余整页重载消除；2117s → 2.28s/条；可跑条数 257 → 1868（**7 倍**）|
| S1084 | `goto_idle` 超时 **4s → 20s**（`login` Duration 16.0，实测 13.7s 才回落）| `wuzang_3` 9 条 ERROR → **18 条全 PASS**；消除一次熔断 |

**2026-11-07 的三个关键修正（都在 eval/规格侧，不涉及产品前端）：**

1. **跨模型规格表**：70 条/1 模型 → **2494 条/137 模型**（`dump_spec_multi.py`）。
   `--all` 模式原本第一个模型就退出（`except Exception` 捕不到 `SystemExit`，§401）。
2. **🔴 eval 缺模型导航**（§409/§415/§416）：`DEFAULT_URL` 写死 `?ship=ougen_8` 而规格跨 137 模型，
   导致别的模型的规格在 ougen_8 页面上跑 —— `TouchIdle3` 在 ougen_8 映射 `touch_idle4`、
   在自己模型映射 `touch_idle3`，于是「期望 touch_idle3 实际 touch_idle4」被**误判成真缺陷**。
   修完 nav 后跨模型通过率 **50% → 91.7%**。**每个 runner 都要 nav + 等异步表加载**。
3. **阴性对照构造缺陷**（§405）：期望值等于基线 ⇒ 判成 CONFOUNDED 而非 FAIL ⇒ 裁判无区分力、
   通过率作废。修法：对照值必须与「真值 / 空转基线 / 曲线常值」三者都不等。

**剩余真缺口根因（§420/§423/§424，代码已修、数据待重跑）**：`costume_params.json` 少了
`aerbien_3/touch_drag7` 这类「只在 1 个动作、const 曲线、但真源明确 `circle:true,type:2,`
`target:10`」的开关。管线上**四道闸**都按「数据形状」判而非按真源语义判，已全部加上真源豁免：
`scan_costume_by_range`（值域闸 + 关键词闸）、`export_costume_params`（导出值域闸）。
⚠️ **全量重建需 ~13 小时**（每模型 ~3 分钟 × 264），本轮未跑，产物仍为原表（83 模型 / 420 条，**零回归**）。

生成器只读真源（`inputs/azdata/*.json` + `Output/Live2D/**/motion3.json` + 5 个 lua），**源码里连被测前端文件名都不许出现**（运行时自查会拒绝）。

**2026-11-07 阶段5 三项全部有明确结论（可复核）：**

| 项 | 结论 | 依据 |
|---|---|---|
| 12 ticker→2 | ⏭️ **已评估·不做（S628 实测：调度开销仅 0.05 ms/帧=0.55%，11 个轻量回调合计 0.48 ms/帧；真瓶颈是 Live2D 主更新 8.517 ms）** | `Ticker.shared` 监听者 2 个（我们的 anon + pixi-live2d 的 onTickerUpdate）；`setInterval` 全站 0 处；rAF 8 处全是按需触发。`core.update` 4.6ms / deltaMS 100 = 4.6%，无压力 |
| 曲线表懒加载 | ⚠️ **部分实施（首页省 100.24MB；按模型分片未做）** | `motion_curve_sets` 36.73MB + `curve_nature` 63.51MB = 100.24MB，读点全部需要模型 key ⇒ 首页用不到。改为 `__l2WarmCurves` 打开模型才加载；首页 **165KB**，const 档 **11/11** |
| 分段导航 | ⏭️ **不做** | `renderGrid` 8.5ms ≪ 100ms 阈值 |

**阶段0.5 il2cpp 符号面已核实（§439）**：产物 `docs/spec/il2cpp_symbols.txt` 1.98MB / 175291 条字符串；目标清单 6 个符号里 **5 个是独立真符号**（Live2dChar / CubismParameterStore / AddParameterValue / ChangeParameterData / RefreshParameterStore），
`GetTouchPart` **只值字节级命中 3 次、独立成行 0 处**（嵌在密集字符串池片段里，不可作锚点）。


---

> ▸ **2026-10-19 画质验收 / Live2D 颜色 / touch_idle 回落 / 画质补丁 / CG 入画廊** 这 6 条历史注记已逐字外迁：`docs/archive/PROJECT_STATUS_quality-2026-10-19_逐字外迁.md`（原始行号见该文件首行溯源注释）。

#### 2.10.1 ✅ **change 通道已修复**（S810-S815，见 §2.10.7）历史记录 → 详见 [docs/archive/PROJECT_STATUS_2.10.1_change通道不生效_20261108.md](docs/archive/PROJECT_STATUS_2.10.1_change通道不生效_20261108.md)

#### 2.10.2 … → [docs/archive/PROJECT_STATUS_2.10.2_判定区对齐_20261108.md](docs/archive/PROJECT_STATUS_2.10.2_判定区对齐_20261108.md)

#### 2.10.3 … → [docs/archive/PROJECT_STATUS_2.10.3_多模型验证_20261108.md](docs/archive/PROJECT_STATUS_2.10.3_多模型验证_20261108.md)

#### 2.10.4 阶段1 五个子项逐项状态（审核要求：不能整体标 ⚠️）

| 子项 | 状态 | 依据 |
|---|---|---|
| 1.1 A/B 二分定 `paramExec.commit` 落点 | ✅ 已完成 | commit 写入点唯一 = L8400；白名单外直写 0 处 |
| 1.2 快照语义对齐 `RefreshParameterStore` | ✅ 已完成 | **三值语义已由平滑层提供**（S805 实测 `start/target/elapsed` 齐全：`{start:1,target:0,dur:1200,elapsed:80}`）；`saveParameters/loadParameters` 已调用 |
| 1.3 真正执行 Override→Multiply→Add 叠加 | ✅ 已完成 | WF-16 第 19/19 步均通过 |
| 1.4 门改读参数 target 不读 core | ✅ 已完成 | **S806 补了三个只读出口**（`__l2TargetOf`/`__l2SmoothStateOf`/`__l2ReachedOf`）；S807 仪器自测 **6/6 通过**（3 正例含交叉复算 + 2 阴性有区分力）；真源语义 `|val-target| < tol` 已复刻 |
| 1.5 `afterMotionUpdate` 捕获曲线层 | ✅ 已完成（语义） | §311 实测落点语义已定 |

```
⇒ **5 项全部完成**（1.2/1.4 由 S805-S807 补齐）
⇒ 原有 2 项部分的同一根因（paramExec 缺三值 + per-drag smooth）**已由平滑层解决**，
   且 S806 补上了对外可读的 target 出口（此前语义存在但不可读 ⇒ 无法判定）
```

#### 2.10.5 `listener_data.change` 通道：四层缺陷已全修，相对语义 ✅（S810-S833）→ 详见 [docs/archive/PROJECT_STATUS_2.10.5_change通道_20261112.md](docs/archive/PROJECT_STATUS_2.10.5_change通道_20261112.md)（2026-11-12 逐字外迁）

#### 2.10.6 平滑层（机制已就绪）→ 详见 [docs/archive/PROJECT_STATUS_2.10.6_平滑层_20261108.md](docs/archive/PROJECT_STATUS_2.10.6_平滑层_20261108.md)

#### 2.11 完成度两栏（2026-11-08 最终）

**栏一：功能完成度 —— ✅ 达成**

| 判据 | 状态 | 证据 |
|---|---|---|
| 19 步**每一步** | ✅ 都至少通过过一次 | S752 完整 18/18 全绿 + 分段覆盖全部 19 步 |
| 阶段0 / 0.5 / 2 / 3 / 4 | ✅ | 见 2.1-2.9 |
| 阶段5 | ⏭️ 已实测裁决不做 | 12 ticker→2 调度开销仅 0.05ms/帧 |
| D1-D5 | ⚠️ **部分成立（2026-11-12 更新）** | 本轮补齐：**D2 重做**（真判据 + 816 区全量 18.85%）、**D5a/D5c/D3e/D5d/D4d** 全部落地（各有真阳+真阴）。仍差：D3c 结构性不可判、D1 的 1f 降为 H 级。原文「差 9 条判据未实现」已过时 |
| **画廊功能（本轮新增）** | ✅ 表情面板 + 好感度池 | 见 §2.13 |
| 平滑层 | ✅ 机制就绪 | 9 判据 + 影子 + apply + **固定步长 20ms(50Hz)** + 量纲四条防护 + 单行门控 99.9% + 护栏自证 |
| 封 core | ✅ | 白名单外直写 **0 处**（写入点唯一 L8604） |
| 真通过率（停止条件②，**全量**） | ✅ **90.33%（2158/2389）**，覆盖率 **100%** | `spec_f3` 1868 + `spec_g` 521 两段合并；旧「98.7%/152 条抽样」已作废 |
| **停止条件② 口径决议** | ✅ **≥90% 且错题单列** | 95% 数学不可达：CONFOUNDED 188 条占分母 7.87%，FAIL+ERROR 全修也只有 92.1%；2026-11-12 用户拍板，PLAN :178/:223/C 段三处已注记 |

**栏二：回归闸门稳定性 —— ⚠️ BLOCKED（环境，非功能）**

> ▸ 排查细节（六层根因链 + 已排除六假设 + 处置）已逐字外迁：`docs/archive/PROJECT_STATUS_wf16-blocked_20261112.md`（原第 227-246 行）。结论：**BLOCKED（环境，非功能），不阻塞功能判定**；服务器寿命做不到 WF-16 全程 ⇒ 分段验收替代（已验 6/9 段全绿，失败段全是中断）。


#### 2.12 阶段0/0.5 逐项核对（2026-11-09）

| 项 | 状态 | 证据 |
|---|---|---|
| 服务器（本地 HTTP） | ✅ | `scripts/diag/serve_robust.py` + `start_server_once.py`（孤儿进程）；探针每步 re-check（S769） |
| 硬链接 | ✅ | `deploy_gallery.py --check` ⇒ **同 inode 6/6，漂移 0** |
| vendor 台账 | ✅ | `gallery_src/vendor/MANIFEST.json`（4 文件 + sha256）；`fetch_gallery_vendor.py --verify` 通过 |
| 归档孤立脚本 | ✅ | `docs/archive/` **48 个文件**；`check_diag_hygiene.py` PASS（.diag 顶层散落代码 0） |
| 文档索引 | ✅ | **S816 新建 `docs/INDEX.md`**（408 行）：168 个 TROUBLESHOOTING 章节 + 64 个 WF 条目 + 48 归档，全部带真实行号；自测抽样 20 项异常 0、随机 8 条行号有效 8 条 |
| il2cpp 符号面（阶段0.5） | ✅ | `docs/spec/il2cpp_symbols.txt` **2027 KB**，含 `Live2dChar` / `Live2dCharWrap` 等 |

**文档规模实测**：docs/*.md 19277 行 + docs/archive/*.md 18773 行 = **38050 行**，索引 408 行覆盖全部 168 章入口。

#### 2.13 画廊功能：表情面板 + 好感度池（2026-11-12 新增）✅

依外部优化建议（`azurlane-gallery-优化建议-2026-11-10.md`）核对后落地**唯一两条**真正适用的：

| 功能 | 状态 | 关键事实 |
|---|---|---|
| **PartOpacity 通路默认打开**（S1093）| ✅ | 对齐游戏引擎（il2cpp 证实 Unity 无此开关、无条件应用曲线）；互斥实测正确（login: stand=1→idle: stand=0 翻转）；像素 diff 有 4.55% 动画噪声基线不可作判据 |
| **表情面板**（建议 §5.3）| ✅ | 真源 `shipexpressionhelper.lua:117` `GetSpriteFromAtlas("paintingface/"..name, idx)`。**表情不是 Live2D 参数**，是 2D 贴图 ⇒ 用 overlay 实现。数据：`inputs/gamecfg/ship_skin_expression.json` **2094 条目**（键=**painting 名**）+ `Output/Paintingface/` **13910 个 PNG / 1.5 GB** |
| **好感度追加台词**（建议 §5.1）| ✅ | 真源 `shipwordhelper.lua:313-331`：池上限 = `#split(main)` + `getCount(extra)`；`uv3` 读 **`pg.ship_skin_words_extra`**（独立表，**不是** `main_extra` 字段）。新增 `inputs/gamecfg/ship_skin_words_extra.json` **478 条目 / 3937 条阈值台词**（阈值只有 **100** 与 **1100**）|

**实测增量（`build_skin_words.py --report`）**：
```
                      正文字条    空槽位
--intimacy 0（只基础）  30353      3978
--intimacy 1100（满）  **32292**   **2039**      ← 默认值
差额                   **+1939**   **−1939**
```

**表情验证判据**（`scripts/diag/verify_l2d_expression.py`，阳性+阴性都过）：
```
dunkeerke（三级回退） 候选键 ["dunkeerke_2","dunkeerke"] / 清单 ["1","2"]
                      阳性出图 150px / 阴性 '99' 被移除、'' 隐藏   ⇒ 6/6
ougen_8（直接命中）   候选键 ["ougen_8","ougen"] / 清单 10 个
                      阳性出图 336px / 阴性同样正确               ⇒ 6/6
```

⚠️ **命名空间错位坑（S1091）**：`curSkin.key='dunkeerke_2'` 而 expression 表键是
`dunkeerke`/`dunkeerke_3`，**不是同一命名空间** ⇒ 必须三级回退（painting → key → 去尾号前缀），
否则清单恒空。

**❌ pose3 无法补（网上查证 + 本机实测双重确认）**：
```
perfare（AzurLaneLive2DExtract 作者）原文：
  「最主要的是实现了 physics3.json 的还原…原本这个文件在导入 Unity 时会跟
    model3.json 和 moc3 一样被转换成 MonoBehaviour」
  ⇒ 还原列表**没有 pose3/exp3**
本机：UnityPy 264 包，CubismPoseController 156/264 存在但 typetree 只有 defaultPoseIndex
      全盘 8839 个 json 搜 "Live2D Pose Setting" = 0 命中
⇒ 碧蓝航线**本身没有**骨架级 pose3/exp3；它的"互斥"走 PartOpacity 曲线（85774 条 / 127 模型）
```


