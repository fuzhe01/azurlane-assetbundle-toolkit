# 五问审计 · 2026-12-06

> 用户五问：①轮播是不是少数 Live2D 才有 ②目视浏览器渲染为何不对、用默认浏览器 ③和谐资源 ④为何轮播要用户发现、还有无机制遗漏 ⑤腓特烈问题为何久修不好。
> 四路只读调查 + 本地实测。所有结论带证据。未改任何产品代码。

## 更正公告（必须先读）—— 三轮判定演进，最终以第三轮为准

**第一轮（12-06 早）**：我说"游戏真源是动作播完随机换待机、我们是定时器每 8 秒强切、机制不同"。

**第二轮（12-06 中，被推翻）**：查了 `live2dpainting.lua:1016-1020` 的 `idleActions`（恒 1 元素、随机结果未被消费），据此说"**游戏没有随机换待机制**"。**这条是错的**——查错了场景类。

**第三轮（12-06 晚，最终结论，用户从头到尾正确）**：游戏**确实有**默认待机定时随机轮播，在主界面场景 `view/newmain/view/painting/`，我第二轮完全没读这个目录：
- `mainbasepainting.lua:246-259 TriggerNextEventAuto()`：`Timer.New(OnTimerTriggerEvent, 30, 1, true)` —— **30 秒定时**，播完重新武装；
- `:261-270 OnTimerTriggerEvent()`：`CollectIdleEvents(lastChatEvent)` → `math.random` 随机取一个 → `PrepareTriggerAction`（动作+台词）；
- `:417-441 CollectIdleEvents`：池 = 活动完成 → `mission_complete` → `mail` → `GetShipMainEvents(skinId)`（`main_1..N`）+ `mission`；
- `mainlive2dpainting.lua:214-234 OnClick`：点空白（GetTouchPart()==0）也走同源 `GetIdleEvents()` 随机播 `main_*`。
第二轮错在：只按 `idleActions` 单关键词定位，而真源同名概念分散在**助理/换装（live2dpainting，死代码）、主界面（mainbasepainting，真轮播）、皮肤详情（live2d.lua，idle 变体）**三个场景类 ⇒ 单关键词必漏。
⇒ 最终定性：**游戏轮播 = 30 秒定时 + 事件池 + 台词驱动**；我们 8 秒自建池机制不同。用户"游戏有轮播、但画廊没必要保留"的判断完全成立。

**git 史实（用户指出"实现了又去掉、现在又加回"）——反复修改坐实**：
- `93c2aad`（10-07）引入轮播池治 gezi_2 花瓣；
- `8a5b782`（10-07 当天稍晚）**撤销**，用户双录像对照："游戏全程不换动作、不点就维持默认"，提交原文"游戏不轮播，那个尖峰就是我每 8 秒硬切的动作 ⇒ 摘掉"；
- `fa1cbd4`（12-06）**又恢复**，未引用 10-07 撤销证据。
⇒ 轮播池是被实证否证过又复活的功能；结合最终定性，用户判"没必要保留"与 10-07 裁定一致。

---

## Q1 轮播机制是不是只有少数 Live2D 才有？

**答（第三轮最终）：游戏有轮播，但它是主界面秘书舰的通用机制（不是"少数角色专有"）；不是"0 个角色有"。**

三层同名机制（第二轮漏了第二层）：
1. **助理/换装场景**（`live2dpainting.lua:1016-1020`）：`idleActions` 恒 1 元素、随机死代码 —— 第二轮只看了这层，误判成全部。
2. **主界面秘书舰**（真正轮播，`mainbasepainting.lua`）：30 秒定时随机，池 = `mission_complete`/`mail`/`main_1..N`/`mission`，带台词；所有秘书舰通用，非少数角色。触发链见更正公告第三轮。
3. **皮肤详情**（`live2d.lua:1121-1196`）：`activeData.idle` 是 list 时按 `math.random` 切 idle 变体号，由动作事件条件触发（配置 10 行 list 形态：`10151101 [1,2,3]` 等）。

配置侧（`D:\AzurLaneData\CN\ShareCfg\ship_l2d.json` 3900 行权威口径）：
`idle_enable`/`idle_ignore` 各 **1 行**（同一行 `guanghui_7/TouchDrag8`），`repeat_flag` 1 行（不可达），`active_list` 0 行。
我们的轮播池：`gallery_src/index.html:3629-3736` 自建，pool size 20、**8 秒强切**（真源 30 秒 + 事件池 + 台词），实测 24 秒内 idle13→idle12→idle16 —— 机制与真源不同，且被 10-07 实证否证过，用户判"没必要保留"成立。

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
