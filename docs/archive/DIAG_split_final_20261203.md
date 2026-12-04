# 分屏线可拖：定案（2026-12-03）

## 一、结论

**我方画廊的分屏线本来就可拖，机制与 SIREN 完全一致。**
此前所有"我方不可达/不生效"的结论，**全部是同一台仪器故障**导致的假阴性。

## 二、仪器故障（根因，必须写进判据库）

```
document.visibilityState === 'hidden'
→ 浏览器节流 requestAnimationFrame 与 setInterval
→ 1.5 秒内 rAF 只跑 1 次（正常 91~145 次）
→ paramExec.commit() 不执行
→ 拖动算出了 target，但永远写不进 coreModel
→ 表象："拖不动"、"drag20 不可达"、"MoveCamera 不变"
```

**修法**：Win32 `ShowWindow(SW_RESTORE)` + `SetForegroundWindow` 把 Edge 窗口置前，
再 `Page.bringToFront`。之后 `vis=visible`、rAF 正常，一切生效。

**硬判据（任何 CDP 交互验证必须先过）**：
```python
assert document.visibilityState == 'visible'
assert rAF 在 1.5 秒内 > 60 次
否则判定「仪器不可用」，不得据其结果下结论。
```

## 三、完整机制（两边一致，逐项实测）

### 3.1 Param373 = 分屏线位置

```
p373=0    → 分屏线 x=[1314,1649]（1028 宽画布，画面外右）
p373=9.42 → x=[389,725]（居中）      ← idle8 的 const 值
p373=20   → x=[-657,-321]（画面外左）
```

### 3.2 TouchDrag20 与分屏线同位置

| Param373 | 分屏线 ArtMesh858 | TouchDrag20 |
|---|---|---|
| 0 | x=[1314,1649] | x=[1323,1646] |
| **9.42** | **x=[389,725]** | **x=[397,719]** |

⇒ **TouchDrag20 就是分屏线的判定区**，随 Param373 一起移动。

### 3.3 idle8 时才可命中

- `Param373=9.42`（idle8）→ drag20 在画布内，我方命中点 **187 个**、SIREN **56~80 个**
- `Param373=0`（其它动作）→ drag20 在画布外，命中 **0**

⇒ **必须播 idle8 才可拖分屏线**，这解释了"有时能拖有时不能拖"。

### 3.4 拖动链路（两边同一套）

```
在 drag20 命中点按下 → active=true
横向拖 150px × dragScale → offsetDragX 累加
step() 写 → parameterTargetValue = clamp(150×dragScale/offset_x, -1, 1) = 0.804
commit() → coreModel.MoveCamera = 0.804
moc3 keyform → ArtMesh858/633（分屏线）横向移动 → x 从 675 变 862
```

### 3.5 我方实测（干净状态）

```
状态: idle8 在播, Param373=9.42, MoveCamera=0
扫描 drag20: 187 个命中点
起点 (414,329) 拖 150px:
  down: MC=0
  move: MC=0.804     ← ★ 生效
  up:   MC=0.804
分屏线 ArtMesh858 x = 862（此前 675，位移 187px）
```

SIREN 同一操作：`mc 0→1`（它拖得更远，达到上限）。

## 四、此前被推翻的错误结论（不可再引用）

| 旧结论 | 为什么错 |
|---|---|
| drag20 永远在画布外、物理不可达 | Param373=9.42 时它在画布中央（命中 187 点） |
| 64 点 sweep 里 drag20 零命中 | 当时 Param373=0，确实在画布外 |
| MoveCamera 设 -1/0/1 顶点不动 | 窗口 hidden，rAF 停摆，update 未推进 |
| HUD 的 drag20:MoveCamera 只是文字标签 | 它是真实可拖机器，实测拖出 0.804 |
| SIREN 也没有这个机制 | 有，且我们已完整复现 |
| 我方 paramExec 对 MoveCamera 无效 | 仅窗口 hidden 时无效；可见时正常（prio 26 正确写入） |

## 五、可复用工具（已入库）

| 工具 | 用途 |
|---|---|
| `scripts/diag/siren_cdp_ctl.py` | 通过 CDP 9222 控制外置 Edge：选模型/播动作/拖拽/读面板 |
| `scripts/diag/verify_split_draggable.py` | 分屏可拖端到端对照（含 Win32 置前 + 仪器断言） |
| `scripts/diag/compare_split_parity.py` | 两边机制逐项并排对比 |
| `open_siren_cdp.bat` | 启动带 CDP 的独立 Edge 窗口 |

启动外置 Edge：
```
& "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" `
  --remote-debugging-port=9222 `
  --user-data-dir="D:\azurlane-assetbundle-toolkit\.diag\edge_cdp" `
  http://127.0.0.1:5180/
```

## 六、对目标 ② 的影响

目标 ② 「完成分屏可拖的最后一块」——**已经达成**，我方无需再改代码。
剩下的是用户目视确认手感（`MoveCamera` 的 offset_x=200 是否跟手）。