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
- 忽略规则收敛为「保留源码与文档，忽略游戏资产与生成产物」：忽略 `files/`、`Output/`、`tools/`、`.micode/`、`.mimocode/`。
- 生成产物与资产元数据已从 Git 索引移除，避免再次提交游戏资产。
- **提交闸门（两道 hook）已装并可自检**（2026-11-01 体检时发现 `.git/hooks/` 只有 `.sample` ⇒ 闸门从未生效）：
  `py -3 scripts/install_git_hooks.py --check` 退出码即结论（4/4 与正本逐字节相同）。
  ⚠️ `.git/hooks/` 不入库，**换机器 / 重新 clone 后必须重装**，否则 AGENTS.md 那两条规范形同虚设。见 **WF-60**。
- **静态体检基线已冻结**（`py -3 scripts/diag/check_lint_baseline.py`）：真缺陷类
  （`undefined name` / `redefinition` / 字典重复键）**必须 0**，其余 pyflakes 存量 **160 条**按 `(文件, 消息)` 指纹冻结、不许再增（行号漂移不假红；WF-61 / §179）。
- **五道闸门全 PASS**（2026-11-01 合并 fork 97 提交后重建，总耗时 < 3 秒）：`check_paths`（绝对路径存量 89/89 冻结 + 只拦新增）、
  `check_lint_baseline`（160 条指纹）、`check_doc_numbering`（§6 缺号 21 个冻结，**原「必须 1..N 连续」判据已废弃** —— 闭环条目逐字外迁后缺号是正确的归档结果，不是缺陷）、
  `check_diag_hygiene`、`check_merge_numbering`（**新增**，三方比对 `§N`/`WF-N` 撞车；合并产物自检用 `--worktree`）。见 **WF-63 / §179**。
  ⚠️ 该工具的判据**曾自带盲区**（2026-11-01 收尾时自查发现并修正）：旧正则把井号级数与号后形态钉死
  （只认 `^## §N` 与 `^### WF-N:`），漏掉了 `### §136.` 与 `## WF-42 标题` 两种真实写法 ——
  实测漏 19 篇 WF（42..59）+ 7 篇 §（136..142、155），使「WORKFLOWS 44 正篇无重复」成了**假绿灯**
  （真实 64 篇且有重复）。现按宽规则抓（井号级数不固定 + 号后可为 `:`/`：`/空格标题），
  并排除「追加/续/补/更正」续篇与 `§58.1` 子节；两种形态各做一次注入→必红、还原→必绿的阴性对照。见 **§180**。
- **依赖清单已入库** `requirements.txt`（此前 README 只写 `UnityPy + Pillow`，而实际 import 到 7 个第三方包，
  照旧 README 装完会在跑语音/画廊页时才炸）。

---

## 2. 各部分进度

### 2.1 目录扫描 ✅
**71,393 文件 / 21.89 GB / 111 类**；输出 `asset_manifest.json`(20MB)。⛔ **`asset_manifest.json` 已不在盘上（2026-12-01 实测）**，可由 `scripts/scan_assets.py` 重建。脚本 `scripts/scan_assets.py`。
> ✅ 2026-10-06 重建：上一份停在 06-19 的 86,849 / 26.62 GB（三个月没跑，且那批数里含已按类目删除的 dorm3d/island/char/ui）。新数与 `scripts/diag/check_disk_footprint.py` 独立量出的 71,393 **逐位吻合**（两套工具同一结论才算数）。⚠️ 顺带否掉我上一轮的一句话：这份 manifest **没有**"只扫一层"的缺陷（它的 `path` 用反斜杠，最深 9 层，20,407 条是嵌套包）——那条误判来自我用 `/` 数层级，属判据自身写错，见 §112。

### 2.2 立绘导出 ✅
43,520 导出 / 0 失败。脚本 `scripts/export_assets.py`（UnityPy）。（v1 合成产物已被 v2 取代，见 §9.2。）

### 2.3 背景导出 ✅
1,897 张（bg 1,302 + helpbg 364 + commonbg 111 + loadingbg 50 + loadingbg_hx 13 + newshipbg 14 + worldhelpbg 29 + lotterybg 12 + backyardbg 2）。输出原为 `Output/Raw/{bg,commonbg,loadingbg,helpbg,...}/`。
> 2026-09-16 随源包更新全量重导 1897/1897；修复 `export_assets.py` 漏设 `FALLBACK_UNITY_VERSION` 导致较新包加载失败的问题。⚠️ **`Output/Raw/`（2.02 GB，1,964 png）⛔ 已不在盘上（2026-12-01 实测）**：原为 09-16 那轮的冻结导出层，当前 5 档管线不写不读它、前端索引引用 0 处、唯一读者 `organize.py` 至今未跑（§2.8），可由源包确定性重导。取证 **§111**。

### 2.4 音频导出 ⚠️ **BGM 文件当前缺失**（2026-11-13 盘点发现；CV2 正常）

> 🔴 **2026-11-13 清理时发现**：`Output/Audio/BGM_flac/` **目录不存在**（全盘搜 `bgm-bsm-1.flac` 也为 0 命中），
> 但 `gallery_v2/bgm.json`（561 条索引）仍在引用 `../Audio/BGM_flac/*.flac`
> ⇒ **BGM 播放目前是断的**（索引有、文件无）。
> **不是本轮清理造成的**——本轮只删了 `.diag/chrome_*`、`.diag` 备份、`gallery_src/index.html.bak-s471`、
> `Output/gallery_v2/{_ship_l2d_map.old,hitarea_class.preS978}.json`，未触碰 `Output/Audio`。
> **恢复方式**：BGM 是**可从源包确定性重建**的产物（非承重数据）：
> `export_cue_audio.py`（导 wav）→ `transcode_bgm.py`（转 flac）→ `build_bgm_index.py`（建索引）。
> ⚠️ `build_bgm_index.py` 依赖 `.diag/sharecfg_re/lua_json/`（官方中文曲名/专辑名），该目录**仍在**、未删。

`Output/Audio/CV2/` = 20,914 文件 / 1.27 GB **（现存，正常，2026-12-01 实测）**。历史记录：BGM 曾为 **561 首 `.flac` / 7.10 GB / 19.84 小时**；其 561 个 wav（12.20 GB）在 `--verify-only` 561/561 全绿后已删。脚本 `export_cue_audio.py` / `transcode_bgm.py` / `build_bgm_index.py`（见 §126 / WF-39）。
✅ **音乐库索引与元数据完好**：`gallery_v2/bgm.json` 561 首；归属 377 首有出处、413 有用途、40 首官方中文名（10 张专辑）、17 首连舰名。⚠️ 换格式必须重跑播放验收（`.flac` 默认 MIME 是 `audio/x-flac`）；无损靠 `--verify-only` 的 md5+整条解码证明，不能靠格式名字。取证 **§112 / §113 / §126**。

### 2.5 Live2D 模型还原 ✅（详细历史见 [docs/archive/PROJECT_STATUS_2.5_Live2D还原_20261108.md](docs/archive/PROJECT_STATUS_2.5_Live2D还原_20261108.md)）
> ⚠️ **2026-12-04 跨动作状态（state/carry）判据已纠正，尚未全库铺开**：
> motion_chain.state_params 只有 12 个、且无 carry 通道；按 SIREN 口径应为
> state 290 + carry 272（feiteliekaer_4 实测与 SIREN 三项 **100% 一致**）。
> 新脚本 scripts/build_clip_state_carry.py + scripts/build_moc3_param_ranges.py，
> 产物写 motion_chain.json 的 clip_state_carry（**state_params 未动**），
> 前端已把 carry 并入复位豁免（实测 carryParams.size=272）。
> 详 **§636 / §637**。
> ✅ **2026-12-04 全库已完成**：clip_state_carry 264/264、gated_params 218/264（合计 1942 个）、moc3_param_ranges.json 264 模型。参数前置门控已实现并双向验证（阴性 pins 空 ⇒ 放行 0；阳性 Param65=0 ⇒ 拦 203）。
> ⚠️ 门控判据**必须排除每帧动画参数**（GATE_EXCLUDE / _GATE_NEVER）—— 照搬 SIREN 会把 ParamEyeLOpen 当前置，眨一次眼就锁死所有待机动作（详见 §637 三）。
> ⚠️ 副作用：motion_chain.json 5 MB → **65.7 MB**（逐 clip 明细）。若首屏变慢，可改按模型懒加载或只留 statePids/carryPids 并集（但后者会让门控失效）。
> ✅ **2026-12-04 补两处真源门控（§638）**：
> ① 绘制层「播放中必须等」（真源 `live2dpainting.lua:240`）已补到点击路径 ——
>    此前 `touch_idle16` 播放中 `TouchHead/Body/Special` 可点并打断动作（用户实测缺陷）。
>    A/B 实测：门控开→组不变；门控关→组变回落目标 `idle16`。
> ② `type=12` 扩展门缺**区间判定**（真源 `live2ddrag.lua:1281-1314`）已补，
>    语义是左开右闭 `num[0] < v <= num[1]`，且「区间不满足 ≠ 拦」而是该行规则不适用。
>    9 个值双向测试全过（含边界 0.01 不拦 / 10.0 拦）。
> ③ 两个 ❓ 结案：`type=11` 的 `action_list` 回落**不需要**（全库 29 行全带 num）；
>    「道具参数区间左开右闭」就是 type=12，已补齐。
> ⚠️ `gatedPids` 按用户裁定**保留**。三条门控并存不冲突：
> ✅ **2026-12-04 同日修正（§638.1）**：播放中门控连错三处 ——
> ① 手写 `{idle,login}` 把 30 个待机变体误判成"在播"⇒ 停在 idle16 时所有点击全失效；
> ② 位置错：加在 `fireTrigger`，但 `TouchHead/Body/Special` 走 `play()` 直连 ⇒ 对这三区无效；
> ③ 误挂 `OPT.gameMode`，「动作完整性」不是"游戏限制"，必须永远生效。
> 已移到 **`play()` 入口** + 用 `isPlayingNonIdle` + 从 gameMode 摘出。
> 三条豁免：`pr===MP.FORCE`（内部强制）/ 同组重播 / `?playinggate=0`。
> **游戏模式开关保留** —— 它只管那 4 条"不自由限制"（冷却/互斥/反应门控/ignore_react）。
>    `num`（真源·逐行）/ 播放中（真源·绘制层）/ `gatedPids`（启发式）。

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

### 2.8 资源分类整理 ⏳ 未处理
`scripts/organize.py` 已写未跑，需所有导出完成后进行。

### 2.9 Wiki 舰船数据 ✅
862 舰 / JSON(name,faction,ship_type,rarity) / `Output/WikiData/ship_data.json`。脚本 `scrape_wiki_fast.py`(8线程92秒)。已知：148 艘缺阵营（联动/特殊舰）。

### 2.10 真源规格表验收（behavior_spec） ✅ 全量跑完 + 停止条件2 达成（2026-11-12 用户拍板收口 ≥90%）

> **详细数据与逐条目录已归档 → [docs/archive/PROJECT_STATUS_2.10_真源规格表验收_20261115.md](docs/archive/PROJECT_STATUS_2.10_真源规格表验收_20261115.md)**

| 指标 | 数值 |
|---|---|
| 规格总数（跨模型）| **2410** 条（`docs/spec/behavior_spec_multi.json`）|
| 全库模型盘点 | 238 个可建 / 101 个环境缺口 / **0** 真构建失败 |
| 停止条件2 全量通过率 | **90.33%（2158/2389）**，覆盖率 100% |
| 全量分布 | PASS 2158 / FAIL 28 / CONFOUNDED 188 / ERROR 15 |
| 闸门②③ | 两段都过（六类覆盖全集、无 SKIP、无 ND）|

### 为什么不在本轮修（决策记录）→ 详见 [docs/archive/PROJECT_STATUS_change通道为何不在本轮修_20261108.md](docs/archive/PROJECT_STATUS_change通道为何不在本轮修_20261108.md)


### 2.11 L2D 互动机制全覆盖工程 ✅ 完成（2026-11-13）

| 指标 | 数值 |
|---|---|
| 逐字段形态扫描 | **51 字段 / 153 模型 / 4124 行**（`docs/spec/l2d_field_shapes.json`），12 个字段多形态，`at` 子结构 32 种键集 |
| 互动机制总账 | `docs/spec/l2d_interaction_ledger.md`（`render_l2d_ledger.py` 机器生成，probe 实测驱动） |
| 16 种 type | 14 号全库 0 行；15 无宿主；16 仅 2 行（G-20 低优先级）|
| **type=12 已实现**（2026-11-15 更正） | 旧记载「空占位、无需实现」**是错的**：全库 **24 行**，且 `ignore` 非空 ⇒ 并入 `_gateSets` 后确实改变了门控行为。实现于 `gallery_src/index.html`，判据 `verify_l4_extend.py` **4/4**（E2 命中 `why=in-ignore`），见 `LIVE2D_MECHANISM_SPEC.md` §十九 |
| 总账结论 | **待修 0 项 / 16 项已覆盖或无宿主**，行数与状态均由源码 probe + 数据侧分类实测，不写字面量 |
| G1 修复 | `_zoneStateFor` 补 `param_was_action` 回退（feiteliekaer_4 的 2 行）；`verify_g1_zone_state.py` **10/10** |
| G5 修复 | `at.click_cd` 冷却 + `at.target_focus` 立即写值；`verify_click_cd_target_focus.py` **17/17** |
| G5c3/G5c4 修复 | 真源 Lua 全文（`D:\AzurLaneLuaScripts\CN\view\ship\live2ddrag.lua`）定位 `:1097-1104` const_fit、`:1113-1118` delta，挂 `stateApply` 每帧 put(P_STATE)；`verify_g5c_constfit_delta.py` **13/13**（阳性/阴性/反向/消融/松手） |
| `at.reset` 裁决 | 真源 Lua 全文 `actionTrigger.reset` **零消费点** ⇒ 死配置（`no_gap`），与 type=12 空占位同类；`at.index`/`at.win` 同属下棋小游戏无宿主 |
| 语法修复 | `fireTrigger` 入口区重建；`check_html_js_syntax.py` 补**假绿灯闸门**（内联块 <5 判 FAIL） |
| 全局回归 | WF-16 六件套 23 步：**20 步 exit 0**；3 个非零证伪为环境/并发（隔离重跑 8/8 + 5/5 全绿）。本轮改 `stateApply` 后再跑一轮确认零回归 |

**已排除的假设**：`at.reset` 不是缺口——穷搜真源 Lua 无消费点，接了也无行为。
**已知问题**：`hit_verify`（WF-16 第 5 步）在 Chrome 配额紧张时会 `hitOK:0` 异常退出（非判据红）；
`verify_at_minor_keys.py` 在多 Chrome 并发下 WebSocket 会断，隔离跑可用。

**涉及文件**：`gallery_src/index.html`、`scripts/diag/{scan_l2d_field_shapes,render_l2d_ledger,verify_g1_zone_state,verify_click_cd_target_focus,verify_g5c_constfit_delta,verify_at_minor_keys,check_html_js_syntax}.py`、`docs/spec/{l2d_field_shapes,l2d_interaction_ledger}.json/md`。


### 2.12 Live2D 六层真源还原（2026-11-15）✅

| 指标 | 数值 |
|---|---|
| 真源规格 | `docs/LIVE2D_MECHANISM_SPEC.md` **§一～§三十三**（含 §33 逐项审查：19 处产品改动五段证据链）|
| L1 构图 | **264/264 模型**逐条核对**渲染高**，偏差 max=0.001、<0.01 占 100%；含 26 个 `_hx`（旧口径只测 238，属假绿覆盖率，已修 G-22）<br>⚠️ **本行原写「渲染高 / 中心 / 偏差」三条，已被推翻**：`CHILD_CODE` 实际只算 C1-1（渲染高度），**C1-2 中心坐标从未全库实测**。2026-11-15 更正，见规格书 §41；264 个模型的中心仍未测，并入 G-09 全量回归补测 |
| L2 参数写入 | **5/0 + 不重申 4/0 + 物理 4/0 + gyro 3/0**；★ 更正早期误判：D13 不是缺陷（`updateDrag` 会覆盖 flag），真实影响面 **171 行非 435**<br>★ 171 行的驱动源：**不是动作曲线**（全部候选命中 0），而是 Cubism vendor `focusController`；物理实测 58 采样零差值、阳性对照 `ParamQianFa*` 58/58 改变 |
| L3 拖动吸附 | 3/0；`updatePartsParameter` 松手吸附，S2「过中点进下一档」为决定性判据 |
| L4 交互触发 | **16 个 type 全覆盖表**（§三十）：仅 type=14（全库 0 行）与 type=16（C 类，依赖井字棋玩法）未实现<br>6/0；30px/0.5s + **单次位移**；type=12 另 4/0；开场动作 `change_in > login` 另 3/0（3 个真缺口之一）|
| L5 联动 | relation 3/0（103 已扩到 **19 行全量**）+ listener **4/0**（129 行四通道）|
| L6 遮罩/分屏 | **`blocked`** — 需游戏基准截图（`GAPS.md` G-19 含 3 张取证清单）|
| 统一回归 | `scripts/diag/run_live2d_regression.py` — **回归提速：全量 16.1 min（原 25.6）/ --fast 4.1 min（原 7.0）**

**可见问题清零**（守卪修复后 153 模型普查，规整矩形缺陷=0）；**L1 全量 264/264 构图全绿**；
quick **61/61 全绿**；full 模式含 L1 全量约 50 分钟 |
| GAPS 状态 | 27 条：25 条已闭环，仅 **G-19（等 3 张游戏截图）/ G-09（等全库放行）** 两条仍开放；另有 G-27 为样本量观察项（非缺陷）|
| 本轮新增实现 | ①`IsLimitYPos` 补两个消费点（拖拽锁 y / 判据 7/7）②`change_in > login` 开场优先级（3/0）③拖动状态持久化（补 type=6 档位与 relation 的统一落盘点）|
| 三次「误以为缺口」 | `_saveDragTargets` / `physics_overrides` / `gyro` —— 页面均已用另一种命名实现过；**下次先搜页面关键词再读真源** |
| 真实缺陷修复 | ①`__l2ClickMany` 对空 `param` 行恒返 `NO_AM`（`dewenjun_2` 等 3 行）②L1 判据 `open_page` 在 try 外导致整轮挂死 |
| 判据工程 | 三轮架构才稳定：「单模型单进程 + 超时杀进程」；线程超时**不管用**（只让调用方返回，资源不释放）|

**已排除的假设（勿重跑）**：D13 每帧重申（`updateDrag:711` 无条件置 true，本就该重申）· L6 遮罩没生效
（`isUsingMasking:true`/有纹理/`bufSize:2048`）· `__l2DpRows` 恒 0（`dpIndexOf` 懒执行）· type=12 空占位（24 行且 ignore 非空）

**已知问题**：L6 唯一未验证项 = 游戏里 `ArtMesh26` 在 -30 档是否也裁在画布中心（需 3 张游戏截图）。
## 2.13 互动/渲染异常离线扫描（2026-11-18）✅ 工具落地
| 指标 | 数值 |
|---|---|
| `l2d_interaction_scan.py` / `scan_render_anomaly.py` 真缺陷 | **17 行 / 11 模型** · **15 行**（各含动作组缺失） |
| A2「参数名写不进 moc3」207 行 | **非缺陷**：`GetCubismParameter` 用 `StringComparison.Ordinal`，游戏侧同样失效 |
| 接入回归 | BASELINE=17 / 15；阳性出 0、基线压低出 14 ✅ |

**2026-11-18 下午（用户纠正后重做）**：`ougen_8` 分屏线 = **已恢复并验证能拖**（5/5 判据全过，含阴性/横向对照）。错因三条：把"配置被注释"当"做不到"、拿遮罩源 633 当定位基准、在 `idle`（线在画布外）下测。详 `DIAG_ougen_8_split_20261118.md` §七。
· `feiteliekaer_4` 灰块 = 机制已查清、根因待游戏对照。载体 `856`/`857`（同一网格正反两面，`constFlags=4`=`csmIsDoubleSided`），驱动 `Param68`(0..30)→`opacity=Param68/30`，父部件 `Part41`。`Param68=0` 时该区露出清晰角色特写 ⇒ 856/857 是覆盖其上的**半透明雾层**，`idle16` 把浓度推到 20~30。已排除：贴图顺序(264/264)、双面重复(±2%)、绘制顺序、**motion Segments 格式(全库 0 条不合法)**。待验证：游戏里同一待机有没有这层雾。详 `DIAG_feiteliekaer_4_ghost_20261118.md` §七/§九。
· **措辞更正**：「游戏源表笔误」不成立。只能确认源表写 `Paran`、moc3 是 `Param`，原因未知，拿不到游戏侧证据前不改数据。

---

## 2.14 全库冗余清理（2026-12-04）✅

| 指标 | 清理前 | 清理后 | 释放 |
|---|---|---|---|
| `.diag` 总体积 | 17.63 GB / 57,291 文件 | **7.70 GB / 57,002 文件** | **9.93 GB** |
| `.diag/cubism_unity` | 10.03 GB | 0.004 GB（13 文件） | 9.99 GB |
| `scripts/diag` 脚本数 | 1,600 | **978** | -622 |
| `.diag` 顶层散落代码 | 1（`skill_add.py`） | **0** | — |

### A 级：确定可删（9.88 GB，零风险）

| 项 | 大小 | 判据 |
|---|---|---|
| `UnitySetup64-2022.3.39f1-CORRUPT.exe` | 3.29 GB | 三份**抽样哈希完全相同**（头/中/尾各 16 MB：`95588C23…\|1A04BF1E…\|C9A5EA99…`），仅文件名不同 |
| `UnitySetup64-2022.3.39f1-fresh.exe` | 3.29 GB | 同上 |
| `UnitySetup64-2022.3.39f1.exe` | 3.29 GB | 同上 |
| `…-fresh.exe.tmp` | 48 MB | 断点续传残渣 |
| `UnityHubSetup-x64.exe` + `UnityHubSetup.exe` | 184 MB | Hub 已装 |
| `CubismUnityComponents-5-r.4.zip` | 14 MB | 已解压到 `.diag/unity_l2d/Library/PackageCache` |
| `*.log` ×297 | 55.3 MB | batchmode 编译日志，文档/脚本引用 **0/297** |

**删除前置验证（必须留档）**：`D:\Unity 2022.3.39f1\Editor\Unity.exe -version` → `2022.3.39f1`（0.4 s）；
许可证 `%LOCALAPPDATA%\Unity\licenses\UnityEntitlementLicense.xml`（5.7 KB, 2026-11-20）。
**297 个 log 未直接删**：先打包 `unity_compile_logs_20261204.zip`（3.6 MB），
`ZipFile.OpenRead` 回读条目数 **297/297** 后才删。

### B 级：`scripts/diag` 零引用脚本归档（622 个 / 2.91 MB）

⚠️ **判据复核推翻首轮结论 —— 这是本轮最重要的教训**：

| 口径 | 零引用数 | 问题 |
|---|---|---|
| 初版索引（读入 2317 文本 / 50.2 MB，按 basename 全库子串计数，自身算 1 次） | 753 | **假阴性 131 个** |
| 修正后（全库 2207 个源文本，排除自身后精确计数） | **622** | 采用此值 |

**假阴性来源**：`wf16_regression.py` 等编排器用**字符串列表**引用被测脚本
（`('20 type=1 按住累积 time', ['verify_type1_hold_time.py'], False)`），
不是 `import` ⇒ 「零 import」不等于「零调用」。抽样 3 个被抓回：
`verify_type1_hold_time` / `verify_reset_index_action` / `verify_type3_no_batch_play`。

**处置链（每一步都有回读判据）**：
1. 索引存 `.diag/diag_ref_strict.json`
2. 打包 `.diag/cleanup/diag_zero_ref_scripts_20261204.zip` + `.manifest.json`
3. **回读校验 622/622 md5 + 长度全部一致**（不复核就删是禁区）
4. `git rm` 分批 100 个执行 → 622/622 成功，磁盘剩余 0
5. 校验脚本自身不删：剩余 978 个含全部闸门与核心工具（`chrome_tree` 1283 refs、`probe_guard` 1123、`cdp_helper` 562）

### C 级：闸门基线漂移（**本轮未引入，但必须记录**）

用 `git stash` 做**基线对照**，证明三道闸门的红不是清理造成的：

| 闸门 | 基线态 | 清理后 | 结论 |
|---|---|---|---|
| `check_paths` | **FAIL 985 个**违规 | **FAIL 418 个** | 清理让违规**减少 567**；红是既有漂移 |
| `check_doc_numbering` | FAIL exit=2（§6 扫不到条目） | FAIL exit=2 | 同一原因，与本轮无关 |
| `check_merge_numbering` | — | FAIL（不在合并态，需显式 `--theirs`） | **用法问题**，非缺陷 |
| `check_lint_baseline` | PASS | **PASS** | ✅ |
| `check_diag_hygiene` | FAIL（1 个散落） | **PASS** | ✅ 本轮修好 |

### 已排除的假设

- 「`check_paths` 的 418 个报错是本轮删脚本引起」→ **否**。stash 对照实测基线 985 个，
  且报错文件 `verify_write_census`/`verify_xiaqi`/`who_writes` 均**不在** 622 删除名单内、均在 HEAD 中。
- 「753 个零引用」→ **否**，见上表，实际 622。

### 三条本轮更正（**上一版 §2.14 写错，以此为准**）

| 上一版写 | 实际 | 错因 |
|---|---|---|
| `.gitignore` 未忽略 `__pycache__` | **已忽略**（`.gitignore:65` `__pycache__/` + `*.py[cod]`，`git ls-files` 0 条） | 判据用了 `Select-String -SimpleMatch 'pycache\|pyc'`，把 `\|` 当字面量 ⇒ 假阴性 |
| `story_review.md` 0 引用 | **2 处引用**（本文件 L25/L439） | 只查了 `AGENTS/README` 部分范围 |
| `.diag/ref_siren/siren_main.zip` 404 MB | **10.4 MB**（404 MB 是整个 `ref_siren/` 目录） | 把目录体积当成了单文件体积 |

**涉及文件**：`.diag/cleanup/{orphans_20261204_5.zip, diag_zero_ref_scripts_20261204.zip(+manifest)}`、
`.diag/cubism_unity/unity_compile_logs_20261204.zip`、`.diag/diag_ref_strict.json`、`PROJECT_STATUS.md`。

---

## 2.17 曲线 Target 排序全库根治（2026-12-05）✅

**问题**：Cubism 内核三个求值循环共用游标且以「type 匹配」为继续条件
（[官方源码](https://github.com/Live2D/CubismWebFramework/blob/develop/src/motion/cubismmotion.ts) L450-480）
⇒ 曲线数组里 Target 混排时，类型切换点之后的同型曲线**全部失去求值**。

| 指标 | 修前 | 修后 |
|---|---|---|
| 未排序文件 | 1808 / 8270 (21.9%) | **0** |
| 丢弃曲线 | 261933 (54.5%) | **0** |
| 其中 Parameter | 231126 | 0 |

**修法**：xtract_motions.py 的 _sort_curves_by_target() 早已存在（提交 4933d4b），
本次是**用现有脚本全库重跑**（旧文件是加排序代码之前生成的）。

**配套重建**：uild_clip_state_carry / uild_motion_curve_sets /
uild_curve_nature / uild_motion_chain_map / xtract_anim_state 五个产物。

**同轮修掉**：uild_curve_nature.py 自测锚点过期（ButtHeart1 已进
CONST_SKIP_PARAMS，改用 ButtHeart2/BoobHeart 现存样本）。

**运行时抽验**（shuixinghao_2，修前损失最严重）：
idle16 38 个参数变化 / touch_idle16 40 个 / idle15 300 个。

**体检结果**：error 0，7 项全绿。

**B 项 3 个动作缺失已查明**（§644/§645）：配置引用的 2948 个动作里 3 个磁盘缺失，
**去真源核验后全部归 info**，报告 error 0 / warn 0 / info 124：

| 模型 | 动作 | 真源核验结果 |
|---|---|---|
| feiteliedadi_3 | touch_idle12 | AnimatorController 该 state 的 **BlendTree=0**，游戏侧同样是空壳 |
| tianlangxing_5 | touch_drag10 | 同上，BlendTree=0 |
| shuixinghao_2 | touch_idle21 | 参数 `Paramtouch_idle21` 不在其 moc3 ⇒ 配置冗余 |

判据由间接推断改为**读 bundle 的 AnimatorController**：
`m_BlendTreeConstantArray>0 且 NodeArray>0` 才是真有动作（正常动作是 1/1，这三个是 0/0）。

**同轮补漏**（§646）：全库重跑曲线排序时我直接跑 `extract_motions.py --all`，
绕过了上层管线，漏掉后处理 `apply_motion_fades.py` ⇒ 1149/1149 个文件
FadeIn/FadeOut 被清零（动作全硬切）。已补跑恢复 7615 个：
`0.5`×6358 / `0.25`×1362 / `0.0`×550（后者真源本就是 0.0，属 home/login 硬切）。

已加两道防线：① `extract_motions.py` 顶部警告「单跑会丢转场时长」；
② 体检新增 **H 项「转场时长」**（逐文件与 `anim_state.fades` 对账，一致率 <90% 报 error）。

详见 [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) §643。

## 2.16 全库 Live2D 体检脚本 + 三项批量修复（2026-12-04）✅

**工具**：scripts/diag/l2d_health_check.py（7 道检查 / 264 模型 / 离线约 2 分钟）

| 检查项 | 判据 | 结果 |
|---|---|---|
| A 配置行对齐 | 皮肤表 ship_l2d_id ↔ map 行 id | ✅ |
| B 动作可达性 | 磁盘 motion3 − (区action ∪ idle组 ∪ chain) | warn=3（游戏侧未下发） |
| C 参数量程 | moc3 参数都有 {min,max,default} 且自洽 | ✅ |
| D 曲线 Target 排序 | Model→Parameter→PartOpacity | ✅（A/B 实验证明无害） |
| E 拖拽参数污染 | kind=='drag' 不得进 carry | ✅ |
| F 分屏线标定 | 分屏线参数在 moc3 量程表里 | ✅ |
| G 门控自洽 | gated 参数在 moc3 且非每帧量 | ✅ |

**结果**：error **143 → 0**，warn 3，info 288

**三项批量修复**：
1. **drag 参数污染 carry**（17 模型 / 30 参数）——uild_clip_state_carry.py 新增
   drag_params_of()，carry 不再收 kind=='drag'。零回退验证：3 样本 carry 精确减
   1/6/0，state 变动 0，全库去掉 30 项、新增 0 项。
2. **120 个「无交互配置」模型**——查证为真源 ship_l2d_id 全空（HitAreas 恒为 3），
   不是缺陷，判 info。
3. **1808 个曲线未排序**——A/B 实验（乱序 307 变化 vs 排序 305 变化）证明内核不依赖
   排序，原「遇切换即停」假设被否证，判 info。

**同时修掉 4 处判据错误**（详见 [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) §642）：
A 误用 skin_id 分组 / _hx 未回退母版 / F 误要求曲线变化 / B 误判 error。

**运行方式**：
`
py -3 scripts/diag/l2d_health_check.py                    # 全库
py -3 scripts/diag/l2d_health_check.py --model ougen_8    # 单模型
py -3 scripts/diag/l2d_health_check.py --fail-on warn     # CI 闸门
`

## 2.15 全库冗余清理 第二批（2026-12-04）✅

| 指标 | 第一批后 | 第二批后 | 本轮释放 |
|---|---|---|---|
| `.diag` 总体积 | 7.70 GB | **4.90 GB** | **2.80 GB** |
| `docs/` 顶层文档 | 72 篇 | **57 篇** | −15（外迁归档） |
| D 盘可用 | 79.40 GB | **82.50 GB** | +3.10 GB |

### 1. 13 个死 Chrome/Edge profile（2.79 GB）

判据：按 profile 最后写入时间排序，`edge_cdp` 活跃（12:21 仍有写入），其余 13 个
**全部静止 73~376 小时**（最久 `chrome_am_9830` 376.6 h）。

| profile | 体积 | 静止 |
|---|---|---|
| chrome_am_9830 | 827 MB | 376.6 h |
| chrome_saac_9766 | 560 MB | 92.5 h |
| chrome_seq_9810 | 238 MB | 356.2 h |
| chrome_gfz_r0_9626 | 214 MB | 92.7 h |
| chrome_gfz_r0_9627 | 199 MB | 92.7 h |
| chrome_diffmanual_9721 | 173 MB | 73.1 h |
| 其余 7 个 | 合计 578 MB | 86.5~356.3 h |

**删除前核查**：先过滤非缓存类文件（排除 `Cache/Code Cache/IndexedDB/Extension/GPUCache/…`），
命中的 20 个全是 Edge 内置组件数据（`Autofill/v1FieldTypes.json`、`EntityExtraction/domains_config.json`、
`CertificateRevocation/manifest.json` 等），**无一为项目产物**。

⚠️ **未删 `edge_cdp`**：它仍被 12 个孤儿进程占用（父进程 8356 已死、PID 26316 存活、9222 端口有 5 个页面）。
孤儿但仍在服务，不属于可清理的「死 profile」。

### 2. `Output/gv_HEAD` + `gv_c47cf59`（269 MB）

**这是本轮最需要留档的一次判断**。表面看是「24/25 逐字节相同的历史快照」，实际发现：

- `ship_l2d_tips.json`（239 KB，62 模型 / 2148 drawable）**只存在于这两个快照里**，
  `Output/gallery_v2/` 中没有，且全库搜不到生成脚本
- 追查发现 `scripts/build_ship_l2d_tips.py` 已在 **`8099ea8`（11:55 并行会话"移除提示光球"）**中被删除
- 该脚本从 `f6a604c` 取出后**实跑重建**：

```
py -3 .diag/rebuild_test/build_ship_l2d_tips.py
  -> 落盘 ship_l2d_tips.json (239.0 KB, 62 个模型)
  -> 与快照 MD5 逐字节相同 = True
```

**处置**：① 重建脚本恢复到 `scripts/build_ship_l2d_tips.py`，并把写死的两条绝对路径
（`LUA`/`ROOT`）改接 `scripts.paths`——为此在 `paths.py` 新增 `LUA` 入口
（`AL_LUA_ROOT` 可覆盖，默认 `D:\AzurLaneLuaScripts\CN`）；
② 重建产物写回 `Output/gallery_v2/ship_l2d_tips.json`；③ 两个快照删除。

**改造后实跑复验（必须做，不能只看改得漂亮）**：

```
py -3 scripts/build_ship_l2d_tips.py
  -> 落盘 Output/gallery_v2/ship_l2d_tips.json (239.0 KB, 62 个模型), exit=0
  -> 改造前后产物 MD5 相同 = True
```

配合闸门判据：`check_paths` 违规数 418 → 419（改造前，新脚本带写死路径）→ **恢复 418**（接 paths 后）。
⇒ 说明 `paths.py` 接线生效，且脚本行为未变。

⇒ **判据教训**：「快照里有、正式目录没有」不等于快照不可删，必须验证**生成链路是否完整可跑**。
只看「文件唯一」会误判，只看「脚本存在」也不够（脚本已随并行会话被删）——**必须真跑一次比对 MD5**。

### 3. `docs/` 15 篇取证文档外迁归档（~110 KB）

9 篇 `DIAG_ougen8_*` + 6 篇 `DIAG_split_*`，全部 0 引用。**但它们不是冗余**：

- 是同一条调查线的**迭代记录**，结论逐次推翻（`Param373` 正确 → 尝试 MoveCamera → 回退 → 再确认）
- 每篇末尾都挂着「本轮用了哪些探针脚本」，是取证链的一部分
- 无法确定性重建（依赖当时的截图与运行时观测）

⇒ 按 AGENTS.md「归档 = 逐字外迁，不是删除」：`git mv` 到 `docs/archive/`，
**逐份 MD5 前后比对，15/15 一致，不一致 0**。

### 4. 明确不删的两项

| 项 | 判断 |
|---|---|
| `story_review.md`（800 行 / 158 条） | **活跃人工复核清单**：已勾选 31 条、未勾选 127 条。状态本身不可重建 ⇒ 保留原位 |
| `gallery_src/__pycache__/` | 已被 `.gitignore:65` 忽略、git 跟踪 0 条 ⇒ 无需处理（上一版报道有误） |

### 已排除的假设

- 「`ship_l2d_tips.json` 只在快照里 ⇒ 不可删」→ **否**。重建脚本从 `f6a604c` 恢复后实跑，
  产物与快照 MD5 相同 ⇒ 确定性可重建。
- 「`build_ship_l2d_tips.py` 是本次清理删掉的」→ **否**。它在 zip 归档名单内 0 命中，
  删除提交是 `8099ea8`（并行会话），与本轮 622 个无关。
- 「15 篇 DIAG 文档同题 ⇒ 可合并或删除」→ **否**。结论有实质迭代，属取证链，只能归档。

### 5. ⚠️ 附带发现：`check_lint_baseline` 长期是**假绿**（已修）

清理过程中该闸门突然从 `[PASS]` 变成 `[SKIP] 起不来 pyflakes：[WinError 206] 文件名或扩展名太长`。
追根因：

```
run_pyflakes() 把全库 1420 个 .py 的绝对路径一次性塞进 subprocess 命令行
  -> 命令行 ≈ 101,141 字符，Windows 上限 32767
  -> OSError(WinError 206) -> except OSError 走 [SKIP] 分支 -> return None
  -> main() 里 None 不判红 -> **退出码 0**
```

⇒ **这个闸门在过去一段时间里根本没在检查**（SKIP 被当成 PASS）。
WF-61 / §179 记的「160 条存量已冻结、真缺陷 0」是**假绿下的结论**。

**修法**：按 24000 字符预算分批调用 pyflakes，任一批失败即整体判红，
不再把环境错误当成"跳过"。修好后**立刻暴露 7 条真缺陷**：

| 文件 | 缺陷 | 性质 |
|---|---|---|
| `diag/diag_append_s131_as_205.py` | `sys` 在 `import sys` 之前使用（L13） | **真实运行时崩溃** |
| `diag/diag_migrate_missing_commits.py` | 同上（L23） | **真实运行时崩溃** |
| `diag/diag_verify_migration.py` | 同上（L16） | **真实运行时崩溃** |
| `diag/audit_l1_formula.py` | `json` 未 import，靠 `__import__("json")` 掩盖 | 半真（能跑但写法掩盖问题） |
| `diag/judge_l2d_mechanisms.py` | `CreateL2dDragBound` 字典键重复 2 次 | 数据缺陷（后值覆盖前值） |
| `build_motion_chain_map.py` | `_SKIN2MODEL_CACHE` 未定义（`globals()` 懒写） | 误报，但写法该改 |

**全部已修**：前 3 个把 `import sys` 提到 `sys.path.insert` 之前；`audit_l1_formula` 删掉
`if False else` 的掩盖写法；`judge_l2d_mechanisms` 删掉重复键；`build_motion_chain_map`
改用 `_UNSET = object()` 哨兵（顺带修掉「已缓存空 dict 被当成未缓存」的隐患）。

**基线刷新**：真缺陷清零后执行 `--update`，把真实存量 **563 条**冻进 `lint_baseline.json`
（旧基线 160 条已过期）。563 条分类全为无害风格项：f-string 无占位符 230 / import 未使用 124 /
变量未使用 102 / **真缺陷类 0**。

复验：`[PASS] 真缺陷 0 条；pyflakes 存量 563 条（基线 563 条），基线之外新增 0 条`。

### 6. 附带恢复：`scripts/build_ship_l2d_tips.py`

见上 §2（`gv_*` 处置）。同时把它写死的 `LUA`/`ROOT` 改接 `scripts.paths`，
为此在 `paths.py` 新增 `LUA` 入口（`AL_LUA_ROOT` 可覆盖）。
`check_paths` 违规数 418 → 419（新脚本带写死路径）→ **恢复 418**（接 paths 后），
两个方向都测过，证明接线生效且行为未变。

---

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

> 2026-11-13 新增。要点：
> · **36 GB 的 `files/` + `Output/` 不在 git**（gitignore，`files/` 28.13 GB + `Output/` 7.80 GB，2026-12-01 实测），换目录要么整盘拷、要么按管线重建
> · 唯一「丢了不可复原」的是 **`inputs/azdata/*.json`**（台账 `MANIFEST.json`，游戏版本 9.7.429）⇒ 先单独备份
> · 换目录后必跑四件：`check_env.py` / `deploy_gallery.py --check`（跨盘拷贝**必然断硬链**）/ `install_git_hooks.py --check` / 设 `AL_*` 环境变量
> · ⚠️ `check_paths.py` 报 **720 个文件写死绝对路径**（含本轮新增 5 个）⇒ 换目录后这些脚本会因路径不存在报错，
>   需专门排一轮改用 `scripts.paths`（批量改造，不宜在换目录当口做）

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
要点：**画廊视觉（Q 轮）的待用户拍板项与待办在 §6 顶部 ★ 块，接手先读它**。静态立绘 / Spine 已由 v2 全量收官，Live2D 动作层已于 2026-09-21 按权威映射重建完毕，**2026-09-23 网页交互层三个根因（命中包含判定 / idle 循环 / V-P 坐标系）已修并回归**。接手前先读 §9 理解「游戏数据自洽、不要猜坐标/不要按位置猜参数名」这一核心结论。**验动效一律看内容**（曲线条数、Id 是否命中参数表、值是否随时间变化），不要只看 `currentGroup`/组名标签——空壳也能"启动"，这个坑已踩过一次（`docs/TROUBLESHOOTING.md` §17、`docs/WORKFLOWS.md` WF-7）。**验交互一律用独立锚点**——合成点击若与被测映射同源会自洽闭环、全绿也说明不了对齐（§20、WF-16）。历史 v1 调试见 `docs/archive/`，一般无需再读。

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
