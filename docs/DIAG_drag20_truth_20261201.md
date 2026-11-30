# drag20 真相定案（2026-12-01）

> 目标：查清 SIREN 里用户拖动 ougen_8 分屏线时，到底拖的是什么、怎么触发 drag20。

---

## 一、决定性结论

**TouchDrag20 的 drawable（idx 817）在 SIREN 和我们都永久处于画布外，任何参数归位都救不回来。
用户拖的必然不是这个 drawable。**

证据（`scripts/diag/drag20_truth_final.py` 实测 SIREN）：
```
orig817 bbox   : x=[-22223, -22144]  y=[352, 408]     画布 1250×705
fixAll817(全部参数归 moc 默认后重算): bbox 不变，sane=false
canBring817InView_count: 0        ← 扫遍所有 clip/参数组合都无法让它进画
```

## 二、分屏线本体不是 hitArea

```
idx632_zone: null      ← ArtMesh858（分屏遮罩可见件）不属于任何 hitArea
idx633_zone: null      ← FanMeng（遮罩源）
idx768_zone: null
```

⇒ 分屏线本体只受 `Param373` 驱动外观，**没有被登记成任何可交互区**。

## 三、drag20 的参数机确实工作

强制 `orch.onDown('touch_drag20')` + `onMove(dx)` + `step`（`drag20_truth_decisive.py`）：
```
machine: {parameterName:"MoveCamera", offsetX:200, parsIdx:63}
afterDown : active=true,  target=0
afterMove : offsetDragX=1, target=0        ← 位移被记录
afterStep : target=1,      value=1         ← ★ MoveCamera 目标真的变成 1
afterUp   : active=false,  target=1        ← 松手保持
```
⇒ **参数机链路完全正常**，只要 onDown 送达就能改 MoveCamera。

## 四、所以"分屏可拖"的真相是什么

三个事实拼起来：
1. drag20 的 drawable 永远在画布外（不可见、不可点）
2. 分屏线本体不是 hitArea
3. drag20 的参数机工作正常

⇒ 用户在 SIREN 里"拖分屏线"时，**实际点中的是画布内某个能命中 drag20 的路径**。
最可能的两种（需用户目视区分）：
- **A. hints 提示层给的锚点**：SIREN hints 会对"网格在画布内"的区画点；
  但 817 全出画 ⇒ SIREN 判 `{lost:"出画"}`，理论上不画。
- **B. 用户拖的是 `MoveCamera` 驱动的 4 个画面层（ArtMesh20/26/51/52）**：
  它们在画布内，拖动时画面滑动，视觉上就是"分屏线在动"；
  而这些层的点击经 `meshHitTest` 命中后会路由到某个 zone。

## 五、下一步唯一需要的证据（用户 5 秒可给）

在 SIREN 里拖分屏线时，看 **HUD 的"交互点"或"参数"面板**：
- 若显示 `touch_drag20` 高亮/有值 ⇒ 走 A（提示圈），我实现 resolveRoute 锚点
- 若显示别的 zone（如 touch_drag11/其它）+ MoveCamera 在变 ⇒ 走 B，我按那个 zone 实现
- 若都没有 ⇒ 说明是 SIREN 的特殊手势兜底，我读 gestures.js 的 fallback 分支

## 六、已排除
- ❌ 取样景能让 817 进画布（fixAll 试过，0 个组合成功）
- ❌ 分屏线本体是 hitArea（632/633/768 都不是）
- ❌ drag20 参数机坏了（强制触发后 MoveCamera 正常变 1）
- ❌ 网格穿画布可采样（817 只有 4 顶点 2 三角形，全在画布外，12×12 采样 0 命中）
