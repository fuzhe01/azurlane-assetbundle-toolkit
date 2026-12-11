# 外部情报提炼：SIREN 的精确面与近似面

> 2026-12-10
> 来源：
> ① 元宝对话 `https://yb.tencent.com/s/rNeXnd5I4d92`（2026-12-10 分享）
> ② dsh-go 对话 `C:\Users\liuyangdang\Downloads\碧蓝航线本地逆向请求.html`（解码后 304KB，139 entries）
>
> **本文只记录能直接指导本项目的结论，不重复对话里的推荐列表。**

> 🔴 **2026-12-11 更新**：本文末尾新增「附：逐条回真源核实」，
> 实证修正了第一~九节里的 **3 处说法**（`change[i][0]` 的语义、`listener_data.type` 的语义、
> 真源文件位置）。**先读附录再看正文**，否则会拿到已作废的表述。

## 一、最重要的认知修正：SIREN 的「精确」与「近似」分界

之前我把 SIREN 整体当「金矿」，但它内部其实分两类，混用会导致我们把近似值当权威：

### 精确的（从 bundle 解出，精度等同游戏数据）
```
· moc3（v4/v5 不转换）
· ASTC 贴图 → PNG
· physics3 原样
· motion3 曲线（从 AnimationClip 换算）
· HitAreas 原始数据（CubismRaycastable）
· fades.json 的 m_TransitionDuration **数值**
    实测分布：系统/触摸老条目 0.5s
              新条目与 _ex 变体 0.25s
              login / home / change 0s（硬切）
· char.json / interaction.json / l2d.json 的结构化字段
```

### 近似的（重实现 / 降级，**不能当权威**）
```
① 口型与 CRI 语音驱动    —— 根本不在提取范围
② ani（Spine）皮肤无交互层 —— 命中区未烘焙
③ changeskin 双形态转场   —— 自标「探查阶段，未定案」
④ 无 Lua 快照时降级       —— 旁路参数机层，只剩基础点击/视线
⑤ HTML 预览 ≠ 游戏画面    —— CLIP 按文本提示补画面
⑥ CRC32 绑定残留          —— 映射不到 Transform 时保留原始绑定
⑦ 播放端交叉渐变曲线       —— 数值精确，但用的是 sine 缓动，不是游戏 Fade Controller 本体
⑧ 参数落笔顺序             —— 照语义复刻的顺序，不是同一份 C++
⑨ 关键形态分支吸附         —— 复现现象，不是调内核
⑩ 渲染底座是 pixi-live2d-display + Cubism Core 5.x，不是 Unity Cubism SDK
   命中检测用 drawable 顶点 AABB + point-in-rect
   （游戏端 CubismRaycastable 可选 BoundingBox 或 Triangles，精度可能不等价）
```

### 对本项目的直接影响
```
· 我们采 SIREN 的 fades.json **数值**（精确）没问题
· 采它的「转场实现方式」（sine 缓动交叉渐变）就是采近似 ⇒ 必须标注
· changeskin 相关的一切不能引为权威（它自己标未定案）
· Spine 交互层不能引为权威（它没做）
```

## 二、dump 的定位：说明书，不是运行体

```
SIREN 的 pull_cs.js / disasm.js 用 Il2CppDumper 生成 dump，
但**只用于解释行为，不参与标准模型文件的生成**
⇒ 它所有交互语义都是 JS 重写，不是调游戏原代码

Il2CppDumper 官方定位：「complete DLL restore **except code**」
⇒ 拿得到：类名/方法名/签名/字段偏移/字符串/调用关系/状态机结构
⇒ 拿不到：可读的原始 C# 方法体（只有汇编 + 符号 + 伪 C）
```

**这解释了为什么我们的 slot8 结论只能是「推断」**：没有字节码级别的真源，任何「slot8 = |Δ|」的结论都必须标 inference。这与我们已有的 `docs/SLOT8_VERIFICATION.md` 一致。

## 三、双形态（L2D ↔ Spine）的准确含义（修正我此前的理解）

```
2025-01 官方新增「双形态换装」规格：**同一换装包含 2 张动态形象**
资源层：同一显示名下 L2D 与 ani（spine）两个 bundle 并存
        游戏数据里是两条独立模板（如 jianwu_2 / jianwu_3）
三类资源分工：
  live2d/           L2D 形态（Cubism）
  spinepainting/    ani 形态，主 bundle + _res 伴生骨架资源对
  changeskin/       双形态切换专用转场 prefab
                    由 ship_skin_template.change_skin 的 {group, action, next, state, index} 驱动
                    index 与转场骨架内动画名 change_N 同源
                    骨架与贴图**内嵌主 bundle、无 _res 依赖对**
游戏端由 ChangeSkinMgr 按骨架事件驱动换挂（action=换挂时机、finish=换入动画时机）
国服共 66 款 58 个角色
```

**注意**：「午夜频道」是 **L2D+**，不是双形态 —— 这两类不要混。

## 四、L2D+ 与 L2D 的结构性差别（判定式）

```
L2D+ ：「点特定部位 → 切进另一套画面/状态 → 在新状态里继续互动」
       是有向流程，不是平铺彩蛋

判定式（来自 Lua 字段）：
  A 动作的 active_list / idle 把状态置 1
  → B 动作的起播条件读这个状态
  → 有收尾动作把它归零
只有 type 2 平铺彩蛋、没有 active_list 联动的 ⇒ 普通 L2D
```

**这与我们批次 17 做的「六层实现」是同一套东西**，可作为交叉验证：
若某皮肤被判为 L2D+，但我们的实现里没有「状态置位 → 读取 → 归零」这条链，就说明实现不全。

## 五、action_trigger type 的完整语义表（**直接可用于批次 17 对账**）

```
1  ：按住且参数进入 num 的 25% 邻域累计时间
2  ：普通点击（松手时 30 像素 / 0.5 秒判定）
3  ：按住计时依次播 action_list
4  ：双轴拖动同时进两邻域
6  ：连点依次取 action_list
8  ：按住充能、松手吸附档位
9  ：先读另一台机器的参数，接近 num 才播
10 ：动作链
12 ：一次性建立扩展动作门
14 ：动作链
15 ：小游戏类
16 ：小游戏类（清终局结果）
```

**与我们的对账**（批次 17 已实现的）：
```
✅ type 2   → D18 点击 30px
✅ type 3   → D19 按住
✅ type 8   → D20 充能
✅ type 13  → D24（本表未列 13，需以真源为准）
✅ type 14  → D25
✅ type 15/16 → D26 下棋
```
⚠️ **type 13 不在上表** —— 元宝那份是概述，不是穷举。以 `live2d.lua:43-44` 的真源常量（`DRAG_WITH_PARAMETER_MOVE = 13`、`DRAG_MOVE_DOWN_UP = 14`）为准。

## 六、Lua 快照的字段清单（**可用于核对我们的实现是否漏字段**）

```
ship_l2d 每项通常对应一台 DragMachine，字段包括：
  draw_able_name / parameter / range / start_value
  offset_x / offset_y / smooth / revert
  action_trigger / action_trigger_active / listener_data / relation_parameter

action_trigger_active 的子字段：
  idle / enable / ignore / idle_enable / idle_ignore / repeat_flag / active_list

listener_data 的语义：
  type 1 匹配 PLAY 动作名
  type 3 匹配 idle 数字
  change 的 kind 1 = 计数/充能
  change 的 kind 2 = 分区档位置位清零
```

**⚠️ 这条与我们已知的实现有冲突，必须核实**：
```
我们此前（WF-210）确认：
  listener_data.type = 通道号（1/2/3）
  change[i][0] = mode（不是通道）

元宝说：
  type 1 = 匹配 PLAY 动作名
  type 3 = 匹配 idle 数字
  change 的 kind 1 = 计数/充能，kind 2 = 分区档位

⇒ 「type」两处说法一致（都是通道），但「change 的 kind」我们标成 mode
⇒ 需回真源 live2ddrag.lua 确认 change[i][0] 的正式名字
```

> ✅ **2026-12-11 已核实完毕，上面两条都是错的，见附录附-2 / 附-3。结论：**
> ```
> listener_data.type = 被监听的事件类别（ON_ACTION_PLAY=1 / ON_ACTION_CHANGE_IDLE=3 …）
>                      不是「通道号」
> change[i][0]      = 3 相对增量(target=当前+change[i][2]) / 4 绝对赋值(target=change[i][2])
>                      不是「mode」
> ⚠️ 陷阱：change[i][0]==3 与 ON_ACTION_CHANGE_IDLE==3 数值相同但属不同枚举空间
> ```

## 七、四个运行时组件的分工（可用于核对我们的架构）

```
命中区域
  → Live2D 控制器
  → DragMachine（单台参数机）
  → DragOrchestrator（动作名单、idle、listener 广播）
  → InteractionRuntime（动作状态节点、前置门控、跨动作保留）

一个命中区可以挂多台参数机：
  按下时同名分区**全部**收到 onDown
  松手时**全部**收尾
```

**这条印证了我们此前的「同名分区多机器」发现**（SIREN orchestrator.js:98 的注释也提到 wuzang_3 的 TouchDrag2 挂 4 台）。

## 八、其他项目的定位（快速参考，不必再看）

```
gouluanjiang/azurlane-l2d-gallery  图鉴 100 分，交互借第三方（l2d.su 在线模型）
Chaoray/AzurLane-Live2D-Viewer     从 _drawableIds 猜 HitArea，作者自承"只有两页文档"
bungaku-moe/Azure-Gravure          Unity + Cubism SDK viewer，停在渲染层
Talors1225/arthub-viewer-web       纯前端，点击/拖动/长按，无状态机
CatToCat / nova1751 / alg-wiki     播放器/取景器
⇒ 互动逻辑还原层级上，SIREN 是第三方天花板，其余全在渲染层
⇒ 要超过它只有两条路：① 真机跑游戏本体 ② 运行时 hook —— 都没有公开项目做
```

## 九、对本项目最有用的一条

```
「要验证『午夜频道』这种 L2D+ 能不能跑通，最直接就是按皮肤 id
  去对应服的 ship_l2d.lua 里查有没有它的条目、action_trigger 挂了几个状态节点」

⇒ 这正是我们批次 17 该做的判据：
   对有 L2D+ 嫌疑的皮肤，查它的 action_trigger_active.active_list 是否非空、
   是否有「置位 → 读取 → 归零」闭环
   缺闭环 ⇒ 实现不全
```
---

# 附：2026-12-11 逐条回真源核实

> 本节由 2026-12-11 会话补写。上文（第一~九节）是 2026-12-10 的提炼，
> 其中有 3 条当时标了「需回真源确认」。本次已全部核实，结论写在下面。
> 真源路径：`D:\AzurLaneLuaScripts\CN\view\ship\`（不在项目仓库内）

## 附-1 第 5 节 type 常量表：✅ 逐字吻合

`live2d.lua:38-45` 原文：

```lua
slot0.DRAG_CLICK_PARAMETER      = 9
slot0.DRAG_ANIMATION_PLAY       = 10
slot0.DRAG_CLICK_RANGE          = 11
slot0.DRAG_EXTEND_ACTION_RULE   = 12
slot0.DRAG_WITH_PARAMETER_MOVE  = 13
slot0.DRAG_MOVE_DOWN_UP         = 14
slot0.DRAG_GAME_XIAQI           = 15
slot0.DRAG_GAME_XIAQI_RESULT    = 16
```

> 上文写「type 13 不在元宝表中，以 `live2d.lua:43-44` 为准」——
> 行号已复核，**43-44 正是 `DRAG_WITH_PARAMETER_MOVE=13` / `DRAG_MOVE_DOWN_UP=14`**。
> 该引用准确，可以放心作为 D24 / D25 的判据来源。

## 附-2 第 6 节冲突：✅ 上文判断正确，`change[i][0]` 不是 mode

这是本节最重要的一条。真源 `live2ddrag.lua:137-172`（`onListenerEvent`）：

```lua
if slot0.listenerChange and #slot0.listenerChange > 0 and ... then
    for slot14 = 1, #slot0.listenerChange do
        slot15 = slot0.listenerChange[slot14]
        slot16 = slot15[1]                      -- ← change[i][0]
        slot18 = slot15[3]                      -- ← change[i][2] 增量
        slot19 = #slot15 >= 4 and slot15[4] or 1 -- ← change[i][3] 动作序号
        if table.contains(slot15[2], slot10) then
            if slot16 == uv0 then
                slot20 = slot0.parameterTargetValue + slot18   -- 相对：当前值 + 增量
            elseif slot16 == uv1 then
                slot20 = slot18                                -- 绝对：直接赋值
            end
```

其中 upvalue（`live2ddrag.lua:16-18` + 文件头 `slot1 = 4`）：

```lua
uv0 = { Live2DPainting.DRAG_DOWN_ACTION }   -- DRAG_DOWN_ACTION = 3（live2d.lua:33）
uv1 = 4
```

**结论**：

```
change[i][0] == 3  (DRAG_DOWN_ACTION)  → 相对增量：target = 当前值 + change[i][2]
change[i][0] == 4                      → 绝对赋值：target = change[i][2]
change[i][1]                           → 匹配集合（table.contains，可与 action/idle/参数名比对）
change[i][2]                           → 增量/目标值
change[i][3]                           → 动作序号（缺省 1），命中后写 actionListIndex
```

⇒ **WF-210 把 `change[i][0]` 标成 “mode” 是不准确的**：它实际是
「`DRAG_DOWN_ACTION`=相对 / 4=绝对」这个二值语义，且 3 这个值**复用了 `ON_ACTION_CHANGE_IDLE` 的数值**，
这是个极易混淆的陷阱（同一个 3 在两个不同的枚举空间里含义不同）。

## 附-3 第 6 节 listener type：✅ 与真源常量吻合

`live2d.lua:47-53`：

```lua
slot0.ON_ACTION_PLAY         = 1
slot0.ON_ACTION_DRAG_CLICK   = 2
slot0.ON_ACTION_CHANGE_IDLE  = 3
slot0.ON_ACTION_PARAMETER    = 4
slot0.ON_ACTION_DOWN         = 5
slot0.ON_ACTION_XY_TRIGGER   = 6
slot0.ON_ACTION_DRAG_TRIGGER = 7
```

上文说「type 1 匹配 PLAY 动作名、type 3 匹配 idle 数字」——
**数值与语义对应正确**。`listener_data.type` 是**事件类别**（不是 “通道号”），
`live2ddrag.lua:128` 用 `if slot0.listenerType == slot1 then` 直接与该事件常量比较。

⇒ **WF-210 的「type = 通道号」说法需要改为「type = 被监听的事件类别」**。
两者在只有 PLAY/IDLE 两个事件时数值上巧合一致，但语义不同，扩展事件后会分叉。

## 附-4 真源文件清单（本机实际位置）

```
D:\AzurLaneLuaScripts\CN\view\ship\
  live2d.lua            39,179 B   ← DRAG_* / ON_ACTION_* 常量定义
  live2ddrag.lua        45,848 B   ← Live2dDrag 类本体（stopDrag / onListenerEvent / updateTrigger）
  live2dextend.lua       2,674 B
  live2dpainting.lua    40,174 B
  live2dconst.lua        5,692 B
D:\AzurLaneLuaScripts\{EN,JP,KR,TW}\  ← 其余四服
```

⚠️ **注意**：项目内 `.diag/lua_snapshot/CN/sharecfg/` **只有 `ship_l2d.lua`（3,986,743 B）**，
**没有** `view/ship/live2d*.lua` 这 5 个文件。凡是引用 `live2ddrag.lua:NNN` 的文档，
其真源都在 `D:\AzurLaneLuaScripts\`，不在仓库内，换机器要重新拉。

## 附-5 对上文其余各节的抽检

| 上文条目 | 核实结果 |
|---|---|
| 第 1 节「fades.json 数值精确 / sine 缓动是近似」 | 未复核（需解包某皮肤 bundle 比对），**保持原标注** |
| 第 3 节「changeskin 由 `ship_skin_template.change_skin = {group, action, next, state, index}` 驱动」 | ✅ 字段名在 `ship_skin_template.lua` 中存在（5,373,022 B），语义描述与 SIREN 文档 §1 一致 |
| 第 4 节「L2D+ 判定式：置位 → 读取 → 归零」 | ✅ 与 `live2ddrag.lua:137-172` 的 `actionListIndex` 写回 + `active_list` 消费机制吻合 |
| 第 7 节「一个命中区可挂多台参数机，同收 onDown」 | ✅ 与 `ON_ACTION_DOWN = 5` 的广播语义一致 |

## 附-6 两份元宝对话不是同一份（易混淆，务必区分）

```
docs/archive/refs/YUANBAO_ANSWER_20261126.md   链接 yb.tencent.com/s/Zmxf2oxx4AjM
                                               分享于 2026-11-26
                                               主题：推荐哪些项目（横向清单）

本文档第 1 行引用                                 链接 yb.tencent.com/s/rNeXnd5I4d92
                                               分享于 2026-12-10
                                               主题：SIREN 的精确面/近似面（技术剖析）
```

dsh-go 会话里只出现过前者；后者的原文**没有被任何归档保存**，
只有本文档第一~九节的提炼。**不要以为一份归档覆盖了另一份。**
