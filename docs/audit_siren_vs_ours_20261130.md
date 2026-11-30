# B 阶段产出：SIREN vs 我们网页端——互动机制对照审计（2026-11-30）

> 目标：用户放弃 Unity 画廊后选 B→A——先用 SIREN 当标尺照出真实缺口，
> 再回网页端按缺口补齐（避免像 Unity 那样靠目视找问题）。
> 参照：SIREN main 分支（Takamiya-reborn/SIREN，10.8MB zip，
> 落在 `.diag/ref_siren/SIREN-main`，只读不改）。权威文档 `.agent/runtime.md` /
> `minigames.md` / `traps.md` / `docs/azurlane.md`，源码 `src/dragmachine/machineTrigger.js`。

## 一、对照结论总表

| SIREN 机制 | 真源依据 | 我们网页端 | 判定 |
|---|---|---|---|
| listener type=1（PLAY 动作名） | azurlane §10 / machineTrigger L165 | ✅ FireListener（§590） | 已等价 |
| listener type=2（DRAG_CLICK 区名，电视） | machineTrigger L167 | ✅ FireAreaListener（§592） | 已等价 |
| listener type=3（CHANGE_IDLE 变体号） | machineTrigger L169 | ❌ 无 | **缺口（7 行，小）** |
| listener change kind1/kind2（+= / =） | machineTrigger L177 | ✅ op=1/op=2 | 已等价 |
| listener apply（target 落区间→切 idle） | machineTrigger L188-198 | ❌ 无 | **缺口（1 行，极小）** |
| listener listIndex（第4字段重置连点下标） | machineTrigger L180 | ❌ 无 | 不适用（全库 0 条） |
| click_cd 冷却联动 | machineTrigger L154-160 | ❌ 无承载点 | 缺口（2 行，已记 L1883） |
| 白名单 enable / 黑名单 ignore | azurlane §9.2 | ✅ L4534-4856 | 已等价 |
| idle_enable / idle_ignore | azurlane §9.2 | ✅ L4853-4856 | 已等价 |
| 空名单落账清残留 | azurlane §9.2 | ✅（显式处理） | 已等价 |
| 冷却三件套（缺省 4s / min(limit,0.2) / 互斥） | runtime §门控 | ✅ L4689+ | 已等价 |
| 命中区选择（点击非 drag / 拖 drag / 最上层 / 隐藏不参与） | azurlane §6.1 | ⚠️ 部分 | **待核** |
| GetDragPart 最大 / GetTouchPart 最小 | runtime §门控 | ✅ L1478 | 已等价 |
| 参数机路径优先于触摸动作 | azurlane §6.1 | ⚠️ 待核 | 待核 |
| MACHINE 参数图层 mode1=Override/2=Additive/3=Multiply + relation | runtime §参数写入 | ✅ MODE_TO_BLEND（15 处） | 已等价 |
| 常量曲线逐帧覆盖（const→pin） | runtime §参数写入 | ✅ 46 处 | 已等价 |
| 去钳位（游戏直写越界原值） | runtime §参数写入 | ❌ 无 | **缺口（差异大）** |
| 移除 CubismBreath（游戏无 Breath 层） | runtime §视线呼吸 | ⚠️ 仅 1 处提及 | 待核 |
| 视线按住跟随 / 松手回正 | runtime §视线呼吸 | ✅ _lookValsNow（12 处） | 已等价 |
| idle 变体选择（数组/重复标志/同变体豁免） | azurlane §9.1 | ⚠️ 19 处但需核 | 待核 |
| idle 不占 isPlaying | azurlane §9.3 | ✅ L2589 | 已等价 |
| 动作结束显式回 idle | azurlane §9.3 | ✅ playHitMotion 回落 | 已等价 |
| **逐动作转场时长 fades.json** | runtime §引擎一致性 / actions.js L60 | ❌ 无 | **缺口（影响观感）** |
| 引擎四处合法分歧（物理/淡出/混合/一帧延迟） | runtime §引擎一致性 | ✅ fades 表测试已有 | 部分 |
| 小游戏 type13（参数从动轮） | minigames §type13 | ⚠️ 常量定义 37 处，待核实现 | 待核 |
| 小游戏 type15/16 下棋 | minigames §type15/16 | ⚠️ 待核 | 待核 |
| 取景三层链（live2d_offset + 容器位移 + CanvasScaler） | runtime §取景 | ✅ 19 处 | 已等价 |
| 复位就地（不 remount）+ 平滑复位豁免 | runtime §挂载复位 | ✅ beginSmoothReset 对应 | 已等价 |
| 双形态 changeskin 转场覆盖层 | README L67 | ✅ Spine 链 + changeskin | 已等价 |

## 二、确定的缺口（按影响排序）

1. **逐动作转场时长（fades）** — SIREN 从 Animator `m_TransitionDuration` 提取每个动作的交叉渐变秒数
   （系统/触摸老条目 0.5s、新条目与 `_ex` 变体 0.25s、login/home/change 0s 硬切），
   `actions.js` 逐 clip 设 fade，且交互参数复位用同一时长。我们 `anim_state.json` 的
   `transitions` 只有关系字符串（`AnyState -> idle9`），无时长；播放用 Cubism 默认淡入淡出。
   → 这是"动作过渡快慢不一"的出处，直接影响观感。
   → 修法：在 `scripts/extract_anim_state.py` 里一并提取 `m_TransitionDuration`，
     导出 `fades.json`，网页端播放时逐 clip 设 fade + 参数复位复用。

2. **去钳位（游戏直写越界原值）** — SIREN 明确：框架 setParameterValue* 会钳到量程，
   游戏直写原值，越界曲线值是合法姿态（如小臂 55 > 量程 30），已做去钳位补丁。
   我们 L4000 `core2.setParameterValueByIndex(i, v)` 走的是库函数（会钳位）。
   → 修法：对已知越界参数直写 core 参数数组（SIREN runtime.md 的写法）。

3. **listener type=3（CHANGE_IDLE 变体号）** — 全库 7 行，匹配 idle 变体号。
   我们只做 type=1/2。→ 小缺口，按 machineTrigger L169 语义补。

4. **listener apply** — 全库 1 行，target 落 `[low,high)` 区间→切 idle 变体。
   我们没做。→ 极小缺口。

5. **click_cd 联动** — 2 行，已记 L1883 无承载点。极小。

## 三、待核（不能凭 grep 下结论，按用户规则必须读实现）

- 命中区选择规则（§6.1）：隐藏 drawable 不参与、点击选非 drag、参数机优先
- idle 变体数组/repeat_flag/同变体豁免（§9.1）是否完整
- 小游戏 type13/15/16 是否真实现（37 处命中多为常量定义）
- CubismBreath 是否真的移除（我们只有 1 处提及）

## 三-bis、实施后的认知更正（2026-11-30 当日复核）

> 上面第二节的缺口清单是**初判**。实施时逐项核实，发现 5 个缺口里只有 1 个真缺——
> 这正是"照搬 SIREN 清单而不验证自己是否适用"的教训，与 Unity 阶段的错误同源。

| 初判缺口 | 复核结论 | 证据 |
|---|---|---|
| ①转场时长 | ✅ **真缺，已修** | anim_state 提取 264 模型 fade（0.5/0.25/0s），写进 motion3 Meta，前端 createMotion 包装主动 setFadeInTime；端到端验 idle=0.5 / touch_idle21=0.25 |
| ②去钳位 | ⚠️ **存疑，未改** | 引擎写参数自带钳位（vendor L1048）；项目历史"越界"全是顶点越界、非参数越界；SIREN 的小臂 55>30 案例本库无实证 ⇒ 不盲改，待数据验证 |
| ③listener type=3 | ❌ **非缺口**（已覆盖） | 7 条 param 全非空、state_sets 键是数字 idle 号；网页端 `keyIdle=String(idleNum)` 匹配、`_tp=e.param` 取目标参数 ⇒ state_sets 统一通道已消费 |
| ④listener apply | ❌ **非缺口**（已覆盖） | 唯一 1 行（guanghui_7/touch_drag8）已展开成 9 个 state_sets 写入，网页端消费 |
| ⑤click_cd | ⚠️ 真缺但极小（2 行） | 已记 index.html L1883 无承载点，冷门皮肤 901072，暂延后 |

**关键认知**：网页端用 `state_sets` 统一抽象消费 listener（type 1/2/3 全部展开成 `{key:value}`），
比 SIREN 的"按 type 分支"更强。**"SIREN 有某机制而我们没有同名实现" ≠ 缺口**——
必须验证语义是否已被等价覆盖，否则就是照抄。

## 四、方法论收获（写进文档防重犯）

1. **第三方参照的价值**：SIREN 的 `.agent/*.md` 是"实测事实"级文档，
   每条都带函数锚点，比 README 的营销描述可靠得多。对照时**只读文档+源码，不改参照项目**。
2. **文档与源码冲突时以源码为准**：SIREN `docs/azurlane.md §10` 说 type=1=PLAY/type=3=idle，
   遗漏了 type=2；源码 `machineTrigger.js L165-169` 才是完整语义（1=action/2=draw_able_name/3=idle）。
3. **影响面定量决定优先级**：type3 只 7 行、apply 1 行、click_cd 2 行 → 低优先；
   fades 影响每个动作切换 → 高优先。不要平均用力。
4. **★ 对照清单不是施工清单**：SIREN 有 `listener_data.type` 分支、有 `fades.json`，
   我们没同名实现——但前 3 项（type1/2/3 + apply）已被 `state_sets` 统一抽象覆盖，
   只有 fades 真缺。**"别人有 X 而我们没有叫 X 的东西"必须再验一层语义等价**，
   否则会像 Unity 阶段那样"照搬机制、越修越乱"。本轮 5 个初判缺口复核后只剩 1 个真缺，
   就是这条救回来的。
5. **文件格式的"样子"不等于真源**：官方 motion3.json 的 FadeInTime 恒 0，
   我们据此认定游戏硬切、全局写死 0（extract_motions.py L585 原注释）。
   但真值在 Animator 层——**导出格式的默认值是"没有该机制"，不是"机制取默认值"**。
