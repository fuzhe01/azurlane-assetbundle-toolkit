# 碧蓝航线 AssetBundles 解包项目 — 进度总结

> **生成时间**: 2026-11-04（**本轮：C4 定案** —— 判定区「移出画面后是否可点」的真源已从 global-metadata.dat 完整反查出（CubismRenderer.BecomeVisible/Invisible → MeshRenderer.enabled → Raycast() 唯一跳过判据），但**web 端无法复刻**：唯一替代量「框在画布内」实测 44→11（Δ=-75%），33 区静止态即在画布外属设计停放位，强行过滤会重演 44→10 事故 ⇒ 决策为**保持全部区始终可点**。本轮两次自我纠错已入库：core 层 DynamicFlagIsVisible ≠ Unity 层 MeshRenderer.enabled；im.settings.pixelsPerUnit 字段不存在（真源 im.pixelsPerUnit=280，兜底成 1 曾造出 Δ=0 假阳性）。详见 docs/C4_ANSWER_2026-11-04.md）｜ 2026-11-03（**本轮：Live2D 三层字段审计** —— 否证 physics3 为空/未生效、CubismPartColorsEditor 无数据两个旧怀疑；查出头/身/眼三层跟随只做了眼球、Live2dChar 拖拽手感未提取、口型未接 CRIWARE；19 个真源字段未完整落地，见 §183）｜ 2026-11-02（**本轮：Live2D 判定区改只认真源** —— 旧 `moc3` 字符串猜法实测 262 模型仅 139 一致、**少登 601 区 + 多登 72 区**且全程静默，已**整段删除**；真源改为源包里的 `CubismRaycastable` 组件（`scripts/extract_hitareas.py`，4345 区/262 模型全对齐），真源缺失即硬失败 exit=1，不降级。同轮：§132 状态开关从「手工接线 2 个模型」改「`ship_l2d.json` 权威表打底 + 手写覆盖」→ 覆盖 111 个模型（circle 类 252 条里 **67 条区名≠参数名**，编号轮转永远猜不到）；`mumu_sync` 补「大小相同但内容不同」检测（`version.txt` 本地/设备都 7 字节但内容不同，按大小比对会静默漏掉版本更新）。详见 §182。上一段同轮：3D 宿舍调研归档（`docs/DORM3D_INVESTIGATION_20261101.md`，数据 7/8 层已到手、只缺 IK 求解）。上一段同轮：全库路径迁移落地。43 个 `.py` + 2 个 `.bat` 收进 `scripts/paths.py` 唯一出口，`AL_ASSETS_ROOT` 可覆盖、无 Chrome 时兜底 Edge；闸门 `check_paths.py` 由「软档只报数」改为默认全判红，并补上 `.bat`/`.ps1` 三个盲区 —— 换盘符/换用户名/换机器不再炸，见 **§178 / WF-62**。上一轮（同日）：一批"沉默型"缺陷全库体检，见 §177。2026-10-31 上一轮：修好「别名链自己成了单点」导致的会话 502 复发）① 用户报「修好后又报错」，真因**不是**上下文超限、**不是** SSE 补丁失效，而是上一轮为躲 `flash` 限流加的那一跳 `flash → -sg`：`flash` 先解禁（10:43）、`-sg` 仍在限流（13:18 才解禁），于是别名链**反向把请求引到唯一挂掉的通道**。判据 = 同一份真实 607 条请求体（1.03 MB）重放：`flash` 200 / 8.2 s / 31 字符 vs `-sg` **502 QUOTA_EXCEEDED / 0 字符**（阴性对照有效）；② 修法 = `--unalias` 删掉有害那一跳 + `--alias -sg=flash` 补漏网会话 `b05ca5fd`。最终别名 **3 条、全 1 跳**，复测 200；③ 新增纪律：「**别名链是单点**」——加跳前必须 `--probe` 实测终点、改完必须 `sync_session_model.py --list` 交叉核对（**不在别名表里 = 请求直接失败**）、**台账 `state.json` 的限流条目解禁后不消失，不可当判据**；④ 新增 `scripts/diag/probe_relay_models.py`（中转层通道实测，穿透「HTTP 200 + 流内 error」假绿灯）；`apply_oaicopilot_model_alias.py` 加 `--unalias/--probe/--selftest`（行为用例 7+3 全 PASS）。⚠️ **别名改动需重载窗口才生效**；⑤ 工作树两处来源不明的回退（`TROUBLESHOOTING.md` 少 78 行、`sync_session_model.py` 被删）已 `git checkout --` 无损复原。详见 §175「第三次复发」）
> **上一轮（2026-10-30 傍晚）**：判定区全库审计修 59 条真遗漏 + 分屏拖动界限。① 判定区规则已读源码并审计：`fix_model3.py` 两段规则（占位替换 + 补登记）；`benningdun_2` 因**下划线形态**（`Touch_Idle6` 被拼成 `touch__idle6`）漏登记 59 条，修后判定区 **217 → 277** 条，前端可用 78 条、**退化 0 条**，其它 4 模型**逐字段零回退**，见 §175 / WF-59；② 分屏拖动加了**界限**（遮罩边界必须落在画布内）：`vMin=4.57 / vMax=15.32`，两端左右内容占比均 >99%，拖到画布外被夹住；③ **否证**：`Param373` 只做遮罩**裁切**，内容位移**恒为 0**（一维互相关 5 档全 0、842 件可见性变化 0、25 个 fan-out 内容件 0 件移动、842 drawable 无重名）⇒ 该模型不存在「右侧画面跟随拖动平移」的机制，用户描述的游戏行为在解包数据里没有对应参数，见 §176；④ 仪器修正：探针必须关浏览器缓存（`model3.json` 被缓存会让「改了不生效」伪装成产品缺陷）。上一轮（同日）：双脚联动 + 分屏线拖动，流水逐字外迁 `docs/archive/PROJECT_STATUS_headline_2026-10-30.md`）
> **环境安装（换机器复刻先做）**：
>   1. 装 Python **3.15**（2026-10-23 起本机约定；UnityPy 1.25.4 无 cp315 预编译轮子，需源码编译，见 §2 Python 行）。⚠️ 本机同时装着 3.14，`py -3` 指向谁由 `%APPDATA%\py.ini` 决定（现固定 3.15），**跑之前先 `py -3 scripts/diag/check_env.py`** 确认实际解释器与依赖
>   2. 仓库根 `py -3 -m pip install -r requirements-v2.txt`（3.15 上必须走阿里云/腾讯云源，清华源连 sdist 都没有；需 MSVC BuildTools 编译 UnityPy + lz4）
>   3. 校验依赖**真的可用**：`py -3 scripts/diag/check_env.py`（载荷级验证，比 `scan_build_deps.py` 强 —— 后者只做 AST 静态扫描，import 缺失也照样 exit 0）
>   4. 外部工具走 `scripts/paths.py`（adb/vgmstream/ffmpeg/chrome；env 或已知安装位兜底）
>   5. 画廊前端 vendor：`py -3 scripts/fetch_gallery_vendor.py --check`（4 个第三方 JS；spine-all.js 已换官方上游源；缺件用 `py -3 scripts/fetch_gallery_vendor.py` 补齐）

> 历轮会话流水（2026-09-20 ~ 10-17 逐轮记录）已逐字外迁 `docs/archive/PROJECT_STATUS_2026-10-17_逐字外迁.md`（A30 段）；本文只留当前状态。
> **本轮（2026-11-01）**：① 全库路径迁移 —— 43 个 `.py` + 2 个 `.bat` 收进 `scripts/paths.py`，闸门由软档改默认全判红并补 `.bat`/`.ps1` 盲区（**§178** / **WF-62**），逐轮流水逐字外迁 A26 段。② **合并 fork `fuzhe01/…` 的 97 个提交**（分叉点 `149053b`，`git merge-tree` 干跑出 15 处冲突，全部并集解、两边零丢弃）：编号让号 `WF-30/31/32 → WF-60/61/62`、`§115/§116 → §177/§178`；三道闸门因「对方的存量」变红，改为**冻结基线 + 只拦新增**（`check_paths` 89 文件、`check_lint_baseline` 160 条指纹、`check_doc_numbering` 21 个缺号 —— 后者的「必须 1..N 连续」判据已**废弃**，闭环条目逐字外迁产生的缺号是正确的归档结果）；新增 `scripts/diag/check_merge_numbering.py`（三方 `§N`/`WF-N` 撞车比对，合并产物自检用 `--worktree`）。5 道闸门全 PASS，`PROJECT_STATUS.md` 414 → 359 行（0c 段 62 行逐字外迁）。见 **WF-63 / §179**。③ **收尾自查又抓出两个缺陷**：`check_merge_numbering` 的判据把标题形态钉死（只认 `^## §N` 与 `^### WF-N:`），漏掉 `### §136.` 与 `## WF-42 标题` 两种真实写法 ⇒ 得出「WORKFLOWS 44 正篇无重复」的**假绿灯**（真实 64 篇且有重复，漏检 19 篇 WF + 7 篇 §）；另发现 `§133` 同号重复两份，**前一份的反引号被整体剥离**（`play(g) 里 played.add(g)` 退化成 `里  先执行`，28 → 0 个反引号），删坏留全（`TROUBLESHOOTING.md` 10128 → 10106 行）。见 **§180**。
> **本轮当前修复（2026-11-01）**：恢复 4 个被压成单行注释、运行即静默 exit 0 的诊断/打包工具与一键重建入口；补上依赖扫描错误报告、截图包围盒坐标、更新计划单次指纹计算、MuMu 默认范围/非空目录保护，并让批处理检查最终汇总与失败数（**WF-64 / §181**）。只跑了计划、合成夹具和静态验证；本机缺少 `files/AssetBundles`，**未执行 `--yes`、未连模拟器、未跑真实资产全量重建**。
> **用途**: 跨会话对接。**v1 时代历史已外迁 `docs/archive/PROJECT_STATUS_历史归档.md`**，本文只保留当前状态与主线。当前待办见 §6。
>
> **【其它待办】**~~§6.11 HitAreas 生成规则漏了 `touch_*` 组名~~ **已于 2026-09-22 修复落地**（13 模型真实判定区、全库 806/807）｜**剧情 CG 混进 `Paintings_v2/`** 的识别与分离（用户指出"脸黑的基本都是剧情 CG"，与缺脸是两类问题，见 §6.8）｜**结构隐患**：~~`azdata_*.json` 权威元数据源仍住在可被清理的 `.diag/`~~（**2026-09-24 已迁 `inputs/azdata/` + sha256 台账 `MANIFEST.json` + 校验 `scripts/diag/check_inputs.py`；数据本体仍不入库**，理由：9.2MB 游戏配置属资产、zlib 后 0.67MB 虽小但仓库原则是「只承载可复现的工具与知识」）——**该项：21 个脚本硬编码 `D:\Azur Lane Assets` / `C:\Users\KLLM` 绝对路径**，其中 **13 阶段调用链上 9 个**
（`compose_paintings_v2`、`extract_spine_v2`、`reconstruct_live2d`、`extract_motions`、`fix_model3`、
`extract_cv_voice`、`export_dependency_manifest`、`mumu_sync`、`run_cg_export` 的 Chrome 路径，外加
vgmstream/ffmpeg 钉在 `C:\Users\KLLM\AppData\Local`）⇒ **换盘符或换用户名必炸，不是"迁移困难"**
（2026-10-01 应"这项目可迁移吗"实测；`update_pipeline.py`/`pipeline_panel.py` 自己走 `__file__` 推导，可迁；
数据 `files/` 28.9GB + `Output/` 约 45GB 不入库，需单独拷）｜~~**21 个脚本硬编码绝对路径 ⇒ 换盘符/换用户名必炸**~~ —— **2026-11-01 已全量迁移落地**：43 个 `.py` + 2 个 `.bat` 统一收进 `scripts/paths.py`（唯一路径出口，`AL_ASSETS_ROOT` 可覆盖；无 Chrome 时兜底 Edge，拿不到则 `chrome_or_die()` 给可执行补救句）；闸门 `check_paths.py` 由「软档只报数」改为**默认全判红**、并补上 `.bat`/`.ps1` 盲区——**换盘符/换用户名/换机器现在不会炸**（WF-62 / §178）。｜
**控制台执行侧（2026-10-01 体检，见 §71）**：13 阶段全串行、同一时刻 1 个子进程、**稳态约 0.7GB**，
跟 MuMu 不冲突（只有第 1 步要设备）；立绘 ≈1.25 秒/张 ⇒ 全量 4488 张 ≈1.5 小时、一把梭全量 4~6 小时
约 41GB 写入；`deps` 实测 3 秒 / 0.20GB（旧文档"依赖表 43 分钟"是报错的数）。§71~§75 那几轮的逐轮流水
已逐字外迁 **A18 段**，结论在 §71 / §74 / §75。
> **上一轮（2026-10-02）执行快照**：源包 92679 已同步、12 张新立绘已换入（4488→4500）、13 档全部有结论
> （`audio`/`cg` 只跑了只读半边）。逐轮叙述（§79~§85、控制台第五/六轮、§76 那条签字框接线缺失）已**逐字外迁 A22 段**。
> 仍要带的五条结论：① 权威皮肤表 = 设备侧 + 快照**逐字段合并**（`scripts/skin_table.py` 是唯一读取口）；
> ② 语音/台词归属只有**一份**三分类规则 `extract_cv_voice.row_candidates()`（`_hei` 不回退，它是剧情黑脸剪影）；
> ③ **画廊皮肤名不读 `ship_meta.json`**，label 回落与语音接不上同一个根因（§82）；
> ④ 跑流水线前先 `py -3 scripts/diag/test_pipeline_gating.py`（56 条判据）；
> ⑤ 语音产物**无需单独备份**（可确定性再生，体检 `scripts/diag/l2d_voice_inventory.py`），不可复原的只有 `inputs/azdata`。
> **上一轮执行快照续**（§76 又挖出一条接线缺失：卡片上的「签字放行」复选框只接线了展示、没接执行）已逐字外迁 `docs/archive/PROJECT_STATUS_prev-round_2026-10-30.md`（原第 31 行）。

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

### 2.5 Live2D 模型还原 ✅（2026-09-21 动作层重建；2026-09-22 补齐 9 个 bundle → 269 模型；2026-09-26 修 5 个贴图索引错绑）
269/269 还原、纹理拼接正确、HitAreas 已全库补登真判定区。输出 `Output/Live2D/{舰名}/`，**4.7GB**（2026-09-24 实测，曲线补齐后从 ~3.9GB 涨上来）。脚本 `reconstruct_live2d.py` / `fix_model3.py` / `extract_motions.py`。
> ▸ **新机 clone 后重建 5 个验收样本的步骤**已外迁：`docs/archive/PROJECT_STATUS_local-rebuild_2026-10-20.md`（原第 66 行）。
| 指标 | 数值 |
|---|---|
| motion 文件 | **8154** 条（0 未引用 / 0 悬空引用；shell 仅剩 7 条资产层真为空，见下） |
| 曲线总数 | 全库 **2,662,615**（2026-09-24 全量重导：944,136 → 2,662,615，×2.82）。⚠️ **2026-10-20 发现全库仍缺 ConstantClip 定值段（平均 ~81%）**：`L2D_MOTION_EMIT_CONST` 生产从未打开，姿势层定值曲线整段未导出 →「播 idle9 卡在默认待机」根因（§134）。**2026-10-21 本机 5 样本已全部换入**（4487→23326 + 4 样本 28693→71117，合计 52019→94443 条，binding 对账 71117=71117 零回退；24 姿势参数运行时精确落值实测）；**其余 264 模型待重导**（换入后需重算 motion_chain + §25 规训） |
| PartOpacity 换装曲线 | 79 模型（`gaoxiong_7` 3548 条、`kebensi_2` 2940 条、`chaijun_3` 2492 条等），此前整层丢弃 |
| 审计 | shell **7** / misassign **0** / `clips 8154`（`scripts/diag/l2d_motion_audit.py`，2026-09-24 全库） |
| HitAreas（model3） | 🔴 **2026-11-02 数据源变更**：改为只认源包的 `CubismRaycastable` 组件（`scripts/extract_hitareas.py`），旧 moc3 猜法**整段删除**。全库 **4345 区 / 262 模型**，与真源逐条一致 **262/262**。旧猜法实测仅 139/262 一致、**少登 601 区 + 多登 72 区**（§182）。⚠️ 其中多数框静止态落在画布外（抽样 11 模型 323/379=85%）——那是**换装/互动按钮的停放位**，播对应动作时随部件进画面才可点，**不是脏数据、不得按几何批量删**（2026-09-27 逐动作组实测，见 §51 / `l2d_hit_offcanvas.py --sweep`） |
| 待机切换残留（`change_in/change_out`） | 🔴 **2026-11-02 根因级修复**。问题：**从 `idle9` 切其它待机必卡在臀部特写，从其它动作切过去却正常**。<br>**本地取证**（`.diag/prove_switch_ownership.py`）：写部件显隐开关为 1 的动作，全库只有这几个 —— `Param91/97/352` **只有 `touch_idle14`** 写 1；`Param494/500` 只有 `touch_idle1/8/14/20`；`Param163` 只有 `touch_idle2/10/11/18/20`。而**全部 13 个 idle 待机一个都不写这些开关** ⇒ 谁置 1 就一直留着。所以：从 `idle` 走时这些开关从没被置 1（正常）；从 `idle9` 走时 `touch_idle14` 把它们置 1，`idle5` 不覆盖 ⇒ 卡住。<br>**游戏怎么清**：`AnimatorController` 里 `change_in`(ActionId=33) / `change_out`(ActionId=34) 两个状态，实测 **clip=None（空状态、无动画）**、**`m_WriteDefaultValues=True`**。Unity 语义是「进入该状态时，把本状态**没有曲线的参数**全部写回 moc3 默认值」；空 clip ⇒ 清除**全部**参数 ⇒ 这就是游戏切状态时擦掉残留的机制（社区模块也拿它当手动重置手段，见 [Steam 创意工坊](https://steamcommunity.com/sharedfiles/filedetails/?id=3729594848)）。<br>**落地**：手动切换待机变体时执行一次 `_writeDefaults()` —— 把「目标待机组自身没有曲线的参数」写回默认值，**有曲线的参数完全不动**（那是该待机自己的姿势/摆动）。<br>⚠️ **必须同时更新 `_savedParameters`（存档值）**：实测（`.diag/catch_writer.py` 给 `setParameterValueById` 打桩）对目标参数 **`nWrites = 0`** 但值仍是 1 —— 没有任何代码写它，是 vendor 的 `loadParameters()` 每帧从存档值复原。只写当前值不改存档 = 白写（表现为「`_writeDefaults` 报 OK 清了 23 个，读回仍是 1」）。<br>⚠️ `paramSets[group]` 由 `mm.createMotion` **异步**登记，刚切过去时为空 ⇒ 用 `_wdvPending` 每帧重试（实测 1~2 秒后成功）。<br>实测修复后：切 `idle5` 清 11 个 / `idle2` 清 36 个 / `idle10` 清 3 个 / `idle12` 清 0 个，开关全部归 0、画面 8/8 帧变化 |
| 动作回落（**游戏数据**） | 🔴 **2026-11-02 定稿：只用 `ship_l2d.json` 的 `action_trigger_active`**，再由 `AnimatorController` 的 `AnyState` 调度表 `animDispatch(key, ActionId=1, idle=N)` 翻成状态名。**两步都是纯查表**。实测 ougen_8 **22/22 全对**：`touch_idle1→idle2`、`touch_idle4→idle4`、`touch_idle14→idle9`、`touch_idle25→idle`…<br>🔴 **`ata` 为空 ≠ 回默认 idle（本轮根因级修正）**：`action_trigger_active` 是空字符串表示游戏**没给这条动作配置回落目标**，语义是**停在进入前的那个待机变体**。实测 ougen_8 有 **6 个**此类动作：`touch_drag1/2/3`、`touch_idle11/12/24`；全库 **318/1785（18%）**。<br>旧代码把「表里没写」当成 `idle=0` 强行拉回默认待机 —— 用户实测证据：从 `touch_idle14` 正常进入臀部特写的 `idle9` 后，点判定区播 `touch_drag1/2/3`，游戏里播完**仍是 idle9**，而我们拉回了 `idle`。<br>现在：真源没写 ⇒ 保持当前待机组（`lastIdleGroup` 记录进入前的变体，必须在 `startMotion` **之前**采样，否则读到的已是新动作名）。实测修复后 `touch_drag1/2/3` 播完 `cg` 全部回到 `idle9`。<br>**删除 4 套自造判据**：`chain.best`（末帧 raw_sse 打分）、`anim_state.default`（只是 ActionId=1/idle=0 一种组合）、`FALLBACK_FIX` 手写修正表、`pose_keep`（见下表「参数语义」）。<br>⚠️ 教训：用户口中「回落」是**行为命名不是标识符**，搜 `revert`/`fallback` 找不到；真源藏在 `action_trigger_active` 整个字段里，此前被导出器整体丢弃 |
| 触发门控（`enable`/`ignore`） | 🔴 **2026-11-02 接入**：`action_trigger_active.enable/ignore` 里装的是**动作组名**（不是参数名），语义是「本条互动动作播放期间，哪些动作允许 / 禁止被触发」。最直观的证据是 `jianye_4`：`TouchIdle1 → touch_idle1`，而它自己的 `touch_idle1` 就在自己的 `ignore` 里。<br>**与 `fallback_idle` 的交叉验证（双向零违反）**：`ignore` 含 `idle` 且 `fallback_idle==0` 为 **0/418**；`fallback_idle==0` 且 `ignore` 含 `idle` 为 **0/362** ⇒ 两字段是同一份真源的两面。<br>落地：只做黑名单（`ignore` 命中目标动作 ⇒ 不响应），`enable` 白名单暂不强推（215 条 `enable` 含 `idle` 而 `fallback_idle≠0`，语义尚有歧义，强推会让玩家「点了没反应」）。<br>实测 ougen_8：待机态门控 null；播 `touch_idle3`（ignore 空）null；播 `touch_idle1` 装载 13 项且 `touch_body` 被拦、`touch_idle1` 不拦；回落待机后清空 |
| 参数联动（`relation_parameter`） | 🔴 **2026-11-02 接入**（此前整段丢弃）。全库 52 行 / 28 模型，4 种 type 语义已穷举确定：<br>　**type 101/102** = **X/Y 轴配对**，各 24 条且 **24/24 严格成对**（只有101=0、只有102=0）⇒ 导出 `relation.xy`<br>　**type 103** = **拖动位置 → 参数值 映射曲线**（19 条）⇒ 导出 `relation.map {range, values}`<br>　**type 104** = 36 条但**只在 1 个模型**，字段 `{idle,target,name,time}` 与同行 `fallback_idle` **36/36 一致** ⇒ 是回落表的另一种写法，不单独接<br>数据层验收：源 52 行 → 产物 `xy` 24 条 + `map` 19 条；`type6` 19 行全部拿到映射（缺 0）；map 自证「values 落在 range 内、长度≥2」**合法 19 / 异常 0**；其中**非线性（往返/疏密）表 11/19**（如 `[0,2.5,5,7,10,7,5,2.5]`）—— 这些用线性插值会丢手感 |
| 多次点击推进参数（`type 6`） | 🔴 **2026-11-02 接入**。全库 19 条 `action_trigger.type==6`（DRAG_CLICK_MANY），**19/19 都带 `relation_parameter`**、其中 16 条 `action_list` 的动作名为空 ⇒ 这一型**不播动作、只推参数**。每点一次沿 `relation.map.values` 前进一步、越界回 0（往返表本身是设计好的循环）。这解释了此前大量「点了没反应」的区 |
| 参数平滑（`smooth`） | 🔴 **2026-11-02 接入**。`smooth` 2496/2502 条非空，语义 = **参数从旧值过渡到新值的时长(ms)**（100 占 2221 条为默认，另有 150/200/250/300/400/500，最大 750）。它与 `revert_smooth`（松手回弹时长）是**两段独立动画**（2286 条相同 / 219 条不同，不能互相顶替）。已替换掉两处硬编码：`STATE_TOGGLES` 的 `dur:0.5`（比游戏慢 5 倍）→ `smooth/1000`；`fireClickMany` 的瞬变 → 复用 `stateApply` 的 `easeInOutQuad` tween |
| 第二层门控（`react_condition`） | 🔴 **2026-11-02 接入**。全库 38 行 / 37 模型，仅 6 种形态：`{"idle_on":[0]}` x32、`[0,1]`、`[0,17]`、`[0,1,2,3]`、`{"idle_off":[1..9],"idle_on":[0]}`、`{"idle_off":[2]}` / `[5,6]`。<br>语义：**当前处于第几号待机变体时才可响应**（`idle_on` 白名单 / `idle_off` 黑名单）。<br>⚠️ 它与 `fallback_idle` 是**两个不同空间**，不能互相验证：前者是「当前停在第几号」，后者是「播完回第几号」。实测 32 条 `idle_on:[0]` 的行里 `fallback_idle` 多为 1~8，把它当回落目标会全错。<br>变体号映射取自 `anim_state.dispatch` 的 `ActionId=1` 段（官方 `AnyState->idleN` 表，51 项），零猜测。实测 ougen_8 `touch_idle1`（`idle_on:[0]`）：`idle`(变体0) 放行、`idle2`(2)/`idle9`(9) 拦下、无 `react` 的区不误伤 |
| 新角色 / 新皮肤接入 | 🔴 **2026-11-02：一条命令，不必重跑整套流程**。`scripts/rebuild_live2d_full.py` 已扩到**六段**：<br>　1 `reconstruct_live2d.py` → moc3/model3/physics3/贴图<br>　2 AssetStudio 提 motions（含 MB_* 复位曲线）<br>　3 `fix_model3.py` → 判定区/贴图序/淡入淡出<br>　4 **`extract_anim_state.py`**（新增）→ `anim_state.json`（回落/循环/调度真源）<br>　5 **`build_ship_l2d_map.py`**（新增）→ `ship_l2d_map.json`（回目标/门控/联动/平滑/第二层门控 的唯一数据源）<br>　6 **`infer_state_params.py --all --write`**（新增）→ 跨状态量推断兜底<br>用法：`py -3 scripts/rebuild_live2d_full.py --limit <模型名> --yes`（新角色只给模型名即可）。<br>⚠️ 第 4 段必须**逐模型 `--name` 之后再跑一次 `--all`**：该脚本每次 `--name` 都会覆写整个 `anim_state.json`，不聚合就只剩最后一个模型。<br>⚠️ **`--skip-reconstruct` + `--yes` 已被硬性拒绝**：备份回收是无条件的（先把 `Output/Live2D/*` move 到 `.diag/_old_live2d_*`），跳过重建就会**把产物搬空**——实测把唯一的样本模型整个搬走、页面 `modelLoaded=false` 白屏。只想跑后半段请直接跑对应脚本。<br>⚠️ 前端零改动：6 个产物都是**数据驱动**（`animDispatch` / `fallback_idle` / `enable+ignore` / `listener_data` / `relation` / `smooth` / `react`），新模型自动生效 |
| 前端数据缓存 | 🔴 **2026-11-02**：8 处 `fetch` 一律加 `?v=<构建时刻>` + `cache:'no-store'`（`ASSET_VER` 定义在所有 fetch 之前）。原因：产物换新但 **Edge 磁盘缓存继续用旧 JSON**，表现「代码改了、数据重算了、页面还停在上一版」。服务端 `Cache-Control: no-cache` 只约束**重新验证**，不阻止强缓存命中 |
| 判定区 Name（`Id` vs 动作组） | 🔴 **2026-11-03 修好撞名**。真源里**一个交互区可能驱动「动作」也可能驱动「参数」**：<br>　`TouchDrag1` → 参数 `BondEyes`｜`TouchDrag6` → 动作 `touch_drag1`<br>　`TouchDrag2` → 参数 `BondMouth`｜`TouchDrag7` → 动作 `touch_drag2`<br>　`TouchDrag3` → 参数 `ChestMoney`｜`TouchDrag19` → 动作 `touch_drag3`<br>旧代码只收 `action_trigger.action`，参数区被当作「没有映射」⇒ 退回同名猜测 ⇒ **与真正的动作区撞名**。后果：①model3 里三个 `Name` 各出现 2 次 ⇒ 判定区标签**画两个**；②动画到 `idle9` 点 `TouchDrag3` 本该播 `touch_drag3`，却拿到 `ChestMoney`。<br>**修法**：`extract_hitareas` 同时导出两类带 `kind`（`action`/`param`）→ `match_group` 对 `kind='param'` 返回 `None` → `fix_model3` 对「真源明确说是参数区」的用 **`Id` 本身**做 `Name`。<br>实测：`groups` 重复 3→0；model3 `Name` 重复 3→0；`TouchDrag6→touch_drag1`、`TouchDrag19→touch_drag3`（动作区），`TouchDrag1/2/3` 用自己的 Id（参数区） |
| 判定区可点性（**C4 定案 · 2026-11-04 反转**） | 🔴 **推翻同日上一版「保持全可点」，改为「画布外不可点」**（用户裁定：不在画面中的判定区绝对是不可点的）。<br>**判据**：`geomOf()` 加「顶点包围盒与画布矩形求交」，无交 ⇒ `return null`。<br>**三重验收全过**（`c4_accept_after_fix.py`）：① `__L2_HITUSE()` **44 → 11** ② 可用区自命中 **11/11** ③ 画布外 6 个停放位坐标**全部返回空**。<br>**决定性实证**（`c4_reaudit.py`）：画布 x∈[-14.29,14.29] y∈[-8.23,8.23]（`im.pixelsPerUnit=280`，8000/280=28.57）；画布外的 33 个区坐标在 **±450 量级**（`TouchDrag1` x=-406.85，`TouchIdle12` y=288.56，距画布 **28~35 倍**），且**成簇堆叠**在 `(-283,-129)×4`、`(-448,-123)×4`、`(-240,0)×4` ⇒ 是游戏把**未启用判定区批量收容到画布外的停车位**，「停在画布外」=「该区不存在」。<br>**上一版错在两处**：① 把「重测 44→11」当成误杀（理由是§51 说那是设计停放位）—— 用户裁定推翻该前提：**停放位也不该可点**；② 探针读 `im.settings.pixelsPerUnit`（**该字段不存在**）兜底成 1，把画布算成 8000 宽，造出 `Δ=0 零误杀` 假阳性。<br>⚠️ **边界条件**：`vis`/`opacity` 判据**绝不能加**（上一版加过 44→10 是真事故）；本条只判几何；退化框判据另算。详见 `docs/C4_ANSWER_2026-11-04.md` |
| 运行时表现层（**六项全部落地**） | ✅ **2026-11-03**（§188）。新增产物 `l2d_runtime_meta.json`（1.59 MB / 264 模型，由 `scripts/extract_l2d_runtime_meta.py` 从 Unity 源包提取）：`Live2dChar` 拖拽手感（`dampingTime` 258=0.3 / **6=0.15**）、`CubismLookParameter` 三层跟随（263 模型/1552 条）、`CubismDisplayInfo*` 官方中文名（109 模型/**42167 参数名 + 14500 部件名**）、gyro 参数（6 模型/14 条）。<br>**六项实测**：① 三层跟随写入值与 Factor 精确相等；② 拖拽阻尼 `tau=0.3s` 逐帧逼近（前 6 帧 -8.9→-4.3）；③ A/B 档字段接入（`parts_data` 98/`react_pos` 66+37/`drag_direct` 2502/`range_abs` 2502，**零回退**：丢失 0、值变化 0）；**§189 补：前端真正消费**——`react_pos` = 点击反应目标值（实测 0→6.638→0 回弹干净），`parts_data.parts` = **参数档位序列**（100% 落在 range 内、89.8% 首尾等于 range 端点、8.1% 非整数 ⇒ **推翻**第一版「多部件联动」误判），实测 qiershazhi_2 `touch_drag1` 平滑推进到档位 1；④ 中文名 `ougen_8` 13/13（`ShoseOff=脱鞋`），全库 219/455，**零回退**（仅 label 变）；⑤ gyro 鼠标映射 `yilishabai_6` 4/4 参数随指针变化且落在 range 两端；⑥ 口型 WebAudio 音量 0.9→0.9 / 归零→0。<br>**双模式开关** `OPT.gameMode`（默认 false=画廊）：画廊模式**不拦** `react_condition`/`limit_time`/`ignore_react`，游戏模式按真源执行。实测 `{galleryBlocked:false, gameBlocked:true}`。<br>⚠️ **验证环境只有 2 个模型**（`ougen_8` + 重建的 `yilishabai_6`），`Paintings_v2`/`Spine_v2`/`Audio` 无产物 ⇒ 六项在这 2 个模型上逐项通过，**未做全库 264 回归**；换入全量后需重跑 `extract_l2d_runtime_meta → build_ship_l2d_map → build_costume_params → build_gallery_index` || 三层字段审计（**还原缺口盘点**） | 🔴 **2026-11-03 完成**（`scripts/diag/l2d_field_gap_audit.py` + `l2d_unity_class_audit.py`，见 §183）。<br>**已否证 3 个旧怀疑**：① physics3 完整且在运行（34组/63入/79出，注入阶跃驱动 20 个输出）；② `CubismPartColorsEditor` 310/310 全默认值无额外数据；③ 旧待办「physics3 绑定读不出」是**读法错误**不是资产缺口。<br>**Unity 类层**：20 个 Cubism 类、**15 个未读**。其中真正有数据的只有 3 类：<br>　`Live2dChar`：`DragRateX=5.0 / DragRateY=3.0 / ResponseClick=1`（**264/264 全同，全局常量**）；`DampingTime` **258 个=0.3、6 个=0.15**（唯一逐模型差异）<br>　`CubismLookParameter`：**头 `ParamAngleX/Y` Factor=30、身 `ParamBodyAngleX/Y` Factor=10、眼 `ParamEyeBallX/Y` Factor=1** —— 三层联动、幅度比 30:10:1<br>　`CubismCriSrcMouthInput`：`AtomSourceName='CRIWARE/cv'`、`Gain=4.0` ⇒ 语音音量实时驱动口型<br>**遗漏的真源类数据**：`CubismDisplayInfoParameterName` / `PartName` 携带**官方中文名**（109/264 模型、**42,167 条参数名 + 14,500 条部件名**，如 `Param9=下臂旋转`、`Part225=口红 留下吻痕`）。产物 `costume_params.json` 的 `label` 只回填内部 ID、前端显示 `Param436` ⇒ 参数面板用词与游戏不一致。零推断可接（§186）。<br>**真源字段缺口**（`ship_l2d.json` 35 字段）：`parts_data`(98)、`react_pos_x/y`(66/37)、`drag_direct`(273)、`range_abs`(2200)、`shop_action`(91)、`save_parameter`(5)、`offset_circle`(1) **L2+L3 全无**；`ignore_react`(2371)、`limit_time`(1974)、`revert_idle_index`(89)、`revert_action_index`(31) **产物有但前端不读**；`gyro/gyro_x/gyro_y`(14/6/6) 是陀螺仪输入，**网页端无输入源 ⇒ 不可还原项** |
| 鼠标跟随（**头/身/眼三层**） | ✅ **2026-11-03 已修复并实测**（§188）。真源 `CubismLookParameter` 明写三层：头 30、身 10、眼 1。前端 `index.html:2596` **只写 `ParamEyeBallX/Y`** ⇒ 转头/侧身动作完全缺失，是最容易被察觉的「和游戏不一样」。<br>落地要点：值域要乘各参数自己的 min/max（Factor 是增益不是绝对值）；`ParamAngleX/Y` 会被 motion 曲线覆盖，写入时机必须在 `internalModel.update()` 之后、`loadParameters()` 之前。<br>**实测写入值**：`ParamAngleY=30 ParamAngleX=30 ParamBodyAngleY=10 ParamBodyAngleX=10 ParamEyeBallY=1 ParamEyeBallX=1`，与真源 Factor 逐个精确相等。<br>⚠️ 踩坑：`cm` 是 `contentBox()` 的**局部变量**，在 ticker 里写 `cm.setParameterValueById` 抛 `ReferenceError` 并被 `catch(e){}` **静默吞掉** ⇒ 完全不生效且零报错（§187）。修法 = 每帧从 `im.coreModel` 现取 + 首次出错 `console.warn` |
| 进度条 / 暂停 / 定位 | 🔴 **2026-11-03 第五版重写（按用户方案）**：拖动进度条**自动进暂停态**，拖到想要的位置松手即继续播放，且进度条与画面都不回跳。<br>**前四版失败记录（避免再走）**：①`!p.matches(':active')` 判断拖动不可靠（range 拖动时 `:active` 会丢）⇒ 每帧被写回；②写 `_stateTimeSeconds` 定位 ⇒ 400ms 后被 vendor 重算打回；③写 **`_startTimeSeconds`** ⇒ 保持并继续推进 ✅ **这才是可用手段**（vendor 是 `timeOffsetSeconds = userTimeSeconds - entry.getStartTime()`，`_startTimeSeconds` 不被改写）；④暂停必须包装 `motion.doUpdateParameters` 把 `userTimeSeconds` 钉成快照。<br>**本版串联**：`pointerdown` 记 `_wasPausedBeforeDrag` 并强制暂停 → `input` 按 `_startTimeSeconds` 定位 + 打 `_pauseNeedsResync` 让 ticker 用当帧真实 userTime 重取快照 → `pointerup` 若原先非暂停则自动续播 → ticker 在拖动期间及松手后 250ms **完全不写 `p.value`**。<br>实测：拖到 700 保持不弹回；松手后 700→773 继续推进；定位 `prog=200→offset 3.6`、`prog=800→offset 10.07`（两图不同，画面确实换位置） |
| `param_drawables`（换装热区几何） | 🔴 **2026-11-03 改几何探针**。上一版按「参数名 vs drawable 名」语义匹配（`Cloth1`→`cloth`）**442/458 失败** —— moc3 的 drawable 名是 `ArtMesh50` 这类编号，与参数名毫无关系。<br>改为**几何判据**：浏览器里对每个参数设 min/max，逐 drawable 比较顶点位移 + 透明度变化 ⇒ 非零即被该参数驱动。<br>**两个补充判据（都实测踩过）**：①必须在**多姿态**下测（`idle/touch_drag3/touch_idle18/touch_idle14/home/mail`）——静止 idle 时很多部件停在画布外，只用 idle 会漏 6 个；②必须同时比**透明度**（只比位置会漏 `BondEyes` 这类纯显隐参数）。<br>实测覆盖 **3 模型 / 35 参数**（原 1 模型）：`ougen_8` 8/13、`qiershazhi_2` 22/25、`yilishabai_6` 5/5。剩 5 个（`BondEyes/BondMouth/MoveCamera/ShowStar/L2dPlusShowStar`）为特效类，暂记已知缺口 |
| 结论：改动是否全局 | 🔴 **2026-11-03 已逐项分类并实测**。**全局**：`fix_model3` 的 `Name` 规则（`for model_name in os.listdir` 遍历全部）、判定区去重改 `idx`（代码层）、`_writeDefaults` + `saveParameters` 拦截（用 `paramSets[group]`、无硬编码）、进度条/暂停/定位（无模型依赖）、`CONST_SKIP_PARAMS` 收窄（脚本层）。**仅 ougen_8**：`COSTUME_LINK` / `STATE_TOGGLES` 的配置条目。<br>实测其它两个模型全部受益：`qiershazhi_2` 判定区 26 个 `dup=[] idEqName=true`、`wdv=OK:idle6:0/skip42`、换装 15 项；`yilishabai_6` 判定区 3 个同上、`wdv=OK:idle:0/skip38`。<br>⚠️ **但产物覆盖不一致**：`Output/Live2D` 只有 3 个模型，而 `ship_l2d_map` 覆盖 111、`anim_state` 264、`costume_params` 90、`motion_chain` 3、`param_drawables` 3 ⇒ **换其它模型看时缺 motion/moc3，必须先 `rebuild_live2d_full.py --all`** |
| 动作进度条 / 暂停 | 🔴 **2026-11-03 新增**（用户需求）。动作栏加 `<input id=l2Prog>` + `<button id=l2Pause>`，支持推进显示、拖动定位、暂停/继续。<br>**进度语义**：`entry._stateTimeSeconds - entry._startTimeSeconds` / 总时长。⚠️ 时间在 **queue entry** 上，不是 `motion._currentTime`（后者实测恒 `null`，读它进度条永远 0）。<br>**三个坑**：<br>　① **初始化时机**：`initProgressBar()` 必须在 `bar.innerHTML` **之后**调用 —— 定义在前、DOM 在后，直接 IIFE 会因 `getElementById` 返回 `null` 立刻退出。<br>　② **时长**：`_endTimeSeconds` 为 -1 时退回 `motion._loopDurationSeconds`。<br>　③ **暂停（试了四版才成）**：改 `_stateTimeSeconds` 仍推进 100 → 改 `_startTimeSeconds` 仍推进 20 → 每帧推 `startTime` 仍推进 20 → **包装 `motion.doUpdateParameters`，把 `userTimeSeconds` 换成暂停时刻快照** ⇒ 实测 `frozen=true`。根因：vendor 里 `timeOffsetSeconds = userTimeSeconds - entry.getStartTime()`，而 `userTimeSeconds` 由 `queueManager.update()` 自己累加，改字段只影响下一帧算出的 offset，**无法彻底冻结**，只能在入口拦截（每 motion 只包一次，`__l2PausedWrap` 标记）。<br>实测：进度 600ms→118 / 1200ms→242 / 2400ms→495；暂停 `frozen=true`；定位 50% ⇒ `ratio=0.52`。<br>🔴 **拖动回弹（2026-11-03 补修）**：旧代码用 `!p.matches(':active')` 判断「正在拖」，但 `:active` 在 range 拖动中**不可靠**（多见于只有按下瞬间成立）⇒ ticker 每帧把 `p.value` 写回当前播放时间 ⇒ 拖到哪就弹回。改为显式 `_dragging`（`pointerdown/pointerup/pointercancel/change` 维护）+ `input` 后 200ms 锁定。实测拖到 700 ⇒ 1 秒后仍 700，松手后正常推进 |
| 待机变体切换残留（**WriteDefaultValues**） | 🔴 **2026-11-03 按正确判据重新启用**（上一版判据错、已删过一次）。用户现象：`idle8 → idle7` 残留 idle8 的**摇酒器与双手**，直接播 `idle7` 却正确。<br>**数据判据**（`.diag/find_bottle_param.py`）：`idle8` 177 条曲线 / `idle7` 398 条；idle8 有、idle7 **没有** 27 个参数，末值为 1 的开关是 `Param375/456/513/91/97` ⇒ idle7 从未表态 ⇒ 停在 idle8 的 1 ⇒ 酒瓶继续显示。**实验**（`.diag/verify_clear_test.py`）：手动清 0 并写存档后画面立刻变回口红。<br>🔴 **与上一版的关键差别**：上一版在 `CONST_SKIP_PARAMS` 把这些参数剔出导出，`idle9` 的 motion3 只有 104 条（缺这 5 条），清除就把自己的构图清掉 ⇒ 全身像。现在全量导出（`idle9` 109 条含这些参数）⇒ `paramSets['idle9']` 里**有**它们 ⇒ 清除逻辑跳过。<br>**判据**：只清「目标变体**没有任何曲线**」的参数；目标变体自己的曲线参数一个都不碰（= Unity `WriteDefaultValues` 语义）。<br>⚠️ 必须同时写 `_savedParameters`（否则 `loadParameters` 每帧复原）；`paramSets` 异步登记 ⇒ `_wdvPending` 每帧重试。<br>实测：`idle8→idle7` 无酒瓶｜手动 `idle9` 仍臀部特写（`OK:idle9:54`，109 条全保留）｜`idle9→idle5` 清 7（452 条保留）｜回归 22/22 + 印子留擦 + 呼吸层全保持。<br>🔴 **2026-11-03 第二轮：真正的坑在 `saveParameters`**。上一版只写 cur+saved，实测写入后立刻读是 0、**下一帧变回 1**。排查五层才定位（值得记）：①idle7 的 motion3 确实没有该曲线 ②队列只有 1 个 motion 且不含它 ③`paramSets['idle7']` 不含它（键格式 `mismatch=0`）④写入索引正确（`i91=13`、`_parameterIds[13]='Param91'`）⑤手动写 cur+saved 后下一帧仍回 1 ← 决定性。<br>**打桩 `_savedParameters` 的 set** 抓到 60 次写入，栈全是 `CubismModel.saveParameters → Cubism4InternalModel.update`。vendor 顺序：`motionManager.update() → saveParameters() → … → model.update() → loadParameters()` ⇒ **`saveParameters` 每帧把当前值刷进存档**，我写的存档被它覆盖。<br>**修法**：包一层 `saveParameters`，对「目标变体没有任何曲线」的参数索引（`_wdvSkipIdx`）临时换成默认值再调 orig，之后恢复当前值 ⇒ 这些参数的存档保持默认。实测 `idle8→idle7` 五个开关全归 0、画面手握口红无摇酒器｜`idle9` 仍臀部特写｜`idle9→idle5` 清 3（`494/500` 因 idle5 自身有曲线而保留，正确） |
| 判定区 `Name` 语义（**必须是 drawable 名**） | 🔴 **2026-11-03 定稿：`Name` 一律填 drawable 名**。前端的派发链是 `hitAt()` 返回 **hitArea 的 `Name`** → `ACTION_MAP[Name.toLowerCase()]` 查动作，而 `ACTION_MAP` 的键是**真源 `draw_able_name` 的小写** ⇒ **`Name` 必须等于 drawable 名**，否则点击查不到映射。<br>真源里「一个区驱动动作、另一个区驱动参数」**本来就是不同的 drawable、不同的键**，根本不会撞：<br>　`TouchDrag6` → `ACTION_MAP['touchdrag6']` = 动作 `touch_drag1`<br>　`TouchDrag1` → `ACTION_MAP['touchdrag1']` = 无 action 记录 ⇒ 前端按参数区处理<br>⚠️ **2026-11-03 曾两次改错**：先写成动作组名、后改成 `Id`，都破坏了这条链 —— `TouchDrag1` 的 Name 被写成动作组名后，点它查到了 `touch_drag1` 的动作记录 ⇒ 参数区被当成动作区 ⇒ **`touch_drag1/2/3` 三个区的效果全错**（用户实测回归）。<br>实测：`Id==Name` 全部一致、`Name` 重复 0、`touchdrag6→touch_drag1`、`touchdrag19→touch_drag3` |
| 手掌消失（`mail`） | 🔴 **2026-11-03 已定位，待确认游戏行为**。`mail` 播放中 `ArtMesh50/51/52/53/486` 的 `drawOp` 从 1 变 0，屏幕位置 `x≈0.59~0.72`、`y≈0.23~0.35`（正是用户截图红圈）。<br>穷举 582 个参数回退：`Param163` 从 1 改回 0 能恢复 2 个。`mail` 的 `Param163` 曲线是 `0 → 1（0.35~4.2s）→ 0（4.43s 起）` ⇒ 中段**故意**隐藏、结尾恢复。<br>`Param163` **不在真源 `ship_l2d` 里**（纯动作参数）。按真源这是游戏行为，但用户说游戏里手掌不消失 ⇒ 待确认是导出错还是游戏有补偿机制 |
| 判定区重复标签（真正根因） | 🔴 **2026-11-03 定位到「补全未登记 TouchDrag*」那段**（不在 `drawAreas`）。它用 `_known = Set(已登记 hitArea 的 name 小写)` 去重，却拿 **drawable id 的小写** 比对 —— `Name ≠ Id` 时键对不上：<br>　已登记 `TouchDrag3` → `Name=TouchDrag3` ⇒ `_known` 有 `touchdrag3`<br>　已登记 `TouchDrag19` → `Name=touch_drag3` ⇒ `_known` 是 `touch_drag3`<br>　循环到 id `TouchDrag19` 时 `nm='touchdrag19'` **不在** `_known` ⇒ 补进来 ⇒ 同一 drawable 登记**两次** ⇒ **两个标签**<br>这正是用户报的「`TouchDrag19` 根本不在任何画面中」——它是重复条目。<br>**修法**：去重键改为 **drawable 索引 `idx`**（同一 drawable 只能有一个互动区，与 Name 无关）。实测 `hitAreas total=44, dupNames=[]` |
| 双脚鞋联动（问题 6） | 🔴 **2026-11-03 找到真源参数**。遍历全部 582 个参数实测（`.diag/find_shoe2_param.py`）：<br>　`drawable 194/195`（**第一只鞋**）← `ShoseOff`（`=1` 时 op `1→0`）<br>　`drawable 612`（**第二只鞋**）← **`Param352`**（lo→hi 时 op `0→1`）<br>　旧值 `Param233` 实测 **不影响任何 drawable**（moved 0）<br>⇒ `COSTUME_LINK['ougen_8']['ShoseOff']` 改为 `['Param233','Param352']`（保留前者：历史取证称它驱动右脚侧 16 件，当前 moved=0 可能是姿态差异）。**真源依据**：`Param352` 在 `ship_l2d` 里没有 parameter 表项（纯动作参数），`ShoseOff` 是真源 `TouchDrag17` 绑的参数 ⇒ 「一个区同时驱动两个参数」只能在产品层成组 |
| 参数·部件面板 | 🔴 **2026-11-03 修好数据源**。此前面板的「换装」区**永远是空的**，因为三份数据文件在盘上都缺失：`costume_params.json`、`touchareas.json`、`param_drawables.json`。<br>**新增两个真源驱动脚本**：<br>　`scripts/build_costume_params.py` —— 从 `ship_l2d_map` 的 `circle`/`drag` 条目转格式（**零推断**，`param`/`range`/`smooth`/`target` 都是真源给的），并过滤「本模型没有任何曲线驱动」的无效项。产物 **90 模型 / 455 条目**（`ougen_8` 13 项：`Stock1/2`、`ShoseOff`、`Cloth1/2/3`、`BondEyes/Mouth`、`ChestMoney`、`NeckMoney`、`MoveCamera`、`ShowStar`、`L2dPlusShowStar`）。<br>　`scripts/build_param_drawables.py` —— 换装热区几何所需的「参数→drawable 索引」，从 moc3 二进制字符串池捞全部 id 后按语义 token 匹配。产物 `ougen_8` 13/13 映射成功。<br>`touchareas.json` 由既有 `l2d_touch_drawable_scan.py` + `l2d_toucharea_export.py` 两步生成（`ougen_8` drag 16 / idle 25 = 41 区）。<br>**实测换装生效**：`Cloth1/Stock1/ShoseOff/BondEyes/ShowStar` 直调后全部 `0 → 1`，`changed=true`。<br>⚠️ **两个入口的可用性要分开验收**：面板按钮直接用 `COSTUME` 表项（不依赖几何），热区点击要走 `costumeBoxes()`（依赖 `PARAM_DRAWABLES`）。`__l2CostumeById` 绕过热区、`__l2CostumeBoxes` 查几何，分两个探针。<br>**参数区改为只列有曲线驱动的参数**（用户要求删除无效项）：判据是「本模型全部动作组的曲线参数并集」，`ougen_8` 实测 582 → 580（该模型几乎全部参数都有曲线，属正常） |
| 参数语义（**Cubism 原生保持**） | 🔴 **2026-11-02 定稿：无曲线参数「什么都不做」**。删掉两套互相抵消的补偿机制：`restTick`（把「本 clip 有曲线 / 当前 idle 没曲线」的参数在 400ms 后线性拉回 **moc3 默认值**）与 `pose_keep`（把上一动作末帧值钉住）。<br>判据来自三组语义对照（`.diag/semantic_ab.py`，`touch_idle14→idle9`）：<br>　C `pose_keep` 钉值 → `ParamAngleX=-18.4 Param95=0 Param194=10` → 臀部特写 ✓<br>　B **什么都不做** → 参数**完全相同** → 臀部特写 ✓<br>　A 写 moc3 默认值 → `ParamAngleX=0 Param194=0` → 全身像 ✗<br>⇒ **B ≡ C**，`pose_keep` 只是「手工重做自然保持」，纯冗余；而 A 会破坏画面。Cubism motion 本就是叠加/保持语义。<br>铁证：`touch_idle14` 末帧 与 `idle9` 首帧 共同的 108 个参数**差值精确为 0**（制作方刻意对齐），既然已对齐就不需要任何修正。<br>⚠️ 若「判定区被甩出画布」复现，正确修法是按真源 `action_trigger_active.enable/ignore` 做状态级门控，**不是**恢复全局清零 |
| 呼吸层 | 🔴 **2026-11-02 定稿：按需启用**（原为一律关闭，见提交 `3262b12`）。原判据「74~85% 的 idle 自带 `ParamAngleX/Y/Z`+`ParamBodyAngleX`，叠加会双驱动」只覆盖多数：ougen_8 实测 13 个待机里 **12 个自带（92%）、`idle9` 一个都没有**（109 条曲线全是首尾闭合的细微摆动）⇒ 一律关闭后 idle9 无运动来源。现改为「当前待机自身缺呼吸通道时才挂标准 Cubism 参数」，实测 `breathN`：`idle9`=5，`idle`/`idle2`/`idle3`/`idle5`/`idle10`/`idle12`/`idle13` 全 0（单驱动）。<br>⚠️ 判定时机必须在 `mm.createMotion` 里（`paramSets[group]` 刚登记完那一刻）；放在 `play()`/回落的 `startMotion` 之后无效——那是 async，`createMotion` 尚未执行，`paramSets` 为空 ⇒ `breathN` 恒 0 |
| 跨状态参数保留 | 🔴 **2026-11-02 定稿：真源优先，推断兜底**。权威数据是 `ship_l2d.json` 的 **`listener_data.change`**（导出为 `state_sets: {动作名: 值}`，全库 **52 条 / 22 模型**），它显式写着「哪个动作播放时把哪个参数设成什么」：<br>　`ougen_8` 实测：`KissShow → {touch_idle12: 7, touch_idle24: 0}`、`ButtHeart1 → {touch_idle11: 12, touch_idle24: 0}`<br>　格式 `[mode, [动作名...], 值]`；mode2 出现 71 次、mode1 出现 35 次。<br>与推断表 `state_set_by_group`（按动作曲线末帧算）交叉核对：**0 处不一致**（一致 4 / 不一致 0 / 推断表缺 50）⇒ 两者吻合，但前者是游戏数据，故**真源优先、推断兜底**。<br>三个曾叠加的缺陷已实测证伪：①`abs(v)>0.5` 只钉非零 ⇒ 明确写 0 的擦印动作进不了表 ⇒ 擦不掉；②钉实时中间态 ⇒ 卡在 0.717；③`stateApply`/`stateTick` 动作播放中也每帧重申 pin ⇒ 压住动作曲线 ⇒ 擦不掉。现在只在**待机态**重申。<br>⚠️ **印子的真实参数是 `KissShow`，不是 `Param144`**（实测：改 `KissShow` 影响 12~13 个 drawable；改 `Param144`/`ButtHeart1`/`BoobHeart` 对 842 个 drawable **零影响**）。`touch_idle12` 留印（0→7）、`touch_idle24` 擦印（7→0，**唯一擦印动作**）、`touch_idle25` **根本没有该曲线**（无关） |
| 定值曲线（`m_ConstantClip`） | 🔴 **2026-11-02 定稿：**全量导出**，只排除真源表态过的状态量（`KissShow`/`ButtHeart1`）**。<br>**根因（第四轮才找到）**：此前 `CONST_SKIP_PARAMS` 排除了 `Param494/500/91/97/352/163/144` 等 9 个参数，理由是「推断出的形态开关、不该保留」。但实测值表（`.diag/verify_const_values.py`）证明它们**是各待机变体自己的构图**：<br>　`idle` → `Param494/500/91/97/352/163` 全 = **0**（全身像，该变体自己的构图）<br>　`idle9` → `Param494/500/91/97/352` 全 = **1**（臀部特写，该变体自己的构图）<br>　`idle5` → `Param494/500/144` = **1**（它自己的构图）<br>⇒ 排除它们等于**把 idle9 的构图数据删掉**（其 motion3 从 109 条掉到 104 条，恰好少这 5 条），再切过去只能得到全身像 —— 这是此前多轮「卡在全身像／臀部特写」的**真正根因**。<br>**对账闸门**：`.diag/reconcile_curves.py` 逐动作比对「源 clip 曲线数 vs 导出 motion3 曲线数」，实测 **55/55 一致、0 异常**（唯一差额 = 被排除的 KissShow/ButtHeart1）。这是该环节的长期判据，新增/重导模型都应过这道闸。<br>⚠️ 同理删除 `_writeDefaults`：它清掉的正是各变体的构图参数（idle9 的定值本来就该是 1）。**全量导出后，每个变体靠自己 109~580 条曲线就能产出正确画面，不需要任何清除或继承。**实测手动切 `idle9` = 臀部特写（5 个开关全 1，与合法回落路径完全一致）；手动切 `idle5` = 它自己的独立构图 |
| 资产层真为空的 clip | 7（*_3 的 effect、wuqi_3 的 idle11 等），已从 model3 引用剔除 |
| 贴图索引顺序闸门 | **269/269 升序**（`scripts/diag/l2d_texorder_check.py`，退出码即判据；2026-09-26 修掉 5 个乱序，见 §40） |
| 贴图完整性对账 | **269/269 全绿**：源 bundle `Texture2D` 清单 vs 磁盘 PNG，missing 0 / extra 0 / 非 `texture_%02d` 命名 0（`scripts/diag/l2d_tex_completeness.py`）。⚠️ 其中 **51/269 源枚举序 ≠ 编号序**，全靠 `fix_model3.py` 归一化兜住——该步骤是承重的，不可省 |
| 目视覆盖（Live2D 画面） | **26/269**，按 `(moc3 版本 × 贴图数)` 15 桶**全覆盖**、零新增破损；⚠️ 只覆盖"贴图绑定"这一类，其余 243 个未目视 |
> **2026-09-21 根因重建**：旧产物 5037/8154 条是 `"Curves": []` 空壳、其余曲线名全部错位（按位置猜），现按 `genericBindings[i].path == crc32("Parameters/<名>")` 权威映射重建。见 §17。
已知限制：StreamedClip 未完全逆向；HitAreas 用 moc3 `Touch<X>` drawable 而非官方 `CubismRaycastable` 真点击区（**2026-09-22 §6.11 修后全部 269 模型均带真实 HitAreas**，仅 `z46_3` Special 框嵌 Body 属模型自带歧义）；0.226% 绑定（疑 Drawable 颜色）运行时无对应 target，跳过。
> **网页交互层状态（2026-09-23 §6.12 + §21）**：点击命中已修「四边形包含 + V/P 坐标系换算」，idle 循环已交回运行时（前端零定时器），动作切换恢复交叉淡化，运行时自加的假呼吸层已关闭，另有判定区可视化与参数·部件检查器；改前端前**必读 WF-16**（六条硬规则 + 回归六件套）。
> ✅ 四条已闭环事故注记（判定区幽灵标签 **§51**｜语音被掐 **§41**｜代理指标假绿灯 **§40**｜全量重导覆写事故 **§25**）已外迁 A15 段；目视覆盖 26/269 见上表同一行，不重复。
> ▸ **状态切换交互（§132）、状态开关四联修（§135）、残留复位竞态（§133）、ConstantClip 定值段换入（§134）** 四条已闭环取证已逐字外迁：`docs/archive/PROJECT_STATUS_state-toggles_2026-10.md`（原第 82、83、85、86 行）。
 > ▸ **动作完整性与目视（2026-10-20）**：5 样本动作**全量**对账通过（源 clip=磁盘=model3 引用=空曲线 0：ougen_8 55 / antu_2 104 / aersasi_2 28 / aersasi_3 82 / qiershazhi_2 36，共 305 组）。Live2D 面板新增**「▶ 全部」顺序播放按钮**（从当前组逐个播完，每组 6s，pill 显示 `组名 [i/N]`；再点/手动选/切皮肤即停）——目视验收入口。
| 真源覆盖度（**类矩阵**，2026-11-04） | ✅ **建成「真源类矩阵」工具体系**，不再逐个破译。三步：<br>　① `truth_class_matrix.py` —— 264 模型 × **29 个 Unity 组件类**的全库实例矩阵（`.diag/truth_class_matrix.json`）<br>　② `truth_missing_dump3.py` —— 未提取类「是否真有**载荷**数据」（**三对照**：阴性 `CubismPartColorsEditor`→PTR_ONLY ✅、阳性 `CubismLookParameter`→HAS_DATA ✅、阳性 `CubismMaskTexture`→HAS_DATA ✅）<br>　③ `truth_product_diff.py` —— 真源→产物差集总表（每类必须落到某档，不允许「不知道」）<br>**29 类摊账结果**：DONE **13** / ★HAS_DATA 可提取 **2**（`CubismMaskTexture` 12 模型逐模型变化、`CubismEyeBlinkController` 39 模型常量 `BlendMode=2`）/ GAP_ASSET 资产无载荷 **3** / CONSTANT 无需提取 **6** / RUNTIME_ONLY 资产无 **5**<br>⇒ **真源提取侧只剩 2 项真工作**。详见 `docs/TRUTH_COVERAGE_AND_GLOBALITY_2026-11-04.md` |
| 三个「未提取」类已查到底（2026-11-04） | ✅ **`CubismExpressionController` / `CubismFadeController` / `CubismMaskController` 的载荷不在资产里**。双重确认（`truth_pptr_resolve.py` + `truth_object_census.py`）：`baerdimo_5` 总对象 3384 个，有这三个控制器，但**没有任何 `*List` / ScriptableObject 载荷对象**，TextAsset 只有 1 个（= physics3，已导出）；三个 PPtr **全是 `{m_FileID:0, m_PathID:0}` 空引用**，且 `read_typetree()` 与 `read()` 两种读法一致 ⇒ 结论可靠。<br>⇒ 表情 / 淡入淡出 / 遮罩在 web 端**无法真源还原**，记已知缺口、闸门放行。**不要再怀疑「是不是我们漏提取」** |
| 闸门判据修正（2026-11-04） | 🔴 **`M01.a` 原判据「每个模型都必须有 look」是假红灯**。唯一 FAIL 的 `ailunsamuna_3` 按「单模型问题必是真源端问题」查到底：源包 `CubismLookParameter=0`、兄弟类 `CubismLookController=0`、moc3 **连依赖参数 `ParamAngleX/Y` / `ParamBodyAngleX` / `ParamEyeBallX` 都不存在** ⇒ **资产里本来就没有跟随功能**。<br>真源覆盖率是 **263/264** 不是 264/264。新判据 = **「产物有 look 的模型集合 == 源包 `CubismLookParameter` 覆盖的模型集合」**，两边都从数据算、零模型名硬编码。<br>闸门由 **11 PASS / 2 FAIL → 12 PASS / 1 FAIL**（余下 `DATA.pdraw` 是全量探针未跑完，属数据采集非判据问题） |
| 单模型问题的真源根源（2026-11-04） | 🔴 **`ship_l2d.json` 只覆盖 106/264 = 40.2% 的模型**（按权威脚本 `build_ship_l2d_map.py` 的 `painting` 映射口径），**158 个模型没有任何真源配置**。<br>⇒ 历史 8 个「单模型问题」（§163/§192/§193/§199/§200/§174/§202/T3）里有 6 个的解法是「**穷举该模型全部参数/drawable**」而非「从真源表读到配置」——这正是配置表没覆盖的症状。<br>`ougen_8` 恰好是**有配置**的模型，所以它的历史问题最多（只有它做过大量真源对照实验）。<br>⚠️ 口径教训：覆盖率先被我算成 111/264，因为我拿 `skin_template` 的 `id` 去对，**权威映射是 `painting` 字段**。覆盖率数字必须用项目权威脚本口径 |
| 产品代码硬编码审计（2026-11-04） | ✅ `globality_audit.py` 实测：全库 **653 处硬编码模型名**，但**只有 6 处在产品代码**（`gallery_src/index.html`，全是 `ougen_8`/`aersasi_2`），其余 647 处都在 `scripts/diag/` 一次性探针里（探针本就该指定模型，不算债）。<br>6 处里 2 处有真源依据（§193 `Param352`、§174 `Param373`），是**配置表不是补丁**；另 4 处是 `COSTUME_LINK` 配置项。<br>⇒ **产品层没有「只对单模型生效」的逻辑债**，全局性较好 |
| Groups 真源化（**P1，2026-11-04**） | ✅ **修掉一个全局性缺陷：口型参数猜错了 10 个模型**。`fix_model3.py` 生成 model3 `Groups` 一直是**按 Cubism 通用约定猜**（moc3 里搜 `ParamEyeLOpen`/`ParamEyeROpen`/`ParamMouthOpenY`），全量核对后实测：<br>　· `LipSync` 有 **10 个模型**接错参数：`bola_2`→`MouthOpen`、`yilishabai_6`→`ParamELMouthOpenAuto`、`chuixue_3`→`ParamMouthOpenY1`、`huonululu_5`→`ParamMouthKaiBiwawa`、`nengdai_2`→`zidongkoukaibi`、`xukufu_2`→`ParamZ22`、`chuyue_2`→`ParamMouthOpenYSD`、`kalangshitade_2`→`ParamMouthOpenAuto`、`kewei_6`→`ParamMouthForm2`、`ougen_5`→`ParamMouthForm`+`ParamMouthOpenY`（其中 4 个我们**完全没建组** ⇒ 嘴根本不动）<br>　· `EyeBlink` 有 1 个模型漏参数：`chicheng_5` 真源 4 个（含 `Param186`/`Param197`），我们只有 2 个<br>**真源**：`CubismEyeBlinkParameter`/`CubismMouthParameter` 是纯标记组件（组件自身 `m_Name` 为空），**宿主 GameObject 名就是参数名**（与 `CubismRaycastable` 完全同构）。新增 `scripts/extract_group_truth.py` → `.diag/group_truth.json`（174 模型：EyeBlink 39 / LipSync 155）。<br>**R1 双读数**：`SAME 163 / DIFF 11 / NO_TRUTH 90` → 修复后 `SAME 174 / DIFF 0`，漂移检查 **0 处**。`NO_TRUTH` 的 90 个仍走 moc3 探测回退（实测 86 个有 EyeBlink / 84 个有 LipSync，**未被误清**）。<br>⚠️ 回退有依据：225 个无标记组件的模型里 **218 个的 moc3 确有** `ParamEyeLOpen`/`ParamEyeROpen` ⇒ 组件只是 Unity 编排层，web 端无此层、有参数就能生效。<br>`CubismMaskTexture`（12 模型）**决定不导出**：`_size=2048`/`_subdivisions` 是 Unity RenderTexture 分块参数，web vendor 走 pixi masking（`CubismClippingManager`），不消费这些值 ⇒ 导出了也没有消费方 |<br>⚠️ 口径：SOURCE_OF_TRUTH B 类表本轮同步纠正三处过时数字（CubismRaycastable **4491 区/264 模型**（旧记 4345/262）、PartColorsEditor **30389 实例/257 模型**（旧记 310/模型）、补回被误删的 CubismPhysicsController 行） |
| `ship_l2d` 覆盖率定案（**2026-11-04**） | ✅ **之前的「106/264 = 40.2%」是错口径，正确是 111/133 = 83.5%**。判据来自 `ship_skin_template.ship_l2d_id`（列表，`ship_l2d` 表的外键）：<br>　· **A 完整覆盖 106** / **D 部分覆盖 5**（缺 7 行）/ **B 真缺口 22** / **C 游戏本来不要 131**<br>　· 分母必须是「游戏要求数 133」，不是「我们的资产数 264」——C 类 131 个里有 96 个**有 Live2D 动画但没有 `ship_l2d_id`**，游戏里它们只有动画、没有互动区，属正常设计<br>**22 个真缺口的性质**（`coverage_gap_nature.py`）：全部是「**整个 skin 组从未采集**」，与已有 113 组**零重叠**；`coverage_pattern.py` 进一步证明 **20/22 落在已有组号的空隙里** ⇒ 是**随机漏采**，不是新角色滞后<br>**来源已查明**：本机 `sharecfgdata/` **没有** `ship_l2d` 这张表（`azdata_version.json` 的 files 清单也没登记它）⇒ 它是社区快照；优先目录扫 121 个 bundle **0 命中** `action_trigger_active`/`draw_able_name` ⇒ 客户端资产里没有<br>⇒ 补齐 22 个**五条路已全部走死**（终局核查 `coverage_verdict.py`）：①`sharecfgdata` 32 个文件里无此表 ②全盘 **37754 个包**搜 `action_trigger_active` **0 命中** ③md 字符串池 `ship_l2d`/`draw_able_name` 全 `rel=None` ④`ship_skin_template` 62 字段只有外键无本体 ⑤A/B 类字段结构完全相同 ⇒ `ship_l2d` 是**纯数据表，不在客户端资产也不在代码里**（服务端下发，客户端用 Newtonsoft.Json 反序列化）。<br>**处置：记为 KNOWN_GAP 不投入修复**。影响面：这 22 个模型**动作可正常播放**（`l2d_animations` 完整），只是「点哪里播什么」缺失。补齐只能等社区快照更新或客户端抓包。详见 `docs/SHIP_L2D_COVERAGE_2026-11-04.md` |
| 表情真源（**2026-11-04 新发现**） | ✅ **`CubismExpressionController` 的「GAP_ASSET」结论要改**：载荷不在 bundle 里，但真源一直在**配置表**里，此前从未打开 `D:\AzurLaneData\CN\ShareCfg`（**592 张表**）这个目录。<br>**`ship_skin_expression.json`（2.35 MB / 1965 键）**＝「什么状态用第几号表情」：`{"Chicheng_4": {"battle":"2", "headtouch":"4", "home":"5", "feeling1":"1", "main_1":"3", ...}}`，**199/264 个模型直接命中**。<br>**`ship_skin_expression_ex.json`（368 KB / 385 键）**＝带条件的表情序列（`[[1100, "3||4"]]`）。<br>⇒ 表情是这个月的真缺口之一，**真源已到手**，可直接接。 |
| **闸门全绿（2026-11-04）** | ✅ **13 PASS / 0 FAIL（首次全绿）**。`DATA.pdraw` 的假红已修。<br>**判据修正**：原 `want = n_models (264)`，但 `param_drawables` 只为**有换装条目的模型**服务（换装热区几何 = 参数→drawable 索引），没有换装条目的模型**没有消费方**。实测 `costume_params` 85 个，其中 `lafei` 无产物 ⇒ 真实可达上限 = **84**。新判据 `n_costume` = costume_params ∩ 有产物 = 84，容许 ≥95%。<br>**反向验证**（防假绿灯）：把产物降到 3 个模型 ⇒ 闸门立刻 `3 个 / 应≥84` FAIL ⇒ 判据有区分力。<br>**产物**：`param_drawables.json` **5239.8 KB / 84 模型**（全量探针跑完 84/84）。<br>⚠️ **同日第二处「分母用错」**：`ship_l2d` 覆盖率用 264（应 133）、`param_drawables` 用 264（应 84）—— 两处同源错误，已在 `TROUBLESHOOTING.md §210` 记录判据纪律 |
| 表情贴图（**paintingface，2026-11-04 首次提取**） | ✅ **`paintingface/` 2261 个 bundle 一直没提取过**，`Output/Paintingface` 此前从不存在。本轮跑 `extract_paintingface.py`：**13959 张 PNG / 1433 MB / 25.7s / 0 失败**（8 进程）；`gen_face_mapping.py` → `paintingface_mapping.json` **2261 条**（2212 有底图 + 49 仅表情）。<br>**与 `ship_skin_expression.json` 的对接已验证**：状态→编号→贴图，`abeikelongbi_3` 的 `battle→4 → abeikelongbi_3_4.png` ✅。判据「expression 用到的编号 ⊆ PNG 编号」实测 **1858 个模型全部覆盖，缺号 0**。<br>⚠️ **边界**：这是**立绘换脸**不是 Live2D 表情。实证 `paintingface/aersasi_2` = 16 张 646×466（名 "2","7","9","11"），而 `live2d/aersasi_2` = 2 张 4096×4096 + 2048×2048（名 texture_00/01）——尺寸差 6~8 倍、命名不同 ⇒ 两套独立机制。<br>⚠️ **教训**：找真源前先扫项目已有提取脚本。我为找 `.exp3` 扫了 live2d 264 包 + char 3281 包 + il2cpp 字符串池，却漏了 `scripts/extract_paintingface.py` 这个早就在仓库里的入口 |
| 表情问题**封案**（2026-11-04） | ✅ **「Live2D 表情缺 `.exp3`」是问题建模错了**。三条判据全部成立：<br>　① 编号 ⊆ paintingface 贴图：可比对 **1858** 模型，**超出 0**（1812 恰好相等） ⇒ 编号就是贴图索引<br>　② Live2D 无独立表情定义：`ExpressionsList` **0/156** 非空，`CurrentExpressionIndex` **全 -1**<br>　③ 编号不约束 motion：同编号 1 号的 `login` 与 `main_1` 表情参数末值**不同**<br>**正面证据**：`main_1.motion3.json` 里 `ParamEyeSmileL 0→9.4`、`ParamMouthForm -1→9.4`；全库 **263/264 (99.6%)** 模型的 motion 含表情参数（`ParamMouthForm` 7698 次、`ParamEyeLSmile` 7191 次）。<br>⇒ **Live2D 表情由各 motion 自带的参数曲线实现**，不按编号查表、不需要 `.exp3`。资产里没有 `.exp3` 不是缺口，是**游戏没给 Live2D 配表情，它不需要配**。<br>⚠️ 顺带修一个读法 bug：`motion3.json` 的 `Target` 是**类别**（"Parameter"/"PartOpacity"），**参数名在 `Id`** 里。读错键会让 244 条曲线只认出 2 个"参数" ⇒ 表情参数为 0 的**假阴性**。详见 `TROUBLESHOOTING.md §212` |
| 点击时长判据（**B 阶段，2026-11-04**） | ✅ **接入真源 `live2ddrag.lua:1413-1414` 的「时长 < 0.5s」判据**。真源原文：`slot1 = |up-down| < 30 and |up-down| < 30`；`slot2 = upTime-downTime < 0.5`；两条**同时**成立才算点击。<br>**本页改前**：`const isDrag = moved >= 6` —— 只有位移阈值，**完全没有记录按下时长** ⇒ 「按住 3 秒不动」与「快速点一下」被判成同一件事。<br>**改动**：新增 `downAt`（onDown 记录 / onUp+onCancel 复位）；判据改 `isClick = moved<6 && heldMs<500`；新增探针出口 `window.__l2ClickRule`。<br>**验收四点全过**：快速点 50ms(heldMs=64.8,true)｜长按 600ms(619.2,false)｜边界 450ms(470.6,true)｜边界 550ms(577.7,false)。<br>⚠️ **未同时把 6px 改成 30px**：6px 是 2026-10-28 已验收值（配合「按下定命中」）；且分屏线是窄带型互动区，30px 会让它被误判成点击、吞掉拖动 ⇒ 需单独确认后再改。<br>⚠️ 验收坑：`onUp` 的 `if(downFired){return}` 分支（`down:1` 区按下即播）会让首轮 `__l2ClickRule` 不更新 ⇒ 每轮须先做**预热点击**。详见 `TROUBLESHOOTING.md §213` |
| C 阶段（**Lua 机制全读通**，2026-11-04） | ✅ **全量拉取 Lua（`sparse-checkout disable`：293 → 235530 个 .lua）后，机制链只剩 C# 内部算法一环读不到**。<br>**新证据 1｜注册顺序即优先级**：`live2d.lua:481-530` 的 `dragParts` 是**去重的有序数组**，标准三区（Head/Body/Special）**永远排最前**，其后按 `shipL2dId` 顺序追加；`GetDragPart()` 返回 1-based 下标，C# 用 `dragParts[idx]` 反查（`:594`）⇒ **数组顺序 = 命中优先次序**。<br>**新证据 2｜`getDragEnable` 只有一条筛选**（`:993-999`）：仅「商店预览 + `shop_action=0`」不注册，其余全注册。与 `IsTouchAble()` 恒 `return true`（`live2ddrag.lua:1269`）同一个模式 —— **游戏几乎不筛选，交给 Unity 层**。<br>**新证据 3｜两个模式共用判据**：`live2dpainting.lua:616-635` 的 `onPointDown` 与 `live2d.lua:585-604` **逐字相同**，都依赖 `Live2dChar.GetDragPart()`，**没有第二套实现可对照**。<br>**读不到的只有一环**：`GetDragPart()` 内部算法 —— 需 `libil2cpp.so`，全盘搜索 **0 个**，两个社区仓库（AzurLaneData / AzurLaneLuaScripts）也只有 JSON + Lua。详见 `TROUBLESHOOTING.md §215` |
| D 阶段（**参数推进多源 OR**，2026-11-04） | ✅ **纠正一个我差点犯的错**：初看 `updateParameterUpdateFlag`（`live2ddrag.lua:631-665`）以为是「按 `actionTrigger.type` 的单一白名单」，按此统计会有 **523 行（20.9%）**被判不推进参数，其中 **216 行配了 `parameter+smooth+revert`** ⇒ 「配了平滑但永不生效」不合理 ⇒ **读法错了**。<br>**真相**：`stepParameter`（`:608-622`）里 flag 被**多个函数重复置位** —— `updateGyro`(:775) / `updateDrag`(:711) / `updateCircleDrag`(:731) / `updateReactValue`(:800) 各自有 early return，`updateParameterValue`(:820) **只在这一处消费** ⇒ **flag = 多源 OR**，那 216 行由拖动/反应路径驱动，与 type 无关。<br>**⇒「按 type 收紧」明确不做**（会破坏 216 行正在工作的配置）。<br>**10 项机制对照**（`d_impact_audit.py`）：8 项已实现✅；死区 `|Δ|<0.05` ⚠️ 可加；圆形拖拽 `offset_circle` ❌ **覆盖率 1/2505 = 0.04%，不做**。<br>⚠️ **方法论第三次同类**：A（tips 0.8%）和 D（circle 0.04%）都是被**覆盖率统计**拦住的 —— **凡「按某个真源字段收紧行为」的改动，先算覆盖率，低于 10% 不动**。详见 `TROUBLESHOOTING.md §216` |
| C 阶段（**✅ 完成：拿到 libil2cpp.so 并反汇编证死**，2026-11-04） | **从 MuMu 模拟器拉到了 so**：实例 `Azurl(请勿改名)` → `adb connect 127.0.0.1:16384` → `pm path` 得 base.apk(1.98GB) → APK 内有 **三个架构**的 `libil2cpp.so`，取 `x86_64`（**121,950,296 字节**）。<br>⚠️ **游戏数据目录没有 so**（只有 Metadata/Resources/unity.ver）——之前「本机缺 so」不是漏拷，是**那目录本来就不放**。<br>**Il2CppDumper v6.7.46** 跑通：`CodeRegistration=6c722f0`、`MetadataRegistration=6f27c80`，产物 `dump.cs` 42MB / `script.json` 122MB / `il2cpp.h` 108.7MB；`08_disasm_method.py` 解出 **136,666 个方法**。<br>**`GetDragPart()`（VA 0x3B83482）完整还原**：`Input.mousePosition → Camera.ScreenPointToRay(tgtCamera@0x88) → CubismRaycaster.Raycast(raycaster@0x98) → 遍历 hitResults@0xd0 → DragParts@0xb8.FindIndex(name) → **取最大下标 +1（1-based）**`。`lambda = String.op_Equality`。<br>**⇒ 三个决定性结论**：① 命中是**相机射线 + mesh 3D 求交**，不是几何求交（这解释了今天所有几何判据为何都错）；② 多命中时 **下标最大者胜（确定性）**，不是随机+`_lastHit`；③ 优先级方向上**后注册者胜**（§215 方向对但服务对象写反）。<br>**可见性链路也闭合**：`Flags bit0=IsVisible`（`HasIsVisibleFlag = and al,1`）→ `OnDrawableVisiblityDidChange` 置 bit16/bit24 → `MeshRenderer.enabled = DidBecomeVisible` → `Raycast` 的 `if(!enabled) continue`。**⇒ web 侧等价物就是 `drawable.visible`**。<br>⚠️ **唯一未验证**：`Touch*` 标记件在游戏里 `IsVisible` 的真值（需 native 侧或运行时实测）。详见 `TROUBLESHOOTING.md §217–§220` |
| A 阶段（**vis 真值已测**，2026-11-04） | ✅ **`getDrawableDynamicFlagIsVisible` 是独立逻辑标志，可作可点判据**。两模型交叉验证（`ougen_8` / `qiershazhi_2`），四判据：<br>**① vis 随动作变化** ✅ `ougen_8`：`login` 变化 0 个 / `main_1` 2 个 / `idle3` **11 个** / `touch_idle2` **13 个** / `touch_drag1` **14 个**（`TouchIdle1/Head/Special/Body` 全部 True→False）。静止 10 个 ↔ 播放 5~14 个。<br>**② vis 与 opacity 完全同步** ✅ 两模型均 **0 处不一致**。<br>**③ vis 与几何无关** ❌ V1 不成立：`TouchDrag20` vis=true 但在画布外（`x[-410.2,-408.7]`）—— 双向反例。<br>**④ vis ≠ 退化框** ❌ V2 不成立：`TouchIdle7` vis=false 但 `w×h=3.21×3.22` 且在画布内；`qiershazhi_2` 的 vis=false 区尺寸有 **12.30×15.73 / 5.41×19.60** 等大尺寸。<br>**⇒ 关键修正**：§C4 那次「44→10」**数字是对的**，我判定「过滤过头」并回滚**是错的**。真正错误是**时效性**：`geomOf` 有缓存，而游戏是每帧 `OnDrawableVisiblityDidChange` 驱动 `enabled` ⇒ 必须当帧实时读。<br>⚠️ **改前必须对齐**：直接加此判据会让可用区 44→10（用户可见显著变化），需确认这 10 个就是静止态该可点的全部。详见 `TROUBLESHOOTING.md §221` |
| A+B 落地（**可点区实时随动作变化**，2026-11-04） | ✅ **用户两句裁定决定了实现形态**：① 「判定区在某些动作中可以点击，在另一些动作中无法点击，**由游戏数据决定**」；② 「静止态 vis=true 的 10 个只会出现在 idle 特定参数，只留这一个动作的判定区肯定不对，其它动作有其它动作的判定区」⇒ **② 否证了「用静止态快照过滤」**。<br>**改动三处**：① `hitAll` 加 `visOf()` 当帧筛选（**不进 `geomOf`** —— 那里会缓存，而 vis 每帧变）；② `hitAt` 从「随机+`_lastHit`」换成真源的**最大下标者胜**（`GetDragPart` 的 `cmovg`，§217）；③ 探针 `__L2_HITUSE` 同步含 vis，新增 `__L2_HITGEOM`（纯几何层）。<br>**验收六条全过**：W1 加载✅／**W2 随动作变化✅**（9 快照 6 种不同集合）／**W4 静止≠播放✅**／**W5 最大下标胜✅**（3\/3，候选 `[Body,Drag15,Drag17]` → 选 `Drag17`）／W6 GEOM 恒 44✅。<br>实测集合：静止 **10** / `main_1` **12**(+Drag16,+Idle7) / `idle3` **5** / `touch_idle2` **7** / `touch_drag1` **12** / `touch_drag3` **8**(+Drag6\/7\/18\/19, -Body\/Head\/Special)。<br>⚠️ **已知近似**：命中几何（顶点 vs 相机射线）、优先级数值（drawable idx vs `DragParts` 下标，**单调等价**）——**可见性这一环已等价**。详见 `TROUBLESHOOTING.md §222` |
| 参数机制（**blendMode 已接入 + 自造物已分级**，2026-11-04） | ✅ **游戏是「两阶段收集 + BlendToValue」，不是「谁最后写谁赢」**（§223 反汇编证死）：`AddParameterValue(name,value,uv3[mode])` 只写 `_CustomParameterDic` → `LateUpdate` 遍历字典 → `BlendToValue(param,mode,value,weight)`。三语义：`Override Value=value` / `Additive Value+=value*weight` / `Multiply Value*=((value-1)*weight+1)`。<br>**真源 `mode` 映射**（`live2d.lua:85` **1-based Lua 数组，错一位的坑**）：`mode=1→Override` 2308 条 / `mode=2→Additive` 194 条 / `mode=3→Multiply` 0 条 ⇒ **我们原来错在 7.8%，92.2% 恰好是对的**。<br>**已接入三处**：`ensureStateToggles`（circle→STOGS 带 blend）/ `stateApply` 三处 put / `onMove` 的 drag 写入按 `c.mode` 分派。<br>**验收**：映射实测 `1→0 / 2→1 / 3→2`✅；待机态采样 **12/12 条 put 全带 blend**✅；`Override(1)`→1.0 再 `Additive(+1)`→2.0 差 1.0✅；影响面 circle 类 **16 变 / 222 不变**。<br>⚠️ **更正 §225 的错误判断**：我曾说「`paramExec` 执行不到、可能从未运行」——**那是探针读太早**（`bisect_exit.py` 22 个探针全部存在）。另一原因是 `stateApply` 在 `inAction` 时**按设计跳过**写入（刚进页面正播 `login`），待机态采样即正常。<br>⚠️ **自造物分级的关键教训**：`_writeDefaults` 看似自造，但有 **A/B 实测依据**（不清差 82.20% / 清后差 9.86%）⇒ **「自造」≠「可删」**；`pose_keep` 才是已证冗余（B≡C）。<br>**仍未做**：`weight` 真实来源（需读 `LateUpdate` 完整汇编）、drag 类 194 条 `mode=2` 的运行时实测。详见 `TROUBLESHOOTING.md §223-§226` |
| 「参数保留」闭环（**跨会话持久化已实现**，2026-11-04） | ✅ **真因不是 weight/夹紧/Additive，是 `PlayerPrefs` 跨会话持久化**。三条路逐一封死：① `weight` 恒 `1.0`（常量 `0x12DCC98`，`LateUpdate` 两处 `BlendToValue` 同源）；② 夹紧存在但 **cubism core 自己已做**（实测写 `hi+100`→拉回 `hi`）；③ `Additive` 初始化在真源里 **0 实例**（`start_value` 非零仅 **4/2505**，且这 4 条 `mode` 全是 `1`）。<br>**真源机制**（`live2ddrag.lua:1447-1482` + `live2dconst.lua:27-53`）：`revert==-1` 且 `save_parameter!=-1` ⇒ `PlayerPrefs.SetFloat("l2d_drag_{id}_{skinId}_{shipId}_target", targetValue)`，下次进来 `loadData()` 读回 `setParameterValue(saved)`。<br>**已实现并验收四条全过**（`persist_real.py`）：Q1 可持久化 26/52 条✅ / Q2 写入 `2.5`✅ / **Q3 读回 `applied=1`✅** / **Q4 值正确 `cur=2.5`==期望✅**。<br>**这解决了「某些动作因输入参数不同而播有差异」**：玩家拖过的值存盘 → 下次读回 → 起点不同 → 表现不同。我们之前完全没有这层 ⇒ 每次刷新都从默认值开始 ⇒ 永远复现不出游戏表现。<br>⚠️ **三个真实坑**：① **强杀 Chrome ⇒ localStorage 不落盘**（无 `.ldb`），必须用 CDP `Browser.close` 优雅关闭；② `shipId` 是**字符串** `"qiershazhi"` 不是数字（硬编码 `0` 导致键名不匹配）；③ 大段替换删掉了 `const commit=(core)=>{` ⇒ 括号失衡 ⇒ `SyntaxError` ⇒ 整个 `renderLive2D` 不执行（探针全 `undefined`）⇒ 用 `check_js_balance.py` 逐 `<script>` 块统计（跳过注释/字符串）确认修复。<br>**未接**：`action_index` / `relation` 持久化（覆盖率低）、`save_parameter` 字段导出（当前按缺失=允许，与真源默认一致）。详见 `TROUBLESHOOTING.md §227-§231` |
| **「参数状态决定播哪个动作」已实现**（2026-11-04） | ✅ **这是设计机制，不是 bug**（用户指出）。真源 `live2ddrag.lua` 的 `updateTrigger` 三类：<br>**type=11 `DRAG_CLICK_RANGE`（29 条）**：`:1028-1044`，`slot7=slot4`，`slot4=actionTrigger.num` ⇒ **区间是 `num` 数组不是 `range`**（我第一版错用 `range`，实测数据纠正）；`if lo<=cur && cur<hi then 播`。<br>**type=9 `DRAG_CLICK_PARAMETER`（12 条）**：`:1119-1136`，`|cur-want|<=0.05` 才播。<br>**type=1 `DRAG_TIME_ACTION`（74 条）**：`:1006-1021`，`|cur-num| < |num|*0.25` 且持续 `time` 秒（本实现按点击那一刻一次性判定）。<br>**type=10 的 `parameter_range`（4 条）**：`:1147-1159`，区间决定播哪个。<br>**两个实现缺口都已修**：① `ACTION_MAP` 用对象覆盖 ⇒ **同一 draw 多条只剩最后一条**（`action` 类 1771 个 draw 里 **48 个有重复**，正是参数敏感载体）⇒ 改成数组；② `actionFor` 里 `else{return rec}` 让**无条件条目抢先**（实测候选 `[type:10, type:11×2]`，参数 7/2/15 全返回第一条）⇒ 改成**两趟遍历**（先查条件条目，无条件条目兜底）。<br>**验收**：`__l2ActionCands` 返回 **3 条**✅；`__l2ActionFor` **参数 7→`touch_idle8`**、**参数 2→`touch_drag9`** ⇒ **两个不同动作**✅（参数 15 由 `type=10` 无条件条目兜底，合理）。<br>**覆盖率约 6%**（74+12+29+19+4 ≈ 149/2505）—— 这正是「某些动作因输入参数不同而有差异」的全部载体。<br>⚠️ **测试方法的坑**：第一版用 `dispatchEvent` 模拟点击，但 `__L2_SCREENOF` 返回 `null` ⇒ 落在 `wrap-center` ⇒ 命中错区（`touch_drag16`/`touch_drag4`）⇒ 测的不是目标。改测产品自己的 `actionFor`（新增 `__l2ActionFor`/`__l2ActionCands` 出口），符合 §27「探针不许复算几何」规则。详见 `TROUBLESHOOTING.md §232` |
| **机制矩阵 + `type=104` 延时联动**（2026-11-04） | ✅ 按用户要求**先摆全局账再批量做**：`mechanism_matrix.py` 给出 **34 个真源字段 × 前端实现 × 覆盖率** ⇒ **✅DONE 20 / ⚠️PARTIAL 6 / ❌MISSING 5 / N/A 3**。<br>**⚠️ 发现导出脚本一处错误结论**：原注释写「`type=104` 与 `fallback_idle` **36/36 完全一致** ⇒ 已被覆盖，不单独接」。实测复核 **`0/36`** —— `fallback_idle` 在这 36 行全部为 `None`，且两字段语义完全不同 ⇒ **是独立机制**。<br>**真源**（`live2ddrag.lua:857-879` 的 `relation_type_idle`）：三条件同时成立 ⇒ 写参数：① 正在播的动作 == 本组 `srcAction`；② 当前待机号 == `data.idle`；③ 从播完那刻已过 `data.time` 秒。<br>**数据实证**（`feiteliedadi_3` 9 行 × 4 项 = 36）：`TouchDrag1→touch_idle1→idle4/time=1`、`TouchDrag2→touch_idle2→idle0/time=1`、`TouchDrag4→touch_idle4→idle3/time=0` … 每组目标值不同。<br>**已实现**：导出为 `relation.delayed`（9 条）；前端**按组处理**（每组记住自己的 `srcAction`，`active`/`t0` 各自独立），两态机 + 边沿起算 + 待机号匹配 + 8s 窗口用完即弃。<br>**两次 bug 修正**：① `active` 只置位不复位（漏了真源 `else`）⇒ 第二次永不触发；② `_playing` 时无条件 `active=true` ⇒ **任何动作都算触发源**（`touch_idle4` 误触发 `TouchDrag1` 的 `idle=4` 组）⇒ 改为按组、只在本组 `srcAction` 播放时激活。<br>**最终验收**（逐帧读内部状态）：播 `touch_idle2` → 本组 `active=True` → 播完 `t0=12262.5` 起算 → 落 `idle` 后写入 **`d15=1 d16=0 d17=0 d18=0`**，与真源期望一致 ✅。<br>⚠️ 先前一次「F2 失败」是**测试时序问题**（只等 2.5s，不够「动作播完 + time 秒」）—— 产品无 bug，是仪器等待不够。详见 `TROUBLESHOOTING.md §233-§234` |
| **WF-16 回归（抓到 2 个我引入的回归）**（2026-11-04） | ✅ 按用户要求先跑回归再继续。**最终：1✅ 2✅ 3✅ 4✅ / 6❌（既存）**。<br>**回归 1（我引入）**：`__L2_HITUSE` 被我改成「几何+vis」⇒ `usableN` **67→35**；而检查器判据是 `labels == __L2_HITSHOW()`（`HITSHOW` 用 `geomOf+inView`，不含 vis）⇒ 基准不再同源 ⇒ 红。**修法**：恢复 `__L2_HITUSE` 为纯几何，**新增** `__L2_HITLIVE`（含 vis）。产品判定仍用 vis（A+B 成果保留），但**探针出口分层不混用**。<br>**回归 2（判据过时，非产品缺陷）**：`panel.secBad` 报「部件 185 声明185 实际136」。查证是**有意过滤**（只列挂了 drawable 的部件，2026-10-29 用户反馈「拖部件没反应」后改的，`ougen_8` 的 `Part406` 挂 0 个 drawable）⇒ 差值 49 是空部件。**修判据**：部件段允许「实际≤声明」，只有「多列」或「参数/换装段不等」才判红。<br>**交互五项假失败**：`interact_verify.py` 的 `dragG` 把**编号轮转**排在 Cubism 命名约定之前 ⇒ `TouchHead`（不含数字）得到 `ds[0]`=`touch_drag6` ⇒ `want` 错而产品播的 `touch_head` 是对的。**修法**：先试命名约定 `TouchHead→touch_head` 再兜底轮转。<br>**第 6 项 5 条失败 = 既存**（`git stash` 后跑旧版 HEAD `39320f0`，**5 条逐字相同**）：其中 2 条根因已定位 —— `Output/` 只有 `Live2D`/`Paintingface`/`WikiData`/`gallery_v2` 四个目录，`Paintings_v2` 与 `Spine_v2` **从未在本仓库产出**（在旧副本里）；另 3 条（语音）待查。<br>⚠️ **方法论**：① 改探针出口语义 = 改合同，要加新语义就**加新出口**不改旧的；② 判据过时也会红，要能表达设计意图；③ 探针的兜底顺序会制造假失败；④ **A/B 必须改动前后都跑同一脚本**，否则「是不是我改的」只能靠猜。详见 `TROUBLESHOOTING.md §235` |
| **P1 `ignore_action` 门控**（2026-11-04） | ✅ **实现 + 双向验收全过**，并修掉一个更深的 `dragFor` 覆盖 bug。<br>**真源**（`live2ddrag.lua:235-238`）：`ignore_action==1` 且「正在播动作」⇒ 拖动不启动（不写参数、不锁目标）。两套口径：源表 **2318/2505 = 92.5%**；其中 drag 类 **282 拦 / 57 允许**。导出产物 drag 201 条：**167 (=1) / 34 (缺字段)**。<br>⚠️ **`0` 在导出时被瘦身省略**（`build_ship_l2d_map.py:406`）⇒ 前端读到 `undefined` ⇒ **`undefined` 必须等价于 `0`（允许）**，否则误禁那 34 条。实现用 `r.ignore_action===1` 判，语义正确。<br>**修掉的 bug**：`dragFor` 用 `idx[k]=r` 覆盖 ⇒ 同一 draw 多条只剩一条。实测 `aijier_3` 的 `TouchDrag1` 有两条（一条 `ignore=1`、一条缺字段=0）⇒ 门控可能拿到错的那条。**修法**：改存数组 + 新增 `dragForAll`；`onDown` 里**只要有一条允许就允许拖**（真源每个 `Live2dDrag` 各自 `startDrag`，任一不被拦即生效）。<br>**验收四条**（新增只读探针 `__l2IgnoreProbe`，不依赖几何换算，符合 §27）：播动作时 `ignore=1 → blocked=true`✅G2 / `缺字段 → blocked=false`✅G4；待机态 `ignore=1 → blocked=false`✅G1；`TouchDrag3(缺) → false`✅G4 ⇒ **G1 与 G2 不同 ⇒ 判据有区分力**。<br>⚠️ **方法论**：只验「待机能拖」无法证明门控存在，**必须有「播动作时拖不动」的反向证据**。并再次区分：`_gateBlocked` 拦「播不播动作」（`action_trigger_active.ignore`）；`ignore_action` 拦「拖不拖得动参数」—— 我此前把两者混为一谈，所以一直没接。详见 `TROUBLESHOOTING.md §236` |
| **`enable` 白名单门控**（2026-11-04） | ✅ **实现 + 双向验收全过**。真源 `live2d.lua:190-200` 是**两个独立门控**：① `enable` 非空且目标不在其中 ⇒ 拦（白名单）；② `ignore` 命中 ⇒ 拦（黑名单）。**此前只做了 ②**。<br>优先序（`live2d.lua:879-905`）：`idle_enable[待机号]` > `active_list[n].enable` > `enable`（兜底）。实测分布 `enable` **1477** / `ignore` **1477** / `idle_enable` **1** / `action_list` **1** ⇒ 绝大多数走 `enable` 兜底 ⇒ 已接；`idle_*` / `action_list` 各 1 条暂不接（记入缺口）。<br>**实现四处**：新增 `_gateEnable` 状态；`_gateSets` 改为**收集全部匹配行取并集**（旧代码第一个匹配就 return，可能漏后行的 enable/ignore）；`play()` 同时装载两个集合（待机态清空）；`_gateBlocked` 双门控（先白名单后黑名单）。<br>**验收**（`gate_via_play.py`，用产品自己的 `__l2play` 触发）：`lastG=touch_idle3`、`rowsN=10`、`hits=1`、**`enN=44`**、`cacheHasSk=true`；白名单外 `main_4` → `blocked=true, why=not-in-enable`✅；白名单内 `touch_idle1` → `blocked=false, why=allowed`✅。<br>⚠️ **我又犯一次仪器错误**：第一版验收报 `enable=null`，我一度怀疑缓存没加载；真相是我直接调 `mm.startMotion(...)` **绕过了页面的 `play(g)`**，而 `_gateSets` 只在 `play()` 里调用（证据：`__l2GateDbg.lastG` 一直是 `login`）。改用 `__l2play` 后数据立刻到位 ⇒ **探针绕过被测入口 = 假阴性**（§235 第 4 条同类）。<br>**新增只读出口 `__l2GateDbg`**（`lastG/rowsN/hits/enN/igN/skKey/cacheHasSk`），一次读就能区分「缓存为空 / g 不匹配 / 数据本身没 enable」，不再靠猜。<br>**回归零新变化**：`1✅ 2✅ 3✅ 4✅ / 6❌（既存）`。详见 `TROUBLESHOOTING.md §237` |
| **全局机制复核**（2026-11-04） | ✅ 按用户要求**先确认「标 DONE 的是否真对」，而不是继续追低覆盖率项**。三层核对：源表字段 → 导出产物 → 前端读取。矩阵更新为 **✅DONE 22 / ⚠️PARTIAL 4 / ❌MISSING 3**。<br>**关键：字段被扁平化重命名**，`react_condition→react`、`listener_data→state_sets`、`action_trigger_active.enable→enable`… ⇒ 直接对名字会得出假结论（我第一版就误报 `react_condition 导出里没有`，实测导出成 `react` **有**）。<br>**修正矩阵 2 处错误标级**：`revert_action_index` / `revert_idle_index` 原标 `❌MISSING(真丢弃)`，实际是 **`⚠️ 已导出但前端 0 次读取`** —— 两个阶段缺口不同，处置方式也不同。<br>**确认导出里 5 个字段前端 0 次读取**：`param_was_action` / `revert_action_index` / `revert_idle_index` / `start_value` / `trigger_index`（未来要么接，要么从产物删以减少体积）。<br>**`listener_data` 深查**（59 条可导出 → 已覆盖 50 / 缺 9）：① **7 条** `change` 里 `acts` 是**数字**（`[[2,[1],0]]`），被导出逻辑 `if isinstance(a,str)` 过滤 ⇒ 生成空 sets ⇒ 未落盘。**语义未定位**（源数据 `int` 7 处 / `str` 163 处；`uv0` 在本文件是 `{DRAG_DOWN_ACTION}` 数组与 mode 判定无关）⇒ **先不动导出逻辑，记为语义未定的已知缺口**，避免按猜测改出新错。② **2 条** 是模型键大小写不一致（源表 `yuekechengII_3` vs map 键 `yuekechengiii_3`），实际 `state_sets` **存在**。<br>⚠️ **我这轮犯了两次比对口径错误**：① 直接对字段名（漏了重命名）；② 用 `(model,draw,param)` 三元组（同一源行导出成多条，`param=null` 那条掩盖真数据）⇒ **跨层比对必须先建字段/键映射表**。<br>**为什么本轮不动手改**：剩 9 条里 7 条语义未定、2 条是我口径错；且矩阵 3 个 MISSING 的真实缺口比标的小。**继续按覆盖率排序去改，改的是假需求。** 应先接「已导出未消费」那批（`revert_*`），数据已在产物里、零导出风险。详见 `TROUBLESHOOTING.md §238` |
> ▸ **热区判定三段式（§162）、回落姿势保持（§145）** 已修，取证已外迁 `docs/archive/`。
> ▸ **参数型互动区验收、回落双路径竞争、方案B 数据侧**三条已闭环取证已外迁：`docs/archive/PROJECT_STATUS_costume-fallback_2026-10.md`（原第 86、88、103 行）。
> ▸ **`ougen_8` 鞋的旧定性（§163）已被 §169 推翻**（真根因是三态参数被两态逻辑钳到残缺档 `-1`，不是素材缺省关闭）；原文见 `docs/archive/`。
> ⚠️ **动效验证必须在播放窗口内高频采样**：运行时把每条 idle 解析成 `isLoop:false`（全 269 模型一致的既有特性），idle 只播一次即回静；等 ~12s 后两次快照比对会因短 idle(5~8s) 已播完而假报 `moved=0`。
> ✅ **动作保真定稿 = E 组**（2026-10-27，§147~§150）：平均偏差 2.68786e-07、367/367 `motion3.json` sha256 逐字节可复现。完整裁决表与独立复核已外迁：`docs/archive/PROJECT_STATUS_motion-fidelity-E_2026-10-27.md`（原第 88-100 行）。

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

---

> ▸ **画质验收（2026-10-19）**：Live2D 2x 通过（DPR=2 时 buffer=2.00×CSS）；**Spine 此前每帧 DPR 校正是假绿灯**——`SceneRenderer.resize()` 把 buffer 改回 CSS 尺寸，DPR=2 仍 1.00×，已修（§123），改后 2.00×。旧探针只在 DPR=1 下测，现已默认 `--dpr 2`。
> ▸ **Live2D 颜色（2026-10-19，§125/WF-38）**：0.4.0 运行时丢弃 per-drawable `MultiplyColor/ScreenColor` ⇒ 170 个 multiply=[0,0,0] 的层被画成原色（ougen_8 idle8 分割线虚影）、3 个 screen=[1,1,1] 的层没白填充（touch_idle17 倒酒）。已给 0.4.0 打最小补丁（三个 fragment shader + 按 drawable 绑 uniform），补丁副本入库并由 MANIFEST `local` 源供应；`hit_verify ougen_8` WIRING=0。
> ▸ **touch_idle* 回落修正（2026-10-19）**：15% 闸门只约束长动作；`touch_idle*` 无条件回 best（全库 1,945 条中 **148 条**因此从默认 idle 切到对应变体）。
> ▸ **2026-10-19 续修**：① 裁剪遮罩缓冲按 `N ≥ 长边×√maskCount` 自动取 2 的幂（ougen_8 mask=8192；阶梯显著变细，硬 alpha 边缘仍在，见 §127）；② 回落按用户要求**回退到 10-17 三层语义**（idle 循环 / touch_idle 用 norm、touch_drag 用 raw_sse 查表 best（不做覆盖度排除）/ 长动作默认 idle）+ ticker 看门狗（解决卡最后一帧）；③ `build_gallery_index.py` 写 index 前自动刷新 `motion_chain.json`；④ 开场 login（**默认开**，FORCE；设置可关）与眼神跟随（默认开，LOW ticker 写 `ParamEyeBallX/Y`）；⑤ 拖拽互动区补全（ougen_8 30+14=44，Ctrl/⌘+左键拖拽触发 touch_drag，普通拖拽仍平移）；⑥ 60 模型截图抽检（60/60 加载成功，夜间/黑底场景为模型本身）。
> ▸ **画质补丁（2026-10-19）**：静态立绘默认上限改 **1:1**（不再二次放大，小图留白）；Spine 开 **MSAA**（`antialias:true`）。
> ▸ **CG 入画廊（2026-10-19）**：`CG_v2` 235 张由 `build_gallery_index.py` 写成 `skin.cg`，并生成 `thumbs/<key>_cg.webp`；`gallery_index_diff_check --allow-skin cg` 只允许这 235 条变化。硬链去重 45 文件/201.8MB 已执行。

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

### 🔴 2026-11-03 五条 Live2D 待办（**先只记录、不执行**；详见 `docs/TODO_live2d_2026-11-03.md`）
T1 `touch_drag1/2/3` **固定播放「丝袜大腿on+屁股丝袜off」动画，核心问题尚未解决**（+ 我引入的联动副作用：`Stock1`↔`Param500` 从有联系变互相独立）｜T2 双脚鞋联动仍未实现（探针走的是面板入口，未走真实判定区路径）｜T3 播非 `idle8/9` 待机时被「臀部特写件」遮挡（疑似 §191 副作用）｜T4 系统性映射审计（`_partIds[0]='Part406'` ≠ `Part0`，部件名已连错两轮）｜T5 `ougen_8` 部分动作手掌消失（`mail` 最明显，**先读 `.diag/find_hand_*.py` 交叉核对**）。⚠️ 执行前必读该文件末段「已确认的坑」6 条。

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

### 既有待办

**✅ 0 / 0b. 2026-10-27 收官轮改动已全部提交 + 探针清单体检三处「尺子坏了」已修** —— 逐字外迁 `docs/archive/PROJECT_STATUS_待办0-0b_逐字外迁_2026-10-28.md`（A31 段）。
⚠️ 其中两条仍是活口：① `.diag` 78 个 chrome profile / 6.83 GiB 未删（`clean_diag_profiles.py --yes` 未执行）；② **24 个探针把 `CHROME` 写死成本机不存在的 `Google/Chrome`**（本机只有 Edge）⇒ 起不来，正解是 `scripts/paths.py` 的 `CHROME`（含 Edge 兜底）。**新增（2026-10-29）**：`f2811cb` 的批量迁移把 6 个探针改成「`chrome_tree.launch(...)` 跑在 `import chrome_tree` 之前」⇒ 运行时 `NameError`（`py_compile` 看不出来），已全修并给 `migrate_chrome_launch.py` 加了 AST 版 `--audit` 护栏（见 §165 / WF-55）。

**✅ 0c. 用户四条互动区需求（2026-10-28 提出；③④ 已收口，② 仅剩眼睛/渐变待补）**
> 完整取证与逐条流水**已逐字外迁** `docs/archive/PROJECT_STATUS_0c-互动区需求_逐字外迁_2026-11-01.md`（原第 206-267 行）。接手要点：
- **① 少一只鞋** ✅ 已修（§169）。真根因是 `ShoseOff` 三态参数（-1/0/1）被两态逻辑钳到残缺档 `-1`；修法 = 默认值严格落在 `(min,max)` 之间时，关端取默认值。☠️ 共翻盘 3 次（§171 pin 已撤销、§173 凭几何分箱确认双脚两参数）—— 不要重走。
- **② 全部可调参数互动区** ✅ 5 个模型全覆盖（§170）；拖动型 `COSTUME_DRAG`（§174 / WF-58），界限已加（§176）。**仅剩** `BondEyes`/`HeartEyes` 无热区（`n_drawables=0`，走面板控件）与眼睛/渐变待补。
- **③ 可达率** 已重标（`l2d_hotzone_reachability.py`，盒哈希 `-937102468`，GATE PASS）；≈§175 判定区全库审计完成（WF-59）。
- **④ 参数保留** ✅ 55 个动作 × 12 条参数零偏差；验收判据必须是**渲染有效值**（参数回读会 51/55 假红）。
- **影响面**待做：逐 skin 重取 canvas rect，**绝不许复用**旧轮区域框。

**优先级低**
5. UI/图标批量导出（~2 万）、3D 宿舍资源、资源分类整理 `organize.py`。⚠️ 前两项的源包（`ui/` 除 `commonui_atlas`、`dorm3d`、`island`、`char`）已于 2026-10-06 按裁定删除 ⇒ 开工前要先重拉，且**必须先撤销 `pruned.json` 里的对应登记**（否则 `mumu_sync` 会按"已归档"跳过它们，`--only ui` 也拉不回来；工具还没有 `--revive`，见 WF-28 已知缺口）。
6. ✅→⏳ **声优中文姓名补全（答案表已到手，回填待放行；2026-09-25）**：用新解析出的 `voice_actor_cn` 已拿到 **525 条 `code → 中文声优`**（`.diag/sharecfg_re/voice_actor_cn.json`）；对 `ship_skin_template` 实际用到的 499 个 `voice_actor` 值，**只缺哨兵 `-1`/`0`，真实 id 覆盖率 100%** ⇒ "CV 姓名表未缓存"这个前提作废。**已完成并写盘（2026-09-25 E1）**：`Output/ship_meta.json` 重写，逐字段比对 **既有值变化 0 / 字段消失 0**，**4041/4495 条带 `voice_actor_name`**（库尔斯克→衣川里佳、泛用型布里→下田麻美）；无名 454 = 427 剧情角色 + 27 个 voice_actor 为 0/-1。备份 `Output/_OLD_bak/ship_meta_pre_25.json`。见 §36。
8. ⏳ **磁盘优化仅剩一项**：`Output/Raw/` 2.02 GB（09-16 冻结层、零引用、可重导）⇒ 补完 `organize.py` 或承认它没用。✅ 本轮已收：BGM 改 FLAC 无损档并删净 wav 与 opus（回收 12.81 GB，见 §113）。
   ⚠️ **规模结论已过期，要重量**：并发会话今天为 4496 张立绘重渲换入新建了 `Output/_OLD_bak/paintings_v2_alpha_canvas_20261006/`（**16.1 GB**），使 `_OLD_bak` 从 §111 量到的 2.99 GB 涨到 **18.8 GB**；`.diag/paintings_rerun_20261006/` 另有 16.5 GB。两者都是**别人的在制品/其换前唯一备份，本轮一行没碰**——等那批收尾再跑一次 `check_disk_footprint.py` 才能谈清理。
   ✅ 本轮已做：① 按类目删 `dorm3d/island/char/ui` 共 **21,286 个源包 / 7.53 GB**，删除与登记同时落 `ledger/pruned.json`（依赖闭包闸门独立拦下 `ui/commonui_atlas`，与用户裁定一致；阴性对照 `--cat painting` 全拦、`artresource` 按深层传递依赖拦 105 个）；② **换入备份闸落地**：`extract_spine_v2.py` 写正式区必须带 `--bak`（覆写前逐份取前身字节 + md5 全等 + `MANIFEST.json`），顺带修掉 `main()` 丢返回值造成的"拒绝覆写也 exit 0"。判据 **WF-28** / 取证 **§111**。
12. ⏳ **一批"静止态就在画面内、却没登记"的判定区（2026-09-27 §51 顺带查出，另起一轮）**：
     `fix_model3.py` 登记 `Touch<X>` 的硬前提是"存在同名 `touch_<x>` 动作组"，于是**画面内、不透明度 1、
     但没有同名组**的标记被整批漏掉——实测 `yuanchou_3` 的 `TouchDrag20~23`、`qiershazhi_2` 的
     `TouchDrag7`（6.4×6.2 的大框压在角色身上）、`suweiaitongmeng_2` 的 5 个 `TouchDrag*`。
     游戏侧把这些按钮绑到哪条动作/哪个开关参数**没有权威依据**（`touch_drag20` 这类组根本不存在），
     不能猜着登记。取证工具已就位：`py -3 scripts/diag/l2d_hit_offcanvas.py <key>` 第 ② 段直接列全
     「moc3 里所有 `Touch*` drawable × 是否登记 × 此刻在不在视口内」。
     已知的相关机制（供下一轮起点）：换装状态是**各 clip 用定值曲线锁住 `TouchSiwa`/`Paramaixin` 这类开关参数**，
     所以只要找到"哪条 clip 锁成 1"，就能反推该按钮该播哪条。
15. ⏳ **4 张「整张画的每一层都是关闭态」的皮肤**（2026-09-27 §55 顺带查出）：
     `qiye_4` / `kelifulan_4`（各只有一层且它是关的）、`qiye_dark_memory` / `unknown2_memory`
     （`frame_0..3` 四层全关，游戏按剧情逐层激活）。过滤会把它们**清空**，所以规则是"一层不剩就原样保留"
     并记进 `C.INACTIVE_ALL`。要修得先知道游戏在哪一刻激活哪一层，**没有权威依据不许猜**。
     取证：`py -3 scripts/diag/painting_inactive_scan.py`（只读全库扫）+ `painting_inactive_rerun.py`（定向重渲+对照表）。

21. ⏳ **变体包按条切分，让 44 张「仅台词」皮肤也能点播**（用户未拍板，先不做）：那 36 张的 `voiceExtra`
     是 v1 时代**整包**导出的单个 wav（`Audio/CV/cv-<n>-<battle|gift>.wav`），对不到具体类别 ⇒
     现在只能整包听、配不上逐句正文。要修得重新解码 `-battle/-gift` 包并按 cue 切分（约 10 分钟 + 一次零回退比对）。

33. ⏳ **本轮查出来、与本轮改动无关的待办**：
     ① ~~`face_gate_labels_check.py` 那 4 条既有标签债~~ **已结案（2026-10-06 用户实见）**：
       `makeboluo`/`missd`/`feiteliedadi`/`dunkeerke` 四张对照图用户看过后判"没什么问题"
       ⇒ 维持现状（不叠），标签集不动、判据不动。
     ② **叠脸门控的判据本身有天花板**：MAD 量的是"底图这张脸是不是脸谱那张"，而正确动作要判的是
       "游戏在这里要不要换掉底图"——`yunlong_3`(该换，face 槽是 1924×2048 全身正面图、底图是背面)
       与 `xinzexi_h`(不该换，叠了切出矩形硬边) MAD 都是 32~34，这个量在原理上分不开，
       **抬阈值已否证**。要真修得去找 face 槽激活态的权威字段（`sharecfg` 侧？）。
     ③ **`gezi_2` Live2D 花瓣固定不动 —— 立绘侧已排除，Live2D 侧未结案（§114）**。
       排除依据：两张 4096² 贴图与源 `Texture2D` 上下翻转后 **0 像素差**；
       `l2d_motion_audit.py gezi_2 idle` 判 `ok`（源绑定 189 / 磁盘 681 = 189 真曲线 + 钉住的填充曲线，
       `unresolved=0`、时长 22.0 与源一致）；立绘三层全 active、零层被过滤。
       ⚠ 我上一版写的"Part 曲线 0 条"是**探针读错字段名**（真名 `PartOpacity`，idle 实有 150 条），
       且两次段值解析互相矛盾 ⇒ 现有测量不足以定案。~~**头号嫌疑 = `physics3.json` 的
       Inputs/Outputs 我读出来是空**~~ 🔴 **2026-11-03 已否证**：physics3 完整（ougen_8 =
       34 组 / 63 Input / 79 Output，`PhysicsDictionary` 34 个具名组），且**运行时确实在算**
       （`im.physics` 存在，注入 `ParamAngleZ=30` 驱动 20 个 Output）。原判断是**读法错误**、
       不是资产缺口（`scripts/diag/l2d_physics_probe.py`，§183）⇒ 花瓣问题要另找原因。

34. ⏳ **Spine 提取丢了 `MeshImage` 背景层 —— 14 个皮肤的 Spine 场景与 CG 缺背景（2026-10-06 查出，§114）**：
     `extract_spine_v2.py` 的 `skel_layers()` 只收 `SkeletonGraphic`，而游戏运行时这张 Spine 场景
     = `MeshImage` 背景 + `SkeletonGraphic` 角色。受影响 14 个：`aisaikesi_7` `banerwei_2`
     `bisimaiz` `gaoxiong_6`(BG1+BG2 两层) `haerbin_3` `haixiao_3_doa` `huanchang_2` `huben_2`
     `kaiersheng_2` `kalangshitade` `lundun_3` `luyisiweier_2` `masaiqu_2` `ougen_7`。
     另 12 个包的非骨架节点是 `*_shophx` 遮挡条，**本来就不该画**（§55），不要一起放过。
     ⚠ 别再用「依赖表名字含 `bg_tex`」筛——只捞出 3/14，其余 11 个背景住在 `_res` 包里、
     CAB 名不带 `bg`。权威信号 = 逐个 prefab 枚举 MonoBehaviour 类名 + `m_Sprite` 是否非空。
     修法：`skel_layers()` 一并输出这类节点（类名/CAB→bundle/世界框/绘制序），`parts.json`
     加一类 `image` 层，viewer 与 `cg_export.html` 在其上渲染骨架（复用 §110 的 DFS 先序绘制序）。
     做完这条之后，§6.33① 那个"画廊默认给 CG 还是给立绘"的取舍才不再是权衡问题。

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
