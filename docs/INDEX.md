# docs 索引（自动生成，勿手改）

> 本文件由 `scripts/diag/build_docs_index.py` 生成。
> 数据源变化后**重跑**，不要手写。

## 1. 顶层文档

| 文件 | 行数 | 大小 | 用途 |
|---|---|---|---|
| [C3_C4_ANSWER_2026-11-04.md](C3_C4_ANSWER_2026-11-04.md) | 199 | 7.4 KB | — |
| [C4_ANSWER_2026-11-04.md](C4_ANSWER_2026-11-04.md) | 114 | 5.0 KB | — |
| [DEV_LOG.md](DEV_LOG.md) | 570 | 19.1 KB | 操作手册（历史主文档） |
| [DORM3D_INVESTIGATION_20261101.md](DORM3D_INVESTIGATION_20261101.md) | 283 | 13.2 KB | — |
| [LUA_MECHANISMS_2026-11-04.md](LUA_MECHANISMS_2026-11-04.md) | 397 | 11.5 KB | — |
| [PHASE_A_baseline_struggle_2026-11-04.md](PHASE_A_baseline_struggle_2026-11-04.md) | 118 | 4.1 KB | — |
| [PHASE_A_final_conclusion_2026-11-04.md](PHASE_A_final_conclusion_2026-11-04.md) | 114 | 4.6 KB | — |
| [PHASE_A_report_2026-11-04.md](PHASE_A_report_2026-11-04.md) | 114 | 4.4 KB | — |
| [PLAN_gallery_v3_2026-11-06.md](PLAN_gallery_v3_2026-11-06.md) | 332 | 16.5 KB | — |
| [PLAN_live2d_v2_2026-11-04.md](PLAN_live2d_v2_2026-11-04.md) | 313 | 17.1 KB | — |
| [SHIP_L2D_COVERAGE_2026-11-04.md](SHIP_L2D_COVERAGE_2026-11-04.md) | 169 | 7.0 KB | — |
| [SOURCE_OF_TRUTH.md](SOURCE_OF_TRUTH.md) | 314 | 23.4 KB | 真源对照（Lua 机制 ↔ 本页实现） |
| [TODO_live2d_2026-11-03.md](TODO_live2d_2026-11-03.md) | 540 | 28.6 KB | Live2D 待办（历史） |
| [TROUBLESHOOTING.md](TROUBLESHOOTING.md) | 11948 | 558.4 KB | 问题 → 根因 → 修法（只追加，全部历史判据） |
| [TRUTH_COVERAGE_AND_GLOBALITY_2026-11-04.md](TRUTH_COVERAGE_AND_GLOBALITY_2026-11-04.md) | 248 | 12.9 KB | — |
| [WORKFLOWS.md](WORKFLOWS.md) | 4679 | 393.3 KB | 可复用流程（WF-n，含判据/踩坑/涉及文件） |
| [name_review_20260929.md](name_review_20260929.md) | 106 | 6.9 KB | — |
| [skin_name_review_20261003.md](skin_name_review_20261003.md) | 3885 | 258.1 KB | — |

## 2. 主题 → 章节（快速定位）

### Live2D 判定区/点击

- [S636-S666. 🔴 用户报的真缺陷「点判定区效果不对」—— 三层根因与修复（2026-11-08）](TROUBLESHOOTING.md#L9713) — TROUBLESHOOTING.md:9713
- [S672-S683. 多模型判定区验证：A/B 零缺陷达成，覆盖率低是**数据事实**（2026-11-08）](TROUBLESHOOTING.md#L9844) — TROUBLESHOOTING.md:9844

### Live2D 参数/曲线

- [§289. P1：`smooth` 曲线改纯线性 + **新发现 `type=7` 整段缺失**（2026-11-05）](TROUBLESHOOTING.md#L1228) — TROUBLESHOOTING.md:1228
- [§292. 修 §290 的**过度修正**：`state_sets` 的键是动作名，不是参数名（2026-11-05）](TROUBLESHOOTING.md#L1618) — TROUBLESHOOTING.md:1618
- [§307. 子代理报告①：真源「动作读播放前参数」= `action_trigger` 条件分支（type 9/10/11/13）](TROUBLESHOOTING.md#L3038) — TROUBLESHOOTING.md:3038
- [§308. 🔴 子代理报告②：T1（丝袜）的真因 —— **不是「没读参数」，是定值曲线压过玩家值**](TROUBLESHOOTING.md#L3084) — TROUBLESHOOTING.md:3084
- [§332. 🔴 physics 吃掉玩家参数 —— 白名单复写（2026-11-06）](TROUBLESHOOTING.md#L4622) — TROUBLESHOOTING.md:4622
- [§346. 🔴 让路门必须按**曲线性质三分**，不是 `inAction` 二分（审核裁决）（2026-11-06）](TROUBLESHOOTING.md#L5303) — TROUBLESHOOTING.md:5303
- [§354. ✅ 三层归属判据：9 模型 / 56 条 / 外来参数 0（2026-11-06）](TROUBLESHOOTING.md#L5584) — TROUBLESHOOTING.md:5584
- [§359. ✅ `_truthStateFor` 目标参数：回退条件改成「action ∈ moc3」（2026-11-06）](TROUBLESHOOTING.md#L5683) — TROUBLESHOOTING.md:5683
- [§428-§435. ✅ 阶段5「曲线表懒加载」：从「无症状不做」改为**真症状已修**（2026-11-07）](TROUBLESHOOTING.md#L7915) — TROUBLESHOOTING.md:7915
- [§517. 🔴 真缺陷：`_wdvSkipIdx` 把 mid-clip 中间值锁进存档 ⇒ 参数永久卡死（已修）](TROUBLESHOOTING.md#L8899) — TROUBLESHOOTING.md:8899
- [S773-S780. 🔴 第 15 步定论：曲线**完全正常**（已验到 0），我四轮判断全错（2026-11-08）](TROUBLESHOOTING.md#L11184) — TROUBLESHOOTING.md:11184

### Live2D 时间/帧率

- [§436-§438. ✅ 阶段5「12 ticker→2」：实测**已经是 2 个**，无需优化（2026-11-07）](TROUBLESHOOTING.md#L8004) — TROUBLESHOOTING.md:8004
- [S625-S629. 阶段5「12 ticker→2」的**实测裁决：已评估·不做**（2026-11-08）](TROUBLESHOOTING.md#L9605) — TROUBLESHOOTING.md:9605
- [S789-S798. 🔴 真根因：`PIXI.Ticker.shared` 的 deltaMS 被钳在 100ms（2026-11-09）](TROUBLESHOOTING.md#L11376) — TROUBLESHOOTING.md:11376

### 动作/播放

- [§292. 修 §290 的**过度修正**：`state_sets` 的键是动作名，不是参数名（2026-11-05）](TROUBLESHOOTING.md#L1618) — TROUBLESHOOTING.md:1618
- [§307. 子代理报告①：真源「动作读播放前参数」= `action_trigger` 条件分支（type 9/10/11/13）](TROUBLESHOOTING.md#L3038) — TROUBLESHOOTING.md:3038
- [§311. 🔴 主裁决点挪到 `afterMotionUpdate`：**「一只鞋」修好了**（2026-11-06）](TROUBLESHOOTING.md#L3328) — TROUBLESHOOTING.md:3328
- [§345. `motion_chain.json` 的「第二道闸」：字段白名单漏字段（审核定位）（2026-11-06）](TROUBLESHOOTING.md#L5265) — TROUBLESHOOTING.md:5265
- [S766-S767. 🔴 「清理动作互杀」确认 + 服务器寿命限制（2026-11-08）](TROUBLESHOOTING.md#L10933) — TROUBLESHOOTING.md:10933

### 语音/台词/字幕

- [§366. 无语音皮肤的 `.vbox` 不存在（探针点了不渲染的视图）（2026-11-06）](TROUBLESHOOTING.md#L5882) — TROUBLESHOOTING.md:5882
- [§382. ✅ WF-16 **全部通过**（14 步，含第 6 步「台词与全局开关」）（2026-11-07）](TROUBLESHOOTING.md#L6430) — TROUBLESHOOTING.md:6430

### 装扮/pin 层

- [§312. §311 暴露的语义缺陷：state_sets pin 让路条件去掉 `inAction`（2026-11-06）](TROUBLESHOOTING.md#L3474) — TROUBLESHOOTING.md:3474
- [§321. `stateTick` 的装扮 pin 直写：加 A/B 开关 `?nostatepin=1`（2026-11-06）](TROUBLESHOOTING.md#L4333) — TROUBLESHOOTING.md:4333
- [§338. 🔴 真泄漏是 `LOOK_FOLLOW`，不是 `_pinT`/`_frz`（审核纠正了我）](TROUBLESHOOTING.md#L5059) — TROUBLESHOOTING.md:5059
- [§364. painting/spine 挑不到样本 = **数据缺口**，不是判据错（2026-11-06）](TROUBLESHOOTING.md#L5754) — TROUBLESHOOTING.md:5754
- [§410. costume_map 的 triggered 比较必须 casefold（2026-11-07）](TROUBLESHOOTING.md#L7237) — TROUBLESHOOTING.md:7237
- [§411. 🔴 装扮表「反查不到」的两种成因必须分开（2026-11-07）](TROUBLESHOOTING.md#L7258) — TROUBLESHOOTING.md:7258
- [§412. costume_map 规格**确实只从 circle 行生成**（代码已核）（2026-11-07）](TROUBLESHOOTING.md#L7313) — TROUBLESHOOTING.md:7313
- [§413. 🔴 定性：产品装扮表**漏项** —— costume_map 失败是真缺陷（2026-11-07）](TROUBLESHOOTING.md#L7345) — TROUBLESHOOTING.md:7345
- [§418-§419. 🔴 `costume_params.json` 漏项的根因：导出器过滤过严（2026-11-07）](TROUBLESHOOTING.md#L7441) — TROUBLESHOOTING.md:7441
- [§420. 🔴 costume 漏项是**两道闸串联**造成的（2026-11-07）](TROUBLESHOOTING.md#L7503) — TROUBLESHOOTING.md:7503
- [§421-§422. 🔴 我改错了文件：`l2d_costume_export.py` **不是** `costume_params.json` 的产出者（2026-11-07）](TROUBLESHOOTING.md#L7575) — TROUBLESHOOTING.md:7575
- [§424. ✅ 最后一道闸（`export_costume_params.py` 的 span 闸）已加真源豁免（2026-11-07）](TROUBLESHOOTING.md#L7720) — TROUBLESHOOTING.md:7720
- …… 另有 1 条（见下方全量清单）

### change/listener 通道

- [§281. `changeIdleIndex` 真实 port + 覆盖率达标 **66.8%**（2026-11-05）](TROUBLESHOOTING.md#L339) — TROUBLESHOOTING.md:339
- [§318. 阶段 2 第二步：视线通道 A/B —— 合并**可行但被时序卡住**（2026-11-06）](TROUBLESHOOTING.md#L4055) — TROUBLESHOOTING.md:4055
- [S690-S698. 覆盖率归因修正 + 阶段1 逐项状态 + change 通道收尾（2026-11-08）](TROUBLESHOOTING.md#L10050) — TROUBLESHOOTING.md:10050
- [S810-S815. 🔴 change 通道真正修复（三层缺陷串在一起）+ spec 通过率 100%（2026-11-09）](TROUBLESHOOTING.md#L11660) — TROUBLESHOOTING.md:11660
- [S830-S833. 🔴 `listener_data` 两个真根因：导出丢 `mode` + 两个写者互相打架（2026-11-09）](TROUBLESHOOTING.md#L11732) — TROUBLESHOOTING.md:11732

### 探针/仪器缺陷

- [§313. 🔴 第 7 步「护栏②」假红：`strip_comments` 跑**整个文件**会错乱（2026-11-06）](TROUBLESHOOTING.md#L3568) — TROUBLESHOOTING.md:3568
- [§333. 🔴 真源规格表第一张表就抓到两个真缺口 + 三处「判据自身的假绿」（2026-11-06）](TROUBLESHOOTING.md#L4774) — TROUBLESHOOTING.md:4774
- [§334. 🔴 §332 的复写器其实是 **NaN 静默污染**（审核抓到，今天最严重的一次假绿灯）](TROUBLESHOOTING.md#L4834) — TROUBLESHOOTING.md:4834
- [§362. 🔴 「音频 404」是我的探针测错了 URL（2026-11-06）](TROUBLESHOOTING.md#L5788) — TROUBLESHOOTING.md:5788
- [§366. 无语音皮肤的 `.vbox` 不存在（探针点了不渲染的视图）（2026-11-06）](TROUBLESHOOTING.md#L5882) — TROUBLESHOOTING.md:5882
- [§394/§397. 🔴 三次仪器自伤（同一天，同一模式）](TROUBLESHOOTING.md#L6839) — TROUBLESHOOTING.md:6839
- [§409. 🔴 eval 缺模型导航 ⇒ 之前判定的「A 类真缺陷」全是仪器误判（2026-11-07）](TROUBLESHOOTING.md#L7156) — TROUBLESHOOTING.md:7156
- [附：本轮六次仪器自伤（同一天）](TROUBLESHOOTING.md#L7222) — TROUBLESHOOTING.md:7222
- [§501-§511. ⚠️ 未收敛：WF-16 第 15 步「心形不被固定」的探针抖动（如实记录）](TROUBLESHOOTING.md#L8695) — TROUBLESHOOTING.md:8695
- [§514. 🔴 探针资源闸门：多 Chrome 并发打满内存/CPU 的根因与修法（2026-11-07）](TROUBLESHOOTING.md#L8742) — TROUBLESHOOTING.md:8742
- [S610-S621. WF-16 第 4 步（headClick）完整结论：**探针几何不可测，非产品缺陷**（2026-11-08）](TROUBLESHOOTING.md#L9540) — TROUBLESHOOTING.md:9540
- [S685-S689. 第 15 步「心形一开局就满」= 探针残留（非回归）+ 判据修正（2026-11-08）](TROUBLESHOOTING.md#L9969) — TROUBLESHOOTING.md:9969
- …… 另有 3 条（见下方全量清单）

### 服务器/进程

- [S745-S752. 🔴 服务器崩溃才是 WF-16 中断的真根因（非单线程）2026-11-08](TROUBLESHOOTING.md#L10664) — TROUBLESHOOTING.md:10664
- [S754-S758. 服务器根因链完整定位（四层）+ 最终是内存压力（2026-11-08）](TROUBLESHOOTING.md#L10734) — TROUBLESHOOTING.md:10734
- [S766-S767. 🔴 「清理动作互杀」确认 + 服务器寿命限制（2026-11-08）](TROUBLESHOOTING.md#L10933) — TROUBLESHOOTING.md:10933

### 磁盘/卫生

- [§515-§521. 🔴 彻底解决 CPU 打满：在 `chrome_tree.launch()` 内部做硬配额（2026-11-07）](TROUBLESHOOTING.md#L8804) — TROUBLESHOOTING.md:8804
- [§522-§526. ✅ WF-16 **19 步全绿**（exit 0）+ S517 副作用验证通过 + 配额三硬伤修好（2026-11-07）](TROUBLESHOOTING.md#L8969) — TROUBLESHOOTING.md:8969
- [S781-S787. 三处探针窗口 + 一个真产品竞态 + `.diag` 磁盘治理（2026-11-08）](TROUBLESHOOTING.md#L11274) — TROUBLESHOOTING.md:11274

## 3. TROUBLESHOOTING 全量章节（168 个）

- [索引](TROUBLESHOOTING.md#L8) — L8
- [最近条目（§281~§310）](TROUBLESHOOTING.md#L335) — L335
- [§281. `changeIdleIndex` 真实 port + 覆盖率达标 **66.8%**（2026-11-05）](TROUBLESHOOTING.md#L339) — L339
- [§282. 两个机制 port + 剩余缺口**诚实分类**：63 → 19（2026-11-05）](TROUBLESHOOTING.md#L449) — L449
- [§283. 四层审查：映射语义等价的真实值 **58.8%**（2026-11-05）](TROUBLESHOOTING.md#L561) — L561
- [§284. 四层审查后：port 两个缺口 → **60.4%**，真缺口 19→**17**（2026-11-05）](TROUBLESHOOTING.md#L682) — L682
- [§285. 「idle 一只鞋」**第三次复发**：根因在 `saveParameters` 钩子（2026-11-05）](TROUBLESHOOTING.md#L789) — L789
- [§286. P0 两个机制：`saveData` 写盘时机 + `loadData` 数据源（2026-11-05）](TROUBLESHOOTING.md#L889) — L889
- [§287. 导出器补三个字段：`id` / `save_parameter` / `offset_circle`（2026-11-05）](TROUBLESHOOTING.md#L1013) — L1013
- [§288. P1：`fixParameterTargetValue` —— `drag_direct` 是**符号约束**不是轴选择（2026-11-05）](TROUBLESHOOTING.md#L1110) — L1110
- [§289. P1：`smooth` 曲线改纯线性 + **新发现 `type=7` 整段缺失**（2026-11-05）](TROUBLESHOOTING.md#L1228) — L1228
- [§290. `type=7` 的真正根因：`_truthStateFor` 的 `!e.param` 前置（2026-11-05）](TROUBLESHOOTING.md#L1367) — L1367
- [§291. drag type **全覆盖核查**：16 个 type 零真实缺口 + 新闸门（2026-11-05）](TROUBLESHOOTING.md#L1510) — L1510
- [§292. 修 §290 的**过度修正**：`state_sets` 的键是动作名，不是参数名（2026-11-05）](TROUBLESHOOTING.md#L1618) — L1618
- [§293. **像素级验证**：「唇印/心形」整条链闭环（2026-11-05）](TROUBLESHOOTING.md#L1707) — L1707
- [§294. `isApplyStopDrag` port + **我偏离目标的自查**（2026-11-05）](TROUBLESHOOTING.md#L1780) — L1780
- [§295. 独立审计抓出 5 个缺陷 + **闸门盲区**（2026-11-06）](TROUBLESHOOTING.md#L1908) — L1908
- [§297. A 步：覆盖率口径修正 —— **判据优先级搞反了**（2026-11-06）](TROUBLESHOOTING.md#L2050) — L2050
- [§298. B 步：验收**闸门化** —— 第一个闸门立刻抓出一个被掩盖的真问题（2026-11-06）](TROUBLESHOOTING.md#L2128) — L2128
- [§299. 把功能验收**拉进 WF-16** + 像素判据改成「逐 drawable 比较」（2026-11-06）](TROUBLESHOOTING.md#L2223) — L2223
- [§300. `checkActionProfile` port：`main_N → main_3` 回退（2026-11-06）](TROUBLESHOOTING.md#L2312) — L2312
- [§301. 最后一个真缺口：`updateCircleDrag` + **覆盖率口径大修**（2026-11-06）](TROUBLESHOOTING.md#L2414) — L2414
- [§302. 最后一个 todo：`ClearLive2dSave` —— **todo 归零，覆盖率 100%**（2026-11-06）](TROUBLESHOOTING.md#L2533) — L2533
- [§303. 用户报的四条问题：取证与修复（2026-11-06）](TROUBLESHOOTING.md#L2647) — L2647
- [§304. 删除「空白播 main_N」机制（2026-11-06，用户指令）](TROUBLESHOOTING.md#L2821) — L2821
- [§305. 🔴 **结构性鸿沟的机制级修复**：补真源的「值达目标就不写」门](TROUBLESHOOTING.md#L2848) — L2848
- [§306. 「一只鞋」终极取证：**模型里只有一只鞋受 ShoseOff 控制**（2026-11-06）](TROUBLESHOOTING.md#L2953) — L2953
- [§307. 子代理报告①：真源「动作读播放前参数」= `action_trigger` 条件分支（type 9/10/11/13）](TROUBLESHOOTING.md#L3038) — L3038
- [§308. 🔴 子代理报告②：T1（丝袜）的真因 —— **不是「没读参数」，是定值曲线压过玩家值**](TROUBLESHOOTING.md#L3084) — L3084
- [§309. 子代理报告③：「空白播 main_N」与「放置 30s 自动播」的真源链路](TROUBLESHOOTING.md#L3125) — L3125
- [§310. 按真源重建「空白播 main_N」+「放置 30s 自动播」+ 修一个活缺陷（2026-11-06）](TROUBLESHOOTING.md#L3187) — L3187
- [§311. 🔴 主裁决点挪到 `afterMotionUpdate`：**「一只鞋」修好了**（2026-11-06）](TROUBLESHOOTING.md#L3328) — L3328
- [§312. §311 暴露的语义缺陷：state_sets pin 让路条件去掉 `inAction`（2026-11-06）](TROUBLESHOOTING.md#L3474) — L3474
- [§313. 🔴 第 7 步「护栏②」假红：`strip_comments` 跑**整个文件**会错乱（2026-11-06）](TROUBLESHOOTING.md#L3568) — L3568
- [§314. 🔴 更正：阶段 1.3（Additive/Multiply）**不该做** —— 我判错了（2026-11-06）](TROUBLESHOOTING.md#L3646) — L3646
- [§315. 多余写率实测：修正我对 §311 的夸大，并给出 1.4 的正确形态（2026-11-06）](TROUBLESHOOTING.md#L3770) — L3770
- [§316. ✅ T1（丝袜固定）被 §311 顺带修好 —— 三个用户报的问题同源（2026-11-06）](TROUBLESHOOTING.md#L3875) — L3875
- [§317. 阶段 2 第一步：写者记账钩子 —— 把「48 处写者」量化成「2.28 倍」（2026-11-06）](TROUBLESHOOTING.md#L3966) — L3966
- [§318. 阶段 2 第二步：视线通道 A/B —— 合并**可行但被时序卡住**（2026-11-06）](TROUBLESHOOTING.md#L4055) — L4055
- [§319. ✅ 治本：外部值源统一到 `paramExec` —— 含两次失败与一次优先级修正（2026-11-06）](TROUBLESHOOTING.md#L4151) — L4151
- [§320. ✅ 修复真缺陷：`_wdvSkipIdx.add` 导致「快照永久冻住、读回值 stale」（2026-11-06）](TROUBLESHOOTING.md#L4245) — L4245
- [§321. `stateTick` 的装扮 pin 直写：加 A/B 开关 `?nostatepin=1`（2026-11-06）](TROUBLESHOOTING.md#L4333) — L4333
- [§322. WF-16 第 4 步的环境脆弱性（第二次踩到，2026-11-06）](TROUBLESHOOTING.md#L4357) — L4357
- [§326-§328. ✅ 30s 自动播修好了 —— 三个真根因，全靠「真等 34 秒」逐个暴露（2026-11-06）](TROUBLESHOOTING.md#L4372) — L4372
- [§329. ✅ `_wdvSkipIdx` 的「永久挡住」修好 —— 方案 A：每次切换重建（2026-11-06）](TROUBLESHOOTING.md#L4428) — L4428
- [§330. ✅ 按审核报告一次修三处（2026-11-06）](TROUBLESHOOTING.md#L4513) — L4513
- [§331. 🔴 删掉 `play()` 重排后暴露的新问题 + 我踩的 TDZ 事故（2026-11-06）](TROUBLESHOOTING.md#L4556) — L4556
- [§332. 🔴 physics 吃掉玩家参数 —— 白名单复写（2026-11-06）](TROUBLESHOOTING.md#L4622) — L4622
- [§333. ✅ 阶段 2 完成：**单一写入点达成**（distinct callers = 1，commit = 100%）（2026-11-06）](TROUBLESHOOTING.md#L4715) — L4715
- [§333. 🔴 真源规格表第一张表就抓到两个真缺口 + 三处「判据自身的假绿」（2026-11-06）](TROUBLESHOOTING.md#L4774) — L4774
- [§334. 🔴 §332 的复写器其实是 **NaN 静默污染**（审核抓到，今天最严重的一次假绿灯）](TROUBLESHOOTING.md#L4834) — L4834
- [§335. 补 30s 重排的两处（`:506` / `:567`），**不补 `:208`/`:224`**](TROUBLESHOOTING.md#L4897) — L4897
- [§336. 🔴 我把边沿触发写成了电平判断 —— 30s 又坏了一次（2026-11-06）](TROUBLESHOOTING.md#L4925) — L4925
- [§337. 阶段 4 交付（子代理 de067f4b）：规格表 + 裁判](TROUBLESHOOTING.md#L4976) — L4976
- [§338. 🔴 真泄漏是 `LOOK_FOLLOW`，不是 `_pinT`/`_frz`（审核纠正了我）](TROUBLESHOOTING.md#L5059) — L5059
- [§339. 🔴 具名了但摘不掉 —— `typeof` 守卫跨作用域恒假（本项目第 N 次作用域事故）](TROUBLESHOOTING.md#L5104) — L5104
- [§340. `__l2Paused` 恒 false ⇒ 我 §336 的边沿检测是死代码（2026-11-06）](TROUBLESHOOTING.md#L5160) — L5160
- [§343. `:506` 重排漏了 6 条路径（审核实测，我自相矛盾）（2026-11-06）](TROUBLESHOOTING.md#L5190) — L5190
- [§344. 🔴 用户按暂停后 30s 照样自动播（审核发现）（2026-11-06）](TROUBLESHOOTING.md#L5231) — L5231
- [§345. `motion_chain.json` 的「第二道闸」：字段白名单漏字段（审核定位）（2026-11-06）](TROUBLESHOOTING.md#L5265) — L5265
- [§346. 🔴 让路门必须按**曲线性质三分**，不是 `inAction` 二分（审核裁决）（2026-11-06）](TROUBLESHOOTING.md#L5303) — L5303
- [§348. 让路门四态化：`'none'`（表不完整）与 `null`（计算失败）必须分开（2026-11-06）](TROUBLESHOOTING.md#L5394) — L5394
- [§349-§350. 消灭最后一个硬编码：`ACTION_STATE_PARAMS` → 真源规则（2026-11-06）](TROUBLESHOOTING.md#L5430) — L5430
- [§351. 🔴 我造成的数据污染：`skin_ids` 空集合 ⇒ 全库串味（2026-11-06）](TROUBLESHOOTING.md#L5471) — L5471
- [§352. 模型 key 的真实来源（审核三步闭合，我核实认可）](TROUBLESHOOTING.md#L5514) — L5514
- [§353. ✅ 加第 2 道闸，污染 36 → 0（2026-11-06）](TROUBLESHOOTING.md#L5536) — L5536
- [§354. ✅ 三层归属判据：9 模型 / 56 条 / 外来参数 0（2026-11-06）](TROUBLESHOOTING.md#L5584) — L5584
- [§359. ✅ `_truthStateFor` 目标参数：回退条件改成「action ∈ moc3」（2026-11-06）](TROUBLESHOOTING.md#L5683) — L5683
- [§363. 🔴 moc3 表必须**预加载**，否则回退静默失效（2026-11-06）](TROUBLESHOOTING.md#L5727) — L5727
- [§364. painting/spine 挑不到样本 = **数据缺口**，不是判据错（2026-11-06）](TROUBLESHOOTING.md#L5754) — L5754
- [§362. 🔴 「音频 404」是我的探针测错了 URL（2026-11-06）](TROUBLESHOOTING.md#L5788) — L5788
- [§365. 🔴 导出启动器 `Start-Process` 带重定向**必然失败**（2026-11-06）](TROUBLESHOOTING.md#L5823) — L5823
- [§366. 无语音皮肤的 `.vbox` 不存在（探针点了不渲染的视图）（2026-11-06）](TROUBLESHOOTING.md#L5882) — L5882
- [本轮已知限制（未修，记档）](TROUBLESHOOTING.md#L5898) — L5898
- [§368. 🔴 满屏闪控制台窗口 —— 用户投诉，DSH 因此重启（2026-11-07）](TROUBLESHOOTING.md#L5910) — L5910
- [§369. 启动器三层修复：`-u` + UTF-8 + NO_WINDOW（2026-11-07）](TROUBLESHOOTING.md#L6023) — L6023
- [§370. `subprocess.Popen` + BREAKAWAY 的三层脱离（2026-11-07）](TROUBLESHOOTING.md#L6046) — L6046
- [§371. 音频导出状态与判据（2026-11-07）](TROUBLESHOOTING.md#L6069) — L6069
- [§372. 🔴 我把「导出分母」搞错了 —— 导出早就跑完了（2026-11-07）](TROUBLESHOOTING.md#L6106) — L6106
- [§373. ✅ 补导 195 包：覆盖率 46% → 100%（2026-11-07）](TROUBLESHOOTING.md#L6145) — L6145
- [§376. 🔴 `skip_done` 的「整包复用」导致**永久漏导**（2026-11-07）](TROUBLESHOOTING.md#L6170) — L6170
- [§377. ✅ 音频产物四道硬判据（字节级可信，不依赖解码器）](TROUBLESHOOTING.md#L6216) — L6216
- [§378. ✅ D5-live2d 机制通过（2026-11-07）](TROUBLESHOOTING.md#L6244) — L6244
- [附：审核纠正我的两个状态判断（记档）](TROUBLESHOOTING.md#L6293) — L6293
- [§379. 慢资源定位：唯一有数字支撑的性能问题是**首页 11.2MB**（2026-11-07）](TROUBLESHOOTING.md#L6303) — L6303
- [§380. 🔴 首页白付 11.2MB —— 真性能问题（2026-11-07）](TROUBLESHOOTING.md#L6339) — L6339
- [§381. 🔧 拦 `fetch` 抓调用栈 —— 定位「谁加载了大文件」的通用手法（2026-11-07）](TROUBLESHOOTING.md#L6404) — L6404
- [§382. ✅ WF-16 **全部通过**（14 步，含第 6 步「台词与全局开关」）（2026-11-07）](TROUBLESHOOTING.md#L6430) — L6430
- [§383. ✅ 目标五阶段逐项核实（可复核证据，2026-11-07）](TROUBLESHOOTING.md#L6445) — L6445
- [§384. 🔴 `Live2dDrag` 不在 C# 层 —— 它在 **Lua 层**（决定性证据，2026-11-07）](TROUBLESHOOTING.md#L6469) — L6469
- [§385. ✅ 阶段0.5 补完：il2cpp 符号面产物落盘（2026-11-07）](TROUBLESHOOTING.md#L6542) — L6542
- [§386. ✅ 修 7 个验证脚本的固定 PREF（连跑偶发失败的根因之一）（2026-11-07）](TROUBLESHOOTING.md#L6569) — L6569
- [§387. ✅ 采样时机：出组瞬间不是稳定态（2026-11-07）](TROUBLESHOOTING.md#L6618) — L6618
- [§388. ✅ D5 按「路径级」表述（不按闸门级）+ 跳过前先证明代码路径还在](TROUBLESHOOTING.md#L6665) — L6665
- [附：wf16 的退出码契约（审核担心的"exit 3 会被误记成 FAIL"）](TROUBLESHOOTING.md#L6717) — L6717
- [§386-§399. 连跑偶发失败的**三层根因**（2026-11-07，逐层修完）](TROUBLESHOOTING.md#L6729) — L6729
- [§394/§397. 🔴 三次仪器自伤（同一天，同一模式）](TROUBLESHOOTING.md#L6839) — L6839
- [§398. 第 9 步的 `snap` 也必须输出 `constWins`（否则无法区分两种成因）](TROUBLESHOOTING.md#L6885) — L6885
- [§400. 封 core 的**实测口径**：`distinct=2` 里有一个是 vendor（2026-11-07）](TROUBLESHOOTING.md#L6895) — L6895
- [§405. 🔴 阴性对照构造缺陷：期望值等于基线 ⇒ 判成 CONFOUNDED 而非 FAIL（2026-11-07）](TROUBLESHOOTING.md#L6966) — L6966
- [§405b. 跨模型规格首轮 eval（**通过率 36.4%，失败分两类，未定论**）](TROUBLESHOOTING.md#L7027) — L7027
- [§406. 跨模型 eval 失败**逐条分类**（A=4 真缺陷 / B=3 规格表错 / U=2）（2026-11-07）](TROUBLESHOOTING.md#L7074) — L7074
- [§409. 🔴 eval 缺模型导航 ⇒ 之前判定的「A 类真缺陷」全是仪器误判（2026-11-07）](TROUBLESHOOTING.md#L7156) — L7156
- [附：本轮六次仪器自伤（同一天）](TROUBLESHOOTING.md#L7222) — L7222
- [§410. costume_map 的 triggered 比较必须 casefold（2026-11-07）](TROUBLESHOOTING.md#L7237) — L7237
- [§411. 🔴 装扮表「反查不到」的两种成因必须分开（2026-11-07）](TROUBLESHOOTING.md#L7258) — L7258
- [附：eval 全类型真实基线（§409 修好导航后）](TROUBLESHOOTING.md#L7295) — L7295
- [§412. costume_map 规格**确实只从 circle 行生成**（代码已核）（2026-11-07）](TROUBLESHOOTING.md#L7313) — L7313
- [§413. 🔴 定性：产品装扮表**漏项** —— costume_map 失败是真缺陷（2026-11-07）](TROUBLESHOOTING.md#L7345) — L7345
- [§414-§417. eval 每个 runner 都必须导航到规格自己的模型（2026-11-07）](TROUBLESHOOTING.md#L7405) — L7405
- [§418-§419. 🔴 `costume_params.json` 漏项的根因：导出器过滤过严（2026-11-07）](TROUBLESHOOTING.md#L7441) — L7441
- [§420. 🔴 costume 漏项是**两道闸串联**造成的（2026-11-07）](TROUBLESHOOTING.md#L7503) — L7503
- [§421-§422. 🔴 我改错了文件：`l2d_costume_export.py` **不是** `costume_params.json` 的产出者（2026-11-07）](TROUBLESHOOTING.md#L7575) — L7575
- [§423. ✅ 正确管线的关键词闸已修（样本验证通过），但全量重建需 ~13 小时（2026-11-07）](TROUBLESHOOTING.md#L7644) — L7644
- [§424. ✅ 最后一道闸（`export_costume_params.py` 的 span 闸）已加真源豁免（2026-11-07）](TROUBLESHOOTING.md#L7720) — L7720
- [§425. 🔴 我的一个操作失误：`import` 有 module-level 副作用，把产物覆盖了（2026-11-07）](TROUBLESHOOTING.md#L7750) — L7750
- [附：本轮 costume 线的完整状态（诚实分项）](TROUBLESHOOTING.md#L7789) — L7789
- [§426. ✅ 跨模型 eval 扩样：**96.7%（58/60）**，已达目标 ≥95%（2026-11-07）](TROUBLESHOOTING.md#L7801) — L7801
- [§427. ✅ 模型名硬编码普查：全站 **0 处** ⇒ 用户的「提高到全局」要求已达成（2026-11-07）](TROUBLESHOOTING.md#L7853) — L7853
- [§428-§435. ✅ 阶段5「曲线表懒加载」：从「无症状不做」改为**真症状已修**（2026-11-07）](TROUBLESHOOTING.md#L7915) — L7915
- [§436-§438. ✅ 阶段5「12 ticker→2」：实测**已经是 2 个**，无需优化（2026-11-07）](TROUBLESHOOTING.md#L8004) — L8004
- [§439. 阶段0.5 逐符号核实：目标清单里 6 个符号，**5 个是真符号，`GetTouchPart` 只值字节级**（2026-11-07）](TROUBLESHOOTING.md#L8065) — L8065
- [§440-§450. ✅ 阶段2「封 core」的**判据 3** 落地：白名单登记在案 + 阴性对照有区分力（2026-11-07）](TROUBLESHOOTING.md#L8109) — L8109
- [§451. ✅ 封 core 判据并入 WF-16 例行回归（新增步骤 16/17）（2026-11-07）](TROUBLESHOOTING.md#L8185) — L8185
- [§452. ✅ 全量 scan 完成：264 模型 / **5728 候选**（原表 420），但超集检查抓出 53 项回归（2026-11-07）](TROUBLESHOOTING.md#L8226) — L8226
- [§454-§457. 延续白名单的三层验证 + 发现「落盘只有候选、不含全量」（2026-11-07）](TROUBLESHOOTING.md#L8308) — L8308
- [§458. 阶段1.3 的判定：**数据上等价 ⇒ 不执行叠加是正确的**，但有守护（2026-11-07）](TROUBLESHOOTING.md#L8389) — L8389
- [§459. 重跑前的离线预测：CARRYOVER 覆盖 420/420（2026-11-07）](TROUBLESHOOTING.md#L8437) — L8437
- [§460-§463. 🔴 真缺陷：4 行 `start_value` **从未被应用** —— 已修（初始化 Override）（2026-11-07）](TROUBLESHOOTING.md#L8468) — L8468
- [§464. 🔴 scan_one 的 `json.loads("")` 会毁掉整轮长跑（2026-11-07）](TROUBLESHOOTING.md#L8551) — L8551
- [§465-§500. 本轮实质成果：headClick 两面断言 + 初始化 Override 第二个根因（2026-11-07）](TROUBLESHOOTING.md#L8577) — L8577
- [§501-§511. ⚠️ 未收敛：WF-16 第 15 步「心形不被固定」的探针抖动（如实记录）](TROUBLESHOOTING.md#L8695) — L8695
- [§514. 🔴 探针资源闸门：多 Chrome 并发打满内存/CPU 的根因与修法（2026-11-07）](TROUBLESHOOTING.md#L8742) — L8742
- [§515-§521. 🔴 彻底解决 CPU 打满：在 `chrome_tree.launch()` 内部做硬配额（2026-11-07）](TROUBLESHOOTING.md#L8804) — L8804
- [§517. 🔴 真缺陷：`_wdvSkipIdx` 把 mid-clip 中间值锁进存档 ⇒ 参数永久卡死（已修）](TROUBLESHOOTING.md#L8899) — L8899
- [§522-§526. ✅ WF-16 **19 步全绿**（exit 0）+ S517 副作用验证通过 + 配额三硬伤修好（2026-11-07）](TROUBLESHOOTING.md#L8969) — L8969
- [§537. ⚠️ 自评纠错：阶段5 的两项我记成了「已实施」，实际是「已评估」或「部分实施」（2026-11-07）](TROUBLESHOOTING.md#L9084) — L9084
- [§538. 三条未闭环的最终处置（含 S517 正反两面的区分）（2026-11-07）](TROUBLESHOOTING.md#L9139) — L9139
- [§539-§544. 🔴 S517/S533 的符号翻转真缺陷（wuqi_3 180 → -180）+ `ignore_action` 语义纠正（2026-11-07）](TROUBLESHOOTING.md#L9220) — L9220
- [§545-§550. 🔴 规格模型归属错配 84 条（3.4%）—— 真根因是「真源与模板归属交叉」（2026-11-07）](TROUBLESHOOTING.md#L9312) — L9312
- [§573-§599. 🔴🔴 本轮最重要的两条方法论教训（比修好任何 bug 都值钱）（2026-11-08）](TROUBLESHOOTING.md#L9419) — L9419
- [S610-S621. WF-16 第 4 步（headClick）完整结论：**探针几何不可测，非产品缺陷**（2026-11-08）](TROUBLESHOOTING.md#L9540) — L9540
- [S625-S629. 阶段5「12 ticker→2」的**实测裁决：已评估·不做**（2026-11-08）](TROUBLESHOOTING.md#L9605) — L9605
- [S630-S631. 阶段4 KPI 达成（98.7%）+ 一个真 bug 的修复（2026-11-08）](TROUBLESHOOTING.md#L9661) — L9661
- [S636-S666. 🔴 用户报的真缺陷「点判定区效果不对」—— 三层根因与修复（2026-11-08）](TROUBLESHOOTING.md#L9713) — L9713
- [S672-S683. 多模型判定区验证：A/B 零缺陷达成，覆盖率低是**数据事实**（2026-11-08）](TROUBLESHOOTING.md#L9844) — L9844
- [S685-S689. 第 15 步「心形一开局就满」= 探针残留（非回归）+ 判据修正（2026-11-08）](TROUBLESHOOTING.md#L9969) — L9969
- [S690-S698. 覆盖率归因修正 + 阶段1 逐项状态 + change 通道收尾（2026-11-08）](TROUBLESHOOTING.md#L10050) — L10050
- [S701-S707. 根因补完 + 我自己引入的「块级 const」bug（2026-11-08）](TROUBLESHOOTING.md#L10214) — L10214
- [S709-S721. 平滑层：算法纠正 + 三步落地 + 环境限制（2026-11-08）](TROUBLESHOOTING.md#L10319) — L10319
- [S724-S732. 🔴 WF-16 首次全绿（19/19）+ headClick 三层判据修复（2026-11-08）](TROUBLESHOOTING.md#L10428) — L10428
- [S733-S739. 平滑层三项前置 + 一次假绿的自我发现（2026-11-08）](TROUBLESHOOTING.md#L10549) — L10549
- [S745-S752. 🔴 服务器崩溃才是 WF-16 中断的真根因（非单线程）2026-11-08](TROUBLESHOOTING.md#L10664) — L10664
- [S754-S758. 服务器根因链完整定位（四层）+ 最终是内存压力（2026-11-08）](TROUBLESHOOTING.md#L10734) — L10734
- [S759-S763. 平滑层固定步长（50Hz）+ 量纲防护 + 孤儿清理（2026-11-08）](TROUBLESHOOTING.md#L10792) — L10792
- [S765. 第 4 步在 WF-16 串联中被外部终止（单独跑正常）2026-11-08](TROUBLESHOOTING.md#L10889) — L10889
- [S766-S767. 🔴 「清理动作互杀」确认 + 服务器寿命限制（2026-11-08）](TROUBLESHOOTING.md#L10933) — L10933
- [S768. 分段验收实测：6/9 段全绿，失败全是「中断」不是断言失败（2026-11-08）](TROUBLESHOOTING.md#L11033) — L11033
- [S769-S771. 🔴 放大器修复 + 第 15 步的真实缺口被正确分类（2026-11-08）](TROUBLESHOOTING.md#L11089) — L11089
- [S773-S780. 🔴 第 15 步定论：曲线**完全正常**（已验到 0），我四轮判断全错（2026-11-08）](TROUBLESHOOTING.md#L11184) — L11184
- [S781-S787. 三处探针窗口 + 一个真产品竞态 + `.diag` 磁盘治理（2026-11-08）](TROUBLESHOOTING.md#L11274) — L11274
- [S789-S798. 🔴 真根因：`PIXI.Ticker.shared` 的 deltaMS 被钳在 100ms（2026-11-09）](TROUBLESHOOTING.md#L11376) — L11376
- [S799-S800. 两处探针根因（awaitPromise 缺失 / 切组固定等待）+ **连续 3 次全绿达成**（2026-11-09）](TROUBLESHOOTING.md#L11467) — L11467
- [S801-S804. 「拆掉保护」的风险验证 + 折中修法 + **最终连续 3 次全绿**（2026-11-09）](TROUBLESHOOTING.md#L11515) — L11515
- [S805-S809. 阶段1.2/1.4 补齐（三值+target 出口）+ 第9步真源校准（2026-11-09）](TROUBLESHOOTING.md#L11581) — L11581
- [S810-S815. 🔴 change 通道真正修复（三层缺陷串在一起）+ spec 通过率 100%（2026-11-09）](TROUBLESHOOTING.md#L11660) — L11660
- [S830-S833. 🔴 `listener_data` 两个真根因：导出丢 `mode` + 两个写者互相打架（2026-11-09）](TROUBLESHOOTING.md#L11732) — L11732
- [S857-S868. ✅ `state_set` 判据收口：验收数字与迁移表（2026-11-09）](TROUBLESHOOTING.md#L11830) — L11830

## 4. WORKFLOWS 全量条目（64 个）

- [WF-1: AssetBundles 扫描与清单生成](WORKFLOWS.md#L7) — L7
- [WF-2: AssetBundle 批量导出（UnityPy 方案）](WORKFLOWS.md#L30) — L30
- [WF-3: Live2D 模型从 AssetBundle 还原](WORKFLOWS.md#L63) — L63
- [WF-4: Unity AssetBundle 导出的错误处理与降级策略](WORKFLOWS.md#L93) — L93
- [WF-5: 大批量导出的分批执行与断点续传](WORKFLOWS.md#L113) — L113
- [WF-6: Live2D 交互功能修复（HitAreas + Motion 映射）](WORKFLOWS.md#L144) — L144
- [WF-7: Live2D 动作提取与安全重建（权威映射 + 换入管线）](WORKFLOWS.md#L218) — L218
- [WF-8: TROUBLESHOOTING.md 踩坑记录规范](WORKFLOWS.md#L332) — L332
- [WF-9: 立绘合成（Mesh UV 重建算法）](WORKFLOWS.md#L356) — L356
- [WF-10: Spine 动画提取与 WebGL Viewer](WORKFLOWS.md#L400) — L400
- [WF-11: 子智能体（Subagent）并行策略](WORKFLOWS.md#L431) — L431
- [WF-12: v2 数据驱动立绘/Spine 还原管线](WORKFLOWS.md#L472) — L472
- [WF-13: 本地资产浏览平台搭建](WORKFLOWS.md#L500) — L500
- [WF-14: Spine setup pose 全屏 CG 批量导出](WORKFLOWS.md#L530) — L530
- [WF-15: 游戏版本更新后的增量重跑（资产同步 → 定位受影响子集 → 定向重建 → 证零回退）](WORKFLOWS.md#L675) — L675
- [WF-16: Live2D 画廊前端交互改动与回归验证（改哪里 → 怎么验证才算过）](WORKFLOWS.md#L821) — L821
- [WF-17: Live2D 动作语音导出与接线（ACB cue → 动作组 → 浏览器出声）](WORKFLOWS.md#L1130) — L1130
- [WF-18: 逆向里给一个函数判"作用域"与把"否证"做成穷举级（调用方反查 + 自由度压缩 + 三条对照）](WORKFLOWS.md#L1215) — L1215
- [WF-19: 从 il2cpp metadata 的字段默认值堆里按**内容**取 `static readonly T[]` 真值（免 token→索引映射）+ 用已知明文把内联密钥判死](WORKFLOWS.md#L1259) — L1259
- [WF-20: 私有容器攻文法——先查公开同族实现，再用「帧覆盖残差 0 + 字段集对拍 + 值级交叉验证」三连验收](WORKFLOWS.md#L1311) — L1311
- [WF-21: 皮肤级语音接线——按「船级语音包」去重导出，取词按皮肤序号，验收要量"真的出声"](WORKFLOWS.md#L1357) — L1357
- [WF-22: 把「台词正文」接进画廊——皮肤行 id 当钥匙、别名查表不猜、验收量"逐字 + 可播 + 反向证据"](WORKFLOWS.md#L1436) — L1436
- [WF-23: 资产更新流水线 —— `scripts/update_pipeline.py` 阶段机 + `pipeline_panel.py` 控制台（把 WF-15 变成一条命令）](WORKFLOWS.md#L1532) — L1532
- [WF-24: 从「目录名推的标签」换成「游戏官方真名」](WORKFLOWS.md#L1954) — L1954
- [WF-25 定位「某个 Spine 皮肤渲染异常」：三层取证法](WORKFLOWS.md#L2106) — L2106
- [WF-31: 画质（渲染分辨率 / DPR）改动怎么验到放心（2026-10-17）](WORKFLOWS.md#L2271) — L2271
- [WF-26 状态文档的编号连续性要当**机械体检项**，不是靠人眼扫](WORKFLOWS.md#L2334) — L2334
- [WF-27: 多层资产的「谁画在谁上面」——取引擎自己的层级，别按名字猜（2026-10-05）](WORKFLOWS.md#L2527) — L2527
- [WF-28: 磁盘「能不能删」必须三段分问，去重上限不许当结论报（2026-10-06）](WORKFLOWS.md#L2575) — L2575
- [WF-29: 改「渲染政策函数」（合成算子 / 画布口径 / 取景规则）怎么验到能放心全量（2026-10-06）](WORKFLOWS.md#L2699) — L2699
- [WF-30: 单模型 Live2D 目视页（l2d_visual.html）的 motion 播放与资源重写（2026-10-16）](WORKFLOWS.md#L2773) — L2773
- [WF-32: Live2D 动作回落选组映射表——Segments 首末帧差异度口径（2026-10-17）](WORKFLOWS.md#L2807) — L2807
- [WF-33: 方案B前端回落（映射表 → 三层回落语义 + 动态标签 + 全库推广）（2026-10-17）](WORKFLOWS.md#L2846) — L2846
- [WF-34: 资产一键更新的正确顺序（先 detect、别先手动 sync — 2026-10-18）](WORKFLOWS.md#L2887) — L2887
- [WF-35: `mumu_sync` 的同步范围（`ONLY_TOP` 顶层白名单 vs 整棵 `files/` — 2026-10-18）](WORKFLOWS.md#L2925) — L2925
- [WF-36: 更换 gallery vendor 第三方库源（spine-all.js 案例 + 三层可复现验证 — 2026-10-18）](WORKFLOWS.md#L2962) — L2962
- [WF-37: 画廊画质（DPR）与动作回落的验收口径（2026-10-19）](WORKFLOWS.md#L2993) — L2993
- [WF-38: 给画廊第三方运行时打本地补丁（Live2D 颜色案例 + MANIFEST local 源 — 2026-10-19）](WORKFLOWS.md#L3038) — L3038
- [WF-39: 重建 BGM 音乐库（只解 BGM → FLAC → bgm.json — 2026-10-19）](WORKFLOWS.md#L3062) — L3062
- [WF-40: Live2D 回落三层语义 / 看门狗 / 自动刷新 / 开场 login / 眼神（2026-10-19）](WORKFLOWS.md#L3085) — L3085
- [WF-41: ConstantClip 姿势层重导换入（EMIT_CONST 批量流水 — 2026-10-21）](WORKFLOWS.md#L3131) — L3131
- [WF-42 全量画廊重建：从空 Output 到可用画廊的编排（2026-10-23）](WORKFLOWS.md#L3151) — L3151
- [WF-43 审计判据上线前的自标定：四条闸门 + 基准审查（2026-10-27）](WORKFLOWS.md#L3218) — L3218
- [WF-44 会话数据丢失后的三源取证恢复（2026-10-27 实测）](WORKFLOWS.md#L3248) — L3248
- [WF-45 多候选产物组的离线对账：三档判据 + 必须绕开网络（2026-10-27）](WORKFLOWS.md#L3281) — L3281
- [WF-46 探针清单体检：假成功 / 恒失败 / 预算失配三查（2026-10-27 实测）](WORKFLOWS.md#L3346) — L3346
- [WF-47 Live2D 跨动作独立状态：数据白名单 + 离开动作时捕获（2026-10-27）](WORKFLOWS.md#L3444) — L3444
- [WF-48 装扮/状态类改动：删重复块与验收层级（2026-10-28）](WORKFLOWS.md#L3490) — L3490
- [WF-49 无头浏览器生命周期的三层兜底：Job Object + 启动前清理 + 回读确认（2026-10-28 实测）](WORKFLOWS.md#L3521) — L3521
- [WF-50 截图取证：把「看图」变成「读指标」（2026-10-28 事故后定为默认流程）](WORKFLOWS.md#L3602) — L3602
- [WF-51 headless/WebGL 逐帧探针的仪器体检前置（2026-10-28 实测，十一条 bug 收敛后的写法）](WORKFLOWS.md#L3647) — L3647
- [WF-52 参数型热区的「多边形命中 + 渲染序裁决 + 可达率基线」三段式（2026-10-28 收敛）](WORKFLOWS.md#L3725) — L3725
- [WF-53 「部件是不是丢了」的定性流程：不透明度绑定反查 + 几何镜像配对 + 真实播放态审计（2026-10-28 收敛）](WORKFLOWS.md#L3809) — L3809
- [WF-54 「点击类探针」的派发与取点两条硬规矩（2026-10-29 收敛）](WORKFLOWS.md#L3925) — L3925
- [WF-55 批量「调用点迁移」必须配一条导入顺序审计（2026-10-29 收敛）](WORKFLOWS.md#L4008) — L4008
- [WF-56 参数效果的双判据裁定流程（API 全通道 + 像素阳性对照，2026-10-29 收敛）](WORKFLOWS.md#L4053) — L4053
- [WF-57 「互动区互相覆盖」的排查与改造流程（2026-10-29 收敛）](WORKFLOWS.md#L4111) — L4111
- [WF-58 从「用户圈一个位置」到「找到它到底改哪个参数」的定位流程（2026-10-30 收敛）](WORKFLOWS.md#L4283) — L4283
- [WF-59 判定区（HitAreas）审计与补登记的完整流程（2026-10-30 收敛）](WORKFLOWS.md#L4332) — L4332
- [WF-60: 换机器 / 重新 clone 后的"接手自检"三件（2026-11-01）](WORKFLOWS.md#L4379) — L4379
- [WF-61: 给"永远红的检查"装基线闸门，而不是逼人清零（2026-11-01）](WORKFLOWS.md#L4467) — L4467
- [WF-62: 把散落硬编码路径批量收进单一出口（2026-11-01，43 py + 2 bat 一次过）](WORKFLOWS.md#L4495) — L4495
- [WF-63: 合并别人的长分叉（先干跑、再查编号撞车、再让号、最后零信息丢失校验）（2026-11-01）](WORKFLOWS.md#L4555) — L4555
- [WF-64: 空壳工具恢复、同步范围收窄与批处理真完成判定（2026-11-01）](WORKFLOWS.md#L4614) — L4614

## 5. 归档（48 个）

- [archive/2026-06-21_目录审计报告.md](archive/2026-06-21_目录审计报告.md) — 31.6 KB
- [archive/2026-06-28_Spine旧交接.md](archive/2026-06-28_Spine旧交接.md) — 6.9 KB
- [archive/2026-09-26_PROJECT_STATUS_外迁归档.md](archive/2026-09-26_PROJECT_STATUS_外迁归档.md) — 145.0 KB
- [archive/2026-10-25_R3R4R6_分步重做报告.md](archive/2026-10-25_R3R4R6_分步重做报告.md) — 11.7 KB
- [archive/2026-11-04_PROJECT_STATUS_头部会话流水.md](archive/2026-11-04_PROJECT_STATUS_头部会话流水.md) — 10.9 KB
- [archive/PROJECT_STATUS_0c-eye-reclass_2026-10-29.md](archive/PROJECT_STATUS_0c-eye-reclass_2026-10-29.md) — 3.6 KB
- [archive/PROJECT_STATUS_0c-互动区需求_逐字外迁_2026-11-01.md](archive/PROJECT_STATUS_0c-互动区需求_逐字外迁_2026-11-01.md) — 8.9 KB
- [archive/PROJECT_STATUS_2.10.1_change通道不生效_20261108.md](archive/PROJECT_STATUS_2.10.1_change通道不生效_20261108.md) — 1.6 KB
- [archive/PROJECT_STATUS_2.10.2_判定区对齐_20261108.md](archive/PROJECT_STATUS_2.10.2_判定区对齐_20261108.md) — 2.2 KB
- [archive/PROJECT_STATUS_2.10.3_多模型验证_20261108.md](archive/PROJECT_STATUS_2.10.3_多模型验证_20261108.md) — 2.1 KB
- [archive/PROJECT_STATUS_2.10.6_平滑层_20261108.md](archive/PROJECT_STATUS_2.10.6_平滑层_20261108.md) — 2.9 KB
- [archive/PROJECT_STATUS_2.5_Live2D还原_20261108.md](archive/PROJECT_STATUS_2.5_Live2D还原_20261108.md) — 122.0 KB
- [archive/PROJECT_STATUS_2026-10-17_逐字外迁.md](archive/PROJECT_STATUS_2026-10-17_逐字外迁.md) — 20.8 KB
- [archive/PROJECT_STATUS_change通道为何不在本轮修_20261108.md](archive/PROJECT_STATUS_change通道为何不在本轮修_20261108.md) — 1.6 KB
- [archive/PROJECT_STATUS_chrome-leak_2026-10-30.md](archive/PROJECT_STATUS_chrome-leak_2026-10-30.md) — 1.2 KB
- [archive/PROJECT_STATUS_costume-fallback_2026-10.md](archive/PROJECT_STATUS_costume-fallback_2026-10.md) — 4.2 KB
- [archive/PROJECT_STATUS_diag-tools_2026-10-29.md](archive/PROJECT_STATUS_diag-tools_2026-10-29.md) — 5.1 KB
- [archive/PROJECT_STATUS_framing-legacy_2026-10-29.md](archive/PROJECT_STATUS_framing-legacy_2026-10-29.md) — 2.4 KB
- [archive/PROJECT_STATUS_gallery-5sample_2026-10-29.md](archive/PROJECT_STATUS_gallery-5sample_2026-10-29.md) — 1.0 KB
- [archive/PROJECT_STATUS_gallery-framing_2026-10-29.md](archive/PROJECT_STATUS_gallery-framing_2026-10-29.md) — 2.5 KB
- [archive/PROJECT_STATUS_gallery-ops_2026-10-29.md](archive/PROJECT_STATUS_gallery-ops_2026-10-29.md) — 1.3 KB
- [archive/PROJECT_STATUS_gallery-shape_2026-10-29.md](archive/PROJECT_STATUS_gallery-shape_2026-10-29.md) — 0.3 KB
- [archive/PROJECT_STATUS_gallery-srcauth_2026-10-29.md](archive/PROJECT_STATUS_gallery-srcauth_2026-10-29.md) — 1.5 KB
- [archive/PROJECT_STATUS_gallery-visual_2026-09-29.md](archive/PROJECT_STATUS_gallery-visual_2026-09-29.md) — 0.8 KB
- [archive/PROJECT_STATUS_headline_2026-10-30.md](archive/PROJECT_STATUS_headline_2026-10-30.md) — 4.2 KB
- [archive/PROJECT_STATUS_hotzone-162_2026-10-28.md](archive/PROJECT_STATUS_hotzone-162_2026-10-28.md) — 1.9 KB
- [archive/PROJECT_STATUS_local-rebuild_2026-10-20.md](archive/PROJECT_STATUS_local-rebuild_2026-10-20.md) — 0.9 KB
- [archive/PROJECT_STATUS_mainline-v2_2026-11-04.md](archive/PROJECT_STATUS_mainline-v2_2026-11-04.md) — 5.0 KB
- [archive/PROJECT_STATUS_motion-clips_2026-10-24.md](archive/PROJECT_STATUS_motion-clips_2026-10-24.md) — 2.9 KB
- [archive/PROJECT_STATUS_motion-fidelity-E_2026-10-27.md](archive/PROJECT_STATUS_motion-fidelity-E_2026-10-27.md) — 3.7 KB
- [archive/PROJECT_STATUS_ougen8-shoe-163_2026-10-28.md](archive/PROJECT_STATUS_ougen8-shoe-163_2026-10-28.md) — 2.1 KB
- [archive/PROJECT_STATUS_posekeep_2026-10-24.md](archive/PROJECT_STATUS_posekeep_2026-10-24.md) — 2.8 KB
- [archive/PROJECT_STATUS_prev-round_2026-10-30.md](archive/PROJECT_STATUS_prev-round_2026-10-30.md) — 2.5 KB
- [archive/PROJECT_STATUS_quality-2026-10-19_逐字外迁.md](archive/PROJECT_STATUS_quality-2026-10-19_逐字外迁.md) — 2.4 KB
- [archive/PROJECT_STATUS_state-toggles_2026-10.md](archive/PROJECT_STATUS_state-toggles_2026-10.md) — 4.5 KB
- [archive/PROJECT_STATUS_v2-nine-fixes_2026-10-30.md](archive/PROJECT_STATUS_v2-nine-fixes_2026-10-30.md) — 3.6 KB
- [archive/PROJECT_STATUS_其它待办_逐字外迁_2026-11-01.md](archive/PROJECT_STATUS_其它待办_逐字外迁_2026-11-01.md) — 1.5 KB
- [archive/PROJECT_STATUS_历史归档.md](archive/PROJECT_STATUS_历史归档.md) — 74.4 KB
- [archive/PROJECT_STATUS_待办0-0b_逐字外迁_2026-10-28.md](archive/PROJECT_STATUS_待办0-0b_逐字外迁_2026-10-28.md) — 2.5 KB
- [archive/PROJECT_STATUS_既有待办_20261108.md](archive/PROJECT_STATUS_既有待办_20261108.md) — 9.7 KB
- [archive/PROJECT_STATUS_条目13-26_逐字外迁_2026-10-05.md](archive/PROJECT_STATUS_条目13-26_逐字外迁_2026-10-05.md) — 11.7 KB
- [archive/PROJECT_STATUS_条目14-31_逐字外迁_2026-10-06.md](archive/PROJECT_STATUS_条目14-31_逐字外迁_2026-10-06.md) — 9.7 KB
- [archive/PROJECT_STATUS_条目24_逐字外迁_2026-10-04.md](archive/PROJECT_STATUS_条目24_逐字外迁_2026-10-04.md) — 3.1 KB
- [archive/PROJECT_STATUS_条目25-27_逐字外迁_2026-11-01.md](archive/PROJECT_STATUS_条目25-27_逐字外迁_2026-11-01.md) — 2.1 KB
- [archive/PROJECT_STATUS_条目32_逐字外迁_2026-11-01.md](archive/PROJECT_STATUS_条目32_逐字外迁_2026-11-01.md) — 2.3 KB
- [archive/PROJECT_STATUS_逐轮流水_2026-10-17_逐字外迁.md](archive/PROJECT_STATUS_逐轮流水_2026-10-17_逐字外迁.md) — 13.7 KB
- [archive/deleted_backup_motion_ledger_20261024.json](archive/deleted_backup_motion_ledger_20261024.json) — 48.3 KB
- [archive/troubleshooting-2026-10.md](archive/troubleshooting-2026-10.md) — 1262.8 KB

