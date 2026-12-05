# 画廊资源接入完整性审计 — 2026-12-06

> 触发：用户指出「画廊还没接入全部资源，比如 spine 和音声」，要求全盘复查。
> 方法：**只读实测**——盘上文件枚举 + HTTP 可达性（`http://127.0.0.1:8777`）+ 索引 JSON 逐字段核对。
> 所有结论都是本轮实测，不抄文档。

## 一、总账（9 类资源）

| # | 资源 | 盘上实际 | 画廊接入 | 判定 |
|---|---|---|---|---|
| 1 | Live2D | `Output/Live2D` 9,692 文件 / 4.72 GB | `index.json live2d=264`，页面渲染 | ✅ 完好 |
| 2 | 语音 CV2 | `Output/Audio/CV2` 20,914 ogg | `skin_voice.json` 21,885 条引用，**全部存在** | ✅ 完好 |
| 3 | Paintingface | `Output/Paintingface` 13,910 png | 页面 `/Paintingface/` 动态拼路径 | ✅ 完好 |
| 4 | 静态立绘 | `Output/Paintings_v2` 18,365 png / 18.15 GB | `index.json` 264 皮肤 `image` **全空**；`thumbs/` 目录**不存在** | ❌ 首页缩略图全空 |
| 5 | Spine 动态立绘 | `Output/Spine_v2` **不存在**（`Output/Spine` 仅剩 1 个 json） | `index.json spine=0`，`spineSkins` 全空；页面 `/Spine_v2/` **404** | ❌ 完全没接入 |
| 6 | 全屏 CG | `Output/CG_v2` **不存在** | `cg_export.html` 能跑但无产物 | ❌ 无产物 |
| 7 | 背景族 | `Output/Raw` **不存在**；`bg_meta.json`/`bg_thumbs/` **不存在** | `backgrounds.html` 打开即报「bg_meta.json 读不到」 | ❌ 背景页空 |
| 8 | BGM | `Output/Audio/BGM` 567 wav / 12.6 GB（`BGM_flac` 不存在） | `bgm.json` 561 首 url 全写 `../Audio/BGM_flac/*.flac` ⇒ **全部 404** | ❌ 数据链接错 |
| 9 | 运行库 vendor | 19/19 就位 | index/bgm/room3d 均可达 | ✅ 完好（本轮 B 已补） |

## 二、根因分两类

### A 类：数据/链接错（资源在盘上，可立即修，不需源包）

- **BGM 561 首全部 404**：`bgm.json` 的 `url` 字段写死 `.flac`，但 561 首同名 `.wav` **全在盘上**（逐条核对：561/561 存在，0 缺失）。
  - 修法：`bgm.json` 的 url 从 `.flac` 改 `.wav`（或服务器加 flac→wav 的重定向）；页面音频 MIME 已支持 wav。
  - 判据：改后 HTTP HEAD 561/561 返回 200，bgm.html 时长/进度条正常。

### B 类：产物缺失（源包已不在本机，无法重建）

`files` 是 Junction → `D:\备份\files`，**该目标不存在**。源包 `AssetBundles/` 整体不在盘上 ⇒ 以下三类只能从备份/旧机器拷回源包或从别处拿回产物，本机无法重跑生成脚本：

- **Spine_v2**（235 目录）→ 需 `extract_spine_v2.py` + 源包重提取
- **CG_v2**（234 张）→ 需 `cg_export.html` + Spine_v2 重导
- **Raw 背景 + bg_meta + bg_thumbs** → 需 `export_assets.py` 重导 Raw + `build_bg_meta.py` + `make_thumbs.py`；且 `inputs/gamecfg/bg_*.json` 6 个标注文件也不在盘上（与 `check_inputs.py` 的 8 项失败一致）
- **首页缩略图 thumbs/** → 需 `make_thumbs.py` + `image` 字段回填（`index.json` 264 皮肤 image 全空）。静态立绘本体在盘上（18,365 png），理论上只缺缩略图和索引字段，但 `make_thumbs.py` 的输入口径要确认是否依赖 Raw。

## 三、已排除的误报

- **语音不是缺口**：一度怀疑 CV2 链接坏，实测 21,885/21,885 引用全存在。
- **vendor 不是缺口**：本轮 B 已补 19/19 + import 闭包 PASS。
- **Live2D 不是缺口**：264 模型 + 全部交互机制在。

## 四、结论

画廊目前真正接好的是 **Live2D / 语音 / 表情差分** 三条线；用户点名的 **Spine** 完全没接（连产物带索引都没了），**音声**分两种：角色语音（CV2）完好，BGM 是链接错（wav 在、写成 flac）。
另有静态立绘缩略图、背景、CG 三类产物缺失，均因源包不在本机而无法就地重建。

## 五、下一步选项（待用户拍板）

1. **修 BGM 链接**（A 类，几分钟，可逆）：`bgm.json` 561 条 flac→wav，验 561/561 HTTP 200。
2. **找回源包/产物**：从备份或旧机器拷回 `files/AssetBundles` + 历史产物，再按脚本重导 Spine/CG/背景/缩略图。
3. **先只补缩略图**：静态立绘本体在盘上，单独跑 `make_thumbs.py` + 回填 `image` 字段让首页卡片有图（需先确认脚本输入口径）。

## 六、执行结果（2026-12-06 当轮，A + C 已闭环）

- **A 已做**：`fix_bgm_wav_urls.py` 把 `bgm.json` 561 条 url flac→wav；除 url 外字段零变化、
  counts 一致；HTTP 抽样 8/8 200（audio/wav）；`bgm_page_probe.py` 全判据 PASS——
  561 行恢复、真能播、时长 1:48（非 Infinity）、队列/模式正常。
- **C 已做**：`make_thumbs.py` 生成 18,364/18,364 缩略图（0 错）；
  `backfill_gallery_images.py` 给 264 皮肤中的 238 个回填 image（26 个 `_hx` 等无立绘保持空）；
  除 image 外零变化、index.js 同步；`verify_gallery_thumbs.py` 浏览器验收 PASS
  （卡片 118 / 已加载 63 / 破图 0）。
- BGM 中文名（40 首）/专辑（10 张）**保留未丢**——因走字段替换而非重跑 `build_bgm_index.py`
  （后者依赖已不存在的 `.diag/sharecfg_re/lua_json/`，会丢元数据）。

## 七、电视换台目视定性（附带结论，更正旧记录）

`make_tv_sheet.py` 逐档截 `touch_drag27=0..11` 的电视区拼图（`.diag/tv_sheet_20261206.png`）：
**画面是周期 3 循环**——`d27=0/3/6/9` 同一画面、`1/4/7/10` 同一、`2/5/8/11` 同一。
这印证用户此前「1-2-3 是对画面的简单说法」的说法。
⚠️ **更正**：`diag_tv_cycle_screen.py` 用「整屏 sha256 指纹」曾报「12 档全不同、无循环」——
该结论被拼图推翻，保留以免重犯：整屏指纹被呼吸/物理动画逐帧噪声污染，**判「电视画面」必须裁电视区**，
指纹法在此不适用（仪器口径错，不是数据结论）。

本文件先是只读审计，A/C 执行结果如上追加。
