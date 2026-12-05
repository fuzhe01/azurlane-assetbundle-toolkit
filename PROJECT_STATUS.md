# 碧蓝航线 AssetBundles 解包项目 — 进度总结

**生成时间**: 2026-12-04（+ 跨动作状态判据纠正）（**全库冗余清理（两批）**：`.diag` 17.63 GB → **4.90 GB**（累计释放 **12.73 GB**）。第一批 A 级删 3 份重复 Unity 安装包 9.88 GB + 归档 622 个零引用脚本；第二批删 13 个死 Chrome profile 2.79 GB + 两个 gv_* 快照 269 MB + 归档 15 篇取证文档。详见 §2.14 / §2.15。此前数字治理见下方历史段）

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

---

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

## 2.14 全库冗余清理（2026-12-04）✅

| 指标 | 清理前 | 清理后 | 释放 |
|---|---|---|---|
| `.diag` 总体积 | 17.63 GB / 57,291 文件 | **7.70 GB / 57,002 文件** | **9.93 GB** |
| `.diag/cubism_unity` | 10.03 GB | 0.004 GB（13 文件） | 9.99 GB |
| `scripts/diag` 脚本数 | 1,600 | **978** | -622 |
| `.diag` 顶层散落代码 | 1（`skill_add.py`） | **0** | — |

> 完整记录（含逐项判据与流水）已外迁：[PROJECT_STATUS_2026-12_清理与Live2D修复_20261205.md](docs/archive/PROJECT_STATUS_2026-12_清理与Live2D修复_20261205.md)

## 2.17 曲线 Target 排序全库根治（2026-12-05）✅

| 指标 | 修前 | 修后 |
|---|---|---|
| 未排序文件 | 1808 / 8270 (21.9%) | **0** |
| 丢弃曲线 | 261933 (54.5%) | **0** |
| 其中 Parameter | 231126 | 0 |

> 完整记录（含逐项判据与流水）已外迁：[PROJECT_STATUS_2026-12_清理与Live2D修复_20261205.md](docs/archive/PROJECT_STATUS_2026-12_清理与Live2D修复_20261205.md)

## 2.16 全库 Live2D 体检脚本 + 三项批量修复（2026-12-04）✅

| 检查项 | 判据 | 结果 |
|---|---|---|
| A 配置行对齐 | 皮肤表 ship_l2d_id ↔ map 行 id | ✅ |
| B 动作可达性 | 磁盘 motion3 − (区action ∪ idle组 ∪ chain) | warn=3（游戏侧未下发） |
| C 参数量程 | moc3 参数都有 {min,max,default} 且自洽 | ✅ |
| D 曲线 Target 排序 | Model→Parameter→PartOpacity | ✅（A/B 实验证明无害） |
| E 拖拽参数污染 | kind=='drag' 不得进 carry | ✅ |
| F 分屏线标定 | 分屏线参数在 moc3 量程表里 | ✅ |
| G 门控自洽 | gated 参数在 moc3 且非每帧量 | ✅ |

> 完整记录（含逐项判据与流水）已外迁：[PROJECT_STATUS_2026-12_清理与Live2D修复_20261205.md](docs/archive/PROJECT_STATUS_2026-12_清理与Live2D修复_20261205.md)

## 2.15 全库冗余清理 第二批（2026-12-04）✅

| 指标 | 第一批后 | 第二批后 | 本轮释放 |
|---|---|---|---|
| `.diag` 总体积 | 7.70 GB | **4.90 GB** | **2.80 GB** |
| `docs/` 顶层文档 | 72 篇 | **57 篇** | −15（外迁归档） |
| D 盘可用 | 79.40 GB | **82.50 GB** | +3.10 GB |

> 完整记录（含逐项判据与流水）已外迁：[PROJECT_STATUS_2026-12_清理与Live2D修复_20261205.md](docs/archive/PROJECT_STATUS_2026-12_清理与Live2D修复_20261205.md)

### 2.18 merge 上游 + 静态立绘全量 + Live2D 换台机制（2026-12-05）✅

| 指标 | 数值 |
|---|---|
| merge 上游提交 | 277（冲突 32 个全部解决） |
| 静态立绘全量 | **4088 / 4089**（`bisimai` 源包 `CAB-80068e...` 不在依赖表，非管线 bug） |
| 表情差分 | **14276 张**（只裁脸槽 274x249，单皮肤 68MB → 12MB，**省 82%**） |
| 立绘总体积 | 18.15 GB |
| 脸槽坐标 | `Paintings_v2/face_slots.json`（2218 皮肤） |
| 轮播池 | `Live2D/motion_pool.json`（264 模型 / 88KB） |
| moc3 量程 | `gallery_v2/moc3_param_ranges.json`（4.4MB / 264 模型，**此前前端从未加载**） |

**修复的三处 merge 回归**（详见 §647）：
① 静态引入 `spine-all.js` → `THREE is not defined` ⇒ 后续内联脚本停摆
② `l2Now` 等 7 个声明丢失 ⇒ `app.ticker` 回调每帧中断 ⇒ **`internalModel.update` / `_render` 双双 0 次**
   （修后各 113 次 / ticks 456）
③ 累加结果只活一帧（`paramExec.commit` 每帧清空 cells）⇒ 写进持久表 `__l2DragTarget`

**电视换台机制对齐真源**：
```
touch_drag27「换台」      moc3 量程 [0,3]  ⇒ 3 个电视画面
touch_drag26「换台计数」  moc3 量程 [0,5]  ⇒ 5 次上限
```
`fixL` 原来只按配置 range（`[-999,999]`）钳 ⇒ 累加越过 3 后无 drawable 覆盖 ⇒ 画面不切。
叠加 moc3 量程钳制后实测：`1→2→3→3→3` 与 `1→2→3→4→5`，`__l2Moc3Clamp=10`。
**全库同类 19 行**（`chaijun_6/touch_drag18` 等）一并修复。

**新增反向取证闸门** `scripts/diag/audit_mechanism_parity.py`：
`docs/audit_siren_vs_ours_20261130.md` L16 把 `listener change kind1/kind2` 标 ✅ 已等价，
但依据只写了 SIREN 行号、**没写我们对应哪一行**；实测 `FireListener` / `FireAreaListener` 均 0 处。
该工具强制每条断言定位到承载逻辑 + 附反向证据，当前 3 条断言 **0/3 PASS**。

**新增验收**：`verify_tv_cycle.py`（换台循环）、`verify_accum.py`（累加）、`cdp_tab.py`（CDP + rAF 保活）。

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

---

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

---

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

---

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

36. ✅ **Live2D「花瓣不下落 / 动作后半段冻住」第六~九轮已闭环（2026-10-08→10-09，§123 追加-I…XIII / WF-36）**：
     花瓣＝相位参数越界只硬钳不回绕（运行时补丁 ⑤ 按 ModF 取模，gezi_2 白名单 22 个）；「切动作瞬间部件闪一下」根因＝`Param25` 是两套互斥手部美术的开关，游戏用 `Animator.Play()` 瞬时切换（源包 layer0 462 状态、出边过渡 0 条）从不落在中间，而我们走 2s 淡化必穿过中间那段 ⇒ 修法 (b) 已落：只对互斥美术开关类在切换时钉住进来 clip 的边界值（表 `Output/Live2D/<model>/<model>.snapswitch.json`，判据脚本 `scripts/diag/l2d_snap_criterion_scan.py --emit`，gezi_2 进表 33 参数、相位/口型类零误伤）。
     ↳ **主症状「手一闪一闪」未解决 → 交接见下一条 §6.37**；本条逐字流水（含 追加-III/VI/VII/VIII/IX/X/XI/XII/XIII 的原文与撤回的假设）见 `docs/archive/PROJECT_STATUS_S6重条目瘦身_逐字外迁_2026-10-10.md`（A28 段，原第 286-364 行）。
     ⚠️ 两条本修法**没有回答**的遗留：(1) `ArtMesh325-330`（台账说 `Param25≥0.2` 该亮）在 `home` 实态仍全暗＝B 组还被另一道门关着（画面实测手在，`.diag/zoom_f055.png`）；(2) `ParamJTEyeOpen` 进了表但无效——眨眼层在 `afterMotionUpdate` 之后才写它，钉值被盖掉。
     ⚠️ **待拍板**：snapswitch 表目前只有 gezi_2 一份，且在 gitignore 的 `Output/` 里；臂 ⑤+⑨ 每模型都要跑一次无头 ⇒ 全库 260 皮肤批量 ≈ 9~17 小时。并进资产更新台，还是按需单模型生成？清过 `Output/` 不重生成＝静默退回旧行为。
     ⚠️ 已作废别重走：环境层这条线已被 **§117 第四轮整体撤销**（见 §6.35）；「家族级整族全灭就退上一好值」第二层实测撤销；真台账规模是「管显隐的参数 99/532、真绑定 1,061 对」（原先 504 / 22,028 灌了 95% 的水）。

37. ⚠️ **手部虚影：v2 定点修复 + A/B 已过（2026-10-14）**；以下保留取证边界与独立待办。交接过程见 §123 追加-XXV~XXXII。
    - ⛔ **判死前提「那 34 片＝手」（本轮，新臂 ㉒ `--handdark`）**：两条独立阳性对照——① 只留这 34 片渲染，`home` 第 4 秒画布**零不透明像素**（压根不在取景里），第 7 秒也只占屏 0.6%；② 逐组 hide（A 与 g01…g06 各一张）画面上举着的手**一次都没变**。⇒ 臂 ⑤ 台账与 ⑲「锁存律」分出的家族名单**从未被验过对应哪块美术**，建在其上的判据（含补丁 ⑦ 的「互斥手部美术开关」前提）一律降级为未证。
      ⚠️ 留痕（本节前几版的原句，别照它修）：「**该画手的那组美术（`ArtMesh325-335 / 355-360`）在 `home` 实态里整段是灭的**」——已被上面 ① 推翻：那批片压根不在取景里，画面上举着的手另有其片；「预路过能把锁存的美术带亮」同批作废。
    - ✅ **游戏录屏钉死一条「别修」**：home 第 1~3 秒贴脸特写并甩出画面、15~16 秒人整个不在画面 ⇒ 源动作本来的镜头，不是我方取景 bug（对照图见追加-XX）。
    - ⚠️ **十几轮探针的结构性盲区（本轮发现）**：探针一律直接调 `motionManager.startMotion` ⇒ 绕过页面 `play()`；而 `play()` 里 `played.add(g)` 是「残留复位层 restTick」唯一的装填条件，UI 路径下 home 播满 18.25s 会**回落 idle**（直接调则永远停在 home）⇒ 旧「关/开复位层」A/B 等于两台都关着做，回落那 700ms 参数渐变从未被量到。
    - ✅ **复现样本已到手（第二十一~二十二轮）**：用户指认第 4/7 秒两手没、9/11 各少一只、13 秒两手没；我方走 UI 入口在第 11.03 秒独立拍到「举臂无手」（逐字过程与两次假阳性见 §123 追加-XXI/XXII）。
    - 别再重跑：~~按 ⑯ 重生成台账~~（不存在可复现的函数表）、~~「阶梯键被导出成插值」~~（四条阴性对照判死）、~~环境层盖 pose~~（§117 撤销）、~~「我们只有 1.5 秒站立」~~（抓帧时钟假象）、~~补丁 ⑧「预路过」~~（实测无效、从未入库，追加-XX）、~~手的形变参数导出丢了~~（逐键 0 偏差、moc3 里没有手指参数，`l2d_hand_param_diff.py`）、~~㉙ 面积猎帧抓到的骤降~~（两个事件回帧手都在，追加-XXIV）、**新增：任何只读 `drawables.opacities` 的「手在不在」判据**（对顶点坍缩与画外取景全盲）。
    - **待拍板**（未变，原文见本节上方 §6.36 那条）：snapswitch 表只有 gezi_2 一份、且在 gitignore 的 `Output/` 里。
    - ✅ **交接通道补成"图 + 数"两样（第二十六~二十七夕）**：「暂停」（空格同效）冻帧后同时交参数向量、各片包围盒**和画布 PNG**（服务端把图剥出来另存同名 `.png`；判据 ⑫ 已进 `l2d_pause_e2e.py`，12/12 过）。回放器加 `--gateab`（同一帧四种摆法）与 `--buftrace`（走产品自己的 `#l2Motion`+`#l2Replay` 做直播扫描）。
    - ⚠️ **旧冻帧回放结论仍只作仪器史**：冷启动回放不能揭示不可见片；这一盲点后由直播细扫与 v2 A/B 接替，判据见 §123 追加-XXVII 与 §141 追加。
    - ✅ 导出侧本轮独立判死：源 clip 逐键对账三道断言（名字↔moc3 索引 / 绑定数求和 203+0+300=503 / 逐键取值）全过，`home` 502 条曲线 **0 条异常**。
    - ✅ **v2 已落地并收窄（两轮）**：页面按当前 clip 的 `File` fetch motion3（502 曲线 / 33 开关 / 58 键）。**收窄**：clip 内只钉 `snapMidGate=['Param27']`（虚影唯一的门），其余 18 个开关参数恢复平滑插值——GL 系是 0→18.25s 单段长坡，最近键法会在 ~9.1s 整体翻转，＝用户报的手势/高光切换不对。370 样本：修复态影带 0/370、`--snap-off` 反向 140/370、无逃逸；暂停回归 12 PASS+1 SKIP。判据 §141；交接 `docs/HANDOFF_6.37_手不见了_2026-10-12.md`。
    - ⚠️ 本轮离线新事实（假设，未验）：`home`/`touch_head` 的曲线**全是 `Target=Parameter`，一条 `ModelOpacity`/`PartOpacity` 都没有**；而 `idle` 150 条 / `effect` 51 条 `PartOpacity`。环境层只搬 Parameter（`if(c.Target!=='Parameter') continue`）⇒ **部件级显隐在网页侧整层缺失**（这条独立缺口由此接上），若手的显隐走部件级通道，home 期间没人写它。
- ⚠️ **第十二轮（2026-10-11，§123 追加-XVI…XIX）更正 + 判据 A 定案**：录屏就是 `home`（起点约在 clip 3.3s 处）。
       游戏"站立举手"≈10.5s 与数据里 `ParamHandLChange`/`ParamForearmLChange2` 等 **6.33~16.83s 恒定 10.5s** 对上
       ⇒ **导出没问题**；我先前说的"我们只有 1.5s"是 `l2d_gallery_capture.py` 的**时钟 bug**（拿 `performance.now()`
       当 dt，每帧截图耗 0.7~1.2s ⇒ 帧号与模型时间脱钩 7~34×）。工具已加逐帧墙钟 `timeline.json` + 时间轴自证，
       但**自证仍 FAIL**（期望 5.83s vs 真实轴 9.31s；合成 `__tnow` 那条路已证不管用）⇒ **修到 PASS 前无头抓帧
       不许用于时序判据**；像素 time-warp 亦自判死（正放代价 ≈ 倒放）。⚠️ §6.35 那组"125.8‰ vs 45.5‰"能量对照
       出自同一把尺子，**重测前不许再当结论引用**。主问题剩下的分支不变：显隐锁存（追加-XV）+ `effect` 层 51 条
       PartOpacity 未搬；修法候选 (a) 预路过补齐键 (b) 每帧显式写不透明度。
     - **别再重跑的四条**（`§123 追加-XII` 全是否证）：部件(Part)门关着 / 导出丢了曲线 /
       「`home` 不驱动的那 30 个参数」/ 两套 drawable 名字数组错位。
       ⚠️ 其中"部件门关着"这条**当时的仪器是坏的**（读的是不存在的键 `D.partMatch`/`parts.defaultValues`），
       第十轮用正确读法重测后**结论不变**（部件 195 片全程为 1），但依据已换——别再引用旧那条取证过程。
       **别再投的方向**（`追加-XIII`）：家族级「整族全灭就退回上一好值」——33 个家族常态就有 18 个全灭，
       该信号不区分"该灭"与"闪灭"，兜住一帧没救回来、反而多钉 0.4 秒，已撤销。
     - **两条独立小缺口**（与主问题无关，随时可做）：表漏 5 条 clip（`touch_body`/`touch_idle1`/
       `touch_idle2`/`touch_idle15`/`touch_drag1`，开头 0.6s 内 `Param25` 非常量 ⇒ 放宽恒定窗口即可）；
       全库 260 皮肤都没有表（每模型要跑臂 ⑤+⑨ 各一次无头，约 2~4 分钟，批量 9~17 小时，需拍板）。
     - **账目与坑**：① ~~`PROJECT_STATUS.md` 已 540+ 行超红线，§6.36 里那些 ✅ 过程段该整段逐字归档~~
       （**已于 2026-10-10 第十九轮做完**：535→450 行，§6.36/37 与待办 5/8 的过程段逐字外迁 **A28 段**，
       四条核对全过；段号→文件的查找表新建在 `docs/archive/README.md`）；② `gallery_src/index.html` 曾有未提交的「3D 宿舍」入口导致硬链 7/8，
       **2026-10-14 收尾复查已是 10/10 同 inode、漂移 0**；③ 无头探针已加 cache-buster（固定 user-data-dir 会端出缓存里的旧 `index.html`，
       症状是"补丁改了但行为逐帧相同"）；④ 「暂停」按钮已做完（2026-10-11，§6.37 末段）。
     - **取证与工具**：判据脚本 `scripts/diag/l2d_snap_criterion_scan.py`（`--emit` 落表）；
       探针 `scripts/diag/l2d_part_flicker_probe.py` 臂 ⑤ `--mapall` / ⑨ `--deform` / ⑩ `--snapab` /
       ⑪ `--partcheck` / ⑫ `--gatefind`；台账 `.diag/l2d_opacity_map_gezi_2.json`；
       时间轴 `.diag/l2d_snapab_gezi_2_{off,on}.txt`。
38. ⏳ **gezi touch_idle 抽搐/做不完**：`5e9e859` 修常量回绕仍复现；数据/叠加层已排除，留待后续，见 §199。

---

## 7. 新会话对接指南

新会话发送：
```
我在做碧蓝航线 AssetBundles 解包项目。
进度: D:\azurlane-assetbundle-toolkit\PROJECT_STATUS.md
规则: D:\azurlane-assetbundle-toolkit\AGENTS.md（含文档写入路由表）
当前主线: v2 数据驱动管线（§9）+ gallery_v2（§10）
下一步: [具体任务]
```
要点：**画廊视觉（Q 轮）的待用户拍板项与待办在 §6 顶部 ★ 块，接手先读它**。静态立绘 / Spine 已由 v2 全量收官，Live2D 动作层已于 2026-09-21 按权威映射重建完毕，**2026-09-23 网页交互层三个根因（命中包含判定 / idle 循环 / V-P 坐标系）已修并回归**。接手前先读 §9 理解「游戏数据自洽、不要猜坐标/不要按位置猜参数名」这一核心结论。**验动效一律看内容**（曲线条数、Id 是否命中参数表、值是否随时间变化），不要只看 `currentGroup`/组名标签——空壳也能"启动"，这个坑已踩过一次（`docs/TROUBLESHOOTING.md` §17、`docs/WORKFLOWS.md` WF-7）。**验交互一律用独立锚点**——合成点击若与被测映射同源会自洽闭环、全绿也说明不了对齐（§20、WF-16）。历史 v1 调试见 `docs/archive/`，一般无需再读。**背景库那条线（2026-10-07 交接，全文在 §115/§116 + WF-30）**：① **未决两件**——`*_tip` 同批 OCR 读到的奖励舰名 6 条里 3 条在 `ship_meta.json` 的 `cn` 查不到（读错 vs 译名口径不明 ⇒ 该字段故意不发布），以及 `exact > baked` 优先级**当前是空规则**（没有一张图同时有两种源，所以只打印不报绿，真出现冲突样本再升级为闸门）；② **别再走的路**——"把 OCR 铺到其余 1,190 张无名图"已抽样否证（48 张可用收益 **0/48**，那 4 条"像标题"全是奖励句子与机型名牌；工具 `scripts/diag/bg_ocr_yield_sample.py`），`helpbg` 那 364 张在 773 张表里**零引用**、连表 join 也没有；**词根中文名的两条自动路本轮都跑到天花板**——
      拼音整值（`lazy_pinyin` 比 773 张表的中文短名）✅ 已发布 `inputs/gamecfg/bg_root_labels.json`：
      213 根里唯一命中 **18 组 / 150 张**，多义（`yujin` = 余烬/浴巾）一律不发；
      把词根当字段整值反查同行中文名 ❌ 已否证（命中 12 组多为错配：`night`→「休息或其它」、`commander`→「装扮」），别再跑；
      ⇒ 2026-10-19 补了**两条拼音桥**（`activity_sp_story.story` → `memory_group.title`；`child2_ending.performance` → 养成计划名）+ `category` 类目档：英文根 **70→9 个**（`bsmre`/`fujinwan`/`storymap_*` 等零引用根保留英文）；③ **换机器/清过盘之后要按序重跑**：`tools/sharecfg_re/41_export_lua_tables.py`（产 `.diag/sharecfg_re/lua_json/`）→ `49_publish_bg_scene.py` → `50_publish_bg_roots.py`（词根中文词典）→ `scripts/ocr_bg_tip_titles.py`（需 `rapidocr_onnxruntime`）→ `scripts/build_bg_meta.py` → `scripts/make_bg_thumbs.py`，然后 `deploy_gallery.py`；两份 `inputs/gamecfg/bg_*.json` 是 gitignore 的产物、**台账在 `MANIFEST.json`**，跑前先 `scripts/diag/check_inputs.py`；④ 页面依赖 `Output/Raw/`（已进 WF-15 承重白名单），个别包补导用 `export_assets.py --target <类目> --only <包名>`，别整类目重导覆写已验证产物；⑤ **探针瞬时红要重跑再判**：本机同时压着多个后台标注代理、或别的会话正在写 `gallery_src/index.html` 时，
     `原图真的解出像素`（等 2.5s 解码）与 `index.html 入口按钮` 会各红一次——实测三连跑 红/红/绿，
     **别把瞬时红当回归**，更不要在它红着的时候去改判据。
⑥ **背景库改造 P0~P4 全部收官（P2 于 2026-10-07 落地）**：四期现状见 **§2.3**；导出层取证 **§118** /
     流程 **WF-33**；P2 的口径与实现流水（1,305 格标注、17 格裁定、发布件、标注正本入库、schema 3、探针三组判据、两条别再走的路）**已逐字外迁 A26 段**。结论一句话：有角色 535 / 无角色 770，从没标注过的 604 张用「缺字段」表达（绝不补 0）。
⑦ **背景库 P5「AI 超分」：做完 263 张后被用户整体否决 ⇒ 已彻底撤销，不留半成品（2026-10-08）**。
     取证先立住「糊在包里不在管线上」（抽样 130/130「导出即包内最大纹理」、源纹理 ASTC ≈3.5bpp、
     详情与全屏本就走原生 PNG），产物四条复核也全绿过；但用户看过成图裁定「细节被超分得不像样，
     不要超分了」⇒ **清理到只剩记录**：`Output/Raw_hd/`(2.1 GB)、`.diag/hd_test/`(18 MB)、
     `tools/upscale/`(310 MB venv+权重)、三个脚本（批处理 / 复核器 / 选型对比条）、
     以及 `build_bg_meta.py` 里整套 HD 逻辑（`--with-hd`、`img_hd`、两条闸门、`hd` 顶层键）
     **全部删除**，索引顶层键已回到 P2 时期的 12 键形状；要复原得从 `git show b86825b:scripts/...` 取。
     「原资产到底还能不能更清晰」的三条回答与**孪生扫描自我推翻**（数值全过的 6 对目视后 0 对可用）见 **§121**；
     本轮最大失误记在 **WF-35** 第 9 条：**样张给成了看不见缺陷的尺度**，等于把裁定放在没法裁的样本上。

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
