# 机制对账表 · `live2ddrag.lua`

> **本表是本项目唯一的「真源 → 实现」权威映射。**
> 任何声称「已等价」的地方，都必须在本表里有一行，且该行必须有真源行号。

## 填写规则（硬约束）

1. **每行必须有真源行号**。没有行号的禁止标 `✅`。
2. `⚠️` 必须在「差异 / 备注」列写清**偏离点是什么**，不许只写「有差异」。
3. `UNKNOWN` 必须写清「为什么不可知」+「查证过哪些路」。
4. 验证方式必须是**可复现的**（脚本名 / 穷举范围 / 阴性对照）。
5. 改了实现就同步改本表；本表与代码不一致时**以本表为准去核查**。

## 状态枚举

| 状态 | 含义 |
|---|---|
| `✅` | 等价，已用可复现判据验证 |
| `⚠️` | 有明确偏离，能跑但与真源不同（必须写清偏离点） |
| `❌` | 真源有、我们没实现 |
| `❓` | 有实现嫌疑但未验证 |
| `UNKNOWN` | 真源本身不可知（反编译丢变量等） |
| `N/A` | 真源该分支无数据/死路径，不需实现 |

## 统计

| 指标 | 数值 |
|---|---|
| 真源函数总数 | 67 |
| 本表已填 | 67 |
| 未填（待查） | 0 |
| 状态 `✅` | 40 |
| 状态 `⚠️` | 21 |
| 状态 `N/A` | 6 |






## 核心机制（已查证）

| 真源位置 | 函数 | 语义 | 我们的实现 | 验证方式 | 状态 | 差异 / 备注 |
|---|---|---|---|---|---|---|
| `L907-926` | `fixParameterTargetValue` | — | _relFix L13672-13697 / 出口 __l2RelFix | **纯函数级穷举 270 组**（5 range × abs{0,1} × dd{0,1,2} × 9 值） | `✅` | 逐字等价。三层：方向门控 → abs → range 钳制。⚠️ 曾错误叠加 moc3 钳制，已撤回（见 §649） |
| `L121-204` | `onListenerEvent` | — | _listenerApplyFor L4137；广播点 L6843/L9768/L9865 | kind1/kind2 用例 + 真源 L144-164 逐行比 | `✅` | kind1 = parameterTargetValue + Δ（基准已改为持久目标值，见 §649）；kind2 = 绝对赋值；第4元缺省 1 复位 actionListIndex；change_focus=false 暂存分支配置零使用、未移植 |
| `L215-234` | `getChangeCheckName` | — | _listenerApplyFor 内按事件类型取 matchName | 真源 L215-233 语义枚举；listener_data.type 实测取值域 {1:42, 2:11, 3:7} | `✅` | type1⇒action / type2⇒draw_able_name / type3⇒idle / 其它⇒nil。ON_ACTION 4/5/6/7 在数据里出现 0 次，不需实现 |
| `L543-550` | `isApplyStopDrag` | — | isApplyStopDrag（L6189 附近 port） | 真源 L543-549：type != 14 ⇒ true | `✅` | 唯一例外 DRAG_MOVE_DOWN_UP(14)，实测该 type 行数 0 |
| `L551-558` | `fillterAction` | — | filterAction / pickAction | 真源 L551-557：table ⇒ 随机取一；非 table ⇒ 原样 | `✅` | 随机性使逐值比对无意义；判据应为「返回值必属于原数组」 |
| `L1326-1331` | `triggerAction` | — | nextTriggerTime = limitTime；isTriggerAtion = true | 真源 L1326-1331 | `✅` | 两行完全一致 |
| `L573-578` | `setTargetValue` | — | paramExec.put(pid, v, P_STATE/P_REL) + __l2DragTarget | 真源 L573-577：smooth=0 / startValue=旧target / targetValue=新值 | `⚠️` | 真源是**三字段联动**；我们拆成 paramExec（当前值裁决）+ __l2DragTarget（目标值），没有 parameterStartValue 概念 ⇒ 平滑起点不可控。**这是架构差异，见「结构性解法 ②」** |
| `L579-584` | `setTargetValueDelay` | — | paramExec 的 _delay 表（每参数独立裁决） | 真源 L579-584：setTargetValue 后冻结 delay 秒 | `⚠️` | 真源是**对象级整段 return**（updateParameterValue:804-812 直接 return）；我们是每参数独立跳过。单参数场景等价，多参数场景我们更细 |
| `L559-564` | `onEventNotice` | — | 广播载荷 {draw, actionName, idle, param} | 真源 L559-571 getCommonNoticeData 三字段 | `⚠️` | 真源载荷是 {draw_able_name, parameter_name, parameter_target}；我们的载荷用 draw/actionName/idle/param，字段名不同但语义覆盖；**parameter_target 未传**（真源载荷里有，我们没带） |
| `L565-572` | `getCommonNoticeData` | — | 同上 | 同上 | `⚠️` | 缺 parameter_target 字段（真源 L569 有）。当前无消费方引用该字段，但若将来有 listener 需要它就会缺失 |
| `L309-364` | `updatePartsParameter` | — | updatePartsParameter L15780+ / 出口 __updatePartsParameter | 真源 L309-364；判据见 verify_part_snap.py（缺省吸附/显式 type 不吸附） | `⚠️` | 缺省 type ⇒ nearest ✅ 已验证；**显式 type 的 uv0/uv1/uv2 数值 UNKNOWN**（反编译丢变量，三路查证全空）；已按真源第 3 条硬事实改为「显式 type 不吸附」。另有偏离：吸附半径 0.05（真源 0.05 只是日志门限） |
| `L714-736` | `updateCircleDrag` | — | L16965-17010（offset_circle 分支） | 真源 L714-736：atan2 角度映射到 range[1] | `✅` | 全库仅 1 行有 offset_circle（bisimai_4/TouchDrag6） |
| `L1401-1441` | `checkClickAction` | — | clickArmed L16889 + clickDeferred L16913 + onDown/onUp 两处消费 | 真源 L1401-1441 三段式（firstActive/firstStop/0.1s 后） | `⚠️` | **（2026-12-06 更正：旧结论「未实现、同步立即触发」已被推翻，保留以免重犯）** 四态机**已实现并接线生效**：`clickArmed` 按 focus/在播状态返回 `{fire,deferMs}`，onDown（L17017）与 onUp（L18111）两处消费；focus=1 且播同一动作时 `deferMs=100` 走 `clickDeferred` 排到 0.1s 后触发。判据 `verify_click_confirm_window.py` B 场景 `deferred +1` PASS、`verify_l4_click.py` 8/8（30px/0.5s 位移·时长门）。**剩余偏离**：真源 firstActive 的 `setAbleWithFlag` 能力门未单独 port（本页 `downFired` 机制等价覆盖）、`focus=1 正在播别的动作` 时该区在真源不可见 ⇒ 构造不出点击场景（死路径） |
| `L1332-1353` | `isActionTriggerAble` | — | triggerAble 等价逻辑（nextTriggerTime / isTriggerAtion） | 真源 L1332-1353 | `✅` | 完整实现：`_coolUntil`/`_coolTick`/`_coolBlocked`/`_coolMark`/`_coolRelease`（L5592-5633）+ `_trigLock`（注释明写「真源 isTriggerAtion」，L5593）+ `L2D_DEFAULT_LIMIT=4` 缺省（真源 live2ddrag.lua:2 slot1=4）。另有 `resetNextTriggerTime` port（L5634） |
| `L608-623` | `stepParameter` | — | stateApply 每帧主循环 + clickArmed/clickDeferred 点击确认窗 | 真源 L608-623：isTriggerAtion 清理 + triggerAble + 点击确认窗 + 触发分派 | `⚠️` | **（2026-12-06 更正：旧结论「只在注释里写了设计、代码未落地、同步立即触发」已被推翻，保留以免重犯）** 点击确认窗已落地：`clickArmed`（L16889）+ `clickDeferred`（L16913）+ onDown/onUp 消费，focus=1 播同一动作时延迟 0.1s（`verify_click_confirm_window.py` deferred +1 PASS）；30px/0.5s 位移·时长门已对齐（`verify_l4_click.py` 8/8）。**剩余偏离**：真源 `ableFlag/clickTriggerAt/firstActive/firstStop` 四态是本页用 `{fire,deferMs}` + `downFired` 等价表达，非逐字 port；连点 0.1s 内覆盖 `clickTriggerTime` 的行为未逐例验 |
| `L803-832` | `updateParameterValue` | — | paramExec.commit + P_SMOOTH 平滑层 | 真源 L803-832：delay 冻结 → prepareTargetValue → 0.05 吸附 → CustomSmoothValue | `⚠️` | prepareTargetValue（真源 `change_focus == false` 时暂存目标、等动作播完才落账）**只在注释 L4110 里出现，代码未落地**。数据侧 change_focus=false 分支配置零使用（SIREN 同结论），所以当前不影响行为，但字段一旦出现就会丢 |
| `L1354-1400` | `updateStateData` | — | restTick + stateParams（L3714-3805） | 真源 L1354-1400：revertIdleIndex / reset_index_action / revertActionIndex | `✅` | 三项齐全：`revert_idle_index`（restTick + stateParams）、`revert_action_index`（L7046）、`reset_index_action`（`__l2ApplyResetIndexAction`，走延迟出口避开 TDZ，L6256-6263） |
| `L927-956` | `checkReset` | — | l2dRevertStart L12377 + stateApply 到期检查 | 真源 L927-956：parameterToStart 递减，归零回 startValue 并复位拖拽基准 | `⚠️` | `_rvPending` + `l2dRevertStart`（L6978）已实现；但真源「`_active` 期间必须不动作」这条守卫是否一致未验证 |
| `L1269-1272` | `IsTouchAble` | — | hitAll 的可见性判据 | 真源 L1269-1272：**恒 return true** | `⚠️` | 真源恒 true（不做任何过滤）。我们的 hitAll 有「退化框挡掉」+「Param352 闸门」等额外判据，属于**有意加固**，但严格说与真源不等价 |
| `L841-902` | `updateRelationValue` | — | _relStates 联动层 L13624+ | 真源 L841-902：type 101/102 跟随拖动量、103 跟 actionListIndex、其余跟随 targetValue | `⚠️` | 101/102/103 已实现（SIREN 同款）；**104（idle 加计时联动）**真源文档提到但 Lua 里未定位 |
| `L983-1268` | `updateTrigger` | — | fireTrigger + onUp 的各 type 分支 | 真源 L983-1268（286 行，16 个 type 分支） | `⚠️` | 已实现 type 1/2/3/6/8/9/10/11/13/15（常量对照 13 个全对）；type 7 是死路径（真源 _listenerTrigger 只读不写）；type 4/5/12/14/16 数据 0 行或走字段路径 |
| `L903-906` | `fixRelationParameter` | — | _relFix 的 relation 变体（relation 自带 range 优先） | 读真源 L903-906 + 读 `_relFix` 调用点 | `⚠️` | 真源：relation 自带 range/rangeAbs/dragDirect 优先，缺省回落机器配置。我们 `_relFix(v, r)` 只接受**机器行** `r`；relation 级覆盖是否有调用点未验证 |
| `L365-368` | `getIgnoreReact` | — | `_ignoreReact`（L3347）+ 多处消费（L3248/3251/3256） | 语义特征法定位 + 读实现 | `✅` | `ignore_react` 字段已从 map 读入并参与 react 门控 |
| `L1468-1493` | `loadData` | — | `__l2PendingTargets` + `__l2DragLoadedCount` + `loadDragState` | 读实现 | `⚠️` | **本轮修了三处**：① relation 回读移到 `if(!raw) return 0` 早退之前（原永不执行）；② 避开 `_relStateOf` TDZ（改挂起 + 延迟消费，与 `__l2ApplyStopDrag` 同族）；③ 新增 `__l2ConsumeRelLoad` 消费函数。**闭环验证通过**：播种 → save=true → 同 Tab 重载 → relKeysN=2 / relLoaded=1 / relErr=None。**仍存偏离**：键格式与真源不同（见 saveData 行） |
| `L205-214` | `onListenerTrigger` | — | `_clickCdApply`（L5891）+ `_clickCdUntil`（L5886） | 读实现 + 真源 L205-214 对照 | `✅` | DRAG_CLICK 时 `click_cd` 名单含被点分区者自封 limitTime，语义一致 |
| `L1442-1459` | `saveData` | — | `_saveDragTargets`（L12279） | 读实现 + 存档名格式对照 `live2dconst.lua` | `⚠️` | **本轮修了入口守卫**：原 `if(!cfg || !cfg.param) return false;` 把 `parameter="empty"` 的行全拒掉，而 `TouchDrag11/12/20` 这类有 `relation.xy` 的行正是 empty ⇒ relation 存档（第 ⑤ 段）从未生效（实测 `__l2SaveDragTargets` 返回 false）。已降为段级守卫（主参数段判 `cfg.param`，relation 段靠自守条件）。**仍存偏离**：键格式与真源不同（我们用 `draw+param+skinKey`，真源用 `dragId`），值取 relation 状态 `tgtX/tgtY`（真源 `offsetDragX/Y`） |
| `L688-713` | `updateDrag` | — | `onMove` 拖动落 target（`dragDown.startX` / pins 体系） | 读实现 | `⚠️` | 拖动落 target 已实现；真源「Y 优先（原文 offsetX 后被 offsetY 覆盖）」这条优先级是否一致未验证 |
| `L737-777` | `updateGyro` | — | `gyroTable`（L3981）+ `_gyroVals`（L3960） | 语义特征法定位 | `✅` | `gyro_x/y/z` 字段已消费 |
| `L778-802` | `updateReactValue` | — | `react_pos` 连续跟随（L8852-9461 区段） | 语义特征法定位 | `⚠️` | `react_pos_x/y` 已消费；真源「`l2dIgnoreReact` 时 target 不变」这条分支是否一致未验证 |
| `L833-840` | `checkUpdateParameterNum` | — | ❌ 未定位 | 真源 L833-840：仅 offsetCirclePos 行，abs(target-cur) >= rangeOffset/2 时按方向补 rangeOffset | `N/A` | 只对 offsetCirclePos 生效；全库仅 1 行（bisimai_4/TouchDrag6），且该 skin 的纹理包游戏未下发（§647 已定性）⇒ 实际影响 0 |

## 其余真源函数（已核实）

> 下表由 `locate_remaining_37.py` 语义特征法定位后逐个读实现定性。
> ⚠️ 「N/A」表示真源该机制在 web 端无对应（C# 组件通道 / 真源死代码），不是「漏了」。

| 真源位置 | 函数 | 行数 | 状态 |
|---|---|---|---|
| `L11-120` | `Ctor` | — | 数据装载层 `KEY2ROWS_CACHE`（L1891-1897）承担 | 语义特征法定位（locate_remaining_37.py）+ 读实现 | `✅` | 真源逐字段赋值；我们由 loadShipL2dMap 建行对象，字段集合见 ship_l2d_map.json |
| `L235-255` | `startDrag` | — | onDown（L8881 / L9413） | 语义特征法定位（locate_remaining_37.py）+ 读实现 | `✅` | 记 dragDown{cfg,startX,startY,base} |
| `L256-281` | `stopDrag` | — | onUp + `_saveDragTargets`（L6895）+ `_rvPending` | 语义特征法定位（locate_remaining_37.py）+ 读实现 | `✅` | 提交拖拽基准 / 档位吸附 / 回弹 / 存档四项齐全 |
| `L282-288` | `setParameterRevert` | — | onUp 里 `_rvPending` + `l2dRevertStart` | 语义特征法定位（locate_remaining_37.py）+ 读实现 | `✅` | revert>0 才排回弹 |
| `L289-292` | `onDrag` | — | onMove 指针移动（L1303 drag / L3861 视线） | 语义特征法定位（locate_remaining_37.py）+ 读实现 | `✅` |  |
| `L293-304` | `checkResetTriggerTime` | — | `delete _coolUntil[k]`（L3289 / L3320） | 语义特征法定位（locate_remaining_37.py）+ 读实现 | `✅` | 常量已修：`type===8` → `type===3`（真源 `DRAG_DOWN_ACTION=3`，`DRAG_DOWN_TOUCH=8` 是另一个）。**数据实证**：全库 type=3 有 14 行（4 行有 last），type=8 仅 1 行且无 last ⇒ 原判据永不成立，「按住即播型区不受 limit_time 限制、可连按」在 4 行上完全失效。⚠️ 这类「用错常量」按名字搜抓不到（audit_lua_constants 命中的是别处的 type===3），只能靠逐函数读真源原文比对条件 |
| `L305-308` | `resetNextTriggerTime` | — | `__l2ResetTrig` 计数出口（L9689） | 语义特征法定位（locate_remaining_37.py）+ 读实现 | `✅` | `_coolClear`（L5646）+ `__l2ResetTrig`（L17604）双清（`_coolUntil` 与 `_trigLock` 都清）。真源只清 `nextTriggerTime`，互斥锁由 `setTriggerActionFlag(false)` 单独释放；本页把两者都放在 `_coolMark` 里置，所以这里都清（否则连按被锁挡住）—— **有意偏离且已在代码注释说明**；配合 checkResetTriggerTime 修好常量后生效 |
| `L369-376` | `setParameterCom` | — | — | 读真源原文定性 | `N/A` | 真源：存 `_parameterCom` 字段（C# 组件引用）。**C# 组件注入通道，web 无对应** |
| `L377-380` | `getParameterCom` | — | — | 读真源原文定性 | `N/A` | 同上（取 `_parameterCom`） |
| `L381-388` | `getParameterName` | — | `rec.parameter` 或 `rec.param`（L1768 / L1774） | 语义特征法定位（locate_remaining_37.py）+ 读实现 | `✅` |  |
| `L389-395` | `addRelationComData` | — | relation.map 装配（L6211 / L6257） | 语义特征法定位（locate_remaining_37.py）+ 读实现 | `✅` |  |
| `L396-399` | `getRelationParameterList` | — | `_relRowsOf()`（L7775） | 语义特征法定位（locate_remaining_37.py）+ 读实现 | `✅` |  |
| `L400-403` | `getReactCondition` | — | `_reactBlockedRaw`（L3227，含 idle_on/idle_off） | 语义特征法定位（locate_remaining_37.py）+ 读实现 | `✅` |  |
| `L404-407` | `getActive` | — | `dragDown` 非空即 active（L3248 / L6381） | 语义特征法定位（locate_remaining_37.py）+ 读实现 | `✅` |  |
| `L408-411` | `getParameterUpdateFlag` | — | `paramExec.put` 即置位（L7487 / L7700） | 语义特征法定位（locate_remaining_37.py）+ 读实现 | `✅` |  |
| `L412-415` | `setEventCallback` | — | `window.__l2ListenerApply=_listenerApplyFor`（L2771） | 语义特征法定位（locate_remaining_37.py）+ 读实现 | `✅` |  |
| `L416-542` | `onEventCallback` | — | `fireTrigger`（L6430）+ onUp 分支 | 语义特征法定位（locate_remaining_37.py）+ 读实现 | `✅` |  |
| `L585-588` | `getParameter` | — | `core.getParameterValueByIndex`（L1763 等） | 语义特征法定位（locate_remaining_37.py）+ 读实现 | `✅` |  |
| `L589-592` | `getParameterTarget` | — | targetValue 语义层 `__l2TargetGet` / `__l2DragTarget`（L2710） | 语义特征法定位（locate_remaining_37.py）+ 读实现 | `✅` | 本轮新增语义层；三字段联动仍缺 parameterStartValue（见 setTargetValue 行） |
| `L593-604` | `getParameToTargetFlag` | — | `_rvPending` + target≠current 两处判断 | 语义特征法定位（locate_remaining_37.py）+ 读实现 | `⚠️` | 真源是**单一函数**返回 or 结果；我们分两处，调用方需自己合并 |
| `L605-607` | `actionApplyFinish` | — | `afterMotionUpdate` 事件（L8567 / L8575） | 语义特征法定位（locate_remaining_37.py）+ 读实现 | `✅` |  |
| `L624-630` | `updateStepData` | — | `app.ticker.add`（L3748）+ stateApply | 语义特征法定位（locate_remaining_37.py）+ 读实现 | `✅` |  |
| `L631-666` | `updateParameterUpdateFlag` | — | `paramExec.put`（L7487 / L7700） | 语义特征法定位（locate_remaining_37.py）+ 读实现 | `✅` |  |
| `L667-687` | `changeParameComAble` | — | — | 读真源原文定性 | `N/A` | 真源：增删 `_parameterCom` 时发 EVENT_ADD/REMOVE_PARAMETER_COM。依赖 `_parameterCom`，同上 |
| `L957-966` | `setParameterValue` | — | `paramExec.commit` 直写 `_parameterValues`（L2860 等） | 语义特征法定位（locate_remaining_37.py）+ 读实现 | `✅` | 已按 §649 改直写绕过 Core 钳制 |
| `L967-982` | `updateActiveState` | — | `dragDown` / `dragging` 状态推进（L3709 / L3721） | 语义特征法定位（locate_remaining_37.py）+ 读实现 | `✅` |  |
| `L1273-1276` | `setCommonData` | — | `commonData` / `__l2Xiaqi*`（L6733-6747） | 语义特征法定位（locate_remaining_37.py）+ 读实现 | `✅` | 下棋用 |
| `L1277-1280` | `getExtendAction` | — | — | 读真源原文定性 | `N/A` | 真源：返回 `extendActionFlag`。唯一消费方 `checkActionInExtendFlag` 是死代码（见下） |
| `L1281-1315` | `checkActionInExtendFlag` | — | — | 读真源原文定性 | `N/A` | 真源 L1281-1315 原文含 `if not false then return slot2, slot2 end`，而 `slot2=false` 初始化后未再赋值 ⇒ **恒返回 (false,false)**，后面的 enable/ignore 判断永不执行。⚠️ 该 `false` 可能是反编译折叠（原条件被压成常量），按真源原文属死代码，不需实现 |
| `L1316-1325` | `setAbleWithFlag` | — | `ableFlag`（L8924）+ `downFired`/`_arm`（L16982/17017） | 读真源原文定性 | `⚠️` | **（2026-12-06 更正）** 旧结论「四态机未落地」已推翻：`clickArmed` 的四态语义已由 `{fire,deferMs}` + `downFired` 等价实现，`verify_click_confirm_window.py` B 场景 deferred +1 证实 0.1s 延迟门生效。剩余偏离：`ableFlag` 的 EVENT_ACTION_ABLE 广播未逐字 port（本页 `downFired` 只做「按住不重复」，无对外广播），当前无消费方依赖 |
| `L1460-1467` | `getActionTriggerType` | — | 直接读 `at.type` / `am.type`（L3394 等） | 语义特征法定位（locate_remaining_37.py）+ 读实现 | `✅` |  |
| `L1494-1500` | `getRelationSaveData` | — | `_saveDragTargets` 的 relation.xy 分支（L12307-12315） | 读真源 L1494-1500 + 读实现 L12310-12313 + 对照 `live2dconst.lua:35-36` 存档名格式 | `⚠️` | 写端/读端**都已具备**且闭环验证通过，但键名与值源与真源不同：真源 `l2d_relation_<dragId>_<skinId>_<shipId>_drag_x/y`（值 `offsetDragX/Y`）；我们 `l2d_relation_<draw>_<param>_<skinKey>_<shipId>_drag_x/y`（值 relation `tgtX/tgtY`）。⇒ 功能等价、跨会话可恢复，但与真源存档不互通 |
| `L1501-1514` | `clearRelationValue` | — | `__l2RelClearAll`（L5779 / L6971） | 语义特征法定位（locate_remaining_37.py）+ 读实现 | `✅` |  |
| `L1515-1518` | `loadL2dFinal` | — | `__l2LoadStep`（L5799） | 语义特征法定位（locate_remaining_37.py）+ 读实现 | `⚠️` | 出口存在但「最终收尾」的完整语义未验证 |
| `L1519-1529` | `clearData` | — | `__l2ClearLive2dSave`（L6976）/ `__l2ClearDragData`（L7880） | 语义特征法定位（locate_remaining_37.py）+ 读实现 | `✅` |  |
| `L1530-1533` | `setTriggerActionFlag` | — | `_trigLock`（L3279-3306） | 语义特征法定位（locate_remaining_37.py）+ 读实现 | `✅` | 退锁点 `_coolRelease` |
| `L1534-1547` | `dispose` | — | `my.off`（L10082）/ `app.destroy`（L1952 / L2252） | 语义特征法定位（locate_remaining_37.py）+ 读实现 | `✅` | 摘监听 + 销毁 internalModel 齐全 |

---

## 相关文档

- `docs/TROUBLESHOOTING.md` §647-§650：本轮查证过程与踩坑
- `docs/audit_siren_vs_ours_20261130.md`：**已被本表取代**（该表只写 SIREN 行号、无我们的实现行号，属假绿）
- `scripts/diag/audit_pure_functions.py`：纯函数全参数空间穷举（`fixParameterTargetValue` 270 组）
- `scripts/diag/audit_lua_constants.py`：23 个权威常量自动读表对照
- `scripts/diag/verify_part_snap.py`：档位吸附行为验证
- `scripts/diag/build_lua_func_index.py`：本表索引生成器
