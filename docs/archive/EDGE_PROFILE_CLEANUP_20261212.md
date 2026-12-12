# Edge profile 清理台账（2026-12-12）

清理对象：`.diag/` 下 27 个 Edge 浏览器 profile 目录（合计 4305 MB）。
识别特征：目录内有 `Default/Preferences` 或 `Default/Cache*`。
内容：Ad Blocking / Autofill / Cache / GPUPersistentCache 等浏览器运行时缓存，无唯一产物。

| 目录 | MB |
|---|---:|
| audit_r2_dbg_qiye | 512.40 |
| audit_r2_guanghui | 503.00 |
| edge_reg_wuzang_3,qiye_10,guanghui_7_2 | 471.10 |
| edge_reg_wuzang_3,qiye_10,guanghui_7_1 | 470.80 |
| audit_r2_dbg_suw2 | 141.50 |
| audit_r2_qiye | 129.00 |
| audit_r2_dbg_suw | 126.10 |
| audit_r2_profile_wuzang | 125.90 |
| audit_r2_abl_t13 | 125.00 |
| audit_r2_abl_wuzang | 122.70 |
| fin_wuzang | 122.60 |
| audit_f_wuzang | 122.40 |
| audit_r2_suweiai | 122.00 |
| fin_qiye2 | 121.80 |
| fin_suw | 120.60 |
| abl_d26 | 119.60 |
| audit_r2_dbg_suw3 | 119.00 |
| fin_qiye | 116.80 |
| fin_guanghui | 115.50 |
| audit_prof_9899 | 94.00 |
| audit_prof_9897 | 90.50 |
| audit_prof_9900 | 85.90 |
| audit_prof_9896 | 77.40 |
| idstr | 64.70 |
| chrome_c1s_9535 | 55.90 |
| chrome_c1s_9705 | 14.40 |
| chrome_c1s_9837 | 14.40 |

判据（清理前核实）：
- 当前无我起的 Edge 实例（命令行含 azdiag / edge_zero_cdp 的进程为 0）。
- 白名单 `inputs/azdata/*` 不在 .diag 下，不触及。
- profile 内全是浏览器缓存，不像 `*.json` / `*.py` 那样承载唯一产物。

清理方式：逐目录 `Remove-Item -Recurse -Force`，完成后复扫确认 0 个。

## 执行结果（2026-12-12）

- 27 个 Edge profile 目录全部删除，**实测释放 4305.1 MB（4.2 GB）**，复扫剩余 0 个。
- 另发现 `.diag/pipeline/{Spine_v2,Raw}` 是 `Output/{Spine_v2,Raw}` 的**完整逐字节重复副本**
  （1531 / 1410 文件，文件数与总大小完全一致，抽样 md5 相同）。
  因管线 `update_pipeline.py:2224` 把 `.diag/pipeline/Spine_v2` 作为正式 step 3 输出目标，
  **不能删路径**，改为硬链接去重：`scripts/diag/dedup_diag_pipeline.py`
  （先单文件自测 inode+sha，再全量 2940 文件逐字节核对，`os.link`+`os.replace`，回读校验）
  ⇒ **零失败，释放约 5.40 GB**，两条路径都保留、文件内容不变。

合计本轮清理 **约 9.7 GB**（Edge profile 4.2 GB + pipeline 重复硬链 5.4 GB）。

### 未清理的大件及原因（避免下个会话重复评估）

| 目录 | 体积 | 为什么不清理 |
|---|---|---|
| `files/AssetBundles` | 28.8 GB | **原始源包**，WF-15 承重文件，删了不可复原 |
| `Output/Paintings_v2` | 18.2 GB | 立绘成品，画廊在用，全量重导 4-6 小时 |
| `Output/Audio/BGM` | 12.3 GB | 567 首 wav；`build_bgm_index.py` / `rebuild_labels.py` / 画廊 BGM 页**在用**（旧文档「零引用」结论已过时） |
| `Output/Live2D` | 4.7 GB | Live2D 模型成品，画廊在用 |
| `.diag/cleanup` | 40 MB | 历史归档 zip，是唯一副本的安全网，保留 |

`Output` 内另有 190 组逐字节重复（理论 1.03 GB，主要是 `*_hx` 变体复用贴图），
占 45 GB 的 2.3% —— 按技能第 0 步判据「去重不是杠杆」，本轮**不做**，留待产物大更新时顺手处理。

## 附：`.agent-teams/` 清理（2026-12-12）

`.agent-teams/l2d-audit/` 是 12-09 的旧 AgentTeams 团队状态（1 成员 idle / 2 任务已终结，
`team.json` + `inbox/captain.jsonl` + `inbox/reviewer.jsonl`，共 45 KB）。
清理前核实：匹配 `agent-teams` 的 2 个进程就是本次 grep 命令自身，无活跃团队；
inbox 里的审核结论（t1 reject→captain 反驳→reviewer 撤回 P0、t2 pass）已固化进 BATCH17 系列文档。

处置：打包到 `.diag/cleanup/agent_teams_l2d-audit_20261209.zip`（21.7 KB，3 文件逐项回读校验通过），
删除 `.agent-teams/`，并在 `.gitignore` 加规则防止运行时状态再次冒出来。
