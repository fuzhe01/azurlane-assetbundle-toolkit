# Live2D 还原总目标 — 执行清单

> **这份是「做什么、做到什么程度算完成」，详细机制见 `LIVE2D_MECHANISM_SPEC.md`。**
> 目标已登记为会话 goal，后续按层推进，不再逐次征询。

---

## 零、已完成的前置工作

### 0.1 真源通读（2026-11-14 完成）

```
live2ddrag.lua          **67 / 67 函数全部读完**（1547 行）
  交互核心：Ctor · startDrag · stopDrag · updateDrag · updateCircleDrag
            updatePartsParameter · updateParameterValue · setTargetValue
            updateParameterUpdateFlag · updateTrigger（16 个 type 分支）
            updateRelationValue · checkReset · updateStateData
            checkClickAction · onEventCallback · stepParameter
            saveData · loadData · clearData · clearRelationValue
            listener（onListenerEvent / onListenerTrigger / getChangeCheckName）
            updateGyro · updateReactValue · dispose

mainpaintingview.lua    构图核心（AdjustPosition / GetPositionAndScale）
mainlive2dpainting.lua  **30 / 30 全读完**（453 行）
live2dpainting.lua      scale / mask / live2d_offset 关键段
live2d.lua              遮罩段（clearMaskTexture / CubismMaskController）
live2dconst.lua         SaveDragData / GetDragData / ClearLive2dSave
live2dpainting.lua 常量  actionTrigger.type 1-16 + relation 101-104 枚举
camerafixmgr.lua        targetRatio=1.7777 · referenceResolution 1920×1080 · scaleFactor 算法
ship_l2d_tips.lua       62 皮肤（**已撤回，与 HitAreas 重复**）
ship_skin_newmainui_shift.lua  236 皮肤 l2d_shift/skin_shift
```

### 0.2 产出的数据资产

```
Output/gallery_v2/ship_l2d_shift.json     236 皮肤（by_model 索引）
Output/gallery_v2/ship_l2d_tips.json      62 皮肤（已撤回不加载，保留作资产）
scripts/build_l2d_shift.py                提取脚本
scripts/build_ship_l2d_tips.py            提取脚本（头部标注已撤回）
```

### 0.3 已入库的判据

```
scripts/diag/verify_param_handoff.py      H1 drag不回弹 / H2 click-chain / H3 回弹型反向对照
scripts/diag/verify_split_follow.py       F1跟手 / F2可反复拖 / F3松手保持 / F4阴性
scripts/diag/audit_param_writers.py       44 个 paramExec.put 写入点审查清单
scripts/diag/verify_transport.py          传输层 11 条
scripts/diag/verify_touchpart_negctl.py   点空白 4 条
```

---

## 一、六层目标与完成判据

### L1 构图 —— **最高优先，影响全部 264 模型**

**真源公式（三层嵌套，已逐字确认）**
```
① _tf               anchoredPosition = skin_shift − 145
                    localScale       = l2d_shift[3]
  ② live2dContainer    anchoredPosition = l2d_shift − skin_shift
  ③ 模型 _tf           localPosition = live2d_offset[1..3]
                       localScale    = live2d_offset[4]

模型中心 = (skin_shift − 145)
         + l2dScale × ((l2d_shift − skin_shift) + live2d_offset[4] × live2d_offset[1..3])

有效缩放 = l2d_shift[3] × live2d_offset[4]
```

**当前实现错在哪**
```
· 用「模型画布 fit 到视口」估算模型大小 ⇒ 完全绕过 live2d_offset[4]
· 用「内容框 / 画布框」当取景基准 ⇒ 真源不做内容框 fit
· 位置用 l2d_shift（缺 −145）⇒ feiteliekaer_4 多右移 79px
```

**完成判据**
```
C1-1  264 模型逐个数：模型有效缩放 == l2d_shift[3] × live2d_offset[4]
C1-2  264 模型逐个数：模型中心 == 上述公式（误差 < 1px）
C1-3  全库方差：偏差集中在常数（证明公式自洽，不散开）
C1-4  对照图：264 模型拼一张总览，人眼确认无系统性偏移
```

**⚠️ 已知风险**
`live2d_offset` 的坐标系（Unity UI 单位 or 模型画布单位）在 Lua 层看不到，
需 prefab/反汇编确认；若搞错，C1-2 会整体偏一个常数。

**⚠️ 特殊肤色**：`biaoqiang/z23/lafei/lingbo/mingshi/xuefeng` 的 L2D Y 被
`GetHalfBodyOffsetY()` 强制覆盖（`rect.height * −0.5 + 325 * localScale.y`）。

---

### L3 拖动吸附 —— 111 行，含用户报的两个模型

**真源 `updatePartsParameter`（L309-363）**
```
松手时：从 parameterTargetValue 出发，找 parts 里最近档位（受 partsData.type 方向限制）
        ⇒ offsetDragTargetX/Y = 该档位；setTargetValue(该档位)

触发条件（三者之一）：offsetX/offsetY 非 nil · type==DRAG_DOWN_TOUCH · offsetCirclePos
```

**当前实现**：完全未实现。

**为什么这是「拖不动」的原因**
```
touch_drag28: parts = [-30, 0, 30]，中点 -15
拖 150px ⇒ -30 → -27（离中点还差 12）
松手 ⇒ 吸附回 -30（距离 3 < 到 0 的 27）⇒ 看起来完全没动
```

**完成判据**
```
C3-1  parts=[-30,0,30] 的行：拖过中点（> -15）松手 ⇒ 停在 0；未过 ⇒ 停在 -30
C3-2  partsData.type 方向限制生效（就近 / 向下 / 向上）
C3-3  阴性：无 parts_data 的行不受影响
C3-4  全库 111 行逐行验吸附结果
```

---

### L4 交互触发 —— 3329 行（type=2 占 80.7%）

**真源 `updateTrigger` 16 个分支（全部已读）+ `checkClickAction`**

| type | 语义 | 行数 |
|---|---|---|
| 1 TIME | 按住 + 参数≈num(25%容差) + 超 time 秒 | 95 |
| **2 CLICK** | **点击（位移<30px 且 时长<0.5s）** | **3329** |
| 3 DOWN_ACTION | **按住 time 秒**（不是按下即播） | 14 |
| 4 RELATION_XY | 双轴进 range + 保持 time 秒 | 8 |
| 5 RELATION_IDLE | `const_fit`：idle 号 → target | 1 |
| 6 CLICK_MANY | 点击 → 档位轮转 | 24 |
| 7 LISTENER | `_listenerTrigger` | 94 |
| 8 DOWN_TOUCH | 按住时参数**持续增长**（deltaTime/offsetX） | 1 |
| 9 CLICK_PARAMETER | 点击 + 参数≈num(0.05) | 12 |
| 10 ANIMATION_PLAY | trigger_name + trigger_rate | 28 |
| 11 CLICK_RANGE | 点击 + 参数 ∈ [range) | 41 |
| 12 EXTEND_ACTION_RULE | 只置 extendActionFlag | 24 |
| 13 WITH_PARAMETER_MOVE | 参数≈num(10%) 或每 10 帧查变化后累加 | 7 |
| 14 MOVE_DOWN_UP | 拖入/松手双时机 | 0 |
| 15 GAME_XIAQI | 点击 → 事件 → 用返回 target | 9 |
| 16 GAME_XIAQI_RESULT | commonData 有结果 | 2 |

**当前实现差异**
```
D18  点击判定用 moved>=6，真源是 位移<30 且 时长<0.5s   ← 拖 10px 就判成拖动
D19  type=3 当「按下即播」，真源是「按住 time 秒」
D20  type=8 参数持续增长未实现
D21  type=5 const_fit 未实现
D24-26 type 13/14/15/16 未实现
D27  firstActive/firstStop 边沿检测（用每帧条件代替）
D28  触发冷却 nextTriggerTime = limitTime
D32  fillterAction 动作池随机
D33  isApplyStopDrag ⇒ 播动作前 stopDrag
```

**完成判据**
```
C4-1  type=2：位移 29px+时长 0.4s ⇒ 触发；位移 31px 或 时长 0.6s ⇒ 不触发（双向）
C4-2  逐 type 各有一条阳性 + 一条阴性
C4-3  全库按 type 分组统计触发成功率，未实现的 type 显式列出（不静默）
```

---

### L2 参数写入 —— 435 行 type=None

**真源 `updateParameterUpdateFlag`（L631-665）+ `updateDrag`（L711）**
```
拖动态                → _parameterUpdateFlag = true（updateDrag 无条件置）
非拖动 + type ∈ {2,5动态,7,8,10,13,14,15} → true
非拖动 + 其他（None/3/4/6/9/11/12/16）    → **false ⇒ 参数一帧都不写 ⇒ 交给 motion**
无 offsetX/offsetY 的行：updateDrag 早退 ⇒ 拖动时也不置 true
```

**真源三层数据流（不可合并）**
```
updateDrag      → offsetDragX = offsetDragTargetX + Δ/offsetX
（松手）        → offsetDragTargetX = fix(offsetDragX)
（吸附）        → offsetDragTargetX = 最近档位
setTargetValue  → parameterStartValue = 旧 parameterTargetValue
                  parameterTargetValue = 新值
updateParameterValue:
    |value − target| < **0.05** → value = target（收敛门）
    elseif smoothTime > 0      → CustomSmoothValue(start, target)
    else                       → value = target
setParameterValue → 只记 parameterValue / parameterSmooth，**不写 core**
```

**真源 `stepParameter` 每帧 11 步固定顺序**
```
updateStepData → updateActiveState → updateTrigger → updateParameterUpdateFlag
→ updateGyro → updateDrag → updateCircleDrag → updateReactValue
→ updateParameterValue → updateRelationValue → checkReset
→ loadL2dStep = false
```

**当前实现差异**
```
D1   parameterStartValue = 旧 target 未实现（平滑起点错）
D2   拖动无平滑（平滑只用于点击链）
D3   无 0.05 收敛门
D5   saveData 存 core 当前值，真源存 parameterTargetValue
D7   checkReset 到期未清 4 个 offsetDrag*
D8   sensitive=4 常量被 offset_x 顶替
D9   circle 跨边界（checkUpdateParameterNum）未实现
D10  offsetCircle 默认 "" 非 nil
D11  revertIdleIndex 三种形态（false/true/表）
D13  type=None 时每帧重申（违反「不写」）★
D14  无 offset 的行拖动时也不该写
D27  边沿检测
D29  setParameterValue 不写 core
```

**完成判据**
```
C2-1  三字段独立验证：平滑过渡时 start/target/value 三者不同
C2-2  0.05 门：差 0.04 ⇒ 一帧到位；差 0.06 ⇒ 走平滑
C2-3  type=None 的行：不动时该参数逐帧不变（证明没写），拖动时变
C2-4  11 步顺序：用探针记录每帧调用序列，与真源逐条比对
```

---

### L5 联动 / listener

**真源 `updateRelationValue`（4 种 relation type）+ `onListenerEvent`**

```
relation 101 drag_x        → v = offsetDragX or item.start or startValue
relation 102 drag_y        → v = offsetDragY or ...
relation 103 action_index  → v = relation_value[actionListIndex]
relation 104 idle          → 三条件：idle号匹配 + relationActive + 过 item.time 秒

每条独立：item.target / item.value / item.parameterSmooth / item.enable
收敛门 **0.01**（不是 0.05）；用 **SmoothDamp**（不是指数低通）

listenerChange：监听他区事件 → 改自己 target
                （actionTrigger.change_focus == false ⇒ 存 prepareTargetValue，
                  等动作结束才写）
listenerApply ：按 target 区间 → 切待机组（EVENT_CHANGE_IDLE_INDEX）
```

**规模**：relation.xy 36 行 · relation.map 24 行 · listener_data 129 行

**完成判据**
```
C5-1  4 种 relation type 各一条阳/阴
C5-2  每条 relation 独立状态（多条联动不互相干扰）
C5-3  listenerChange 的 change_focus=false 延迟写生效
C5-4  listenerApply 切待机组生效
```

---

### L6 遮罩 / 分屏 —— **等游戏基准，不主动改**

**已排除（都有实测证据）**
```
✗ 遮罩没生效       → isUsingMasking=true, r._clippingManager 存在,
                     _maskRenderTexture 有纹理, bufSize=2048, glLost=false
✗ 参数值错         → touch_drag28 = -30 与真源一致
✗ 每帧重申抢写权    → 此时 __l2DragTarget == {}
✗ 缺父容器偏移      → 那是构图问题，不影响遮罩裁切
```

**已确认的遮罩结构（feiteliekaer_4 稳定态）**
```
fan-in：ArtMesh(idx 0) 被 94 件使用 · ArtMesh26(idx 845) 被 10 件使用
        ArtMesh583(9) · ArtMesh101(7) · ArtMesh120(7)，遮罩件共 5 个
ArtMesh26 在 -30 时屏幕 x = 221..519
```

**唯一未验证项**
```
游戏里 ArtMesh26 在 -30 时是否也裁在画布中心（x≈524）？
⇒ 需游戏截图/录屏
⇒ 在此之前不动代码
```

---

## 二、执行顺序（依赖决定，不可调换）

```
① L1 构图        公式确定、影响全部 ⇒ 后续验证的基准
② L3 拖动吸附    111 行，直接对应两个报障模型
③ L4 type=2      3329 行 / 80.7%
④ L2 参数写入    435 行，与 ③ 耦合
⑤ L5 联动
⑥ L6             等基准，标记 blocked
```

**为什么 L1 必须先行**：它改变所有模型的视觉基准。
先改 L3/L4 再改 L1，那些验证结论会在新构图上失效，必须重做。

---

## 三、验收纪律（每一层都适用）

```
1. 判据必须「在几何位置真实触发」，不是读参数值
   —— splitScreenX 恒 null 三年没人发现，就是因为它优雅降级了

2. 每个判据必须有阴性对照，且阴性侧要真的失败
   —— 阴性不失败的判据没有区分力

3. 不得用「看起来对」代替真源逐字核对
   —— 本轮 36 条差异全部来自逐字核对

4. 逐层完成后立即入库：docs/LIVE2D_MECHANISM_SPEC.md + docs/GAPS.md + git commit

5. L6 在拿到游戏基准前，不许猜、不许改
```

---

## 四、明确不知道的事（不掩盖）

```
U1  live2d_offset 的坐标系（Unity UI 单位 / 模型画布单位）
    ⇒ Lua 层看不到，需 prefab 或反汇编

U2  游戏里正切模型画布尺寸
    ⇒ 只知道 live2d_offset[4] 是 scale，不知道基准宽高

U3  ArtMesh26 在 -30 时的裁切位置是否与游戏一致
    ⇒ 需游戏截图

U4  listener 的细节（onListenerTrigger 的触发源）
    ⇒ 读了函数，但谁调 onListenerEvent 未追

U5  L2D 状态下的 UI 覆盖层（chat/tags/top/right panel）对构图的影响
    ⇒ mainlive2dpainting 只负责模型，UI 是别的对象
```

**这些不确定项，会随着 L1~L5 的实测逐步收敛或明确标注为"需基准"。**
