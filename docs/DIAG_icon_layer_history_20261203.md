# 交互提示层（l2dui 光球/框）实现细节回溯（2026-12-03）

> 用户指出：`feiteliekaer_4` 的 91 个光球确实对应游戏里「可选择开关的互动提示」，
> 是近几年部分高级 Live2D 才有的功能。我们的画廊"实现了但实现细节和效果完全不对"。
> 用户会补发之前的对话记录；本文先把 git 历史里的原始取证链整理清楚。

## 一、完整取证链（git 历史）

| 提交 | 内容 | 关键结论 |
|---|---|---|
| `bf61c96` | 发现 `ship_l2d_tips`（62 皮肤 / 2148 drawable）此前完全未实现 | 真源三件套：数据 `sharecfg/ship_l2d_tips.lua` + 开关 `Live2dConst.l2d_bound_open`(默认 false) + 渲染 `view/ship/l2dboundsui.lua`(30fps) + 包围盒 `live2d.lua:1308 GetDragBounds` |
| `596f988` | 初版实现：**PIXI Graphics 画框**，按 icon 分组颜色区分 | 真源里玩家点的是**框**不是像素；`#l2TipsBtn` **默认关**（与真源 l2d_bound_open=false 一致）；有 `anim_white`/`idle_black` 显隐 |
| `082da2f` | P0 改成光球图标，只画可见区 | 错误1 出屏区钳到边缘 24px 挤一堆（应隐藏）；错误2 漏 ppu(152.29) 与 stage→canvas 缩放，图标挤在原点 |
| `3d5f64a` | P0-3 取消可见性过滤 | 真源机器分区不按透明度跳过（隐藏但可触发）；「挂 91 显示 3」是真实分布 |

## 二、真源语义（从当初的记录逐字整理）

```
sharecfg/ship_l2d_tips.lua（62 皮肤有交互提示）
  pg.base.ship_l2d_tips[<skinId>] = {
    tips_icon   = { {icon="l2dui", drawable={...}}, {icon="l2dui_6", drawable={...}}, ... }
    tips_offset = { {drawable={...}, offset={0,0}} }
    tips_scale  = { {drawable={...}, scale={1,1,1}} }
    idle_black_list = { {idle={..}, drawable={..}} }   -- 待机隐藏
    anim_white_list = { {white_list={..}, drawable={..}} } -- 播动作仍显示
  }
消费链 view/ship/l2dboundsui.lua（30fps）
  SetData(bounds, skinId)
  step(): for each bound → MeshRenderer.bounds → 屏幕矩形 → 一个可点击 UI 框
          setUIVisible(条件)
          框内图标 = getDragBoundUI(drawableName) 按 tips_icon 分组
          图标位置 = GetOffset(drawableName)  按 tips_offset
          图标缩放 = GetScale(drawableName)   按 tips_scale
```

**5 种图标分类**：`l2dui`(1989) / `l2dui_5`(73) / `l2dui_6`(54) / `l2dui_2`(24) / `l2dui_3`(8)
（`l2dui_6` 是分屏线专用 —— TouchDrag28）

## 三、当前实现与真源的差距（"细节和效果完全不对"的具体点位）

| 真源 | 当前实现 | 差距 |
|---|---|---|
| 开关 `l2d_bound_open` 默认 **false** | 默认开启（玩家一进来就看到 91 个光球） | ❌ 默认行为相反 |
| 玩家点的是**带 EventTrigger 的可点击框** | 光球 `pointer-events:none`，只是视觉提示 | ❌ 点击语义丢失 |
| 5 种图标分类（不同交互类型用不同图标） | 全部用 `A1.png` 同一种光球 | ❌ 分类语义丢失 |
| `tips_offset` / `tips_scale` 决定位置大小 | 提取了数据但**未应用**，用 drawable 顶点中心 | ❌ 位置/大小不对 |
| `idle_black_list` / `anim_white_list` 控制显隐 | 数据里 feiteliekaer_4 这两项为空，但代码里实现是否完整待查 | ⚠️ 需核 |
| 图标资源 `ui/l2dui*` | 当时未导出，现用 `l2dui/*.png` | ⚠️ 贴图来源可能不同 |
| 覆盖层 30fps Timer | `requestAnimationFrame` | ✅ 等价 |
| 出屏区：游戏里点不到 ⇒ 隐藏 | P0 后按"有交互配置就不看可见性"显示 | ⚠️ 需与用户确认 |

## 四、实测当前状态（feiteliekaer_4）

```
__l2IconCount = 91      ← icon_of 有 91 条
#l2icons 子元素 = 91
当前可见光球 = 5        ← 画布内可见的
img src = A1.png        ← 全是同一种
```

用户截图里看到的光球 = 这套东西。

## 五、下一步（等用户补发对话记录后）

1. 对照用户之前的对话记录，补上本文遗漏的实现细节
2. 按差距表逐项确认哪些要修（默认开关、分类图标、offset/scale、可点击性）
3. 每项按「真源 → 最小改动 + 开关 → 阴阳判据 → 用户目视 → 文档提交」执行
