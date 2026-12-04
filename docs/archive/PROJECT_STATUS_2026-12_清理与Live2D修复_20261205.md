# PROJECT_STATUS 外迁段：2026-12 全库清理 + Live2D 三修

> 外迁日期：2026-12-05（merge 上游时按体量红线处理）
> 原位置：`PROJECT_STATUS.md`，原第 378-674 行区间
> 规则：AGENTS.md「归档 = 逐字外迁，不是删除」——以下每一行都是原文，未改写。

<!-- ## 2.15 | 原第 539-674 行 -->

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


<!-- ## 2.16 | 原第 504-538 行 -->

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


<!-- ## 2.17 | 原第 456-503 行 -->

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


<!-- ## 2.14 | 原第 378-455 行 -->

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


<!-- ### 2.12 Live2D 六层真源还原（2026-11-15）✅ | 原第 340-364 行（第二轮外迁） -->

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

<!-- ### 2.11 L2D 互动机制全覆盖工程 ✅ 完成（2026-11-13） | 原第 317-339 行（第二轮外迁） -->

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



<!-- ### 2.5 Live2D 模型还原 ✅（2026-09-21 动作层重建；2026-09-22 补齐 9 个 bundle → 269 模型；2026-09-26 修 5 个贴图索引错绑） | 原第 264-282 行（第二轮外迁） -->

### 2.5 Live2D 模型还原 ✅（2026-09-21 动作层重建；2026-09-22 补齐 9 个 bundle → 269 模型；2026-09-26 修 5 个贴图索引错绑）
269/269 还原、纹理拼接正确、HitAreas 已全库补登真判定区。输出 `Output/Live2D/{舰名}/`，**4.7GB**（2026-09-24 实测，曲线补齐后从 ~3.9GB 涨上来）。脚本 `reconstruct_live2d.py` / `fix_model3.py` / `extract_motions.py`。
| 指标 | 数值 |
|---|---|
| motion 文件 | **8154** 条（0 未引用 / 0 悬空引用；shell 仅剩 7 条资产层真为空，见下） |
| 曲线总数 | **2,662,629**（2026-09-24 全量重导 944,136→2,662,615；2026-10-16 夜修段类型后全库重导 +14） |
| PartOpacity 换装曲线 | 79 模型（`gaoxiong_7` 3548 条、`kebensi_2` 2940 条、`chaijun_3` 2492 条等），此前整层丢弃 |
| 审计 | shell **7** / misassign **0** / `clips 8154`（`scripts/diag/l2d_motion_audit.py`，2026-09-24 全库） |
| HitAreas（model3） | min 3 / max 78 / mean 12.3，**无 0 判定区模型**（2026-09-24 `fix_model3.py` 全库补登 `Touch*`）。⚠️ 其中**多数框静止态落在画布外**（抽样 11 模型 323/379=85%）——那是**换装/互动按钮的停放位**，播对应动作时随部件进画面才可点，**不是脏数据、不得按几何批量删**（2026-09-27 逐动作组实测，见 §51 / `l2d_hit_offcanvas.py --sweep`） |
| 资产层真为空的 clip | 7（*_3 的 effect、wuqi_3 的 idle11 等），已从 model3 引用剔除 |
| 贴图索引顺序闸门 | **269/269 升序**（`scripts/diag/l2d_texorder_check.py`，退出码即判据；2026-09-26 修掉 5 个乱序，见 §40） |
| 贴图完整性对账 | **269/269 全绿**：源 bundle `Texture2D` 清单 vs 磁盘 PNG，missing 0 / extra 0 / 非 `texture_%02d` 命名 0（`scripts/diag/l2d_tex_completeness.py`）。⚠️ 其中 **51/269 源枚举序 ≠ 编号序**，全靠 `fix_model3.py` 归一化兜住——该步骤是承重的，不可省 |
| 目视覆盖（Live2D 画面） | **26/269**，按 `(moc3 版本 × 贴图数)` 15 桶**全覆盖**、零新增破损；⚠️ 只覆盖"贴图绑定"这一类，其余 243 个未目视 |
> **2026-09-21 根因重建**：旧产物 5037/8154 条是 `"Curves": []` 空壳、其余曲线名全部错位（按位置猜），现按 `genericBindings[i].path == crc32("Parameters/<名>")` 权威映射重建。见 §17。
已知限制：StreamedClip 未完全逆向；HitAreas 用 moc3 `Touch<X>` drawable 而非官方 `CubismRaycastable` 真点击区（**2026-09-22 §6.11 修后全部 269 模型均带真实 HitAreas**，仅 `z46_3` Special 框嵌 Body 属模型自带歧义）；0.226% 绑定（疑 Drawable 颜色）运行时无对应 target，跳过。
> **网页交互层状态（2026-09-23 §6.12 + §21）**：四边形命中、idle 运行时循环、交叉淡化、关闭假呼吸层，含判定区/参数检查器；改前端前**必读 WF-16**。✅ 2026-10-16：暂停、0.1×–2×、一键去背景、水波三页共用（§144/WF-43）。✅ 2026-10-30：Stepped 解析修复，本宁顿 idle 45/45、effect 33/33，gezi_2 62/62（§192）；gezi 两条停留链 `touch_idle12→idle12` / `touch_idle1→idle7` 均过（§193）；gezi Override 与参考换入均已回退；常量越界误回绕已修（§198），其他模型未改。
> ✅ 四条已闭环事故注记（判定区幽灵标签 **§51**｜语音被掐 **§41**｜代理指标假绿灯 **§40**｜全量重导覆写事故 **§25**）已外迁 A15 段；目视覆盖 26/269 见上表同一行，不重复。
> ⚠️ **动效验证必须在播放窗口内高频采样**：运行时把每条 idle 解析成 `isLoop:false`（全 269 模型一致的既有特性），idle 只播一次即回静；等 ~12s 后两次快照比对会因短 idle(5~8s) 已播完而假报 `moved=0`。


<!-- ## 2.13 互动/渲染异常离线扫描（2026-11-18）✅ 工具落地 | 原第 310-322 行（第三轮外迁） -->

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


<!-- ### 2.10 真源规格表验收（behavior_spec） ✅ 全量跑完 + 停止条件2 达成（2026-11-12 用户拍板收口 ≥90%） | 原第 287-298 行（第三轮外迁） -->

### 2.10 真源规格表验收（behavior_spec） ✅ 全量跑完 + 停止条件2 达成（2026-11-12 用户拍板收口 ≥90%）

> **详细数据与逐条目录已归档 → [docs/archive/PROJECT_STATUS_2.10_真源规格表验收_20261115.md](docs/archive/PROJECT_STATUS_2.10_真源规格表验收_20261115.md)**

| 指标 | 数值 |
|---|---|
| 规格总数（跨模型）| **2410** 条（`docs/spec/behavior_spec_multi.json`）|
| 全库模型盘点 | 238 个可建 / 101 个环境缺口 / **0** 真构建失败 |
| 停止条件2 全量通过率 | **90.33%（2158/2389）**，覆盖率 100% |
| 全量分布 | PASS 2158 / FAIL 28 / CONFOUNDED 188 / ERROR 15 |
| 闸门②③ | 两段都过（六类覆盖全集、无 SKIP、无 ND）|


<!-- ### 仓库治理 ✅ | 原第 220-240 行（第三轮外迁） -->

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


<!-- §6.5 换目录要点 | 原第 412-419 行（第四轮外迁） -->


> 2026-11-13 新增。要点：
> · **36 GB 的 `files/` + `Output/` 不在 git**（gitignore，`files/` 28.13 GB + `Output/` 7.80 GB，2026-12-01 实测），换目录要么整盘拷、要么按管线重建
> · 唯一「丢了不可复原」的是 **`inputs/azdata/*.json`**（台账 `MANIFEST.json`，游戏版本 9.7.429）⇒ 先单独备份
> · 换目录后必跑四件：`check_env.py` / `deploy_gallery.py --check`（跨盘拷贝**必然断硬链**）/ `install_git_hooks.py --check` / 设 `AL_*` 环境变量
> · ⚠️ `check_paths.py` 报 **720 个文件写死绝对路径**（含本轮新增 5 个）⇒ 换目录后这些脚本会因路径不存在报错，
>   需专门排一轮改用 `scripts.paths`（批量改造，不宜在换目录当口做）

