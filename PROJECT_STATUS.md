# 碧蓝航线 AssetBundles 解包项目 — 进度总结

**生成时间**: 2026-12-26（2026-12-26 清理 Output/Audio、Paintings_v2、Spine_v2、CG_v2 共 37.45 GiB + Output/Live2D 与 third_party/siren/models 5.73 GiB（可重建，见 WF-241）；.diag 遗留已清到 2.09 GiB（保留清单见 WF-242）；已移植上游 12 提交（§280 防倒车护栏 / §281 跨平台 / §277 立绘脸洞 / §231 人工裁定台 / §108 meta 闸门等，见 §703-§708）；新对话入口见 [docs/HANDOVER_20261215_新对话交接.md](docs/HANDOVER_20261215_新对话交接.md)；顶部结构定案：grow 移至页面组后 + gap 12→10；SIREN 硬链全量 266 完成；D35 门控活体 CDP 8/8 PASS；新增 Spine(Ani) 转换层待办；react 反应路径量程钳制；阶梯判据官方对拍 0 漏判 §702已接且三层判据全 PASS，look 通道未动；符纸「重置复活」三方案全重构完成、活体 5/5 PASS；react_condition 导出复核+阶梯判据全库取证结案 §700）

> **📦 历史流水已外迁**（2026-11-29 ~ 12-04 的已完成记录，原第 5-211 行）
> → [docs/archive/PROJECT_STATUS_历史流水_20261129-1204_外迁_20261211.md](docs/archive/PROJECT_STATUS_历史流水_20261129-1204_外迁_20261211.md)
> 结论均已并入 §2.14 / §2.15，本节只留索引。

## 1. 项目概览

- 对碧蓝航线 Unity AssetBundle 解包、分类、导出、还原。
- 源路径 `files/AssetBundles`，**196 类目 / 71,393 文件 / 21.89 GB**（2026-10-06 按类目清理：删 dorm3d/island/char/ui 共 **21,286 个源包 / 7.53 GB**，删除与登记同时落 `ledger/pruned.json` ⇒ `mumu_sync` 不再把它们报成"新增"；清理前 240 类 / 92,679 文件 / 29.42 GB。判据与过程 **§111 / WF-28**）；**2026-12-26 清理后实测**：产物侧 `Output/` **2.60 GiB**（23,213 文件）、`.diag/` **2.09 GiB**（2026-12-26 清）、`third_party/` 0.40 GiB；`files/` 源包已被用户删除（可从模拟器重拉）；⚠️ `inputs/sharecfg/` 只剩 MANIFEST（台账声称 1594 文件，实际不在盘上；`.diag/sharecfg_re` 现为唯一副本 1597 文件，勿删；`check_inputs` 报 PASS 是盲区）；D 盘余 53.23 GiB（同期用户另有归档写入，仅供参考；口径 = `scripts/diag/check_disk_footprint.py`，GiB；旧记 48.5/70 GB 作废，见 §3 产物清单现状）。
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

### 2.5 Live2D 模型还原 ✅（2026-09-21 动作层重建；2026-09-22 补齐 9 个 bundle → 269 模型；2026-09-26 修 5 个贴图索引错绑；2026-12-16 两个 hx 孤本换未和谐版挂回画廊）

> 详细里程碑与逐项判据已外迁：[PROJECT_STATUS_2026-12_清理与Live2D修复_20261205.md](docs/archive/PROJECT_STATUS_2026-12_清理与Live2D修复_20261205.md) ｜ **2026-12-16 hx 孤本替换**：`shengluyisi_2_hx`/`z23_hx` 换成未和谐版（`shengluyisi_2`/`z23`），`extract_motions.py` 全库重导会跳过有未和谐版的 hx 故必须手动换入；落地 4 分片+`anim_state.json`+ambient `interaction/*.interaction.json`(clips 版)+baked 三件套+`index.json/js`，counts 基线+增量 skins 2600/live2d 240；页验 `scripts/diag/verify_hx_replacement_page.py`，踩坑见 §694 / WF-233。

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

- **画廊头部对齐母项目（2026-12-14 定案）✅**：本 fork 此前把「全局」开关组从折叠次区搬到主行（叠加鼠标跟随/开场 login/3D 宿舍/SIREN），主行拥挤、观感劣于母项目。修法**只改摆放不改功能**。最终两行结构：第一行 `h1/搜索/类别/排序/共N项/筛选/配色/页面(音乐库 背景库 3D宿舍 SIREN)` + 末尾留白；第二行（`t-more`）`阵营/舰种/稀有度/内容/全局(点击出声 显示台词 记住视角 鼠标跟随 开场login)/背景`。两处根因：①「页面」组 `.opt` 缺两个闭合 `</div>`（§692补）；② `grow` 挂在「排序」后吃满 585px 把右侧组顶到行尾、且 `gap:12px` 溢出约 4px（§692补2，改为 grow 移到页面组之后 + `gap:10px`）。判据为 **UIA 坐标**：第一行 类别 x=716 与 页面 x=1916 同 y=432、3D宿舍 x=2212 / SIREN x=2342 同 y=423；第二行 记住视角 x=1423 → 鼠标跟随 x=1561 → 开场login x=1698 递增；`t-more` 起于 y≈514。详见 TROUBLESHOOTING §692 / §692补 / §692补2。

### 2.31 SIREN 复用画廊已烘焙 Live2D（全量 266 完成）✅ moc3/motion3/texture 与画廊同 inode、nlink≥2、sha256 一致；SIREN 侧 model3/physics3/defaults/l2d/interaction/fades/char/inventory 形态不同保留。**口径=266**（bundle 273−7 个 ani/l2d 全空，7 均非 hx；含 26 个 `_hx`；旧 269 作废）。**全量 2026-12-16 跑完**：`scripts/diag/siren_bulk_reuse.py`（--map-only/--limit/全量/--verify-only）逐条 extract→apply→verify，汇总 `BULK_REUSE_SUMMARY total=266 done=259 fail=0 verify_ok=259`（4 试点+小样本只读 verify 续跑跳过）；266/266 verify PASS、models 266 目录、manifest 实时扫 266 条。**26 个 `_hx` 来源=游戏自带**（`files/.../live2d/*_hx` 10-08 在盘、与 `inputs/gamecfg/l2dhx.json` 26 键 1:1；画廊产物 11-04 建/12-13 重烘），本次仅新建 SIREN 目录+硬链，未新提取原始数据；画廊前端 12-06 已摘这 26 条、SIREN catalog 0 条⇒侧栏点不到（`CARD_NOT_FOUND` 与硬链无关），改用资源级判据（verify+manifest+model3/moc3 HTTP 200 全过）。`char_name` 须先去 `_hx` 再去尾数字。**运行时实播**：`sailimiye_2`(142 文件)/`adaerbote_2` 真 UI 点卡→读 `motionManager.definitions`→点动作卡→`state.currentGroup` login 跟随 PASS；阴性 id 红；verify 阴性对照（os.replace 断硬链）绿→红→绿有区分力。extract 跳过 `defaults.json` 时 sp/bp 皆无不算失败。服务 5199/8777 在跑。**⏳ 待办（2026-12-16 用户指定）**：实现 SIREN 的 Spine(Ani) 转换层——`.skel/.atlas` 目前非直链，需对照 `third_party/siren/scripts/extract/spineBake.js`（`parseSkel`/`toSpine38Json`）把画廊侧 Spine 产物接入 SIREN，尚未开工。经验回写 `third_party/siren/.agent/`（INDEX+2 专题）。WF-233~238 / §693~696。**⛔ 2026-12-26：`Output/Live2D` 与 `third_party/siren/models` 已按用户要求同删（合计释放 5.73 GiB），SIREN 模型需重烘才能恢复（源包需先重拉）。**

## 2.30 症状清单（V17-b P1-b）✅

> [docs/SYMPTOM_LIST.md](docs/SYMPTOM_LIST.md)（12 条，生成器 `scripts/diag/gen_symptom_list.py`）
每条 = **现象 + 真源行号/RVA + 可自动跑的判据 + 状态**（✅已验 6 / ⚠️未验或差异 2 / 🔴缺实现 4）。
⚠️ **探针纪律**：探针之间必须隔离（前一个 headless Edge 残留会让后一个随机 `ConnectionResetError`）。

## 2.29 V17-b：符纸重播 + C# 真相层 + P0-P3 补法（2026-12-12 ~ 12-13）✅

> 规格全文：[CS_BEHAVIOR_SPEC.md](docs/CS_BEHAVIOR_SPEC.md)｜方案：[PLAN_V17_CLOSURE.md](docs/PLAN_V17_CLOSURE.md)

- **符纸第三张「快速点击重播」✅**（用户目视确认）：两层障碍 —— ① 库 `MotionState.reserve()` 硬拒同 group 同 index ⇒ `play()` 走 `mm._startMotion` 直调绕过；② `clickArmed` 的 `if(am.down)` 分支（TouchDrag8 是 down=1+focus=1）不置 `forceReplay` ⇒ 补上。真判据 `verify_talisman_retrigger.py` 读 `_motions[0]._startTimeSeconds`：17.88→21.39 + `replayN=1` PASS；阴性（改 `if(false&&)`）st 不变、rp=0 FAIL ⇒ 有区分力。零回归三模型 `p36 f0`。 **用户澄清**：6/7/8 递进（点6出第一张，7才出现）⇒ 判据须每次点击前重新定位。
- **C# 反汇编工具 ✅**：`scripts/diag/disasm_il2cpp.py`（capstone，自动识别 e_machine；本项目 so 是 **x86_64** 模拟器版，非 ARM64）。
- **C# 行为规格 ✅ 16/35 方法**（`docs/CS_BEHAVIOR_SPEC.md`）：三 blendMode 公式；**每帧驱动 weight=1.0 的 Override = 纯硬覆盖** ⇒ 我们直接写 core 等价；`GetDragPart`=raycast→FindIndex→max(idx+1)；`DragCheckRate=1.0f`。
- **look 跟随越界 22 处**：`ParamAngleX 24.03`（量程 [-20,20]）、`ParamEyeBallX 0.80`（[-0.1,0.1]，8 倍）。**✅ look 跟随本半段已修（2026-12-13 用户目视验收，画廊「鼠标跟随」开关）**：`prange` 用 moc3 参数自身 min/max 夹紧、增益 30/10/1，误套 `l2d_para_range` 会把 `ParamEyeBallX` 从 ±1 压到 ±0.1（缩 10 倍）已回退（`l2d_hud.js` prange / index.html:13295 回退注释）。**✅ react 反应路径半段已接（2026-12-16）**：真源 `FixedReactRange`(皮肤 paraRanges) 钳制已落地——页面出口 `__l2ReactRangeClamp` + 诊断 `__l2ReactRangeDiag()`（留最近 64 条 `{p,raw,lo,hi,out,clamped}`），react 三处写值全钳（连续跟随 ticker / tween to / step 每帧）；无量程表/非 number/非有限直通（TryGetValue 失败 skip）。静态取值链判据 `react_range_valuechain_check.py`（阳性 101 行/8 命中/4 被钳，阴性 `--negate` 归零）；CDP 判据 `probe_react_range_clamp.py` 出口阴阳 + 写入路径落钳 64 条 + `__l2ReactRangeBypass=1` 阴性归零，全 PASS。超量程 4 处全 luyijiushi_4（EyeBallX/Y amp=10→±0.5，BodyAngleX/Y→±5），不误伤 jian_3/qianjian_2。look 通道一行未动、越界仍 22（历史常态，§29 双通道）。`reactMotions` 门控仍未套（另一个议题）。⚠️ 量程两套机制别混（look=moc3 min/max；react=皮肤量程，§672 反例）。详见 TROUBLESHOOTING §682/§698、WF-240。

- **P0-c 已否证 ✅（2026-12-13）**：原假设「`GetDragPart` 按可见性过滤」经反汇编推翻 —— `GetDragPart` → `CubismRaycaster.Raycast` → `RaycastDrawable`，全程只有 `Behaviour.enabled` + 几何射线-三角形相交，**没有 `getDrawableDynamicFlagIsVisible`/alpha 判断** ⇒ 现有 `hitAll`（几何四边形）与真源等价，**不需要改**（TROUBLESHOOTING §674）
- **P0-b 完成 ✅ 27/35 方法**：补读 `.ctor`（挖到 `DragRateX=5/DragRateY=3`，与 SIREN `.char.json` 交叉验证一致）/ `Awake`（纯初始化）/ `GetCubismParameter`（按名线性查找，未找到返回 null）/ `SetCenterPart`（写 `screenPos@0xA0`，Lua 无消费者）/ 6 个纯存取器；余 8 个全是空方法或存取器（§九 9.5）
- **P1-a 完成 ✅**：`scripts/diag/param_diff.py`（参数态差分 + 写入者归属，移植 SIREN `diff.mjs`）；含 `--fire <动作>` 同页差分（否则比的是两个会话的漂移，无法归因）；§665
- **P2 完成 ✅ 46 断言**：`scripts/diag/probes/l2d_sim_selftest2.js` 覆盖 typejudge/relation/cooldown/gate；4 个 `--mutate` 开关（改坏必红）；§675
- **P3 完成 ✅ 21 断言**：`scripts/diag/probes/l2d_ladder_chain_selftest.js` 从**真源**读链结构。**真源里没有窄链环**（窄子图 th<=1..7 → 0 环），SIREN 的 `shengluyisi_5` 环是它自己合成的；唯一真实窄链 `tiancheng_cv_2`(307151) 是**单向链** drag1→drag3→drag9(终点)；§676
- **测试总览 ✅**：`selftest.js` 39 + `selftest2.js` 46 + `ladder_chain` 21 = **106 断言全绿**；5 个变异开关（4+1）全部「改坏必红」
- **符纸参数保留 ✅ 已修**：根因是页面 `endValues[keyAct]` 的**动作名匹配**（播 main_3 时不写 ⇒ 被曲线 0 覆盖）；改为「曾被贴符纸动作写过就钉住末值」⇒ 9/9 保留（原 7/9 丢失），阴性对照成立；§667
- **符纸重置后复活 ✅ 已修（2026-12-16）**：`_truthStateFor` 的 endValues 段由 **代次/gen 门 → owner 门**（`__l2StateOwners[sk.key][pn]`，只由 `play(g)` 里 g 本身是 endValues 键时经 `_grantStateOwnersFor(g)` 授予；`_resetInter` 清空 owner）。`repro_reset_then_play.py` PASS（重置后 touch_idle1 / idle2 / main_3 / idle1 / home 全 0）、`verify_reset_clears_talisman.py` PASS、`verify_talisman_persist.py` PASS（6 次全 1）、`verify_talisman_retrigger.py` PASS（replayN=1）。§699

## 2.28 V17 收尾：四项未闭环全部处理（2026-12-12）✅

> 方案/逐项审核：[PLAN_V17_CLOSURE.md](docs/PLAN_V17_CLOSURE.md)｜教训：TROUBLESHOOTING §654/§655

- **符纸第三张保留 ✅**：真源 `l2d_behavior.stateParams` 早记着 `Param162/163/164 endValues=1`，但页面「阶段A只读不消费」+写链只读 `motion_chain` ⇒ idle 写0覆盖。修三处（加载前置/stateParams优先behavior/`_truthStateFor`合并endValues）。8s后6次采样全1 PASS；阴性（endValues改0）全0 ⇒ 有区分力。
- **`:707` → 丢寄存器 ✅**：活体拖动 `touch_drag1` 0→0.2594→…→4.3172 线性递增；阴性（offset改0）全程0。`unknown(:707)` 关闭。
- **A 方案 ✅ 废弃**：文档归档，思想由真源 `state_params` 承载。**D33 ✅ 关闭**（审核三处更正；D33 本身已 PASS）。
- **（新）`__skinCfgOf` ✅ 补齐**：`CheckStopDrag` 恒 false（6.5 第⑥类）。`build_skin_cfg.py` 导出4 skin；真调用 `{"hasFn":"function","yilishabai_6":{"l2d_ignore_drag":1}}` PASS。

⚠️ 教训：①「真源数据就绪」≠「页面在用」；②验证等待必须>动作时长（WF-137 等2.5s vs touch_drag8 4.833s ⇒ 假绿）；③证明线性看**单调性**；④「产物里没有」≠「数据里没有」。

## 2.27 批 1-3 补审签字（2026-12-12）✅

> 逐条流水：[BATCH1-3_SIGNOFF_20261212.md](docs/archive/BATCH1-3_SIGNOFF_20261212.md)

- **批 1** ✅（3 轮：NEEDS_FIX×2 → PASS）：S2 依据改为**数据侧交叉校验**（`verify_l1_offset_scale.py` 2715/2662=52/53 非52，脚本实跑 6/6 PASS）——审核员语义分析对：反编译 and 链恒 52 是失真；1334 精确赋值 9/26→**10/27**；D 表全面刷新。
- **批 2** ✅：21 条豁免每条带理由（`verify_pipeline_sync.py:322-349`）；exit=1 唯一来源 `.diag` 依赖 59 行 ⇒ 如实记录的已知限制。
- **批 3** ✅：契约文档 359 行 / 15 个 JSON；自检 ✅。
- 自检 11/13（批 1/2 的 ❌ = 已知限制如实记录）。

## 2.26 剩余 11 行定性 + `type=2 + at.target` 点击写目标（2026-12-11）✅

> 判据/阴性对照全文：[CLICK_WRITE_TARGET_11_ROWS.md](docs/CLICK_WRITE_TARGET_11_ROWS.md)

| 指标 | 数值 |
|---|---|
| 普查不可达行 | 35 → **24**（全部 `draw-not-in-moc3-at-all`） |
| 通道缺失（已修） | **5 行**（`pizibao_2` TouchDrag10/11/13/14、`beilaosenlin_2` TouchDrag9） |
| 其余 6 行 | 2 行真源惰性（`type=nil` 无 offset）+ 3 行 listener/follower + 1 行只有 `listener_data` |
| ⚠️ 这 5 行**当前模型上不可点** | `pizibao_2` 实测：判定区宽仅 0.02~4.5 V（画布半宽 16）⇒ 亚像素 |
| 自检总条数 | 33 → **36** |
| 载荷判据 | `d36②` 读 core 前后差 `0→1`；阴性回退 `!at0.down` ⇒ 变红 |
| 三消费方复核 | 独立子代理实测 **2969 / 355 / 368**（总 3934）⇒ 零口径差异 |

真源：`live2ddrag.lua:470-509` 的 `elseif not actionTrigger.action` 分支**不要求 `down`**；
`down` 只决定按下(`:1403`)/松开(`:1413` 位移<30px、`:1414` <0.5s)触发，不决定写不写目标值。

## 2.23~2.25 拖动分类三轮修正：kind→dragable→param（2026-12-11）✅

### 真源（`live2ddrag.lua`，逐字核过）

```
:688-704  updateDrag:  if not offsetX and not offsetY then return end    ← offset 是前提
                       offsetDragX = offsetDragTargetX + (dx)/offsetX    ← offset 是分母
:693/706  slot1 = nil → if slot1 then 恒假   ⇒ **updateDrag 从不读 parameter**
:235-238  startDrag:   只拦 ignoreAction+l2dIsPlaying，**不看 type**
:30-31    offsetX==0 ⇒ 置 nil（全 0 等价于没有）
:437/:478 circle: target==parameterTargetValue ⇒ target=startValue（**点击切换**，非拖动）
```

### 三轮修正（每一轮都被审核推翻上一轮）

| 轮 | 做法 | 结果 |
|---|---|---|
| 1 | 105 行 `kind` 直接改成 `drag` | ❌ 过度：kind 被**四个**消费方当唯一门禁（`:2964/:2983` ACTION_MAP、`:3337` DRAG_MAP、`:3588` STATE_TOGGLES、`:6397`）⇒ ACTION_MAP −92、circle 丢 4 条 |
| 2 | 加独立字段 `dragable`，kind 不动 | ✅ ACTION_MAP 2969→2969、STATE_TOGGLES 368→368 不变；但覆盖只有 61/105（41 行 param 空） |
| 3 | `_override` 保留 param（若它也是模型参数） | ✅ 覆盖 61→**101**/105 |

### 最终形态

```
导出器  classify()：offset 非零 + 无 offset_circle + param → extra['dragable']=True
                    parameter 命中动作组名但在 moc3_param_ranges 里
                    ⇒ extra['param']=pname0 + extra['param_also_action']=True
        build()  ：清空 param 的条件 = `param_was_action and not param_also_action`
页面    :3349   `(r.kind==='drag' || r.dragable===true) && draw && param`
        :6096   d30 取值 **state_sets 优先 → core 次选**（真源用 parameterTargetValue 目标值）
```

### 最终数字

```
kind: action 2987 / circle 414 / drag 256 / global 124 / type7 83 / none 36 / typed 34
dragable=true: 361 行
ACTION_MAP 2969→2969 不变 · DRAG_MAP 254→355 (+101) · STATE_TOGGLES 368→368 不变
dragForAll 覆盖 101/105（剩 1 行参数不在模型表 + 3 行 draw 不在 HitAreas）
```

### 页面回归

```
wuzang_3 / qiye_10 / suweiaitongmeng_3 / guanghui_7(×2) → 全部 p33 f0
```

### 本轮教训（三次都被审核抓到）

```
① 单值字段承载多个互斥语义 ⇒ 改一个塌三个。要扩能力，**加字段**比改标签安全。
② 提交信息里的技术断言必须自己验过再写（我写过「ACTION_MAP 不看 kind」，是假的）。
③ 「数字变好了」不能当独立验证 —— 用被改字段算出来的差值等于自证。
```

详见 `docs/DRAG_KIND_MISCLASSIFICATION_FIX.md` / `docs/DRAGABLE_FIELD_FIX.md`

## 2.22 24 行 draw 不在模型定性 + 可达性普查 v2（2026-12-11）✅

### 一、24 行「draw 名不在模型」= 数据多余项，不需改代码

```
检测方法自检：阳性 616/616 命中 moc3、阴性 15/15 判不在 ⇒ 方法可信
复核结论：① 不在 moc3 但在 HitAreas（能命中）: 0
          ② 不在两处: 24 行（action 19 / drag 1 / circle 2 / type7 2）
判定依据：localHit 只从 hitAreas 取名字（index.html:10427-10462）
          ⇒ 这些 draw 永不命中 ⇒ 页面不拿它做 am ⇒ 不会误播
          而模型里本就没这个区域（moc3 + HitAreas 都没有）
          ⇒ 与原版游戏一致（游戏里同样点不到）
实例：buleisite_2 的 TouchIdle* 计数=0；guanghui_7 有 TouchDrag1-7,9-15 独缺 8
```

### 二、可达性普查 v2（v1 判据是废的）

```
v1 缺陷：canEnterClick=!!r.draw 与 hasDraw 同条件 ⇒ unreachable 结构上恒空
         阴性对照实测：把 D20 缺陷改回去仍判 OK ⇒ 零区分力
v2 做法：逐行判四环节（HitAreas 硬前置 → draw → 入口 → ignore_action 只记录）
         阴性对照 --negate-d20：关掉 dt8Down 后 type=8 有 1 行报不可达 ⇒ 有区分力
         ⚠️ 踩坑：type=8 的 kind 也是 'action'，会被通用 ACTION_MAP 分支救回
                  ⇒ 必须**独占分支**
实测：3934 行 / 273 不可达（30 draw-not-in-HitAreas / 20 no-entry / 223 no-draw-unknown）
```

### 三、修 audit 的两条 MUST FIX

```
① d24③ 恒过判据 → 改纯记录（不占 ok 计数）。
   消融实证：if(t===13) 改 if(false && t===13) 后本条仍全绿 ⇒ 与判定逻辑存亡无关
② d20① 时序抖动（N 在 33/34 跳）→ waitReady 加等 __l2G5cDbg 的就绪门；
   判据三态：出口在⇒绿 / 未就绪且 applyN<2⇒记时序缺失 / 就绪却无出口⇒红；
   时序缺失时 ②③④ 跳过并打 D20-TIMING-MISS 标记
   验证：qiye_10 连续 4 次 p33 f0（原来 4 次里 1 次红）
③ 顺带修 N 差 1：d24「有 type=13」分支补槽位 ⇒ 两分支都 3 条 ⇒ 全模型 p34
```

### 遗留

```
① 223 行 no-draw-unknown（kind=global 100 / none 30 / type7 73）待定性
② 20 行 draw-ok-but-no-entry 待定性
③ d24③ 需"切到待机组"的驱动才能升级为真行为判据
④ type=13 beilaosenlin_2/TouchDrag11 无 num（真源亦无）⇒ 永远不判定
```

## 2.17~2.21 批17 收口：D32/D30/D19/D20/D24/D26 + 两条规则（2026-12-11）✅

**逐项结论**（真源行号 → 结论）：

| 项 | 真源 | 结论 |
|---|---|---|
| D32 随机选 | `live2ddrag.lua:761-770` | **不适用**：`const.lua:350 L2D_USE_RANDOM_ATTI=false`（编译期常量）⇒ 随机体永不执行 |
| D32 陀螺仪 | `:771-773` | **早已实现**（`l2d_look.js:71-89`），公式代数恒等（diff ≤ 5.5e-17） |
| D30 listenerApply | `:175-201` | 修 3 真缺陷：`_cur3idle` 未定义 / 通道写死 3（数据是 1）/ `_selfName` 取不到 |
| D19 type3 按住 | `:1045-1065` | 实现本已正确，补判据 |
| D20 type8 充能 | `:1113-1118` | 触发不可达（`kind='action'` 进不了 `DRAG_MAP`）⇒ 建 `dt8Down`；松手不清理 ⇒ 补 `onUp`/`onCancel` |
| D24 type13 | `:1179-1206` | 7 行；`qiye_10` 6 行可判，`beilaosenlin_2` 真源无 num ⇒ 永不判定 |
| D26 type15 下棋 | `live2d.lua:359-398` | 9 格全不可达（`kind='typed'`）⇒ `if(!am)` 直通 + `am.type===16` 重定向 |

**新增规则**：
```
DoD 6.5 强化：「已知阴性样本」= 把缺陷改回去，判据必须变红
DoD 6.6     ：先跑通取值链（静态脚本），再写页面代码        —— AGENTS.md
WF-232      ：取值链静态预检流程                            —— docs/WORKFLOWS.md
```

**判据质量教训（三轮 audit 各推翻一次）**：
```
①「读载荷」不够，必须读**被测代码产出**的载荷（自检复刻一遍 = 自证）
② 断言标题必须与实现一致（标题写"命中时计数应增"，实现 `(命中?true:...)` = 恒真）
③「加了调用点」≠ 接通（还要验参数取得到、通道对得上、异常没被 catch 吞）
④ 检测方法本身要先自检（阳性命中 + 阴性不漏），否则误报方向反了
```

**实测基线**：`assertTotal=34`，四模型 `p34 f0`。
详见 `docs/archive/PROJECT_STATUS_2.17-2.21_20261211.md`（原文 185 行）。

## 2.16 D35 idle 门控三字段修复（2026-12-11）✅ 数据链 PASS / ✅ 运行时活体 PASS（2026-12-16）— 三字段已落（1/1/208，总 3934 行），`verify_d35_idle_chain.py` 5/5 PASS、阴性 3/5；本轮用户授权 CDP 后 `verify_d35_live_cdp.py` **8/8 PASS**（idle null → touch_drag2 峰值 Set57/whitelist 57 → idle1 清空）。wincu 读不到内部数值、9333 是 Nemesis WebView、login 播放中门控假红三个坑见 §697。详见 TROUBLESHOOTING §682/§697、WF-239。
真源 `live2d.lua:883-905` 是 **if/elseif/else 三分支互斥**（`idle_enable` 非空→按待机号选行 / `active_list`→按 `actionListIndex` / `else`→`enable` 兜底）。本项目此前**三处全缺**：导出器、产物、`createGate` 都只认 `enable`/`ignore`。
| 环节 | 修前 | 修后 |
|---|---|---|
| `build_ship_l2d_map.py` | 无 | 导出 `idle_enable`/`idle_ignore`/`idle_focus` |
| `ship_l2d_map.json` 行数 | 0/0/0 | **1/1/208**（与真源一致，总 3934 行） |
| `l2d_trigger.js` | 只读 enable/ignore | 新增 `getIdleIdx` + 按待机号选行 |
| `index.html` | 无 | 注入 `getIdleIdx` 读 `__l2IdleIdx`（L7789，数字待机号） |
| 判据 | — | `verify_d35_idle_chain.py` 5/5 PASS，阴性 FAIL 3/5（有区分力） |
**自查修正的 bug**：第一版「命中才覆盖，否则退回 `enable`」是错的——真源三分支互斥，`idle_enable` 非空就走第 1 分支，没匹配上时**什么都不设**（保持上一次），退回 `enable` 会意外放宽白名单。已改 `_idleHasTbl` 分支语义。关键案例 `guanghui_7/TouchDrag8`：只有 `idle_enable`，`enable` 为 null ⇒ 修前**完全无门控**。
**运行时行为验证（2026-12-16 完成）**：`scripts/diag/verify_d35_live_cdp.py` 走 `cdp_helper` 动态端口（不碰 Nemesis 的 9333）8/8 PASS。wincu/browser lane 读不到 JS 内部出口，已由用户授权 CDP 替代。详见 §697 / `docs/D35_idle_focus_enable_true_source.md` §6.5。

## 2.15 Live2D 真源单一数据流 + 自动回归（2026-12-09）✅ 骨架完成
`build_l2d_behavior.py`（真源→`l2d_behavior/<model>.json`，127 成功/137 跳过）｜`validate_l2d_behavior.py`（覆盖完整性/语义自洽/旧数据对账三闸）｜**`regress_l2d_behavior.py`**（CDP 真实点击+读 core 参数+比对期望，FAIL>0 非零退出，CI 可用）｜`report_l2d_gaps.py`→`docs/L2D_GAP_REPORT.md`（画廊 136 模型/引用 3588/缺失 884/对齐 113）｜`docs/LIMITATIONS_LIVE2D.md`（6 类静默断链）+ `docs/PLAN_SINGLE_SOURCE_L2D.md`（A→D 迁移路径）｜页面只读接入 `__l2Behavior*`，`__l2UseBehavior!==1` 时行为不变。

**回归器 6 类 SKIP**：NEEDS_HOLD/OLD_CHAIN_INCOMPLETE/NO_GEOMETRY/TOO_TINY(n<50)/MUTEX_OTHER_ON/GROUP_NOT_IDLE1。动画场景（idle1）几何每帧漂移（n=60↔66、cy=672↔696），CDP 两命令间就移 24px ⇒ 改**页面内原子点击**（同帧取坐标+验证+派发；页面 0 处引用 isTrusted）。无 listener 模型（108/127）跳过逐区重载，省 85% 时间。
**本轮修的 5 个缺陷（证据）**：① `Segments` 是扁平数组 `[t0,v0, tag,t1,v1,…]`（按嵌套解析 ⇒ `stateParams=0`）；② `stateParams` 判据须「末值非零 + 交互动作写过 + **idle 不写成非零**」（只看前两条得 272 条噪声，加「idle 提过就剔」误杀符纸剩 2 条）；③ **同一 draw 真源多行必须聚合**（58 组合，最多 7 行；`zones[draw]=` 覆盖致 `aijier_4/TouchDrag1` 丢 `touch_drag1`）；④ **`skin_ids_for` 空集不能返回 None**（退化成不过滤 ⇒ `beianpudunii_2` 拿全库 2052 行、zones=122）；⑤ **回归需逐区重载页面**（`TouchDrag8/9` 互斥开关 `change=[[2,["TouchDrag9"],0]]`，顺序测互相清零致误报）。**澄清（不是 bug）**：点 `TouchDrag25` 后 23/24/25 三区 `vis` 全 false、`bbox` 移到 `[-32,-727]`，真源 `ata`/`react_condition` 均空 ⇒ moc3 keyform 响应，游戏行为，符合「判定区逐层出现并覆盖」。
## 3. 已加工资产清单

| 类别 | 文件数 | 大小 | 说明 |
|---|---|---|---|
| Paintings_v2 | 18,367 | 18.15 GB | ⛔ **已不在盘上**（2026-12-26 清理前实测并删除；sha256 清单 `.diag/cleanup_manifest_20261226.json`、样本 `fulami` 从源包重建逐字节一致）。v2 静态立绘，可由 `compose_paintings_v2.py` 重建（源包需重拉） |
| Spine_v2 | 1,531 文件 | 3.72 GB | ⛔ **已不在盘上**（2026-12-26 清理；`.diag/pipeline/Spine_v2` 与它同 inode 已同删；样本 `banerwei_2` 4/4 一致）。v2 Spine 提取，可由 `extract_spine_v2.py` 重建 |
| Live2D | 19,215 路径 | 9.29 GB | ⛔ **已不在盘上**（2026-12-26 清理；与 `third_party/siren/models` 同 inode，两份同删共释放 5.73 GiB；sha256 清单 `.diag/cleanup_manifest_20261226_live2d.json`）。可由 `rebuild_live2d_full.py --all --yes` 重建（源包需重拉） |
| Audio | 23,536 | 14.67 GB | ⛔ **已不在盘上**（2026-12-26 清理：BGM 567 wav + CV 2,055 wav + CV2 20,914 ogg；样本 `bgm-airraidalarm` 重建一致）。可由 `export_cue_audio.py` + `extract_cv_voice.py --all` 重建 |
| CG_v2 | 239 | 0.92 GB | ⛔ **已不在盘上**（2026-12-26 清理；样本 `2b_2`/`a2_2` 无头重导出 hash 均不同 ⇒ **非逐字节确定**，可重建）。可由 `cg_export.html`（8777 服务；`scripts/diag/run_cg_export.py --only … --redo`）重建 |
| gallery_v2 | 340 | ~0.19 GB | ✅ 现存（文档旧记 4,705 文件，实测 340 文件——缩略图等结构已变；硬链 5 个文件与 `gallery_src/` 正本共享） |
| gv_HEAD / gv_c47cf59 | — | — | ⛔ **2026-12-04 已删除**（§2.15）。原为 SIREN 差分用画廊快照副本，269 MB；删除前验证 `ship_l2d_tips.json` 可确定性重建（脚本实跑产物 MD5 与快照相同）且已写回 `gallery_v2/` |
| Paintingface | 13,910 | **1.40 GB** | ✅ 现存（文档旧未单列） |
| files/AssetBundles | — | — | ⚠️ **2026-12-26 用户已删源包**（可从模拟器重拉；删前 57,100 文件 / 28.20 GiB） |

（v1 旧产物与历次调试目录已清理；**2026-09-20 磁盘清理 126 项/7.3GB 与硬链接去重 531 文件/~358MB 的完整流水**（含"重复资产被画廊按文件名引用故不能删"的判据）见归档 A3 段与 `windows-hardlink-dedup-verify` 技能。**2026-12-26 清理后实测**：`Output/` 23,213 文件 / **2.60 GiB**；本轮删 Audio / Paintings_v2 / Spine_v2 / CG_v2 共 37.45 GiB，续删 Output/Live2D + third_party/siren/models 5.73 GiB（判据见 WF-241）。上述产物可由源包经对应脚本重建（CG 无头重导出非逐字节一致），非承重数据。）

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

### ✅ 2026-12-16 两条「未做」结案：react_condition 导出复核 + 阶梯段判据全库取证（详见 §700）
**react_condition 不是没导出**：`ship_l2d_map.json` 是**单行 JSON**（只有 1 个换行），按行 grep 必然误判。`json.load` 全库：带 `react` 字段 **57 行 / 57 模型（全部 `ignore_react=1`）**；`react_pos` **101 行 / 30 模型**，其中带 `react` 的 **0 行** ⇒ 两批零交集 ⇒ 对「跟随」零影响。导出 `build_ship_l2d_map.py:255-284`、消费 `index.html:7395-7409` + `:7525`，链路早已通。
**阶梯判据 0 漏判**：`:534` 当年「没命中」是 `:472 if USE_LINEAR` 早退造成的假象，配方 B 已绕开。全库 18,986,119 段：线性 56.09% / 贝塞尔 24.24% / **阶梯 19.67%（3,734,421 段，242/266 模型）**，贝塞尔实为阶梯 **0**。**与官方 SIREN 全库逐模型对拍（§702）**：阶梯为 0 的 24 个模型全是 `_hx`，官方这 24 个也是 0 阶梯（集合 24=24 完全一致）；「官方有阶梯 / 我方为 0」**0 例**、「官方为 0 / 我方有阶梯」**0 例**；`wuqi_3` 官方 36995 vs 我方 73990（恰 2 倍）。新增 `scripts/diag/audit_motion_segtype.py`（`--min-step-ratio` 卡占比下限）；阴性对照（`:462` 改 `if False:`）单模型阶梯 50081→5800，探针 **FAIL/exit 1**，有区分力。

### 🔴 Live2D 待办现状（2026-12-14 用户更正）⏳ T3 臀部特写件遮挡 / T4 `_partIds[0]='Part406'`≠`Part0` 部件名连错两轮。**✅ T5 ougen_8 手掌消失（mail）已解决**（当时未标注，用户确认）；wuqi_3:idle11 同类也已解决。⇒ 不拿已解决项做目视验证。详见 §682/§688
**✅ T1 已解决（2026-11-06，§316）**：真因**不是** motion3 数据层的定值曲线（§308 当时的定性错了），而是**主裁决点落错** —— `stateApply` 写在 `beforeModelUpdate`，值不进快照、帧末被 `loadParameters` 覆回。挪到 `afterMotionUpdate`（§311）后，`touch_drag3` 播放中 `Stock1/Stock2` 均保住 1，判据 `verify_t1_silk2.py` **10/10**。｜**✅ T2 已解决（§311/§320）**：`ShoseOff` 一个参数就控制两只鞋（不需要联动 `Param352`，旧结论已推翻，见 §306/§316）；§320 又修掉 `_wdvSkipIdx.add` 导致的「快照永久冻住、读回值 stale」（连点往返 7/7 → **0/8**）。｜🔴 仍待办：T3 播非 `idle8/9` 待机时被「臀部特写件」遮挡（疑似 §191 副作用）｜T4 系统性映射审计（`_partIds[0]='Part406'` ≠ `Part0`，部件名已连错两轮）｜T5 `ougen_8` 部分动作手掌消失（`mail` 最明显，**先读 `.diag/find_hand_*.py` 交叉核对**）。

**✅ 2026-12-16 符纸「重置后复活」结构性修复：三方案全做（①纯函数 / ②状态容器 / ③六处接线）**：**根因**=旧靠 `__l2StateHoldGen` 代次 + `__l2ResetSkipCapture` 跳过两道补丁闸门、授权绑 lastGroup ⇒ 重置后播任意动作把符纸值钉回；**修法**=① `gallery_src/l2d_param_flag.js` 抽 live2dpainting.lua `updateParameterUpdateFlag` 8 分支纯函数 + `writesParam`/`isWriterAction`，② `gallery_src/l2d_state_store.js` 有主人容器 `{value,startValue,owner,src}`（reset=值归位+owner清空），③ `gallery_src/index.html` 六处接线（script标签/store实例/owner读值/grant用真writer/删闸门/单一写回点）；**裁决**=`writesParam` 接 grant 阶段非写回层（zone toggle 不在 stateParams，按名过滤误杀，§216）；**判据**=`test_param_flag.py` 11/11 + `test_state_store.py` 6/6 + 取值链 `writes_param_valuechain_check.js ougen_8` 全 true + 活体 `verify_state_store_talisman.py`（外置 Edge）贴满→重置→播 idle21 不复活→重贴恢复→负面对照 owner 未清会复活 **5/5 PASS 有区分力**、Edge 0 残留。详见 SKILL §47 / TROUBLESHOOTING §701。
### ✅ 2026-11-13 T17 已解决：首页「分段导航」碍眼 = 注释泄漏
**根因**：`gallery_src/index.html` L9-L50 的 42 行 `/* */` 注释写在 `<head>` 里、`<style>` 之外
⇒ 浏览器当**纯文本**渲染 ⇒ 顶部被占 352px（`header.top` 360px）。
**修法**：改成 **HTML 注释 `<!-- -->`**（不改位置、行数不变）。
⚠️ 第一次试「搬进 `<style>`」炸了：注释正文自带 `*/` 提前终止 CSS ⇒ 38 行非法、页面全白（CSS 不支持嵌套注释）。判据三条一起验：内容不变 + 不渲染 + CSS 仍生效。
**判据**：`verify_t17_header_comment.py` ALL PASS —— 泄漏文本 1→0、`header.top` 360→8、
阴性对照（未修复备份）抓到 leakHits=1 ⇒ 有区分力。详见 TROUBLESHOOTING §577。
### ★ 2026-09-29 画廊视觉（Q 轮）已定稿并刷进正本 → 详见 [docs/archive/PROJECT_STATUS_q-round-visual_20261112.md](docs/archive/PROJECT_STATUS_q-round-visual_20261112.md)（2026-11-12 逐字外迁）
> 诊断产物/缓存均在 `.diag/`（不入库，本机可继续用）。画廊前端**直接改 `gallery_src/` 里的正本即生效**（与 `Output/gallery_v2/` 已硬链，2026-09-26 起 4/4）；`py -3 scripts/deploy_gallery.py --check` 查有没有静默断链，`--relink` 补链，默认模式是断链后的 copy 回退。换机器/清过 `Output/` 后先 `py -3 scripts/fetch_gallery_vendor.py` 补运行时库（只双击 `Output\gallery_v2\` 里的 bat）。
### 既有待办 → 详见 [docs/archive/PROJECT_STATUS_既有待办_20261108.md](docs/archive/PROJECT_STATUS_既有待办_20261108.md)

## 6.5 换工作目录 / 换机器 → **先读 [docs/HANDOVER_换目录交接_20261113.md](docs/HANDOVER_换目录交接_20261113.md)**（含 `check_paths.py` 报 720 个写死绝对路径的处置）

36. ✅ **Live2D「花瓣不下落 / 动作后半段冻住」第六~九轮已闭环**（2026-10-08→10-09，§123 追加-I…XIII / WF-36）：花瓣＝相位参数越界只硬钳不回绕（运行时补丁 ⑤ 按 ModF 取模，`gezi_2` 白名单 22 个）；「切动作瞬间部件闪一下」根因＝`Param25` 是两套互斥手部美术的开关。
     ⚠️ 两条本修法**没有回答**的遗留：`ArtMesh325-330` 在 `home` 实态仍全暗；snapswitch 表只有 `gezi_2` 一份且在 gitignore 的 `Output/` 里（全库 260 皮肤无表，需拍板）。 已作废别重走：环境层 §117 第四轮整体撤销；「家族级整族全灭退上一好值」第二层实测撤销。 ↳ 逐字流水已外迁 docs/archive/PROJECT_STATUS_6.36-6.37_取证流水_20261206.md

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
