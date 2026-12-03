# 提示光球形态真相：UI prefab = 动画 + 粒子 + 多层图（2026-12-03）

> 用户第三轮指出：大小、位置、形态都不对。
> 本轮解析了 `files/AssetBundles/ui/l2dui*` **完整 prefab**，找到形态不对的根因。

## 一、真源图标不是静态散图，是动态 UI prefab

`GetPrefab("ui/" .. iconName)`（l2dboundsui.lua:239）—— 加载的是**完整 UI prefab**。
UnityPy 解析结果（`.diag/l2dui_prefab_structure.json`，脚本 `scripts/diag/parse_l2dui_prefab.py`）：

| prefab | GameObject 数 | AnimationClip | ParticleSystem | 粒子构成 |
|---|---|---|---|---|
| l2dui | 11 | 1 (`anim_L2D_in`) | **1** | glow/Image/Text/粒子 |
| l2dui_2 | 10 | 1 | **5** | 4 个 glow + 5 组粒子 |
| l2dui_3/4 | 6 | 1 | 1 | A2 圆环 + 光斑 |
| l2dui_5/6 | 9 | 1 | **2** | 左右箭头 + 双粒子 |
| l2dui_7 | 0 | 0 | 0 | 空 |

**动画是真动画**（`anim_L2D_*_in`）：
```
m_Alpha        [0, 1]                        ← 淡入
m_IsActive     [0,0] → [0.03,1]              ← 延迟出现
m_SizeDelta.y  [0,9] → [0.37,4] → [0.67,9]   ← 尺寸脉动（呼吸感）
m_Color.a      [0,0] → [1.57,0.53] → [14.03,0.53] ← 粒子透明度循环
```
⇒ 图标本身有**入场动画 + 持续呼吸/闪烁**，不是静止图片。这是"形态不对"的最大根因：
我们用静态 A1+D 散图叠层，永远做不出游戏里的动态光晕。

## 二、图标语义映射（用户记录 + 实证，完全吻合）

```
l2dui    = A1(圆环) + D(光斑)         → 基础点击（最多，feiteliekaer_4 有 86 个）
l2dui_2  = H×4 + A1 + D + 5 粒子       → 四向箭头（拖拽/多方向）
l2dui_3/4= A2(圆环) + D                → 另一类点击
l2dui_5/6= H×2 + D + 2 粒子            → 左右箭头（切换类）
```
⚠️ 更正先前误判：只看第一个 img 以为"全是 A1.png"是错的；
`l2IconLayers` 的层展开是对的。真正丢的是**动画 + 粒子**。

## 三、位置算法（已修，见 §630）

真源 `bounds` 包围盒中心（每帧从形变顶点算，随呼吸移动）——已实现并实测。
但**用户的贴图位置也不对**，因为：
- 真源 UI 用 `anchoredPosition = GetOffset()` 定位（L141）
- 我们当前 offset 全库都是默认值 [0,0]，所以位置只有包围盒中心
- 游戏里某些图标可能还有 prefab 内部的 `RectTransform.anchoredPosition` 偏移
  —— 我们没解析这层（prefab 有 11 个 RectTransform）

## 四、三条修复路线（按保真度）

### 路线 A：CSS 复刻动画 + 粒子（推荐，纯前端可行）
```
1. 保留 atlas 散图（A1/D/H/A2 等）
2. 用 CSS @keyframes 复刻 m_SizeDelta.y 的脉动 + m_Alpha 淡入
3. 用 CSS box-shadow / filter:blur 模拟 glow（替代 ParticleSystem）
4. 按 prefab 的 RectTransform 层布局摆位（解析出的 anchoredPosition/sizeDelta）
```
**优点**：不需要引擎、跨浏览器、可逆；**缺点**：粒子效果只能近似。

### 路线 B：导出 prefab 的 RectTransform 精确布局，静态还原
把每个 prefab 的 11 个 GameObject 的 anchoredPosition/sizeDelta 导出，
用绝对定位 HTML 还原层叠关系（不含动画粒子）。
**优点**：静态形态精确；**缺点**：仍然没有动态效果。

### 路线 C：把 UI prefab 渲染成序列帧/视频
在游戏引擎里播放 prefab 录制，导出逐帧 PNG。
**优点**：100% 保真；**缺点**：无法在游戏环境外录（本机没有游戏运行环境）。

## 五、待用户拍板
1. 走哪条路线（推荐 A：CSS 动画+粒子近似）
2. 是否要解析 RectTransform 内部布局（路线 A/B 都需要）
3. 出屏区 clamp vs 隐藏（§630 遗留，真源 clamp、我们隐藏）
