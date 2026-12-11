# 剩余 11 行不可达的定性与修复（`type=2 + at.target` 点击写目标）

日期：2026-12-11
状态：✅ 已修（执行器与路由均已验证）；1 项仪器限制记录为 OPEN

## 0. 为什么有这一轮

`scripts/diag/audit_reachability.js`（v2，逐行判据）在 2026-12-11 跑出 35 行不可达，
其中 24 行已定性为「数据多余项」（draw 名在 moc3 里根本不存在，游戏里也点不到），
剩 11 行未归类：

| # | 皮肤 | draw | audit why | 真源结论 | 页面状态 |
|---|---|---|---|---|---|
| 1 | `beilaosenlin_2` | `TouchDrag9` | draw-ok-but-no-entry | **真可达**（点击写 target） | 修前无入口 → **已修** |
| 2 | `pizibao_2` | `TouchDrag10` | draw-ok-but-no-entry | **真可达** | 修前无入口 → **已修** |
| 3 | `pizibao_2` | `TouchDrag11` | draw-ok-but-no-entry | **真可达** | 同上 |
| 4 | `pizibao_2` | `TouchDrag13` | draw-ok-but-no-entry | **真可达** | 同上 |
| 5 | `pizibao_2` | `TouchDrag14` | draw-ok-but-no-entry | **真可达** | 同上 |
| 6 | `guandao_2` | `TouchDrag1` | draw-ok-but-no-entry | **真源惰性**（type=nil，无 offset） | 无入口 = 与真源一致 |
| 7 | `xiafei_4` | `TouchDrag9` | draw-ok-but-no-entry | **真源惰性**（同上） | 同上 |
| 8 | `beilaosenlin_2` | `TouchDrag11` | draw-ok-but-no-entry | `type=13` 从动行（跟随 `TTA`） | 同 draw 的 `kind=drag` 行已进 DRAG_MAP |
| 9 | `yuekechengii_3` | `TouchDrag6` | draw-ok-but-no-entry | `type=7` listener | `state_sets` 已由 `_truthStateFor` 聚合 |
| 10 | `yuekechengii_3` | `TouchDrag7` | draw-ok-but-no-entry | 同上 | 同上 |
| 11 | `ougen_8` | （空 draw） | no-draw-and-not-passive | `type=7` listener，**只有 `listener_data`、无 `state_sets`** | 页面 `_zoneStateFor` 直读 `listener_data.change` |

⇒ 只有 **5 行是真缺陷**（1-5），其余 6 行是**普查判据口径**问题（不是页面问题）。

## 1. 真源依据（逐字，`D:\AzurLaneLuaScripts\CN\view\ship\live2ddrag.lua`）

```lua
:1022 elseif slot1 == Live2DPainting.DRAG_CLICK_ACTION then      -- type=2
:1023     if slot0:checkClickAction() then
:1024         slot0:onEventCallback(Live2DPainting.EVENT_ACTION_APPLY, nil, function (slot0) ...)

:1401 checkClickAction = function(slot0)
:1403     if slot0.actionTrigger.down then          -- ① down=1：按下即触发
:1406         elseif not slot0.l2dIsPlaying then return true end
:1412     elseif slot0.firstStop then               -- ② 非 down：松手才判
:1413         slot1 = math.abs(up.x - down.x) < 30 and math.abs(up.y - down.y) < 30
:1414         slot2 = upTime - downTime < 0.5
:1416         if not slot0.actionTrigger.down and slot1 and slot2 then ... end

:470  elseif not slot0.actionTrigger.action then     -- 没有 action 的行
:474      slot7  = slot0.actionTrigger.target or nil
:499      if slot7 then
:500          slot0:setTargetValue(slot7)            -- ★ 写目标
:483      slot0:setTriggerActionFlag(false)          -- ★ 当场解互斥锁
```

**关键结论**：`down` 只决定**何时**触发（按下 / 松开），**不决定写不写**。
所以 `at={target:1,type:2}` 且没有 `down` 的行，真源行为是「松开时位移<30px 且<0.5s ⇒ 把参数写到 target」。

那 5 行的完整字段（`scripts/diag/dump_11_unreachable.js` 导出）：

```json
{"draw":"TouchDrag10","kind":"action","param":"touch_drag10","type":2,"at":{"target":1,"type":2},
 "range":[0,1],"mode":1,"smooth":100,"revert":-1,"revert_smooth":100,"ignore_action":1,
 "limit_time":1,"start_value":0,"revert_idle_index":"1","drag_direct":0,"range_abs":1}
```

- 无 `offset_x/offset_y` ⇒ 拖不动（真源 `:689` 早退）
- 无 `action` / `action_list` ⇒ 进 `:470` 分支
- 有 `at.target=1` ⇒ `setTargetValue(1)`
- `revert=-1` ⇒ **不回弹**（`setParameterRevert :283` 只在 `revert>0` 设 `parameterToStart`；
  `checkReset :928` 没有它则永不回弹）
- `revert_idle_index:"1"` ⇒ 待机号变化时回 `start_value`（页面已有该机制，89 条）

## 2. 修法（三处，最小改动）

### 2.1 `_applyDownTarget` 接受「无 down 的点击行」

```js
// gallery_src/index.html（约 :12672）
const _applyDownTarget=(row,fromClick)=>{
  ...
  if(!at0.down && !fromClick) return false;      // 原：if(!at0.down) return false;
```

### 2.2 回弹只在 `revert>0` 时登记（对齐真源 `:283` / `:928`）

```js
const rev=(typeof row.revert==='number'&&row.revert>0)?row.revert
         :((typeof at0.revert==='number'&&at0.revert>0)?at0.revert:0);   // 原缺省 150
const key=String(row.draw||'').toLowerCase();
if(rev>0){ DOWN_TARGET[key]={...}; }
```

**零影响证明**：`down + at.target` 且无 action 的行里 `revert<=0` 的**0 行**
（`scripts/diag/verify_11_rows_valuechain.js` C 段）。

### 2.3 onUp 点击分支新增「点击写目标」通道

位置：`index.html` onUp 的 `if(name && isClick){ ... if(!_st0){ ... } }` 内（约 :19910+）。

```js
const _rowsT=((KEY2ROWS_CACHE&&KEY2ROWS_CACHE[sk.key])||[]).filter(r=>r
  && String(r.draw||'').toLowerCase()===_nmT
  && r.at && typeof r.at.target==='number'
  && !r.at.down && !r.at.circle
  && !r.action && !r.action_list);
if(_rowsT.length && !_coolBlocked(name)){
  const _rT=_rowsT[0], _atT=_rT.at||{};
  if(_applyDownTarget(_rT, true)){
    const _limT=... limit_time ...;
    try{ _coolMark(name, _limT); _coolRelease(name); }catch(e){}
    return;
  }
}
```

- 触发点是现成的 `isClick`：`|Δx|<L2DGameConst.CLICK_RADIUS` 且 `|Δy|<…` 且 `heldMs<CLICK_TIME*1000`
  （真源 30px / 0.5s）
- 冷却 = `limit_time` 秒（真源 `:1327 nextTriggerTime = limitTime`）
- 互斥锁**当场释放**（真源 `:483`）——这行没有动作可播，等不到「动作播完」

## 3. 本轮抓到的一个真接线 bug（DoD 6.5 直接命中）

```js
// 修前
window.__l2ApplyDownTarget=(row)=>_applyDownTarget(row);          // ← 第二个参数被丢掉
// 修后
window.__l2ApplyDownTarget=(row,fromClick)=>_applyDownTarget(row,fromClick);
```

症状：自检调用 `__l2ApplyDownTarget(row,true)` 返回 `false`、core 参数 `0→0`。
真因：导出只转发一个参数 ⇒ `fromClick` 是 `undefined` ⇒ 又落回 `!at0.down` 早退。
⇒ **「定义存在 ≠ 调用可达」的教科书形态**：不真调一次根本发现不了。

## 4. 验证（DoD 6.5 / 6.6）

### 4.1 静态取值链（6.6，落笔前先跑通）

`scripts/diag/verify_11_rows_valuechain.js`（入库，长期回归判据）
```
A 段：11 行逐行打印 {kind,type,at.action,at.down,at.circle,at.target,param,revert,offset_x}
      并按真源给出 verdict（real-gap / already-implemented / true-source-inert）
B 段：库级「at.target 数字 + 无 action」= 10 行，分布 down 4 / circle 413 / neither 10
C 段：down+target 行里 revert<=0 = 0 行
```
`scripts/diag/probe_11_relation_and_shape.js`
```
offset 非零 = 401 行；带 relation.map = 1；不带 = 400
```

### 4.2 页面载荷判据（6.5，真调用 + 读载荷）

新增自检族 `d36`（2 条，`assertTotal` 33→35）：

| 断言 | 判据 | 实测 |
|---|---|---|
| `d36①` | 记录性：`__L2_SCREENOF` / `__l2LocalHitAll` 取样，标记 `D36-GEO-NA` / `D36-GEO-POK` | 见 §6 |
| `d36②` | **core 参数前后差**是否等于 `at.target`（读载荷，不读计数器） | `b0 → A1`（0→1），`rtT` |

### 4.3 阴性对照（把缺陷改回去，判据必须变红）

```
回退：if(!at0.down && !fromClick) → if(!at0.down)
跑 pizibao_2 ⇒ p34 f1  d36=…/A0/rtfalse   ← d36② 红 ✅
恢复：                                          ⇒ p35 f0  d36=…/A1/rtT      ← 绿 ✅
```

### 4.4 回归

| 模型 | 结果 |
|---|---|
| `wuzang_3` | `p35 f0` |
| `qiye_10` | `p35 f0` |
| `suweiaitongmeng_3` | `p35 f0` |
| `guanghui_7` | `p35 f0`（本轮无 d30 回退） |
| `pizibao_2` | `p35 f0` + `d36=…/A1/rtT` |

四模型历史上都是 `p33 f0`；本次 `assertTotal=35` ⇒ 期望 `p35 f0`，全部吻合。

### 4.5 普查口径

`node scripts/diag/audit_reachability.js`：35 → **24**，且**全部是 `draw-not-in-moc3-at-all`**
（已定性为数据多余项）。
`node scripts/diag/audit_reachability.js --negate-d20`：仍能抓出 type=8 ⇒ **判据仍有区分力**。

新增的判定分支（都带真源行号注释）：
- `passive:typeless-inert`（:1333 + :689 + :663）
- `passive:type13-follower`（:1179-1206）
- `passive:listener`（:1109-1112 + `state_sets`/`listener_data`）
- `passive:listener-data`（无 `state_sets` 的 type=7）
- `click-write-target(onUp)`（:470-509 + :1022-1027 + :1401-1440）

## 5. 一个必须记录的真源解读修正（反编译产物）

`updateDrag` 里 `:707 setTargetValue(...)` 位于 `if slot1 then` 之内，而 `:693 slot1 = nil`
之后**从未赋值** ⇒ 静态看是死代码。若照字面理解，则「所有拖动行都不写自己的参数」，
与游戏目视（TTA/TTB 能拖）矛盾。

判定为**反编译丢寄存器**，依据：
```
offset 非零行 401；其中带 relation.map 的只有 1 行
```
即拖动写参数**不可能**走 `updateRelationValue` 的 relation 通道（覆盖率 0.25%），
而 `:711 _parameterUpdateFlag = true` 是无条件的 —— 说明这段本该写参数。
⇒ 页面 DRAG_MAP「拖动直接写参数」与真行为一致，**不动**。
（若后续有真机逐帧时序证据推翻这一点，再单独开条目。）

## 6. 未闭环（OPEN）

`d36①` 的 `D36-GEO-*` 取样不稳定，与本次改动**无相关性**：

| 跑次 | `allN` | `seenN` | 目标区是否在候选 |
|---|---|---|---|
| pizibao_2（第 1 次） | 0 | 0 | 否（几何全空） |
| pizibao_2（第 2 次） | 19 | 4 | 否（标准区可命中，目标区不在） |
| beilaosenlin_2 | 129 | 2 | 否 |

**阴性对照中 `d36①` 不变红/不变绿**（只有 `d36②` 翻转）⇒ 它对本改动**零区分力**。
因此降级为**记录性断言**（测量值全部进 `R.info.d36` 与标题 `d36=` 串，不静默）。

**待查**：`localHit` 在自检时刻只覆盖 2-4 个区名（模型有几十个 HitAreas）。
需要一张「`seen` 全量名单 + 各区的 `inView`」才能判断是
（a）几何未收敛、（b）区在画布外、还是（c）页面候选池本身偏窄。
这一项不阻塞本改动（`d36②` 已用产品导出入口证明写参链路正确）。

## 7. 涉及文件

- `gallery_src/index.html`（`_applyDownTarget`、`__l2ApplyDownTarget`、onUp 点击分支）
- `gallery_src/l2d_selftest.js`（d36 族、`assertTotal`=35、标题诊断串）
- `scripts/diag/audit_reachability.js`（5 条新判定分支）
- `scripts/diag/dump_11_unreachable.js`（入库）
- `scripts/diag/verify_11_rows_valuechain.js`（入库，6.6 长期判据）
- `scripts/diag/probe_11_relation_and_shape.js`（入库）