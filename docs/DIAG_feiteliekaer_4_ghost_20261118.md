# DIAG_feiteliekaer_4 灰块残影 2026-11-18

> **状态：未定案（blocked）**。已确证 5 条事实，已否证 7 条假设。
> 本文件记录**每一次尝试与反证**，避免下个会话重跑。

---

## 一、异常形态（用户报告 + 复现）

`feiteliekaer_4` 在 `idle16` 状态、以及播 `touch_drag47` 期间，出现：
**角色完全消失 + 画面中央一块灰色噪点方块**（边界笔直、约 27% 屏幕宽）。

复现证据（`.diag/`，均为 CDP 实拍，非手工截图）：
```
.diag/g47_idle.png      idle 状态：角色正常
.diag/g47_drag47.png    touch_drag47 期间：角色消失 + 灰块
                        两图差 27.16%（187995 px），包围盒 [218,78,1002,642]
.diag/bn/t1.png         idle16 稳定态：灰块清晰可见
.diag/cls/normal.png    关掉 normal 通路后：灰块消失，角色部分浮现
```

---

## 二、已确证事实（5 条，均可复跑）

```
F1 异常只在 idle16 / touch_drag47 期间出现；默认 idle 正常
    （而且 touch_drag47 只播约 0.8s 就回落 idle16 —— 这曾是多次误判的源头）

F2 通路面唯一：只有 normal(blend=0) 类的绘制产生该异常
    证据 classify_ghost_path.py, 目标态 idle16：
      关 normal          色差 232  梯度 7.73 → 2.98 (-61%)  ← 唯一有效
      关 maskDraw        色差 1    梯度 7.73 → 7.77
      关 additive        色差 3    梯度 7.73 → 7.74
      关 multiplicative  色差 24   梯度 7.73 → 9.00（反而升高）
      关 hasMasked       色差 8    梯度 7.73 → 5.48
      关 ALL             色差 222  梯度 7.73 → 0.61
    ⇒ 灰块确实由模型绘制，且走 normal 通路

F3 idle → idle16 有 505 个 drawable 状态变化，其中 225 个「从不可见变可见」

F4 单次测量噪声极大：同一配置重复 6 次，梯度 3.33~7.68，**极差 85%**
    ⇒ 任何「压一次测一次」的消融都会被噪声吞掉，必须成对交替采样取中位数

F5 灰块区域几何候选（4 顶点规整矩形 / 面积>5% 画布）：全域仅 6 个
    idx=211(fill .99, op .54, blend 2) · 1312/1313/1314/1315(blend 2) · 212
```

---

## 三、已否证的假设（7 条，勿重跑）

| # | 假设 | 反证 |
|---|---|---|
| H1 | 面积大 + 半透明的超界件（1121/1123等）是灰块 | 压制 1121 后灰块**仍在**（色差 15.1 只来自整体亮度）；压制 1123 同 |
| H2 | 遮罩缓冲泄漏到主画面 | 关 `_clippingManager` 后变化 0（且当时冻结失效，数据无效，见 H6） |
| H3 | 纹理索引越界 / 缺贴图 | `feiteliekaer_4` model3 声明 3 张、磁盘 3 张，全库一致 |
| H4 | UV 越界 | 可见件中 UV 越界数 = **0** |
| H5 | `idx=1631/1632`（multiply=[0,0,0] 的上下对称矩形）是灰块 | **实测两者在 idle 与 idle16 下绘制次数完全相同（56 vs 57）、op/blend/tex/mc 全同** ⇒ 不是差异源 |
| H6 | 用 `app.ticker.stop()` 冻结帧后做消融 | `window.__l2AppRef` 在本页是 **undefined**（`l2State` 是闭包变量）⇒ 冻结从未生效，整批数据是噪声。改用 `PIXI.Ticker.shared.stop()` 后 h3==h4 才成立 |
| H7 | 二分收敛到 `[1637,1638,1639,1640]` | 换会话复现同一组 = 7.44（当时 1.70）⇒ 那轮的「载体」判定是**误判** |

---

## 四、仪器教训（比结论更重要）

```
I1  「出口是否存在」必须先验 —— `__l2AppRef` 是 undefined，
     而 `typeof` 未声明标识符**不抛错**、返回 'undefined'、条件恒 false。
     ⇒ 写任何探针前先打印目标出口的 typeof。
I2  `touch_drag47` 只播约 0.8s 就回落 idle16；等 2s 再截图 = 测的是 idle16。
     ⇒ 目标状态必须选**能稳定保持的**（idle16 是循环待机，能一直保持）；
       或用 currentGroup 做前置断言。
I3  单次画面测量的噪声极差 85%，与目标信号同量级。
     ⇒ 消融必须成对交替采样 + 取中位数 + 报「各次值」，不能只报一个数。
I4  `canvas.toDataURL()` 在本页返回**全透明**（WebGL preserveDrawingBuffer 未开）。
     ⇒ 取像素只能走 CDP `Page.captureScreenshot`（`pg.shot()`）。
I5  手动 `PIXI.Ticker.shared.update(now)` 会推进动画时间，导致每次重绘画面不同；
     用固定 `t0` 可让重绘可重复，但「改状态→恢复」在 Cubism 里不是无损操作
     （`_clippingManager=null` 后挂回来，mask buffer 已失效）。
I6  抓 `gl.uniform4f` 验证补丁时，必须先按 `getUniformLocation` **精确识别**是哪个
     uniform —— 否则抓到的是 `u_baseColor`，得出「multiply=[1,1,1]」的错误结论。
     本轮据此误判过一次（真实值确为 [0,0,0]）。

## 五、未解的核心矛盾

```
1631/1632 在 idle 与 idle16 下：绘制次数相同、op/vis/blend/tex/multiply 全同
但它们 multiply=[0,0,0] 且面积各占画布 27.5%、上下对称、UV 完全相同
⇒ 若 multiply 正确生效，两者都应输出纯黑；画面上的灰块却在该区域
但「idle 下没有灰块」证明同类绘制可以不出灰块
⇒ 差异不在这两个 drawable 本身，而在某个**同时改变它们呈现结果**的上下文
   （候选：贴图 2 在 idle16 下被别的内容覆盖/污染；或绘制顺序变化）
```
**下一步建议**：比对 `idle` 与 `idle16` 的 **renderOrder 序列**（不是状态），
以及贴图 2 的绑定是否在切状态后变化。这是本轮唯一没试且与矛盾直接相关的方向。

---

## 六、可复跑的工具（本轮产出）

| 脚本 | 用途 | 状态 |
|---|---|---|
| `scripts/diag/classify_ghost_path.py` | **按渲染通路整类关闭**，一次定位异常走哪条路 | ✅ 有区分力（normal 232 vs 其他 ≤24） |
| `scripts/diag/bisect_ghost.py` | 通路内二分，成对交替采样消相位漂移 | ⚠️ 框架正确，最后一轮会因相位误判 |
| `scripts/diag/diag_rect_ghost.py` | 冻结帧 + 逐 drawable 快照（面积/fill/op/blend/UV） | ✅ 快照可用 |
| `scripts/diag/ablate_live.py` | 每帧压制 + 成对采样 | ⚠️ 判据在相位漂移下无区分力 |
| `scripts/diag/l2d_interaction_scan.py` | 离线三方对账（map × moc3 params × motion 组） | ✅ 见 `docs/DIAG_l2d_interaction_scan_20261118.md` |
| `sweep_ghost_motions.py` / `find_ghost_drawables.py` / `ablate_oversize.py` / `probe_drag47_ghost.py` / `bisect_normal.py` / `test_mask_hypothesis.py` | 失败路线的留档（判据无区分力或被反证） | ⚠️ 保留供后续改进，勿直接当判据用 |

**用法（最有价值的一个）**：
```bash
py -3 scripts/diag/classify_ghost_path.py --ship feiteliekaer_4 --clip idle16 --wait 1.5
```
