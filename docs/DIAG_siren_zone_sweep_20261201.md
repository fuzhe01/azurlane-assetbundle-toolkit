# SIREN 画布内 zone 命中实测（2026-12-01）

> 目的：验证「SIREN 里能拖 touch_drag20」这个前提是否成立。

## 实测方法（scripts/diag/siren_zone_sweep.py）

1. CDP 连 SIREN（先开静态页再 navigate 的 workaround）
2. 通过 Vue `__vueParentComponent` 链拿 `ctx`，选中 `ougen_8`
3. 劫持 `ctx.orch.onDown`，记录每次实际被调用的 zone
4. 在画布内 8×8 = **64 个点**派发真实 `pointerdown` / `pointerup`

## 结果（决定性）

```
派发点数: 64        onDown 触发数: 13

命中的 zone 统计:
  touch_drag11   3 次
  touch_drag15   2 次
  touch_idle14   2 次
  touch_idle7    2 次
  touch_idle20   2 次
  touch_drag16   1 次
  touch_idle1    1 次

touch_drag20 是否被命中: False      ← ★ 64 点全覆盖，一次都没命中
```

## 结论

**在 SIREN 里，画布上根本点不到 `touch_drag20`。**

这与前面的静态数据完全一致：
- `touch_drag20` 的 drawable（idx 817）屏幕 bbox x=[-22223, -22144]，画布仅 1250 宽
- 全部参数归 moc 默认后仍出画（`canBring817InView=0`）
- `meshHitTest` 是纯几何判定 ⇒ 画布内任何点都不可能命中它

⇒ 用户看到的 **「drag20 : MoveCamera」是 SIREN HUD 的提示标签文字**（hints/labels 层展示
"区名 : 参数名"），**不代表该 zone 在画布上可点**。

## 那"分屏线可拖"到底是什么

三种可能，需用户澄清操作细节：
1. **拖的是 `touch_drag11`**（实测命中最多，3 次）——查它的参数是 `ShowStar`，
   与分屏无关，但如果它驱动的参数恰好影响画面构图，视觉上可能像"分屏在动"
2. **拖的是整幅画面**（SIREN 的 HUD 有 offX/offY 平移，或 MoveCamera 被曲线驱动）
3. **用户看的是 HUD 文字而非实际操作**——即"分屏线可拖"这个结论来自读 HUD，不是拖成功

## 下一步需要的证据（用户 10 秒可给）

在 SIREN 里拖分屏线时，请确认：
- **手指/鼠标按在画布的哪个位置**（角色身上？画面边缘？）
- 拖的时候**画面发生了什么**（线在动？还是整个画面在平移？）

或者：如果 SIREN HUD 有"交互点"面板，看**拖动瞬间哪个 zone 从暗变亮**（那就是真正被命中的）。

## 已排除
- ❌ touch_drag20 在 SIREN 画布内可命中（64 点 sweep 0 命中）
- ❌ 取景能让 817 进画布（canBring817InView=0）
- ❌ hints 采样能找到 817 的落脚点（4 顶点全出画，12×12 采样 0 命中）
