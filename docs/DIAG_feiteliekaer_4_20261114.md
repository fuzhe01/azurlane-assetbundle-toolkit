# feiteliekaer_4 的问题诊断（2026-11-14）

> 用户报 4 件事。本文件只记录**已查实的事实**与**尚不确定的部分**，不猜。
> 数据来源：`inputs/azdata/ship_l2d.json`（skin_id **403143**，107 行）、
> `Output/gallery_v2/ship_l2d_map.json`、`Output/Live2D/feiteliekaer_4/feiteliekaer_4.model3.json`、
> 页面出口实测（`__l2CoreRef` / `__l2Rows` / `__l2ActionFor`）。

---

## ① TD20/21 点击无效（游戏里会播 main_* 之类）

### 已查实的数据
`TouchDrag20` 有**两行**（同一个 draw 名）：

```json
// 行 A：id=40314320  kind=global
{ "draw":"TouchDrag20", "parameter":"", "action_trigger":"",
  "relation_parameter":{"list":[{"name":"touch_drag44","type":101},
                               {"name":"touch_drag45","type":102}]},
  "mode":2, "offset_x":50, "offset_y":25, "range":[-1,1],
  "revert":100, "ignore_action":1, "limit_time":0.1 }

// 行 B：id=40314394  kind=action
{ "draw":"TouchDrag20", "parameter":"empty",
  "action_trigger":{"action":"touch_drag20","num":1,"time":0.3,"type":1},
  "mode":2, "offset_x":-50, "offset_y":25, "range":[0,1],
  "revert":1, "ignore_action":1, "limit_time":0.1, "drag_direct":1 }
```

`touch_drag21` 同构（`num:1, time:0.3, type:1`）。

### 关键事实
- `type=1` = `DRAG_TIME_ACTION`，真源要求「**按住 + 参数接近 num + 持续 time 秒**」
- `action="touch_drag20"` 是**单字符串**，`model3.json` 里该组只有 **1 个 motion**
- ⇒ 「游戏里随机播 main_*」**不可能来自这个 action 字段**（它不是数组、组内也只有 1 条）

### 因此「随机播 main_*」另有来源，候选（未验证）
1. **动作播完的回落**：`action_trigger_active` 为空 ⇒ 走兜底回落，可能随机挑待机组
2. `listener_data` / `relation` 联动到别的参数，由别行触发
3. 用户看到的其实是**另一个区**被点中（几何重叠导致命中别的 draw）

⇒ **需实测**：在页面里按住 TD20 位置 0.3s 以上，看 `__l2FireTrigger` 返回什么、播了哪个组。

---

## ② 某些动作第一次播有残影、状态不对

### 已实测（`probe_f4_issues.py` B 段，逐 drawable opacity）
```
[first]  播放前 opacity 非 0 的 drawable：421 / 1651
         播放后变化：97
[second] 播放前 opacity 非 0 的 drawable：423 / 1651
         播放后变化：99
```
**关键差异样例**（同一 drawable，两次播放前读数不同）：
```
drawable 1113:  first 前 = 0.4518   second 前 = 0.3408
drawable 1114:  first 前 = 0.2018   second 前 = 0.4092
drawable 1115:  first 前 = (未变)    second 前 = 0.1592
drawable  89  :  first 前 = 0.9383   second 前 = 0.9947
```
⇒ **首播前的状态与二播前不同** ⇒ 用户说的「第一次播状态不对/残影」**是真的**，有数据支撑。

### 但「是不是满好感度状态」尚无判据
- `ship_l2d.json` 里没有「好感度」字段
- 满好感度影响的是**动作组解锁**与**台词池**，不是参数初值
- 需确认：游戏里首次进入秘书舰时，是否有个「初始化」流程把某些参数设成非 moc3 默认值

---

## ③ idle17 的分屏线

### 已查实
- `feiteliekaer_4`（skin 403143）**`offset_circle` 全部为空**（0 行）
- `parts_data` 只有 1 行：`TouchDrag28` / `{parts:[-30,0,30]}`（3 档，像旋钮不像分屏）
- mocon 参数 478 个，无 split/panel/window/curtain 等字眼
- `ship_l2d.json` **没有任何行**引用 `Param75` / `ParamBox` / `ParamBox2` / `FG` / `GL`

### 参数影响实测（改 min↔max 后统计变化的 drawable）
```
param          opacityΔ  vertexΔ
Param75            0        788   ← 最大，影响 788 个 drawable 的顶点
ParamBox2          0         15
FG                 0         10
Param228           0         10
Param234           0          7
Param26            4         68
ParamBox           0          1
GL / l2d_hx / Param226 / Param229 / Param37   各 1
```
⇒ **分屏最可能由 `Param75`（顶点）+ `ParamBox2`** 驱动，但它们**不被 `ship_l2d` 配置驱动**
⇒ 说明分屏是 **moc3 内部机制 / 或由其它未导出字段驱动**，我们目前**没有接线**

### 与用户描述吻合
「必须缩小画面才能看到分屏出的右面画面」⇒ 分屏把画面推到视口外
⇒ 需要**先实现分屏参数驱动**，再谈「拖动分屏线」

---

## ④ 用户找不到 TouchDrag26/27/30-35

### 已查实
它们**在数据里存在**（各 1 行，`kind=circle`），但：
```json
{ "draw":"TouchDrag26", "parameter":"empty",
  "action_trigger":{"circle":true,"target":5,"type":2},
  "offset_x":0, "offset_y":0, "range":[0,5], "revert":-1 }
```
- `parameter="empty"` ⇒ 无参数可推
- 无 `action` ⇒ 无动作可播
- 无 `relation` ⇒ 无联动
- `circle:true` + `target` 有值 ⇒ 真源把它当**圆盘**，但缺载体

⇒ 页面 `dragForAll`（要求 param 非空）与 `relRowsForDraw`（要求 relation）**都不索引它们**
⇒ 用户界面里「找不到」是因为它们**没有任何行为**，可能连热区都不显示

---

## 全库范围（`enum_dead_areas.py`，3900 行）
```
A1 有 action/action_list                2939
A2 有 relation_parameter                  26
A3 有 param + offset（拖动型）             856
B1 有 type 但无 action/param/relation      68   ← feiteliekaer_4 的 8 个属此类
C  全字段皆空                              11   （draw 名都是空串，不是真区）
```

---

## 下一步（建议顺序，需用户确认优先级）
1. **实测 TD20/21**：按住 0.3s 看 `__l2FireTrigger` 返回值与播放组 —— 判定「点了没反应」是
   `type=1` 的按住门槛没达到，还是根本没命中
2. **首播残影**：对比「页面刷新后首播」与「切走再切回后首播」的 drawable opacity 基线，
   定位是 `_writeDefaults` / `saveParameters` / 初始 pins 哪一环没清干净
3. **分屏线**：先确认 `Param75`/`ParamBox2` 在游戏里由什么驱动（可能在 C# 侧或其它 lua），
   再决定是否接线
4. **B1 的 68 行**：逐类型（type=2 circle / type=12）核对真源是否本就无行为


---

## 🔴🔴 2026-11-14 重大更正：TD20/21 的真实身份 + 一个真缺陷已修

### 用户澄清
> "TD20/21 是之前说的初始 idle 点击空白处播放 main_* 的机制，我搞错了，TD20/21 相当于空白处"

⇒ 我之前把它们当「普通判定区无反应」分析，方向错了。它们是**数据上落在空白区域的残留行**，
   真正的机制是 `mainlive2dpainting.lua:214-234` 的 `OnClick` **else 分支**（与 `ship_l2d` 无关）。

### 真源完整链条（4 个文件，逐层挖到底）
```lua
-- ① mainlive2dpainting.lua:214-234  OnClick
if GetTouchPart() > 0 then
    slot1 = GetTouchEvent(...)[random]        -- 点中触区
else
    slot1 = GetIdleEvents()[random]           -- ★ 点空白 ⇒ 随机
end
if slot1 then TriggerEvent(slot1) end

-- ② mainbasepainting.lua:455-459  GetIdleEvents
return filterAssistantEvents(GetShipMainEvents(skinId, 0), skinId, 0)

-- ③ assistantinfo.lua:111-125  GetShipMainEvents ⇒ main_1 .. main_N
-- ④ shipwordhelper.lua:313-331  GetMainSceneWordCnt ⇒ N = split(main,"|") 段数 + 好感度额外词条
-- ⑤ assistantinfo.lua:411-426  filterAssistantEvents ⇒ main_N 的 N <= N 才保留
```

### ✅ 好消息：机制**早已实现**
`index.html:14404-14456` 的 `if(!name){ ... }` 分支就是它的实现，且注释里的公式
（`N = #split(main,"|") + count(main_extra ≤ intimacy)`）与真源一致。

### ❌ 但它恒不生效 —— 真缺陷已定位并修复

**根因**（`GetTouchPart()` 实现错）：旧实现只看「三个触摸部位 drawable 是否**可见**」，**完全不看点击坐标**：
```js
for(let i=0;i<arr.length;i++){
  const di=core.getDrawableIndex(arr[i]);
  if(di>=0){
    if(core.getDrawableDynamicFlagIsVisible(di)) return i+1;   // ← 恒真
  }
}
```
实测 `feiteliekaer_4`：画布**任意位置**（左上/正中/右下）`__l2GetTouchPart()` 都返回 **1**
⇒ 空白分支的 `if(_isTouchPart) return;` **必然 return**
⇒ **点空白永远播不出 main_***（而 `__l2IdleAutoDiag().pool` 明明是 `["main_2","main_1","main_3"]`）

真源 `GetTouchPart()` 是 C# 侧、按**当前鼠标位置**与 `TouchParts` 做命中，未命中返回 0。

**修复**（`index.html` `GetTouchPart`）：
- 新增 `let _lastPointer`，在 `onDown` / `onMove` / `onUp` 更新
- `GetTouchPart()` 改为 `localHit(_lastPointer.x,_lastPointer.y)` → 命中名 ∈
  `{TouchSpecial,TouchHead,TouchBody}` ⇒ 返回 1-based 下标，否则 0
- 出口 `window.__l2SetPointer(x,y)` 供探针设置指针
- 无指针坐标时退回旧行为（向后兼容）

### 验证（`scripts/diag/verify_touchpart_negctl.py`）
```
① 阳性：6 个空白点 → 全部播 main_1/main_2（且出现 ≥2 种 ⇒ 随机有效）      PASS
② 阴性A：真实动作区不得播 main_*                                        N/A（该模型无可测动作区）
③ 阴性B：GetTouchPart 空白=0 / 正中=1（有区分）                          PASS
④ 阴性C：__l2SetPointer 设空白 → GetTouchPart=0                        PASS
---- FAIL 0 ｜ N/A 1 ----
```
纵向扫描（x=正中）：
```
y= 60/122/200/668/746 → main_1/main_3（空白 → main_*）   ✅
y=434（正中）          → touch_special（部位 TouchSpecial）✅ 阴性对照正确
```
既有回归 `verify_blank_main.py`：6 个非 idle 动作**0 个**被误切到 main_N ✅

### ⚠️ 一个非缺陷（测试坐标踩到画廊 UI）
`y=808`（画布底部）点不动 —— 实测事件目标是 **`l2AreasBtn`**（画廊自己的"显示判定区"按钮），
`onUp` 收不到事件。这是**画廊 UI 遮挡**，不是真源行为差异。
⇒ 验收采样已避开 `y>0.92`。
