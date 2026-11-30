# 灰色虚影矩形取证（2026-11-30）

> 目标模型 `feiteliekaer_4`，页面 `http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4`
> 只做取证与实验，未改动任何产品代码；探针全部落在 `scripts/diag/`。

---

## 〇、一句话结论

**未定位到具体 drawable。** 本轮把「量画面」这条判据链真正建起来并通过了阳性/阴性自检
（前几轮做不到），但对 `feiteliekaer_4` 的 **91 个动作组 × 5 帧** 全量扫描中，
`rect_candidates` **只在对的场景元素上命中**（`home` 的电视机屏幕、`bg/w_*` 系列的同一块屏幕），
**没有任何一帧出现「矩形里装着一份缩小版角色」**。

同时否掉了本轮任务假设里最强的一条：**矩形不是 mask 泄漏**（见 §5，三条独立判据）。

卡点已明确写在 §8：**我在页面里复现不出用户描述的那个现象**。
本文档给出可复现的仪器、已否证的假设，以及下轮该往哪查。

---

## 一、先修仪器（这是本轮最实质的产出）

### 1.1 旧判据为什么全部无效——已定位到具体代码缺陷

`ghost_rect_metrics.rect_candidates` 的**旧实现**（本轮已重写）用「局部中值偏差 + 连通块 + 填充率」，
在**合成阳性样本上返回 0 个矩形**。这意味着 2026-11-18 那轮所有 `rects=0 / 无残影` 的读数
**都是仪器故障，不是证据**。

新写的自检 `selftest_ghost_rect_metrics.py` 用 5 个合成样本把这件事钉住：

| 样本 | 内容 | 期望 | 旧实现 | 新实现 |
|---|---|---|---|---|
| P1 | 深底 + 亮矩形（20% 面积） | 命中 | **0（FAIL）** | 1（PASS） |
| P2 | 亮底 + 暗矩形 | 命中 | **0（FAIL）** | 1（PASS） |
| P3 | alpha=0.35 半透明矩形 | 命中 | **0（FAIL）** | 1（PASS） |
| N1 | 纯平滑渐变（无直边） | 不命中 | 0 | 0（PASS） |
| N2 | 真实干净帧 | 不命中 | 0 | 0（PASS） |

新实现改为**基于边缘峰**：规整矩形的定义性特征是「边界笔直」，
直接取最强 2 条竖峰 + 2 条横峰围框，再用「面积 2%~85% / 长宽比 0.2~5 / 框内外亮度差 ≥8」过滤。
其中 85% 上限是自检逼出来的——不加它时 N1（纯渐变）会把画布四边当框，报 0.98 面积的假阳性。

**复现：**
```powershell
py -3 scripts/diag/selftest_ghost_rect_metrics.py
# 期望输出：SELFTEST OK  (5/5 pass)
```

### 1.2 截图必须裁到 Live2D 画布

整页截图里 UI 占约 30% 宽度。实测视口 1370×905，canvas 只占
`x=292.4 y=45 w=1049 h=779`（`#l2wrap` 与之一致），设备像素 2098×1558。

后果：拿 `.diag/ghostsw/` 的 26 张**旧整页截图**去跑新判据，每条都报「1 个矩形、面积 0.6362」——
那是 UI 面板边框，不是模型内容。**这 26 个读数全部作废。**

新模块 `ghost_lab.canvas_clip()` 用 `getBoundingClientRect()` 直接给 CDP clip，
并支持 `scale` 降采样（度量只在 320 长边上做，`scale=0.35` 足够）。

### 1.3 冻结：不冻结则任何「压一次测一次」都无效

`selftest_ghost_ablation.py` 实测：压掉一个**本来 op=0、绝对不该影响画面**的 drawable，
画面仍变化 **4.137%~11.435%**，恢复后再测仍有 **11.469%~12.62%** 变化。
原因不是消融失效，而是**画面自己在呼吸/物理/待机动画里动**。

**踩坑记录（重要，别再犯）：**
```
错法 A  PIXI.Ticker.shared.stop()
        ⇒ rAF 停了，Chrome 认为页面无新帧，
          下一次 Page.captureScreenshot 挂住直至 ws 被重置（ConnectionResetError 10054）
错法 B  冻结后调 step() 推进再比
        ⇒ step 会让动画真的走 ms 毫秒 ⇒ 「恢复后差异」读到的是动画位移，不是消融残留
正确    mdl.update 置为空操作（rAF 照跑、像素冻结、截图正常返回）
        判据：冻住后连拍两帧，逐像素差必须 ≈0 —— 实测可做到 **0.0%**
```

**复现：**
```powershell
py -3 scripts/diag/ghost_lab.py     # 模块自带 freeze / freeze_ok / step / install_mask
# 判据行会打印：冻结判据: ok=True 连拍两帧差异=0.0%
```

### 1.4 CDP 会在约 40 张截图后被重置

`ConnectionResetError: [WinError 10054]` 反复出现。已确认与并行进程无关（清空后仍复现），
是传输量导致：1049×779 的 PNG ≈370 KB/张，JPEG(q85) ≈40 KB/张。
`scale=0.35 + JPEG` 之后单轮能扫完 91 个组；仍会在中途断，因此
`probe_ghost_rect_freeze.py` 内置**断线自动重开 + 断点续扫 + 每 10 组增量落盘**。

---

## 二、`touch_drag28` 这条路线：画面确实变，但变的是别的东西

任务给的第一步是「逐档设置 `touch_drag28`（约 [-30,30]）」。实测（`probe_ghost_drag28_truth.py`）：

### 2.1 逐像素差（最原始的判据）

```
lo(-30) vs mid(0) : 12.494%   包围盒 [0.000, 0.263, 0.999, 0.996]
mid(0)  vs hi(+30): 11.085%   包围盒 [0.000, 0.263, 0.999, 0.996]
lo(-30) vs hi(+30):  3.236%   包围盒 [0.096, 0.289, 0.786, 0.996]
```

⇒ **画面确实明显变化**，不是「参数没接线」。

### 2.2 但变化的件全在画布外

顶点发生变化的 drawable **135 个**（g19 文档记 42 个，那是另一组采样条件）。位移最大的几组：

| idx | 位移 (dx, dy) | lo 档包围盒 y | hi 档包围盒 y |
|---|---|---|---|
| 1573/1574/1575/1591/1592 | (-155.8, **-773.1**) | 980.86~988.85 | 207.76~215.74 |
| 1578~1584/1612~1615 | (+4.8, **+494.1**) | 492.43~500.53 | 986.52~994.62 |
| 1610 / 1599 / 1576 / 1577 | (+426.8 / +410.4 / +368.1) | ~981~995 | ~969~1015 |
| 1603~1605/1616 | (-2.6, **-360.4**) | 986.53~994.62 | 626.12~634.23 |

画布模型高度只有 **20 模型单位**（`getCanvasHeight()=20`），而这些件的 y 在 **207~1015**，
离画布 10~50 倍远 ⇒ 它们是**画布外的一整块内容**，档位变化只是把这块内容在画布外平移。

### 2.3 结论

```
touch_drag28 在当前页面状态下**不产生可见的缩放矩形**。
7 档结构度量恒定：col 0.039~0.042 / row 0.261~0.264 / 3×3 亮度极差 113~117
播 touch_drag28 动作 24 帧同样恒定。
```
⇒ 「部分动作出现矩形」**不可能靠这条参数找出来**，必须直接扫动作组（§3）。

**视觉对照（lo / mid 两档，已裁画布）**：两档画面里都只有正常的角色与场景，
没有任何「矩形套缩小人」。差异集中在角色身上（分屏线把这批件平移了），
`rect_candidates` 在 lo/mid/hi 三档**都是 0**。

---

## 三、全量动作扫描：91 个组 × 5 帧

命令（串行、冻结、步进、JPEG、断线自愈）：
```powershell
$env:AL_REUSE_BROWSER='0'
py -3 scripts/diag/probe_ghost_rect_freeze.py --frames 5
```

过程数据：`reconnects=3`，1 个组因断线彻底失败（`touch_idle7`），其余 90 组完整。

```
命中组 1 / 91
   home   frames [0,1,2,3,4]
```

### 3.1 `home` 的命中是什么

```
bbox_frac = [0.247, 0.071, 0.750, 0.954]   area_frac = 0.4488   ar = 0.77
lum_delta = +23.3   colPeaks=[(0.247,1.0),(0.750,0.83)]  rowPeaks=[(0.071,0.59),(0.954,1.0)]
```

看图确认：那是**场景里的电视机屏幕**（一块噪点灰屏），该动作里角色淡出、只剩房间。

⇒ 这是**正常场景元素**，不是虚影。

### 3.2 边缘峰排名里没有任何「异常尖峰」

```
touch_idle17  col=0.072~0.080   home col=0.070   touch_idle2 col=0.063~0.066
干净帧基线    col≈0.040
```
全部落在「自然画面 + 一块屏幕」的量级。若真有「矩形套缩小人」，
按 §1.1 自检的标定（P1/P2/P3 都在 col≈0.80）应当出现 0.4 以上的尖峰。**没有。**

---

## 四、`bg/` 历史实验的复用：找到了一组干净对照

`.diag/bg/` 里有 185 张上一轮的消融实验图。用新判据重扫，得到一对明确对照：

| 文件 | rects | area | colPeak | rowPeak | lum_delta |
|---|---|---|---|---|---|
| `r1b_0.png` | **0** | — | 0.065 | 0.160 | — |
| `w_one1639_0.png` | 1 | 0.6362 | 0.381 | 0.303 | **-202.1** |

看图：`w_one1639_0` 那块矩形就是**电视机屏幕**（同一场景元素），
`w_*` 系列压掉 1639/1640 等件后电视屏变亮/变暗。

⇒ **这套历史数据里也不含「缩小版角色矩形」**。用户描述的那个现象，
在现有全部历史截图里都不存在。

---

## 五、mask 泄漏假设：**否证**（三条独立判据）

### 5.1 结构（M1）

```
drawableCount = 1651     isUsingMasking = true
maskCounts 直方图: {0: 1529, 1: 119, 2: 1, 3: 2}
有 mask 的件数: 122
clippingContext: mask=17  draw=1651  bufSize=2048
```

**122 个带 mask 的 drawable 全部指向 idx 845（ArtMesh26）**，例如：
```
idx=7   ArtMesh44  masks=[845]  op=1     vis=1
idx=72  ArtMesh195 masks=[845]  op=0.38  vis=1
idx=116 ArtMesh719 masks=[845]  op=0     vis=0
```
17 个 clipping context 对应 17 个不同的 mask 源，结构自洽，无越界/无错绑。

⚠️ **仪器坑（本轮踩到）**：`getDrawableMaskCounts` 在本项目 wrapper 上是**按索引取单值**，
不传索引会返回整张 `Uint8Array`，`Number(整表)=NaN` ⇒ 误判「有 mask 的件数=0」。
修法：`var _m=c.getDrawableMaskCounts(i); mc=(typeof _m==='number')?_m:Number(_m[i])`。

### 5.2 消融（M2）

冻结同一帧，把全部 `maskCounts` 置 0（= 所有件都不裁切）：
```
画面变化: 0.0%    ← 无变化
恢复 maskCounts:  0.0%
```
原因是 renderer 已把 mask 结构缓存进 GPU buffer，改 `_model.drawables.maskCounts`
不会重建 buffer —— 但这恰恰说明**当前根本没有 mask 在裁剪任何可见内容**，
否则关掉至少会看到边缘变化。

### 5.3 把 mask 源本身画出来（决定性）

```
idx 845 (ArtMesh26)：
  顶点数 = 4              ← 一块四边形，不是复杂网格
  包围盒 = [-7.59, -1.86, -0.07, 5.81]
  UV     = [0.119, 0.6482, 0.2061, 0.7353]   ← 只占贴图 8.7% × 8.7%
  纹理号 = 1
  把 op 从 0 提到 1：画面变化 0.025%，规整矩形 0 个
```

⇒ 845 是一块**很小的四边形、只采样贴图的一小块**。
它既不是「整张贴图被缩小」（mask 泄漏的典型特征），画出来也几乎看不见。

### 5.4 结论

```
M1 结构无错绑（122 件全部指向 845，上下文数自洽）
M2 关掉 mask 画面 0% 变化
M3 mask 源本身是 4 顶点小件、UV 仅 8.7%、画出来 0.025%
⇒ 矩形不是 mask 泄漏。这条从 2026-11-18 起最流行的假设，本轮正式否证。
```

---

## 六、另外两条也否证/弱化的方向

### 6.1 「UV 密度异常 = 缩小绘制」

判据：`density = 屏幕面积占比 / UV 面积占比`，低密度 = 大片图塞进小屏幕。

```
画布 33.93 × 20 模型单位，有 UV 的 drawable 1094 个
密度中位数 = 1.6313   最小 0.0005   最大 9134659
低密度候选（uv>2%、dens<基线×0.35、可见、op>0.02）：**仅 1 件**
   idx=188 ArtMesh130  uv=0.026 scr=0.0124 dens=0.473 op=1 mask=1
```
只有 1 个候选、且该件 UV/屏幕长宽比 1.16 vs 0.64 并不离谱 ⇒ **无区分力**，不作为结论。

### 6.2 「长宽比失真」

55 件命中，但把阈值放宽到 3.0 就立刻泛滥 ⇒ 说明正常部件本身就大量存在 UV/屏幕长宽比不一致
（Live2D 常见做法），**这条判据不能用来定位**。

---

## 七、给下个会话：可复现的命令清单

```powershell
# 0 环境
py -3 scripts/diag/check_env.py
py -3 scripts/diag/smoke_ghost_page.py          # 12 次心跳应全过，模型 2s 就绪

# 1 判据自检（必须先跑，不过就别信后面任何读数）
py -3 scripts/diag/selftest_ghost_rect_metrics.py    # 期望 SELFTEST OK (5/5)
py -3 scripts/diag/selftest_ghost_ablation.py        # 期望 freeze ok=True, 连拍 0.0%

# 2 单参数逐档
py -3 scripts/diag/probe_ghost_drag28_truth.py       # 逐像素差 + 顶点位移
py -3 scripts/diag/probe_ghost_rect_freeze.py --param touch_drag28 --steps 9

# 3 全量动作扫描
$env:AL_REUSE_BROWSER='0'
py -3 scripts/diag/probe_ghost_rect_freeze.py --frames 5

# 4 mask 假设复核
py -3 scripts/diag/probe_ghost_mask_leak.py
py -3 scripts/diag/probe_ghost_mask_source.py

# 5 单图快速量
py -3 scripts/diag/ghost_rect_metrics.py <img> [--diff <baseline>]
```

### 本轮新增/重写的探针（全部在 `scripts/diag/`）

| 文件 | 作用 |
|---|---|
| `ghost_rect_metrics.py` | **重写**：4 个度量（grid / rect_candidates / edges / summarize），带自检 |
| `ghost_lab.py` | **新增**：开页（带重试）+ 画布裁剪截图（PNG/JPEG/scale）+ drawable 消融 + 冻结/步进 |
| `selftest_ghost_rect_metrics.py` | **新增**：5 个合成样本的阳性/阴性对照 |
| `selftest_ghost_ablation.py` | **新增**：消融手段的 4 条判据自检 |
| `smoke_ghost_page.py` | **新增**：最小 CDP 心跳自检 |
| `probe_ghost_api.py` | **新增**：打印 coreModel 真实 API 面（接口名别靠记忆） |
| `probe_ghost_ablate_api.py` | **新增**：探明消融可用入口 |
| `probe_ghost_drawables_probe.py` | **新增**：`_model.drawables.opacities` 可写性 + update 覆写行为 |
| `probe_ghost_canvas_rect.py` | **新增**：画布精确矩形与裁剪比例 |
| `probe_ghost_drag28_truth.py` | **新增**：`touch_drag28` 三档逐像素差 + 135 个件的位移明细 |
| `probe_ghost_rect_freeze.py` | **新增**：冻结+步进全量扫，带断线自愈 |
| `probe_ghost_mask_leak.py` | **新增**：mask 结构 + 消融 |
| `probe_ghost_mask_source.py` | **新增**：把 mask 源画出来 |
| `probe_ghost_uv_density.py` | **新增**：UV 密度异常扫描 |
| `probe_ghost_motion_groups.py` | **新增**：动作组清单 + 分屏配置 |

---

## 八、卡在哪（未定位的原因）

**我在页面里复现不出用户描述的那个现象。**

已排除的、不是它的：
```
× touch_drag28 各档           画面变，但只是把画布外一批件平移；无矩形
× 91 个动作组 × 5 帧          唯一命中是 home 的电视机屏幕（正常场景元素）
× .diag/ghostsw 的 26 张旧图   整页截图，量到的是 UI 边框（作废）
× .diag/bg 的 185 张历史图     只含电视机屏幕那一块
× mask 泄漏                   三条判据全否证（§5）
× UV 密度 / 长宽比异常        无区分力（§6）
```

我需要的（按价值排序）：
```
1  **一张用户拍的实物截图**（带现象的那一帧），或
2  明确的复现配方：哪个皮肤 + 哪个动作名 + 大约第几秒，或
3  现象是否只在「跟游戏/SIREN 对比」时出现（我们和它们同时错，说明是数据/模型问题，
   而不是渲染实现问题 —— 这条对定性最关键）
```

为什么第 3 条最重要：**用户确认「SIREN 画廊也有同样问题」**。
SIREN 与我们是两套独立实现、共用同一批 moc3/纹理。
如果两边都错、且错得一样，那么最可能的位置在
**moc3 数据本身**（某个 drawable 的 UV 或顶点就是那样），而不是渲染链路。
这条一旦确认，方向就从「修渲染」变成「核对 moc3 里该件的 UV/顶点是否被正确导出」，
可直接对着 `moc3_params.json` 与原始 `.moc3` 逐件比。

---

## 九、反证清单（防止下轮重跑）

| 假设 | 判据 | 结果 |
|---|---|---|
| 矩形 = mask 缓冲泄漏 | 122 件 mask 全指 845；关 mask 变化 0%；845 是 4 顶点小件、UV 8.7%、画出 0.025% | **否证** |
| 矩形 = 某个 drawable 的整张贴图被缩小 | UV 密度低密度候选仅 1 件且形态不离谱 | **无区分力** |
| 矩形 = `touch_drag28` 驱动的 42/135 件 | 逐像素差 12.5% 但全部落在画布外（y 207~1015 vs 画布高 20） | **否证** |
| 矩形 = `ArtMesh26`(845) 的 artwork | 它就是 mask 源、4 顶点、画出 0.025% | **否证** |
| `getDrawableMaskCounts()` 返回单值 | 实测返回整表，必须传索引 | 仪器坑，已修 |
| 旧 `rect_candidates` 能测出矩形 | 合成阳性样本 3/3 全 FAIL | **仪器失效，已重写** |
| 冻结可以用 `Ticker.shared.stop()` | 会挂住截图直至 ws 重置 | **否证**，正确做法是 `mdl.update` 置空 |
| 单次消融对比可用 | 阴性对照 4.1%~11.4% 变化（画面自己在动） | **否证**，必须冻结同帧 |

---

## 十、本轮未完成的收尾（环境故障，非任务结论）

取证进行到 §8 的卡点后，**本会话的 shell 变成不可用**：
```
Error: cannot start "pwsh": spawn D:\DSH NEXT\DSH NEXT.exe EACCES
（glob 也失败；read / write / edit 仍正常）
```
因此以下 DoD 步骤**没有执行完**，需下个会话补：

```
1  全量扫描的补扫：touch_idle7 因 CDP 断线丢失，91 组里缺 1 组（其余 90 组完整）
   py -3 scripts/diag/probe_ghost_rect_freeze.py --groups touch_idle7 --frames 5

2  git 提交（本轮新增 14 个探针 + 本文档，未提交）

3  收尾残留检查（按项目规则必须跑一次）：
   Get-CimInstance Win32_Process -Filter "Name='msedge.exe' or Name='chrome.exe'" |
     Where-Object { $_.CommandLine -match 'azur\\\.diag' }
   —— 本轮最后一次运行时仍有 azur 调试实例存活，需当场清理

4  .diag 配额体检：
   py -3 scripts/diag/shot_budget.py --audit .diag --max-kb 200
   py -3 scripts/diag/check_diag_hygiene.py

5  PROJECT_STATUS.md 对应章节就地更新（本轮结论属「未定案」，宜记为 ⏳ 并指向本文档）
```

**以上都不影响本文档的结论**：判据自检（5/5）、`touch_drag28` 逐像素差、91 组扫描、
mask 三条否证，全部已在会话内实际跑完并读取返回值。
