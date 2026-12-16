# 皮肤数量口径：`_hx` 的来源、manifest 与 catalog 的差异

## 一句话结论

`_hx` 是游戏真源里本来就有的和谐版皮肤，数据不是现造的；`/models/manifest.json` 实时扫盘、侧栏 catalog 是静态清单，两者数据源不同，所以「manifest 有 266 条、侧栏点不到 26 个 `_hx`」是预期现象，不是坏链。

## 数量口径（2026-12-16 实测）

| 层 | 数量 | 数据源 |
|---|---|---|
| `files/AssetBundles/live2d/` 里的 live2d bundle | 273 | 游戏资源包（含 26 个 `_hx`） |
| 其中 catalog 里 ani/l2d 标记全空、不可复用 | 7 | `biaoqiang/lafei/lingbo/mingshi/moluotuofu_2/nabulesi_3/xuefeng`（均非 `_hx`） |
| `models/<char>/<skin>/<skin>.model3.json` 产物目录 | 266 | 273−7 |
| `/models/manifest.json` 实时扫描结果 | 266 | `scripts/dev/models.js` 的 `scanModels()`，每次请求实时扫 `models/` |
| `public/catalog.json`（侧栏 tabs 数据源） | 464 条，其中 `_hx` **0** | 上游版本 `0.0.1701` 的静态清单，`App.vue` 的 `tabs` computed 消费它 |

旧文档里的 269 是早期口径，已作废。

## 26 个 `_hx` 的真实来源（时间链实测）

1. **游戏资源包自带**：`files/AssetBundles/live2d/<skin>_hx`（如 `abeikelongbi_3_hx`，4.95 MB）`LastWriteTime` 均 2026-10-08 20:42，和普通皮肤 bundle 同批。
2. **权威白名单 1:1 对齐**：母项目 `inputs/gamecfg/l2dhx.json`（26 键，源自游戏真源 `l2dhx.lua:9-34`）。实测这 26 键各加 `_hx` 后缀 = 盘上 26 个 bundle，缺失 0、多余 0。审计台账 `docs/audit/hx_filter_ledger_20261206.md` 记着同样的 1:1 结论。
3. **画廊烘焙产物早就在**：`Output/Live2D/*_hx/` 目录 2026-11-04 建立，moc3 文件 11-04；`defaults/interaction/l2d` 等元数据 2026-12-13 17:16 重烘（WF-233 孤本换未和谐版那次）。
4. **SIREN 侧目录是本次全量新建**：`third_party/siren/models/<char>/*_hx/` 的 `CreationTime` 全为 2026-12-16 03:55–03:59。这是本子项目第一次把 26 个 `_hx` 纳入模型目录；它们通过硬链复用画廊产物（`gallery-l2d-reuse.md`），**没有新提取任何原始数据**。

## 三处「收录」不是一回事

- **画廊前端索引没收录**：母项目 `Output/gallery_v2/index.json` 在 2026-12-06 按白名单精确摘除了这 26 个 Live2D 和谐版（见 `hx_filter_ledger_20261206.md`，备份 `index.json.bak-pre-hxfilter-20261206`）。当前 index.json 里仍出现的 60 处 `_hx` 是 Spine/CG 线的另一批 id（如 `bawu_2_hx`），不是这 26 个 Live2D。
- **SIREN catalog 没收录**：`public/catalog.json` 464 条里 `_hx` 为 0；`App.vue` 的 `tabs` computed 只消费 catalog，`_hx` 因此不会出现在侧栏（运行时脚本点它会 `CARD_NOT_FOUND`）。`manifest.json` 收录与否跟侧栏无关。
- **模型目录已收录**：`scanModels()` 只看 `models/` 下有没有 `<skin>.model3.json`，所以 26 个 `_hx` 全部进了 manifest（资源级可用），但 UI 没有入口。

## 验证方法（可 grep / 可跑）

- 白名单 ↔ bundle：`inputs/gamecfg/l2dhx.json` 键集 + `_hx` 后缀，与 `files/AssetBundles/live2d/` 文件名集合对比，应 1:1 零差。
- manifest：`GET http://127.0.0.1:5199/models/manifest.json`，应有 266 条且含全部 `_hx`。
- catalog：`public/catalog.json` 的 `entries[].painting` 含 `hx` 应为 0。
- 资源级验证 `_hx`：不走侧栏，直接 HTTP 取 `models/<char>/<skin>/<skin>.model3.json` + `.moc3`，应 200。
