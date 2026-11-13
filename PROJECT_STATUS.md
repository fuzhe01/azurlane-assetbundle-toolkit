# 碧蓝航线 AssetBundles 解包项目 — 进度总结

**生成时间**：2026-11-14（本会话：T17 + 四条判据 + 点空白 main_* + 分屏线 + IL2CPP基建 + 全量体检）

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
- 源路径 `D:\Azur Lane Assets\files\AssetBundles`，**196 类目 / 71,393 文件 / 21.89 GB**（2026-10-06 按类目清理：删 dorm3d/island/char/ui 共 **21,286 个源包 / 7.53 GB**，删除与登记同时落 `ledger/pruned.json` ⇒ `mumu_sync` 不再把它们报成"新增"；清理前 240 类 / 92,679 文件 / 29.42 GB。判据与过程 **§111 / WF-28**）；产物侧 `Output/` 48.5 GB，全仓约 **70 GB**（口径统一 = `scripts/diag/check_disk_footprint.py`，GiB）。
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
**71,393 文件 / 21.89 GB / 111 类**；输出 `asset_manifest.json`(20MB)。脚本 `scripts/scan_assets.py`。
> ✅ 2026-10-06 重建：上一份停在 06-19 的 86,849 / 26.62 GB（三个月没跑，且那批数里含已按类目删除的 dorm3d/island/char/ui）。新数与 `scripts/diag/check_disk_footprint.py` 独立量出的 71,393 **逐位吻合**（两套工具同一结论才算数）。⚠️ 顺带否掉我上一轮的一句话：这份 manifest **没有**"只扫一层"的缺陷（它的 `path` 用反斜杠，最深 9 层，20,407 条是嵌套包）——那条误判来自我用 `/` 数层级，属判据自身写错，见 §112。

### 2.2 立绘导出 ✅
43,520 导出 / 0 失败。脚本 `scripts/export_assets.py`（UnityPy）。（v1 合成产物已被 v2 取代，见 §9.2。）

### 2.3 背景导出 ✅
1,897 张（bg 1,302 + helpbg 364 + commonbg 111 + loadingbg 50 + loadingbg_hx 13 + newshipbg 14 + worldhelpbg 29 + lotterybg 12 + backyardbg 2）。输出 `Output/Raw/{bg,commonbg,loadingbg,helpbg,...}/`。
> 2026-09-16 随源包更新全量重导 1897/1897；修复 `export_assets.py` 漏设 `FALLBACK_UNITY_VERSION` 导致较新包加载失败的问题。⚠️ **`Output/Raw/`（2.02 GB，1,964 png）不是 `files/` 的副本，是 09-16 那轮的冻结导出层**：当前 5 档管线不写不读它、前端索引引用 0 处、唯一读者 `organize.py` 至今未跑（§2.8），可由源包确定性重导。取证 **§111**。

### 2.4 音频导出 ⚠️ **BGM 文件当前缺失**（2026-11-13 盘点发现；CV2 正常）

> 🔴 **2026-11-13 清理时发现**：`Output/Audio/BGM_flac/` **目录不存在**（全盘搜 `bgm-bsm-1.flac` 也为 0 命中），
> 但 `gallery_v2/bgm.json`（561 条索引）仍在引用 `../Audio/BGM_flac/*.flac`
> ⇒ **BGM 播放目前是断的**（索引有、文件无）。
> **不是本轮清理造成的**——本轮只删了 `.diag/chrome_*`、`.diag` 备份、`gallery_src/index.html.bak-s471`、
> `Output/gallery_v2/{_ship_l2d_map.old,hitarea_class.preS978}.json`，未触碰 `Output/Audio`。
> **恢复方式**：BGM 是**可从源包确定性重建**的产物（非承重数据）：
> `export_cue_audio.py`（导 wav）→ `transcode_bgm.py`（转 flac）→ `build_bgm_index.py`（建索引）。
> ⚠️ `build_bgm_index.py` 依赖 `.diag/sharecfg_re/lua_json/`（官方中文曲名/专辑名），该目录**仍在**、未删。

`Output/Audio/CV2/` = 20,760 文件 / 1.25 GB **（现存，正常）**。历史记录：BGM 曾为 **561 首 `.flac` / 7.10 GB / 19.84 小时**；其 561 个 wav（12.20 GB）在 `--verify-only` 561/561 全绿后已删。脚本 `export_cue_audio.py` / `transcode_bgm.py` / `build_bgm_index.py`（见 §126 / WF-39）。
✅ **音乐库索引与元数据完好**：`gallery_v2/bgm.json` 561 首；归属 377 首有出处、413 有用途、40 首官方中文名（10 张专辑）、17 首连舰名。⚠️ 换格式必须重跑播放验收（`.flac` 默认 MIME 是 `audio/x-flac`）；无损靠 `--verify-only` 的 md5+整条解码证明，不能靠格式名字。取证 **§112 / §113 / §126**。

### 2.5 Live2D 模型还原 ✅（详细历史见 [docs/archive/PROJECT_STATUS_2.5_Live2D还原_20261108.md](docs/archive/PROJECT_STATUS_2.5_Live2D还原_20261108.md)）

### 2.6 Spine 动态立绘 ✅（v2 提取 + 全屏 CG 导出 + viewer 修复，2026-09-19）
> ✅ **2026-09-29 分层改认权威清单**：每个 `Output/Spine_v2/<目录>/parts.json` 由 prefab 的
> `SkeletonGraphic` 节点落盘（层名 + `localScale` + `startingAnimation` + `initialSkinName` + 位移），
> 索引与 viewer 与 `cg_export.html` **都只读它**，缺文件非零退出不回落 glob。
> 修掉 30 个目录多画 / 15 对本体与和谐版逐像素相同的 CG。做法 **WF-14 追加**、踩坑 **§64**。
`scripts/extract_spine_v2.py` 双结构兼容提取到 `Output/Spine_v2/`，232 主包。gallery 内 `spine-all.js`(3.8) 分层实时播放。**2026-09-19 三修复**：①相机视口（`SceneRenderer.resize()` 不更新 viewport → 比例怪）②`my` 变量遮蔽 TDZ（假「N 层失败」+ 取消失效）③过滤 0 秒空占位动画、默认播 `normal`、缺动画层回落 normal；另支持 JSON 骨架（beierfasite_g）。**全屏 CG 导出**：`cg_export.html` 渲染 setup pose 批量落盘 `Output/CG_v2/` **231/231 成功**（含二次像素包围盒构图修正）。
> ✅ **2026-09-26 Spine 三修**（补 `setSkin`｜CG 按 `animFrame` 全量重导｜弹窗取景 `boundsOf` 不再把"挂了附件"当成"会画出来"）结论与判据在 **§42 / §45 / §46** 与 WF-14 追加，流水外迁 A15 段。两条承重事实：**设 skin 前后画面大小不变、只是腿回来了**；**光加 `setSkin` 对 CG 导出无效**（CG 渲 setup pose，腿是动画第 0 帧的 AttachmentTimeline 挂上去的）。
> ▸ **取景遗留问题**处理史已外迁：`docs/archive/PROJECT_STATUS_framing-legacy_2026-10-29.md`（原第 110 行）。

### 2.7 UI/图标导出 ⏳ 未处理
`ui/` 4,059 文件 + 各 icon 目录数万，可复用 `export_assets.py`。优先级最低。
> ⚠️ **前置条件已变（2026-10-06）**：`ui/` 的 4,278 个源包按用户裁定删除，**只留 `ui/commonui_atlas`**（它是 `a2_2` / `2b_2` 两个已还原皮肤的 atlas 页依赖，删了重提取会缺页）⇒ 这条待办现在**必须先 `mumu_sync` 重拉 `ui` 类目**才能开工（`pruned.json` 已登记，diff 会把它们列成"归档"而不是"新增"，重拉要显式点名）。

### 2.8 资源分类整理 ⏳ 未处理
`scripts/organize.py` 已写未跑，需所有导出完成后进行。

### 2.9 Wiki 舰船数据 ✅
862 舰 / JSON(name,faction,ship_type,rarity) / `Output/WikiData/ship_data.json`。脚本 `scrape_wiki_fast.py`(8线程92秒)。已知：148 艘缺阵营（联动/特殊舰）。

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


### 为什么不在本轮修（决策记录）→ 详见 [docs/archive/PROJECT_STATUS_change通道为何不在本轮修_20261108.md](docs/archive/PROJECT_STATUS_change通道为何不在本轮修_20261108.md)


### 2.11 L2D 互动机制全覆盖工程 ✅ 完成（2026-11-13）

| 指标 | 数值 |
|---|---|
| 逐字段形态扫描 | **51 字段 / 153 模型 / 4124 行**（`docs/spec/l2d_field_shapes.json`），12 个字段多形态，`at` 子结构 32 种键集 |
| 互动机制总账 | `docs/spec/l2d_interaction_ledger.md`（`render_l2d_ledger.py` 机器生成，probe 实测驱动） |
| 16 种 type | 14 号全库 0 行；15/16（下棋小游戏）+ type=12 空占位 **无宿主、无需实现** |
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


## 3. 已加工资产清单

| 类别 | 文件数 | 大小 | 说明 |
|---|---|---|---|
| Paintings_v2 | 4,452 | 16.07 GB | v2 静态立绘（当前正式产物） |
| Spine_v2 | 235 目录 | 3.64 GB | v2 Spine 提取 |
| Live2D | 262 | 5.31 GB | Live2D 模型 |
| Audio | 20,914 | **1.27 GB** | ⚠️ 仅 CV2 20,914；**BGM_flac 561 首已缺失**（见 §2.4，可从源包重建） |
| CG_v2 | 235 | 0.89 GB | 已进画廊索引（`skin.cg`） |
| gallery_v2 | 4,705 | ~0.19 GB | 本地浏览平台 |
| files/AssetBundles | 56,520 | 27.67 GB | 源数据（只读） |

（v1 旧产物与历次调试目录已清理；**2026-09-20 磁盘清理 126 项/7.3GB 与硬链接去重 531 文件/~358MB 的完整流水**（含"重复资产被画廊按文件名引用故不能删"的判据）见归档 A3 段与 `windows-hardlink-dedup-verify` 技能。）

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
- `docs/TODO_live2d_2026-11-03.md` ★**Live2D 待办 T1–T14**（用户要求先只记录不执行）
- `docs/DEV_LOG.md` 操作手册 · `docs/WORKFLOWS.md` 可复用工作流 · `docs/TROUBLESHOOTING.md` 踩坑 · `docs/ERRORS.log` 错误流水
- `docs/tools/` ALPA、AssetStudio 使用说明
- **项目技能库 `.agents/skills/`**（16 个，入库；具体以目录为准）：`live2d-web-runtime-integration`、`live2d-motion-extraction-audit`、`unity-assetbundle-painting-restore`、`spine-web-runtime-integration`、`headless-chrome-cdp-batch-export`、`safe-pipeline-fix-targeted-rerun`、`windows-hardlink-dedup-verify`、`windows-local-server-launcher`、`windows-long-running-batch-detach`、`cn-blocked-resource-mirror-fetch`、`project-doc-governance`、`shared-worktree-takeover-commit`、`enforce-project-rule-as-git-hook`、`decision-brief`、`binary-container-vs-crypto`、`llm-relay-channel-alias-triage`(★2026-10-31 新建：中转层通道排障 + 别名链单点)——做同类任务前先查这里，别从零摸索
- `docs/archive/` 历史归档（含 `PROJECT_STATUS_历史归档.md`、旧目录审计报告、旧 Spine 交接）

**数据**：`asset_manifest.json`、`Output/dependency_manifest.json`(86,398 条官方依赖表)、`Output/WikiData/ship_data.json`、`Output/gallery_v2/index.json`。

---

## 6. 接下来的任务


### 🔴 2026-11-03 五条 Live2D 待办（**2026-11-06 更新：T1/T2 已解决**；详见 `docs/TODO_live2d_2026-11-03.md`）
**✅ T1 已解决（2026-11-06，§316）**：真因**不是** motion3 数据层的定值曲线（§308 当时的定性错了），而是**主裁决点落错** —— `stateApply` 写在 `beforeModelUpdate`，值不进快照、帧末被 `loadParameters` 覆回。挪到 `afterMotionUpdate`（§311）后，`touch_drag3` 播放中 `Stock1/Stock2` 均保住 1，判据 `verify_t1_silk2.py` **10/10**。｜**✅ T2 已解决（§311/§320）**：`ShoseOff` 一个参数就控制两只鞋（不需要联动 `Param352`，旧结论已推翻，见 §306/§316）；§320 又修掉 `_wdvSkipIdx.add` 导致的「快照永久冻住、读回值 stale」（连点往返 7/7 → **0/8**）。｜🔴 仍待办：T3 播非 `idle8/9` 待机时被「臀部特写件」遮挡（疑似 §191 副作用）｜T4 系统性映射审计（`_partIds[0]='Part406'` ≠ `Part0`，部件名已连错两轮）｜T5 `ougen_8` 部分动作手掌消失（`mail` 最明显，**先读 `.diag/find_hand_*.py` 交叉核对**）。⚠️ 执行前必读该文件末段「已确认的坑」6 条。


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
> · **38 GB 的 `files/` + `Output/` 不在 git**（gitignore），换目录要么整盘拷、要么按管线重建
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
