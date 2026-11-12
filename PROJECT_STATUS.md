# 碧蓝航线 AssetBundles 解包项目 — 进度总结

**生成时间**：2026-11-12（本会话：S1075-S1091 —— 停止条件② 全量跑通 90.33% + 表情面板 + 好感度池接入）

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
> **D3/D4/D5 五条补判据的真实状态（2026-11-11 更正）**：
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

### 2.4 音频导出 ✅（2026-10-19 重建 BGM）
`Output/Audio/BGM_flac/` = **561 首 `.flac` / 7.10 GB / 19.84 小时**；`Output/Audio/CV2/` = 20,760 文件 / 1.25 GB。BGM 的 561 个 wav（12.20 GB）在 `--verify-only` 561/561 全绿后已删。脚本 `export_cue_audio.py` / `transcode_bgm.py` / `build_bgm_index.py`（本轮把前两个的硬编码 KLLM 路径与 ffprobe 拼接修正，见 §126 / WF-39）。
✅ **音乐库可用**：`gallery_v2/bgm.json` 561 首；`bgm_page_probe.py` 全 PASS（播放在走、Range 拖动、筛选/搜索、两套主题截图）。归属：377 首有出处、413 有用途、40 首官方中文名（10 张专辑）、17 首连舰名。⚠️ 换格式必须重跑播放验收（`.flac` 默认 MIME 是 `audio/x-flac`）；无损靠 `--verify-only` 的 md5+整条解码证明，不能靠格式名字。取证 **§112 / §113 / §126**。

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

### 2.10 真源规格表验收（behavior_spec） ✅ 全量跑完（2026-11-12 更新）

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

#### 2.10.5 `listener_data.change` 通道：四层缺陷已全修，相对语义 ✅（S810-S833）

**① 四层缺陷与修复（每层都由拦截 `put` 实测判定，详见 TROUBLESHOOTING §S810-S815 / §S830-S833）**

| 层 | 缺陷 | 修法 | 判据证据 |
|---|---|---|---|
| L1 | `execL(tgt,v,prio)` 把 paramExec **对象当函数调** ⇒ `TypeError` 被空 catch 吞 ⇒ 计数恒 0 ⇒ **60 行从未写入** | 改 `execL.put(...)` + 失败走 `__l2ErrRec` | S810 计数 0→递增 |
| L2 | `state_sets` 用 **norm 后的键** 查 **原始键**表 ⇒ 永远 `undefined` ⇒ 目标参数名解析失败 | 遍历键 + norm 比较（三级 fallback） | S812 `hitsN:1 / writesN:0` → 能解析 |
| L3 | 通道 1（`ON_ACTION_PLAY`）被 `if(idleSet.has(g))` 包住 ⇒ 只有播待机组才发 ⇒ **42 行 type=1 收不到事件** | 移到 idleSet 判断之外；通道 3 保留在内 | S814 手动调 ret:true 但 play 后计数仍 0 → 定位到分支 |
| L4 | ①`getParameterValueByIndex(tgt)` **传名称不传索引** ⇒ `NaN` ⇒ 读 0 ⇒ 所有 `mode=1` 退化成绝对；②导出丢 `mode`（33% 条目）；③两个写者互相打架 | ①传索引 `i`；②导出 `state_modes`；③`mode=1` 不进 pins、由 `_listenerApplyFor` 写回解算值 | S828 put 实参 `v=0`→`v=7`；S830 put 213 次中正确值仅 1 次；S833 A 类 4/4 |

**② 验收数字（2026-11-09，`scripts/diag/verify_s832_relative.py`）**
```
A 相对语义     4/4 ✅  yuanchou_3/ZD1→1  nabulesi_2/touch_drag10→50
                        ankeleiqi_4/touch_drag9→10  beilaosenlin_2/dxbz4→1
B 绝对回归     1/2     ButtHeart1→0 ✅；→12 ❌ **非缺陷**（touch_idle11 与 idle
                        的曲线都驱动它 ⇒ §312「曲线驱动就让路」是设计行为，修前 put 也是 2 次）
C 阴性对照     ✅      不触发时 ZD1 停在 0（非无条件写死）
D 数据结构     ✅      59 行 state_modes 与 state_sets 键集完全一致；mode {1:83, 2:85}
```

**③ 全库 spec 通过率（如实口径，不接受合并成一个数）**
```
仅「原 80 条 known_unimplemented」子集（**唯一可用口径**，`.diag/s867_ku80.json`）：
```
PASS 29 / FAIL 0 / CONFOUNDED 36 / NO_DISCRIMINATION 15 / ERROR 0 / SKIP 0   （total 80）
pass_rate = **null**（闸门③：有 NO_DISCRIMINATION ⇒ 不输出合并百分比）

★ 判据有效的条目上 **FAIL = 0**（产品 0 缺陷）
★ 7 条原 FAIL 全部归入 NO_DISCRIMINATION（触发组曲线 nature=anim ⇒ 结构上不可判）
★ 6 条原 PASS 也同桶（假绿），故 PASS 从 35 降到 29
⚠️ 不输出 83.3%（旧 35/42，分母混进 13 条不可判 + 6 假绿 + 7 假红），
   也不输出 29/29=100%（只覆盖 judgeable 子集，且 36 条 CONFOUNDED 从未判别）
⚠️ 旧产物 s835(59.5) / s844(83.3) / s848(83.3) 的 pass_rate **全部作废**，勿引用
```

**耗时实测（替换旧的「~4s/条 ⇒ 2.7 小时」估算）**：
```
s844 = 1391.9s / 80 = **17.40 s/条**
s848 = 1327.7s / 80 = **16.60 s/条**
s867 =  764.4s / 80 = ** 9.56 s/条**（NO_DISCRIMINATION 在 nav 之前返回，省 15 次导航+模型加载）
⇒ 全库 2410 条：按 **s867 实测 9.56 s/条 = 6.4 小时**（当前代码口径）
⇒ 但 80 条只跨 21 个模型，全库跨 90 个 ⇒ 导航开销上升
⇒ **6.4 小时是下限，估计 8–9 小时**
⚠️ 先前用 s844 的 17.4 s/条外推得 11.6 小时，**已撤回**
```
  ⇒ 在跑完前不得再声称任何「全库通过率」
⚠️ S832 之后 A 类 4 条已转为 PASS，该子集真实数字需重跑才能更新（估 ~74%）
```

**④ 已排除的假设（下个会话不要重跑）**
```
❌ 「评估器窗口太短」—— `__l2SmoothCfg={on:false}`，平滑层未启用，smooth 不参与
❌ 「S829 是回归」—— S829 修的是传名不传索引，修完 v 从 0 变回正确值
❌ 「清空 actionStatePins 能证明因果」—— 清空后 `play()` 内部又写回 pins，A/B 结果相同
❌ 「state_sets 补 parameter 名」—— **用户明确否决**：游戏只执行它配置里写的东西，
   凭空补参数名 = 编造游戏没有的行为，违反「与游戏对齐」。此路永久封闭
```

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

**栏二：回归闸门稳定性 —— ⚠️ BLOCKED（环境，非功能）**

```
现象：完整 WF-16 间歇中断（跑到第 4/8 步被终止）
根因链（已定位四层）：
  ① ConnectionReset 杀裸 http.server（已修：serve_robust.py）
  ② Start-Process 被父进程带走（已修：DETACHED）
  ③ Job Object 内核级杀（未脱离，BREAKAWAY 被拒 WinError 5）
  ④ 清理动作互杀（已修：AL_NO_PURGE，A/B 证实第 4 步真凶）
放大器（已修，关键）：`_ensure_server` 原先只在 main 开头调 1 次
  ⇒ 服务器中途死 ⇒ 后续全失败
  ⇒ S769 改为**每步 re-check + 不可达则孤儿拉起 + 仍不可达归 rc=2**
  ⇒ 实测生效 1 次（服务器死过但被拉起，其余步骤正常）

已排除六个假设：
  单线程服务器 / ConnectionReset / 父进程带走 / 清理互杀 / 内存不足 / Chrome 残留
未排除：Job Object 内核级杀（日志为空是这层特征）

⇒ 处置：记为 BLOCKED，不阻塞功能判定
  达成「连续 3 次完整全绿」需要：服务器寿命 > WF-16 所需（约 350s）
  现有手段做不到 ⇒ 用分段验收替代（已验 6/9 段全绿，失败段全是中断）
```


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

## 3. 已加工资产清单

| 类别 | 文件数 | 大小 | 说明 |
|---|---|---|---|
| Paintings_v2 | 4,452 | 16.07 GB | v2 静态立绘（当前正式产物） |
| Spine_v2 | 235 目录 | 3.64 GB | v2 Spine 提取 |
| Live2D | 262 | 5.31 GB | Live2D 模型 |
| Audio | 21,321 | 8.35 GB | BGM_flac 561 + CV2 20,760 |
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


### ★ 2026-09-29 画廊视觉（Q 轮）已定稿并刷进正本（新会话先读这条）

**已定（别再回头问）**：背景 = CPU 波动方程 + WebGL 着色的**水面**（静止一帧都不画，
划过才起浪，着色器里没有 noise/fbm/curl）；样板页**已刷进正本**（回滚锚点 = 换入前 `ee931aa`，
4/4 同 inode、探针打正本 24 条 `EXIT=0`）；底部 76px 空带**已删**（卡片改透玻璃悬空）；
§6.18 五条真缺陷全部关闭（含 ④`:focus-visible` 键盘焦点环、⑤开关用 LED 与瞬时动作区分）；
**不要**跟着鼠标发光、**不许**回弹/压扁（有回弹=果冻，只有亮度变化=iOS）、
弹层三个原生下拉不换自绘。做法与判据见 **WF-16 追加（2026-09-29）**，踩坑见 **§62**。

**待办（按序）**
1. ✅ **WF-16 全量回归六件套已过**（2026-09-29 串行 runner `wf16_regression.py`，六件退出码全 0；全库 269 模型 / 3309 部位 **WIRING=0 / OUTSIDE=0**、可点中率 97.1%，与 §27 基线差在抖动量级、总数不变）—— 流水外迁 **A21 段**。
2. ✅ **元数据兜底顺序已换成"配置优先"并换入**（原记"112 组"是错的：实测 84 组两名不同、其中 **49 组配置名属另一实体**、被零回退不变式自动挡下，最终换入 **64 组 = 45 真换名 + 10 去尾空格 + 9 占位符回落**，`with_cn` 984→975；占位垃圾按"像不像真名"写判据挡掉、不开例外名单）—— 全过程 `docs/name_review_20260929.md`，闸门 `--expect` 按值钉死，流水外迁 **A21 段**。
3. ✅ **`.diag/` 已清 + 那笔散落代码债已还**（2026-09-29：删 49 个 profile / **释放 4.42 GiB**；67 个代码文件里 10 个零损失直删、57 个独有的打包，顶层散落代码现 **0**）。⚠️ `.diag` 在 `.gitignore` 里 ⇒ **删了没有 git 兜底**，而那份 zip 也住在 `.diag/` —— 只保证能反悔一次，**不是永久备份**；要长留某个探针只能移进 `scripts/diag/` 入库。防复发闸门 `py -3 scripts/diag/check_diag_hygiene.py`（AGENTS.md 收尾第 4 条），流水外迁 **A21 段**。　（2026-10-17 再清 `chrome_*/ab_*/_old_*` 29 目录 / **11.3GB**，`.diag` 降至 0.76GB；`sharecfg_re` 因含唯一源 `scripts64.full.ab` + 完整 name_code 而保留，判据见 **WF-28**）
4. ✅ **本文档体量红线**：红线以 `wc -l` 实测为准（>400 触发）。⚠️ **"写得更省"压不住**——那一轮净增 3 行，只有整段逐字外迁才回到阈值内；溢出内容按轮次搬家（A15/A20/A21 段），工具 `py -3 scripts/diag/doc_verbatim_archive.py`（四条核对它自己跑）。
5. 若视觉再被否：**要外部参照物**（参考站/录屏）逐帧对齐，不要自己猜第 7 版。
6. ✅ **服务器"半死"已取证到底并堵掉一条无界泄漏**（已证死 `socketserver.handle_error` 往 stderr 打 traceback 时**每次客户端取消永久楔死一个 handler 线程**：2600 次掐断 ⇒ 线程 5→2605；修法落 `_gallery_server.py` 并配对照组证明没咽掉真异常，预检红路径已桩测）。**剩余靠现场不靠赌**：预检判红时会打一行进程外部 `pid/threads/handles/parentAlive`。两条否证 + 剂量学在 **§63**，流水外迁 **A21 段**。
7. ✅ **无头浏览器泄漏已从机制上堵掉**（2026-10-28，§159 / WF-49）—— 完整取证已逐字外迁 `docs/archive/PROJECT_STATUS_chrome-leak_2026-10-30.md`（原第 183 行）。**接手要点**：新探针一律 `chrome_tree.launch()`、不许自己写 `Popen`；收尾必跑 WF-49 的固定自检，非空即泄漏。
> 诊断产物/缓存均在 `.diag/`（不入库，本机可继续用）。画廊前端**直接改 `gallery_src/` 里的正本即生效**（与 `Output/gallery_v2/` 已硬链，2026-09-26 起 4/4）；`py -3 scripts/deploy_gallery.py --check` 查有没有静默断链，`--relink` 补链，默认模式是断链后的 copy 回退。换机器/清过 `Output/` 后先 `py -3 scripts/fetch_gallery_vendor.py` 补运行时库（只双击 `Output\gallery_v2\` 里的 bat）。


### 既有待办 → 详见 [docs/archive/PROJECT_STATUS_既有待办_20261108.md](docs/archive/PROJECT_STATUS_既有待办_20261108.md)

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
- **数据**：`build_gallery_index.py`（合并四类 + `ship_name_map` 拼音→中文 812 条 → `index.json/js`；Spine 皮肤附 `cg` 字段指向 `CG_v2/`）+ `make_thumbs.py`（Paintings_v2 + CG_v2 → 380px WebP，CG 缩略图 `<stem>_cg.webp`）。结果 954 船 / 4489 皮肤 / spine 235 / CG 235 / live2d 262 / 语音 268。⚠️ **2026-10-17 重建**：静态立绘全量 4452/4452 重渲换入（`Paintings_v2`）、`ship_meta.json` 4458 条、`skin_words.json` 5.9MB、单体内 `index.js`（spine 235 / live2d 262）、CG_v2 全量 235/235（233 新 + 2 样本）——索引从中残留样条翻新为完整版。
- **前端** `index.html`：网格懒加载 + 搜索/阵营/舰种/稀有度筛选 + **类别分段（全部/舰船/剧情角色/剧情剪影 四档，主网格按 `category` 分区渲染各带小标题计数；「剧情剪影」是 2026-10-03 加的第 4 档，`_hei` 已不进皮肤区也不进主网格，见 §90）**；详情四标签。「静态立绘」对 Spine 皮肤默认展示全屏 CG（可切换回 painting 原件），支持**滚轮缩放(光标锚点)/拖拽平移/双击100%/全屏浏览/复位**；Spine 标签 `vendor/spine/spine-all.js`(3.8) 分层 WebGL 播放（相机视口/动画过滤已修，**支持全屏**）。服务器统一响应 `Cache-Control: no-cache`，改版后浏览器不再吃旧缓存。
> ▸ **取景与视角记忆**、**画质 2x·DPR 校正**、**视觉语言定稿**、**源码硬链治理**、**5 样本预览线**、**画廊形态**等已闭环内容均逐字外迁至 `docs/archive/`；原始行号见各归档文件首行注释。
> ▸ 画廊**视觉语言定稿**（水面背景 + 玻璃拟态 + iOS 丝滑，含 24 条验收判据与踩坑 §62）已外迁（逐字）：`docs/archive/PROJECT_STATUS_gallery-visual_2026-09-29.md`（原第 381-385 行）。
> ▸ 画廊**源码正本与运行目录的硬链治理**（`gallery_src/` 为唯一权威、`Output/gallery_v2/` 为运行目录、两边硬链、收尾必跑 `deploy_gallery.py --check`）已外迁（逐字）：`docs/archive/PROJECT_STATUS_gallery-srcauth_2026-10-29.md`（原第 386 行）。
- **运行**：`启动资产浏览器.bat`（→ `_gallery_server.py`：8777 端口 + `allow_reuse_address` + 端口占用即复用 + 结尾 `pause`，杜绝闪退）。file:// 下立绘/语音可看，Spine `fetch` 被 CORS 拦需走 .bat。
> ▸ **2026-10-24「动作数据补全 + 播完回落」的完整取证**（ConstantClip 曲线全丢 / 播完不回 idle / 旧画廊数据不能抄 / 「部件消失」已取证为源模型特性）已外迁（逐字）：`docs/archive/PROJECT_STATUS_motion-clips_2026-10-24.md`（原第 393-406 行）。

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
