# 6 项待核 · 逐项实现审计（2026-11-30）

> 对 `docs/audit_siren_vs_ours_20261130.md` §三 表格里 6 个标 ⚠️「待核」的条目，
> 按项目铁律**读实现**（读函数体、看调用链、看是否真被执行），不凭 grep 下结论。
>
> - 我们的主代码：`gallery_src/index.html`（18044 行）
> - 真源：`D:\AzurLaneLuaScripts\CN`（Lua）—— `view/ship/live2d.lua` / `live2ddrag.lua` /
>   `live2dpainting.lua` / `view/newmain/view/painting/mainlive2dpainting.lua`
> - 参照实现：`.diag/ref_siren/SIREN-main`（只读）
>
> 判定口径：**已实现** = 有函数体 + 有真实调用点（给出调用链）；
> **部分实现** = 语义骨架在、缺关键分支；
> **未实现** = 关键词 0 命中，或只有常量/注释定义而无消费点。

## 判定速览

| # | 项 | 判定 |
|---|---|---|
| 1 | 命中区选择（手势分流 / 最上层 / 隐藏不参与） | **部分实现** |
| 2 | 参数机路径优先于触摸动作 | **已实现** |
| 3 | 移除 CubismBreath | **未实现**（且反向：条件启用） |
| 4 | idle 变体选择（数组 / repeat_flag / 同变体豁免） | **未实现** |
| 5 | 小游戏 type13（参数从动轮） | **部分实现**（邻域判定有，从动轮无） |
| 6 | 小游戏 type15/16 下棋 | **未实现** |

---

## 1. 命中区选择（§6.1：点击选非 drag / 拖拽选 drag / 取最上层 / 隐藏不参与）

### 真源语义

`SIREN/docs/azurlane.md` §6.1（L136-144）把这件事拆成三步：

```
一次 raycast 会同时得到头部、身体、idle 和 drag 等区域。控制器先检查 drawable 不透明度，
隐藏 drawable 不参与交互，再按手势选择区域：
  - 点击选择非 touch_drag 区域；
  - 拖拽选择 touch_drag 区域；
  - 同一手势下按绘制顺序取最上层的可见命中区域。
命中到有参数机的区域后，参数机路径优先于普通触摸动作路径。
```

对应的 C# 层实现在 `live2d.lua:585-604`（`onPointDown`）——**只用 `GetDragPart()` 一个下标**：

```lua
-- live2d.lua:592-603
if #slot0.drags > 0 and slot0.liveCom:GetDragPart() > 0 then
    slot2 = slot0.liveCom:GetDragPart()
    slot3 = slot0.dragParts[slot2]          -- 一个区名
    if slot2 > 0 and slot3 then
        for slot7, slot8 in ipairs(slot0.drags) do
            if slot8.drawAbleName == slot3 then slot8:startDrag(slot1) end
        end
    end
end
```

`dragParts` 的构造在 `live2d.lua:481-530`：先塞标准三区（`assistantTouchParts` = TouchSpecial/TouchHead/TouchBody，L486-488），再按 `shipL2dId` 顺序去重追加 `drawAbleName`（L523-525）。

**SIREN 源码对文档有一处自我推翻**（重要，别照抄文档）：
`SIREN/src/interaction/runtime.js:286-292` 明确写「**不做透明度过滤**：游戏 GetTouchPart/GetDragPart
与 CubismRaycaster 都是纯几何射线，隐藏但在位的判定网格照样响应（baifeng_2 idle17 隐藏标记实机可拖）」。
⇒ 文档 §6.1 的「隐藏 drawable 不参与」在 SIREN 自己的实现里是**被否掉的**，依据是 `GetDragPart` 方法体无 opacity 检查。

### 我们的实现位置

| 子规则 | 位置 | 实现方式 | 结论 |
|---|---|---|---|
| 命中判定（几何） | `geomOf` L7442-7545、`hitAll` L7619-7656 | 4 顶点四边形两三角内含（`triIn` L7436-7439），非退化框过滤 L7497-7498 | 已实现（≠ 游戏的逐三角形 raycast，是「取顶点做 quad 内含」，恰等于 Cubism 标记件的实际形状） |
| 取最上层 | `hitAt` L7728-7765（`_dp=dpIndexOf()`，`if(p>bestP)` L7763） | **dragParts 数组下标最大者胜** | 已实现，但口径是 `GetDragPart` 反汇编语义，**不是**绘制序 |
| dragParts 名单 | `dpIndexOf` L7687-7726（`idx['touchspecial']=1; idx['touchhead']=2; idx['touchbody']=3` L7707，再按 KEY2ROWS 行追加 L7712-7718） | 照 `live2d.lua:486-525` 复刻，去重键 = draw 名小写 | 已实现 |
| 隐藏不参与 | `visOf` L7585-7600 **定义了但 S1146 起不参与裁决**；`hitAll` L7647-7655 的 `vis` 只写进 `out` 供诊断（L7645「⚠️ vis 仍写进 out，但不参与裁决」） | 完全不判 visibility | **已按反汇编定为「不判」**，与 SIREN 源码一致 |
| **手势分流** | **无** | `isClick`/`isDrag`（L16297-16302）只用于 ① pill 文案（L16871）② 点击路径的 `ignore_action` 门（L16616 `if(name && !isDrag)`）；`hitAt`/`localHit`（L15063-15065）**不接受 gesture 参数**，点击和拖拽走同一次 `hitAt` | **未实现** |

### 判定：**部分实现**

- 「取最上层」= 已等价，且口径比 SIREN 更贴反汇编（SIREN `machineZonesAt` 用 ship_l2d 条目序，我们同样用登记序；SIREN 的 `meshHitTest` 用渲染序降序取，但**最终裁决仍回落到 `zoneOrder`** —— 见 `gestures.js:38-55`）。
- 「隐藏不参与」= 我们与 SIREN 源码同结论（不判），且我们有 kuna 反汇编铁证（L7620-7646：游戏 `OnDynamicDrawableData` 400 条 CALL 里 `OnDrawableVisiblityDidChange` **一次都没调用** ⇒ `MeshRenderer.enabled` 恒 true）。**这一条两边都不是缺口**，文档 §6.1 的措辞该由 SIREN 侧修正，不是我们。
- **「点击选非 touch_drag / 拖拽只选 touch_drag」这一层我们完全没有。**

差异的可观测后果：`ship_l2d_map.json` 里 **816 行 `TouchDrag*` 带 action**（多为 `type:2`，例 `aersasi_2/TouchDrag2→touch_drag2`）。点击这类区时，我们会直接播 `touch_dragN`；真源的手势分流里点击只应选非 touch_drag 区（这些区该由参数机/拖拽路径消费）。

SIREN 的等价物（我们缺的那一层）：

```js
// SIREN src/interaction/runtime.js:293-303
firstVisibleHit(names, gesture = "tap") {
  const wantDrag = gesture === "drag";
  for (const name of names) {
    if (name.startsWith("touch_drag") !== wantDrag) continue;
    return name;
  }
  return "";
}
// 调用点：src/l2d/motion/actions.js:178-181
const name = runtime.firstVisibleHit(
  orch ? areas.filter((n) => orch.zoneOrder(n) < 0) : areas,   // ★ 有参数机的区先摘掉
  ctx.lastGesture,                                             // ★ 按下→抬起累计的最大位移定手势
);
```

注意 SIREN 还有第二道：`areas.filter(n => orch.zoneOrder(n) < 0)` —— **有参数机的区不进反应动作路径**（这正是第 2 项的 SIREN 写法）。我们的第 2 项用另一条实现路径达成了（见下），但手势分流确实没有。

### 修复建议（一句话）

给 `hitAt` 加 `gesture` 参数（在 `hitAll` 结果上按 `String(c.name).toLowerCase().replace(/_/g,'').startsWith('touchdrag')` 过滤，与 `wantDrag` 同向），
`localHit(cx,cy,gesture)` 由 `onDown`/`onUp` 传 `isClick?'tap':'drag'`。
⚠️ **必须先做大小写/下划线归一化**：我们的区名有两套写法——model3 登记的 `Name`（动作组名，如 `touch_drag3`）
与补区时 `id.toLowerCase()` 生成的 `touchdrag19`（L7398-7399）。SIREN 能直接 `startsWith("touch_drag")`
是因为它只认 ship_l2d 的 `draw_able_name`；我们直接照抄会漏掉全部补区。

---

## 2. 参数机路径优先于触摸动作

### 真源语义

`azurlane.md` §6.1 末句：「命中到有参数机的区域后，参数机路径优先于普通触摸动作路径。」
机制上对应两条独立链：`Live2dDrag:startDrag/stopDrag`（`live2ddrag.lua`）先于控制层的
`OnClick`（`mainlive2dpainting.lua:214-234`，走 `GetTouchEvent`/`GetIdleEvents`）。

SIREN 的落地：`handleHitAreas` 在进反应路径前用 `orch.zoneOrder(n) < 0` 把「有参数机的区」整个摘掉
（`actions.js:179`），同时 `onPointerUp` 先 `if (machineConsumed) { orch.onUp(...); return; }`（`gestures.js:125-129`）
再 `if (upZone && orch.onUp(upZone, ...)) return;`（L130-131）—— 机器消费了就不往下走。

### 我们的实现

**按下时**锁参数机目标（4 条独立通道，都在 `onDown` 内、都早于任何动作判定）：

```js
// index.html:15277  分屏线（窄带型 drag 参数区）
if(!panMode){ try{ splitDown=splitHitAt(e.clientX,e.clientY); }catch(err){ splitDown=null; } }
// index.html:15285  装扮热区
try{ cosDown=costumeHitAt(e.clientX,e.clientY,freshGeo()); }catch(err){ cosDown=null; }
// index.html:15376-15462  drag 型参数机（dragForAll → _pick → dragDown={cfg,startX,startY,base,sm}）
const dgs=(nm? dragForAll(sk.key,nm) : null)||[];
... if(_pick){ dragDown={cfg:_pick, startX:..., startY:..., base:..., sm:...}; }
// index.html:15474-15488  relation 联动（relRowsForDraw → relStart → relDown={rows}）
const rows=relRowsForDraw(nm); if(rows.length){ ... relStart(_ok,...); relDown={rows:_ok}; }
```

**抬起时**这些通道**全部在动作判定之前 `return`**：

```js
// index.html 的 onUp，按执行顺序：
16041  if(relDown){ ... relRelease(...); }                 ← 不 return，但先收尾
16134  if(dragDown){ ... l2dRevertStart(c); ... return; }  ← ★ 参数机优先，直接 return
16229  if(splitDown){ ... return; }
16234  if(stateDown){ ... toggleState(...); return; }
16237  if(!dragging) return; ...
16297-16302  isClick 判定（真源 30px/0.5s）
16304  const name=localHit(...)                          ← 到这里才碰判定区
16363  { const st=stateFind(name); if(st){ toggleState(st,false); return; } }
16379-16534  costumeToggle 分支
16553-16668  am=actionFor(...) → fireTrigger / _std / dragGroupOf
```

⇒ `dragDown` / `splitDown` / `stateDown` 三条参数机/开关通道都在 `localHit` 之前短路，
**参数机路径确实优先于触摸动作路径**。

调用链完整性（不是「定义了没接线」）：
- `splitDown` ← `splitHitAt`（L15277 写在 onDown）→ `onUp` L16229 消费。
- `dragDown` ← `dragForAll(sk.key, nm)`（L15384，`DRAG_MAP` 由 `loadShipL2dMap` 的 `kind==='drag' && param` 建表 L2135）→ `onMove` L15503 每帧推进 → `onUp` L16134 收尾。
- `relDown` ← `relRowsForDraw(nm)`（L15478）→ `onMove` L15497 `relMove` → `onUp` L16041 `relRelease`。

### 判定：**已实现**

一处口径差异（不构成缺口但需记录）：真源是**区级**单链裁决（`GetDragPart` → 一个区名 → 只启该区的 drag 对象）；
我们是**多通道并行**（同一个 `localHit` 结果同时喂 `dragForAll` / `relRowsForDraw` / `splitHitAt` / `costumeHitAt`）。
`dragForAll` 的多条目处理（L15426-15429 挑「此刻允许拖」的那条）已在注释里论证过等价性（真源每个 `Live2dDrag` 对象各自 `startDrag`）。

### 修复建议

无需改。若第 1 项补了手势分流，注意不要破坏这里的先后顺序（参数机收尾必须在 `localHit` 之前 return）。

---

## 3. 移除 CubismBreath（游戏无 Breath 层）

### 真源语义

游戏 C# 组件链只有 `EyeBlink / HarmonicMotion / Look / Motion / Physics / Pose / Expression / Mouth`，
**没有 Breath 控制器**。Cubism Web 运行时（pixi-live2d-display）**默认自带** `CubismBreath`，
逐帧以正弦叠加 `AngleX ±7.5 / AngleY ±4 / AngleZ ±5 / BodyAngleX ±2 / ParamBreath ±0.5`——
这是「查看器库层私货」，游戏里不存在。SIREN 因此显式清空：

```js
// SIREN src/l2d/mount/l2dMount.js:68-71
// 库默认呼吸层（CubismBreath：AngleX ±7.5 / AngleY ±4 / AngleZ ±5 / BodyAngleX ±2 / ParamBreath ±0.5 正弦逐帧叠加）是查看器库层私货：
// 游戏 C# 组件清单只有 EyeBlink/HarmonicMotion/Look/Motion/Physics/Pose/Expression/Mouth 控制器，无 Breath——
model.internalModel.breath?.setParameters?.([]);
```

### 我们的实现：**不是「仅 1 处提及」，而是主动条件启用**

| 位置 | 内容 |
|---|---|
| L4912-4918 | `const BREATH_CFG=[{ParamAngleX,peak:4},{ParamAngleY,peak:4},{ParamAngleZ,peak:4},{ParamBodyAngleX,peak:10},{ParamBreath,offset:0.5,peak:0.5}]` —— 5 条参数，**cycle 3.2345** |
| L4919-4941 | `applyBreathFor(group)`：`need=BREATH_CFG.some(c=>!ps.has(c.parameterId))`（当前待机自身缺呼吸通道）→ `im.breath.setParameters(need?BREATH_CFG:[])` |
| L4946 | `applyBreathFor(null)` —— 挂载即调一次 |
| L4878-4880 | `createMotion` 补丁里 `window.__l2ApplyBreathRef(group)` —— 每条待机动作创建后补算 |
| L5826 | `if(idleSet.has(g)) try{ applyBreathFor(g); }catch(e){}` —— 每次切到待机组重算 |
| L4764 | `try{ applyBreathFor(dst); }catch(e){}` —— 回落后重算 |

设计理由写在 L4899-4911：「一律关闭」的依据是「游戏无 Breath + 74~85% 的 idle 已自带动 ParamAngleX/Y/Z」
→ 一律关闭后 `ougen_8 idle9`（109 条曲线全是首尾闭合的细微摆动，无 ParamAngleX/Y/Z）**完全没有运动来源，画面死帧**
→ 改为「当前待机自身缺呼吸通道时才挂标准 Cubism 呼吸参数」。

### 判定：**未实现**（与真源方向相反）

这是**有意识的产品决策**，不是遗漏：L4900 明确写着「依据：游戏侧组件清单里没有 Breath」——
即作者知道真源没有，但为了「idle9 不死帧」主动加了。
按 §6.1 那一类「引擎合法分歧」的口径，它属于**已知偏离**而不是 bug；但按「对标 SIREN / 真源」的判据，
它是**未移除**。

量化影响面（可复算）：`applyBreathFor` 的生效条件是「当前待机组缺 BREATH_CFG 里任一参数」。
ougen_8 13 个待机里 12 个自带呼吸通道、只有 idle9 缺（L4903-4905 注释给出实测）⇒ 实际只有极少数待机会挂上。

### 修复建议（一句话）

加一个开关（默认沿用现状），把 L4939 的 `need?BREATH_CFG:[]` 在「严格模式」下恒为 `[]`，并对 idle9 这类无呼吸通道的待机改由**真源曲线自带的细微摆动**驱动（若确实死帧，记录为真源观感差异而不是补 Breath）。

---

## 4. idle 变体选择（数组 / repeat_flag / 同变体豁免）

### 真源语义：三条规则，各有出处

**规则 A：数组 → 随机（`live2d.lua:1163-1186`，`applyActiveData` 的 idle 段）**

```lua
if slot7 then
    slot10 = nil
    if type(slot7) == "number" and slot7 >= 0 then
        slot10 = slot7
    elseif type(slot7) == "table" then
        slot11 = {}
        for slot15, slot16 in ipairs(slot7) do
            if slot16 == slot0.idleIndex then
                if slot8 then table.insert(slot11, slot16) end     -- ★ repeat_flag 为真：保留当前变体
            else
                table.insert(slot11, slot16)                        -- ★ 否则剔除当前变体
            end
        end
        slot10 = slot11[math.random(1, #slot11)]
    end
    if slot10 then slot0:changeIdleIndex(slot10) end
```

（`slot8 = slot2.repeatFlag`，L1132 —— 注意真源这里是驼峰 `repeatFlag`，而 `live2ddrag.lua:489` 用下划线 `repeat_flag`，**两个字段名并存**。）

**规则 B：同变体豁免（`live2ddrag.lua:487-495`）**

```lua
if slot4.idle then
    if type(slot4.idle) == "number" then
        if slot4.idle == slot0.l2dIdleIndex and not slot4.repeat_flag then
            return                    -- ★ 目标变体 == 当前变体 且 无 repeat_flag ⇒ 整个触发豁免
        end
    elseif type(slot4.idle) == "table" and #slot4.idle == 1
           and slot4.idle[1] == slot0.l2dIdleIndex and not slot4.repeat_flag then
        return                        -- ★ 单元素数组同判
    end
end
```

**规则 C：变体改变后 `revert_idle_index` 复位（`live2ddrag.lua:1355-1371`）**

### 我们的实现：**三条全无**

**(1) `repeat_flag` / `repeatFlag` —— 全文 0 命中**

```
grep -c 'repeat_flag'  gallery_src/index.html  →  0
grep -c 'repeatFlag'   gallery_src/index.html  →  0
```

数据侧也确认过：`inputs/azdata/ship_l2d.json` 3900 行里，`action_trigger_active` 2377 行，
`idle` 为 `list` 的 **10 行**、`repeat_flag` **1 行**（`4990524 / TouchIdle`，`idle:0, repeat_flag:1`）。

**(2) `idle` 数组 —— 导出层就被丢掉了**

`scripts/build_ship_l2d_map.py:178-186`：

```python
ata = row.get('action_trigger_active')
if isinstance(ata, dict) and ata:
    iv = ata.get('idle')
    if isinstance(iv, (int, float)) and not isinstance(iv, bool):   # ★ 只收标量
        extra['fallback_idle'] = int(iv)
    for k in ('enable', 'ignore'):
        v = ata.get(k)
        if isinstance(v, list) and v:
            extra[k] = v
```

⇒ `idle` 是数组时**整段不写**，`repeat_flag` 也不在白名单里。

实测产物确认（`Output/gallery_v2/ship_l2d_map.json`，4124 行）：

```
全部键（51 个）: action, action_list, at, circle, down, dragAxis, drag_direct, draw, enable,
                fallback_idle, focus, id, ignore, ignore_action, ignore_react, kind, limit_time,
                listener_data, mode, num, offset_circle, offset_x, offset_y, param, param_was_action,
                parameter, parameter_range, parts_data, range, range_abs, rate, react, react_pos_x,
                react_pos_y, relation, revert, revert_action_index, revert_idle_index, revert_smooth,
                save_parameter, smooth, start_value, state_modes, state_sets, state_type, target,
                time, trigger_index, trigger_name, trigger_rate, type
含 'idle' 键的行数        : 0
含 'repeat_flag' 键的行数 : 0
含 'repeatFlag' 键的行数  : 0
```

⇒ 只有 `fallback_idle`（标量）。那 10 行数组的语义、那 1 行 `repeat_flag` 的语义，
在导出环节**已经消失**，前端连读的机会都没有。

**(3) 同变体豁免 —— `play()` 与 `fireTrigger` 里都没有这条判据**

- `play(g,pr)` L5504 起：`pickAction(g)` → 组存在性检查 → 起播。**没有「目标待机组 == 当前待机组则 return」**。
- `fireTrigger(am,name,isDrag)` L10510-11069：门链是 `ignore_action`(L10532) / `click_cd`(L10543+) / `_gateBlocked` / `_reactBlocked`
  → `t===13` 分支 → `play(am.action)`。**没有 `am.idle == 当前变体号` 的短路**。
- 唯一近似的是 `_fallbackOnce` 的 `if(_fbFor===lg) return true;`（L4589）—— 那是「同一动作只回落一次」的去重，不是同变体豁免。

**(4) 已实现的那一半：变体号↔组名的双向映射与通知**

- `_idleVariantNo(group)` L4971-4986：从 `anim_state.dispatch.actionid['1']` 按 `e.state===group` 反查 `e.idle`（L4976-4978），退化按名字猜 `idleN→N`（L4984）。
- `idle_change` 布尔 + `ON_ACTION_CHANGE_IDLE(3)` 通道：L5747-5824（`_idleChange=(_prevIdle!==g)||(_newVno!==_oldVno)` L5751，`_listenerApplyFor(3,...)` L5798）。
- `fallback_idle → animDispatch(key,1,N) → 组名`：`_fallbackOnce` L4667-4706。

⇒ **变体的「怎么切」（`changeIdleIndex`）有了，「切到哪个」（`applyActiveData` 的数组随机+剔除当前）没有。**

### 判定：**未实现**

SIREN 三条都有（`src/dragmachine/playRoute.js:3-8` 与 `:104-110` 数组+剔除当前；
`machineStep.js:197-206` 与 `machineTrigger.js:110-119` 同变体豁免）——
我们这三条全缺，且**导出层先丢数据**，所以不是「读了没接上」而是「数据根本没到前端」。

### 修复建议（一句话）

两步：① `build_ship_l2d_map.py` 把 `idle`（标量或数组）与 `repeat_flag` 一并导出（改 `extra['idle']=iv if isinstance(iv,(list,)) else int(iv)`，加 `extra['repeat_flag']=ata.get('repeat_flag')`）；
② `fireTrigger` 在 `t===13` 分支前后加「目标变体==当前变体且无 repeat_flag ⇒ return false」，`play()` 前加数组池剔除当前值后随机。

---

## 5. 小游戏 type13（参数从动轮）

### 真源语义（`live2ddrag.lua:1179-1223`，`updateTrigger` 每帧）

```lua
elseif slot1 == Live2DPainting.DRAG_WITH_PARAMETER_MOVE then
    if not slot0.l2dIsPlaying then                       -- ★ 播放中整支冻结
        slot5, slot6 = nil
        if slot4 then                                    -- slot4 = actionTrigger.num
            slot5 = math.abs(slot0.parameterValue - slot4)
            slot6 = math.abs(slot4) * 0.1                -- 10% 容差邻域
        end
        if slot4 and slot5 <= slot6 and not slot0.parameterMoveTrigger then
            slot0.parameterMoveTrigger = true            -- ★ 闩锁
            slot0:onEventCallback(EVENT_ACTION_APPLY, ...)      -- 播动作
        else
            if not slot0.moveCheckStep then slot0.moveCheckStep = 10 end
            if slot0.parameterMoveTrigger then
                slot0.parameterMoveTrigger = false
                slot0:setParameterValue(slot0.startValue)   -- ★ 复位
                slot0:setTargetValue(slot0.startValue)
            end
            slot0.moveCheckStep = slot0.moveCheckStep - 1    -- ★ 每 10 帧采样一次
            if slot0.moveCheckStep <= 0 then
                slot0.moveCheckStep = 10
                slot0.lastParameterMove = slot0.parameterMove
                slot0:onEventCallback(EVENT_GET_PARAMETER, {name = slot0.actionTrigger.parameter}, ...)
                if slot0.lastParameterMove and slot0.parameterMove
                   and math.abs(slot0.parameterMove - slot0.lastParameterMove) ~= 0 then
                    slot0:setTargetValue(slot0:fixParameterTargetValue(
                        slot0.parameterTargetValue + slot8 * (slot0.actionTrigger.rate or 0),
                        slot0.range, slot0.rangeAbs, slot0.dragDirect))   -- ★ 差分 × rate 步进
                end
            end
        end
    end
```

⇒ 三个机制：**邻域触发+闩锁** / **复位到 startValue** / **外参差分 × rate 步进（10 帧分频）**。

SIREN 的等价实现在 `src/dragmachine/triggers.js:121-160`，含「`moveCheckStep` 10 帧按 30Hz 折算成秒累计（×dt×30），任意帧率周期恒 1/3s」与「首采样只建基线」。

### 我们的实现：只做了邻域判定，且是「即时化」的

```js
// index.html:11025-11051（fireTrigger 内的 t===13 分支）
if(t===13){
  try{
    const pn=am.parameter, want=(typeof am.num==='number')?am.num:null;
    if(pn && want!==null){
      const _im=(window.__l2ModelRef&&window.__l2ModelRef())||null;
      const _cm=_im&&_im.internalModel&&_im.internalModel.coreModel;
      if(!_cm) return false;
      const _ix=_cm.getParameterIndex(String(pn));
      if(_ix<0) return false;
      const cur=+_cm.getParameterValueByIndex(_ix);
      const tol=Math.abs(want)*0.1;
      if(Math.abs(cur-want)<=tol && am.action && play(am.action)){ ... return true; }
      say(...'偏离'...); return false;
    }
  }catch(e){ say('type=13 判定异常: '+String(e).slice(0,50)); return false; }
}
```

⇒ 已实现：**邻域判定（`|cur-num| <= |num|*0.1`）**，且在 `fireTrigger` 里真实可达（调用链：`onUp:16304 localHit → 16668 fireTrigger(am,name,isDrag)`；另有验收出口 `__l2FireTrigger` L11076-11125 走同一函数体）。

缺的部分（逐条对照真源）：

| 真源机制 | 我们 | 证据 |
|---|---|---|
| 每帧 `updateTrigger` 采样（10 帧分频 = 1/3s） | **无**。只在「点击那一刻」判一次 | 全文件无 type13 的 tick/每帧分支；`stateApply` 里的 type 集合（L12970 `_T_REPEAT=[2,5,7,8,10,13,14,15]`、L13184）是**参数重申（每帧重申 start_value）**，不是 type13 的从动轮 |
| 外参差分 × `rate` 步进 target | **无**。`at.rate` 在数据里存在（`qiye_10` 6 行 `rate:0.4`、`beilaosenlin_2` 1 行 `rate:0.4`；`build_ship_l2d_map.py:445` 的白名单把 `rate` 提到了行顶层，产物实测 **6 行有顶层 `rate`**，另 1 行只在 `at.rate`），但前端**从不读 `rate`** | 全文扫 `rate` 令牌：除 CSS 的 `saturate()` 外，只剩 ① 注释（L9592/11017/11019）② `trigger_rate` 的三处消费（L13837/13848/13873）。**无 `am.rate` / `r.rate` 消费点**；`ACTION_MAP` 建表 L1846-1879 的 `rec` 里也没有 `rate` 字段（只有 `trigger_rate` 经 `at` 透传） |
| 闩锁 `parameterMoveTrigger` + 离开邻域复位到 `startValue` | **无**。判定失败只 `say(...)` 返回 false，不复位 | L11047-11048 |
| 播放中整支冻结（`if not l2dIsPlaying`） | **部分**：`fireTrigger` 的 `ignore_action` 门（L10532）能挡住部分区，但那读的是行的 `ignore_action` 字段，不是 type13 的播放冻结 | `qiye_10` 6 行 type13 的 `ignore_action` 都是 1（map 实测），所以**恰好**被挡住；`beilaosenlin_2` 那行也是 1 |
| 无 `num` 形态（`beilaosenlin_2`）→ 邻域分支恒假、仅剩差分跟随 | 我们的分支 `if(pn && want!==null)` ⇒ `num` 为 null 时整段跳过，落到「其余」兜底 `if(am.action && play(am.action))`；而该行 `action` 也是 null ⇒ 返回 false | L11028 / L11053 |

⇒ 数据侧 7 行：`qiye_10` ×6（`num:1, rate:0.4, action:touch_idleN, param:Paramtouch_idleN`，**外参 `parameter:touch_dragN` 是另一条参数**）+ `beilaosenlin_2` ×1（`num:null, action:null, param:TTB, 外参 TTA`）。

### 判定：**部分实现**

邻域→播动作这一半是**真实现**（不是常量定义），有真实调用链；
从动轮（差分×rate、10 帧采样、闩锁复位、播放冻结）整块没有。
对 `beilaosenlin_2` 那 1 行完全无效；对 `qiye_10` 6 行只剩「参数被拖到 1 附近时点一下能播 touch_idleN」，
缺了「外参 `touch_dragN` 动 → `Paramtouch_idleN` 自己爬」这个从动感。

另注（静态推断，未跑探针）：`kind:'action'` 的 type13 行与 `kind:'drag'` 的 drag 行**共用同一个 `TouchDragN` 区**
（`qiye_10/TouchDrag4`：`drag` 行驱动 `touch_drag4`，`action` 行是 type13）。
按第 2 项的先后顺序，`onDown` 里 `dragForAll(sk.key,'TouchDrag4')` 会命中那条 drag 行
（L2135 只收 `kind==='drag' && param`）⇒ `_pick` 非空 ⇒ `dragDown` 被设置（L15459）；
`onUp` 走到 L16134 `if(dragDown){ ... return; }` 就直接返回，
**到不了** L16304 的 `localHit` → L16668 的 `fireTrigger` ⇒ type13 分支不被执行。
⇒ 这 6 个区的 type13 邻域判定，在「真实点击」路径上应只有 `__l2FireTrigger` 验收出口能触发；
需要在浏览器里用 `__l2FireTrigger('TouchDrag4')` 与真实点击各跑一次做对照确认（本轮只做静态审计，未跑）。

### 修复建议（一句话）

把 type13 从「点击时判一次」改成 `stateApply` 里的每帧步进（分频 1/3s、差分×`at.rate` 步进 target、闩锁+离开邻域回 `start_value`），并在 `ACTION_MAP` 的 `rec` 里补 `rate` 字段（现在只有 `at.rate` 透传、无消费点）。

---

## 6. 小游戏 type15/16（下棋）

### 真源语义

**type15（格子点击，`live2ddrag.lua:1248-1258`）**

```lua
elseif slot1 == Live2DPainting.DRAG_GAME_XIAQI then
    if slot0:checkClickAction() then                 -- ★ 走松开判定链（无 down 配置、无 focus）
        slot0:onEventCallback(Live2DPainting.EVENT_GAME_XIAQI, {
            parameter_value = slot0.parameterValue   -- ★ 载荷用「现值」做空格判定
        }, function (slot0)
            if slot0 and slot0.target then
                uv0:setTargetValue(slot0.target)     -- AI 应手回调写 target
            end
        end)
    end
```

**type16（胜负 → 播结算动作，`live2ddrag.lua:1259-1266`）**

```lua
elseif slot1 == Live2DPainting.DRAG_GAME_XIAQI_RESULT
   and slot0.commonData and slot0.commonData[COMMON_XIAQI_RESULT] ~= nil
   and (slot0.actionTrigger.win == 1 and true or false) == slot0.commonData[COMMON_XIAQI_RESULT] then
    slot0:onEventCallback(EVENT_ACTION_APPLY, nil, function (slot0) ... end)   -- ★ win 与终局结果比对
```

配套：`EVENT_GAME_XIAQI` 的回调消费在 `live2ddrag.lua:536-538`；
AI 应手用 `setTargetValueDelay(-1, 0.2)`（目标立即入账、参数平滑冻结 0.2s，`machine.js` 的 `delayTargetTime` 对位）。
规则细节（八连线终局、满盘平、1s 限频、玩家子数≤AI 才轮到）见 `SIREN/.agent/minigames.md`。

SIREN 落地：`src/dragmachine/xiaqi.js`（`xiaqiCells` / `xiaqiCheckFinish` / `xiaqiSchedule` / `xiaqiClick` + `XIAQI_LINES`）、`triggers.js` 的 `[16]`、`machine.js:177-181 setTargetValueDelay`。

### 我们的实现：**0 命中**

```
grep -c 'xiaqi'  gallery_src/index.html  →  0
grep -c 'XIAQI'  gallery_src/index.html  →  2      ← 两处都是常量注释：
                                                     L9594 "DRAG_GAME_XIAQI = 15/16 小游戏"
                                                     L12933 "elseif type == DRAG_GAME_XIAQI(15) then true"
```

`t===15` / `t===16` 分支：**无**（`Select-String '(type|t)===?(13|15|16)\b'` 只命中 L11025 的 `t===13`）。

`L12933` 那处是 `updateParameterUpdateFlag` 的移植（`_parameterUpdateFlag` 每帧重申的参数类型集合），
**不是小游戏逻辑** —— 它的作用是「type∈{2,5,7,8,10,13,14,15} 时该参数每帧重申 start_value」（L12943 注释），
与小游戏规则无关。这是个容易误判的「同名消费点」，必须区分。

### 数据侧（确认数据到了、只是没人消费）

`inputs/azdata/ship_l2d.json` 实测：

```
type 15 → 9 行（70502225..70502233，TouchDrag14..22，param a1..c3，num/rate/action 全 null）
type 16 → 2 行（70502252 touch_idle6 win=1 / 70502253 touch_idle9 win=0）
```

`Output/gallery_v2/ship_l2d_map.json` 里这 11 行**都在**：

```json
// type15 九行形态
{"draw":"TouchDrag14","kind":"typed","param":"a1","type":15,
 "state_sets":{"touch_idle8":0,"touch_idle10":0},"state_modes":{...},"state_type":1,
 "at":{"index":1,"type":15},"range":[-1,1],"mode":1,"revert":-1}
// type16 两行形态
{"draw":"TouchDrag14","kind":"action","type":16,"fallback_idle":7,
 "at":{"action":"touch_idle6","type":16,"win":1},"action":"touch_idle6", ...}
{"draw":"TouchDrag14","kind":"action","type":16,"fallback_idle":10,
 "at":{"action":"touch_idle9","type":16,"win":0},"action":"touch_idle9", ...}
```

两条断链，都可复现：

1. **type15 九格点不出东西。** `kind:'typed'` 不在 `DRAG_MAP`（只收 `kind==='drag' && param` L2135），
   所以不进 `dragDown`；`ACTION_MAP` 收 `kind==='action'`（L1838 `if(r.kind!=='action') continue;`），
   所以九格也不进 `am`。结果是：九格既不是参数机、也没有 action ⇒ 点击落到
   `L16686-16871` 的 `g`/`fallbackG` 兜底，播不到任何棋步。
   （它们唯一的副作用是 `state_sets` 通道：`_zoneStateFor` L3728-3763 只处理 `state_type===2`，
   而这九行 `state_type:1` ⇒ **连 state_sets 也不生效**。）
2. **type16 不看胜负。** 两行同 draw、都带 `action` ⇒ `actionFor` 的 `_uncond` 轮转（L2001-2013）
   会在 `touch_idle6` / `touch_idle9` 之间**按点击次数交替**，与 `win` 和终局结果无关。
   `at.win` 字段在数据里（map 实测 `{"at":{"action":"touch_idle6","type":16,"win":1}}`），
   前端**从不读** `win`：`build_ship_l2d_map.py` 的两处 `at` 白名单（L445-447 / L479-481）
   只列 `down/focus/target/num/time/rate/parameter/trigger_*/parameter_range`，
   `win` 是靠 `at` 整对象透传侥幸留在数据里的，全文无任何 `\.win` 消费点。

### 判定：**未实现**

`docs/audit_siren_vs_ours_20261130.md` §一 的「⚠️ 待核」可确定为真缺口：
不是「常量定义 37 处」的问题，而是**整个 type15/16 的执行层不存在**——
SIREN 用了 `xiaqi.js` 一个模块 + `machine.js` 的 `setTargetValueDelay` 才撑起来，我们是 0 行。

### 修复建议（一句话）

最小闭环：给 `ACTION_MAP` 加 `at.win` 透传 + 一处 `xiaqiResult` 状态（九格参数值 → 八连线判定），
`TouchDrag14..22` 的点击走「空格→落子→AI 应手 `setTargetValueDelay(-1,0.2)`」，终局用 `win` 匹配 type16 的两条 action。

---

## 总表

| # | 项 | 判定 | 关键行号 | 需不需要改 |
|---|---|---|---|---|
| 1 | 命中区选择（手势分流 / 最上层 / 隐藏不参与） | **部分实现** | 实现：`hitAt` 7728-7765、`dpIndexOf` 7687-7726、`hitAll` 7619-7656、`geomOf` 7442-7545、`localHit` 15063-15065；缺：`isClick` 16297-16302 只用于文案、`hitAt` 无 gesture 参数 | **要改**（补 gesture 分流，约 10 行 + 2 个调用点） |
| 2 | 参数机路径优先于触摸动作 | **已实现** | `onDown` 15277/15285/15376-15462/15474-15488；`onUp` 16041（rel）→16134（drag，`return`）→16229（split，`return`）→16234（state，`return`）→16304 才 `localHit` | 不改（若改 #1 注意保持顺序） |
| 3 | 移除 CubismBreath | **未实现**（反向：条件启用） | `BREATH_CFG` 4912-4918、`applyBreathFor` 4919-4941、调用点 4764 / 4878-4880 / 4946 / 5826；设计理由 4899-4911 | **要改**（产品决策级，建议加开关而非硬改） |
| 4 | idle 变体选择（数组 / repeat_flag / 同变体豁免） | **未实现** | 导出丢数据：`build_ship_l2d_map.py:178-186`；前端 0 命中：`repeat_flag`/`repeatFlag` 全文各 0 次；无豁免：`fireTrigger` 10510-11069、`play` 5504 起；已有的一半：`_idleVariantNo` 4971-4986、`idle_change` 5747-5824 | **要改**（导出+前端两处，10 行数组/1 行 repeat_flag） |
| 5 | 小游戏 type13（参数从动轮） | **部分实现** | 有：`t===13` 11025-11051（邻域判定+播动作）；缺：`rate` 无消费点（导出到行顶层 6 行、`rec` 无字段）、无每帧步进、无闩锁复位；`_T_REPEAT` 12970/13184 是参数重申不是从动轮。另：该分支因 drag 行先 return（16134）在真实点击路径上**疑似不可达** | **要改**（从动轮整块缺失，约 30 行 + `rate` 补进 `rec`） |
| 6 | 小游戏 type15/16 下棋 | **未实现** | `xiaqi` 全文 0 次；`XIAQI` 2 次全是注释（9594 / 12933）；无 `t===15`/`t===16`；数据 9+2 行已在 map（`kind:'typed'` 不进任何表 / type16 两行按轮转交替播） | **要改**（整块新建，SIREN `xiaqi.js` 为参照） |

### 一句话总结

6 项里 **1 项已实现**（#2）、**2 项部分**（#1 缺手势分流、#5 缺从动轮）、
**3 项未实现**（#3 是有意的产品偏离、#4 是导出层先丢数据、#6 是整块空白）。
其中 #4 和 #6 属于「数据到了但没人消费」，#3 属于「知道真源没有、主动加的」，
#1 和 #5 属于「骨架在、缺关键分支」——四类病因不同，修法不能混。
