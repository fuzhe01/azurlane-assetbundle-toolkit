# ougen_8 分屏：双视角判据下的最终排查结论（2026-11-19）

> **用户铁律（本轮明确）**：
> 真正的分屏 = 左右两块是**不同视角**（左俯视臀部特写 / 右平视角色）。
> 假分屏 = 同一画面 + 一条黑线（遮罩）。
>
> 按此判据，之前的"Param373 可用"结论**是错的**。

---

## 一、本轮用铁律重新判定的结果

| 参数 | 视觉效果 | 判定 |
|---|---|---|
| **PoC 官方 framework / MoveCamera** | 左俯视特写 + 右平视角色，斜线分隔，连续可调 | ✅ **用户要的** |
| 页面 / `Param373` | 同一平视画面 + 黑线（遮罩边界） | ❌ 假分屏 |
| 页面 / `Param162` | **整幅画面旋转**（不是分屏） | ❌ |
| 页面 / `Param147/148/149` | 整幅画面缩放/位移 | ❌ |
| 页面 / `MoveCamera` | **设值进 core 但 0 个 drawable 顶点变化**（全 842 件扫描） | ❌ 页面不响应 |

### 决定性数据（`match_poc_signature.py`）

```
PoC MoveCamera -1→+1 驱动 600 件，632 顶点 dx=+15.633

页面各参数与 PoC 600 件签名的比对：
  Param149  驱动667件 交集600 位移一致132   ← 假阳性（纯缩放恰好改变 dx）
  Param162  驱动666件 交集599 位移一致 10   ← 旋转
  Param147  驱动667件 交集600 位移一致  0
  Param373  驱动  4件 交集  4 位移一致  0
```

**没有任何页面参数复现 PoC 的双视角分屏。**

---

## 二、根因：两个运行时的 keyform 求值行为不同

已排除（都验证过相同）：

```
moc3 文件      两边 SHA256 相同 9280B9B2...
core 二进制    两边 SHA256 相同 25AE938C...
参数名表       两边 _model.parameters.ids[63] 都是 "MoveCamera"
参数值         页面设值后 api=1 / internal.values[63]=1 / saved=1
写入时机       在 afterMotionUpdate 写（saveParameters 之前），到 beforeModelUpdate 值仍是 1
update 调用    两边 CubismModel.update() 都是 _model.update() + resetDynamicFlags()
hasMocConsistency  页面补调后仍无效
```

唯一剩下的事实：

```
页面：set MoveCamera=±1 → core.update() → 842 个 drawable **0 个**顶点变化
PoC ：set MoveCamera=±1 → core.update() → 600 个 drawable 变化，双视角分屏
```

**同一个 core 二进制、同一个 moc3、同一个参数值，update 结果不同**
⇒ 差异只能在 framework 层的某个初始化（如 ID 池注册、keyform 绑定缓存），
   而它不在可读参数表里，无法在页面里补。

---

## 三、结论与选项

### 结论

**用 pixi-live2d-display 0.4.0 的页面，无法复现 ougen_8 的双视角分屏。**
这不是参数选错（试遍了所有候选），是运行时能力差异。

### 选项 A：用官方 framework 渲染 ougen_8（唯一能真正解决的路）

PoC 已验证可行（`.diag/cubism_fw/poc`，官方 framework 5-r.3，
构建产物仅 198 KB，core 与现有相同）。

做法：给画廊加一个"仅 ougen_8 走官方 framework"的渲染分支。
代价：中等——需要一个官方 framework 的 L2D 渲染视图，复用现有 UI 壳。

### 选项 B：保持现状（Param373 假分屏）

不推荐——用户已明确这是错的。

### 选项 C：放弃 ougen_8 分屏

不推荐——游戏里明确能拖。

---

## 四、当前代码状态（需要用户注意）

```
HEAD 里 ougen_8 配置 = Param162（旋转，错的）
本轮已试过但确认所有页面参数都不对
建议：若要走选项 A，先把配置回退到 Param373（至少是遮罩，比旋转更接近）
```

---

## 五、本轮踩的坑（供下轮避免）

```
坑1  用"画面上有斜线"当分屏判据 → 把 Param373 的遮罩边界误当分屏
     正解：必须判"左右两块是不是不同视角"
坑2  签名匹配只看 dx → 纯缩放(Param149)命中132件，假阳性
     正解：必须看完整位移向量 + 视觉判据
坑3  git checkout -- 只回退到暂存区，HEAD 里已有错误改动
     正解：确认 HEAD 内容再决定回退目标
```
