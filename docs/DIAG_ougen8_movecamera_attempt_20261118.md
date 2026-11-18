# ougen_8 分屏机制：MoveCamera 替换尝试的结论（2026-11-18）

> **状态：尝试后回退，保留原配置 `Param373`。**
> 本文记录为什么"真源写着 MoveCamera"却不能直接照搬，以及这次尝试的可复用教训。

---

## 一、事情经过

1. 真源驱动审计发现：前端手写表 `COSTUME_DRAG['ougen_8'] = 'Param373'`，
   而 `ship_l2d.json` 的 skin 403037 / TouchDrag20 写的是 `MoveCamera`。
2. 官方 Cubism framework PoC 截图显示：`MoveCamera -1/0/+1` 时画面真的分成左右两块、
   分隔线水平移动、差异 75.2%；`Param373` 只驱动 4 件（一条遮罩边）。
3. 据此改配置 `Param373 → MoveCamera`、lo/hi `-1..1`，并尝试修 `splitCalib`。
4. **实机页面验证失败**：写 MoveCamera 参数值能进 core，但顶点/画面纹丝不动。
5. 回退，保留原配置。

---

## 二、为什么 PoC 对、页面错：两条运行时的本质差异

| | PoC（官方 framework 5-r.3） | 页面（pixi-live2d-display 0.4.0 补丁版） |
|---|---|---|
| 设 `MoveCamera=-1` + `core.update()` | 632 顶点移动 15.6，画面差异 75.2% | **顶点 0 变化** |
| `idle8` 动作曲线 | 冻结（PoC 里 __pocFreeze） | **持续播放** |
| keyform 求值链 | core.update 直接生效 | 被 loadParameters / stateApply 覆盖 |

**决定性数据**：`idle8.motion3.json` 的曲线成员——

```
MoveCamera  ✗ 不在 idle8 曲线里
Param373    ✓ 在 idle8 曲线里
Param147    ✓ 在 idle8 曲线里
```

`MoveCamera` 是**游戏层 C# 组件的"拖动意图"参数**，游戏里由 `Live2dChar`
组件把它转换成对 moc3 的实际驱动（很可能经 `Param147/148/149/162` 这组整模相机参数）。
这个转换层在 Unity 侧，**Web 运行时没有对应物**——pixi vendor 直接消费 moc3 keyform，
而 MoveCamera 这个命名参数在 moc3 里并不直接绑定顶点（PoC 里能动，是因为官方 framework
走了不同的求值路径）。

**结论**：`MoveCamera` 是"游戏逻辑参数"，`Param373` 是"直接驱动遮罩边的渲染参数"。
Web 端没有游戏逻辑层，所以必须用后者——这恰恰是当初选 `Param373` 的隐含正确性。

---

## 三、原配置 `Param373` 实测可用（回退依据）

```
play idle8 → Param373 被静态曲线驱动
写 __l2DragTarget['Param373'] = 0/5/15/20
  → core 参数稳定跟随 0/5/15/20（不被覆盖）
清掉 → 回到 0
```

`Param373` 驱动 632/633/816/817（分屏线本体 + 遮罩源），
`splitMaskOf('Param373')` 返回 633（被 25 件当遮罩），
基线诊断 `la≠lb`（两端顶点不同）⇒ `splitScreenX` 能算出画布内的线位置。

**整条链路完整可用。** 我先前"Param373 是猜的、MoveCamera 才对"的判断是错的。

---

## 四、方法论修正（重要，覆盖上一份审计的结论）

`docs/AUDIT_source_driven_20261118.md` §四待办1 把 `Param373` 判为"❌ 无真源出处（猜测）"。
**这个判定过严，需要更正**：

```
真源配置表写的是"游戏逻辑层"参数（MoveCamera）
Web 运行时实际消费的是"渲染层"参数（Param373）
两者通过 Unity C# 组件转换，这个转换不在 Web 端
⇒ 「真源配置表」不是唯一权威，还要看「Web 运行时能否消费」
```

这与 `SOURCE_OF_TRUTH.md` 方法 4「真源优先，但要找对表」一致：
这里的问题不是"没找对表"，而是**"表里的参数在 Web 层不可达"**。

**新增判据**：任何"从真源配置表取参数名"的结论，必须追加一步——
**在页面运行时验证该参数确实驱动了目标顶点/画面**。做不到的，回归 moc3 直接渲染参数。

---

## 五、副产物（仍有价值）

虽然回退了代码，但这次留下了可复用的工具与数据：

```
scripts/diag/poc_ougen8_mech.py        官方 PoC：MoveCamera 600 件 vs Param373 4 件
scripts/diag/poc_ougen8_shots.py       6 档截图对比（MoveCamera 三档 + Param373 三档）
scripts/diag/poc_ougen8_diff.py        像素差异量化
scripts/diag/verify_ougen8_split.py    真实页面 split 路径逐环诊断
scripts/diag/probe_dragtarget.py       产品写入源测试
scripts/diag/probe_p373_path.py        Param373 路径验证（本次回退依据）
.diag/cubism_fw/ougen8/               对比截图
.diag/cubism_fw/ougen8_band/          分屏线位置测量
```

这些数据证明：**官方 framework 与本项目运行时在 keyform 求值上行为不同**，
这对将来判断"某模型渲染对不对"很重要——PoC 只能做参考，不能直接当真值。

---

## 六、最终状态

```
代码       已回退（git checkout），配置仍是 Param373，splitCalib 未改
验证       check_html_js_syntax OK / deploy_gallery 同步完成
分屏线     原路径可用（Param373 实测），无需修改
教训       真源参数 ≠ Web 可消费参数；换栈（pixi→官方 framework）会牵一发动全身
```
