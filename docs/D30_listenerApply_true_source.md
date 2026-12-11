# D30 listenerApply：真源核实 + 两个真缺陷修复（2026-12-11）

> 真源：`D:\AzurLaneLuaScripts\CN\view\ship\live2ddrag.lua`（不在仓库内）

## 一、真源：`listenerApply` 分支（`live2ddrag.lua:175-201`）

```lua
if slot0.listenerApply and #slot0.listenerApply > 0 then
    slot11 = slot0.listenerApply[2]                    -- 区间表 [[lo,hi,idle],...]
    if slot0.listenerApply[1] == uv2 and slot9 then    -- 通道匹配 且 本次 change 命中过
        slot12 = slot0.parameterTargetValue            -- 本 drag 自己的目标值
        if slot0.prepareTargetValue ~= nil then
            slot12 = slot0.prepareTargetValue
        end
        slot13 = nil
        for slot17 = 1, #slot11 do
            if slot11[slot17][1] <= slot12 and slot12 < slot11[slot17][2] then
                slot13 = slot11[slot17][3]             -- 命中区间 ⇒ 目标 idle 号
            end
        end
        if slot13 and slot0.l2dIdleIndex ~= slot13 then
            slot0:onEventCallback(Live2DPainting.EVENT_CHANGE_IDLE_INDEX,
                                  {id=..., idle=slot13, activeData=...})
        end
    end
end
```

要点：

```
① 前提：listenerApply[1] == 通道，**且** slot9（本次 change 已命中过）
② 判定值 = parameterTargetValue / prepareTargetValue —— **这台 drag 自己的目标值**
③ 区间左闭右开：lo <= v and v < hi
④ 目标 idle 号与当前相同则不切（l2dIdleIndex ~= slot13）
```

数据（全库唯一 1 行）：

```
guanghui_7 / TouchDrag8
  listener_data.type = 1
  apply  = [1, [[-1,0,8], [0,1,0], [1,2,9]]]
  change = [[1,["touch_drag1","touch_drag5","touch_drag9"], 0], ...]
  state_sets = {..., "touch_drag8": -1}     ← 自身参数值 -1
读法：v=-1 ⇒ idle8；0<=v<1 ⇒ idle0；1<=v<2 ⇒ idle9
```

## 二、真缺陷 ①：`_idleApplyFor` 从未被调用

```
index.html:6017   const _idleApplyFor=(ch, ctx)=>{...}
index.html:6058   window.__l2IdleApply=_idleApplyFor;
全页面调用点 = 0
```

而 `_listenerApplyFor`（change 侧）有 6 处调用点。
对照真源：两者在**同一个** `onListenerEvent` 里连续处理（change L137-173，apply L175-201）。

⇒ 这就是 DoD 6.5 的教科书案例：**定义存在 ≠ 调用可达**。
`__l2IdleApply` 挂在 window 上，看起来"有出口"，实际功能从未生效。

**修法**：在 `play()` 的通道 1/3 调用点旁同步调（`index.html:7848` 区域）：

```js
_listenerApplyFor(1, _ctxP);
if(_idleChange) _listenerApplyFor(3, _ctxP);
if(_idleChange && typeof _idleApplyFor==='function') _idleApplyFor(3, _ctxP);
```

只在 `_idleChange` 时调，与真源 `l2dIdleIndex ~= slot13` 才发事件同义。

## 三、真缺陷 ②：取值来源错，导致该行永远 continue

原实现：

```js
let v=null;
try{ if(typeof r.param==='string'&&r.param){
  const _ix=core.getParameterIndex(r.param);
  if(_ix>=0) v=+core.getParameterValueByIndex(_ix);
} }catch(e){}
if(v===null||!isFinite(v)) continue;      // ← 全库唯一那行 param=None ⇒ 永远走到这里
```

而 `guanghui_7/TouchDrag8` 在产物里 **`param` 字段是 `None`**
（真源有 `parameter='touch_drag8'`，但导出映射没带过来）。

⇒ 即使补了调用点，这一行仍会 `continue`，功能依旧不生效。

**修法**：回退取 `state_sets` 里该行自己的参数名对应的值
（`state_sets` 记着 `touch_drag8: -1`，正是真源 `parameterTargetValue` 的可用等价量）：

```js
if(v===null||!isFinite(v)){
  const _ss=r.state_sets||null;
  const _selfName=(typeof r.param==='string'&&r.param)?r.param:((r.at&&r.at.parameter)||null);
  if(_ss&&_selfName&&Object.prototype.hasOwnProperty.call(_ss,_selfName)){
    const _sv=Number(_ss[_selfName]);
    if(isFinite(_sv)) v=_sv;
  }
}
```

## 四、真缺陷 ③（连带发现）：`waitReady` 不等行数据

自检里 `__l2Rows()` 返回 `KEY2ROWS_CACHE[sk.key]`，那是**异步 fetch** 填的；
而 `waitReady` 只等 `__l2HudCollect` + `__l2ModelRef` ⇒ 行数据可能还没到就开始判。

实测（未修时）：`guanghui_7` 的 `rows=0`，`d35` 三条全红（`p18 f3`）。
`aerbien_3` 同样 `rows=0`。

**修法**：在 `waitReady` 的**两个放行分支之前**统一加行数据检查：

```js
var _rN = (window.__l2Rows ? window.__l2Rows().length : -1);
if(hasHud && hasRef && _rN === 0 && (n - cutAt) <= 25) return;   // 继续等
if(hasHud && hasRef && _rN === 0 && (n - cutAt) > 25) R.info.rowsTimedOut = true;
```

⚠️ 上一版只拦在 `if(hasHud && hasRef){` **之前**，覆盖不到 `needPalette` 的两个分支 ⇒
两模型走不同路径，一个过一个不过。**必须放在分支之前、`if` 之内**。

## 五、顺带补的可观测出口

`loadShipL2dMap()` 原来 fetch 失败时**静默 `return {}`**，外部完全看不出
是"没加载"还是"本来没有"。已补：

```js
window.__l2MapState = 'fetching' | 'ok' | 'httpNNN' | 'err:...'
window.__l2MapKeys  = 实际写入缓存的 key 数
```

实测：`mapState=ok, keys=142`。这条出口是本次定位 `rows=0` 的关键。

## 六、判据（`l2d_selftest.js`，3 条，总数 18→21）

```
d30① __l2IdleApply 出口可调用
d30② 真调用一次，返回值必须是布尔（证明调用路径可达、没被 try/catch 吞）
d30③ 该皮肤有无 apply 数据都要有明确结论（不能静默跳过）
```

读的是**返回值与 `__l2IdleApplied` 计数**，不是 `typeof` 状态标签
（原来 `verify_d30_listener.py` 只判 `typeof === 'function'`，正是这样漏掉了"从未被调用"）。

## 七、实测

```
guanghui_7  (有 apply 数据)  → [SELFTEST] p21 f0     rows=31 wait=2s
aerbien_3   (无 apply 数据)  → [SELFTEST] p21 f0     rows=30 wait=3s
```

`guanghui_7` 的诊断（修好时）：
```
D35{rows=30, act=TouchDrag1, gs={"action":"TouchDrag1","enable":null,"ignore":null,
     "idleHasE":false,"idleHasI":false,"idleHitE":false,"idleHitI":false,"idleIdx":0}}
```
`aerbien_3` 无 idle 表 ⇒ `idleHasE/I=false` 正确。

## 八、中途踩的坑（留档）

**「一次通过一次失败」不是功能不稳，是我自己起了多个 Edge 实例。**
批量循环里前一个实例没杀干净就起下一个 ⇒ 端口/资源争用 ⇒ 随机失败。
⇒ 每个实例必须「起 → 等 → 读 → 杀 → 删 profile → 再起下一个」，中间留 2-3 秒。

## 九、可复用经验

```
1. 出口挂在 window 上 ≠ 功能生效。必须 grep **调用点**，不是 grep 定义。
   本次 _idleApplyFor 有定义、有出口、有注释、有 30 行实现，就是没人调。
2. 补了调用点还要查**它的输入能不能拿到**。
   本次 r.param 是 None ⇒ 补了调用也白补。两处都修才通。
3. 异步数据的就绪条件要写进 waitReady，且要覆盖**所有**放行分支。
   只拦一个分支 = 一半模型过、一半不过，比全红更难查。
4. 静默 return {} 是定位杀手。加一个 __l2MapState 出口，10 分钟定位完。
```

技能: 无新增（四条已写入本文档；第 1 条与 DoD 6.5 同源）