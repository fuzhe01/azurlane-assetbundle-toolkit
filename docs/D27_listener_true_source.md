# D27 listener 边沿检测：真源核实与判据（2026-12-11）

> 真源：`D:\AzurLaneLuaScripts\CN\view\ship\live2ddrag.lua`（不在仓库内）

## 一、真源：`getChangeCheckName`（`live2ddrag.lua:215-233`）

```lua
slot0.getChangeCheckName = function(slot0, slot1, slot2)
    if slot1 == Live2DPainting.ON_ACTION_PLAY then
        return slot2.action                 -- 动作名
    elseif slot1 == Live2DPainting.ON_ACTION_DRAG_CLICK then
        return slot2.draw_able_name         -- 区名
    elseif slot1 == Live2DPainting.ON_ACTION_CHANGE_IDLE then
        return slot2.idle                   -- idle **号**
    elseif slot1 == Live2DPainting.ON_ACTION_PARAMETER then
        -- Nothing
    elseif slot1 == Live2DPainting.ON_ACTION_DOWN then
        -- Nothing
    elseif slot1 == Live2DPainting.ON_ACTION_XY_TRIGGER then
        -- Nothing
    elseif slot1 == Live2DPainting.ON_ACTION_DRAG_TRIGGER then
        -- Nothing
    end
    return nil
end
```

事件常量（`live2d.lua:47-53`）：

```
ON_ACTION_PLAY         = 1
ON_ACTION_DRAG_CLICK   = 2
ON_ACTION_CHANGE_IDLE  = 3
ON_ACTION_PARAMETER    = 4
ON_ACTION_DOWN         = 5
ON_ACTION_XY_TRIGGER   = 6
ON_ACTION_DRAG_TRIGGER = 7
```

## 二、语义：**每个通道只有一个合法匹配名**

```
通道 1 → 动作名
通道 2 → 区名
通道 3 → idle 号
通道 4/5/6/7 → **恒 nil**（那四个分支只有 `-- Nothing`，直接落到底部的 return nil）
```

而 `onListenerEvent`（`live2ddrag.lua:137`）把它当**条件**用：

```lua
if slot0.listenerChange and #slot0.listenerChange > 0 and slot0:getChangeCheckName(slot1, slot2) then
    for ... do ... end      -- 只有拿到非 nil 才进入循环、才可能写参数
end
```

⇒ **通道 4/5/6/7 永远不会触发任何 listener 写入**。这是判据的硬边界。

## 三、一个反编译残留（易误读，记录在此）

`live2ddrag.lua:144` 是：

```lua
if table.contains(slot15[2], slot10) then
```

而 **`slot10` 在 `onListenerEvent` 内从未被赋值**——它和 `slot4` 一样是原函数共用的槽位变量
（整文件 `local` 出现 0 次，全是 `slotN` 全局槽）。文件里 `slot10` 的其它赋值点
（L327/L422/L435/L454/L475…）都在**别的函数**里。

⇒ 静态阅读时不要试图给 L144 的 `slot10` 找一个"正确来源"，
**真正决定是否进入循环的是 L137 的 `getChangeCheckName(...)` 返回值**。
这一点与 `docs/D35_idle_focus_enable_true_source.md` §一 里 `slot4` 的情况是同一类现象。

## 四、本项目实现（`gallery_src/index.html:5616-5635`）

```js
let matchName=null;
const ch=Number(evName);
if(ch===1) matchName = ctx.actionName ?? null;      // 注意：页面字段名与真源不同
else if(ch===2) matchName = ctx.draw ?? null;
else if(ch===3) matchName = ctx.idle ?? null;
else return false;                                   // 通道 4/5/6/7 → false
if(!matchName) return false;
```

字段名对照（易踩，页面与真源不同名）：

```
真源 slot2.action          ↔ 页面 ctx.actionName   （不是 ctx.action）
真源 slot2.draw_able_name  ↔ 页面 ctx.draw
真源 slot2.idle            ↔ 页面 ctx.idle
```

**⇒ 实现与真源一致，无需修改。** 本轮只补判据（此前没有对应断言）。

## 五、新增判据（`gallery_src/l2d_selftest.js`，3 条，总数 15→18）

```
d27① listener 出口可调用           typeof __l2ListenerApply === 'function'
d27② 通道 4/5/6/7 恒 false        逐个调用，四个返回值必须都是 false
d27③ 缺 ctx 不抛且返回 false       ap(1, undefined) === false
```

读的是 `__l2ListenerApply` 的**返回值**（载荷），不是 `typeof` 状态标签。

## 六、实测（零 CDP，PowerShell 起 Edge + Win32 读标题）

```
aersasi_3  （2 条 type=1 listener_data）→ [SELFTEST] p18 f0
aerbien_3  （0 条 listener_data）        → [SELFTEST] p18 f0
```

两个模型各 18/18 全过。

**区分力说明**：d27② 是**真判据**——若实现漏掉 `else return false`（让它落进某个分支），
四个返回值就会有一个是 `true` 而报红。d27③ 防的是"缺 ctx 时抛异常被 catch 吞掉"这一类静默失败。

## 七、本轮的可复用经验

```
1. `slotN` 是反编译器的槽位变量，整文件无 `local` ⇒ 同一个 slot 在不同函数里含义不同。
   读到 `slotN` 时先确认它在本函数内有没有赋值；没有就说明是"上一个函数的残留"，
   不要强行给它编语义。
2. 判据必须落在"真正的门"上：本例的门是 L137 的返回值，不是 L144 的 slot10。
3. 页面字段名与真源不同名（action → actionName）要用列表写死对照，否则下个会话必踩。
```

技能: 无新增（本轮结论写入本文档；`slotN` 残留这条已与 D35 文档呼应，待第三次复现再上升为技能）