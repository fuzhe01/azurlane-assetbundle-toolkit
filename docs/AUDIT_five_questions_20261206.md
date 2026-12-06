# 五问审计 · 2026-12-06

> 用户五问：①轮播是不是少数 Live2D 才有 ②目视浏览器渲染为何不对、用默认浏览器 ③和谐资源 ④为何轮播要用户发现、还有无机制遗漏 ⑤腓特烈问题为何久修不好。
> 四路只读调查 + 本地实测。所有结论带证据。未改任何产品代码。

## 更正公告（必须先读）

**上一轮我说「游戏真源是动作播完随机换待机、我们是定时器每 8 秒强切、两者机制不同」——前半句错，已被推翻。**
真源 `idleActions` 恒 1 元素、随机取值未被消费（死代码），**游戏没有随机换待机制**。
证据：`D:\AzurLaneLuaScripts\CN\gamecfg\assistantinfo.lua:363-365` +
`live2dpainting.lua:1016-1020`（`slot1` 取出后不用，下一行硬编码 `play("idle",true)`）。
⇒ 轮播池是我们自建功能，不是"补真源遗漏"。旧结论保留以免重犯。

---

## Q1 轮播机制是不是只有少数 Live2D 才有？

**答：游戏里根本没有这个机制（不是"少数角色有"，是 0 个角色有）。**

- `assistantinfo.lua:363-365`：`slot1.idleActions = { slot1.action2Id.idle }` —— 全局唯一 1 元素。
- `live2dpainting.lua:1016-1020`：`math.ceil(math.random(#idleActions))` 结果未被消费，硬编码播 `"idle"` ⇒ 死代码。
- `live2dpainting.lua:693-704`：`FinishAction` 只是动作播完回 idle 的单次重播，无定时器。
- 配置侧（`D:\AzurLaneData\CN\ShareCfg\ship_l2d.json` 3900 行权威口径）：
  `idle_enable`/`idle_ignore` 各 **1 行**（同一行 `guanghui_7/TouchDrag8`），
  `repeat_flag` 1 行（数据不可达），`active_list` 0 行。
  `action_trigger_active.idle` 数字形态 1095 行、list（随机表）形态 **10 行**——这 10 行才是"点击后按待机号切动作"的真配置，但与自由轮播无关。
  10 行样本：`10151101 [1,2,3]`、`19903207 [4,6,7]`、`89903101 [1,10,11,12,13]` 等。
- 我们的轮播池：`gallery_src/index.html:3629-3736` 自建，pool size 20、8 秒强切，实测 24 秒内 idle13→idle12→idle16。

## Q2 浏览器渲染为何不对 / 用默认浏览器

**答：不是 WebGL 或库的问题，是两边看的不是同一个角色。**

- 用户默认 Edge（hwnd 591668 / pid 19684）与 agent 浏览器（hwnd 329934 / pid 11992）都开画廊 + SIREN 两 tab。
- 两边同为 Edg/158、同为 RTX 4070 D3D11（非 SwiftShader）、vendor 19/19 同哈希、贴图 4096²×3 全部加载、drawable 1651。
- 但 URL 都写 `ship=feiteliekaer_4` 时，用户 Edge 里**手动点到了 gezi_2**（SPA 切角色不改 URL），agent 停在 feiteliekaer_4 ⇒ 目视必然"不对"。
- 结论：agent 走真 GPU，不要再用"SwiftShader 差异"解释；目视只用默认浏览器，且每次确认页面标题角色名一致。
- 服务已就绪：画廊 8777、SIREN 5180，用户 Edge 两 tab 已开，Ctrl+1/Ctrl+2 切换；要并排需拖一个 tab 到新窗口再 Win+←/→。

## Q3 和谐资源过滤

**答：静态线已清零，唯一泄漏面是 Live2D——26 个 `_hx` 还在索引里，前端无筛选。**

- Live2D 模型目录 264，其中 `_hx` **26 个**；index.json 皮肤 264，其中 `_hx` **26 个**（label 含"和谐版"），全部可点播。
- 游戏真源白名单 `D:\AzurLaneLuaScripts\CN\sharecfg\l2dhx.lua:9-34` 恰好 **26 条**，与我们盘上 26 个 `_hx` 目录 **1:1 零差异**；运行时 `HXSet.isHx()` 默认开启，把加载路径切成 `<name>_hx`。
- 静态线：`scripts/run_v2_full.py:40-42,66-81` 的 `SKIP_HX=True` 在源头跳过 402 个 `_hx` 主包；Paintings_v2 18,364 张 png 中 `_hx` **0**，thumbs 18,364 张 webp 中 `_hx` **0**；26 个 `_hx` 皮肤正是回填后 image 为空的那批。
- 静态 CG 去和谐走的是另一条路线：prefab `parts.json` 权威分层（`extract_spine_v2.py:157-206`），修掉"15 对本体/`_hx` 逐像素相同"；但 `Output/CG_v2` 当前不在盘，无法复核用户所说"已去除"。
- 推荐方案：**精确回填式过滤**（同 backfill_gallery_images.py 的做法，绝不重跑 build_gallery_index 全量——那会变 2412 船）。三条件判定：`key.endswith('_hx')` + label 含"和谐版" + key 在 `l2dhx.lua` 白名单；从 index.json/js 的 `ships[].skins` 移除 26 条，同步清 `live2dSkins`，重算 counts 264→238，其它字段逐字不动；被过滤清单落盘、备份、零回退 diff 校验。
- 注意：`z23` 在发布子集里只有 `z23_hx` 一个皮肤，移除后变 0 皮肤卡，需一并处理（台账记一笔）。

## Q4 为何轮播要用户发现 / 还有无机制遗漏

**答：轮播不是遗漏（是我们自建功能边界没写清）；但逐字段审计确实翻出 1 个新字段级遗漏。**

- 67/67 对账表是**函数级**，管不到"配置字段读一次就用掉"的机制——这是为什么轮播这类自建功能没进对账，也是为什么字段遗漏没被发现。
- 本次新增发现：`action_trigger_active.idle_focus` —— 真源 `live2dpainting.lua:290,304-308,321`，**208 行 / 35 模型**，我们导出器+页面**零命中**。但 208 行 `action="idle"` 非空 ⇒ 强制设 idle 分支不可达；只剩 `live2dActionChange(false)` 副作用。建议列"已发现未裁定"，不做 P0。
- 已覆盖 19 项（enable/ignore、listener_data、limit_time、ignore_action/react、save_parameter、revert、type12 左开右闭、type10 trigger、offset_circle、relation、gyro、smooth、parts_data、click_cd 等，逐条带行号见子代理报告）。
- 已裁定不适用/不可达 7 项：change_focus（0 行）、idle_enable/ignore（各 1 行且不可达）、active_list（0 行）、repeat_flag（1 行不可达）、shop_action（独立场景）、l2d_drag_rate（常量等价）、idleActions（死代码）。
- 根因：裁定散落在 GAPS/SPEC/TROUBLESHOOTING/MECHANISM_PARITY 四份文档，没有一张"配置字段 → 实现"总表 ⇒ 下次还会重复追问。

## Q5 腓特烈为何久修不好 / 游戏怎么做 / 如何还原

**答：四层原因叠加，多数现象已定性，只剩电视负值参数口径一条未闭环。**

为什么久修不好：①机制是 16 type × 数据 kind × 参数联动 × 门控的四层组合；②同一字段多形态（state_sets 键既可是动作名也可是区名，20 模型曾静默失效）；③判据长期只看正向 + 整屏指纹被呼吸噪声污染；④一批现象本就不是缺陷（首播残影、d27"12 档"、灰块、95 个画布外判定区）。

游戏真源做法（逐行）：
- `TouchDrag23/24` 点击 → `checkClickAction`（live2ddrag.lua:1401-1441）→ type2 分支广播 `ON_ACTION_DRAG_CLICK`（:1022-1027）→ 扇出所有 drag（live2dpainting.lua:606-614）。
- `touch_drag27` 的 type7 行 `state_sets={TouchDrag23:1, TouchDrag24:-1}`，`listener_data.change` 同形态 → `getChangeCheckName` 按**区名**匹配（:215-233）→ mode1 累加持久目标值（:147-148）→ `fixParameterTargetValue`（:907-925，无模运算）→ `setTargetValue`（:573-577）。
- 画面是**周期 3 循环**（12-06 裁电视区拼图目视确认），非 12 档不同。

还原状态：已修并验证——GetTouchPart 按坐标、ignore_action 点击门、无 action 区广播、累加基准=持久目标、type=3 常量、saveData 段级守卫、点击四态机（deferred+1 PASS）。
未闭环：①电视换台 `-1` 与 range `[0,1]` 的口径；②`prepareTargetValue`（0 行数据）；③`getRelationSaveData` 键名与真源不同（存档不互通）。
非缺陷勿改：首播残影、d27 12 档、灰块（`Param68` 在 ship_l2d 0 行）、分屏线 `Param75` 假设（IL2CPP 全文否证）、画布外判定区。

---

## 待拍板（按价值排序）

1. **轮播池处置**（Q1/更正）：加默认关闭开关 + 手动开，还是保留现状。
2. **和谐资源精确过滤**（Q3）：从索引摘 26 条，含 z23 特例。
3. **字段总表**（Q4）：把四处裁定收进一张"配置字段→实现"表。
4. `idle_focus` 接不接（低优先，现有数据无可见差别）。

本文件为审计报告，未改任何产品代码。
