# ougen_8 分屏可拖 —— 方向性验证（2026-11-30）

> 接 `docs/PLAN_split_unify_20261130.md` §2.4 的方向性疑问：
> 「`Param373` 在权威配置里没有 drag 行 ⇒ 游戏可能不是靠它驱动分屏」。
> 本文给出定向验证结果，供决定是否继续沿 `Param373` 投资。

---

## 一、一句话结论

**`ougen_8` 的分屏参数 `Param373` 在权威配置里没有任何拖拽定义，它是 `idle8` 的固定构图参数（值 9.42），不是可拖参数。**
用户说的"游戏里分屏线能拖"，最可能指 `MoveCamera`（`TouchDrag20`）导致的整幅画面位移，或游戏侧 C++/渲染层实现。

---

## 二、证据

### 2.1 `ougen_8` 的 drag 行只有一个，且不是 Param373

`Output/gallery_v2/ship_l2d_map.json`，`ougen_8` 共 47 行：

```
kind 分布：action 28 / circle 12 / drag 1 / type7 3 / global 3

唯一的 drag 行：
  TouchDrag20 → MoveCamera, range[-1,1], offset_x=200, smooth=100,
                revert=-1, ignore_action=1, drag_direct=0, range_abs=0
```

**`Param373` 完全没有 drag 行。**

### 2.2 `Param373` 是 idle8 的专属构图参数

扫描 `Output/Live2D/ougen_8/motion/*.motion3.json`：**38 个动作驱动 Param373**，其中：

```
idle8  : [0, 9.42, 0, 24, 9.42]   ← 唯一非零（分屏出现）
其余 37 个（home/idle/idle5/idle7/idle9/idle10/...）: [0, 0, 0, N, 0]  ← 全 const 0
```

⇒ 分屏**只在 idle8 状态下出现**，值是写死的 9.42。

### 2.3 实测：Param373 能改变画面（但它不是拖出来的）

页面 `?ship=ougen_8`，先播 `idle8` 让分屏出现，再逐值设 `Param373`：

| 设值 | 读回 | 画面 |
|---|---|---|
| 0 | 0 | BASELINE |
| 5 | 5 | **SAME**（画面未变，分屏未生效区间） |
| 9.42 | 9.42 | **DIFF**（画面变了，分屏生效） |
| 15 | 15 | DIFF |
| 20 | 20 | DIFF |

⇒ 参数**确实能驱动分屏**，但它是被动作曲线写的，不是玩家拖的。

### 2.4 实测：`TouchDrag20`（MoveCamera）在画布外，拖不到

```
TouchDrag20 屏幕位置: x=-231, y=-97   ← 画布（1370×905）外
拖动 8 段后 MoveCamera: 0 -> 0        ← 未被触发
```

⇒ 即便 `MoveCamera` 是合法 drag 行，它的 drawable 也在画布外，
按游戏 C# `GetDragPart` 语义（射线恒过 `Input.mousePosition`，屏幕内坐标）
**游戏里同样点不到它**。

### 2.5 对比：`feiteliekaer_4` 的分屏才是标准拖拽机

```
feiteliekaer_4: TouchDrag28 → touch_drag28, range[-30,30], offset_x=-50
                （真参数机，走通用拖拽链路，可拖）
ougen_8       : 只有 TouchDrag20 → MoveCamera（且画布外）
                Param373 无 drag 行
```

---

## 三、三条可能解释（需用户拍板）

| # | 解释 | 判据 |
|---|---|---|
| A | 游戏里拖的是**整幅画面**（MoveCamera），用户读成"分屏线在动" | 游戏内拖动时，线的位置相对角色是否保持不变 |
| B | 游戏侧分屏是 **C++/渲染层**（Cubism 遮罩或自定义 shader），moc3 只被 Param373 驱动外观 | 若 C# 侧有独立的遮罩控制逻辑（需查 `libil2cpp` 或 `dump.cs`） |
| C | 我们导出的 `ship_l2d_map.json` **漏了 Param373 的 drag 行** | 对照原始 `sharecfg/ship_l2d.lua` 里 403037 的完整条目数 |

**C 已自查完毕，结论：我们没漏行。**

```
原始 sharecfg/ship_l2d.lua 里 ship_skin_id = 403037 的条目数：**47**
我们导出 Output/gallery_v2/ship_l2d_map.json 里 ougen_8：      **47**
⇒ 完全一致，无遗漏
```

且原始条目 `id=40303713` 逐字段核对与我们导出一致：
```lua
draw_able_name = "TouchDrag20"
parameter      = "MoveCamera"
offset_x       = 200, smooth = 100, revert = -1, limit_time = 1
ignore_action  = 1, ignore_react = 1, drag_direct = 0
```
⇒ **C 排除**。剩下 A（拖的是整幅画面）或 B（游戏侧渲染层实现）两种解释。

---

## 四、建议

**在 C 自查清楚之前，不要投入「把 Param373 迁到通用拖拽机」的实现工作** ——
那可能是在实现一条游戏里根本不存在的通道。

优先级建议：
1. **先查 C**（我们是否漏了 drag 行）—— 成本最低，一次 SQL/JSON 对照
2. 若确认没漏，再问用户解释 A/B 哪个对
3. 只有在确认「游戏真的能拖 Param373」之后，才做迁移

---

## 五、附带确认（已跑通）

- 页面环境正常：`?ship=ougen_8` + `__l2ShipParamOk === true`
- `idle8` 播放后 `Param373 = 9.42`（分屏出现）
- `splitHitAt` 在闭包内，不可从外部直接调（探针需走真实鼠标路径）
