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
