# C# (Live2dCharWrap) 接口 vs 我们的实现

> **⚠️ 2026-11-29 全面复核：本表原版（2026-11-04 快照）已严重过期，不可再当"缺口清单"使用。**
>
> 原表把 6 项标 partial / 3 项标 none，但后续轮次（S311/S319/S461/S536/S713/S759 等）
> 已用**等价实现**覆盖。下表是复核后的当前真实状态，判据是「真源 Lua 是否调用」+
> 「当前 `gallery_src/index.html` 是否有语义等价物（grep 证据行号）」，
> 不是「有没有 `__l2Xxx` 同名出口」——很多实现是内联的，没有同名出口不代表缺失。

判据：真源调用面（`D:\AzurLaneLuaScripts\CN\view\ship\live2d.lua` / `live2ddrag.lua`）+
当前网页端 grep 证据行号。声明为 have/partial 但 grep 不到 ⇒ 自动降级为 none-evidence-missing。

| C# 接口 | Lua 调用处 | 当前网页端对应物（证据行） | 当前状态 |
|---|---|---|---|
| `SetParameterValue` | 多处 | paramExec + commit 唯一写入 L11115 | **have** |
| `AddParameterValue` | 4 | S461/S536 初始化 Override + L4178 MODE_TO_BLEND(Additive) | **have**（原 partial 已补） |
| `ChangeParameterData` | 4 | paramExec.put + stateApply 统一 flush L12025/L448 | **have**（原 partial 已补） |
| `SetParaRange` | 2（但配置 `l2d_para_range` 全库 0 行） | L5863/L8115 getParameterMin/Max + fixParameterTargetValue L3463 | **have（空接口+已等价）**（原 none） |
| `RefreshParameterStore` | 0（C# 内部/ToLua 包装，非 Lua 直调） | §311 落点 afterMotionUpdate（值进快照）L13312/L12027 | **have**（原 partial） |
| `GetTouchPart` | 多处 | __l2GetTouchPart（TouchSpecial/Head/Body）L6696 | **have** |
| `SetTouchParts` | 多处 | 硬编码三部位（真源 assistantinfo.assistantTouchParts 也只有 3）L6707 | **have** |
| `GetDragPart / SetDragParts` | 多处 | hitAreas 补全 TouchDrag* L4821 | **have** |
| `GetDrawablePart` | 多处 | geomOf / _partIds L4816 | **partial** |
| `SetCenterPart` | 2（固定 `("Drawables/TouchHead", Vector3.zero)`） | TouchHead/Body/Special 标准三区 L6979/L7280 | **have（窄接口已等价）**（原 none） |
| `SetAction` | 多处 | play() → mm.startMotion L3567 | **have** |
| `SetReactMotions` | 2 | mainIdleGroups() / _idleAutoTimer / __l2IdleAutoDiag L2539/L2648 | **have**（原 unknown） |
| `IgonreReactPos` | 多处 | _l2dIgnoreReact / lockReact L3191 | **partial** |
| `FixedReactRange` | **0**（真源 Lua 从不调用） | 无需实现 | **非 Lua 接口（跳过）**（原 none） |
| `SetMouseInputActions` | 多处 | pointerdown/up 自建 L866 | **have** |
| `get_Additive / get_BlendAdditive` | 多处 | MODE_TO_BLEND + BLEND_ADDITIVE L2755/L4178 | **partial** |
| `get_DefaultValue / get_MaximumValue / get_MinimumValue` | 多处 | core.getParameterDefaultValue 等 L5572/L5863 | **have** |

## 复核统计（2026-11-29）
- have: 12
- partial: 3（GetDrawablePart / IgonreReactPos / get_Additive 族，均无已知用户可见缺陷）
- 非 Lua 接口跳过: 1（FixedReactRange，Lua 0 调用）
- **真正未实现且被调用的缺口: 0**

## 教训（写在这里防止重犯）
1. **对照表有时间成本**：旧的 partial/none 会随着后续 S 轮次变成 have。
   拿旧表当"缺口清单"会重复造轮子。**用表前先看它在不在当日复核状态**。
2. **出口名 ≠ 实现**：网页端大量逻辑内联在 `paramExec`/`stateApply`，
   没有 `__l2Xxx` 同名出口不等于没实现。判据必须落到**语义等价物 + 行号**。
3. **Lua 调用面是消歧关键**：`FixedReactRange`/`RefreshParameterStore` 之所以标 none/partial
   是因为"存在 C# 接口"，但 Lua 0 调用 ⇒ 对还原行为无影响，不该列为待补。
4. **设置类接口看数据前提**：`SetParaRange` 的配置源 `l2d_para_range` 全库 0 行 ⇒ 空接口，
   补它等于补一个永不触发的分支。

## 原版接口语义速查（il2cpp 真源，`scripts/diag/il2cpp_api.py`）
- `Live2dChar` index 738，35 方法；`LateUpdate @0x3b83a81` 790B = 遍历参数逐个写值的核心
- `SetParameterValue @0x3b83a6d` 20B = 纯 setter 转发
- `AddParameterValue @0x3b83ef9` 142B / `removeParameterValue @0x3b840d8` 186B = 参数增减
- `ChangeParameterData @0x3b84192` 149B = 批量改参数数据
- `SetParaRange @0x3b83658` 85B = 纯 setter（值域，配置为空）
- `SetCenterPart @0x3b830bb` 431B / `FixedReactRange @0x3b83d97` 346B = 复杂逻辑但前者固定参数、后者无 Lua 调用
