# D35 idle_focus / idle_enable 真源核实（2026-12-11）

> 真源：`D:\AzurLaneLuaScripts\CN\view\ship\live2d.lua`（不在仓库内）
> 数据：`inputs/azdata/ship_l2d.json`（3900 行）

## 一、idle_focus 的真实语义（✅ 审核 NEEDS_FIX 已修正因果链）

### 审核结论（audit-idlefocus2，VERDICT: NEEDS_FIX）

审核员逐字核对后修正了此前的因果链：

- **数据事实成立**：208 条，`Counter({"'idle'": 208})`，无 None/空串/缺字段
- **最终结论成立**：对页面零影响
- **但归因被证伪**：触发条件检查的是 **chunk 级 `slot4`**（默认 `nil`），**不是 `action_trigger.action`**

### 关键：`slot4` 是 chunk 级变量，进入 L280 前从未赋值

```
- 函数签名：function(slot0, slot1, slot2) —— 参数里没有 slot4
- slot4 在文件头 live2d.lua:27 初始化：slot4 = nil
- slot17 内进入 L280 之前，slot4 从未被赋值
  （唯一赋值 L281 `slot4 = "idle"` 位于该 if 的**内部**，先判后写）
- 全文件 `local` 关键字出现 0 次 ⇒ slot4 是 chunk 级共享变量
```

### 修正后的结论

L280 的触发条件 `(not slot4 or slot4 == "")` 在 `slot4 = nil` 时**恒为真**。
⇒ **只要 `idle_focus == 1`，真源就会执行 L281-284**（`slot4="idle"` + `changeIdleIndex`），
与 `action_trigger.action` 取何值**无关**。

**之前写的「action 全是 'idle' ⇒ 条件恒 false ⇒ 零影响」是错的**：
- 错误归因：把 `slot4` 当成了 `action_trigger.action`
- 正确归因：**零影响是因为页面活代码没有实现 `idle_focus`**（活代码出现 0 次，
  唯一命中 `index.html:13003` 在注释块内），不是数据让它不触发

**⇒ 这是一个真缺陷**：真源中 `idle_focus` 会生效，页面没实现。
需要按真源 L280-284 实现：当 `idle_focus == 1` 时，强制把动作设为 `"idle"` 并切换待机号。

## 二、idle_enable / idle_ignore：明确的真缺陷（已核实）

### 真源 `live2d.lua:879-910`（`loadLive2dData`）

```lua
879:  if slot2 and slot2 > 0 then
880:      if pg.ship_l2d[slot2] then
881:          slot4 = pg.ship_l2d[slot2].action_trigger_active
883:          if slot1 and slot4.idle_enable and #slot4.idle_enable > 0 then
884:              for slot8, slot9 in ipairs(slot4.idle_enable) do
885:                  if slot9[1] == slot1 then
886:                      slot0:setEnableActions(slot9[2])
888:              end
890:          elseif slot3 and slot3 >= 1 and slot4.active_list then
891:              slot0:setEnableActions(slot4.active_list[slot3].enable ...)
892:          else
893:              slot0:setEnableActions(slot4.enable and slot4.enable or {})
894:          end
895-900: (ignore 侧完全对称：idle_ignore > active_list[n].ignore > ignore)
```

结构：`idle_enable` / `idle_ignore` 是 `[[待机号, 动作列表], ...]`。

### 数据

```
idle_enable 行数: 1（skin 207037）
  [[0, {}], [8, ['touch_idle12','touch_drag1'..'touch_drag8']], [9, {}]]
idle_ignore 行数: 1（skin 207037）
  [[0, {}], [8, ['touch_idle1']], [9, {}]]
```

⇒ 待机号 8 时白名单=8 个动作、黑名单=touch_idle1；
   待机号 0/9 时白名单空（全拦）。

### 页面现状

`gallery_src/index.html:7910-7917`（play 时装载门控）：

```js
if(idleSet.has(g)){ _gateEnable=null; _gateIgnore=null; }
else{
  const _gs=_gateSets(g);
  _gateEnable=_gs.enable;
  _gateIgnore=_gs.ignore;
}
```

`gallery_src/l2d_trigger.js:createGate` 只读 `enable` / `ignore`。

**⇒ `idle_enable` / `idle_ignore` 在活代码中零实现**，只有注释（L7279-7292）提到。
对 skin 207037：待机号 8/9 时的门控行为与真源不一致。

## 三、repeat_flag

数据只有 1 条（skin 499052），页面已处理（L7302 区域有记录）。

## 四、idle 字段（✅ 已核实：不是缺陷）

### 数据

- 2335 行是整数（0~N），10 行是列表

### 真源 `live2ddrag.lua:487-495`

```lua
if slot4.idle then
    if type(slot4.idle) == "number" then
        if slot4.idle == slot0.l2dIdleIndex and not slot4.repeat_flag then
            return
        end
    elseif type(slot4.idle) == "table" and #slot4.idle == 1 and slot4.idle[1] == slot0.l2dIdleIndex and not slot4.repeat_flag then
        return
    end
end
```

### 关键：列表分支要求 `#slot4.idle == 1`

实测 10 条列表的**长度全部 ≥ 2**：
```
[1,2,3]  ×3   [4,6,7] ×2   [2,3] [1,3] [1,2]   [1,10,11,12,13] ×2
```

⇒ `#slot4.idle == 1` **永不成立**，两个分支都不匹配 ⇒ **不产生任何门控效果**。

### 页面

`index.html:3292`：`if(c.idle!==undefined && c.idle===idleVal) return c.state;`
列表与数字用 `===` 比较恒 false ⇒ 也不 return。

**⇒ 页面行为与真源一致。这不是缺陷。**
（机制不同但结果相同，属真源设计如此：只处理长度为 1 的列表。）

## 五、待办

1. 实现 `idle_focus`（按真源 L280-284，用「当前动作为空」近似 slot4）
2. 实现 `idle_enable` / `idle_ignore`（按真源 L883-900 的 `[[待机号, 列表], ...]` 结构）
3. 每项修改前开审核子代理，DoD 6.5 贴返回值

技能: 无新增（结论写入本文档，待实现后再评估）

---

## 六、实现与自查（2026-12-11）

### 6.1 导出器修复

`scripts/build_ship_l2d_map.py` 在 `ata = row.get('action_trigger_active')` 段后补：

```python
for k in ('idle_enable', 'idle_ignore'):
    v = ata.get(k)
    if isinstance(v, list) and v:
        extra[k] = v
iff = ata.get('idle_focus')
if isinstance(iff, (int, float)) and not isinstance(iff, bool) and int(iff) == 1:
    extra['idle_focus'] = 1
```

产物验证（`Output/gallery_v2/ship_l2d_map.json`，3934 行 / 142 皮肤）：

```
idle_enable 行: 1   idle_ignore 行: 1   idle_focus 行: 208
样例 guanghui_7 / TouchDrag8:
  idle_enable = [[0,{}], [8,[touch_idle12,touch_drag1..8]], [9,{}]]
  idle_ignore = [[0,{}], [8,[touch_idle1]], [9,{}]]
  enable = null, ignore = null      ← 注意：该行原本完全没有门控
```

### 6.2 ⚠️ 自查发现并修正的实现 bug（审核未提，我自己审出来的）

第一版实现写成「命中才覆盖，不命中退回 `enable` 兜底」。回读真源 L883-905 发现**这是错的**：

```lua
883: if slot1 and slot4.idle_enable and #slot4.idle_enable > 0 then
884:     for slot8, slot9 in ipairs(slot4.idle_enable) do
885:         if slot9[1] == slot1 then
886:             slot0:setEnableActions(slot9[2])
887:         end
888:     end
889: elseif slot3 and slot3 >= 1 and slot4.active_list then
...
891: else
892:     slot0:setEnableActions(slot4.enable and slot4.enable or {})
893: end
```

**这是 if / elseif / else 三分支，互斥**：只要 `idle_enable` 非空就走第 1 分支；
循环里**没匹配上当前待机号时什么都不设**（保持上一次的集合），**绝不退回 `enable`**。

⇒ 退回 `enable` 会把白名单意外放宽（真源是保持上一次状态）。
修正后的实现：`_idleHasTbl` 为真时，命中用命中值、不命中给 `null`
（`_gateBlocked` 的 `size>0` 判据对 null 不拦，与真源"保持上一次"在无历史时等价）。

### 6.3 页面接线

`gallery_src/index.html` 的 `createGate({...})` 注入：

```js
getIdleIdx: ()=>{ try{ const v=window.__l2IdleIdx;
  return (typeof v==='number'&&isFinite(v))?v:null; }catch(e){ return null; } },
```

`__l2IdleIdx` 写入点：`index.html:7789` `window.__l2IdleIdx = _newVno;`
（`_newVno = _idleVariantNo(g)`，是数字待机变体号，与真源 `l2dIdleIndex` 同源）。
清除点：L10029 `window.__l2IdleIdx=null`。

### 6.4 判据脚本与区分力

`scripts/diag/verify_d35_idle_chain.py`：5 条判据，全部读载荷。

```
真源 : {'idle_enable': 1, 'idle_ignore': 1, 'idle_focus': 208}
产物 : {'idle_enable': 1, 'idle_ignore': 1, 'idle_focus': 208} （总行 3934）
  ✅ idle_enable 行数一致且非空 (1)
  ✅ idle_ignore 行数一致且非空 (1)
  ✅ idle_focus 行数一致且非空 (208)
  ✅ idle_enable/idle_ignore 结构 = [[待机号, 列表],...]
  ✅ 阴性：多数行不含 idle_enable（不是"全都写"）
VERDICT: PASS — 5/5
```

**区分力（阳性/阴性对照）**：把产物换回修改前的 `.bak-idle` 后重跑：

```
产物 : {'idle_enable': 0, 'idle_ignore': 0, 'idle_focus': 0}
VERDICT: FAIL — 3/5   exit=1
```
恢复后 PASS 5/5 exit=0 ⇒ 判据有区分力，不是恒绿。

### 6.5 未做的部分（明确记录）

- **运行时行为**（按待机号选行是否真的改变门控结果）**未做浏览器验证**。
  原因：用户明确要求验证网页走 wincu、不要起 CDP（此前撞过 EAC 启动器端口）。
  当前 wincu 的 browser lane 处于 `failed`（Edge 启动即退，kept-profile 为空目录），
  桌面回退只能操作**用户自己的** Edge 窗口，不宜占用。
  ⇒ 这一项留给下一轮用 wincu 解决 browser lane 后补做。
- `idle_focus` 的 `live2dActionChange(false)` 副作用（L297-301）未单独实现
  （`fallback_idle` 已覆盖"切待机号"的主体行为）。

---

## 七、审核复盘与二次修复（audit-d35-chain，NEEDS_FIX）

### 7.1 审核提出的 4 个问题

| 级别 | 问题 | 我的处理 |
|---|---|---|
| **P1** | 两侧分支耦合：用单一 `_idleHasTbl` 把 enable/ignore **一起**清空，与真源「两个独立 if 块」不符。当前数据两表俱全所以不触发，但单侧表时会静默丢掉另一侧 | ✅ 已拆成 `_idleHasE` / `_idleHasI` |
| **P2** | 注释写「空 Set ⇒ 全拦」与实现（`size>0` ⇒ 不拦）相反，会误导后续会话 | ✅ 已订正 |
| **P3** | 判据缺口：`verify_d35_idle_chain.py` 只读 JSON，**把 `l2d_trigger.js` 整段删掉照样 PASS**；selftest 三条也不读选行结果 | ✅ 已加「层 2」用 node 真跑门控 |
| **P4** | selftest 有未提交的临时诊断；`deploy --check` 36/37 断链 | ✅ 已回退并补链 |

### 7.2 P1 的复现与修复证据（审核员给的命令）

```powershell
node -e "...getRows:()=>[{action:'A',enable:['e1','e2'],ignore:['i1','i2'],idle_enable:[[8,['x']]]}],getIdleIdx:()=>8..."
```

```
修复前: enable=['x']      ignore=null        ❌（ignore 被一起清了，真源应为 ['i1','i2']）
修复后: enable=['x']      ignore=['i1','i2'] ✅
对称:   enable=['e1','e2'] ignore=['y']      ✅（只给 idle_ignore 时 enable 走兜底）
```

### 7.3 判据两层化（P3）

`scripts/diag/verify_d35_idle_chain.py` 现有 **10 条判据**：

```
层1 数据链（读 JSON）        5 条：三字段行数/结构/阴性
层2 选行载荷（node 真跑）    5 条：
  ⑥ 阳性 idle=8 → 9 白 + 1 黑
  ⑦ 阴性 idle=5 → enable/ignore 均 null
  ⑧a 只给 idle_enable → ignore 走兜底
  ⑧b 只给 idle_ignore → enable 走兜底
  ⑨ 命中空表 → size==0 且 _gateBlocked=false
```

**区分力（新旧对照）**：

```
用修复前的 l2d_trigger.js（git show 55ea60a:...）→ FAIL 3/10，exit 1
                                   失败项正是 ⑥ ⑧a ⑧b
恢复修复版                                    → PASS 10/10，exit 0
```

### 7.4 浏览器内验证（零 CDP，中文 Windows 用 wincu 读标题）

按用户要求**不起 CDP 端口**，改用：PowerShell `Start-Process` 起 Edge（独立 `--user-data-dir`）
+ Win32 `EnumWindows/GetWindowTextW` 读窗口标题（自检把结果写进 `document.title`）。
工具脚本：`scripts/diag/read_selftest_title.ps1`。

```
guanghui_7（有 idle_enable/idle_ignore 表）→ [SELFTEST] p15 f0
aerbien_3 （无 idle 表）                    → [SELFTEST] p15 f0
```

**中途的三次假红与真因**（每一条都是"判据自身坏了"而非功能坏了）：

```
① p12 f3  ← __l2GateDbg 被 L7456/L13296 赋成对象，覆盖了 L7329 建的可调用函数
             ⇒ __l2GateDbg() TypeError ⇒ 出口被自己的写入毁掉
           修：两处改为写 .last，保持「可调用函数 + 最近快照」契约
② p12 f3  ← 自检跑在**待机组**，而 _gateSets 只在动作播放时被调用
             ⇒ __l2GateDbg.last 恒 null，只看它的判据必然恒红
           修：新增 __l2GateSets(动作名) 出口，自检主动触发一次并读返回值（DoD 6.5）
③ p12 f3  ← aerbien_3 无 idle 表 ⇒ actName 为 null ⇒ 出口没被调过
            ⇒ 三条断言一起红（无表皮肤被误判）
           修：actName 退回第一个动作名；②③ 改为 skin-aware（无表即通过）
```

⇒ 这三次都不是产品缺陷，是**判据/出口设计**的问题。与项目记忆里「定义存在 ≠ 调用可达」同源。

---

## 八、审核 PASS 后处理 3 项既有遗留（audit-d35-round2）

审核给 **PASS**，同时指出 3 项 **`55ea60a` 即已存在**（非本轮引入）的 P2 级问题，建议先修 `type=12`。

### 8.1 type=12 全局并入 ignore —— 已修（最值得先修那条）

**问题**：`l2d_trigger.js` 在 P1 的两侧判定**之后**有这一段：

```js
for (const _e12 of rows) {
  if (Number(_e12.at.type) !== 12) continue;
  ig = ig || new Set();                       // ← 把 P1 刚置的 null 又建成 Set
  for (const _x of _e12.ignore) ig.add(_x);
}
```

**两个独立的问题**：

```
① 抵消 P1：idle_ignore 未命中时本应 ignore=null（不拦），却被拼出 Set ⇒ 真拦
② 与紧邻注释矛盾：下一段 _gateBlocked ③ 明写「区间不满足 ≠ 拦……不能全局合并该 ignore」
   而这一段做的正是全局合并
```

**正确归属**：type=12 全部在 `_gateBlocked` ③ 里逐行判（要求 core 参数落在 `at.num` 区间内才看 ignore），那里已完整实现，本段纯属多余。

**已删除**，并留下长注释说明为什么不能加回来。

**双向验证**（缺一不可）：

```
① 不再污染：idle=5 未命中 + 有 type=12 行 → ignore = null      ✅（修前会拼出 ['UI_X','UI_Y']）
② 功能未删：P12=0.5（区间内）→ _gateBlocked('UI_X') = true     ✅
            P12=5  （区间外）→ _gateBlocked('UI_X') = false     ✅
```

**判据**：`verify_d35_idle_chain.py` 从 10 条扩到 **13 条**，新增 ⑩a/⑩b/⑩c。

**区分力**：把那段代码加回去模拟修复前 → `FAIL 1/13`（只有 ⑩a 红），恢复 → `PASS 13/13`。
⇒ ⑩a 是**真判据**，⑩b/⑩c 保证没把功能一起删掉。

**浏览器回归**：`guanghui_7` → `p18 f0`（18 条全过，未引入回归）。

### 8.2 另两项：记为已知缺口，本轮不动

**① `active_list` 分支未实现**

真源 `live2d.lua:889-890 / 901-902` 每侧是三段：`idle_* 命中` → `elseif active_list` → `else`。
前端只实现第 1、3 段。**但数据侧零下发**：`inputs/azdata/ship_l2d.json` 里
`action_trigger_active` 的字段全集是
`enable, idle, ignore, repeat_flag, idle_focus, idle_enable, idle_ignore, action_list, type`
—— **没有 `active_list`**（只有 `action_list` 1 行，是另一个字段）。

⇒ 当前零影响。若将来出现带 `active_list` 的皮肤，会静默退化为 `else` 分支。**记为已知缺口，不加实现**（无数据可验，加了也无法证明正确）。

**② 同动作名多行取并集 vs 真源各行独立**

真源 `live2ddrag.lua:52-55` 是每行一个 drag 实例各持自己的 `actionTriggerActive`，**不合并**；
前端把同 `action` 的所有行合并取并集。

- 规模：同皮肤同 action 多行 **190 组**，其中 `enable/ignore` 不一致 **32 组**
- 量化后果：**5 组**被并成非空白名单 ⇒ 本应放行的动作被拦
  （`benningdun_2/idle` enableN=57、`nabulesi_2/idle` 48、`wuzang_3/touch_drag1` 49 等）
- 该设计自 `55ea60a` 前即存在，属**既有设计选择**

⇒ 这是结构性改动（要把 `_gateSets` 从"按动作名合并"改成"按行独立"），影响面 190 组，
需要独立一轮 + 完整回归，**不在本轮顺手改**。

### 8.3 本轮可复用经验

```
「注释与实现自相矛盾」是比「实现错了」更危险的信号：
它说明写代码的人知道正确语义，但没照着做，而且下一个人会照着注释改。
本例中 _gateBlocked ③ 的注释比 _gateSets 末尾的实现更接近真源。
⇒ 读到一个文件里两段对同一件事的表述不一致时，先查真源，再决定删哪一段。
```

技能: 无新增（本条属"读代码时的信号"，待第二次复现再上升）

### 8.4 🔴 二次更正：8.4 原稿（说"删的是死代码"）**本身是错的**

> **这一节曾写反过一次，必须保留记录**：先写「修了 bug」，后改成「删的是死代码」，
> 两次都错。第三次用实测数据定性。

## 我错在哪：把两个不同的循环看成了同一个

`_gateSets` 里有两个**独立**的 `for`：

```js
// 循环① 按动作名匹配（这才是 action 过滤）
for (const e of rows) {
  const act = e.action || (e.at && e.at.action);
  if (act !== g) continue;          // ← 只在这个循环里
  ...enable/ignore 并集...
}

// 循环② 只看 at.type，**完全不看 action**（后来被我删掉的那段）
for (const _e12 of rows) {
  const _at = _e12.at || {};
  if (Number(_at.type) !== 12) continue;   // ← 只判 type
  ig = ig || new Set();
  for (const _x of _e12.ignore) ig.add(_x);
}
```

我拿循环①的 `if (act !== g) continue` 去论证循环②「不会命中」——
**循环②根本没有那个判断**。23 条 `at.type==12` 的行全部进入循环体。

## 实测（`scripts/diag/t12_pollution_check.js`）

判据：传一个**绝不可能是真实动作名**的字符串 `'___NOT_AN_ACTION___'`，
只有「不看动作名」的代码才会注入。（已核：该串在 `ship_l2d_map.json` 出现 0 次。）

> ⚠️ **复现命令要用对版本**：删除发生在 `2c92f56`，**不是** `4532494`。
> `git show 4532494^:gallery_src/l2d_trigger.js` 取到的是**删除后**版本，
> 跑出来两组都是 0（假阴性）。正确命令：
> ```
> git show 2c92f56^:gallery_src/l2d_trigger.js > %TEMP%\before.js
> node scripts/diag/t12_pollution_check.js %TEMP%\before.js BEFORE
> ```
> （这一点由 audit-t12-r2 指出——我自己跑的是对的版本，但转述给审核员的命令写错了。）

```
BEFORE (2c92f56^)   被污染皮肤数 = 16 / 142    注入名字数 = 18
                    样例: main_1..5, mission, mission_complete, complete,
                          login, home, mail, touch_body, ...
                    __l2ExtendN = 23

AFTER  (2c92f56)    被污染皮肤数 = 0 / 142     注入名字数 = 0
                    __l2ExtendN = undefined
```

⇒ **那段代码确实在跑，而且确实在污染**。删除是对的。

## 真实误拦

```
BEFORE: 6 对 / 4 皮肤（扣除真源 idle 豁免 `live2d.lua:172 if slot1=="idle" then return true`）
AFTER : 3 对 / 3 皮肤（均为数据本身，非 type=12 注入）
净消除 = 3 对 / 2 皮肤：ankeleiqi_4/touch_idle1、jinshi_2/touch_idle1、jinshi_2/touch_idle11
```

**⚠️ 口径**：以上「6 对/4 皮肤」「3 对/3 皮肤」均限**含 type=12 的 16 个皮肤**内统计。
若按全库 142 皮肤口径则是 BEFORE 38 对/24 皮肤 → AFTER 35 对/23 皮肤
（audit-t12-r2 核算）。两种口径都对，但复现时数字会不同，别当成矛盾。

数字与初次声称的「3 条」吻合，但**机制是「真的在拦」，不是「从未执行」**。

## 删除引入的回归（审核员查出，已修）

`__l2ExtendN` 的**唯一写入点**就在被删那段里。删除后：

```
BEFORE: __l2ExtendN = 23
AFTER : __l2ExtendN = undefined
```

而 `scripts/diag/verify_l4_extend.py` 两条断言正读它：

| 判据 | 原语义 | 删除后 |
|---|---|---|
| **E1** | `n > 0` 证明合并分支跑了 | 恒 0 ⇒ **恒红** |
| **E3**（阴性） | `n == 0` 证明不误合并 | 恒 0 ⇒ **恒绿（假绿，零区分力）** |

`audit_l4_trigger16.py:63` 把 type=12 归为 A 类的证据也写的是 `__l2ExtendN` —— 证据链断。

**已修**：
- `verify_l4_extend.py` 的 E1/E3 改读 `__l2ExtendBlockedN`
  （`_gateBlocked` ③ 区间命中时自增，是 type=12 唯一仍有效的运行时计数出口）
- E1 在播放前先清零，避免历史累加干扰
- `audit_l4_trigger16.py:63` 的证据引用同步更新

## 三次定性对照（留档，避免再翻车）

| 第几次 | 结论 | 对错 |
|---|---|---|
| 第一次 | 修了 bug，真实误拦 3 条 | 结论对、机制描述不完整 |
| 第二次（8.4 原稿） | 删的是死代码，影响 0，审核员猜对了 | **完全错** |
| 第三次（本节） | 删的是活代码，污染 16/16 皮肤、净消除 3 对误拦；但引入 `__l2ExtendN` 回归，已修 | 有实测支撑 |

## 教训

```
「注释与实现矛盾」→ 要查真源（第 1 步）
「这段代码跑不跑」→ 要看它的**真实匹配条件**，不能借用相邻循环的条件（第 2 步，我漏了）
「删掉它有没有副作用」→ 要 grep 它的**所有副作用**（写出口、计数器），不只 grep 主逻辑（第 3 步，我漏了）
```

技能: 无新增（三条已写入本文档；`grep 全部副作用` 与项目既有"删代码前列引用"同源）
