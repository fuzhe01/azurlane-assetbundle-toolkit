# Live2D 还原的局限性分析

> 生成于 2026-12-09，基于本会话（40+ 轮）的实测证据。
> 目的：论证「逐个 Live2D 逐个问题修」为什么治标不治本，为阶段三的「真源单一数据流」方案做依据。

---

## 一、本会话实测到的断链清单（同类问题的样本）

每一条都是「数据在某一层，消费在另一层，中间缺一个字段就整条链断」。
**没有一条是靠"改渲染逻辑"能修的** —— 全是数据流断裂。

| # | 现象 | 断在哪 | 数据实际存在的地方 | 页面读的地方 | 修法 |
|---|---|---|---|---|---|
| 1 | 无背景版贴片整个头部偏移 | `bgVariants[0]` 缺 `refSize` | `face_slots.json` 的 `out` | `layoutPatch` 要 `_rs` 才换算 | 回填 1284 条 refSize |
| 2 | 符纸三张不保留 | `ship_l2d_map.json` 的 `touch_drag6/7/8` **没有 `state_sets` 字段** | `interaction.json` 的 `clips[g].state` 末值 | `_truthStateFor` 读 `e.state_sets` | 补 21 行 state_sets |
| 3 | **全部 circle 区点击无反应** | `_initOvHold` 用 `start_value=0` 每帧 P_STATE 覆盖 | `STOGS[i]._on`（用户点击后的值） | 消费端只认 `__l2DragTarget` | 加 STOGS 优先分支 |
| 4 | 点判定区错误播默认 idle | `action="idle"` 被当组名播 | `action_trigger_active.idle` = 具体变体号 | 没人用它做**播放目标**（只做回落） | `fallback_idle>0` ⇒ 改播 `idle{N}` |
| 5 | 贴片亚像素偏移 | 全库无偏移表 | 可用模板匹配算出 1153 条 | 无 | 新增 `face_slot_subpixel.json` |
| 6 | 电视换台参数被 clamp | `paramExec.commit` 按 moc3 range 夹 | 真源 `config range = [-999,999]` | 用 moc3 `[0,3]` | 越界白名单 |
| 7 | 生成器 stateParams 全空（0 条） | Segments 被当成嵌套列表解析 | 真源是**扁平数组** [t0,v0, tag,t1,v1,…] | 按首元素段数解 | 改扁平解析 |
| 8 | 生成器 stateParams 272 条噪声 | 判据缺「idle 是否写成非零」 | idle21 确实写 Param162/163/164 但写的是 **0** | 只看「末值非零 + 交互写过」 | 加第三层：idle 写成非零才剔 |
| 9 | ijier_4/TouchDrag1 丢动作 | 生成器 zones[draw] =  覆盖 | 真源同 draw **多行**（58 组合，最多 7 行） | 直接赋值 | 改为聚合 effects + source.ids |
| 10 | eianpudunii_2 拿全库 2052 行 | skin_ids_for 空集返回 None | 模板里无该 painting | if sids is not None 判据变成「不过滤」 | 空集必须返回 set() 并跳过 |
| 11 | 35 个过期 behavior 文件仍在被读 | 跳过时未删旧文件 | 判据变严后 137 个被 SKIP | 旧的 json 留在磁盘 | [SKIP] 分支显式 os.remove |
| 12 | ulici_2 回归确定性 FAIL | CDP 两命令之间动画把判定区移 24px | idle1 是动画（
=60↔66、cy=672↔696） | 「定位 → 再点击」跨帧 | 页面内原子点击（同帧取坐标+派发） |

**共同模式**：
```
真源有数据 → 导出器漏了某个字段 → 页面读不到 → 静默失效（catch 吞掉 / 返回 null / 恒 0）
任何人都不会看到报错。用户只能靠"画面对不对"发现。
```

---

## 二、为什么「逐个修」必然失败

### 2.1 数据链有 6 层，每层都能静默断

```
① 游戏真源        inputs/azdata/ship_l2d.json、moc3、motion3.json
        ↓ （导出器 build_ship_l2d_map.py / build_motion_chain_map.py）
② 中间产物        ship_l2d_map.json（107 行/模型）
                  motion_chain.json（state_params / state_set_by_group /
                                    clip_state_carry / chain / durations）
                  interaction.json（clips[].state / carry）
                  face_slots.json（slot_pct / out）
        ↓ （构建器 ensureStateToggles / loadActionMap / loadShipL2dMap）
③ 运行时索引      STATE_TOGGLES（6 条/模型）
                  ACTION_MAP（action 类）
                  KEY2ROWS_CACHE（原始行）
        ↓ （页面逻辑，20+ 个函数）
④ 裁决层          stateApply / paramExec / _initOvHold / _listenerApplyFor
                  每个都有自己的优先级（P_COSTUME=40 … P_BASE=10）
        ↓
⑤ 写入层          paramExec.commit（唯一写 core 的地方）
        ↓
⑥ 渲染            Cubism core → WebGL
```

**关键：每一层的字段名和语义都不一致。**

举例（全部实测）：
```
同一个「待机变体号」在四层有四个名字：
  真源   action_trigger_active.idle          = 23
  导出   fallback_idle                        = 23
  运行时 STOGS[i] 没有这个字段（只在回落时用）
  页面   _idleVariantNo(currentGroup)         = 从 "idle23" 正则解析

同一个「状态开关的值」在三层有三个来源：
  真源   action_trigger.target                = 1
  导出   at.target / target                   = 1
  运行时 STOGS[i]._onV / _on / _offV          = 三个字段
  写入   _initOvHold({v, prio}) vs STOGS._on  ← 两个写入源竞争
```

### 2.2 「静默失败」是默认行为，不是例外

本会话实测到的静默失败形态：
```
· catch(e){} 吞掉 ReferenceError（TDZ）           —— 至少 5 次
· typeof 未声明标识符返回 'undefined' 不抛错        —— 恒 false
· paramExec.put 在 prio 不够时**静默拒绝**          —— 本轮 circle 失效的直接原因
· cells 每帧 clear，读 lastSnap 看到的是上一帧      —— 仪器误判
· fetch 失败返回 {}，后续逻辑当"没数据"跳过         —— 无告警
· 字段不存在时 `undefined` 参与算术 ⇒ NaN ⇒ 静默丢弃 —— 多处
```

**每一次静默失败都表现为「用户说点了没反应」，而开发侧看不到任何日志。**

### 2.3 修一个必然踩坏另一个

本会话实例：
```
修 circle 点击（_initOvHold 加 STOGS 优先）
  ⇒ 风险：touch_drag27（电视换台）也走 _initOvHold
  ⇒ 必须额外验证 5 个数据点仍成立

修无背景版换算（加 refSize）
  ⇒ 风险：所有 1284 个 bgVariants 的贴片位置都变

修符纸保留（补 state_sets）
  ⇒ 风险：state_params 白名单里的 26 个参数全部行为改变

修亚像素补偿
  ⇒ 风险：1153 个皮肤的位置都动（用户已发现 beiqi 被误修）
```

**没有任何一次修改是"局部"的 —— 因为所有数据都共享同一套运行时状态。**

### 2.4 验证成本随修改次数线性增长

本会话为验证一个「circle 点击」问题，写了 **30+ 个诊断脚本**：
```
diag_af_all.py / trace_td25_chain.py / diag_statefind*.py / verify_hit_grab.py
verify_cdp_click_circle.py / verify_twdbg.py / trace_param_writes.py
dump_exec_cells.py / find_paramexec.py / test_put25.py / hook_all_puts.py
verify_cell_rebuild.py / test_direct_write_hold.py / verify_2324_single.py
...
```

**每个脚本都只回答一个问题，而且多数是"排除了一个错误假设"。**

---

## 三、根本原因：没有「单一事实来源」

当前架构的本质问题是：

```
同一份真源数据被复制成 6 份，每份用不同的字段名和语义；
页面不信任任何一份，于是在每一层都做防御性检查；
防御性检查本身又成为新的静默失败源。
```

具体表现：

| 层 | 谁维护 | 是否自校验 | 失败表现 |
|---|---|---|---|
| `ship_l2d_map.json` | build_ship_l2d_map.py | ❌ | 缺字段 ⇒ 页面读 undefined |
| `motion_chain.json` | build_motion_chain_map.py | ❌ | 空表 ⇒ 静默跳过 |
| `interaction.json` | 导出器 | ❌ | 有数据但没人读 |
| `face_slots.json` | compose_paintings_v2.py | 部分 | 缺 slot_pct ⇒ 不挂 faces |
| `STATE_TOGGLES` | ensureStateToggles（异步） | ❌ | 合并失败 ⇒ 空表 |
| `ACTION_MAP` | loadActionMap（异步） | ❌ | kind 过滤 ⇒ 漏行 |

**没有一处在「生成时」校验「消费时是否用得上」。**

---

## 四、结论

**「逐个 Live2D 逐个问题修」的成本 = O(模型数 × 字段数 × 层数)，且不可收敛。**

因为：
1. 每一次修复都只堵住一个具体断点，不改断链的机制
2. 每次修复都可能触发别的断点（因为共享运行时状态）
3. 用户的验收成本极高（只能靠目视，无法批量回归）
4. 新模型接入时，所有断点会重新出现一遍

**必须换范式：把「6 份数据」变成「1 份自洽的数据 + 生成时校验」。**

---

## 五、本会话实测的断链增量（2026-12-09，6 条新增 → 累计 12 条）

这批断链全部在**实现阶段三的过程中**发现，不是靠用户报障：

| # | 现象 | 断在哪一层的哪个字段 | 真源在哪 | 页面读哪 | 根因类型 |
|---|---|---|---|---|---|
| 7 | stateParams 全空 | 解析逻辑（非字段） | Segments 是扁平数组 | 按嵌套列表解 | 格式误读 |
| 8 | stateParams 272 条噪声 | 判据缺一层过滤 | idle 写 0 也是「写过」 | 只判「末值非零 + 交互写过」 | 语义过粗 |
| 9 | ijier_4 丢动作 | zones[draw] = 覆盖 | 同 draw 多行（58 组合） | 直接赋值 | 聚合缺失 |
| 10 | 拿全库 2052 行 | ids or None 空集语义 | 模板无该 painting | is not None = 不过滤 | **空值语义** |
| 11 | 过期文件仍被读 | 跳过时未删旧产物 | — | 磁盘上残留 | 生成物未清理 |
| 12 | 回归确定性 FAIL | CDP 两命令跨帧 | idle1 是动画 | 「定位→点击」分开两步 | **仪器假设错** |

### 这 6 条的共同点

`
① 全部是「静默」：没有报错、没有告警，只是结果不对
② 全部在**生成侧或仪器侧**，不在页面渲染逻辑里
③ 每一条都表现为「某个数字不对」（0 / 272 / 2 / 2052 / 35 / 假的 FAIL）
④ 单条修复的平均耗时 ≈ 40 分钟（读真源 → 写探针 → 定位 → 修 → 双向验证）
`

### 为什么它们支持「逐个修必然失败」这个结论

`
这 6 条里：
  · 3 条（7/8/9）在同一个函数里（build_l2d_behavior.build_model）
  · 2 条（10/11）在它的调用与清理逻辑里
  · 1 条（12）在验证工具里
⇒ 也就是说：**光「让行为描述生成正确」这一件事，就踩了 6 个坑**
⇒ 而「逐个 Live2D 逐个问题修」意味着要为 127 个模型 × 每个区的每种交互
  重复踩这 6 类坑 —— 这是 O(模型数 × 区数) 的工作量
`

### 方案为什么能收敛

`
一次修生成器 ⇒ 127 个模型同时受益（本轮实测：修复后 127/127 生成成功）
一次修闸门   ⇒ 所有模型的同类问题同时暴露（40 条缺口自动定位）
一次修回归器 ⇒ 所有模型的同类误报同时消除（FAIL 15 → 0）
⇒ 工作量从 O(模型数 × 区数) 降到 O(缺陷类数)
`
