# 碧蓝航线 AssetBundles 解包项目 — 进度总结

**生成时间**: 2026-12-07（+ renderLive2D 十三批拆分收口：10 模块 / 51 函数 / 页面 −959 行）

> **🆕 2026-12-04 全库冗余清理（§2.14）**
> - **A 级（零风险，9.88 GB）**：`.diag/cubism_unity/` 下 3 份 `UnitySetup64-2022.3.39f1*.exe`
>   抽样哈希**完全相同**（头/中/尾各 16 MB，`95588C23|1A04BF1E|C9A5EA99`），Unity 已装好在
>   `D:\Unity 2022.3.39f1`（`Unity.exe -version` → `2022.3.39f1`，许可证在
>   `%LOCALAPPDATA%\Unity\licenses\UnityEntitlementLicense.xml`）⇒ 安装包无保留价值。
>   另删 `.tmp` 续传残渣 48 MB、UnityHub 安装包 184 MB、`CubismUnityComponents-5-r.4.zip` 14 MB。
> - **297 个 Unity batchmode 编译日志**（55.3 MB）→ 打包 `unity_compile_logs_20261204.zip`
>   （3.6 MB，297/297 条目回读校验）后删除；文档/脚本引用数 **0/297**。
> - **`.diag` 顶层散落代码**：`check_diag_hygiene.py --archive` → `orphans_20261204_5.zip`，复查 `[PASS]`。
> - **`scripts/diag` 零引用脚本**：⚠️ **判据复核推翻首轮结论**——初版索引（按 basename 全库子串）
>   报 753 个零引用，复核发现有 131 个是**假阴性**（`wf16_regression.py` 等编排器用字符串列表
>   引用脚本名，不是 import）。修正后**严格零引用 622 个 / 1600**，已打包
>   `.diag/cleanup/diag_zero_ref_scripts_20261204.zip`（622/622 md5+长度回读校验）后 `git rm`。
> - **`check_paths` 基线本就是红的**：`git stash` 对照实测，清理前 **985** 个违规 → 清理后 **418** 个
>   （删除让违规数**减少 567**）。⚠️ 该闸门当前状态为 FAIL 属**既有基线漂移**，不是本轮引入。
>   `check_doc_numbering`（exit=2）同样在基线态复现。
>
> **第一批未处理项已在第二批结清（§2.15）**：13 个死 profile 2.79 GB 已删、`gv_*` 269 MB 已删、
> `siren_main.zip` 10.4 MB 已删、15 篇 DIAG 文档已归档。仅 `edge_cdp`（1.18 GB，被孤儿进程占用）
> 与 `story_review.md`（活跃复核清单）保留。

> **🆕 2026-11-30 晚 A1~C 阶段（§594）**
> - **A1 电视「只能点一次」根因定案**：无 action 的区**不广播 listener**
>   → `TouchDrag23/24` 点了不写 `state_sets`。已修（`__l2FireTrigger` + 真实点击路径两处广播通道 2）。
>   实测 `touch_drag26` 从恒 0 → 1→2→3→4 累加。
>   第二层未修：电视区 drawable 在 y≈700 画布外、`vis=false`，玩家点不到 ⇒ 归入图标系统（B）。
> - **去钳位关闭**：修正 `[段数,op,x,y]` 解析后全库 70949 条曲线 **0 例越界**（上版 42423 是解析 bug）。
> - **专属图标影响面**：`ship_l2d_tips.json` 的 `by_model.icon_of` 覆盖 **62 模型 / 2148 条**，
>   5 种图标（l2dui 1989 / l2dui_5 73 / l2dui_6 54 / l2dui_2 24 / l2dui_3 8）；ougen_8 无专属图标。

> **🆕 2026-11-30 转回网页端 + SIREN 对照（§593 / audit_siren_vs_ours_20261130.md）**
> - **Unity 画廊放弃**（用户裁定）：连续暴露多类机制遗漏，不再投入。
> - **SIREN 对照**：拉源码 `.diag/ref_siren`（只读），28 项机制对照，
>   初判 5 缺口 → 复核只剩 1 真缺（type3/apply 已由 state_sets 覆盖、去钳位存疑、click_cd 2行冷门）。
> - **逐动作转场时长修复**：从 Animator `m_TransitionDuration` 提真值（0.5/0.25/0s），
>   写进 motion3 Meta + 前端 createMotion 主动 setFadeInTime。264 模型 fades 零回退、
>   7720 motion 抽检零回退、headless 验 idle=0.5/touch_idle21=0.25 PASS。脚本 `verify_motion_fades.py`。
> - **教训**：导出格式的默认值 ≠ 真源；对照清单 ≠ 施工清单（必须验语义等价）。

> **🆕 2026-11-29 listener 机制补齐（§590）**
> - 补 `listener_data`（反向链：动作播放→改参数，ougen_8 心型口红印记），
>   `AlListenerProbe` 验证：点 touch_idle11 → ButtHeart1 0→12 → 回 idle 后仍 12 → 存档 12，PASS。
> - 关键坑：JsonUtility 不能把嵌套数组 `[[2,["touch_idle11"],12]]` 反序列化成对象字段，
>   须 `scripts/diag/expand_listener_change.py` 展开成对象数组。

> **🆕 2026-11-29 参数保留三机制修复（§588/§589）**
> - P1 存档：`AlInteractive` 实现真源 `l2d_drag_<id>_<skin>_<ship>_target` 存档键，
>   revert==-1 时跨动作/重启保留；干净重启读回 1.00 已证。
> - P2 固定步长：过渡 dt 改 `Time.fixedDeltaTime`（对齐真源 CustomSmoothValue）。
> - P3 回弹点：ApplyRevert 只在 stopDrag 调（移除 OnClick 多余调用）。
> - 判据 `scripts/diag/audit_l2d_3fix.py` 三处全过。**一只鞋已由用户目视确认修好**。

> **🆕 2026-11-29 收尾：Unity 标尺交互真源对齐 + IL2CPP 探路**
> - **回落回归修复**：`_beforeAction` 只记录循环待机态（不再记录上一个动作）；动作结束改用渲染层
>   `CubismMotionController.IsPlayingAnimation()` 而非 `clip.length` 估算；拖拽松手清 `active`。
>   静态审计 `scripts/diag/audit_l2d_logic.py`（秒级、不占 Unity）：28 动作 + 13 参数全通过；
>   运行时审计 `AlFallbackAudit` 严格判据（循环待机态）28/28 PASS。详见 §585/§586。
> - **"一只鞋"真因 = 执行时机**（同网页端 `afterMotionUpdate`）：`AlInteractive` 执行顺序
>   `30000 → -1000`，让参数在 `SaveParameters` 之前写入快照。`AlShoseStick` 探针读帧末值
>   60 帧稳定 1.000 ⇒ PASS。详见 §586。**Unity 标尺已恢复干净状态（探针全关、交互正常）**。
> - **IL2CPP 探路**：确认碧蓝原版自带 `Live2dChar`(35 方法) 原生 Live2D 逻辑，项目自带
>   `il2cpp_api.py` 可反汇编取语义。复核发现 `csharp_vs_ours.md` 旧"缺口表"已过期——
>   3 none/6 partial 全部有等价实现，真正未实现的被调用缺口 = 0。详见 §587。

> **🆕 2026-11-18 晚起：渲染标尺基建（WF-69）**
> 为打破「D2 PASS 98 条全部同源自证」这个结构性缺口，引入**不经过被测映射**的外部实现：
> Unity + 官方 Cubism SDK 5-r.4。定位是**标尺**（出基准 PNG + 全参数/顶点快照），不是替代画廊。
>
> | 项 | 状态 (2026-11-19) |
> |---|---|
> | Unity Editor 2022.3.39f1 | ✅ 已装 `D:\Unity 2022.3.39f1`（rev `4e1b0f82c39a` 精确匹配）；安装包两次下载 SHA 不同 → 旧的断点续传副本**已证实损坏**（服务器裁决 6 点新 6/6 旧 2/6），换 fresh 副本装成 |
> | Unity 许可证 | ✅ 免费 Personal 已激活。OAuth 卡"正在登录"根因＝**提权 Hub(High) 与浏览器(Medium) 完整性级别隔离**，用提权进程把 `unityhub://` 回调喂回 Hub 即成功 |
> | 工程编译 | ✅ batchmode exit 0、全部脚本编译通过（修掉 4 类编译错：UniTask 未装→去 async、using 缺 Framework、命名空间歧义加 `global::`） |
> | Unity 标尺 viewer（官方 prefab + 状态机） | ✅ **跑通**。走官方 CubismImporter 生成 prefab（不用运行时 ToModel），Play Mode 完整显示立绘；相机须在 -Z 侧朝 +Z（模型正面朝 -Z）。动画按**游戏真源** `anim_state.json`（AnimatorController：default=idle / loops=13 / states=194）实现状态机，点击 drawable→驼峰转下划线→校验 states+clips→播放，实测 4 次正确播放 + 4 次正确拒播（touch_drag11/idle6 状态存在但无动作文件，与游戏一致）。详见 WF-70 / §584 |
> | 画廊侧同结构快照出口 `__l2DumpAll()` | ✅ 已接并**真调用验证 PASS** |
> | 对拍脚本 `scripts/diag/compare_with_gallery.py` | ✅ 已入库；**因标尺 PNG 不可用，尚未做真值对拍** |
>
> **标尺当前可用产物（`ok:true` 但画面不合格）**：antu_2 → 425 参数 / 701 drawable / 109 part /
> physics=true (425 参数) / 104 动作；2 帧间 94 个参数变化 ⇒ **参数+物理链路正确**。
> 不可用的只是 PNG：整屏品红底、模型仅占中心约 0.11% 像素。已排除的取景/朝向/双重 ForceUpdate
> 假设见 TROUBLESHOOTING 新增条目。`-nographics` 会在 `cam.Render()` 原生崩溃，必须用 `-force-d3d11`。
>
> **已真调用验证（DoD 6.5）**：`__l2DumpAll()` → antu_2 得 425 参数 / 701 带顶点 drawable；
> feiteliekaer_4 得 478 参数；两者签名不同 ⇒ 有区分力。见 `scripts/diag/verify_dumpall.py`。
>
> **⚠️ 两条必须连带说（本轮推翻的旧判断，见 TROUBLESHOOTING §579）**：
> 1. **「网页端没加载 physics3」是错的**。判据不能搜 `"physics3"` 字面量（0 次命中是正常的，
>    文件名来自 `FileReferences.Physics` 字段值）。vendor bundle 里有完整加载路径 +
>    `physics?.evaluate(model, dt)`，且 `verify_l2_physics.py` 早已判过「物理 4/0」。
> 2. **「换栈到官方 Web Framework 能补物理」也是错的**。pixi-live2d-display 本身就是官方 FW 的移植，
>    两边**同名类 40 个**（`CubismPhysics` 73 次 / `CubismRenderer_WebGL` / `CubismPose` …）
>    ⇒ 换栈零算法收益，而代价是 129 行依赖「FW 没有的机制」（`mm.state.currentGroup` 40 行、
>    ticker 优先级 25 行等）+ 14 处时序重验。**不建议整栈换。**
>
> **本库两条硬事实（勿再重跑）**：`physics3.json` **264/264 全有**；`pose3.json` **0/264**
> ⇒ 「不消费 pose3」不是缺陷（没有 pose3 可消费）。

> **🎯 权威方案：`docs/PLAN_gallery_v3_2026-11-06.md`**（建立画廊的完整方案·重定版·已并入外部经验，2026-11-06 原文逐字落库）。**执行以它为准**：目标定义 D1–D5、三阶段顺序、停止条件三条。`docs/PLAN_live2d_v2_2026-11-04.md`（阶段 A–F）作为**补充**：它的阶段 C（判定区 C1/C3/C4）是权威方案的盲区。⚠️ 停止条件三条**当前都是 0**（见权威方案附录 A/C 段），不得据阶段工作项打勾就声称「完善」。
> **📊 D2 验收现状（2026-11-12 S1060 定稿 —— 剔除 std-convention 自证后重跑）**：
> **判据已改成真判据（「页面不该为无配置行的区造动作」），全量 816 区重跑完成。**
> ```
> 分母（.diag/d2q_all.json）：area_total 816 | excluded 197 | not_judged 27 | pool 72
>                            **JUDGABLE 520**
>
> 全量 D2（7 批 / 215 模型 / 816 区）：
>   KNOWN_DEVIATION 422 | PASS 98 | PARAM_GROUP_CONFLICT 101
>   UNREACHABLE_POOL 72 | UNREACHABLE_OFFCANVAS 67 | 其余合计
>   **FAIL 0** | 通过率 **18.85%（98/520）**
>   2g 排序单列：可判 117 | **85.2%** | FAIL 17
> ```
> ⚠️ **三条必须连带说**：
> 1. **18.85% 不是「产品坏了」** —— 分母里 422 条是 `KNOWN_DEVIATION`
>    （std-convention 分支：页面为无配置行的区仍造了动作，属已知偏差，单列不计入通过）
> 2. 98 条 PASS **全部是 `kind=action`**，且其期望值来自 `ship_l2d_map.json`
>    —— 而**页面自己也 fetch 这张表**（`index.html:1884`/`:1658`）
>    ⇒ 这是**同源自证**，不是「与游戏一致」。真正「与真源一致」的计数是 **0**
> 3. 2g 的 FAIL 17 是真缺口（含 `kebensi_2/TouchBody` 期望 `touch_body` 实得 `touch_special`；
>    `feiteliekaer_4/TouchIdle43` 期望 `touch_idle43` 实得 `touch_drag22`）
>
> **✅ 停止条件②（规格表全量通过率）：90.33%（2158/2389），覆盖率 100%** —— 见 §2.10
>
> 全部作废：4491/4499（非可判分母）、**99.8% / 522 / 521**（旧 D2 口径，已被 18.85%/520 取代）、
> 1649/205/135/375/393/155/404、314/207/428/260、16/20/44/218/227/239/240、
> 92.2%/565、91.5%/564、96.1%/544、99.62%/520、FAIL 48/44/21/2。
> 当前唯一可用：**D2 = 816 / 520 / 18.85% / 85.2%(2g) / FAIL 0(PGC 101)**；
> **停止条件② = 2389 / 2158 / 90.33%**。
>
> **D1**：1a/1b/1c-a/1c-b/1d 已真判并有阴阳样本；**1f 降为 H 级**（四种取样口径全失效）。
> **🆕 2026-11-14 全量体检：真缺陷 1 个（已修），其余为误报/不适用/真源无数据**：
> **机制盘点**（11 真源文件机器抽取）：168 项 html 未提及 → A 已实现(改名) 25 / B 不适用 37 /
> C 待查 8 / **D 真缺陷 0** / 未判定 98（生命周期类）。
> **修复的真缺陷**：`ignore_action` **点击路径缺门**（真源 `live2ddrag.lua:235-238` 在 `startDrag`
> 里拦，被拦则 `_active` 不置位 ⇒ 点击也不该发生）。修复后 `verify_d1_d5 --offline` 由 6/0 升到 **7/0**，
> 行为验证双阴性对照 PASS。
> **C 类 8 项全部落实**：`GetL2dCvCalibrate`（`ship_skin_template` 2887 行**全空**）、
> `GetL2dSoundEffect`（仅 3 行有值）、`ExistVoiceKey`/`ExistExCv`（仅船坞 CV 列表页用）、
> `GetSpecialTouchEvent`（仅 spine 用）⇒ 均非缺陷。
> **feiteliekaer_4 五项全部结案**：①点空白播 main_* 已修（3 种 main）②首播残影**未检出**
> （首播vs二播 opacity/顶点差异均 0，阴性 PASS；此前"16 个顶点差异"查实是 idle 动画相位差）
> ③分屏线已修（-30→-14.01）④TD26/27/30-35 无载体（真源如此）⑤68 行 B1 同性质。
> 详见 `docs/REPORT_l2d_fullcheck_20261114.md`。

**🆕 2026-11-14 新能力：IL2CPP 接口语义可查（治「Lua 只有签名、语义只能猜」）**：
> **发现项目自带完整 IL2CPP 产物**（此前只搜 `inputs/` 漏掉了）：
> `files/il2cpp/Metadata/global-metadata.dat`（v31）+ `files/il2cpp/libil2cpp.so`（116 MB, x86-64）。
> **新建 `scripts/diag/il2cpp_api.py`**：`type` / `disasm` / `probe` / `find` / `buildmap` / `selftest`。
> 结构常量由权威计数反推校验（M_SIZE=36, TD_SIZE=0x58；`方法[13943]=Live2dChar.GetTouchPart` 自检 PASS）。
> **首批 17 个接口语义特征已产出**：`GetTouchPart` 498B/16 call/13 cmp = 遍历判定；
> `SetTouchParts` 19B/0 call = 纯 setter。⇒ 印证本轮修的 bug 与真源形态不符。
> `CubismModel`(14103)/`CubismParameter`(14104) 也在程序集内；
> `Live2DPainting`/`Live2DExtend`/`Live2dConst`/`AssistantInfo` 是纯 Lua 类，不在 C# 侧。
> 详见 `docs/WORKFLOW_il2cpp_api_20261114.md`。
>
> **分屏线（`idle17` 可拖分屏）结论：不是我们漏实现**。`Param75`/`ParamBox`/`ParamBox2`/`l2d_hx`
> 在 **116 MB binary 全文 + metadata 字符串池（2.27 MB）** 里均不存在，
> `Live2dChar` 40 个方法也不引用 ⇒ **没有代码驱动源**，只存在于 moc3 内部（478 参数里 462 个未被
> `ship_l2d` 使用，属 Cubism 运行时自管理族）。详见 `docs/DIAG_A_split_params_20261114.md`。

**🆕 2026-11-14 修复：点空白播 main_* 恒不生效（`GetTouchPart()` 语义错）**：
> **根因**：`GetTouchPart()` 旧实现只看「TouchSpecial/Head/Body 三个 drawable 是否**可见**」，
> 完全不看点击坐标 ⇒ `feiteliekaer_4` 上画布任意位置都返回 **1**
> ⇒ 空白分支 `if(_isTouchPart) return;` 恒拦 ⇒ **点空白永远播不出 main_***
> （`__l2IdleAutoDiag().pool` 明明是 `["main_2","main_1","main_3"]`）。
> 真源 `live2d.lua:1027-1029` 是 C# 侧按**鼠标位置**做命中，未命中返回 0。
> **修复**：新增 `_lastPointer`（onDown/onMove/onUp 更新），`GetTouchPart()` 改用
> `localHit(x,y)` 判命中名 ∈ 三部位。另加出口 `__l2SetPointer`。
> **验证**（`verify_touchpart_negctl.py`）：6 个空白点全播 main_1/main_2 且随机有效；
> GetTouchPart 空白=0 / 正中=1（有区分）；**FAIL 0**。既有回归 6 个非 idle 动作 0 个被误切。
> 详见 `docs/DIAG_feiteliekaer_4_20261114.md`。
>
> **TD20/21 的真实身份**（用户澄清）：不是普通判定区，是「点空白播 main_*」那套机制在数据侧的
> 残留行（`parameter="empty"`、`type=1` 但 `|0-1|>0.25` 不成立，真源自身也不播）。
> 真机制在 `mainlive2dpainting.lua:214-234` 的 `OnClick` **else 分支**。

**D3/D4/D5 五条补判据的真实状态（2026-11-14 更新：D4d 已修好）**：
> 🆕 **D4d「不残留」根因已定位并修复**（`docs/PLAN_D3c_D4d_D5b_D5d_20261113.md` §七/§八）：
> 读档值（`localStorage l2d_drag_*`）成功写入 core，但 **6ms 后被 idle 曲线抹回 0**
> ⇒ 真源 `live2ddrag.lua:573-577` 的「`parameterTargetValue` 持久」在页面缺失。
> **修复**：`index.html` 读档时同时写入 `actionStatePins`（每帧重申）。
> **验证**：`aerbien_3 memory TouchDrag1` 由 **FAIL(0.415→0.000)** 变 **PASS(0.415→0.415)**；
> memory 1/1 PASS、revert 2/2 PASS、FAIL 0。
> 另修判据自身两处：`sv is None` 恒绿 ⇒ `NO_DATA`；`_grp_back` 读取时机过早 ⇒ 移到 idle 后。
> **D3c** 补精确真源行号后标 DEPRECATED；**D5b** 样本 6/6 PASS；**D5d** 删「播满」死分支 + 补起播阴性对照。

**D3/D4/D5 五条补判据的真实状态（2026-11-11 更正）**：
> - **D4e 无 404**：✅ 补齐（全量 215/215 PASS + 阴性对照 3/3 FAIL）
> - **D3c 不跳(参数)**：⚠️ **结构性不可判** —— 不排除 motion 则 16/40 全是误报（曲线阶跃是设计），
>   排除 motion 则分母为 0（40/40 NO_DATA）；阈值稀释已修（逐参数 min，有真实规模阴性对照）
> - **D4d 不残留 / D5b 文本逐字 / D5d 音字同步**：⛔ 定义不成立，需先决策（见 TROUBLESHOOTING S1012）
> => 停止条件 3 仍不成立（5 条里只有 D4e 真正补齐）
> **环境安装（换机器复刻先做）**：
>   1. 装 Python **3.15**（2026-10-23 起本机约定；UnityPy 1.25.4 无 cp315 预编译轮子，需源码编译，见 §2 Python 行）。⚠️ 本机同时装着 3.14，`py -3` 指向谁由 `%APPDATA%\py.ini` 决定（现固定 3.15），**跑之前先 `py -3 scripts/diag/check_env.py`** 确认实际解释器与依赖
>   2. 仓库根 `py -3 -m pip install -r requirements-v2.txt`（3.15 上必须走阿里云/腾讯云源，清华源连 sdist 都没有；需 MSVC BuildTools 编译 UnityPy + lz4）
>   3. 校验依赖**真的可用**：`py -3 scripts/diag/check_env.py`（载荷级验证，比 `scan_build_deps.py` 强 —— 后者只做 AST 静态扫描，import 缺失也照样 exit 0）
>   4. 外部工具走 `scripts/paths.py`（adb/vgmstream/ffmpeg/chrome；env 或已知安装位兜底）
>   5. 画廊前端 vendor：`py -3 scripts/fetch_gallery_vendor.py --check`（4 个第三方 JS；spine-all.js 已换官方上游源；缺件用 `py -3 scripts/fetch_gallery_vendor.py` 补齐）

> 历轮会话流水（2026-09-20 ~ 10-17 逐轮记录）已逐字外迁 `docs/archive/PROJECT_STATUS_2026-10-17_逐字外迁.md`（A30 段）；本文只留当前状态。
> **2026-11-01 合并 fork 97 提交 + 全库路径迁移**：43 个 `.py` + 2 个 `.bat` 收进 `scripts/paths.py`，闸门由软档改默认全判红并补 `.bat`/`.ps1` 盲区（**§178 / WF-62**）；编号让号 `WF-30/31/32 → WF-60/61/62`、`§115/§116 → §177/§178`。五道闸门全 PASS。流水见归档 A2 段，结论在 **WF-63 / §179 / §180**。
> **用途**: 跨会话对接。**v1 时代历史已外迁 `docs/archive/PROJECT_STATUS_历史归档.md`**，本文只保留当前状态与主线。当前待办见 §6。
>
> **【其它待办】**（详述已外迁归档 A3 段，这里只留可执行结论）：
> · **结构隐患已消除**：21 个脚本的硬编码绝对路径 **2026-11-01 全量迁移落地**（`scripts/paths.py` 唯一出口，`AL_ASSETS_ROOT` 可覆盖；闸门 `check_paths.py` 默认全判红）⇒ 换盘符/换用户名/换机器不再炸。
> · **仍需跟进**：剧情 CG 混进 `Paintings_v2/` 的识别与分离（用户判据「脸黑的基本都是剧情 CG」，与缺脸是两类问题，见 §6.8）。
> · **控制台执行侧实测**（13 阶段全串行、稳态约 0.7GB、立绘 ≈1.25 秒/张、全量 4488 张 ≈1.5 小时）：结论在 §71 / §74 / §75，流水见归档 A3 段。


## 1. 项目概览

- 对碧蓝航线 Unity AssetBundle 解包、分类、导出、还原。
- 源路径 `D:\Azur Lane Assets\files\AssetBundles`，**196 类目 / 71,393 文件 / 21.89 GB**（2026-10-06 按类目清理：删 dorm3d/island/char/ui 共 **21,286 个源包 / 7.53 GB**，删除与登记同时落 `ledger/pruned.json` ⇒ `mumu_sync` 不再把它们报成"新增"；清理前 240 类 / 92,679 文件 / 29.42 GB。判据与过程 **§111 / WF-28**）；产物侧 `Output/` **7.80 GB**（44,907 文件），全仓约 **36 GB**（`files/` 27.99 GB + `Output/` 7.80 GB + `tools/` ~0；口径统一 = `scripts/diag/check_disk_footprint.py`，GiB。**2026-12-01 实测**，旧记 48.5 GB / 70 GB 已作废，见 §3 产物清单现状）。
- **当前主线 = v2 数据驱动管线**（见 §9）：零猜测、零手调，已全量收官。

### 仓库治理 ✅

> 详细判据与流水已外迁：[PROJECT_STATUS_2026-12_清理与Live2D修复_20261205.md](docs/archive/PROJECT_STATUS_2026-12_清理与Live2D修复_20261205.md)

## 2. 各部分进度

### 2.1 目录扫描 ✅
**71,393 文件 / 21.89 GB / 111 类**；输出 `asset_manifest.json`(20MB)。⛔ **`asset_manifest.json` 已不在盘上（2026-12-01 实测）**，可由 `scripts/scan_assets.py` 重建。脚本 `scripts/scan_assets.py`。
> ✅ 2026-10-06 重建：上一份停在 06-19 的 86,849 / 26.62 GB（三个月没跑，且那批数里含已按类目删除的 dorm3d/island/char/ui）。新数与 `scripts/diag/check_disk_footprint.py` 独立量出的 71,393 **逐位吻合**（两套工具同一结论才算数）。⚠️ 顺带否掉我上一轮的一句话：这份 manifest **没有**"只扫一层"的缺陷（它的 `path` 用反斜杠，最深 9 层，20,407 条是嵌套包）——那条误判来自我用 `/` 数层级，属判据自身写错，见 §112。

### 2.2 立绘导出 ✅
43,520 导出 / 0 失败。脚本 `scripts/export_assets.py`（UnityPy）。（v1 合成产物已被 v2 取代，见 §9.2。）

### 2.3 背景导出 ✅
1,922 张（bg 1,305 + helpbg 364 + commonbg 111 + loadingbg 72 + loadingbg_hx 13 + newshipbg 14 + worldhelpbg 29 + lotterybg 12 + backyardbg 2）。输出 `Output/Raw/{bg,commonbg,loadingbg,helpbg,...}/`。
> 2026-09-16 随源包更新全量重导 1897/1897；修 `export_assets.py` 漏设 `FALLBACK_UNITY_VERSION` 致新包加载失败。**2026-10-07 补两张** `bg_worldcruise_14`/`_tip`：源包比导出层新 8 天（不是解析失败），用 `--target bg --only <包名>` 定点补导——整目录重导会覆写 1,897 张已验证产物。⚠️ `Output/Raw/` 现 = **纯背景层（1,922 png / 2.0 GB）**，5 档管线不写不读，同日已删同层非背景 87 件 / 80.1 MB。✅ 画廊页 `backgrounds.html` 读 `Output/gallery_v2/bg_meta.json`（1,909 条，缩略图 `bg_thumbs/<类目>/` 720px / 76 MB）。命名**四档如实分开**：`exact 284` 配置表字段整值 / `baked 6` 图内烤字（OCR + 3× 目视双路径）/ `inferred 420` 同词根系列名 / `none 1,199` 按类目说明；每条可回指"表.字段 行号"，**背景不需要"还原"**（1 包 1 张 Texture2D 直出）。页面依赖 `Output/Raw/` ⇒ 已进 WF-15 承重白名单（删它=背景页全空）。判据 **WF-30** / 取证 **§115 + §116** + §111。
> ✅ **2026-10-07 导出层「同名覆盖」已修（§118 / WF-33）**：`loadingbg` 22 个多图包里 21 个装的是两张不同的画、Sprite tight-bounds 裁剪版顶掉整图、`login_260924` 整包漏导 ⇒ `EXPORT_TARGETS["bg"]["dedupe"]="distinct"` 按解码像素指纹分组（内容不同全留，第 2 张起 `__N`，只发「推断」名）；净增 23 张、缩略图 400→720px。⚠️ 源纹理天花板 `ASTC_RGB_6x6`（1024×576），**「无损」只指 PNG 封装**。**类目**：一级 = 场景背景 1,305 / 登录·加载 72 / 其他 532；`_hx` 并进登录（`root_dir` 留真目录、标「和谐版」）；合并后同类目内 13 个逐字节相同 ⇒ 按内容去重 **1,922 文件 → 1,909 条**（净增 23 张、**15 种新画面**）。**画面筛选**：1,305 张场景背景人工逐格标注（拼板 5×5 只印序号 + 17 格裁定）⇒ **有角色 535 / 无角色 770**；登录与其他 604 张未标注 = **不带 `has_char` 字段**（不是 0）。发布件 `inputs/gamecfg/bg_char_flags.json`，标注正本 `annotations/bg_char_{adjudications,labels}.json`；schema 3 + 五道闸门，默认「隐藏无角色 1,139」+ 常驻「已隐藏 770 张」。判据 **§119 / WF-34**。新图由「背景标注」复核台逐张补判（WF-55）。
> ✅ **2026-10-19 词根中文名补齐（§159）**：`memory_group.title` 是活动名正本，与词根靠**活动名拼音**（`activity_sp_story.story`）+ **养成计划拼音**（`child2_ending.performance`）桥接 ⇒ 发布器证据路线 3→**5 条**（memory > story > re_map > perform > child2）；消费端新增 `category` 类目档（44 条，**非官方名、单列一档**）。**有中文名 54 组 / 591 张**（原 26 组 / 216 张），**英文显示词根 70 个 / 460 张 → 9 个 / 58 张**（剩 9 个全表零引用，保留英文不硬凑）。
> ✅ **2026-11-24 筛选区改常驻（§221）**：命名档/画面/类目三行始终可见，chipset 固定右列；点标签不再收起或穿插。2560px 横排、点击后位置不变、390px 无溢出；`bg_page_probe` 全量通过。

### 2.4 音频导出 ⚠️（本地齐；最新全集待核）
| 指标 | 数值 |
|---|---|
| 本地 BGM（2026-11-29） | 源包 / FLAC / 索引 / 台账各 **579**；20.34 小时；7,818,300,090 字节；官方中文名 54 / 专辑 10 |

**只读对账**：逐项路径、大小、时长、FLAC MD5 对齐；热更清单571包的大小/MD5全匹配，加8份安装包历史留存恰为579。12张配置表403个不同引用中399匹配，**4个名称待查**，不能称最新游戏全部齐；缺当期清单版号与完整安装包音乐枚举。`rebuild_bgm_library.py --check` 只核本地源包/FLAC，产出须单独 `--approve bgm`（不是 `audio`）。本轮未下载/补导/改音乐或台账，未重新整条解码；旧569首全解码与7份PCM回环、净回收12.81GB是历史结果（§113/§158），不外推到新增曲目。首轮全部音频4,370 WAV/~14GB也是历史口径。详见 **§216 / WF-50**。

### 2.5 Live2D 模型还原 ✅（2026-09-21 动作层重建；2026-09-22 补齐 9 个 bundle → 269 模型；2026-09-26 修 5 个贴图索引错绑）

> 详细里程碑与逐项判据已外迁：[PROJECT_STATUS_2026-12_清理与Live2D修复_20261205.md](docs/archive/PROJECT_STATUS_2026-12_清理与Live2D修复_20261205.md)

### 2.6 Spine 动态立绘 ✅（v2 提取 + 全屏 CG 导出 + viewer 修复，2026-09-19）
> ✅ **2026-09-29 分层改认权威清单**：每个 `Output/Spine_v2/<目录>/parts.json` 由 prefab 的
> `SkeletonGraphic` 节点落盘（层名 + `localScale` + `startingAnimation` + `initialSkinName` + 位移），
> 索引与 viewer 与 `cg_export.html` **都只读它**，缺文件非零退出不回落 glob。
> 修掉 30 个目录多画 / 15 对本体与和谐版逐像素相同的 CG。做法 **WF-14 追加**、踩坑 **§64**。
`scripts/extract_spine_v2.py` 双结构兼容提取到 `Output/Spine_v2/`，232 主包。⛔ **`Output/Spine_v2/` 已不在盘上（2026-12-01 实测）**，可由 `extract_spine_v2.py` 从源包重建。gallery 内 `spine-all.js`(3.8) 分层实时播放。**2026-09-19 三修复**：①相机视口（`SceneRenderer.resize()` 不更新 viewport → 比例怪）②`my` 变量遮蔽 TDZ（假「N 层失败」+ 取消失效）③过滤 0 秒空占位动画、默认播 `normal`、缺动画层回落 normal；另支持 JSON 骨架（beierfasite_g）。**全屏 CG 导出**：`cg_export.html` 渲染 setup pose 批量落盘 `Output/CG_v2/` **231/231 成功**（含二次像素包围盒构图修正）。⛔ **`Output/CG_v2/` 同样已不在盘上（2026-12-01 实测）**，可由 `cg_export.html` 重建。
> ✅ **2026-09-26 Spine 三修**（补 `setSkin`｜CG 按 `animFrame` 全量重导｜弹窗取景 `boundsOf` 不再把"挂了附件"当成"会画出来"）结论与判据在 **§42 / §45 / §46** 与 WF-14 追加，流水外迁 A15 段。两条承重事实：**设 skin 前后画面大小不变、只是腿回来了**；**光加 `setSkin` 对 CG 导出无效**（CG 渲 setup pose，腿是动画第 0 帧的 AttachmentTimeline 挂上去的）。
> ▸ **取景遗留问题**处理史已外迁：`docs/archive/PROJECT_STATUS_framing-legacy_2026-10-29.md`（原第 110 行）。

### 2.7 UI/图标导出 ⏳ 未处理
`ui/` 4,059 文件 + 各 icon 目录数万，可复用 `export_assets.py`。优先级最低。
> ⚠️ **前置条件已变（2026-10-06）**：`ui/` 的 4,278 个源包按用户裁定删除，**只留 `ui/commonui_atlas`**（它是 `a2_2` / `2b_2` 两个已还原皮肤的 atlas 页依赖，删了重提取会缺页）⇒ 这条待办现在**必须先 `mumu_sync` 重拉 `ui` 类目**才能开工（`pruned.json` 已登记，diff 会把它们列成"归档"而不是"新增"，重拉要显式点名）。

### 2.8 资源分类整理 ❌ 裁定不补（2026-10-07）
`scripts/organize.py` 已写从未跑，现判定**不补**：它按 06-19 的 Raw 目录名写死（`Raw/painting` 单数已不存在→立绘整段 no-op；10 个背景类目只认 5 个，`backyardbg/newshipbg/worldhelpbg/lotterybg` 会被静默丢弃；`Raw/{metapainting,shoppainting,paintings}` 落进 `processed` 名单谁都不处理），而唯一真会执行的动作是 `organize_live2d` 把 7 张裸 `texture_0N.png` 复制进**生产目录** `Output/Live2D/`。它产出的分类结构也与 v2 产物（`Paintings_v2/Spine_v2/Paintingface/Audio`）重复。⇒ Raw 侧真实缺口已于同日接完：画廊「背景库」页 + 配置表来的中文命名（**WF-30** / **§115**），见 §2.3 与待办第 8 条。脚本本体留在 `scripts/` 未删。

### 2.9 Wiki 舰船数据 ✅
862 舰 / JSON(name,faction,ship_type,rarity) / `Output/WikiData/ship_data.json`。脚本 `scrape_wiki_fast.py`(8线程92秒)。已知：148 艘缺阵营（联动/特殊舰）。

### 2.10 真源规格表验收（behavior_spec） ✅ 全量跑完 + 停止条件2 达成（2026-11-12 用户拍板收口 ≥90%）

> 详细判据与流水已外迁：[PROJECT_STATUS_2026-12_清理与Live2D修复_20261205.md](docs/archive/PROJECT_STATUS_2026-12_清理与Live2D修复_20261205.md)

### 为什么不在本轮修（决策记录）→ 详见 [docs/archive/PROJECT_STATUS_change通道为何不在本轮修_20261108.md](docs/archive/PROJECT_STATUS_change通道为何不在本轮修_20261108.md)

### 2.11 L2D 互动机制全覆盖工程 ✅ 完成（2026-11-13）

> 详细里程碑与逐项判据已外迁：[PROJECT_STATUS_2026-12_清理与Live2D修复_20261205.md](docs/archive/PROJECT_STATUS_2026-12_清理与Live2D修复_20261205.md)

### 2.12 Live2D 六层真源还原（2026-11-15）✅

> 详细里程碑与逐项判据已外迁：[PROJECT_STATUS_2026-12_清理与Live2D修复_20261205.md](docs/archive/PROJECT_STATUS_2026-12_清理与Live2D修复_20261205.md)

## 2.13 互动/渲染异常离线扫描（2026-11-18）✅ 工具落地

> 详细判据与流水已外迁：[PROJECT_STATUS_2026-12_清理与Live2D修复_20261205.md](docs/archive/PROJECT_STATUS_2026-12_清理与Live2D修复_20261205.md)

## 2.14 2026-12 工程整理与机制对齐（三批）✅

| 指标 | 数值 |
|---|---|
| `.diag` 总体积 | 17.63 GB → **4.90 GB**（净释放 12.73 GB，两批） |
| `scripts/diag` 脚本数 | 1,600 → **978** |
| `docs/` 顶层文档 | 72 篇 → **57 篇** |
| merge 上游提交 | 277（冲突 32 个全部解决） |
| 静态立绘全量 | **4088 / 4089**（`bisimai` 源包 `CAB-80068e...` 不在依赖表，非管线 bug） |
| 表情差分 | **14276 张**（只裁脸槽 274x249，单皮肤 68MB → 12MB，**省 82%**） |
| 立绘总体积 | 18.15 GB |
| 机制对账表 | `docs/MECHANISM_PARITY.md`，**67/67 真源函数**（✅40 / ⚠️21 / N/A6 / ❌0） |
| 参数写入口 | `__l2DragTarget` 10 处写入收敛为 1 个出口 `targetValueSet`，裸写入 0 |
| **巨型函数拆分（13 批）** | `renderLive2D` 16070 行 → **10 个模块 / 51 函数**，页面 19751→**18792 行**（−959）。模块：`l2d_{hittest,trigger,fx,split,hud,motion,util,rows,target,relation}.js`（命中几何/冷却互斥/门控/触点特效/分屏线/参数平滑/曲线纯函数/零依赖工具/配置行查询/目标值存储/relation 状态机）。**每批三道判据**：静态逐字等价（按 commit SHA 取父提交）＋ 运行时阴阳探针 ＋ 硬链 `--check`。方法见 WF-69；**23 批/83 函数/16 模块**（含 UI 控制 / 氛围层 / 类型判定 / 点击响应链 / 滑杆 / 字符串规范化）；**2026-12-07 修复 merge 丢失 `idName` 致参数面板失效**（含视线跟随）；核心循环（play/stateApply/paramExec/stateTick）与短函数中的高度状态耦合者（stepSeqAll/l2SetPaused）经评估**不拆**（WF-69 第十四/十七批）|

**三批各自的详情与判据**：
- 冗余清理（两批）：[PROJECT_STATUS_2026-12_清理与Live2D修复_20261205.md](docs/archive/PROJECT_STATUS_2026-12_清理与Live2D修复_20261205.md)
- merge 回归三处（§647）/ DragMachine 三处对齐真源（§649）/ 对账表逼出的三处实证修复（§651）
- 本轮全景与踩坑：[docs/HANDOVER_20261206.md](docs/HANDOVER_20261206.md)

**DragMachine 三处要点**：撤回 moc3 钳制（§647 加反了）/ 落笔改直写 `_parameterValues`（Cubism setter 会钳，游戏不会）/ 累加基准读持久目标值 `parameterTargetValue`。实测 `tgt` 1→2→3→4→5 而 `core` 停 3。**对账表硬约束**：没有真源行号的禁止标 ✅ ⇒ 已取代 `docs/audit_siren_vs_ours_20261130.md`（该表只写 SIREN 行号、无我们的实现行号）。

## 2.15 Live2D 真源单一数据流 + 自动回归（2026-12-09）✅ 骨架完成
`build_l2d_behavior.py`（真源→`l2d_behavior/<model>.json`，127 成功/137 跳过）｜`validate_l2d_behavior.py`（覆盖完整性/语义自洽/旧数据对账三闸）｜**`regress_l2d_behavior.py`**（CDP 真实点击+读 core 参数+比对期望，FAIL>0 非零退出，CI 可用）｜`report_l2d_gaps.py`→`docs/L2D_GAP_REPORT.md`（画廊 136 模型/引用 3588/缺失 884/对齐 113）｜`docs/LIMITATIONS_LIVE2D.md`（6 类静默断链）+ `docs/PLAN_SINGLE_SOURCE_L2D.md`（A→D 迁移路径）｜页面只读接入 `__l2Behavior*`，`__l2UseBehavior!==1` 时行为不变。

**回归器 6 类 SKIP**：NEEDS_HOLD/OLD_CHAIN_INCOMPLETE/NO_GEOMETRY/TOO_TINY(n<50)/MUTEX_OTHER_ON/GROUP_NOT_IDLE1。动画场景（idle1）几何每帧漂移（n=60↔66、cy=672↔696），CDP 两命令间就移 24px ⇒ 改**页面内原子点击**（同帧取坐标+验证+派发；页面 0 处引用 isTrusted）。无 listener 模型（108/127）跳过逐区重载，省 85% 时间。
**本轮修的 5 个缺陷（证据）**：① `Segments` 是扁平数组 `[t0,v0, tag,t1,v1,…]`（按嵌套解析 ⇒ `stateParams=0`）；② `stateParams` 判据须「末值非零 + 交互动作写过 + **idle 不写成非零**」（只看前两条得 272 条噪声，加「idle 提过就剔」误杀符纸剩 2 条）；③ **同一 draw 真源多行必须聚合**（58 组合，最多 7 行；`zones[draw]=` 覆盖致 `aijier_4/TouchDrag1` 丢 `touch_drag1`）；④ **`skin_ids_for` 空集不能返回 None**（退化成不过滤 ⇒ `beianpudunii_2` 拿全库 2052 行、zones=122）；⑤ **回归需逐区重载页面**（`TouchDrag8/9` 互斥开关 `change=[[2,["TouchDrag9"],0]]`，顺序测互相清零致误报）。**澄清（不是 bug）**：点 `TouchDrag25` 后 23/24/25 三区 `vis` 全 false、`bbox` 移到 `[-32,-727]`，真源 `ata`/`react_condition` 均空 ⇒ moc3 keyform 响应，游戏行为，符合「判定区逐层出现并覆盖」。
## 3. 已加工资产清单

| 类别 | 文件数 | 大小 | 说明 |
|---|---|---|---|
| Paintings_v2 | 4,452 | 16.07 GB | ⛔ **已不在盘上**（2026-12-01 实测 `Output/Paintings_v2` 不存在）。v2 静态立绘，可由 `compose_paintings_v2.py` 从源包重建 |
| Spine_v2 | 235 目录 | 3.64 GB | ⛔ **已不在盘上**（2026-12-01 实测 `Output/Spine_v2` 不存在）。v2 Spine 提取，可由 `extract_spine_v2.py` 重建 |
| Live2D | 9,691 | **4.68 GB** | ✅ 现存。Live2D 模型（文档旧记 262 模型 / 5.31 GB，实测文件数 9,691 / 4.68 GB） |
| Audio | 20,914 | **1.27 GB** | ⚠️ 仅 CV2 20,914；**BGM_flac 561 首已缺失**（见 §2.4，可从源包重建） |
| CG_v2 | 235 | 0.89 GB | ⛔ **已不在盘上**（2026-12-01 实测 `Output/CG_v2` 不存在）。Spine setup pose 全屏 CG，可由 `cg_export.html` 重建 |
| gallery_v2 | 340 | ~0.19 GB | ✅ 现存（文档旧记 4,705 文件，实测 340 文件——缩略图等结构已变；硬链 5 个文件与 `gallery_src/` 正本共享） |
| gv_HEAD / gv_c47cf59 | — | — | ⛔ **2026-12-04 已删除**（§2.15）。原为 SIREN 差分用画廊快照副本，269 MB；删除前验证 `ship_l2d_tips.json` 可确定性重建（脚本实跑产物 MD5 与快照相同）且已写回 `gallery_v2/` |
| Paintingface | 13,910 | **1.40 GB** | ✅ 现存（文档旧未单列） |
| files/AssetBundles | 57,067 | **27.99 GB** | 源数据（只读）。文档旧记 56,520 / 27.67 GB，实测略增（源包增量同步） |

（v1 旧产物与历次调试目录已清理；**2026-09-20 磁盘清理 126 项/7.3GB 与硬链接去重 531 文件/~358MB 的完整流水**（含"重复资产被画廊按文件名引用故不能删"的判据）见归档 A3 段与 `windows-hardlink-dedup-verify` 技能。**2026-12-01 实测**：`Output/` 由旧记 48.5 GB 降至 **7.80 GB**，主因是 `Paintings_v2`(16.07 GB)、`Spine_v2`(3.64 GB)、`CG_v2`(0.89 GB)、`Raw`(2.02 GB) 等大产物目录已不在盘上；全仓由 70 GB 降至 **~36 GB**。上述产物均可由源包经对应脚本确定性重建，非承重数据。）


## 4. 工具链

| 工具 | 版本 | 用途 | 状态 |
|---|---|---|---|
| Python | **3.15** | 运行脚本 | ✅（v2 用 `py -3`）｜**2026-10-23 起约定 3.15**：UnityPy 1.25.4 全部核心依赖已实测可用（5 项载荷级验证 + 3 个核心脚本与 3.14 输出逐字相同）。⚠️ 官方无 cp315 轮子，UnityPy/lz4 由本机 MSVC 18 编译；`%APPDATA%\py.ini` 已固定默认 3.15，3.14 保留作对照/回退 |
| UnityPy | 1.25.3 | 读取/导出 AssetBundle | ✅ 用户级 pip（必须设 `FALLBACK_UNITY_VERSION="2022.3.62f3"`） |
| Pillow | 12.x | 图像处理 | ✅ |
| numpy | 2.x | 立绘层像素运算 | ✅（`compose_paintings_v2` 依赖） |
| requests / websocket-client | — | wiki 抓取 / CDP 探针 | ✅（后者 import 名是 `websocket`） |
| ffmpeg | 7.1 | 音视频处理 | ✅ |
| vgmstream | v2117 | CRIWARE 音频解码 | ✅ |
| ALPA | 1.0.5.1 | 立绘注入/预览（参考真值） | ✅ 需 Java 17 |
| AssetStudio | v2.4.1 | 可视化预览/导出 | ✅ |
| spine-all.js | 3.8 | Spine 运行时（gallery 复用） | ✅（2026-10-18 换官方上游 3.8 构建；`fetch --check` 4/4 + 版本 3.8.75 + 前端符号 9/9 全覆盖，见 WF-36/§122） |
| **本机 VS Code 侧**（不属本仓库） | oaicopilot 0.4.2 | 会话通道 | ⚠️ 已打两枚补丁（**路径别名重定向** + **SSE 流内错误转真异常**）；别名链**是单点**，加跳前必须 `--probe` 实测终点，改完必须 `sync_session_model.py --list` 核对，见 §175「第三次复发」 |


## 5. 关键文件清单

**核心脚本**：`scan_assets.py`、`export_assets.py`、`export_cue_audio.py`、`reconstruct_live2d.py`/`fix_model3.py`/`extract_motions.py`(★2026-09-21 权威映射重写)/`apply_live2d_motions.py`(★临时目录→备份换入)、`compose_paintings_v2.py`(★v2)、`extract_spine_v2.py`(★v2)、`export_dependency_manifest.py`、`build_gallery_index.py`、`make_thumbs.py`、`deploy_gallery.py`(gallery_src↔Output 硬链/漂移检查)、`fetch_gallery_vendor.py`(★2026-10-18 补 spine-all.js 官方上游源; 按 vendor 台账 sha256 补齐第三方库)、`mumu_sync.py`(★2026-10-18 同步范围放开为整棵 `files/`，`ONLY_TOP=[]`，`il2cpp` 等缺了可 sync 补，见 WF-35)、`ship_name_map.py`、`scrape_wiki_fast.py`、**`run_v2_full.py`**(两阶段全量驱动)、**`update_pipeline.py`**(★2026-09-29 新增：WF-15 那条 runbook 的阶段机，一条命令跑到待确认、第二条命令签字换入，见 **WF-23**)。

**可复用诊断/验证工具 `scripts/diag/`**：承重工具清单已逐字外迁至 `docs/archive/PROJECT_STATUS_diag-tools_2026-10-29.md`（原第 165 行）；具体清单以目录为准（该清单的计数已过期）。
**MuMu 同步当前默认**：`mumu_sync diff/sync` 仅枚举 `AssetBundles`；全 `files/` 必须显式加 `--all`。非空同名目录会报错保留，不递归删除（详见 WF-64；WF-35 记录的是 2026-10-18 的旧默认）。

**文档**（导航见根目录 `README.md`，写入路由见 `AGENTS.md`）：
- `docs/SOURCE_OF_TRUTH.md` ★**真源清单**（游戏真实数据在哪/语义/验证脚本 + 四条正确性方法 + 已否证假设）——**Live2D 任务前必读**
- `docs/DEV_LOG.md` 操作手册 · `docs/WORKFLOWS.md` 可复用工作流 · `docs/TROUBLESHOOTING.md` 踩坑 · `docs/ERRORS.log` 错误流水
- `docs/tools/` ALPA、AssetStudio 使用说明
- **项目技能库 `.agents/skills/`**（16 个，入库；具体以目录为准）：`live2d-web-runtime-integration`、`live2d-motion-extraction-audit`、`unity-assetbundle-painting-restore`、`spine-web-runtime-integration`、`headless-chrome-cdp-batch-export`、`safe-pipeline-fix-targeted-rerun`、`windows-hardlink-dedup-verify`、`windows-local-server-launcher`、`windows-long-running-batch-detach`、`cn-blocked-resource-mirror-fetch`、`project-doc-governance`、`shared-worktree-takeover-commit`、`enforce-project-rule-as-git-hook`、`decision-brief`、`binary-container-vs-crypto`、`llm-relay-channel-alias-triage`(★2026-10-31 新建：中转层通道排障 + 别名链单点)——做同类任务前先查这里，别从零摸索
- `docs/archive/` 历史归档（含 `PROJECT_STATUS_历史归档.md`、旧目录审计报告、旧 Spine 交接）

**数据**：`asset_manifest.json` ⛔ **已不在盘上**（2026-12-01 实测，可由 `scan_assets.py` 重建）、`Output/dependency_manifest.json` ⛔ **已不在盘上**（2026-12-01 实测，86,398 条官方依赖表，可由 `export_dependency_manifest.py` 重建）、`Output/WikiData/ship_data.json` ✅ 现存、`Output/gallery_v2/index.json` ✅ 现存、`Output/paintingface_mapping.json` ✅ 现存。


## 6. 接下来的任务

### 🔴 2026-11-03 五条 Live2D 待办（**2026-11-06 更新：T1/T2 已解决**）
**✅ T1 已解决（2026-11-06，§316）**：真因**不是** motion3 数据层的定值曲线（§308 当时的定性错了），而是**主裁决点落错** —— `stateApply` 写在 `beforeModelUpdate`，值不进快照、帧末被 `loadParameters` 覆回。挪到 `afterMotionUpdate`（§311）后，`touch_drag3` 播放中 `Stock1/Stock2` 均保住 1，判据 `verify_t1_silk2.py` **10/10**。｜**✅ T2 已解决（§311/§320）**：`ShoseOff` 一个参数就控制两只鞋（不需要联动 `Param352`，旧结论已推翻，见 §306/§316）；§320 又修掉 `_wdvSkipIdx.add` 导致的「快照永久冻住、读回值 stale」（连点往返 7/7 → **0/8**）。｜🔴 仍待办：T3 播非 `idle8/9` 待机时被「臀部特写件」遮挡（疑似 §191 副作用）｜T4 系统性映射审计（`_partIds[0]='Part406'` ≠ `Part0`，部件名已连错两轮）｜T5 `ougen_8` 部分动作手掌消失（`mail` 最明显，**先读 `.diag/find_hand_*.py` 交叉核对**）。

### ✅ 2026-11-13 T17 已解决：首页「分段导航」碍眼 = 注释泄漏
**根因**：`gallery_src/index.html` L9-L50 的 42 行 `/* */` 注释写在 `<head>` 里、`<style>` 之外
⇒ 浏览器当**纯文本**渲染 ⇒ 顶部被占 352px（`header.top` 360px）。
**修法**：改成 **HTML 注释 `<!-- -->`**（不改位置、行数不变）。
⚠️ **第一次试的"搬进 `<style>`"炸了** —— 注释正文第 4 行自带 `*/`
（``` `/* ---------- 标题 ---------- */` ```）会提前终止 CSS 注释
⇒ 后面 38 行变非法 CSS ⇒ **整个样式表失效、页面全白**。CSS 不支持嵌套注释。
⇒ 判据必须**三条一起验**：内容不变 + 不渲染 + **CSS 仍生效**（变量/规则数/gradient）。
**判据**：`verify_t17_header_comment.py` ALL PASS —— 泄漏文本 1→0、`header.top` 360→8、
阴性对照（未修复备份）抓到 leakHits=1 ⇒ 有区分力。详见 TROUBLESHOOTING §577。

### ★ 2026-09-29 画廊视觉（Q 轮）已定稿并刷进正本 → 详见 [docs/archive/PROJECT_STATUS_q-round-visual_20261112.md](docs/archive/PROJECT_STATUS_q-round-visual_20261112.md)（2026-11-12 逐字外迁）
> 诊断产物/缓存均在 `.diag/`（不入库，本机可继续用）。画廊前端**直接改 `gallery_src/` 里的正本即生效**（与 `Output/gallery_v2/` 已硬链，2026-09-26 起 4/4）；`py -3 scripts/deploy_gallery.py --check` 查有没有静默断链，`--relink` 补链，默认模式是断链后的 copy 回退。换机器/清过 `Output/` 后先 `py -3 scripts/fetch_gallery_vendor.py` 补运行时库（只双击 `Output\gallery_v2\` 里的 bat）。

### 既有待办 → 详见 [docs/archive/PROJECT_STATUS_既有待办_20261108.md](docs/archive/PROJECT_STATUS_既有待办_20261108.md)

## 6.5 换工作目录 / 换机器 → **先读 [docs/HANDOVER_换目录交接_20261113.md](docs/HANDOVER_换目录交接_20261113.md)**

> 换目录/换机器要做的四件事、以及 `check_paths.py` 报 720 个写死绝对路径的处置，
> 详见 [docs/HANDOVER_换目录交接_20261113.md](docs/HANDOVER_换目录交接_20261113.md)。

36. ✅ **Live2D「花瓣不下落 / 动作后半段冻住」第六~九轮已闭环**（2026-10-08→10-09，§123 追加-I…XIII / WF-36）：花瓣＝相位参数越界只硬钳不回绕（运行时补丁 ⑤ 按 ModF 取模，`gezi_2` 白名单 22 个）；「切动作瞬间部件闪一下」根因＝`Param25` 是两套互斥手部美术的开关。
     ⚠️ 两条本修法**没有回答**的遗留：`ArtMesh325-330` 在 `home` 实态仍全暗；snapswitch 表只有 `gezi_2` 一份且在 gitignore 的 `Output/` 里（全库 260 皮肤无表，需拍板）。
     ⚠️ 已作废别重走：环境层这条线已被 **§117 第四轮整体撤销**（见 §6.35）；「家族级整族全灭就退上一好值」第二层实测撤销。
     ↳ **逐字流水已外迁**：[PROJECT_STATUS_6.36-6.37_取证流水_20261206.md](docs/archive/PROJECT_STATUS_6.36-6.37_取证流水_20261206.md)

37. ⚠️ **手部虚影：v2 定点修复 + A/B 已过（2026-10-14）**；取证边界与独立待办保留，逐字流水已外迁（同上归档）。关键结论：
     - ✅ 游戏录屏钉死一条「别修」：`home` 第 1~3 秒贴脸特写、15~16 秒人整个不在画面 ⇒ 源动作本来的镜头，不是我方取景 bug。
     - ✅ 导出侧独立判死：源 clip 逐键对账三道断言全过（名字↔moc3 索引 / 绑定数求和 203+0+300=503 / 逐键取值），`home` 502 条曲线 0 异常。
     - ⚠️ **十几轮探针的结构性盲区**：探针一律直接调 `motionManager.startMotion` ⇒ 绕过页面 `play()`，因此漏掉 `play()` 里的机制。**新探针必须走 UI 入口。**
     - **别再重跑**：按 ⑯ 重生成台账（不存在可复现的函数表）、「阶梯键被导出成插值」、「环境层盖 pose」（§117 撤销）、「部件门关着」（当时仪器坏，重测后结论不变但依据已换）。
     - **别再投的方向**：家族级「整族全灭就退回上一好值」—— 33 个家族常态就有 18 个全灭，该信号不区分「该灭」与「闪灭」，已撤销。
     - ✅ 账目：`PROJECT_STATUS.md` 曾 540+ 行超红线，2026-10-10 第十九轮已瘦身（535→450）；无头探针已加 cache-buster（固定 user-data-dir 会端出缓存里的旧症状）。

38. ⏳ **gezi touch_idle 抽搐/做不完**：`5e9e859` 修常量回绕仍复现；数据/叠加层已排除，留待后续，见 §199。

---

## 7. 新会话对接指南

> **🆕 最新一手现场：[docs/HANDOVER_20261206.md](docs/HANDOVER_20261206.md)**（对账表 67/67 + 三处实证修复 + 轮播池恢复 + 本轮踩的 8 类坑）

新会话发送：
```
我在做碧蓝航线 AssetBundles 解包项目。
进度: D:\azurlane-assetbundle-toolkit\PROJECT_STATUS.md
规则: D:\azurlane-assetbundle-toolkit\AGENTS.md（含文档写入路由表）
当前主线: v2 数据驱动管线（§9）+ gallery_v2（§10）
下一步: [具体任务]
```
要点：**画廊视觉（Q 轮）的待用户拍板项与待办在 §6 顶部 ★ 块，接手先读它**。静态立绘 / Spine 已由 v2 全量收官，Live2D 动作层已于 2026-09-21 按权威映射重建完毕，**2026-09-23 网页交互层三个根因（命中包含判定 / idle 循环 / V-P 坐标系）已修并回归**。接手前先读 §9 理解「游戏数据自洽、不要猜坐标/不要按位置猜参数名」这一核心结论。**验动效一律看内容**（曲线条数、Id 是否命中参数表、值是否随时间变化），不要只看 `currentGroup`/组名标签——空壳也能"启动"，这个坑已踩过一次（`docs/TROUBLESHOOTING.md` §17、`docs/WORKFLOWS.md` WF-7）。**验交互一律用独立锚点**——合成点击若与被测映射同源会自洽闭环、全绿也说明不了对齐（§20、WF-16）。历史 v1 调试见 `docs/archive/`，一般无需再读。**背景库那条线（2026-10-07 交接，全文在 §115/§116 + WF-30）**：① **未决两件**——`*_tip` 同批 OCR 读到的奖励舰名 6 条里 3 条在 `ship_meta.json` 的 `cn` 查不到（读错 vs 译名口径不明 ⇒ 该字段故意不发布），以及 `exact > baked` 优先级**当前是空规则**（没有一张图同时有两种源，所以只打印不报绿，真出现冲突样本再升级为闸门）；② **别再走的路**——"把 OCR 铺到其余 1,190 张无名图"已抽样否证（48 张可用收益 **0/48**，那 4 条"像标题"全是奖励句子与机型名牌；工具 `scripts/diag/bg_ocr_yield_sample.py`），`helpbg` 那 364 张在 773 张表里**零引用**、连表 join 也没有；**词根中文名的两条自动路本轮都跑到天花板**——
 ⑤⑥⑦ **三条历史项目已收官，逐字流水外迁**：[PROJECT_STATUS_7_历史项目段_20261206.md](docs/archive/PROJECT_STATUS_7_历史项目段_20261206.md)
     ⑤ 背景名拼音桥（213 根命中 18 组 150 张，多义不发）；⑥ 背景库改造 P0~P4 全收官（现状 §2.3，取证 §118 / WF-33）；
     ⑦ 背景库 P5「AI 超分」**做完 263 张后被用户整体否决 ⇒ 已彻底撤销、不留半成品**（清理清单见归档 / §121；最大失误记 WF-35 第 9 条：样张给成了看不见缺陷的尺度）。

**远端拓扑（2026-11-01 起）**：`origin` = `MrKLLM/azurlane-assetbundle-toolkit`（本地领先 100 个提交，**未推送**）；`fork` = `fuzhe01/azurlane-assetbundle-toolkit`（**已对齐**，`rev-list --left-right --count fork/master...HEAD` = `0 0`）。`fork` 侧曾有 97 个独立提交（分叉点 `149053b`），已全部并入且**从未 force push**；备份 ref `backup/local-master-before-fork-merge` / `backup/fork-master-1c16cea` 保留可回滚。⚠️ 以后同步 fork 只能合并、不能强推 —— 那份 97 提交是真实工作量。

---

## 8. 技术备忘

**立绘命名**：`{舰名}`默认皮 / `_2`第2套 / `_tex`纹理 / `_n`夜战 / `_hx`换色 / `_rw`人物 / `_bj`背景 / `_front`前景 / `_jz`舰装 / `_alter`改造 / `_hei`黑化。多数脸烤进 `_rw`（仅 ~4% 有独立 face 部件）。
> **⚠️ 语义纠正（用户 2026-09-20 实测确认，别再按字面理解）**：**`_hx`「换色」实为和谐版**（内容被和谐处理后的立绘，不是调色变体）；**`_n`「夜战」实为不显示背景的立绘**（同一皮肤的无背景版，不是夜间场景）。二者都不是"另一套皮肤"。
> **⚠️ 又一处字面陷阱（用户 2026-10-03 纠正，见 **§88**）**：**`_hei`「黑化」实为剧情演出里的黑脸剪影**——不是另一套皮肤、**不是单独角色**、**本来就没有配音**（这 16 个键 `category` 全是 `story`、表内皮肤名是 `？？？`）。语音/台词层对它"不回退、归零算预期"是**对的**，但代码注释里"独立发声实体（用户裁定）"那句是错误转述，别当授权往下推。
> **✅ 画廊标签已改准（2026-09-20）**：`build_gallery_index.VARMAP` 由 `{'hx':'换色','n':'夜战'}` 改为 `{'hx':'和谐版','n':'无背景版'}`，重建 index 后 **1746 条皮肤 label 更新**，逐字段 diff 确认**非 label 字段变化 0**、船集合与皮肤集合完全不变、无「夜战/换色」残留。组合态形如 `皮肤2·无背景版·和谐版`。

**Live2D 结构**：`Output/Live2D/{name}/` = `{name}.model3.json` + `.moc3` + `.physics3.json` + `texture_*.png` + `motion/*.motion3.json`。

**PPtr 解析**：`m_Sprite=(FileID,PathID)`；FileID=0 本包，FileID=N → `SerializedFile.externals[N-1]` 的 CAB 名（≠ manifest deps 字母序）。

---

> ▸ **§9 当前主线 v2 数据驱动管线（2026-09-15 已完成）** 已逐字外迁：`docs/archive/PROJECT_STATUS_mainline-v2_2026-11-04.md`（原第 349-385 行）。

## 10. 本地资产浏览平台 `Output/gallery_v2` ✅（2026-09-15）

> ▸ 画廊**形态描述**（本地网页 / 数据规模 / 参照对象）已外迁（逐字）：`docs/archive/PROJECT_STATUS_gallery-shape_2026-10-29.md`（原第 377 行）。
> ▸ 画廊**数据/前端功能清单**与 **11 项权威输入恢复（2026-10-23）**、**Live2D 动作数据补全 + 播完回落（2026-10-24）**已逐字外迁：`docs/archive/PROJECT_STATUS_gallery-detail_20261112.md`（原第 385-392 行）。
> ▸ 画廊**运行方式 / 运行时库台账 / 5 样本预览线**等运维细节已外迁（逐字）：`docs/archive/PROJECT_STATUS_gallery-ops_2026-10-29.md`（原第 388-389 行）。
> ▸ **5 样本 Live2D 预览线**、**画质 2x·DPR 校正**、**取景与视角记忆**三节的完整取证均已在 `docs/archive/` 下（逐字）；原始行号见各归档文件首行注释。`docs/archive/PROJECT_STATUS_gallery-5sample_2026-10-29.md`（原第 393 行）。
- **✅ 11 项权威输入已恢复（2026-10-23，游戏版本 9.7.385 → 9.7.395）**：新 clone 后 `check_inputs.py` 从 11 项缺失转为 **2 个台账全部一致、exit 0**。重建链路 `34 → 35 → 41 → 37 --scalar-all → 42 / 45 / 46 / 47 / 48`（azdata 另走 `publish_azdata_local.py`），原始数据取自本机 `files/AssetBundles/sharecfgdata`（32 表 / 113.4 MB）与 `files/AssetBundles/scripts64`。
  - **链路可信度有硬证据**：`voice_actor_cn.json`（525 行 / 10827 B）与 `character_voice.json`（85 行 / 12505 B）重建后 sha256 与旧台账**逐字节相同**；azdata 的 `statistics`(6438126 B) / `template`(3745427 B) 字节数亦完全相同。
  - **变了的就两行**：`ship_skin_words` 2574→2575、`ship_skin_template` 2870→2871（azdata 同名表 5060419→5062169），增量是**尼尔联动角色 A2 / 2B**（id 11700010 / 11700020 / 11700021），属真实版本更新而非解析错误。
  - ⚠️ **版本号此前是硬编码的假台账**：`42_publish_gamecfg.py` 与 `publish_azdata_local.py` 都把 `9.7.385` 写死，游戏已到 395 仍在台账里记 385。已改为**从 `files/version.txt` 读盘**，版本号只有一个权威来源。
- **✅ Live2D 动作数据补全 + 播完回落修复（2026-10-24）** —— 已闭环，完整取证（ConstantClip 曲线全丢 / 播完不回 idle 两个缺陷、旧画廊数据不能抄、「部件消失」取证为源模型特性）逐字外迁：`docs/archive/PROJECT_STATUS_motion-clips_2026-10-24.md`（原第 393-406 行）。

---

> **历史归档**：v1 时代攻关路线、多部件合成已知问题清单（Bug#1-#4）、7-30/7-31 修复记录、bj 背景层专项、调参工具 v3-v6 会话流水、旧 Spine Viewer 调试史 → 全部见 `docs/archive/PROJECT_STATUS_历史归档.md`。

> ▸ **2026-10-19 HitAreas 补全**：`fix_model3.py` 对 `Touch*` 先查 `touch_<x>`，没有再退回 `<x>`；全库 38 模型补 128 个 `TouchIdle*→idle*`（含 ougen_8 脱鞋 TouchIdle6→idle6）。`TouchDragN` 只播 drag 动作（有 touch_dragN 用同名，否则轮转）；脱鞋是玩家拖动交互，不能改播 idle6。取证 §130。
