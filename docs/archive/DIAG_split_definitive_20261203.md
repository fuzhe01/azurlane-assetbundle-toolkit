# 分屏线机制彻底定案（2026-12-03）——之前的结论全部推翻

## 一、根本错误：窗口不可见导致 rAF 节流

我此前所有关于分屏/drag20/MoveCamera 的"否定结论"，**根因是同一个仪器故障**：

```
document.hidden = true
visibilityState = hidden
2 秒内 requestAnimationFrame 只跑 1 次（正常 360+ 次）
```

SIREN 的拖动参数机 `machineStep.step()` 挂在 rAF 上。
窗口不可见 ⇒ rAF 被浏览器节流 ⇒ **step 不执行** ⇒
`offsetDragX` 累加了但永远落不到 `parameterTargetValue` ⇒ 一切拖动实验看起来"无效"。

修法：Win32 `ShowWindow(SW_RESTORE)` + `SetForegroundWindow` 把 Edge 窗口置前，
之后 `hidden=false`、2 秒 rAF=361，拖动立刻生效。

## 二、真正机制（全链路已验证）

### 2.1 Param373 是"分屏线位置"参数

```
p373=0    → 分屏线 bbox x=[1314,1649]（画布 1028 宽，画面外右）
p373=5    → x=[823,1159]
p373=9.42 → x=[389,725]     ← idle8 的值，居中
p373=15   → x=[-162,173]
p373=20   → x=[-657,-321]（画面外左）
```

⇒ `Param373` 直接决定分屏线的水平位置。
**idle8 的曲线是 const 9.42** ⇒ 播 idle8 时分屏线固定在画面中央。

### 2.2 TouchDrag20 与分屏线完全重合

| Param373 | 分屏线 ArtMesh858 | TouchDrag20 (idx 817) |
|---|---|---|
| 0 | x=[1314,1649] | x=[1323,1646] |
| 5 | x=[823,1159] | x=[831,1154] |
| **9.42** | **x=[389,725]** | **x=[397,719]** |
| 15 | x=[-162,173] | x=[-155,168] |

⇒ **TouchDrag20 就是分屏线的判定区**（同位置、同尺寸的窄条）。
它随 Param373 一起移动，误差 <10px。

### 2.3 idle8 状态下 drag20 可命中（此前测出 0 是仪器故障）

Param373=9.42 时，对 drag20 做 33×33 画布采样三角形点测：
```
hitCount = 80        ← 可命中
命中点示例: [418,375] [450,375] [482,375] [514,375] ...
```

**此前测出 hitCount=0，是因为当时 Param373 不是 9.42**（播的是 idle，Param373=0）。
drag20 在 Param373=0 时位于画布外右侧，自然 0 命中。

### 2.4 完整拖动链路（真实拖拽实测通过）

在 SIREN 里以 CDP 原生鼠标事件在 (558,483) 按下并横向拖 150px：

```
归零:   active=false  offsetDragX=0     target=0  value=0
down:   active=true   offsetDragX=0     target=0  value=0    ← 机器启动
move ×6:active=true   offsetDragX=1.401 target=1  value=1    ← ★ 值真的变了
up:     active=false  offsetDragX=1.401 target=1  value=1
```

计算核对：拖 150px × dragScale(1.8677) ÷ offset_x(200) = 1.40
→ 夹到 range[-1,1] = 1 ✓ 与实测完全吻合。

**⇒「SIREN 分屏线可拖」= 在分屏线上按下 → 命中 TouchDrag20 → 拖动静默改 MoveCamera。**

## 三、配置层本来就一致

```
TouchDrag20 entry: { parameter: "MoveCamera", range: [-1,1], offset_x: 200, smooth: 100 }
```
SIREN 与我们的 `ship_l2d_map.json` **逐字段相同**（此前已核对）。

⇒ 数据没问题，**问题在我方实现**（以及我此前的调查仪器）。

## 四、此前被推翻的错误结论（不可再引用）

| 旧结论 | 为什么错 |
|---|---|
| "drag20 永远在画布外，物理不可达" | Param373=9.42 时它在画布中央，hitCount=80 |
| "64 点 sweep 里 drag20 零命中" | 当时 Param373=0，drag20 确实在画布外 |
| "MoveCamera 设 -1/0/1 顶点不动" | 窗口 hidden，rAF 停摆，core.update 未真正推进 |
| "HUD 的 drag20:MoveCamera 只是文字标签" | 它是真实可拖机器，已实测拖出 value=1 |
| "SIREN 也没有这个机制" | 有，且完整工作 |

## 五、下一步（我方实现）

1. 确认我们网页端 idle8 时 Param373 是否 =9.42（数据一致，需运行时验证）
2. 确认我们网页端 TouchDrag20 在 Param373=9.42 时的屏幕位置与命中
3. 若命中正常 → 检查我们的 drag 路径是否把 MoveCamera 写进 paramExec
4. 若命中异常 → 修坐标换算（P2V/V2P）

## 六、仪器体检结论（写进判据库）

**任何 CDP 驱动 SIREN/画廊做交互验证的脚本，启动后必须先断言**：
```python
assert pg.ev('String(document.visibilityState)') == 'visible'
# 且 rAF 计数在 1 秒内 > 30
```
否则一律判定为「仪器不可用」，不得据其结果下结论。