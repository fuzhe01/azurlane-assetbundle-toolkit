# ougen_8 分屏完整机制（用户 SIREN 实测 + 数据推导，2026-11-30）

## 用户实测（决定性）
1. SIREN 拖动分屏线的判定区 = **drag20**，对应参数 = **MoveCamera**（HUD 截图确认）
2. 拖动时 ParamAngleY 变化（已否证：那是全局鼠标跟随 `react_pos_y=10`，与分屏无关）
3. **拖动时左右画面本身会移动，保证角色头部/关键部位始终在画面中**

## 数据层完整链路（两边一致，已全部核对）

```
TouchDrag20 (drag20)
  parameter = MoveCamera, range=[-1,1], offset_x=200, smooth=100
  → 拖它驱动 MoveCamera

MoveCamera 关联的 drawables（param_drawables.json）：
  ArtMesh20(13) / ArtMesh26(19) / ArtMesh51(39) / ArtMesh52(40)
  → 这 4 个是"左右画面层"，moc3 里 MoveCamera 的 keyform 让它们位移
  → 效果：两侧画面在分屏线后滑动，关键部位保持可见

Param373（分屏线遮罩参数）：
  idle8 里恒 9.42（固定构图值），驱动 ArtMesh858(632) / FanMeng(633) / TouchDrag20(817)
  → 分屏线位置固定，只有画面内容在它后面滑动
```

**⇒ 完整机制 = 固定分屏线（Param373） + 拖动 MoveCamera 让 4 个画面层滑动**
**⇒ 用户看到的"分屏线可拖"= 拖 drag20 改 MoveCamera，画面内容跟着动**

## 我们的错误与修正方向

| 阶段 | 做法 | 为什么错 |
|---|---|---|
| 初版 | 拖分屏线改 Param373 | Param373 是固定构图值，无 drag 行 |
| 二版（已撤回 §605） | 画布任意处改 MoveCamera，移动整个模型 mdl.x/y | SIREN 必须命中 draw20；且 MoveCamera 不是移动整个模型，是驱动 4 个画面层 |
| 正确做法 | **命中 TouchDrag20 drawable → 写 MoveCamera 参数 → 让 moc3 自己驱动画面层** | 与 SIREN 逐字一致 |

## 待验证（唯一卡点）

`TouchDrag20` 的 drawable 顶点在我们取景下算到画布外（x≈-24700），
而 SIREN 取景用 `live2d_offset=[85,0,0,59.6]` + `mainui_shift` 摆模型，
TouchDrag20 在 SIREN 里可命中。

**两边模型/数据完全一致，唯一差异是取景**：
- SIREN：`camera.js:84-91` 用 live2d_offset + mainui_shift 定位模型
- 我们：16:9 虚拟画布 + `_forceFull` 特判，`ship_l2d_shift.json` 的 dx=-145 默认未正确应用

⇒ **修复取景让 TouchDrag20 落进画布，是整个分屏机制的最后一块拼图。**

## 下一步（按优先级）
1. 对齐 SIREN `camera.js` 的取景（应用 live2d_offset + mainui_shift），让 TouchDrag20 可命中
2. 命中 drag20 后写 MoveCamera 参数（不移动 mdl.position），让 moc3 驱动画面层
3. 判据：拖 drag20 → MoveCamera 变化 + 画面左右内容滑动 + 头部保持可见

## 已排除
- ❌ Param373 可拖（无 drag 行，固定值）
- ❌ 画布任意处拖（SIREN 必须命中 drawable）
- ❌ MoveCamera 移动整个模型（它只驱动 4 个画面层）
- ❌ ParamAngleY 是分屏参数（全局鼠标跟随）
