<!-- PROJECT_STATUS §2.21~§2.17 原文（注意：文件里是倒序排列）| 原第 105-289 行 | 外迁于 2026-12-11 -->
<!-- 外迁原因：PROJECT_STATUS 行数逼近 460 上限，按 WF-39 做第一轮瘦身 -->
<!-- 原文 md5: 3c0904825714afa2506621955edda08a -->

## 2.21 type=13/15 真点击判据 + 两个 D20 同族缺陷（2026-12-11）✅

### 修的两个真缺陷

```
A. type=15 下棋 9 格全部不可达（D20 同族，audit-reachability 的 REJECT 发现）
   TouchDrag14~22 全是 kind='typed'、action=None ⇒ 进不了 ACTION_MAP ⇒ am=null
   ⇒ __l2FireTrigger 的 if(!am) return ⇒ fireTrigger 永不执行
   ⇒ 页面 :14037 的 if(t===15) 永远走不到
   修：① if(!am) 分支构造最小 am 交 fireTrigger
       ② am.type===16 时也转（TouchDrag14 同 draw 有 type15+type16，actionFor 优先给 16）
   实测：fireRet={t15:true,fromT16:true,ok:true} / last={placed:true,moves:1} ⇒ 真落子

B. dt8Down 松手不清理（上一轮引入的新缺陷）
   原缺陷"一次都不执行"→ 修完变"按一次之后永不停止"
   实测松手后再推 30 帧 ⇒ dlN 仍增长 30/30
   修：onUp **所有提前 return 之前** + onCancel 加 dt8Down=null
```

### 新增 d20④（33 → 34）

```
派发真实 pointerup → __l2Dt8Step(30) → dlN 不得再增长
消融实证：修复 p34 f0 / 消融 p33 f1 <d20松手后充能必须> / 恢复 p34 f0
⚠️ 第一版用 __l2Dt8Clear()（自检出口）当松手 = 自证，消融照样绿
```

### d24③ 降级为"可观测状态"（诚实标注）

`qiye_10/TouchDrag4` 的 `ignore_action=1`，真源 `:236` 在非待机组时合法拦下；
实测自检期间 `currentGroup='login'` ⇒ 判定链走不到 `t===13`。
本条现在只验"状态可区分"，**B 情形不构成"判定逻辑正确"的证据**。

### 实测（每模型等 50s，38s 时可能还没加载完 ⇒ 假失败）

```
wuzang_3 / suweiaitongmeng_3 / qiye_10 / guanghui_7 → 全部 p34 f0
```

### 遗留（明确记录）

```
① 23 行 draw 名不在 moc3（localHit 永不命中）—— 审核发现，未处理
② 可达性普查脚本仍是无效判据（同义反复），本轮只修了产品缺陷，没重写脚本
③ d24③ 需"切到待机组"的驱动才能升级为真行为判据
④ type=13 beilaosenlin_2/TouchDrag11 无 num（真源亦无）⇒ 永远不判定
```

## 2.20 真实用户可达性普查（2026-12-11）✅

起因：D20 暴露「数据完美、公式正确，但真实用户按不到」（`kind='action'` 进不了 `DRAG_MAP`）。
用户要求普查所有已实现的交互项。

工具：`scripts/diag/audit_reachability.js`（DoD 6.6 第⑤步的落地）

### 结果：有 draw 但无任何通道的类型 = **0**

15 个 type / 3522 条交互行 / 142 皮肤，全部有路可走：

```
· 11 个 type 有按下通道（DRAG_MAP / relDown / dt8Down / circle）
· type=13/15 仅点击通道，已确认分支实现（index.html:14000 / :14037）
· type=5/12 无 draw ⇒ 被动规则（const_fit 每帧钉 target / 扩展门加 ignore 规则）
```

### 自查补的两项盲区验证

```
① draw 名是否真存在于模型：抽查 3687 个 draw，**0 个不在模型里**
   ⇒ 不存在「名字对不上导致 localHit 命中不到」
② ignore_action=1 占 3423/3522 行，但按真源只在「播非待机动作」时挡起拖
   （live2ddrag.lua:236 `if ignoreAction and l2dIsPlaying then return`）
   页面 L18706/18720/18750 三处都是 `&& _inActionNow`，与真源一致 ⇒ 不是永久挡
```

### 工具局限（已写入文档）

```
· 只判「入口能不能点到」，不判「点到后行为对不对」
· click 列只说明能被 localHit 命中，不代表该 type 有处理（故 13/15 人工确认）
· 静态判据，看不出运行时开关（如 __l2MultiDragOff）
· relDown 收录条件是代码近似
```

详见 `docs/REACHABILITY_AUDIT_20261211.md`

## 2.19 D20 二次修复 + D30 判据重修（2026-12-11）✅

两轮审核各推翻一次前一轮结论，均属「判据/路径」而非「公式」问题。

### D30：判据从"自证"改成"读被测行为"

| 问题 | 修法 |
|---|---|
| d30② 在自检里**重新算一遍**取值链 ⇒ 恒过 | 改读 `__l2IdleLast`（只在走通内部链路并真切组后才写） |
| d30③ 命中分支 `: true` 恒真 | 改为 `after > before`（命中必须真涨） |

**消融实证**：回退三处缺陷 → `p25 f2`（红 d30②③）；恢复 → `p27 f0`。

### D20：两个 high 级缺陷

```
① 触发路径不可达（真源 startDrag 不分 kind；页面 dragDown 只收 kind='drag'）
   唯一 type=8 行 wuzang_3/TouchDrag2 是 kind='action' ⇒ 真实用户按不到
   修：照 relDown 先例单独建 dt8Down 按下通道
② 判据零区分力（删掉整段实现仍 p27 全绿）
   修：把每帧逻辑抽成可重入 _g5cRun，ticker 与测试出口调同一份代码；
       判据改为 注入按下 → __l2Dt8Step(30) → dlN 必须增长
   消融实证：消融态 p26 f1 <d20注入按下后dl>；恢复 p27 f0
③ medium：_cur 从 core 读（真源是持久字段 parameterTargetValue）
   修：优先 __l2DragTarget[_pn]，put 后同步写回
```

**新增规则强化**（`AGENTS.md` 6.5）：**「已知阴性样本」= 把缺陷改回去，判据必须变红**。
换一个没数据的皮肤当阴性无效（只验证阴性分支）。

## 2.18 DoD 6.6 立规 + D20 首个实操（2026-12-11）✅

用户拍板：**动手前先把取值链用静态脚本跑通，再写页面代码**。已立为 DoD 6.6（`AGENTS.md`）+ WF-232（`docs/WORKFLOWS.md`）。

| 新增规则 | 内容 |
|---|---|
| **DoD 6.6** | 消费任何数据前，先写纯静态脚本，逐级打印：① 字段存不存在（`hasOwnProperty`，不用 `=== undefined`）② 回退链每一级 ③ 最终值+类型 ④ 代入消费逻辑的结果 |
| **WF-232** | 判据 / 踩坑（3 个实测案例）/ 涉及文件 三段 |
| 与 6.5 分工 | 6.6 = 动手**前**静态；6.5 = 收尾**后**动态。顺序不能换 |

### D20 type=8 充能（6.6 首个实操）

```
① 取值链（scripts/diag/d20_valuechain_check.js）：
   type=8 全库 1 行（wuzang_3/TouchDrag2）
   at.delta=5 可用；row.range=[0,1]；**row.param 键不存在**（与 D30 同款坑）
   代入公式：60fps 下每帧 +0.00333，约 300 帧（5.00s）到顶
② 页面实现已正确（index.html:17341-17369），本轮只补判据
③ 新增 d20①②③（自检 24→27），读 __l2G5cDbg 的 put 载荷 + 阴性对照
④ 实测：wuzang_3（有 type8）→ p27 f0；aerbien_3（无 type8）→ p27 f0
```

**6.6 在本案例的实际收益**：若没先跑取值链，会不知道「type=8 只有 1 行」（判据可能写成遍历取第一条，空转）、不知道 `row.param` 缺失（会再写一次"回退到 null"的死代码）。

## 2.17 批17 逐项收口：D32 结项 / D30+D19 补判据（2026-12-11）✅ 数据链 PASS / ⏳ 审核中

逐项按「真源 → 实现 → 载荷判据 → 独立审核」推进。自检断言总数 **18 → 24**。

| 项 | 真源 | 结论 | 判据 |
|---|---|---|---|
| **D32 随机选** | `live2ddrag.lua:761-770` | **不适用**：`const.lua:350 L2D_USE_RANDOM_ATTI=false`（编译期常量，五语种一致，全库 40 处无一处赋 true）⇒ 随机体永不执行 | 无需判据（结项） |
| **D32 陀螺仪** | `:771-773` | **早已实现**（`l2d_look.js:71-89`），公式代数恒等（diff ≤ 5.5e-17），6 模型 / 14 条数据齐全 | 结项 |
| **D30 listenerApply** | `:175-201` | 修 3 个真缺陷（见下） | `d30①②③` 含阴性对照 |
| **D19 type3 按住** | `:1045-1065` | 实现本已正确（`_type3HoldTick`），补 3 条判据 | `d19①②③` |

### D30 修的三个真缺陷（audit-d30 判 NEEDS_FIX 后重修）

```
① `_cur3idle` 全仓库只引用 1 次、0 处定义 ⇒ ReferenceError 被 catch 吞
   ⇒ 永远走不到 __l2play(grp)。改读 window.__l2IdleIdx。
② 通道写死 3，而全库唯一 apply 数据 apply[0]=1（ON_ACTION_PLAY）
   ⇒ Number(ap[0])!==3 恒真 ⇒ 恒 continue。改为从数据读 apply[0]。
③ `_selfName` 取不到：该行 `param` 键**不存在**、`at` 只有 {type:7}
   ⇒ 回退得 null ⇒ v=null ⇒ continue。回退链补 r.action
   （state_sets["touch_drag8"]=-1 正是本 drag 参数值）。
```

**静态验证** `scripts/diag/d30_valuechain_check.js`：
`_selfName=touch_drag8 / v=-1 / idle 命中=8（左闭右开）/ 通道=1`，修前 `v=null`。

### 实测（零 CDP，PowerShell 起 Edge + Win32 读标题，一次一实例）

```
guanghui_7（有 apply 数据）→ p24 f0
aerbien_3 （无 apply 数据）→ p24 f0
xiafei_4  （有 type3+time=0.5）→ p24 f0
```

### 本轮修的判据/工具问题

```
· d30③ 原是 `(!!apRow ? true : true)` 恒真 ⇒ 重做为三层（含无数据时的阴性对照）
· selftest_static_audit.js 原来只数 ok() 调用点比 assertTotal ⇒ 27≠21 恒红。
  但自检有互斥分支（4 个调用点只产生 2 条）⇒ 调用点数≠运行时条数。
  重做：按族核定一次运行条数求和 = 23..24，并要求 other 族为 0。实测 24 ✅
· waitReady 死锁（自查）：新 gate 写 `_rN===0` 拦截，而 __l2Rows 未定义时 _rN=-1
  ⇒ 不拦 ⇒ 放行 ⇒ 判据拿不到 rows ⇒ 死锁。修：_rMissing 与空数组同等视为未就绪。
```

