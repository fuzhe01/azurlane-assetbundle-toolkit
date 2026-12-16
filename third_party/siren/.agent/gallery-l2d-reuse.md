# 复用画廊已烘焙 Live2D：全量推广与运行时验收

母项目脚本正本在 `scripts/diag/`（不在本子项目内），本页只记和 SIREN 目录、manifest、catalog 直接相关的运行机制与判据。

## 链了什么、保留了什么

- 硬链到画廊产物：`*.moc3` / `motions/*.motion3.json` / `textures/*.png`——与 `Output/Live2D/<skin>/` 同 inode、`nlink>=2`、sha256 逐字节一致。
- 保留 SIREN 专属元数据：`model3.json`（本侧 17 组/HitAreas）、`physics3.json`、`defaults.json`、`l2d.json`、`interaction.json`、`fades.json`、`char.json`、`inventory.json`。画廊版 `model3.json` 是 110 组/驼峰结构，照搬会破坏本侧运行时分组和命中，不能整目录镜像。

## 相关符号与实现

| 主题 | 文件 + 符号 |
|---|---|
| 单皮肤 dry-run/apply/verify/restore | `scripts/diag/siren_reuse_gallery_l2d.py` 的 `plan()` / `do_apply()` / `do_verify()` / `do_restore()` |
| 角色目录解析（含 `_hx`） | 同文件 `char_name()`：先去 `_hx`，再去尾数字。`abeikelongbi_3_hx` → `abeikelongbi`；顺序反了会推成 `abeikelongbi_3_hx` 错目录，`plan()` 读空 motions 导致 apply 假失败 |
| 批量映射 | `scripts/diag/siren_bulk_reuse.py` 的 `build_map()`：266 条，每项 `{skin,char,bundle,out_dir}`，落 `.diag/siren_bulk_map.json` |
| 批量驱动 | 同文件 `main()`：逐条 `node scripts/extract.js <bundle完整路径> <out_dir>` → `siren_reuse_gallery_l2d.py --apply` → `--verify`；四模式 `--map-only/--limit/全量/--verify-only`；汇总行 `BULK_REUSE_SUMMARY total=266 done=N fail=N verify_ok=N` |
| manifest 实时扫描 | `scripts/dev/models.js` 的 `scanModels()`；dev server `/manifest.json` 每次请求扫 `models/`，故新增/删除皮肤目录无需重启 dev server |
| 侧栏数据源 | `src/App.vue` 的 `tabs` computed：只来自 `public/catalog.json` 的 `entries`，不读 manifest |

## 判据（改动后必须实测）

1. **静态**：每皮肤 `--verify` 全过——ino 相同 + nlink≥2 + sha256 一致 + 保留元数据未变。全量实测 266/266 PASS，批次汇总 `done=259 fail=0 verify_ok=259`（4 试点 + 3 小样本靠只读 verify 续跑跳过）。
2. **阴性对照**：把任一已链文件换成独立 inode（`copy2` 到 tmp 再 `os.replace` 覆盖，不能直接 `copy2` _dst_——那会覆盖同一 inode 造成假绿），verify 必须变红；重链后变绿。实测绿→红→绿有效。
3. **运行时实播**：`scripts/diag/siren_hardlink_runtime_verify.py` 从侧栏真点皮肤卡 → 读 `motionManager.definitions` → 点状态栏动作卡 → 轮询 `motionManager.state.currentGroup` 跟随。实测 `sailimiye_2`（142 文件）/`adaerbote_2` 的 login 组跟随 PASS；不存在的皮肤 id 判据红。DOM 组名要 `replace(/\s+/g,'')` 去 SVG 图标字符，并与产品 `triggerItems` 逐项对照（`siren_trigger_dom_check.py`）。
4. **`_hx` 特殊**：catalog 0 条 ⇒ 侧栏选不到，`CARD_NOT_FOUND` 与硬链无关。改用资源级判据：静态 verify PASS + manifest 有条目 + HTTP 取 model3/moc3 为 200。

## 踩坑

- `extract.js` 的 `charName()` 只去尾数字、不认 `_hx`，外层映射与 verify 脚本的 `char_name()` 必须自己先去 `_hx` 再去尾数字，两边对齐。
- 续跑靠对每条先跑只读 verify，通过的跳过 apply，避免重复 apply 覆盖备份判断。
- 长跑判完成只看脚本自己的汇总行 + 真失败行（匹配 `  FAIL `，不要拿汇总里的 `fail=0` 字样当失败），不看泛化 grep / exit=0 / 日志行数。
- `.diag/siren_reuse_backup/` 是唯一回滚点，不要清；`--restore` 后为独立副本（verify 应变红），再次 `--apply` 复用备份重建硬链。

## 实证时间线

- commit `a8295b2`：4 样本运行时实播验收闭环 + verify 判据修复。
- commit `055c9d7`（2026-12-16）：全量 266 完成 + `_hx` 路径修复；本页与 `models-and-catalog.md` 即据此回写。
