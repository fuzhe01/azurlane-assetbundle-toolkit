# ougen_8 分屏线阶梯锯齿 — 根因与三种减轻手段取证

> 日期：2026-11-30
> 模型：`ougen_8`　页面：`http://127.0.0.1:8777/gallery_v2/index.html?ship=ougen_8`
> 探针（均已入库 `scripts/diag/`）：
> `probe_split_alias_recon.py`（定位）· `_tex.py`（纹理）· `_who.py`（消融）·
> `_msaa.py`（C 手段 + A/B 对照）· `_cost.py`（代价）
> 主文件**净改动 0 行**（详见 §7）

---

## 0. 一句话结论

**这不是 MSAA 能解决、也不是「mask 缓冲不够大」能解决的问题。**
真正的根因是 **Cubism 把 9 个遮罩共挤在一张 2048² 纹理的 4 个颜色通道里，
分屏遮罩 `FanMeng` 只分到 1024×2048**，而它的边缘像素**只能是 0 或 255**
（单采样 FBO，无中间覆盖率），再被**横向放大 2.049 倍**投到 2098 宽的画布上
⇒ 每级台阶 = 1 RT px × 2.049 = **2.05 屏幕 px**，踏面 **32.8 屏幕 px**。

三种手段的判定：

| 手段 | 能否根治 | 效果 | 代价 | 建议 |
|---|---|---|---|---|
| **A** mask RT 2048→4096 | ❌ 不能（只是把台阶缩小一半） | 台阶 2.05→1.02px，踏面 32.8→16.4px（**−50%**） | 显存 16MB→64MB；8192 会打崩 GPU 进程 | 可选 |
| **B** MSAA（antialias / quality） | ❌ **完全无效** | **0 变化**（阴性对照逐项相同） | 无 | **不要做** |
| **C** mask RT 4x 多重采样 | ⚠️ 不能根治，但**唯一真正软化边缘** | 有中间灰度的行 **0%→76.7%**；最大跳变 255→191 | FPS 60.2→59.9（−0.5%）；显存 +64MB | **最优减轻** |

**「不改模型 vs 必须改模型」：不需要改模型。** 三种手段全是渲染层，模型文件零改动。

---

## 1. 现象与已知（不再重复验证）

```
· 分屏线（Param373 驱动）边缘有阶梯状锯齿虚影
· 用户确认 SIREN 也没解决（它只开了 antialias）
· 我们已把 mask 缓冲放大到 2048，仍不够
```

---

## 2. 先确认「线」到底是谁 —— 两个不同的东西，别混

| | drawable 632 / `ArtMesh858` | drawable 633 / **`FanMeng`** |
|---|---|---|
| 顶点 | 4（7.31 × 27.24 vp） | 4（几乎铺满画布） |
| opacity | 1.0 | 1.0 |
| `maskCount` | **0**（不参与任何遮罩） | 0，但**是 9 个 mask context 之一** |
| 纹理 | slot 1，UV 只覆盖 **19×18 texel** | — |
| 作用 | 屏幕上的**黑色窄条**（视觉上的「线」） | **分屏遮挡遮罩**，挡住 **25 个 drawable** |
| 边缘性质 | 几何边（4x MSAA 已覆盖） | **mask 纹理边**（MSAA 覆盖不到）★ |

**判据（`probe_split_alias_tex.py`）**：读 `texture_01.png` 中 632 的 UV 窗口
（`x[3135,3173] y[321,358]`，45×44 px），**alpha 全部 = 255**、RGB ≈ `#110806`
⇒ 632 是一条**纯不透明黑带**，它的边是几何边，不是纹理 alpha 渐变。

**判据（`probe_split_alias_who.py`）**：`632.opacity 1→0` 消融差分
⇒ 全屏 **183985 px** 变化，包围盒 `[0,1,1651,1549]` ⇒ 它被**大量 drawable 当遮罩源**参与合成。

**判据（`probe_split_alias_recon.py`）**：
```json
{"d632":{"id":"ArtMesh858","op":1,"mc":0,"tex":1,
         "vp":[25.3397,15.0576, 18.2586,-11.9345, 18.4897,-12.0606, 25.5708,15.1837],
         "uv":[0.76544,0.08746, 0.76544,0.07864, 0.77472,0.0786, 0.77472,0.0875]},
 "slanted":[{"i":632,"id":"ArtMesh858","w":7.31,"h":27.24,"op":1,"mc":0}]}
```
⇒ 全模型 842 个 drawable 里，**只有 632 是细长斜条**。

> ⚠️ 之前一轮把 632 当成「分屏线本体」去查 mask（`maskCount=0` ⇒ 判 A/B 都无关），
> 结论方向对了一半：**632 确实不参与 mask，但用户看到的阶梯来自 `FanMeng` 的遮罩边缘**。
> 两条都要成立，才解释得通「632 无 mask 却仍有阶梯」。

---

## 3. 根因（决定性，带实测数字）

### 3.1 Cubism 的 mask RT 是「多格共享」的

`vendor/live2d/pixi-live2d-display-cubism4.min.js` → `CubismClippingManager_WebGL`：

```js
setupClippingContext(model, renderer) {
  this.gl.viewport(0, 0, this._clippingMaskBufferSize, this._clippingMaskBufferSize);
  this._maskRenderTexture = this.getMaskRenderTexture();   // ← texImage2D 单采样纹理 + FBO
  this.setupLayoutBounds(usingClipCount);                  // ← 把 N 个 context 铺进 4 个颜色通道
  ...
}
setupLayoutBounds(usingClipCount) {
  let div = ~~(usingClipCount / ColorChannelCount);        // ColorChannelCount = 4
  let mod = ~~(usingClipCount % ColorChannelCount);
  ...
  } else if (layoutCount == 2) {                           // ← 每通道 2 个 ⇒ 各占 0.5 宽
    cc._layoutBounds.width = 0.5;
```

`ougen_8` 实测 **9 个 clipping context**（`probe_split_alias_recon.py`）：

```
context 0: ArtMesh38/39/40/41/42/216..219/215/49   ch0  [0,0,0.5,0.5]
context 1: ArtMesh128                              ch0  [0.5,0,0.5,0.5]
context 2: ArtMesh157                              ch0  [0,0.5,0.5,0.5]
context 3: ArtMesh768                              ch1  [0,0,0.5,1]
context 4: ArtMesh376                              ch1  [0.5,0,0.5,1]
context 5: Mouth_Color                             ch2  [0,0,0.5,1]
context 6: ArtMesh11                               ch2  [0.5,0,0.5,1]
context 7: ArtMesh771                              ch3  [0,0,0.5,1]
context 8: FanMeng        ← 分屏遮罩，挡 25 件      ch3  [0.5,0,0.5,1]
```

⇒ **`FanMeng` 只拿到 RT 的「右半边」= 1024 × 2048 px**。

### 3.2 这块 mask 的边是**二值硬边**

`probe_split_alias_recon.py` 在 mask RT 的 FanMeng 分格上逐行取样：

```json
{"ctxIndex":8, "channel":3, "compName":"A",
 "layoutBounds":[0.5,0,0.5,1], "pxWindow":[1024,0,1024,2048],
 "bufferSize":2048, "screenW":2098, "screenH":1558,
 "upscaleX":2.049, "upscaleY":0.761}
```

逐行边沿（节选，y 为 RT 行，first 为首个跳变的 RT x）：

| RT y | 首边 x | maxStep | 中间值 |
|---|---|---|---|
| 179 | 788 | **255** | 无 |
| 230 | 791 | **255** | 无 |
| 281 | 794 | **255** | 无 |
| 332 | 798 | **255** | 无 |
| … | +3,+4 递增 | **255** | 无 |

```
stepMode = 1 RT px        （每次跳 1 个 RT 像素）
踏面     = 16 RT 行       （连续 16 行 x 相同，再跳 1 px）
edgeSoft = 0              （0<v<255 的中间值：**一个都没有**）
maxStep  = 255            （0 ↔ 255 直接跳，纯二值）
```

### 3.3 放大倍率把 1px 台阶变成 2px

```
upscaleX = drawingBufferWidth / 分格宽 = 2098 / 1024 = 2.049
```

⇒ 用户实际看到的：**台阶 2.05 屏幕 px，踏面 32.8 屏幕 px**，且边缘**完全没有灰度过渡**。

### 3.4 为什么「开了 antialias 也没用」「mask 放大到 2048 还不够」

```
① mask RT 由 texImage2D + gl.bindFramebuffer 建 —— 是**单采样**纹理 FBO
   gl.SAMPLES=4 只作用于**默认 framebuffer**，对自建 FBO **无效**
   ⇒ 这就是「SIREN 开了 antialias 也没解决」的真因（实测见 §4.2 逐项相同）
② 2048 对 9 个 context 的模型不够：FanMeng 只分到 1024 宽，
   而画布 2098 宽 ⇒ 放大 2.049 倍
   ⇒ 「放大到 2048 仍不够」不是因为数值不够大，而是**被 4 个通道×多格分摊掉了**
③ 即便把 RT 放大（A），边缘仍是二值（edgeSoft=0）
   ⇒ 只能把台阶**等比缩小**，不能消除
```

---

## 4. 三种手段的实测

### 4.1 A：mask RT 尺寸 2048 → 4096

> **数据来源说明（诚实标注）**：本表 4096 那一行的数据，取自本轮**临时加过 `?mask=` 开关**的
> `index.html`（该开关已回滚，见 §7）。为什么不能在干净文件上复现：
> `setClippingMaskBufferSize()` 会 `release + 重建` clippingManager，新 FBO 要等下一次
> `setupClippingContext` 才建；而实测重建后 `drawModel()` 直接抛异常（`drew:0, fboOk:false`），
> 且 8192 会把 GPU 进程打崩（WinError 10054）。
> ⇒ **A 的实测需要「页面加载时就定好尺寸」**，这是它比 C 更难落地的一个额外代价。
> 该结论有独立交叉验证（见下方 `?res1`），不依赖单一数据点。

| 配置 | RT 网格 | upscaleX | 台阶(RT→屏) | 踏面(RT→屏) | edgeSoft | maxStep |
|---|---|---|---|---|---|---|
| **2048（现状）** | 1024×2048 | 2.049 | 1 → **2.05px** | 16 → **32.78px** | 0/0 | 255 |
| **4096** | 2048×4096 | **1.024** | 1 → **1.02px** | 16 → **16.39px** | 0/0 | 255 |

**⇒ 台阶与踏面都精确减半（−50%），但边缘仍是二值硬边（edgeSoft 仍 0/0）。**

**交叉验证（独立路径，数字完全一致）**：`?res1`（resolution 1，drawingBuffer 1049×779）
测得 `upscaleX=1.024`、`踏面=16.39px` —— 与 4096 的乘积关系一致，
证明「台阶 = RT 台阶 × upscale」这条公式成立。

**代价**：
```
2048² → 4096²  mask 纹理：16 MB → 64 MB（+48 MB）
8192²          ：256 MB —— 实测页面直接崩（GPU 进程 WinError 10054）
```

**结论：不能根治。台阶从 2 屏 px 降到 1 屏 px，观感有改善但仍能看出锯齿。**

### 4.2 B：MSAA（antialias on/off） — 阴性对照

| 配置 | antialias | gl.SAMPLES | upscaleX | 台阶 | 踏面 | edgeSoft | maxStep |
|---|---|---|---|---|---|---|---|
| base | **on** | 4 | 2.049 | 2.049px | 32.78px | 0/0 | 255 |
| **noaa** | **off** | **0** | 2.049 | **2.049px** | **32.78px** | **0/0** | **255** |

**⇒ 逐项完全相同，一个数字都没变。**

这是**决定性阴性对照**：MSAA 从 4x 关到 0，mask RT 的边沿指标零变化
⇒ 彻底证伪「开 MSAA 能解决」这条假设，也解释了 SIREN 为什么没用。

**结论：无效，不要做。**

### 4.3 C：mask RT 多重采样（WebGL2 MSAA renderbuffer + blit resolve）

**做法**（纯运行时注入，不改 vendor、不改 index.html）：
```
1) gl.renderbufferStorageMultisample(RENDERBUFFER, 4, RGBA8, S, S)  建 MS renderbuffer
2) 包 cm.getMaskRenderTexture() → 返回我们的 MS FBO（同时让 vendor 建好它自己的纹理 FBO）
3) 包 gl.bindFramebuffer() → 目标从 MS FBO 切走的那一瞬 blitFramebuffer(resolve)
4) vendor 的 setupClippingContext 照常执行（它画进 MS FBO，我们负责 resolve）
```

| 配置 | samples | blits | errs | edgeSoft med/max | **有中间灰度的行占比** | maxStep |
|---|---|---|---|---|---|---|
| **off（基线）** | — | — | — | 0/0 | **0%** | **255** |
| **on（4x）** | 4 | 373 | 0 | **1/3** | **76.7%** | **191** |
| **off2（阴性对照）** | — | — | — | **0/0** | **0%** | **255** |
| on（8x） | 8 | 384 | 0 | 1/3 | 90.0% | 191 |

**⇒ 4x MSAA 让 76.7% 的行出现真实中间灰度（0<v<255），最大跳变从 255 降到 191。**
**阴性对照 off2 完全回落（0%、255）** ⇒ 效应确实来自 C，不是噪声。

**8x 与 4x 的 maxStep 相同（都是 191）** ⇒ 191 是 resolve 的量化下限，不是采样不足
⇒ **4x 就是性价比上限，不必上 8x。**

**代价（`probe_split_alias_cost.py`）**：

| 指标 | off | on (4x) | 变化 |
|---|---|---|---|
| FPS（中位） | 60.2 | **59.9** | **−0.5%** |
| FPS（最低） | 59.9 | 59.9 | 0 |
| blit 次数 | — | **1474 累计**（8s 内 +905 ≈ 113/s ≈ 每帧 2 次） | — |
| GPU 错误 | — | **0** | — |
| 额外显存 | — | **+64 MB**（2048²×4×4B） | — |

**结论：不能根治（仍是 1 RT px 二值网格），但这是唯一真正让边缘「变柔」的手段。**

### 4.4 A+C 可否叠加

理论上可以（网格更细 + 边缘更软），但：
- A 的运行时 `setClippingMaskBufferSize` 会 **release + 重建 clippingManager**，
  实测新 FBO 建不出来（`drew:0, fboOk:false`）+ 8192 会打崩 GPU 进程
- 若要叠加，必须在**页面加载时**就定好尺寸（`?mask=4096`）+ 再注入 C

**本轮未取得 A+C 叠加的可靠数据**（受同会话浏览器反复崩溃限制）——
如需上生产，建议先落地 C（单独已验证），A 作为可选二次优化另行验证。

---

## 5. 结论

### 能否根治

**不能根治**（在「不改模型、不改遮罩结构」的前提下）。

理由链：
```
阶梯的来源是「mask 二值硬边 × upscale」
  · 要消灭阶梯 ⇒ 必须有中间覆盖率（消除二值）
  · C 给了中间覆盖率（76.7% 的行），但仍是 1 RT px 网格 ⇒ 台阶还在，只是变柔
  · A 把网格变细（台阶 2→1 屏 px），但仍是二值 ⇒ 硬边还在
  · 两者叠加才能同时「细 + 柔」，但仍有 1 RT px 的量化
根本消除只有两条路：
  ① 改遮罩结构：让 FanMeng 独占一张 RT（= 改 vendor 的分格策略，收益大但风险高）
  ② 改模型：把分屏线做成**带 alpha 渐变的纹理**而不是硬边 mask（= 必须改模型）
```

### 最优减轻（推荐）

**C（mask RT 4x 多重采样）** —— 唯一真正软化边缘，代价仅 −0.5% FPS + 64 MB 显存。

若还嫌台阶粗，叠加 A（4096）可再减半（但需在加载时定尺寸，且 +48MB）。

### 「不改模型 vs 必须改模型」

| 方案 | 是否改模型 | 效果 | 风险 |
|---|---|---|---|
| **C（4x MSAA）** | ❌ 不改 | 边缘变柔（76.7% 行有中间灰） | 需 WebGL2；+64MB；−0.5% FPS |
| A（4096） | ❌ 不改 | 台阶减半 | +48MB；8192 会崩 |
| A+C | ❌ 不改 | 最细 + 最柔 | 需加载期定尺寸，未验证 |
| 改 vendor 分格（FanMeng 独占 RT） | ❌ 不改模型 | **理论可根治** | **需改 vendor，未验证** |
| 改模型（分屏线换 alpha 渐变纹理） | ✅ **必须改** | 可根治 | 需重导资源，全库影响面待评估 |

**⇒ 推荐路径：先落地 C（不改模型、可回滚、已验证）；A 作为可选。**

---

## 6. 复现

```powershell
# 服务器（Output 为根）
py -3 scripts/diag/start_server_once.py 8777

# 1) 定位：谁是线、谁遮谁
py -3 scripts/diag/probe_split_alias_recon.py
py -3 scripts/diag/probe_split_alias_tex.py      # 632 的纹理 UV 窗口
py -3 scripts/diag/probe_split_alias_who.py      # 632 消融差分

# 2) B 手段（阴性对照）+ A 的交叉验证
$env:AL_NO_PURGE='1'
py -3 scripts/diag/probe_split_alias_msaa.py --modes off   # base
#   （?noaa / ?res1 用同一 URL 手动换参跑，见 §4.2）

# 3) C 手段（含阴性对照 off → on → off2）
$env:AL_NO_PURGE='1'
py -3 scripts/diag/probe_split_alias_msaa.py --samples 4 --modes off,on,off2
py -3 scripts/diag/probe_split_alias_msaa.py --samples 8 --modes on,off

# 4) 代价
py -3 scripts/diag/probe_split_alias_cost.py
```

> ⚠️ 必须 `AL_NO_PURGE=1`：`probe_guard` 的残留清理会按 `.diag` 匹配**杀掉正在跑的浏览器**
> （实测会把刚打开的页面一起清掉，表现为 `NOT_READY` / WinError 10054）。

**指标定义（全部在 mask RT 的 FanMeng 分格上逐 RT 行采样）**：

| 指标 | 定义 | 判读 |
|---|---|---|
| `stepMode` | 相邻行首边 x 差的**众数**（RT px） | 每级台阶宽度 |
| `stepModePx` | `stepMode × upscaleX` | 用户实际看到的台阶（屏幕 px） |
| `tramRise` | 连续相同 x 的行数（游程）中位数 | 台阶「踏面」高度 |
| `edgeSoft` | 首边 ±2px 内 `4 < v < 251` 的个数 | **0 = 二值硬边** |
| `edgeSoftRowFrac` | 有中间值的行占比 | C 的核心判据（0%→76.7%） |
| `maxStep` | 单行内最大跳变 | **255 = 无中间灰** |

⚠️ **踩坑记录**：不能用「每 300 行均匀采样」——采样间隔 6.8 RT px 而真实台阶每 51 行才跳 3 px
⇒ 差分恒为 0 ⇒ 得出 `stepMed=0` 的**假绿**。必须**逐 RT 行**采样（`N=H`）。

---

## 7. 回滚与文件改动

**主文件净改动 0 行**（本轮所有对 `index.html` 的试验性改动均已完整回滚并删除备份）：

```
实验前基线（回滚用，已删）：len=878936  md5=e06a9a1539dc015862eefeec31d1d514
当前文件          ：len=881799  md5=9f95c4a876bc941d1f26c944ff5025fc
```

⚠️ **当前文件 ≠ 我的基线，但原因不是我的改动**：本轮实验结束后，**另一个并行会话**
在 `index.html` 里新增了「相机类参数画面级拖拽」（`cur[15464:15520]`，56 行），
与分屏线阶梯毫无关系。核验方式：

```
_maskForce / maskmsaa / __maskMsaaDbg / __l2MaskMsaaReq / installMaskMsaa
  当前文件：全部 0 次      ← 我的开关一个都没留下
  基线备份：全部 0 次
```

⇒ **本轮实验对 `index.html` 的净改动 = 0**，当前文件与基线的 56 行差异**全部属于别的会话**。

过程中曾两次改动 `index.html` 加入 `?mask=` / `?maskmsaa=` 开关，**均已完整回滚**：
- 原因：`newline='\n'` 写回把内容截断（889472→878936 字节），补丁落到错误位置
- 回滚方式：从 md5 备份完整还原，核验后删除备份
- **教训写在 §8.1**

**C 手段以「纯探针注入」形式交付**（`probe_split_alias_msaa.py`），
不依赖产品代码 ⇒ 若要上生产，把注入器的 JS 贴进 `index.html`（建议位置：
`app.stage.addChild(mdl)` 之后，因为 `renderer.gl` 在此之前尚未建好）。

**备份文件**：`gallery_src/index.html.bak-alias-20261130`（实验前基线，可随时还原）

---

## 8. 已排除的假设（勿重复）

| 假设 | 排除依据 |
|---|---|
| 分屏线 = 632/ArtMesh858，它的 mask 问题 | 632 `maskCount=0`，**不参与 mask**；真正的遮罩是 633/`FanMeng` |
| 632 的纹理 alpha 是阶梯 | 读 `texture_01.png` UV 窗口：alpha **全 255**、RGB ≈ `#110806` ⇒ 纯不透明黑带，几何边 |
| MSAA（antialias）能解决 | `?noaa` vs base：**逐项完全相同**（edgeSoft 0/0、maxStep 255） |
| mask 缓冲 2048 不够「大」 | 2048 本身够，但**被 9 个 context × 4 通道分摊** ⇒ FanMeng 只剩 1024 宽 |
| mask RT 用了 NEAREST 放大 | 实测 `magFilter=minFilter=LINEAR(9729)`，`wrapS/T=CLAMP(33071)` |
| 互联网上「开 antialias」「加大 mask」是标准解法 | 对本模型两者都无效，因为阶梯在**自建单采样 FBO** 上 |

### 8.1 工程教训（本轮踩的两个坑）

**① 指标采样必须与现象同尺度 —— 否则得到假绿**
```
错：每 300 行均匀采样  → stepMed = 0（看起来「没有阶梯」）
真：采样间隔 6.8 RT px，而真实台阶每 51 行才跳 3 px ⇒ 差分恒 0
对：逐 RT 行采样（N=H） → stepMode = 1、踏面 = 16 行、maxStep = 255
```
判据：**指标的分辨率不能低于被测现象的分辨率**。阶梯是「逐行」属性，就只能逐行量。

**② 改写共享大文件时，不要用 `newline='\n'` 整体写回**
```
事故：用 Python open(...,'w',newline='\n') 写 88 万字节的 index.html
      ⇒ 内容被截断（889472 → 878936），且后续 edit 落到错误位置
      ⇒ 页面在 mask 代码之前就抛异常（__maskDbg 恒 null），排查花了 3 轮
护栏：· 改共享正本用**单点 Edit**，不要整文件写回
      · 改前 `Copy-Item` 建 md5 备份，改后立刻 `deploy_gallery.py --check`
      · 更重要的：**能不改产品文件就不改** —— 本轮 C 手段最终改为「纯探针注入」，
        彻底消除了这类风险
```

**③ 共享工作树里，收尾核验必须比 md5，不能比「我没改」的直觉**
```
收尾时发现 index.html md5 已变为 9f95c4a8（不是我实验前的 e06a9a1539）
⇒ 差点误报「我改坏了」或「我的改动没了」
⇒ 正确做法：逐个 grep 自己的开关标识（_maskForce / maskmsaa / ...），
   确认全部为 0 次 ⇒ 证明净改动为 0，差异属别的会话（实测：相机拖拽 56 行）
```

## 9. 待定 / 未验证

| 项 | 卡点 |
|---|---|
| **A+C 叠加** | 运行时 `setClippingMaskBufferSize` 会重建 manager，新 FBO 建不出（`drew:0`）；且 8192 打崩 GPU 进程。需在页面加载期定尺寸才能测 |
| **改 vendor 分格策略**（FanMeng 独占 RT） | 未实施。理论可根治（9 个 context 各占满 RT ⇒ upscale≈1 且无格共享），但需改 vendor 文件，影响全库 256 模型 |
| **改模型**（分屏线换 alpha 渐变纹理） | 未实施。需重导 `texture_01.png` 或改 moc3 的遮罩件，影响面待评估 |
| 实测 SIREN 的 antialias 配置 | 未取；本轮已用 `?noaa` 证明「即使开了也没用」 |
| 其他多 mask 模型是否同样受影响 | 未扫描。本轮只测 `ougen_8`（9 context）。建议扫全库 `_clippingContextListForMask.length ≥ 5` 的模型 |

---

## 10. 数据文件

```
.diag/splitalias/recon.json     drawable 身份 + 各 pin 值下的边缘剖面
.diag/splitalias/tex.json       632 的纹理 UV 窗口（alpha 全 255）
.diag/splitalias/who.json       632 消融差分（183985 px）
.diag/splitalias/levers2.json   base / noaa / res1 指标
.diag/splitalias/msaa.json      off / on(4x) / off2 指标
.diag/splitalias/cost.json      FPS / blits / 显存
.diag/splitalias/tex632_uv.png  632 纹理 UV 窗口放大图（3.9 KB，供复查）
```
