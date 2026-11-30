# 分屏线拖动参数追踪（用户实测 ParamAngleY 线索，2026-11-30）

## 用户实测
在 SIREN 里拖动 ougen_8 分屏线时，观察到 `ParamAngleY` 变化，其它参数变化太快看不清。

## 决定性否证：ParamAngleY 是鼠标跟随，不是分屏参数

`ougen_8` 的 l2d 数据里有 3 条 `react_pos` 全局行：

```
kind=global  param=ParamAngleX    react_pos_x=10   range=[-10,10]
kind=global  param=ParamAngleY    react_pos_y=10   range=[-10,10]   ← 用户看到的
kind=global  param=ParamEyeBallX  react_pos_x=1    range=[-0.5,0.5]
```

**真源语义**：`react_pos_y=10` = 参数随鼠标 Y 位置连续变化（updateReactValue）。
两边数据完全一致（SIREN l2d.json 与我们的 ship_l2d_map.json 逐字段相同）。

**实测判据（我们网页端，同数据）**：
```
初始（未移鼠标）:          ParamAngleX=0     ParamAngleY=0
鼠标移到 (500,200) 不按下: ParamAngleX=-7.06 ParamAngleY=11.06
鼠标移到 (500,600) 不按下: ParamAngleX=-7.06 ParamAngleY=11.06   ← 无变化
鼠标移到 (800,600) 不按下: ParamAngleX=-7.06 ParamAngleY=11.06   ← 无变化
```

⇒ **只要鼠标一移动 ParamAngleY 就跳到跟随值，与"是否拖动分屏线"无关**。
⇒ 用户在拖分时看到它变化，是**鼠标跟随的副产品**，不是分屏机制。

## 现在的方向

分屏线真正拖动的候选仍只有 `MoveCamera`（唯一 drag 行，range[-1,1]，offset_x=200），
但它的 drawable（TouchDrag20）在画布外，按 SIREN 的 `meshHitTest`（必须命中 drawable）
在画布内点不到。

## 下一步（唯一可靠的判据）

需要抓 **SIREN 拖动分屏线时"除鼠标跟随三参数外"到底哪个参数在变**：
- SIREN HUD 有参数面板（`l2d/hud/paramGrid.js` + `hud/index.js`），
  里面有参数读数；用 CDP 打开 SIREN 页面后逐个采样即可。
- 若除 ParamAngleX/Y/EyeBallX 外没有别的参数变 ⇒ 分屏线在 SIREN 里也不是"拖参数"，
  纯粹是视觉上随 MoveCamera/曲线变化。
- 若有别的参数变 ⇒ 那个才是真凶，按它的 drag 行补实现。

**关键**：这次只读参数读数，不再猜、不再给单模型打补丁。
