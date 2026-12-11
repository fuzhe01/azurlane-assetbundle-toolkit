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
