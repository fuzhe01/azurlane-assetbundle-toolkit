# 重大发现：交互提示层（`ship_l2d_tips` + `L2dBoundsUI`）完全未实现

> **2026-11-14**，用户要求「再查一遍有没有可以借鉴的碧蓝航线 live2d 互动画廊」，
> 查外部项目时看到 [碧蓝航线 WIKI 的「Live2D交互提示」条目](https://wiki.biligame.com/blhx/Live2D%E4%BA%A4%E4%BA%92%E6%8F%90%E7%A4%BA)
> （2026-11-05 更新），据此回真源查证，发现**一整套此前完全没实现的机制**。

---

## 一、这是什么（游戏里的可见行为）

WIKI 原文：
> 以 Live2D 换装的角色作为秘书舰时，会在游戏主界面左侧「JUUs动态」图标下方显示 🔎 图标
> （放大镜内含 L2D 字样）。点击 🔎 图标后，**会在 Live2D 的交互触点显示数字**，
> 点击不同数字即可进入不同的交互模式。
>
> 2026年10月22日已对点击操作和拖拽操作进行区分。
> **拖拽操作的图标为 `<<<○>>>`**，闪烁频次稍快；**点击操作的图标为 `❘ı❘○❘ı❘`**，闪烁频次稍慢。

共 **61 款换装**（wiki 口径）有交互提示。

---

## 二、真源实现（逐层核过）

### 2.1 数据表 `sharecfg/ship_l2d_tips.lua`（9475 行）
```lua
pg.ship_l2d_tips.all = { 302291, 206023, 901073, ... }      -- 62 个皮肤 id

pg.base.ship_l2d_tips[<skinId>] = {
    id = <skinId>,
    tips_icon = {                                            -- ★ 图标分组
        { icon = "l2dui",   drawable = { "TouchDrag1", ... } },        -- 点击类
        { icon = "l2dui_2", drawable = { "TouchDrag11","TouchDrag12",
                                         "TouchDrag20","TouchDrag21" } },
        { icon = "l2dui_6", drawable = { "TouchDrag28" } },            -- 分屏线！
    },
    tips_offset = { { drawable = {...}, offset = {0, 0} } },  -- 图标位置偏移
    tips_scale  = { { drawable = {...}, scale  = {1,1,1} } }, -- 图标缩放
    idle_black_list = { { idle = {..}, drawable = {..} } },   -- 待机时隐藏谁
    anim_white_list = { { white_list = {..}, drawable = {..} } }, -- 播动作时仍显示谁
}
```

**实测规模**
```
all 列表         62 个皮肤
实际条目         62 个（与 all 完全一致）
被提示 drawable  2148 个（去重前）
图标类型         l2dui(59) · l2dui_5(34) · l2dui_6(28) · l2dui_2(13) · l2dui_3(5)
默认图标         pg.gameset.l2d_tips_default_icon = "L2DUI"
```

### 2.2 开关 `Live2dConst.l2d_bound_open`
```lua
-- view/ship/live2dconst.lua:2
slot0.l2d_bound_open = false            -- 默认关闭，玩家手动开

-- view/newmain/btn/mainl2dboundbtn.lua
OnClick:
    Live2dConst.l2d_bound_open = not tobool(Live2dConst.l2d_bound_open)
    FlushL2d()
    ShowTips(i18n(l2d_bound_open and "l2d_tip_on" or "l2d_tip_off"))
    -- gametip: "Live2D交互提示已开启" / "...已关闭"

FlushL2d:                               -- ★ 显示条件
    local isL2D   = GetAssistantStatus(旗舰) == STATE_L2D
    local l2dIds  = skinConfig.ship_l2d_id
    if pg.ship_l2d_tips[skinConfig.id] and isL2D
       and l2dIds and #l2dIds > 0 then
        setActive(btn, true)
        setActive(btn.on,  not l2d_bound_open)    -- 按钮的 on/off 两个状态
        setActive(btn.off,     l2d_bound_open)
    else
        l2d_bound_open = false                    -- 不满足条件强制关
        setActive(btn, false)
    end
```

### 2.3 渲染 `view/ship/l2dboundsui.lua`（298 行）
```lua
Ctor:  Timer.New(step, 0.0333, -1)      -- ★ 30fps 定时器
       defaultIcon = pg.gameset.l2d_tips_default_icon.description

SetData(bounds, skinId):
    _tipConfig = pg.ship_l2d_tips[skinId]
    _tipOffset = _tipConfig.tips_offset
    _tipsScale = _tipConfig.tips_scale
    _tipsIdleBlackList = _tipConfig.idle_black_list
    _tipsAnimWhiteList = _tipConfig.anim_white_list
    createDrags()

step():                                 -- 每 33ms
    for each bound in _bounds:
        MeshRenderer.bounds  →  屏幕矩形
        可见性判定：
          · !visible                        → 隐藏
          · isPlaying 且不在 anim_white_list → 隐藏
          · 非播放 且 在 idle_black_list     → 隐藏
          · 在屏幕外                         → 隐藏
        框位置 = 包围盒中心，size = 包围盒尺寸 - 10px
    -- 每个框都有 EventTriggerListener（L126）⇒ **框本身可点**

createDrags():
    for each bound:
        Instantiate(bounds_tpl); GetOrAddComponent(EventTriggerListener)
        getDragBoundUI(bound.name, cb)     -- 按 tips_icon 分组选图标
        cb: anchoredPosition = GetOffset(name)   -- tips_offset
            localScale       = GetScale(name)    -- tips_scale
            setText(框内 Text, drawable 名)      -- 默认隐藏

getDragBoundUI(name, cb):
    icon = defaultIcon                     -- "l2dui"
    for group in tips_icon:
        if name in group.drawable then icon = group.icon end
    PoolMgr:GetPrefab("ui/" .. icon, cb)
```

### 2.4 包围盒来源 `live2d.lua:1308 GetDragBounds`
```lua
GetDragBounds():
    if not dragRenders or empty then
        dragRenders = {}
        for each drag in drags:
            if liveCom:GetDrawablePart(drag.drawAbleName) then
                drag:IsTouchAble()
                dragRenders.insert(GetComponent(?, MeshRenderer))
            end
    return dragRenders
```
⇒ **每个可拖 drawable 的 Unity `MeshRenderer`**，其 `.bounds` 是实时世界坐标包围盒。

---

## 三、这推翻了此前的两个判定

### 3.1 `TouchDrag26/27/30-35` 不是「无载体」
此前记录（`check_f4_selfheal.py` 输出）：
```
touchdrag26    kind=circle  type=2    param=None     ★ 无载体
...
④ TD26/27/30-35       8/8 无载体（与数据一致 = 非缺陷）
```
**真相**：它们在 `ship_l2d_tips[403143]` 的 `tips_icon` 分组里**全部存在**（逐个核过）。
它们确实**没有 action/param**（点了不播动作），但**是交互提示的锚点** ——
游戏会在这里显示一个框 + 图标。

⇒ 「无载体」应改为「**无动作载体，但有提示锚点**」。

### 3.2 `TouchDrag28`（分屏线）有专属图标
```
tips_icon: { icon = "l2dui_6", drawable = { "TouchDrag28" } }
```
它是该皮肤 **唯一** 使用 `l2dui_6` 的 drawable ⇒ 分屏线在游戏里是**独立的一类交互**，
有专属图标。这与我们实现的「拖动分屏线」吻合，但**我们没给任何视觉提示**。

---

## 四、与当前画廊的根本架构差异

| | 游戏 | 当前画廊 |
|---|---|---|
| 交互入口 | **每个可交互 drawable 上一个可点击 UI 框** | 点画面 → hit test 反查命中了哪个 drawable |
| 提示 | 框 + 图标（按 `tips_icon` 分组），30fps 跟随模型 | **无** |
| 位置 | 该 drawable 的 `MeshRenderer.bounds`（实时） | 无 |
| 开关 | 🔎 按钮，`l2d_bound_open`，默认关 | 无 |
| 玩家知道点哪 | 知道（有框有图标） | **不知道**（只能乱点） |

**这就是「点了没反应 / 不知道点哪」体验问题的根源**：不是命中判错，
而是**缺少引导层**。

---

## 五、已产出

```
scripts/build_ship_l2d_tips.py      -- 从 lua 提取 → JSON
Output/gallery_v2/ship_l2d_tips.json -- 62 皮肤 / 2148 drawable / 159.2 KB
```

JSON 结构：
```json
{
  "all": [302291, 206023, ...],
  "ships": {
    "403143": {
      "tips_icon": [
        {"icon": "l2dui",   "drawable": ["TouchDrag1", ...]},
        {"icon": "l2dui_2", "drawable": ["TouchDrag11", ...]},
        {"icon": "l2dui_6", "drawable": ["TouchDrag28"]}
      ],
      "tips_offset": [{"drawable": [...], "offset": [0, 0]}],
      "tips_scale":  [{"drawable": [...], "scale":  [...]}],
      "idle_black_list": [...],
      "anim_white_list": [...]
    }
  }
}
```

---

## 六、若要实现（工作量评估）

### 必需（核心价值）
| 步骤 | 内容 | 难度 |
|---|---|---|
| 1 | 加载 `ship_l2d_tips.json`，按当前皮肤取配置 | 小 |
| 2 | 对每个被提示的 drawable，取其实时包围盒 | **中**（`getDrawableVertexPositions` → 屏幕矩形） |
| 3 | 画框 + 图标（按 `tips_icon` 分组），30fps 跟随 | 中 |
| 4 | 框可点击 ⇒ 触发该 drawable 的交互（复用现有 onUp 逻辑） | 小 |
| 5 | 开关按钮（默认关，与真源一致） | 小 |

### 可选（细节保真）
| 步骤 | 内容 | 难度 |
|---|---|---|
| 6 | `tips_offset` / `tips_scale` 应用 | 小 |
| 7 | `idle_black_list` / `anim_white_list` 显示条件 | 小 |
| 8 | 图标资源（`ui/l2dui*` 在 UI 包里，需单独导出） | **中**（要解 UI AssetBundle） |

### 关键风险
**步骤 8 的图标资源**：`PoolMgr:GetPrefab("ui/" .. icon)` 从 UI 包加载。
若 UI 包没导出，只能用 CSS 画简易图标（数字/圆点），视觉与原版不同但**功能等价**。

---

## 七、其它可借鉴的项目（本轮顺带看到）

| 项目 | 性质 | 可借鉴点 |
|---|---|---|
| [bungaku-moe/Azure-Gravure](https://github.com/bungaku-moe/Azure-Gravure) | **Unity 工程**（Cubism SDK 5-r.4，2025-06 更新）| 官方 SDK 用法；但非网页，直接借鉴有限 |
| [kka-aris/newAzurLane-L2DViewer](https://github.com/kka-aris/newAzurLane-L2DViewer) | PixiJS + Cubism Core | 动画状态切换；**未见交互提示实现** |
| [nuke777/AzurLaneL2DViewer](https://github.com/nuke777/AzurLaneL2DViewer) | 2019-2020 老项目 | 太老，无新机制（用户已明确跳过）| 
| [ArtHub 网页查看器](https://talors1225.github.io/arthub-viewer-web/) | 网页 | 提及「点击、拖动、长按热点」，但站点访问 404，无法核实实现 |

**结论：外部项目没有可直接抄的「交互提示」实现**，但真源本身已经给了完整规格，
按上面 6 步自建即可。


---

## 八、附：同轮扫出的第二张表 `ship_skin_newmainui_shift`（已实现）

系统扫 `sharecfg` 634 个文件，内容含 `l2d`/`live2d` 的共 **10 个**：

| 表 | 状态 |
|---|---|
| `ship_l2d.lua` | 已处理（核心交互配置）|
| **`ship_l2d_tips.lua`** | **G-15，本轮发现** |
| **`ship_skin_newmainui_shift.lua`** | **本轮发现并已实现** |
| `character_voice.lua` | 已处理（`l2d_action`）|
| `l2dhx.lua` | 已核对：26 白名单 = 26 目录，**零差异**，无需动作 |
| `gametip.lua` | 无需动作（提示文案）|
| `gameset.lua` | `l2d_tips_default_icon="L2DUI"`（供 G-15 用）|
| `settings_other_template.lua` | `LIVE2D_STATUS_SAVE`：代码 `GetInt(...,1)` **默认 1=开启**，我们已实现的持久化正确 |
| `pay_data_display.lua` / `activity_template.lua` | 不相关（礼包/活动）|

### `l2d_shift` 的真实语义（第一版我理解错了）

真源 `mainpaintingshift.lua` 里是 **9 元素扁平数组**，不是每名字一个 4 元组：
```lua
meshImageShift = Vector3(slot1[1], slot1[2], 0)
l2dShift       = Vector3(slot1[3], slot1[4], 0)   -- ★ L2D x,y
spineShift     = Vector3(slot1[5], slot1[6], 0)
scale          = Vector3(slot1[7], slot1[7], 1)
l2dScale       = Vector3(slot1[8], slot1[8], 1)   -- ★ L2D 缩放
spineScale     = Vector3(slot1[9], slot1[9], 1)
```
而 `newmainmellowtheme.lua:107 GetConfigShift` 拼这个 9 元数组时用的是**差值**：
```lua
l2d x = l2d_shift[1] - skin_shift[1]
l2d y = l2d_shift[2] - skin_shift[2]
l2dScale = l2d_shift[4]
```
消费点 `mainlive2dpainting.lua:176/185`：`live2dContainer.localPosition = l2dShift`
⇒ **直接当 UI 像素偏移**。

**按差值口径重算，影响面从 55 涨到 176 / 236**（dx 165 · dy 48 · scale 5）。

### 已实现（`gallery_src/index.html`）
```js
// apply() 内部**实时**求值（不能提到外面做闭包常量，否则消融/切皮肤都不生效）
const apply=()=>{
  const sh=shiftOf(sk.key);
  const shS=(sh&&isFinite(sh.scale)&&sh.scale>0)? sh.scale : 1;
  const shDx=(sh&&isFinite(sh.dx))? sh.dx : 0;
  const shDy=(sh&&isFinite(sh.dy))? sh.dy : 0;
  const k=baseK*shS*z; mdl.scale.set(k);
  mdl.x=wrap.clientWidth/2-fx*k+ox+shDx*shS;
  mdl.y=wrap.clientHeight/2-fy*k+oy-shDy*shS; };   // Unity y 向上 ⇒ dy 取反
```

### 消融对照（决定性）
新增测试出口 `window.__l2RefitNow()`（只重算取景、不改视口，
否则 refit 抖动会污染对照 —— 实测会让默认模型假性偏移 28.4px）。

```
feiteliekaer_4  shift={dx:380.8}   开 x=410.49   关 x=29.69   差 **380.80** ← 精确等于 dx
aerbien_3       shift=null         开=关=157.05                 ← 不受影响
ankeleiqi_2     shift=null         开=关=52.06                  ← 不受影响
```

⇒ **`feiteliekaer_4` 此前在画廊里一直偏 380 像素**（用户反复测的正是它）。
`aerbien_3` 是默认值 —— 这就是为什么只测 `aerbien_3` 时看不出问题。

### 产出
```
scripts/build_l2d_shift.py            → Output/gallery_v2/ship_l2d_shift.json (78.0 KB)
  by_model: 176 个模型（非默认才入表，省体积）
```


---

## 九、已实现：交互提示层（2026-11-14 16:20）

### 数据
```
scripts/build_ship_l2d_tips.py            → 解析 lua
Output/gallery_v2/ship_l2d_tips.json      → 239.0 KB
   all:      62 皮肤
   ships:    { <skinId>: { tips_icon, tips_offset, tips_scale,
                           idle_black_list, anim_white_list } }
   by_model: { <模型名>: { icon_of: {drawable→icon}, offset, scale,
                           idle_black, anim_white } }   ← 前端按 sk.key 直接查
```

### 实现（`gallery_src/index.html`）
```
复用 drawAreas 的坐标系（toStage / inView），数据换成 tips 表：
  tipsG = new PIXI.Graphics()（挂 app.stage）
  setInterval(33ms) 更新（真源 Timer 0.0333s 同频）
  每个 tips drawable：
     getDrawableVertexPositions → 模型坐标包围盒
     toStage → stage 像素矩形
     屏幕外 / opacity<=0.01 → 跳过（真源 l2dboundsui.lua:89 同款）
     颜色按 icon 分组：l2dui 蓝 / l2dui_2 橙 / l2dui_3 绿 / l2dui_5 红 / l2dui_6 紫
  显示条件（真源 :83-91）：
     播动作时 ⇒ 只显示 anim_white 里点名的
     待机时   ⇒ 隐藏 idle_black 里点名的
开关按钮 `#l2TipsBtn`（默认关，与 `Live2dConst.l2d_bound_open=false` 一致）
```

### 两个实现坑（都栽过）
```
① `playing` 判据不能自算 `!idleSet.has(cg)`
   —— 实测 `idleSet` 只含基础组 `idle`，不含 `idle17` 这类变体组
   ⇒ 待机被误判成"播动作" ⇒ 全部走 anim_white 过滤 ⇒ **一个框都不画**
   ✅ 必须用产品自己的 `isPlayingNonIdle(cg)`

② 框数少不代表坏
   实测 `feiteliekaer_4` 91 个 tips drawable 里：
     opacity<=0.01 (不可见)  20 个
     画布外                   70 个（如 TouchDrag1 在 y=-35779，画布上方 3.5 万像素）
     视口内                    1 个
   ⇒ 这是**真源设计**：`TouchDragN` 多为换装按钮，挂在会动的道具上，
     静止态停在画布外，播对应动作才进画面（`index.html:7892` 早有同款注释）。
```

### 实测
```
feiteliekaer_4   tips 91 个 / 图标 [l2dui, l2dui_2, l2dui_6]
  idle      → 5 个框
  idle17    → 1 个框          ← 不同待机组显示不同（视口内差异）
  播 touch_drag1 → 0 个框     ← anim_white 为空 ⇒ 播动作时全隐藏（真源行为）

gangyishawa_3    tips 41 / 图标 [l2dui]，视口内 2 个
  当前在播 login → 0 个框     ← 同上
weiyan_6         tips 无配置  ← 该皮肤 ship_l2d_id 为空（与 G-10 结论一致）
```

全库 `anim_white` 非空仅 **7/62**，`idle_black` 非空 **13/62**
⇒ 绝大多数皮肤在播动作时提示全部隐藏，这是真源口径，不是 bug。

### 未做（明确记录）
```
· 图标资源 `ui/l2dui*`：在 UI AssetBundle 里，未导出 ⇒ 现在用颜色+描边区分
  （功能等价：能看见「哪里能点」，视觉与原版不同）
· tips_offset / tips_scale 已提取进 JSON，但渲染层暂未应用（当前轴对齐包围盒够用）
· 框本身不可点击 —— 真源框带 EventTriggerListener，点了触发对应交互。
  本页仍走「点画面 → hit test」，功能上等价（点框区域也会命中同一 drawable）
```

### 出口
```
window.__l2TipsToggle()  切换
window.__l2TipsSet(on)   显式开关
window.__l2TipsCount()   当前画出的框数
window.__l2TipsConf()    当前皮肤的 tips 摘要
window.L2D_TIPS          整表只读
```


---

## 十、🔴 `l2d_shift` 应用**已回滚为默认关闭**（2026-11-14 16:30）

### 触发回滚的实测
启用后 `feiteliekaer_4`（`dx=380.8`）的 `TouchDrag28` stage 坐标变成：
```
x: 1109 .. 1432        视口宽仅 1049
⇒ 整个分屏线被推出视口 ⇒ 拖动回归 0/0
```

### 根因：单位语义没搞对
```
真源  live2dContainer.localPosition = l2dShift     -- Canvas 单位
      Canvas 由 CanvasScaler 换算到屏幕（referenceResolution × scaleFactor）
本页  没有等价的 scaler；模型已经被 contentBox + fit 居中，
      再按 1:1 像素加 380 ⇒ **重复偏移**
```
⇒ 要先确认 `CanvasScaler.referenceResolution` 才能正确换算。
在此之前不能启用 —— 引入回归比缺功能更糟。

### 当前状态
```
数据:   ship_l2d_shift.json 已提取（236 皮肤，by_model 176 个）
代码:   shiftOf() 默认返回 null；需显式 window.__l2ShiftOn=1 才生效
        （保留 __l2ShiftOff 做消融对照）
回归:   分屏线 -30 → -27.983 恢复正常
tips:   不受影响（idle 下 5 个框）
```

### 顺带修掉的小 bug
`__l2TipsCount()` 在 `__l2TipsSet(0)` 后仍返回上次的计数（判据读到陈旧值）。
⇒ 关闭时同时 `_tipsLastN=0`。实测 `开=5 关=0 PASS`。

### 待确认（下次做 shift 前必须先解决）
```
1. CanvasScaler 的 referenceResolution 是多少？
   —— 搜 `CanvasScaler` / `referenceResolution` 在真源 UI 初始化里
2. referenceMatch 是 width / height / expand / shrink？（决定 scaleFactor 算法）
3. 本页的 wrap 尺寸与游戏画布的对应关系
4. 换算公式应该是 shift_px = shift * scaleFactor，而不是 shift 直接用
```


---

## 十一、`l2d_shift` 单位换算查清（2026-11-14 17:10）

### 真源换算链（完整打通）

```lua
-- mgr/fix/camerafixmgr.lua:6-11
targetRatio = 1.7777777777777777        -- ★ 游戏强制 16:9

-- mgr/fix/camerafixmgr.lua:118-148
默认参考分辨率 = 1920 × 1080
sw = 屏幕宽 / refW,  sh = 屏幕高 / refH
MatchWidthOrHeight: scaleFactor = 2^(log2(sw) + (log2(sh)-log2(sw)) × match)
Shrink:             scaleFactor = max(sw, sh)
其他(Expand):        scaleFactor = min(sw, sh)

-- view/newmain/view/mainpaintingview.lua:8
MESH_POSITION_X_OFFSET = 145

-- view/newmain/theme/newmainmellowtheme.lua:89-104 GetPaintingOffset
有配置: MainPaintingShift.New(GetConfigShift(skin), Vector3(-145, ...))
无配置: MainPaintingShift.New({ -145, -10,    -- mesh x,y
                                  145,   0,    -- ★ l2d x,y 默认 +145
                                  145,   0,    -- spine x,y
                                    1,   1, 1 })

-- view/newmain/theme/mainpaintingshift.lua:4-10
meshImageShift = Vector3(slot1[1], slot1[2], 0) + slot2   -- ★ slot2 只影响 mesh
l2dShift       = Vector3(slot1[3], slot1[4], 0)           -- ★ l2d 不受 slot2 影响

-- view/newmain/view/painting/mainlive2dpainting.lua:176/185
live2dContainer.localPosition = l2dShift
```

### feiteliekaer_4 的实算
```
l2d_shift  = [190.4, 0, 0, 1.0]
skin_shift = [-190.4, 0, 0, 1.0]
GetConfigShift → slot1[3] = 190.4 - (-190.4) = 380.8      ← l2d x
默认（无配置）              = 145

⇒ 该皮肤比常规右移 380.8 - 145 = 235.8（1920 画布单位）
```

### 换算到本页视口
```
视口 1049 × 779（比例 1.347，**不是 16:9**）
scaleFactor（16:9 基准）= 1049 / 1920 = 0.546
shift_px = 380.8 × 0.546 = **208 像素**
```

### 为什么启用后分屏线消失 —— 决定性数据
```
当前（不加 shift）：m.x=29.7, s=0.10473
TouchDrag28 顶点在 x=1023..1043，视口宽 1049 ⇒ **恰好在右边缘、部分可见**
扫描命中 189 点，拖动可用（-30 → -27.983）

加 shift 208：x = 1231..1251 ⇒ **完全出画、一点都看不到**
```

### 结论：这是**构图取舍**，不是 bug
```
游戏（1920×1080 画布）：模型 fit 后约 95% 宽 = 1832px，
                        l2d x=380.8 ⇒ 右边缘 2256 > 1920 ⇒ **右侧切掉约 17%**
                        ⇒ 游戏里分屏线也在画面右边缘外，
                          玩家需要先「平移画面」（mainbasepainting 有 EnableOrDisableMove）

本页（1049×779）：模型 fit 后 990px，l2d x=0（居中）
                  ⇒ 分屏线在 1023/1049，**勉强可见**
                  ⇒ 比游戏「更好用」，但与游戏构图不一致
```

### 最终决定
**保持默认关闭**，理由：
1. 启用后分屏线完全不可见，用户会认为"又坏了"（而它其实与游戏一致）
2. 本页已有 `ox/oy` 平移（鼠标拖画面），理论上开启后平移即可 ——
   但这增加操作步骤，且用户不一定知道要这么做
3. 数据已提取完备，随时可开

**开关**
```js
window.__l2ShiftOn = 1; location.reload();   // 启用
window.__l2ShiftOff = 1;                     // 消融对照
```

### 若要「真正同构」（将来）
必须把 fit 基准从「内容框」改成「16:9 虚拟画布」，并给画面加 letterbox：
```
1. 视口内取 16:9 子矩形（letterbox/pillarbox）
2. 模型按 1920×1080 基准 fit 该子矩形
3. 应用 shift（此时 1:1 对应，不需额外比例）
4. 结果：构图与游戏完全一致，但分屏线同样在边缘外
```
**这是架构级改动（影响 264 个模型），不建议在「可见问题未清零」前做。**


---

## 十二、★ 同构模式实现完成（2026-11-14 18:40）

### 实现（三处）
```js
// ① 16:9 虚拟画布取景（真源 camerafixmgr.lua:6 targetRatio=1.7777）
const CANVAS_AR = 16/9, CANVAS_W = 1920;
const subRect=()=>{
  if(window.__l2Canvas16x9===0) return {w:cw,h:ch,ox:0,oy:0,ar:false};   // 消融
  let w=cw,h=ch;
  if(cw/ch > CANVAS_AR) w = ch*CANVAS_AR; else h = cw/CANVAS_AR;         // letterbox
  return {w,h,ox:(cw-w)/2,oy:(ch-h)/2,ar:true};
};

// ② fit 到子矩形（不是整个视口）
function refit(preserve){
  const sr=subRect();
  baseK = Math.min(sr.w/fw, sr.h/fh);
  ...
}

// ③ shift 按 1920 基准换算
const apply=()=>{
  const sr=subRect(), k=baseK*shS*z;
  const _sp = sr.ar? (sr.w/CANVAS_W) : 1;
  mdl.x = sr.ox + sr.w/2 - fx*k + ox + shDx*shS*_sp;
  mdl.y = sr.oy + sr.h/2 - fy*k + oy - shDy*shS*_sp;
};
```

### 验证（全部读载荷）
```
取景      视口 1049×779 → 子矩形 1049×590.1 (16:9=1.778) 上下黑边各 94.5
shift 消融 开 x=260.39 / 关 x=52.34 ⇒ 差 208.05
          期望 380.8 × 1049/1920 = 208.1                        ✅ 精确
分屏线    可点坐标 **2100 个**（旧 fit 下只有 189）
          位置 x=927..945（视口 1049，**在视口内**且更好点）
拖动      -30 → -26.47，松手 +0.5s/+2.0s/+4.0s 全部 -26.47      ✅ 保持
```

**意外收获**：改成 16:9 取景后，模型整体缩小（`s` 0.10473 → 0.09994），
shift 加上去**反而正好**——分屏线落在视口内、可点坐标从 189 涨到 2100。
之前「shift 会把分屏线推出视口」的结论只在**旧 fit（铺满视口）**下成立。

### 第四个同类缺陷（本轮同构中一并发现）
```
`window.__l2DragTarget` 是 **window 级**（跨模型共享），
而参数名在模型间大量重复（`touch_dragN`）。
不清 ⇒ 上一模型拖动后的目标值带进新模型 ⇒ 新模型一进去就是「上次那个位置」。
`_initOvHold` 是 renderLive2D 内的、每次重建所以自动重置；只有这张表要显式清。

修：renderLive2D 开头 `window.__l2DragTarget = Object.create(null)`。
验证：注入 1 条 → 切模型 → 0 条（已清空）✅
```

### 判据脚本适配 16:9（两处）
```
verify_touchpart_negctl.py
  ① probe 点改用 `__l2SubRect()` 的子矩形（原来是整视口比例，`h*0.85` 落在下黑边）
  ② `localHit` 裸变量改成能工作的 `__l2LocalHitAll`（裸的那个是闭包，页面不可见 ⇒ 恒 null）
  ⇒ FAIL 0 恢复
```

### 保底开关
```
window.__l2Canvas16x9 = 0   → 回到旧的「铺满视口」
window.__l2ShiftOn    = 0   → 只关 shift，保留 16:9 取景
window.__l2SubRect()        → 读当前子矩形
```

### 最终回归
```
保持性 H1/H2/H3            3/0 PASS
点空白                     FAIL 0
传输层                     11/0
分屏线                     1/2（阴性 1/1）
部署                       6/6 同 inode
```


---

## 十三、构图偏移口径的三次迭代（2026-11-14 19:40）

用户反馈：「画面在画布上的位置不对，画面应该左移」。

### 三版公式
| 版本 | 公式 | `feiteliekaer_4` | 视口效果 | 结论 |
|---|---|---|---|---|
| ① | `l2d_shift[0] - skin_shift[0]` | 380.8 | 右移 **208px** | ❌ 用户报偏右 |
| ② | `l2d_shift[0] - 145` | 45.4 | 右移 25px | 基准错（145 不是居中）|
| ③ **定稿** | `l2d_shift[0]` | **190.4** | 右移 **104px** | 当前 |

### 为什么 ③ 才对
```
l2d_shift[0] 的分布（236 皮肤）：
  0.0    → 185 个（78%）
  145.0  → **0 个**（没有皮肤等于无配置的默认值）
  其余    → 分散个别值
⇒ **0 才是「居中」**，145 只是「无配置时那次布局用的值」，不能当基准去减。
```

### 消融验证（精确）
```
shift 开 x=156.36 / 关 x=52.34 ⇒ 差 104.02
期望 190.4 × 1049/1920 = 104.0                              ✅
```

### 同轮的另一处改动：fit 基准
原本想改成「按模型画布（`natW×natH`）fit，而不是内容框」——理由是
`contentBox()` 只在加载时算一次，播动作后内容分布变了而 `fx/fy/fw/fh` 不重算。

**实测：`baseK` 几乎没变**（0.09994 前后一致），因为对这两个模型
内容框≈画布框。**所以这处改动没解决偏右问题**，但保留（基准更稳定，不随动作漂移）：
```
window.__l2FitByContent = 1   ⇒ 回到旧的「按内容框 fit」
```

### 踩到的坑（TDZ 类，第 N 次）
`cux`/`cuy`/`ppu` 是 **`contentBox()` 的局部变量**（L2769-2770），
在函数外引用 ⇒ `ReferenceError` ⇒ **页面整段脚本中断、`__l2Roots` 变 undefined**，
表现为「模型根本不加载」而不是「报个错继续」。
（正确写法：`cux*ppu === im.width === natW`，直接用外层的 `natW/natH`。）

第二次踩：替换时旧块残留 12 行 ⇒ `Identifier 'fw' has already been declared`。
⇒ **整块替换后必须立刻跑 `check_html_js_syntax.py`**（脚本正本这次抓到了）。

### 自动判据的局限（写下来防再试）
试过用「角色本体包围盒中心」和「按面积加权重心」两种自动判据定位偏差：
```
feiteliekaer_4  包围盒 [358,-48,1738,859] 中心偏右 523
aerbien_3       包围盒 [-282,-702,2545,1589] 高 2291（画布仅 590）
加权重心        feiteliekaer_4 最大件是 ArtMesh643（装饰件）
                aerbien_3      最大件是 MB_blackbgjuxing（黑色背景矩形）
```
⇒ **背景板、装饰件、离群 quad 都会污染重心/包围盒**，
  这类构图判断**只能靠人眼看**，自动指标不可作为判据。

### 微调出口（让用户定值，不靠猜）
```js
window.__l2ShiftBias = -100;   // 像素，正=右；默认 0
window.__l2RefitNow();         // 立即生效
```
实测：`bias=0 → x=156.36`、`bias=-104 → 52.36`、`bias=-190 → 6.36`。


---

## 十四、两个用户报的问题及修法（2026-11-14 20:10）

### 问题 1：`feiteliekaer_4` 分屏线松手后被定死无法再拖

**根因（不是回弹）**
```
touch_drag28: offset_x=-50, range=[-30,30]
鼠标拖 150px ⇒ 只改 ~3 个参数单位
⇒ 屏幕上线只移动 ~54px，而鼠标在 150px 外
⇒ 松手后原位置**几何上已不再命中该区**
   实测：起点 1117 拖到 967 松手，967 处 __l2LocalHitAll 返回空
⇒ 视觉上就是「定死」
```

**为什么不能直接改命中优先级**
```
重合检测（本轮实测）：touchdrag28 命中区 x=822..1047，
附近有 **TouchIdle20 224 个点重合**
⇒ 正是 2026-11-02 用户裁定取消 COSTUME_DRAG 的理由
```

**修法（两步，都不抢点击）**
```
① 恢复一条 COSTUME_DRAG 配置：feiteliekaer_4 / touch_drag28 / band=18
② `hitAt` 里加**几何落空才兜底**：
   有几何命中 → 一律优先几何（TouchIdle20 不受影响）
   几何完全落空 → 用 __splitHitAt 的 band 判定兜底 → 能抓回分屏线
   命名：__splitHitAt 返回的是**参数名**，用 KEY2ROWS_CACHE 反查 drawable 名
```

**验证（`scripts/diag/verify_split_follow.py`）**
```
F2 可反复拖  连续 2 次成功 2/2   ← 核心
F3 松手保持  松手 -27.835 → 2s 后 -27.835
F1/F4        N/A（跟手模式默认关，走游戏原生 offset_x 手感）
通过 2 / 失败 0 / N/A 2
```

**顺带修的隐藏缺陷（严重）**
```
splitScreenX / splitCalib / splitMove 里的 `cux`/`cuy`/`ppu` **是未定义的外层标识符**
（它们是 contentBox() 的局部变量）⇒ 抛 ReferenceError（被 catch 吞）
⇒ `splitScreenX` 恒 null ⇒ `splitHitAt` 恒 null ⇒ `splitDown` 恒 null
⇒ **分屏线专用路径（跟手 + 界限夹取）从来没生效过**
```
已在三处补局部定义。修完后 `__splitHitAt` 才第一次能返回非 null。

**跟手模式（`__l2SplitFollow=1`）实测不准，默认关**
```
鼠标 1027 → 线跑到 727（差 300），值从 -30 跳到 18.875
原因：遮罩几何随参数值变化，绝对反解不可靠
⇒ 保留但默认关；手感仍走真源 offset_x（与游戏一致）
```

### 问题 2：`ougen_8` 要「正好被画布边缘覆盖」

**实测数据**
```
内容框 = [0,0,8000,4610]（= 整个模型画布）
FIT_PAD=1.06 ⇒ 屏幕 41..1008 / 111..668（左右各 41、上下各 16）gap={l:41,r:41,t:16,b:16}
FIT_PAD=1.00 ⇒ 屏幕 13..1036 / 94..685                gap={l:13,r:13,t:0,b:0}  ★
```

**修法**：`FIT_PAD` 改为可配，默认 **1.0**（用户要求贴边）。
左右各 13px 是宽高比造成的（内容 8000×4610 比例 1.736，画布 1049×590 比例 1.778），
高度限制导致左右留白 —— 这是「正好填满」能达到的最优。

`window.__l2FitPad = 1.06` 可实时回旧行为。

### 最终回归
```
分屏线 follow  2/0（N/A 2）
保持性 H1/H2/H3 3/0
点空白         FAIL 0
```


---

## 十五、「交互提示层」已撤回（2026-11-14 20:50，用户裁定）

### 撤回的决定性数据（一行对比就能看出来）
```
model3.json 的 HitAreas（drawAreas 的数据源） = 103 个
  ['TouchHead', 'TouchBody', 'TouchSpecial', 'TouchDrag1'..'TouchDrag50' ...]

[ship_l2d_tips.lua]（drawTips 的数据源）      =  91 个
  ['TouchDrag1'..'TouchDrag50' ...]

交集          = 91   ← 本表的 91 个**全部**在 HitAreas 里
只在 HitAreas = 12   ← TouchHead / TouchBody / TouchSpecial / TouchDrag29,38-44,48 …
只在本表      =  0
```

**⇒ `drawTips` 是 `drawAreas` 的严格子集。**

### 为什么它没有独立价值
```
drawAreas ← model3.json 的 HitAreas      「点这算不算命中」
drawTips  ← ship_l2d_tips（运营表）        「命中后显示什么图标」

两者指向**同一批 drawable**。drawTips 唯一能新增的是「图标分组」
（l2dui 点击类 / l2dui_5 拖拽类 / l2dui_6 …），
但那必须配合 `ui/l2dui*` 资源 —— 资源在 UI AssetBundle 里未导出，
我用颜色代替 ⇒ **唯一差异也失效** ⇒ 纯重复。
```

### 关于「TouchHead/Body/Special 没显示」
```
它们在 HitAreas 里（drawAreas 会画）
它们**不在** ship_l2d_tips 里（drawTips 不画）
```
**设计如此**：这三个是角色本体部位，玩家看得见，不需要提示图标；
tips 只管「换装道具按钮」（那批 `TouchDragN`，静止态停在画布外几万像素处）。

**与好感度无关**：`affection/favor/intimacy/好感/亲密度/mood` 在表里**各出现 0 次**。

### 已删除（-106 行）
```
· #l2TipsBtn（HTML 按钮）
· tipsG / TIP_COL / tipConf / drawTips / setTips / setInterval(33ms)
· window.__l2TipsToggle / __l2TipsSet / __l2TipsCount / __l2TipsConf
· loadL2dTips() 加载器 + 预热调用 + renderLive2D 里的 await
```
**保留**：
```
· scripts/build_ship_l2d_tips.py + ship_l2d_tips.json（数据资产；将来若导出 ui/l2dui* 可复用，脚本头已标注「链接已撤回」）
· docs/ 本篇（调查记录）
```

### 删除后验证
```
零残留引用（12 个标识符全查，0 命中）
语法 5/5 内联块通过
页面：rows=function / tipsBtn=false / areasBtn=true / models=1
      tipsOut=undefined / areasOut=function / hitUse=**103**（与 model3.json 一致）
点「判定区」按钮 → 正常
回归：保持性 3/0 · 点空白 FAIL 0 · 分屏线 2/0
```

### 教训（写下来）
```
「真源里有」≠「画廊需要」。
本次取证链每一步都对（WIKI → 数据表 → L2dBoundsUI → 62 皮肤），
但**没先问「它解决什么问题、画廊是否已有等价物」** ⇒ 做了一个重复功能。

而这个对比（91 ⊂ 103）**一行就能算**，如果放在实现之前，本功能不会被写出来。
⇒ 新增任何「可视化/提示」类功能前，必须先与已有图层做集合对比。
