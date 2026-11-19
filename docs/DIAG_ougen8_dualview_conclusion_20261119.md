# ougen_8 双视角分屏：终局结论与方案（2026-11-19）

> **用户描述（关键判据）**：分屏线向右拖动时，右侧画面的**角色头部一直在画面中**，
> 不像现在这样被挡住。⇒ 右侧是**独立取景**，不是同一画面被切。
>
> 本轮已用截图核实：`Param373` 0→20 时线向右扫，头部被切掉。
> **用户判断正确，`Param373` 确实"不全"。**

---

## 一、事实链（全部有实测证据）

### 1. `Param373` 达不到要求——已验证

```
截图 .diag/ougen8_right_check/compare.jpg
Param373 = 0/5/10/15/20 五档：
  线向右扫过，角色头部被线切掉 ⇒ 右侧没有独立取景
```

### 2. 原因：`Param373` 是 `MoveCamera` 的子集

```
PoC 实测（官方 framework，freeze 态）：
  MoveCamera  驱动 600 个 drawable
  Param373    驱动   4 个（632/633/816/817），全部包含在 600 里
⇒ Param373 只能移动遮罩边，动不了被遮罩的内容（另外 596 件）
```

### 3. 页面无法让 MoveCamera 生效——9 项排除完毕

| 假设 | 结果 |
|---|---|
| moc3 不同 | ❌ SHA256 相同 |
| core 二进制不同 | ❌ SHA256 相同 |
| 参数名/keyform 数据不同 | ❌ 两边 `keyCounts[63]=5`、`keyValues` 582 项 |
| 参数值没写进去 | ❌ api / `p.values[63]` / `_savedParameters[63]` 均为目标值 |
| 写入时机 | ❌ afterMotionUpdate / beforeModelUpdate 都试过，值保住 |
| 探测方法不同 | ❌ 在页面用 **PoC 完全相同的方法**（`core.update()` 全扫描）仍 0 件 |
| 加载流程不同 | ❌ 在页面照 PoC 流程（`hasMocConsistency`+`fromMoc`）重建 Model，仍 0 件 |
| update 实现不同 | ❌ 两边都是 `_model.update() + resetDynamicFlags()` |
| 双角色部件缺失 | ❌ 842 件里 793 件不遮罩、只有 25 件被 633 遮罩，无"两套角色" |

**结论：页面（pixi vendor）运行时的 keyform 求值不响应 MoveCamera。**
这是运行时层面的硬限制，在 Web 层已无法进一步定位（唯一未排除项是
pixi bundle 提供全局 `Live2DCubismCore` 时可能改写了内部状态）。

### 4. 历史里从未实现过双视角

```
git log --all -S"secondModel|dualView|两个模型"  → 0 命中
当前页面也无双模型渲染代码
```
⇒ 之前"成功过"的应是指分屏线**能拖动**（`c47cf59` 起的 Param373 实现），
而不是双视角效果本身。

---

## 二、方案（三选一，代价递增）

### 方案 A：保持 `Param373`（现状）

- 效果：线可拖，但是"同一画面 + 遮罩边"
- 代价：0
- **不符合你的要求**

### 方案 B：独立官方 framework 页面（推荐）

**上一轮 iframe 失败的原因**：替换了整个 Live2D 面板 ⇒ 动作/判定区/交互全丢。

**正确做法**：做一个**独立的 ougen_8 专属页面**（新标签打开），
在它内部把功能做全：
```
· 官方 Cubism framework 5-r.3 渲染（已验证能出双视角分屏）
· 动作列表（55 个组，复用 anim_state / model3.json 的 Motions）
· 判定区点击（HitAreas + 部位命中）
· 分屏拖动（MoveCamera ∈ [-1,1]，已验证有效）
· 语音（复用 skin_voice.json）
```
主画廊里 ougen_8 加一个按钮：「用官方渲染器打开（双视角）」，
**不替换原面板**，原有功能一个不丢。

- 代价：中高（一套交互层，但只服务 1 个模型）
- 收益：真正的双视角分屏 + 完整功能，且不影响其它 263 个模型
- 可复用：PoC 已验证 freeze+pin 钉住机制、构建产物仅 199KB

### 方案 C：继续深挖 pixi vendor 内部

- 唯一未排除项是 vendor 改写 `Live2DCubismCore` 内部状态
- 需要在 vendor bundle（5726 行）里逐处比对官方 framework 的初始化差异
- 代价：高且不确定（可能查到底也没解）
- 不建议

---

## 三、建议

**走方案 B**。理由：

1. 双视角分屏**只有官方 framework 能做**（已 9 项排除证明）
2. 上一轮失败的教训不是"不能用官方 framework"，而是"不能用它替换整个面板"
3. 独立页面是干净的解法：1 个模型特殊对待，其余 263 个不动
4. PoC 已备好（`.diag/cubism_fw/poc`），构建 199KB，钉住机制已验证

---

## 四、本轮脚本

```
scripts/diag/probe_dual_character.py       遮罩结构 / 双角色部件排查
scripts/diag/probe_movecamera_poc_method.py 用 PoC 方法在页面探测 MoveCamera
scripts/diag/check_ougen8_right_side.py    Param373 五档右侧头部可见性
scripts/diag/probe_keyform_diff.py         两边 keyform 内部数据
scripts/diag/probe_reload_moc_poc_way.py   照 PoC 流程重建 Model
```
