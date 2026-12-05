# PROJECT_STATUS §7 历史项目段（外迁存档）

> 原位置：`PROJECT_STATUS.md` 第 456-472 行（2026-12-06 外迁，
> 目的：PROJECT_STATUS 超 460 行预算，按 WF-39 把「已完成/已撤销的历史项目」移出）。
> 详细取证仍在 §2.3 / §118 / §121 / WF-33 / WF-35 与归档 A26 段。

---

<!-- ⑤ 拼音桥 / ⑥ 背景库 P0-P4 / ⑦ P5 已撤销 | 原第 456-472 行 -->

      拼音整值（`lazy_pinyin` 比 773 张表的中文短名）✅ 已发布 `inputs/gamecfg/bg_root_labels.json`：
      213 根里唯一命中 **18 组 / 150 张**，多义（`yujin` = 余烬/浴巾）一律不发；
      把词根当字段整值反查同行中文名 ❌ 已否证（命中 12 组多为错配：`night`→「休息或其它」、`commander`→「装扮」），别再跑；
      ⇒ 2026-10-19 补了**两条拼音桥**（`activity_sp_story.story` → `memory_group.title`；`child2_ending.performance` → 养成计划名）+ `category` 类目档：英文根 **70→9 个**（`bsmre`/`fujinwan`/`storymap_*` 等零引用根保留英文）；③ **换机器/清过盘之后要按序重跑**：`tools/sharecfg_re/41_export_lua_tables.py`（产 `.diag/sharecfg_re/lua_json/`）→ `49_publish_bg_scene.py` → `50_publish_bg_roots.py`（词根中文词典）→ `scripts/ocr_bg_tip_titles.py`（需 `rapidocr_onnxruntime`）→ `scripts/build_bg_meta.py` → `scripts/make_bg_thumbs.py`，然后 `deploy_gallery.py`；两份 `inputs/gamecfg/bg_*.json` 是 gitignore 的产物、**台账在 `MANIFEST.json`**，跑前先 `scripts/diag/check_inputs.py`；④ 页面依赖 `Output/Raw/`（已进 WF-15 承重白名单），个别包补导用 `export_assets.py --target <类目> --only <包名>`，别整类目重导覆写已验证产物；⑤ **探针瞬时红要重跑再判**：本机同时压着多个后台标注代理、或别的会话正在写 `gallery_src/index.html` 时，
     `原图真的解出像素`（等 2.5s 解码）与 `index.html 入口按钮` 会各红一次——实测三连跑 红/红/绿，
     **别把瞬时红当回归**，更不要在它红着的时候去改判据。
⑥ **背景库改造 P0~P4 全部收官（P2 于 2026-10-07 落地）**：四期现状见 **§2.3**；导出层取证 **§118** /
     流程 **WF-33**；P2 的口径与实现流水（1,305 格标注、17 格裁定、发布件、标注正本入库、schema 3、探针三组判据、两条别再走的路）**已逐字外迁 A26 段**。结论一句话：有角色 535 / 无角色 770，从没标注过的 604 张用「缺字段」表达（绝不补 0）。
⑦ **背景库 P5「AI 超分」：做完 263 张后被用户整体否决 ⇒ 已彻底撤销，不留半成品（2026-10-08）**。
     取证先立住「糊在包里不在管线上」（抽样 130/130「导出即包内最大纹理」、源纹理 ASTC ≈3.5bpp、
     详情与全屏本就走原生 PNG），产物四条复核也全绿过；但用户看过成图裁定「细节被超分得不像样，
     不要超分了」⇒ **清理到只剩记录**：`Output/Raw_hd/`(2.1 GB)、`.diag/hd_test/`(18 MB)、
     `tools/upscale/`(310 MB venv+权重)、三个脚本（批处理 / 复核器 / 选型对比条）、
     以及 `build_bg_meta.py` 里整套 HD 逻辑（`--with-hd`、`img_hd`、两条闸门、`hd` 顶层键）
     **全部删除**，索引顶层键已回到 P2 时期的 12 键形状；要复原得从 `git show b86825b:scripts/...` 取。
     「原资产到底还能不能更清晰」的三条回答与**孪生扫描自我推翻**（数值全过的 6 对目视后 0 对可用）见 **§121**；
     本轮最大失误记在 **WF-35** 第 9 条：**样张给成了看不见缺陷的尺度**，等于把裁定放在没法裁的样本上。