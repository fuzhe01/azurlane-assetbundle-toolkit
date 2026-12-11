# D35 idle_focus / idle_enable 真源核实（2026-12-11）

> 真源：`D:\AzurLaneLuaScripts\CN\view\ship\live2d.lua`（不在仓库内）
> 数据：`inputs/azdata/ship_l2d.json`（3900 行）

## 一、idle_focus 的真实语义（⚠️ 推翻了此前的"零影响"结论）

### 真源 `live2d.lua:259-301`（`slot17`，注册为 relation_parameter 回调）

```lua
259: slot17 = function(slot0, slot1, slot2)
260:     if slot1 == Live2D.EVENT_ACTION_APPLY then
261:         slot3 = slot2.id
...
266:         slot10 = slot2.activeData.idle_focus        -- ← 待验证字段
267:         slot11 = uv0(slot0)
268:         slot12 = nil
269:         slot13 = false
271:         if not slot2.action or slot4 == "" then      -- ← slot4 是 upvalue！
272:             slot13 = true
273:         end
275:         if slot11 then
...
280:             if slot10 and slot10 == 1 and (not slot4 or slot4 == "") then
281:                 slot4 = "idle"
282:                 slot0:changeIdleIndex(slot7.idle and slot7.idle or 0)
283:             end
286:             if uv1(slot0, slot4, slot8 or false) then
```

### 关键：`slot4` 是外层 upvalue，不是 `slot2.action`

```
- 函数签名：function(slot0, slot1, slot2)  —— 参数里没有 slot4
- slot4 在文件顶部 L27 被初始化：slot4 = nil
- 全文件对 slot4 的赋值点（用作临时变量，被多个函数共用）：
    L27   slot4 = nil
    L97   slot4 = nil
    L281  slot4 = "idle"          ← slot17 内部自己赋值
    L372  slot3, slot4 = Live2DExtend.CheckXiaQiFinish(slot0)
    L427  slot4 = slot0._animator:GetCurrentAnimatorStateInfo(0)
    L699  slot4 = "vocal_" .. slot1[2] .. "_" .. pg.ship_skin_template[slot2].group_index
    L702  slot4 = slot2 .. "_" .. slot1[2]
    L881  slot4 = pg.ship_l2d[slot2].action_trigger_active
    L1128 slot4 = slot2.idle_enable
```

### 结论

L280 的触发条件 `(not slot4 or slot4 == "")` **只依赖运行时状态**，
**不引用 `action_trigger.action`**。

⇒ 之前写的「208 条的 action 全是 `'idle'` ⇒ 条件恒 false ⇒ 零影响」**是错的**。
`slot4` 在 `slot17` 作为回调被触发时的值取决于当时的执行流，是**运行时不确定**的，
无法从静态数据判定是否触发。

**正确做法**：按真源实现 `idle_focus` 的行为——当 `idle_focus == 1` 且当前动作为空时，
强制 `slot4 = "idle"` 并 `changeIdleIndex(idle号)`。
页面映射：用「当前播放动作名是否为空」近似 `slot4` 的语义。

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
