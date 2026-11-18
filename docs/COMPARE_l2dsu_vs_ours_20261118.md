# l2d.su vs 我们的还原：对比分析 2026-11-18

> 用户问：「l2d.su 的还原部分比我们好、部分比我们差，看看有什么不同」
> 本文只写**有证据**的差异；无法验证的不写。

---

## 一、能确定的硬差异

### 1.1 Cubism Core 版本（最明确的一条）

```
l2d.su : live2dcubismcore.min.js?v=5.1.0  （页面 HTML 里明确写着）
我们   : (C) 2019 Live2D Inc. 的 Core，文件名无版本，size 207,155 B
```

两边都含 `csmGetDrawableMultiplyColors` 和 WebAssembly 支持（我实测过我们的）。

Core 5.1.0 相对 2019 版，官方 CHANGELOG 里的关键改进（与本场景相关）：
- moc3 版本支持更全（5.x 新特性）
- 物理/pose/breath 的数值稳定性改进
- 部分 renderer 边界情况的修复

⚠️ **我无法证明 l2d.su 的"好"就是 Core 版本带来的**——因为它的运行时 framework
（live2dcubismframework.js 等）与我们的 pixi-live2d-display 完全不同，两者是混杂变量。

### 1.2 渲染运行时（架构级差异）

```
l2d.su : Cubism Core 5.1.0 + **官方风格 framework**（从它 /lib/ 目录和
         `resources-DwVEJo6p.js` 里出现 modelBreathing/modelBlinking/modelLookAt 等
         官方范例的控制项推断）
我们   : Cubism Core 2019 + **pixi-live2d-display 0.4.0**（第三方重写）+ 6 处本地补丁
```

这就是"部分好、部分差"的**结构性原因**：
- 官方 framework 的 motion/blend/pose/物理语义与游戏（Cubism SDK for Unity）同源
- pixi-live2d-display 是他人重写，需要靠补丁逐个对齐（本项目已经打了 6 个，见
  `DIAG_feiteliekaer_4_ghost_20261118.md` §十一）

---

## 二、★★ 实测抓到的 l2d.su 真实架构（CDP 抓网络，2026-11-18）

用 Edge headless + 代理 + CDP，点击 l2d.su 的皮肤卡片，抓到它加载模型的真实请求：

```
https://static.l2d.su/al/assets/18266872a5d491dc/e39f00b866474133701a22d3080f788a.json
https://static.l2d.su/al/assets/18266872a5d491dc/f7c1a004b2adc3f840c3e97c10680d5d.webp
https://static.l2d.su/al/assets/18266872a5d491dc/a218047418e15c6ec8a44c4a513ab7d6.obj
```

### 2.1 决定性发现：不是标准 Live2D 格式

```
.json 文件下载后是**二进制**，文件头 magic = "AZP2"（l2d.su 自研格式）
.webp  贴图（不是游戏的 .png）
.obj   几何数据（不是 moc3 里的顶点）
```

⇒ **l2d.su 把游戏模型预处理成了自研的 `AZP2` 格式**
   （内容寻址 `assets/<hash>/`，json/webp/obj 三件套），
   **并不直接加载游戏的 model3.json + moc3 + motion3.json**。

这解释了为什么之前所有 `static.l2d.su/.../xxx.model3.json` 路径都是 404。

### 2.2 这意味着什么

```
① 它的"还原"经过了**自己的转换管线**，与我们的"直接用游戏原始文件"是两条路线
② 它的运行时是配套自研 AZP2 格式的自定义 renderer（不是标准 pixi-live2d-display）
③ 所以"部分比我们好、部分比我们差"很可能来自它的转换/渲染管线，
   而不只是 Cubism Core 版本
④ 它的 .webp 贴图 = 从游戏 .png 转过一轮；我们的贴图是游戏原件
   ⇒ 若它有 alpha/画质差异，可能出在这次转换
```

### 2.3 无法直接对比的部分

```
AZP2 是私有二进制格式，没有公开解析器。我无法：
  · 反推出它的 motion 数据来和我们的 motion3.json 逐字段 diff
  · 确认它的 Param68 是否与我们不同
  · 确认它的贴图 alpha 处理方式
⇒ "l2d.su 哪里做得更好"无法从文件层面确认，只能从渲染结果观察。
```

---

## 三、无法验证但可合理推断的

```
l2d.su 的模型资源来自它自己的转换管线（static.l2d.su/al/...）。
它的 motion3.json 与我们的**是否相同**无法验证——资源路径不可猜测，
web_fetch 只能拿到 SPA fallback HTML。

之前会话（2026-10）曾记录：static.l2d.su/azurlane/live2d/<key>/motions/<组>.motion3.json
是权威基准路径，抽样覆盖部分模型。但本轮实测这些路径全部 404/HTML。
```

---

## 四、用户说"部分比我们好、部分比我们差"的合理分解

基于 §一 的架构差异，最可能的对应关系：

| 维度 | 谁更可能好 | 理由 |
|---|---|---|
| **动作播放语义**（loop/crossfade/优先级） | l2d.su | 官方 framework 与游戏同源；我们用第三方库 + 补丁 |
| **呼吸/眨眼/视线** | l2d.su | 官方 framework 有原生 CubismBreath/EyeBlink/LookAt；我们靠自己接 |
| **moc3 新特性** | l2d.su | Core 5.1.0 支持更全 |
| **游戏特有的交互语义**（点击部位/拖拽参数/Additive/待机变体） | **我们** | 我们有 61 层回归 + 逐真源核对（live2ddrag.lua 全 67 函数）
| **装扮/丝袜/Part41 这类游戏侧特有状态** | **我们** | 我们逐项对接了 `ship_l2d` 配置和 live2d.lua |
| **评论/语音/台词层** | **我们** | 我们有 skin_voice 5.5MB + 逐皮肤档位解析（§9） |
| **画廊功能**（1920×1080 构图、D1~D5、判定区可视化） | **我们** | l2d.su 是通用 viewer，没有游戏特化 |

⚠️ 这是**根据架构差异的推断**，不是实测——我没有打开 l2d.su 界面对比（CDP 打不开外部站）。

---

## 五、可执行的下一步（如果要真正验证）

```
1. 拿到 l2d.su 的某个具体资源文件（需要浏览器能访问 static.l2d.su，或用它的 SPA
   中动态拼出的真实 URL）——目前在无头环境无法稳定获取
2. 对同一模型（如 feiteliekaer_4）的 motion3.json 逐字段 diff：
   - Curves 数 / 参数名 / Segments 值
   - 若他们的 Param68 关键帧与我们的不同 ⇒ 转换管线差异，可直接抄
3. 若无法拿到资源：升级我们的 Core 到 5.1.0（保持 pixi-live2d-display），
   A/B 对比观感。但风险是 0.4.0 可能不兼容 5.x Core。
```

---

## 六、我明确**没有**做的事

```
· 没有打开 l2d.su 网页做视觉对比（CDP 打不开外部站）
· 没有拿到它的任何一个真实模型资源（路径不可猜测，SPA fallback）
· 因此 "l2d.su 哪里比我们好" 的具体条目，只能根据架构差异推断，不能断定
```
