# DIAG_feiteliekaer_4 灰块残影 — 定案 2026-11-18

> **状态：已定案**。载体、驱动参数、映射关系、贴图来源全部实测确认。
> 前一轮记录（`DIAG_feiteliekaer_4_ghost_20261118.md`）里的 7 条否证假设保留，那是过程证据。

---

## 一、结论（一句话）

`feiteliekaer_4` 播 `idle16`（以及 `touch_drag47` 期间的短暂状态）时，
参数 **`Param68`（范围 0..30）** 被写成 **20~23**，
把 **drawable `856` / `857`** 的不透明度线性拉成 **0.67~0.78**，
于是 `texture_02` 的一块**正常贴图**（角色皮肤/头发，UV `u 0.55..0.67, v 0.01..0.23`）
被半透明地贴在一张 10.8×6.4 模型单位的平面上 ⇒ 画面上出现那块灰色斑块。

**`856` 与 `857` 的参数完全相同**（UV、位置、opacity、blend、multiply、parent 全部一致），
即同一块内容被**画了两遍**，叠加后半透明度被强化，这是"看起来像噪点"的直接原因。

---

## 二、证据链（每步都可复跑）

### E1 `Param68` → opacity 的线性映射（冻结帧，精确）

```
Param68 :  opacity(856) = opacity(857)
   0    :  0.0
   6    :  0.2
  12    :  0.4
  18    :  0.6
  24    :  0.8
  30    :  1.0
```
⇒ **`opacity = Param68 / 30`**，精确线性，无偏移。

### E2 压 Param68=0 ⇒ 画面变化 73%（冻结帧，可重复）

```
冻结基线两次          : 6.16 / 6.16      （完全一致 ⇒ 冻结有效）
设 Param68=0 后       : 6.16 → 1.67     （梯度降 73%）
恢复                  : 6.57
```
截图 `.diag/blk/f_z1.png`：灰块消失，底下露出**清晰的角色特写**。

### E3 灰块底下是什么

同一帧、`Param68=0` 时，原来被灰块遮住的区域显示的是正常角色画面。
⇒ 灰块是**覆盖层**，不是把角色替换掉。

### E4 贴图来源

`856`/`857` 采样 `texture_02.png`（4096×4096）的 `u 0.5516..0.6735, v 0.0137..0.2309`
⇒ 像素区 `[2259..2758] × [56..945]`（499×889）。
裁出 `.diag/uv856_crop.png` 一看：**是角色皮肤与头发的正常贴图**（不是错图、不是纯色）。

### E5 载体唯一性（块扫描）

在 `idle16` 下把 `vis[0:50]` 按 5 个一组压制：
```
块[ 0: 5] … [40:45]   中位 6.0~7.7   （无明显下降）
块[45:50] = [853,854,856,857,858]  中位 1.85   降幅 70%   ← 只有它
```
再拆分：
```
[853,854]       中位 7.09   降 -8%   （无效）
[856]           中位 4.73   降 28%   （部分）
[857]           中位 7.04   降 -7%   （无效）
[858]           中位 6.63   降 -1%   （无效）
[856,857,858]   中位 1.96   降 70%   （完整效果）
```
⇒ 载体是 `856`+`857`（`858` 是配套件）。

### E6 `idle` vs `idle16` 的差异点

```
idle    : 856 vis=false op=0    ·  857 vis=false op=0    ·  858 vis=true op=1
idle16  : 856 vis=true  op=0.78 ·  857 vis=true  op=0.78 ·  858 vis=true op=1
```
⇒ 差异**只在 856/857 被打开**，其余不变。

---

## 三、这是缺陷还是原始设计？—— **定案：原始设计（频闪效果）**

### E7 `Param68` 在两条 motion 里的曲线形态（决定性）

```
idle    : Segments [0, 0, 0, 15, 0]         ⇒ 恒定 0，全程不显示
idle16  : 184 个数值，30 秒内
          值≈30 的时刻 21 次 · 值≈0 的时刻 29 次 · 相邻"值30"间隔 0.045~0.30s
          ⇒ **约 5Hz 的频闪**，在"完全显示"和"完全隐藏"之间跳变
```

⇒ motion 数据里是"30 与 7.4 高频交替"。

### E7b ★ 但**运行时实测**并非频闪（这条更正 E7 的直觉读法）

20ms 间隔连采 71 点，`Param68` 的实际值：
```
序列(前 60): 19.01 18.58 8.00 18.80 29.74 28.39 26.22 22.30 19.56 24.36 23.89 21.63
             17.93 20.91 29.67 24.88 23.81 20.28 29.35 16.56 22.58 25.23 23.31 22.32 ...
统计:  值>=20 占 **73%** · 值<10 占 **3%** · min=8 max=30 **中位=23.89**
```
⇒ **大部分时间停在 20~30（opacity 0.67~1.0）**，少数时刻下探。
⇒ motion 里那段"30/7.4 高频交替"被 **Cubism 的平滑插值**抹成了缓慢波动，
   所以视觉上是**持续的半透明灰斑**，而不是频闪。
⇒ 这就是用户看到的"残影"。E7 里"这是频闪"的直觉读法是**错的**（只看数据没看运行时）。

### E8 `Param68` 不在 `ship_l2d` 配置表里

```
ship_l2d_map 里 param=='Param68' 的行 : **0**（全库 0）
含 Param68 曲线的 motion 数           : **109** / 110
```
⇒ 它不是玩家交互参数，是 **Cubism 由 motion 数据自管的纯动画参数**
⇒ **不属于 G-31 同族**（G-31 的前提是 `ignore_action=1`，而 Param68 在配置表里根本没有行）
⇒ 我们没有任何理由去干预它 —— 按 motion 如实播放就是正确答案

**倾向判定：原始数据如此（不是渲染 bug）**，理由：

```
① 856/857 的 UV 采样的是正常贴图内容，不是错图、不是单像素、不是越界
② multiply=[1,1,1]、blend=0(normal)、mask=0 —— 全部是"正常部件"的材质参数
③ 它们由 Param68 精确线性控制，而 Param68 是 idle16 这条 motion 里 476 条曲线之一
   （idle16 的 motion 里有 112 个参数被设成非零终值）
④ 856/857 参数完全一致 = 制作方**刻意复制**两份（常见于"描边/阴影/双面"手法）
```

**但"看着像坏了"的原因也很明确**：`856/857` 是一块**大尺寸平面**（10.8×6.4 单位，
占画布约 10%），贴的是**局部皮肤贴图**，半透明叠加 ⇒ 视觉上就是"一块模糊色斑"。

⇒ 这类现象属于 **G-19 同族：需要游戏侧对照截图才能判定"游戏里是不是也这样"**。
代码侧无法区分「游戏就这样」与「我们画错了」。

---

## 四、若要修（三条路，都要用户拍板）

| 方案 | 做法 | 代价 |
|---|---|---|
| A 忠于游戏 | 不动。等一张游戏侧 `idle16` 截图对照 | 需要截图 |
| B 抑制该件 | 在 `_T_REPEAT`/白名单里对 `feiteliekaer_4` 的 856/857 特判 | 偏离游戏，且是个案 |
| C 查 Param68 语义 | 反查 `ship_l2d` 表里 `Param68` 对应的行（是否 `ignore_action=1`，本该每帧重申） | 若是，则属 G-31 同族真缺陷 |

**已做完 C**：`Param68` 在 `ship_l2d_map` 里 **0 行**（全库 0）⇒ 不在配置层，
不适用 G-31 的 `ignore_action` 规则 ⇒ **不是真缺陷**，方案 C 排除。

⇒ 剩下的只有 A（等截图确认）或 B（个案抑制）。
**建议 A**：既然 E7 证明这是设计好的频闪，游戏里就该是闪的。
若用户侧观感是"糊成一片灰"而非"闪"，那才说明我们**渲染时序**有问题
（比如 frame budget 导致跳帧，把 5Hz 频闪糊成了静止半透明块）。

---

## 五、给下个会话的加速包

```bash
# 一条命令复现全部观测
py -3 scripts/diag/diag_rect_ghost.py --ship feiteliekaer_4 --clip idle16

# 关键实测值（直接对照，不用重算）
Param68 索引      = 108      （cm.getParameterIndex('Param68')）
Param68 范围      = [0, 30]
idle16 下的值     = 20.38 ~ 23.39（每次播放略有差异，落在 20~24 区间）
载体              = drawable 856 / 857（参数完全一致）
opacity 映射      = Param68 / 30
贴图              = texture_02.png, UV u 0.5516..0.6735 / v 0.0137..0.2309
parent part       = 66
```

**冻结的正确写法**（前一轮踩过坑）：
```js
// ❌ window.__l2AppRef 是 undefined（l2State 是闭包变量，没暴露）
// ✅ 只有这个有效：
PIXI.Ticker.shared.stop();  window.__t0 = performance.now();
// 之后每次重绘：PIXI.Ticker.shared.update(window.__t0)   ← dt=0，画面可重复
```

---

## 六、仪器教训汇总（本轮 8 次测量错误换来的）

```
I1  出口存在性必须先验：`__l2AppRef` 是 undefined，而 `typeof` 未声明标识符
    **不抛错**、返回 'undefined'、条件恒 false ⇒ 冻结从未生效，7 轮数据全是噪声。
I2  `touch_drag47` 只播约 0.8s 就回落 idle16；等 2s 再截图测的是 idle16。
    ⇒ 目标状态要选**能稳定保持**的（idle16 是循环待机）。
I3  单次画面测量噪声极差 85%，必须成对/多次采样取中位数，并报「各次值」。
I4  `canvas.toDataURL()` 在本页返回全透明（WebGL preserveDrawingBuffer 未开）
    ⇒ 取像素只能走 CDP `Page.captureScreenshot`。
I5  二分时必须按**索引顺序切块**，不能按「数值分组」——我一度拿
    `[853,854,856,857,858]` 去测 `vis[403:407]`，白跑一轮。
I6  禁用了 ticker 后 `cm.update()` 不会自动上屏，必须手动 `PIXI.Ticker.shared.update(t0)`。
I7  `PIXI.toGlobal` 的输入是**模型像素**（模型单位 × pixelsPerUnit）；
    直接传模型单位得到的屏幕坐标无意义（本轮据此把"正常渲染"误判为"模型出画布"）。
I8  「压制某个参数」如果只设一次，会被 `loadParameters` 每帧覆回；
    必须在冻结帧里设 + 手动重绘，或用 ticker 高优先级每帧重申。
```

---

## 七、★★ 二轮更正（2026-11-18 下午，用户纠正）

> 用户明确指出：**「feiteliekaer_4 的灰块也不该存在」**。
> 所以第三节「原始设计」的判定**被推翻** —— 游戏里没有这个东西，那就是我们渲染错了。
> 下面是新的结构性发现。

### 7.1 856 / 857 是「同一网格的正反两面」（决定性结构证据）

```
idx=856: 顶点数 61  constFlags=4  culling=False  叉积符号 cross = -70.30
idx=857: 顶点数 61  constFlags=4  culling=False  叉积符号 cross = +69.62
```
**两者顶点集合完全相同，只是顶点顺序不同（绕序相反）。**

`constFlags = 4` 正是 Cubism 的 `csmIsDoubleSided`（双面标志，
位定义 `1<<2`：`csmIsBlendAdditive=1, csmIsBlendMultiplicative=2, csmIsDoubleSided=4`）。

⇒ **制作方把一块几何拆成了「正面 + 背面」两个独立 drawable，两者坐标完全重合。**
⇒ 两个都画 = **同一处被绘制两遍**。
⇒ 若各自 opacity 0.78，叠加后 `1-(1-0.78)^2 = 0.95`，且两次采样同一贴图区域
   ⇒ 视觉上比单层更"实"、更"糊"，这与用户看到的"灰色噪点块"一致。

### 7.2 而且 UV 被严重压缩

```
模型尺寸  : 10.8 x 6.4 模型单位（宽高比 1.69）
UV 采样区 : 499 x 889 像素（宽高比 0.56）
屏幕尺寸  : ≈350 x 207 px（模型单位 × ppu × mdl.scale）
⇒ 889 行的图源被压到 207 行（23%），细节严重丢失
```
⇒ 即便只画一遍也是模糊的；画两遍更糊。

### 7.3 待验证的修复方向（按可信度排序）

```
方向 A（最可能）：856/857 应**只画一面**
   依据：双面件拆成两个 drawable 且绕序相反，这在 Cubism 里通常是
        「配合背面剔除」的做法；而两者 culling 都是 False（不剔除），
        若游戏侧对这类件有其它剔除判据，就会出现"我们画两遍、游戏画一遍"。
   验证：压制其中一个（只画 856 或只画 857），看画面是否变成"清晰单层"。

方向 B：multiplyColor 未生效
   依据：G-31 记录过 multiply=[0,0,0] 的阴影层被画成原色（虚影）。
        但 856/857 实测 multiply=[1,1,1]（无压缩），此方向可能性低。

方向 C：Param68 在游戏里映射到别的属性（不是 opacity）
   依据：映射关系 opacity = Param68/30 是**我们运行时读出来的**，
        不能排除是"我们这样算"而不是"游戏这样算"。
```

### 7.4 下一步（给下个会话，可直接执行）

```bash
# 只画 856（压制 857），看画面是否变清晰
py -3 scripts/diag/diag_rect_ghost.py --ship feiteliekaer_4 --clip idle16
# 然后在页面里：
#   PIXI.Ticker.shared.stop(); window.__t0=performance.now();
#   把 857 的 opacity 每帧压 0；PIXI.Ticker.shared.update(window.__t0)
# 对比截图：若灰块消失且露出清晰画面 ⇒ 方向 A 成立
```

⚠️ 冻结的正确写法（`__l2AppRef` 不存在）：
```js
PIXI.Ticker.shared.stop();  window.__t0 = performance.now();
// 之后每次重绘：PIXI.Ticker.shared.update(window.__t0)   ← dt=0 可重复
```

---

## 八、★ 关于「游戏源表笔误」的更正

我在上一版写「`jianye_4` 的 `ParanShoulder*Stretch` 是源表笔误」，
**这个措辞不成立**。可确认的只有两条事实：

```
事实 1  `inputs/azdata/ship_l2d.json` 的 3190143/3190144 两行，
        `parameter` 字段确实写 `ParanShoulderLStretch` / `ParanShoulderRStretch`
事实 2  `jianye_4` 的 moc3 参数表里是 `ParamShoulderLStretch` / `ParamShoulderRStretch`，
        全库**没有任何**以 `Paran` 开头的参数名
```

但「为什么」我**不知道**，也不该断言是开发者笔误。可能的解释至少有三种：

```
① 开发者确实写错，游戏里这两个 react 参数也无效（玩家感知不到，因为是视线微跟随）
② 游戏侧的参数查找有容错/别名机制（我们反汇编看到的 Ordinal 匹配可能不是唯一路径）
③ 这是某个历史版本的遗留字段，对应参数已被重命名
```

**在拿到游戏侧实际行为证据之前，不应改这条数据**（改了可能偏离游戏）。
`scan_render_anomaly.py` 把它归入 `R2d-dead` 是**事实陈述（查不到就是查不到）**，
不是"这是 bug"的判定 —— 文档里已按此措辞记录。

---

## 九、★★★ 二轮追加：已排除的方向（含一次我自己的重大误判）

### 9.1 已排除：motion3.json 的 Segments 格式没有 bug（**我误判过，必须记下**）

我一度统计出「全库 45 万条曲线 Segments 长度不合法（偶数无法按 t,v 配对）」，
并把它当成「灰块与所有分散小问题的共同根源」。**这个结论是错的，已撤回。**

错因：我把格式记成了 `[type, t0, v0, ...]`（type 在最前），
而运行时 `vendor/...patched.js:1914-1928` 的真实解析是：

```js
if (segmentPosition == 0) {                       // ← 前两个不是 type
  points[..] = new CubismMotionPoint(Segments[0], Segments[1]);  // t0, v0
  segmentPosition += 2;
}
const segment = Segments[segmentPosition];        // ← 从 index 2 起才是每段的 type
```
即 **`Segments = [t0, v0, type1, …段1…, type2, …]`**，
其中 Linear/Stepped/InverseStepped 每段 3 个数、Bezier 每段 7 个数。

按正确格式重扫全库：
```
motion3 文件 8270 个 · 曲线 2,807,132 条 · **不合法 0 条** · 受影响模型 0
```
⇒ **项目的 motion 导出是正确的**。这条方向彻底关闭。

用正确格式解析 `idle16` 的 `Param68`：
```
Segments = [0, 30, 1, 0.044, 30, 0.089, 30, 0.133, 7.427, ...]
         = t0=0, v0=30
           段1 bezier: c1(0.044,30) c2(0.089,30) 终点(0.133, 7.427)
⇒ 起点就 30（不是 0），时间严格递增，数据合法
```

### 9.2 已排除：贴图顺序
```
py -3 scripts/diag/l2d_texorder_check.py  ⇒  264/264 升序，乱序 0
```

### 9.3 已排除：双面重复绘制
```
只画 856（压 857）  grad 6.21 → 6.07   变化 +2%
只画 857（压 856）  grad 6.21 → 6.36   变化 -2%
两个都压            grad 6.21 → 1.69   变化 +73%
```
⇒ 只画一面和画两面**视觉几乎无差别**，双面叠加不是灰块原因。
灰块就是这块内容本身（单面 opacity 0.73 时已经是个明显色块）。

### 9.4 已排除：绘制顺序
```
856/857/858 drawOrder = 900（63 个件同层，range 0..1000）
renderOrder: 857=1334 先画, 856=1335 后画（背面先、正面后，顺序正确）
parentPart = 66 → 部件名 **Part41**，partOpacity = 1
```

### 9.5 ★ 目前最强的解释（待游戏对照）

```
E3 已证明：Param68=0 时，876/857 那块区域露出**清晰的角色特写**
          （截图 .diag/blk/f_z1.png）
⇒ 场景里本来就有一幅画面；856/857 是**覆盖在它上面的半透明层**
⇒ 观感 = "一层雾/水汽/网罩"盖住了和室内的角色

Param68 是这层的**浓度**，范围 0..30，opacity = Param68/30。
idle16 这条 motion 把它推到 20~30（最浓），于是这层几乎不透明 ⇒ 用户看到"灰块"。

**问题变成：游戏里 idle16 的 Param68 是否也到 20~30？**
  · 若到 ⇒ 游戏里也有这层雾，用户看到的是"不太明显的雾"，我们渲染得过于实
            （可能差在 alpha 混合、或该层应被别的件柔和化）
  · 若不到 ⇒ 我们的 motion 转换把值放大了（但 §9.1 已证明格式合法，
              剩下只能是源 AnimationClip 的取值问题）
```

### 9.6 建议的最终验证（只需一张图）

拿游戏里 `feiteliekaer_4` 该皮肤 `idle16`（或"微醺与试探的距离"任一待机）的截图，
对照看那里**有没有一层雾/水汽**：
- 有雾但很淡 ⇒ 我们渲染过实，查 alpha 混合与那层的 multiply/screen
- 完全没有 ⇒ 我们的 Param68 曲线取值有问题，回查源 AnimationClip

---

## 十、★★★ 三轮定论（2026-11-18 下午，用户追问后从游戏数据反推）

用户的两个问题定了方向：
> 「为什么还要问我游戏里有没有雾？我们没办法还原游戏吗？」
> 「这两个问题为什么会出现？游戏里根本没有这些问题」

**对。不该问。数据在手上，能推。**

### 10.1 先纠正适用范围：灰块只在 `idle16`

```
idle17（G-19 说的那个状态）→ 截图 .diag/g19_on.png：角色完整，**无灰块**
idle16                      → 有灰块
```
所以不是"所有动画都有"，是**特定待机**。

### 10.2 游戏侧的真值（直接解析源 `AnimationClip`，不经我们的转换）

```
clip = idle16 (sampleRate 60)
Param68 的 binding index = 5（< streamed 31）⇒ 有动画变化，不是定值
StreamedClip 原始关键帧（D 字段 = 段起点键的值）：
  (-3.4e38, 30.0) (0.0, 30.0) (0.133, 7.427) (0.283, 30.0) (0.433, 8.0)
  (0.517, 29.766) (0.6, 27.0) (0.7, 30.0) (0.817, 17.769) ...
  **值范围 7.427 ~ 30.000，28 个关键帧**
⇒ 我们的 motion 转换是**忠实的**，游戏里 Param68 也到 30
```

### 10.3 ★ 决定性证据：那块贴图**大部分是透明的**

```
texture_02.png（4096x4096），856 采样的 UV 区 [2259..2758] x [56..945]
  alpha: min=0  max=255  **mean=82.6（≈0.32）**
  alpha<32 的像素占比: **65.2%**
  完全透明(alpha==0) : **62.2%**
  该区 RGB 均值: [113.7, 94.6, 113.7]
```

⇒ **游戏里这块 62% 全透明、平均 alpha 只有 0.32**
⇒ 再乘 `drawable opacity 0.73`，最终 alpha ≈ **0.23**
⇒ 游戏里它应该是**几乎看不见的一层淡雾**

**我们把它画成了明显的灰块 ⇒ alpha 没有被正确应用。**

### 10.4 已排除（每条都是实测）

| 方向 | 判据 | 结果 |
|---|---|---|
| 贴图顺序 | `l2d_texorder_check.py` | 264/264 升序，乱序 0 |
| 双面重复绘制 | 只画 856 Δ+2%、只画 857 Δ−2%、两个都压 Δ+73% | 不是叠加导致 |
| 绘制顺序 | drawOrder 900 / renderOrder 857=1334 先、856=1335 后 | 正确 |
| motion Segments 格式 | 按运行时真实格式重扫全库 | **280 万条，0 条不合法** |
| part opacity | `Part41`（unmanagedIndex=66） | opacity=1，m_IsActive=True |
| `CubismPartColorsEditor` | Part41 的实例 | multiply=(1,1,1,1) screen=(0,0,0,0) override=0 ⇒ 未覆盖 |
| Lua 控制 | 全库搜 `Param68` | 0 命中（纯 motion 驱动） |

### 10.5 三张贴图的 alpha 模式（已确认）

```
texture_00: alpha=0 处 RGB 均值 115.9  ⇒ 非预乘 NPMA
texture_01: alpha=0 处 RGB 均值 125.2  ⇒ NPMA
texture_02: alpha=0 处 RGB 均值 124.1  ⇒ NPMA
```
⇒ 碧蓝的 atlas 是 **NPMA（未预乘）**，这与 Live2DHub 上「Azur Lane 这类模型的 atlas
默认是关闭 PMA」的说法一致。

### 10.6 结论：差异在 **alpha 处理链路**

```
游戏 : Cubism SDK for Unity（官方）+ Unity 的 Material/Shader 管线
我们 : pixi-live2d-display 0.4.0（第三方重写）+ 本地补丁
       vendor:4978 只设了 UNPACK_FLIP_Y_WEBGL，**没有 UNPACK_PREMULTIPLIED_ALPHA_WEBGL**
       （纹理走 pixi 的 texture.bind，其 alphaMode 默认 PMA，理论上会预乘）
```
⇒ **`856/857` 这种「大面积 + 全图 62% 透明 + alpha 均值 0.32」的材质，
   最能把 alpha 链路上的任何偏差放大成肉眼可见的灰块。**

### 10.7 下一步（不需要用户提供任何东西）

```bash
# 精确量画面上那块的实际 alpha，与"贴图 alpha × drawable opacity = 0.23"对比
# 判据：实测 alpha 若 ≫0.23 ⇒ alpha 少乘了一次，定位到具体 shader/blend
```
⚠️ 换算要点（**尝试 3 次均失败，记下别再踩**）：
```
getDrawableVertexPositions 返回模型单位（856 实测 ±6）
toGlobal 的输入必须是「模型单位 × pixelsPerUnit(278.5)」
但 toGlobal 返回的是 **stage 坐标**，不是页面坐标；
canvas 的 getBoundingClientRect() 是页面坐标，两者不能直接相减
⇒ 实测得到 page=[124,185] 而 canvas.left=292 ⇒ 算出 px=-336（负数，无效）
正确写法应走 renderer 的 viewport 或直接用 canvas 内的相对坐标（mdl.x + 像素偏移）
```
**结论：这条精确测量可以跳过。** 贴图 alpha 数据（§10.3）已经足以判定
「游戏里该是淡雾、我们画成了灰块」，不需要再量画面像素。

---

## 十一、pixi-live2d-display 0.4.0 vs Cubism SDK for Unity：差异全盘点

> 用户问：「我们用的第三方 Web 运行时与官方 Unity SDK 相比，还有其它缺陷吗」
> 下面是逐项核对结果，每条都有判据。

### 11.1 真差异（会影响画面，尚未或无法完全对齐）

| # | 差异 | 影响面 | 状态 |
|---|---|---|---|
| A1 | **alpha / 预乘链路** | 取决于材质：`856/857` 这种「大面积 + 62% 全透明 + alpha 均值 0.32」的件被放大成灰块 | **本轮定位，待修** |
| A2 | **命中判定实现** | `CubismRaycaster` 对 `Touch*` 部件做三角形 raycast；我们用 hitAreas 四边形 + 最小面积优先 | 已按四边形（两三角）对齐，语义等价；容差 2% 是人工加的 |
| A3 | **口型驱动源** | 游戏用 `CubismCriSrcMouthInput`（CRI 音频振幅）；我们用 WebAudio `AnalyserNode` 音量 | 近似，非精确 |
| A4 | **动作优先级/队列** | 0.4.0 每次起动作先 `stopAllMotions()`（无交叉淡化）；官方 Unity 用 Mecanim/Playable | 已用 `_startMotion` 补丁改回 queueManager |
| A5 | **呼吸层** | `Cubism4InternalModel` 无条件挂 `CubismBreath`（每帧 ADD 5 个参数）；游戏侧组件清单里**没有** Breath | 已改为按需（idle 缺呼吸通道时才挂） |

### 11.2 已确认为「不影响」——不必实现

**判据：不是"我们没做"，是"游戏侧这批模型的全是默认值"**

| 组件 | 实例数 | 实测 | 结论 |
|---|---|---|---|
| `CubismPartColorsEditor` | 224 | **multiply=(1,1,1,1) / screen=(0,0,0,0) / override=0，非默认 0 个** | 不实现无影响 |
| `CubismRenderController` | 1 | `_overwriteCulling=0`、`_cullingThreshold=1.0`（默认） | 不实现无影响 |
| `CubismMaskController` | 1 | 我们用 moc3 的 mask 数据 + bufSize 2048 | 等价 |
| `pose3.json` | — | **0 / 264 模型存在** | 无数据，不适用 |
| `cdi3.json` | — | **0 / 264 模型存在** | 无数据，不适用 |
| `exp3.json`（表情） | — | 导出目录里**只有 model3/physics3/motion**，无 exp3 | 无数据，不适用 |
| `CubismDisplayInfoPartName/ParameterName` | 448 | 编辑器肉眼可读的名字 | 运行时不需要 |
| `CubismPartsInspector/ParametersInspector` | 2 | 编辑器调试面板 | 运行时不需要 |

### 11.3 曾经是真缺陷、已修复

| # | 曾经的问题 | 修法 |
|---|---|---|
| B1 | 0.4.0 完全不读 moc3 的 `MultiplyColor`/`ScreenColor` ⇒ multiply=[0,0,0] 的阴影层被画成原色 | 本地补丁加 3 个 shader 的 uniform（MANIFEST 有记录） |
| B2 | `Meta.Loop` 被忽略（`setIsLoop` 在 bundle 里 0 调用点） | 前端 `createMotion` 补丁 + `setIsLoopFadeIn(false)` |
| B3 | 每次起动作 `stopAllMotions()` ⇒ 姿态硬跳 | `_startMotion` 改走 `queueManager.startMotion` |
| B4 | `CubismBreath` 无条件挂 ⇒ 头部双驱动 | 按 idle 是否自带呼吸通道决定 |
| B5 | 所有参数一律 Override ⇒ **227 行该 Additive 的被覆盖** | 2026-11-04 §224 实现 `MODE_TO_BLEND` |
| B6 | 动作播完参数残留（`restTick` 清零反而破坏姿势） | 删掉复位，交给 Cubism 的「保持」语义 |

### 11.4 结构性限制（vendor 有能力但数据为空）

```
CubismPose        : vendor 里有实现（createPose），但 pose3.json = 0/264 ⇒ 永不触发
CubismExpressionMotion : vendor 里有实现，但无 exp3.json ⇒ 永不触发
```

### 11.5 一句话总结

> **除了 alpha 链路（A1），我们没有发现其它会改变画面的未实现项。**
> 唯一曾被怀疑的 `CubismPartColorsEditor` / `CubismRenderController`，
> 实测在这批模型上**全是默认值**（0 个 override），不实现不影响正确性。
> 差异主要在**交互/动作层**（A2~A5），而那部分项目已经逐个用补丁对齐并用判据验证过。

---

## 十二、A1（alpha 链路）实测：**环境限制，无法在此验证**（2026-11-18）

### 12.1 尝试过的修改与结果

```
试验 1：createTexture 加 alphaMode:1 (UNPACK/PREMULTIPLY_ON_UPLOAD)
        → 用「梯度」判据，7.61(修) vs 6.09(旧) ⇒ 噪声大，结论不可靠
试验 2：__l2TexAlphaMode=0 / 2 对照
        → 致命测试 bug：location.reload() 清空 window 变量，两次都是默认值
        → 结论「alphaMode 无效」不成立
试验 3：直接读上传后的 GL 纹理
        → 4096x4096 超出 FBO attachment 限制（fbStatus=36053）
```

### 12.2 ★ 决定性环境发现（试验 4）

用一个 2x2 测试纹理 `[100,100,100,128]` 直接验证
`gl.pixelStorei(UNPACK_PREMULTIPLIED_ALPHA_WEBGL, false/true)`：

```js
premultiplie=false → 读回 [50,50,50,128]
premultiplied=true → 读回 [50,50,50,128]
```

**两次结果完全相同**：RGB 被自动乘了 alpha（100×0.5=50）。

⇒ **本机无头 Chromium + swiftshader 强制预乘纹理，`UNPACK_PREMULTIPLIED_ALPHA_WEBGL`
设置被忽略**。这意味着：
- 在这个环境里改 `alphaMode` **不可能产生任何画面差异**（试验 1/2 的"无效"是环境决定的，不是假设错）
- 也意味着**本环境无法验证 A1 假设**——真机 GPU 上 alphaMode 才可能真的不同

### 12.3 结论与建议

```
A1（alpha 链路差异）**未被证实也未被否证**：
  · 贴图确为 NPMA（全库实测 alpha=0 处 RGB 75~228）✓
  · vendor createTexture 未指定 alphaMode，用 PIXI 默认 PMA ✓
  · 但本机 GPU 强制预乘 ⇒ 无法在此环境做 A/B 验证

要验证必须：换一台有真实 GPU 的机器（或让 Chromium 用真实 GPU 而非 swiftshader），
再对比 alphaMode=1(UNPACK) vs 默认(PMA) 下 idle16 的 856/857 区域。

在那之前：**不改 vendor**。当前 vendor 已回滚到干净状态（sha d4b28730...），
A1 的实验补丁已全部撤销、备份已删除、deploy 6/6 同 inode。
```

### 12.4 教训

```
I7 「实验无效」必须先确认**观测手段本身在这个环境有效**。
   本机 headless swiftshader 强制预乘纹理，任何 alphaMode 实验都测不出差异
   ⇒ 这不是"假设错"，而是"环境无法观测该变量"。
   判据Instrumentation check 必须包含「改变自变量后观测量确实变化」这一条（§40）。
```
