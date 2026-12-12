# 症状清单（V17-b P1-b）

> 每条 = **现象 + 真源行号 + 可自动跑的判据 + 状态**。四栏都可复算。
> 生成器：`scripts/diag/gen_symptom_list.py`（数据在脚本内的 `ITEMS`）。

| ID | 领域 | 现象 | 真源 | 判据 | 状态 |
|---|---|---|---|---|---|
| S01 | 符纸 | 第三张符纸在 touch_drag8 播完后被自动去掉（游戏里保留） | live2ddrag.lua:1417-1420（focus==1 且正在播同一动作 ⇒ 允许重播）<br>C# Live2dChar.GetDragPart @0x3B83482（raycast→FindIndex→max(idx+1)） | `scripts/diag/verify_talisman_retrigger.py` | ✅ 已修+已验（2026-12-12，用户目视确认） |
| S02 | 符纸 | 三张符纸的出现顺序/位置不对（第 2、3 张不在画布内） | 真源「逐层出现」：点 6 → 7 移入画布；点 7 → 8 移入画布 | `scripts/diag/verify_talisman_persist.py` | ✅ 已验（8s 后 p162=p163=p164=1；阴性 endValues 改 0 ⇒ 全 0） |
| S03 | look 跟随 | 鼠标在模型上移动时，身体/视线参数被推出游戏量程（ParamAngleX 24.03 vs [-20,20]、ParamEyeBallX 0.80 vs [-0.1,0.1]） | 我们：index.html:9550-9588 look ticker，v = eyeT.x * factor（30/10/1），<br>     量程用默认 [-f,f]（__l2LookRange），**不是**游戏量程<br>真源：live2ddrag.lua:907-925 fixParameterTargetValue（按**行 range** 钳）<br>     + C# FixedReactRange @0x3B83D97（按**皮肤级 paraRanges** 钳）——两套并存 | `scripts/diag/probe_para_range_effect.py（取证探针，非 PASS/FAIL 判据）` | 🔴 缺实现（钳制用了默认量程，非游戏量程） |
| S04 | look 跟随 + 量程 | 同一根因的第二段：游戏量程数据整条链没有（产物里 l2d_para_range 0 条） | C# FixedReactRange @0x3B83D97：react 激活 ⇒ 参数钳进 [min,max]<br>数据源：live2dpainting.lua:170-173 SetParaRange（**type=="table" 才生效**）<br>有效量程：inputs/azdata/azdata_ship_skin_template.json 的 94 个字典（258 参数条目） | `scripts/diag/probe_para_range_effect.py` | 🔴 缺实现（钳制缺 + 量程数据缺） |
| S05 | react | 「哪些动作会触发 react」没有门控（我们按 reactX/reactY 直接驱动） | C# SetAction @0x3B83014：react = reactMotions[action]（字段 0x40/0x48）<br>Lua live2d.lua:664 SetReactMotions(idleActions)<br>真源 reactPos 每帧来源：live2ddrag.lua:778-800 updateReactValue ← stepParameter(:608)<br>     → updateStepData(:625) ← live2d.lua:429 liveCom.reactPos | —（暂无自动判据） | 🔴 缺实现 |
| S06 | 参数写入 | 多来源叠加同一参数时行为可能与游戏不同（relation 与 state 同时写） | C# AddParameterValue @0x3B83F87 / removeParameterValue @0x3B840D8 /<br>ChangeParameterData @0x3B84192（三者共用 _CustomParameterDic，字段 0xB0）<br>Lua live2d.lua:506/512 每个拖动行初始化都 Add 一次 | —（暂无自动判据） | 🔴 缺实现（我们的 paramExec 只有「值+优先级」，无 blendMode 维度） |
| S07 | 拖动 | 播放中重播同一动作不生效（库硬拒） | 库 pixi-live2d-display MotionState.reserve：if(group===currentGroup && index===currentIndex) return false | `scripts/diag/verify_talisman_retrigger.py` | ✅ 已修+已验（play() 走 _startMotion 直调绕过 reserve） |
| S08 | 拖动 | 拖动参数是否写进 core（:707 是死代码还是丢寄存器） | live2ddrag.lua:693 slot1=nil / :706 if slot1 then / :707 setTargetValue<br>:699 offsetDragX = offsetDragTargetX + dx/offsetX | `scripts/diag/probe_707_drag_writes_param.py` | ✅ 已定案=丢寄存器（线性递增 0→0.2594→…→4.3172；阴性 offset 改 0 全 0） |
| S09 | 拖动 | 拖动行主参数是否随拖动距离线性变化（松手吸附是否正确） | C# 侧无对应；真源 live2ddrag.lua:309-363 updatePartsParameter<br>:330 slot2==uv0 ⇒ 最近档；:335 ==uv1 ⇒ 向下；:340 ==uv2 ⇒ 向上 | `scripts/diag/l2d_parts_snap_verify.py（当前报「无 TouchDrag10 几何」⇒ 未能验证）` | ⚠️ 已实现未验（页面 :19883 L3 松手吸附，但验证脚本跑不起来） |
| S10 | 判定区 | 同一位置多个 drawable 时，游戏取序号最大的那个，我们取第一个 | C# GetDragPart @0x3B83482：max(FindIndex(DragParts,name)+1) | —（暂无自动判据） | ⚠️ 差异存在，影响面待评估（几何重叠场景） |
| S11 | 动作 | 每帧驱动的参数写入语义（是否硬覆盖） | C# LateUpdate @0x3B83A81：SetParameterValue(param,val,Override,weight=1.0f)<br>Override 公式：new = value*weight + current*(1-weight) | —（暂无自动判据） | ✅ 等价（weight=1.0 ⇒ 纯覆盖，与我们直接写 core 一致） |
| S13 | 诊断能力 | 参数被谁写坏了 / 复位不干净 —— 只能靠逐个探针手工比对，没有归属能力 | SIREN `scripts/tests/probe/diff.mjs` 的四类归属：<br>idle 常量曲线 / 机器 parameterName / relation / 物理引擎层 | `scripts/diag/param_diff.py` | ✅ 已落地（snapshot/diff 两子命令；实测 aerbien_3 取到 73 参数、差分 4 个均标出写入者） |
| S12 | D33 | 播动作时是否强制结束拖动 | live2ddrag.lua:543-549 isApplyStopDrag（唯一条件：type==DRAG_MOVE_DOWN_UP ⇒ false）<br>:425-426 调用 | `scripts/diag/verify_d33_positive.py` | ✅ 已关闭（阳性 PASS；出口可达 + 幂等已证） |

## 备注

- **S01**（符纸）：两层障碍：库 MotionState.reserve 硬拒同组同 index；clickArmed 的 down 分支不置标记
- **S02**（符纸）：探针要点：每步都要重新定位当前可见的那张，不能复用首次坐标
- **S03**（look 跟随）：归因经审核更正：越界来自 **look 通道**（eyeT.x=0.8009 ⇒ 24.03=0.8009×30），**不是** react_pos（抽样模型 react_pos 行数=0）
- **S04**（look 跟随 + 量程）：另一份 ship_skin_template.json 的 95 个非空值是**字符串**形态，真源会全跳过；生成器 scripts/build_para_range.py 已写好（待 --apply）
- **S05**（react）：reactMotions 是 Dictionary<int,bool>；idleActions 的确切来源待定
- **S06**（参数写入）：CustomsParameterData = {float value; blendMode}；Lua mode→blendMode：1→Override、2→Additive（Multiply 永不生效）
- **S07**（拖动）：真源 clickTriggerTime = now+0.1 允许 0.1s 后重播；与 S01 同一脚本（S01 验的是符纸语义，此条验的是重播机制本身）
- **S08**（拖动）：unknown(:707) 已关闭
- **S09**（拖动）：parts_data.type 实测全库 110 行 None + 1 行 type=2（该行 param=None ⇒ 影响 0）
- **S10**（判定区）：符纸三张实测等价（贴第三张后命中 TouchDrag8）
- **S11**（动作）：常量 1.0f @0x12DCC98 实测
- **S13**（诊断能力）：未移植 reset/pose 两个子命令（需页面对等机制与 moc3 顶点计算）
- **S12**（D33）：与 l2d_ignore_drag 无关（后者是 CheckStopDrag 的前置）

## 统计

- ✅ 已修/已验：7 条
- ⚠️ 已实现未验 / 差异存在：0 条
- 🔴 缺实现：4 条

