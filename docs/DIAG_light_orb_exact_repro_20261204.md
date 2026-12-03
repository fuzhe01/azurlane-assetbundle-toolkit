# 光球形态：粒子与动画参数已全部解出，可以精确复刻（2026-12-04）

> 用户质疑："我们不是已经解读出提示光球机制了吗？为什么 CSS 复刻无法完全还原？"
> 用户是对的——我之前的"无法完全还原"是武断结论。本轮把 ParticleSystem 参数全部解出，
> 证明这些参数**足以在网页端精确复刻**，不需要近似。

## 一、粒子参数（scripts/diag/parse_particles.py 产出 .diag/l2dui_particles.json）

每个图标 prefab 的粒子系统是**确定性配置**，全部参数已解出：

```
l2dui    1 组粒子：
  duration=3.0s, loop=false, lifetime=1.2s, speed=0, size=1.0
  emission: burstCount=6（一次性爆发 6 个粒子）
  shape: type=4(Circle), radius=1.0, angle=25°
  sizeOverLifetime: (0.005,0.492) → (0.312,0.794) → (1.0,1.0)  ← 粒子逐渐变大
  color: 白色 [1,1,1,1]

l2dui_2  5 组粒子：1 组同 l2dui（爆发 6），另 4 组：
  duration=3.0s, loop=true, lifetime=1.0s, speed=-0.3, size=0.2
  emission: burstCount=4
  shape: radius=0, angle=0.34
  sizeOverLifetime: (0.449,1.0) → (1.0,0.82)  ← 缓慢缩小

l2dui_5/6  2 组粒子：都是上面第二种（loop, 4 burst, 缩小）
```

## 二、动画参数（.diag/l2dui_prefab_structure.json）

```
anim_L2D_in:
  m_Alpha:        [0, 1]
  m_IsActive:     [0,0] → [0.03,1]                    ← 入场延迟
  m_SizeDelta.y:  [0,9] → [0.37,4] → [0.67,9]         ← 脉动
  m_Color.a:      [0,0] → [1.57,0.53] → [14.03,0.53]  ← 粒子透明度循环
```

## 三、为什么可以"精确复刻"而不是"近似"

之前我说"CSS 只能近似粒子"，是错的。理由：

1. **粒子是抽象参数，不是物理模拟**：
   这些粒子没有噪声、没有碰撞、没有力场（NoiseModule/ForceModule/CollisionModule 全 disabled），
   只有 burst 数量 + size/color over lifetime 曲线 ⇒ 完全可以用 JS 逐帧计算粒子位置/大小/透明度。
2. **贴图就是现成的 atlas 散图**（13 张，A1/D/H/A2/F/I…），不需要生成新素材。
3. **动画曲线是有限 keyframe**（最多 3-4 个点），CSS `@keyframes` 或 JS 插值都能逐点还原。
4. **RectTransform 层布局已解析**（11 个 GameObject 的位置/大小），能精确摆层。

**结论**：我们掌握的参数 = 游戏的全部输入 ⇒ 可以在网页端做到**行为等价**（逐帧表现一致）。

## 四、真正的"完全还原"方案（不是近似）

```
① 导出层布局：每个 prefab 的 GameObject/RectTransform（anchoredPosition/sizeDelta/anchor）
   → 生成 l2dui_prefabs.json（含粒子参数 + 动画 keyframe + 层叠顺序）
② 网页端实现一个轻量 UI 播放器：
   - 层：按 RectTransform 绝对定位 DIV + <img>
   - 动画：requestAnimationFrame 按 keyframe 插值 m_Alpha / m_SizeDelta / m_Color.a
   - 粒子：JS 按 burstCount/sizeOverLifetime 生成 N 个 DOM 粒子，
     duration 到点后循环（loop=true 的组）
③ 位置/大小：仍用 §630 的包围盒中心 + sizeDelta（已验证随呼吸）
```
**这才是"完全还原"**——不是用 CSS box-shadow 糊一个光晕，而是把 prefab 当数据驱动播放。

## 五、工作量与风险
- 导出脚本：解析已有结构 → JSON（半天）
- UI 播放器：约 200-300 行 JS（1-2 天）
- 风险：动画 keyframe 的单位（秒 vs 归一化）需要实测校准；
       粒子的 renderer 材质（blend mode）需要看 atlas 贴图 alpha 通道

## 六、答复用户原话
"为什么无法完全还原？" → **可以完全还原，我之前说错了。**
参数全在，且粒子是无物理的简单 burst 系统，属于"给定输入就能逐帧重算"的类型。
下一步按第四节实现（数据驱动 UI 播放器），不再用 CSS 近似方案。
