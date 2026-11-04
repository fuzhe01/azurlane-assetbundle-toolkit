# `ship_l2d` 覆盖率真相：不是 40%，是 83.5%，真缺口 22 个（2026-11-04）

> 用户问「查为什么只覆盖四成」。答案：**我之前的 40.2% 是错口径。**
> 正确覆盖率是 **111/133 = 83.5%**，真缺口 **22 个模型**。
> 这个数字可以补齐，方法已确定。

---

## 一、我之前错在哪（两次口径错误）

| 版本 | 算法 | 结果 | 错因 |
|---|---|---|---|
| v1 | `skin_template.id` 当 painting | 111/264 | 用错字段（权威是 `painting`） |
| v2 | `painting` 映射后比 264 | **106/264 = 40.2%** | **分母错**：把「游戏本来不要」的也当成缺口 |
| v3（定稿） | `ship_l2d_id` 外键 | **111/133 = 83.5%** | ✅ |

**v2 的致命错误**：拿「全部资产模型数 264」当分母。
但 `ship_skin_template` 里有个字段 **`ship_l2d_id`**（列表，是 `ship_l2d` 表的外键），
它明确写着「这个皮肤在游戏里需要哪几行互动配置」。

**没有这个字段的模型，游戏本来就没有互动配置** —— 它们不算缺口。

---

## 二、定稿数字（`scripts/diag/coverage_final.py`）

```
资产模型总数              264
游戏要求（有 ship_l2d_id）  146 个 painting（其中 133 个资产存在）
ship_l2d 表主键数          2505

├─ A 完整覆盖（游戏要 + 我们有）   106
├─ D 部分覆盖（有但行数不全）        5
├─ B 真缺口（游戏要 + 我们无）      22   ← 要补的就是这些
└─ C 游戏本来不要（无 ship_l2d_id） 131
```

**分母与覆盖率**
```
真正需要配置 = A + B + D = 133
已覆盖       = A + D     = 111
覆盖率       = 111/133   = 83.5%
真缺口       = 22
```

---

## 三、C 类 131 个为什么「没有配置」（不是缺口）

判据：这 131 个模型对应的 skin 行里 `l2d_animations` 非空的有 **96 个**。

⇒ **它们有 Live2D 动画，但没有 `ship_l2d_id`** ⇒ 游戏里它们只有动画、没有互动区。
这是**正常设计**，不是我们漏了。

## 四、B 类 22 个真缺口（可补齐）

| 模型 | 需要 ship_l2d 行数 | 模型 | 需要 |
|---|---|---|---|
| `feiteliekaer_4` | 110 | `jinluhao_3` | 72 |
| `chaijun_6` | 93 | `shi_3` | 71 |
| `sailimiye_2` | 88 | `yanusi_7` | 71 |
| `mojiaduoer_4` | 87 | `benningdun_2` | 70 |
| `wuzang_4` | 86 | `bunao_3` | 70 |
| `jinluhao_3` | 72 | `pulimaosi_3` | 70 |
| `shi_3` | 71 | `sebao_2` | 67 |
| `antu_2` | 65 | `shuixinghao_2` | 63 |
| `guanghui_9` | 62 | `baifeng_3` | 55 |
| `gangyishawa_3` | 50 | `tiancheng_cv_3` | 44 |
| `u2501_2` | 36 | `aogusite_4` | 35 |
| `gezi_2` | 34 | `luyijiushi_4` | 19 |

合计约 **1500 行**（占全表 2505 行的 60%）。

## 五、D 类 5 个部分覆盖（缺几条）

| 模型 | 有/需 |
|---|---|
| `aijier_4` | 17/19 |
| `dewenjun_2` | 14/15 |
| `fengyun_4` | 6/7 |
| `shengluyisi_5` | 50/54 |
| `suweiaitongmeng_3` | 57/58 |

合计只缺 **7 行**，顺手可补。

---

## 六、为什么 `ship_l2d.json` 会缺这 22 个模型

**来源已查明：本机 `sharecfgdata/` 里根本没有 `ship_l2d` 这张表。**

```
D:\Azur Lane Assets\files\AssetBundles\sharecfgdata\
  有: ship_skin_template(4.0MB) / ship_skin_words(5.5MB) / ship_data_* / ...
  无: ship_l2d          ← 游戏客户端不把它打包下发
```

`inputs/azdata/azdata_version.json` 的 `files` 列表也只登记了 3 个文件
（skin_template / statistics / template），**没有登记 `ship_l2d.json`**。

⇒ **它是社区快照**，社区数据落后于游戏版本 ⇒ 新角色（`feiteliekaer_4`、`chaijun_6`、
`aogusite_4` 等）的表行还没被采集进去。

## 七、怎么补（三条路，按可行性排序）

| 路线 | 做法 | 可行性 | 风险 |
|---|---|---|---|
| **① 等社区更新** | 重新下载社区 azdata 快照 | 高 | 可能仍滞后 |
| **② 从游戏本体解** | `sharecfgdata` 没这张表 ⇒ 需查它是否**打进别的包**（如 `AssetBundles/` 下某 bundle 的 TextAsset） | 中 | 该表可能就是服务端下发，客户端无 |
| **③ il2cpp 逆向** | `global-metadata.dat` 已能读（本轮已建工具链）⇒ 找 `ShipL2d` 相关类的加载路径，看它从哪读 | 中 | 成本高 |

**建议顺序**：先跑 ② 的全盘搜索（`AssetBundles` 里所有 TextAsset 找 `action_trigger` 字样），
成本最低且有明确判据；找不到再走 ③。

---

## 八、方法学教训（比数字更值钱）

**计算覆盖率时，分母必须是「游戏要求的总数」，不能是「我们拥有的资产总数」。**

这两者差了一个巨大的量：资产 264 个，游戏要求互动配置的只有 **133** 个。
用 264 当分母会把结论从「83.5% 完成」误导成「40% 落后」，
进而驱动出一整套错误的优先级判断（比如去查「为什么 131 个模型没配置」——
而它们本来就不该有）。

**判据**：任何「覆盖率 / 缺失率」的分母，必须来自**游戏侧的外键声明**
（`ship_skin_template.ship_l2d_id`），不能来自我们自己的资产目录清单。

---

## 九、补齐路径：五条路已全部走死（2026-11-04 终局核查）

| # | 路线 | 判据 | 结果 |
|---|---|---|---|
| 1 | `sharecfgdata/` 里有这张表 | 列目录：32 个文件 | ❌ 没有 `ship_l2d`（有 `ship_skin_template`） |
| 2 | 藏在其它 AssetBundle 里 | `find_ship_l2d_bundle.py` 扫 **37754 个包**，搜 `action_trigger_active` / `draw_able_name` | ❌ **0 命中** |
| 3 | 由 il2cpp 代码内嵌 | md 字符串池搜 `ship_l2d` / `ShipL2D` / `action_trigger_active` / `draw_able_name` | ❌ 全部 `rel=None` |
| 4 | `ship_skin_template` 里已内联 | 列该表 62 个字段 | ❌ 只有 `ship_l2d_id` 外键，无互动配置本体 |
| 5 | 某个 `live2d_offset*` 字段是旁路 | A 类（有配置）vs B 类（缺口）字段结构对比 | ❌ 结构完全相同，只是缺行 |

⇒ **`ship_l2d` 是纯数据表，不在客户端资产里，也不在代码里。**

`tools/sharecfg_re/README.md` 提到 `Resources/` 里有 **`Newtonsoft.Json`** 与 **`I18N.CJK`** 资源
—— 说明该表是**JSON 明文**由 Newtonsoft 反序列化。这与「表不在本地」吻合：
服务端下发，客户端只负责解析。

复现：
```powershell
py -3 scripts/diag/coverage_verdict.py        # 一次跑完上面五条核查
py -3 scripts/diag/find_ship_l2d_bundle.py --all-dirs   # 全盘 37754 包（约 5 分钟）
```

## 十、22 个缺口的处置：不投入修复

| 路线 | 可行性 | 说明 |
|---|---|---|
| **A 等社区快照更新** | 高 | 唯一无需额外技能。需定期重拉 azdata |
| **B 从游戏客户端抓** | 中 | 需运行游戏 + 抓包（该表在登录/图鉴界面会被请求） |
| **C 手工补 22 个** | 低 | 需逐区试，违背「真源驱动」原则 |

**结论：记为 `KNOWN_GAP`，不修。**

**影响面**：这 22 个模型的 **Live2D 动画可以正常播放**（`l2d_animations` 字段完整），
只是**「点哪里播什么」这层互动配置缺失**。用户点这些模型时，动作栏能选、能播，
但点了身体不会触发对应互动。

这不是 bug，是已知数据缺口。闸门应判 `KNOWN_GAP` 而非红。

