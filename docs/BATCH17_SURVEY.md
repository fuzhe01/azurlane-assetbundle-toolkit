# 批 17 差距盘点（15 项 × 现有实现状态）

> 🔴🔴 **2026-12-10 本文件的「15/15 全部已实现」结论是错的，已作废**
>
> **实际核实结果（真页面 + 数据侧 + 逐字读真源）**：
>
> | 状态 | 项 | 数量 |
> |---|---|---|
> | ✅ 真页面验证通过 | D4 / D18 / D19 / D20 / D21 / D24 / D27 / D30 / D32 / D33 / D35 / L1 | **12** |
> | ⚠️ 只能数据+代码审查 | D26（下棋，无触发出口）| 1 |
> | 📋 无需实现 | D25 ≡ D31（type14，全库 0 行数据）| 1 |
>
> **原 15 项 → 实际 14 项**（D25 与 D31 是同一个东西）
>
> **本文件第 9 行「15 项全部已有实现」错在**：
> ```
> ① 用表面 grep 判断「实现了没有」（看到 type13 有 parameterMoveTrigger、
>    有 10% 容差判定，就以为 type14 也做了）
> ② 没有区分「代码里有相似逻辑」与「这一项真的实现了」
> ③ 没有做真页面验证，因此不知道 D19 的 __l2Type3HoldTest 一直在报
>    ReferenceError（块级作用域问题），D24 只实现了瞬时判定
> ```
>
> **正确的核实路径**（详见 `docs/BATCH17_EXIT_SURVEY.md`）：
> 1. 先 `grep window\.__l2\w*\s*=` 拿到全部 501 个真出口名
> 2. 逐个 `typeof` 验证存在性
> 3. 对每个做**载荷级**断言（不是"函数存在"）
> 4. 必须有**有区分力**的阴性对照
>
> **5 处真源/描述不符已在核实中发现**：
> ```
> ① D31「11步顺序」→ 实为「每 10 帧节流计数器」
> ② D31 与 D25 重复（都是 type14）
> ③ moveCheckStep 属 type13 不属 type14
> ④ 「15/15 已实现」→ 实为 12 验证 + 1 无法验证 + 1 无需实现
> ⑤ D24 只实现瞬时判定，未实现差分累积推进（影响 7 行数据）
> ```
>
> 后面的原始盘点内容保留，仅作为「当时看到了什么」的记录，**不要当结论用**。


> 生成时间：2026-12-10
> 复现：`py -3 scripts/diag/survey_batch17.py`
> 复现条件：`{model: n/a, draw: n/a, idleGroup: n/a, paramState: n/a}`（静态盘点）

## 一句话结论（第二版，已更正）

~~**15 项全部已有实现，而且实现质量普遍很高（注释带真源行号 + 记录了真实修复）。**~~
**❌ 此结论已作废（2026-12-10）**：实际是 12 项真页面验证 + 1 项无法验证 + 1 项无需实现，且发现 D19 长期报 ReferenceError、D24 只实现瞬时判定。见文件顶部横幅与 `BATCH17_EXIT_SURVEY.md`。

**批 17 的真实工作不是「实现」，而是「给已有实现补判据和阴性对照」。**

> ⚠️ **本文档第一版把 D26/D27/D31/D32 判为「未实现」，全部是误判。**
> 误判原因见文末「盘点方法失误」。

## 逐项盘点（第二版，全部核实过）

| 项 | 名称 | 实现位置 | 真源 | 状态 |
|---|---|---|---|---|
| **D4** | 吸附 | `l2d_game_constants.js` `VALUE_EPS` | S8 | ✅ 常量已有，接入待验 |
| **D18** | 点击 30px | `l2d_game_constants.js` `CLICK_RADIUS=30` | live2ddrag.lua checkClickAction | ✅ 常量已有，接入待验 |
| **D19** | type3 按住 | `l2d_typejudge.js` `_type3RowsOf`/`_t3Hold` | lua:1029-1037 | ✅ 已实现 |
| **D20** | type8 充能 | `index.html:15763` | lua:1113-1118 | ✅ 已实现 |
| **D21** | const_fit | `index.html:16977-16983` | lua:1097-1104 | ✅ 已实现 |
| **D24** | type13 | `index.html:13692-13718` | lua:1179-1206 | ✅ 已实现（含 3 处修复记录）|
| **D25** | type14 | `index.html:17702-17710` | lua:1224+ | ✅ 已实现 |
| **D26** | 下棋 | `index.html:13719-13860` | live2d.lua:359-398 + live2dextend | ✅ **已完整实现** |
| **D30** | listener 链 | `index.html:5073+` | lua listenerData | ✅ 已实现 |
| **D31** | 11 步 | `index.html:13664+`（type13 的 moveCheckStep）| lua:1193-1221 | ✅ 已实现 |
| **D27** | 边沿检测 | `index.html:5491-5509` | lua:215-233 getChangeCheckName | ✅ **已完整实现** |
| **D32** | 顺序轮转（非随机）| `index.html:3144-3146` | lua:461-466 | ✅ **已实现** |
| **D33** | stopDrag | `index.html:7541-7560` | lua:256 | ✅ 已实现 |
| **D35** | idle 门控 | `index.html:4077/4929/4936` | stateApply 的 idleSet | ✅ 已实现 |
| **L1** | 构图 | `l2d_game_constants.js` `computeFraming` | S1-S4 | ✅ 已实现（55 项自测）|

## 目标措辞与真源的三处不符（重要）

| 目标写法 | 真源实际 | 影响 |
|---|---|---|
| **D32 随机选** | `actionListIndex` **顺序轮转**（lua:461-466）| 照"随机"实现会写错 |
| **D31 11 步顺序** | `moveCheckStep = 10` **计数器**（lua:1193-1221），每 10 帧检查一次参数是否被外部改动 | 照"11 步状态机"实现会完全写错 |
| **D27 边沿检测** | `getChangeCheckName` 返回**匹配名**（动作名/区名/idle 号），通道 4-7 恒 nil | 不是「状态边沿」，是「用什么键匹配 listener change」 |

⇒ **这三条必须在动手前先与用户确认，否则实现的必然是错的。**

---

## 🔴 盘点方法的失误（必须记录）

**第一版盘点用正则搜词判「是否实现」，四处误判**：

```
① D26 下棋
   搜 xiaqi|XIAQI|下棋 → 命中 l2d_hud_panel.js:23 的
   「MinigameGroup — ❌ 未实现（下棋/从动轮 type13）」
   ⇒ 我把「面板缺一组显示」当成「逻辑未实现」
   实际：index.html:13719-13860 有完整实现（含 3 处真实修复记录）

② D27 边沿检测
   搜 edge|边沿|prevState → 命中 l2d_split.js 的几何边沿 edgeXs/edgeXAt
   ⇒ 我以为"名字撞车，未实现"
   实际：index.html:5491-5509 逐行对译 lua:215-233

③ D31 11 步
   搜 stepSeq → 命中 l2d_uictrl.js 的 UI 序列播放 stepSeqAll
   ⇒ 我以为"名字撞车"
   实际：index.html:13664+ 是 type13 的 moveCheckStep 实现

④ D32 随机选
   搜 random|Math.random|随机 → 命中特效涟漪的随机偏移
   ⇒ 我以为"actions_list 随机未实现"
   实际：lua 里就是顺序轮转，项目 3144-3146 已实现
```

**根因**：
```
正则只能在**文本层**匹配，而"是否实现"是**语义层**的判断。
同一个词在不同上下文里指完全不同的东西：
  xiaqi  → 可能是"面板分组名"也可能是"下棋逻辑"
  edge   → 可能是"几何边界"也可能是"状态边沿"
```

**正确做法**：
```
搜到候选后，必须**读那段代码**，看它是不是真的在做那件事。
本次 4 处误判，每一处只要读 20 行就能避免。
```

---

## 批 17 真正的待办

```
✅ 已有：15 项的实现
❌ 缺失：每一项的**判据**和**阴性对照**

⇒ 按目标「每条带真源行号+判据+阴性对照」，
   真源行号已有（注释里），缺的是后两项。

⇒ 下一步应做「验证套件」而不是「重写实现」：
   · D4/D18/D20/D24/D25/D31：验证常量/公式真的被用了
   · D19/D21/D26/D27/D30/D32/D33/D35：验证行为与真源一致
   · L1：已有 55 项自测（computeFraming）
```

---

## 需要用户确认的三件事

```
① D32「随机选」—— 真源是顺序轮转。目标里的"随机"是笔误还是另有真源？
② D31「11 步顺序」—— 真源是 moveCheckStep=10 的计数器，
   不是 11 步状态机。目标措辞需要澄清。
③ D27「边沿检测」—— 真源 getChangeCheckName 是"匹配名选择"，
   不是状态边沿。理解需要对齐。
```

### ✅ 更正：D26 下棋 **已完整实现**

**我第一版盘点判「完全未实现」，依据只有一处**：
`l2d_hud_panel.js:23` 的注释「MinigameGroup — ❌ 未实现（下棋/从动轮 type13）」。

**但那句说的是「面板里没有 MinigameGroup 这个显示分组」，不是「下棋逻辑没实现」。**

实际读代码：`index.html:13719-13860` 有完整的下棋实现，注释带全真源：

```
真源：live2d.lua:359-398 EVENT_GAME_XIAQI + live2dextend.lua XiaQi 系列
数据：suweiaitongmeng_3 有 9 个 type15 格（TouchDrag14~22 / a1..c3）
      和 2 个 type16 结果动作（touch_idle6=win1 / touch_idle9=win0）
流程：1s 限频 → 玩家回合(p<=a)且空格 → 落 +1 → 查终局
      → AI 应手(空格随机 -1，0.2s 显形) → 再查终局
      终局 = 井字棋 8 连线或满盘；终局后 0.5s 写 result 动作
开关：__l2Xiaqi=false 关闭；棋盘状态在 __l2XiaqiBoard
```

实现里还记录了三个真实修复：
```
① actionFor 只返回一条（优先给了 type16）⇒ type15 分支进不来
   ⇒ 从权威行表补查强制进入（L13733-13737）
② 不能直写 core（帧末 loadParameters 会恢复成 0）
   ⇒ 走 __l2DragTarget 持久目标表（L13771-13777）
③ type15 格与 type16 结果共用同一 draw（TouchDrag14）
```

⇒ **D26 已实现，且实现质量高。我判"未实现"是因为把「面板缺一组」当成了「逻辑缺失」。**

### ✅ 更正：D27 边沿检测 **已完整实现**（我第一版盘点判错了）

**我的盘点方法有问题**：用正则搜 `edge|边沿|prevState`，
匹配到的是 `l2d_split.js` 的**几何边沿**（`edgeXs`/`edgeXAt`），
于是误判为「名字撞车，实际未实现」。

**实际读代码后**：D27 的真源是 `live2ddrag.lua:215-233 getChangeCheckName`，
项目在 `index.html:5491-5509` **逐行对译**，而且注释里把 lua 原文贴出来了：

```lua
getChangeCheckName(ch, ev):
    if ch == ON_ACTION_PLAY(1)            then return ev.action          -- 动作名
    elseif ch == ON_ACTION_DRAG_CLICK(2)  then return ev.draw_able_name  -- 区名
    elseif ch == ON_ACTION_CHANGE_IDLE(3) then return ev.idle            -- idle 号
    end
    return nil                                                            -- 4/5/6/7 恒 nil
```

对应实现（L5505-5509）：
```js
const ch = Number(evName);
if(ch===1)      matchName = ctx.actionName;      // 动作名
else if(ch===2) matchName = ctx.draw;            // 区名
else if(ch===3) matchName = ctx.idle;            // idle 号
else return false;                               // 通道 4/5/6/7 ⇒ 不做任何事
```

**这条实现质量很高**：注释里还记着一个真实修复
（「原来的实现把四个候选一起试 ⇒ 会误命中」，L5501）。

⇒ **教训：正则搜词不能判定「是否实现」，必须读代码。**
这是本次盘点的最大方法论失误。

### ✅ 更正：D32「随机选」**真源里根本不是随机，且项目已实现**

**首先：真源是顺序轮转，不是随机**

```lua
live2ddrag.lua:461-466
  if slot0.actionListIndex == #slot0.actionTrigger.action_list then
    slot0.actionListIndex = 1                    -- 到底了回 1
  else
    slot0.actionListIndex = slot0.actionListIndex + 1   -- 否则 +1
  end
```

⇒ **这是「顺序轮转」，没有任何 random**

**其次：项目已实现**

`index.html:3144-3146` 逐行对译，且 L3196 的注释写明：
```
live2ddrag.lua:461-466  actionListIndex 的推进发生在 action_list 被**消费**之后
```

**我第一版盘点的两个错**：
```
① 用 /random|Math\.random|随机/ 搜 ⇒ 命中的全是特效涟漪的随机偏移
   （l2d_fx.js L54 的 dx/dy），与 action_list 毫无关系
② 直接采信目标里的措辞「D32 随机选」，没先核真源
   ⇒ 真源是顺序轮转，目标里的"随机"是**误解**
```

⇒ **这条要写进交付结论：D32 的正确实现是顺序轮转，不是随机。**
⇒ **如果照目标里的字面去"实现随机选"，反而会写错。**

### ✅ 更正：D31「11 步顺序」—— 真源里没有"11 步"，是**每 10 帧检查**

**真源（live2ddrag.lua:1193-1221）**：
```lua
if not slot0.moveCheckStep then slot0.moveCheckStep = 10 end   -- 初值 10
...
slot0.moveCheckStep = slot0.moveCheckStep - 1                  -- 每帧递减
if slot0.moveCheckStep <= 0 then                               -- 归零时
  slot0.moveCheckStep = 10                                     -- 重置
  slot0.lastParameterMove = slot0.parameterMove
  slot0:onEventCallback(EVENT_GET_PARAMETER, ...)              -- 重新采样参数
  if lastParameterMove and parameterMove and 差异 > 阈值 then
    slot0:setTargetValue(fix(parameterTargetValue + delta * ...))  -- 按外部改变量修正目标
  end
end
```

**语义**：type=13（`DRAG_WITH_PARAMETER_MOVE`）下，
**每 10 帧检查一次**参数是否被外部（动作/物理）改动，若变了则把目标值跟着修正。
这是「参数从动轮」的核心实现，**不是"11 步顺序"**。

**目标措辞与真源的差异**：
```
目标：D31 11 步顺序
真源：moveCheckStep 计数器（阈值 10），每 10 帧一次的周期性检查
⇒ "11 步"很可能是把「10 帧阈值 + 1」或"11 个步骤"**误记**
⇒ 照字面实现"11 步状态机"会完全写错
```

**项目是否实现**：查 `moveCheckStep` / type13 —— 见下方"待验"。

## 三条必须回答的问题（下一步）

```
① D27「边沿检测」、D32「随机选」、D31「11 步顺序」
   这三个名字在项目里已被别的东西占用
   ⇒ 必须先确认用户/真源里它们到底指什么，否则实现了也是错的

② D26 下棋是唯一明确的"完全未实现"
   ⇒ 但它需要读 lua L536/L660/L1248 三处
   ⇒ 且游戏里下棋是有独立 UI 的小游戏，工作量可能很大

③ 那 5 项"常量已有但未验证"的
   ⇒ 优先做验证（低成本、高价值），而不是重写
```

## 与目标里「每条带真源行号+判据+阴性对照」的差距

```
当前：真源行号 ✅（多数注释里有）
      判据     ❌（没有测试）
      阴性对照 ❌（完全没有）

⇒ 批 17 的真正工作不是"实现"，而是"给已有实现补判据和阴性对照"
⇒ 这也符合用户的核心要求「以游戏行为一致为唯一验收标准」
```