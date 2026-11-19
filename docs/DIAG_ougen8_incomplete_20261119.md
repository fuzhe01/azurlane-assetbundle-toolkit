# ougen_8 分屏「不全」的根因与可行方案（2026-11-19）

> **用户判定**：`Param373` 也是不对/不全的。
> **本文回答**：为什么不全、差在哪、还剩什么路可走。

---

## 一、`Param373` 为什么"不全"——实证

```
PoC 实测（官方 framework，freeze 态）：
  MoveCamera  驱动 600 个 drawable
  Param373    驱动   4 个 drawable（632 / 633 / 816 / 817）
  ⇒ Param373 的 4 件 **完全包含** 在 MoveCamera 的 600 件里（子集）
```

**这 4 件是什么**：`632` 是分屏线本体、`633` 是遮罩源（FanMeng）、`816/817` 是退化件。
**MoveCamera 的另外 596 件**才是"被遮罩切到另一侧、换成第二视角"的整幅画面内容。

⇒ **`Param373` 只能移动/开合那条遮罩边，动不了它所切割的内容。**
所以效果是"同一画面 + 一条线移动"，而不是"左右两个不同视角"。
用户的判断准确。

---

## 二、页面为什么做不到 MoveCamera——已排除清单

| 假设 | 验证结果 |
|---|---|
| moc3 文件不同 | ❌ 两边 SHA256 相同 `9280B9B2...` |
| core 二进制不同 | ❌ 两边 SHA256 相同 `25AE938C...` |
| 参数名表不同 | ❌ 两边 `_model.parameters.ids[63]` 都是 `MoveCamera` |
| 参数值没写进去 | ❌ 页面 api / `p.values[63]` / `_savedParameters[63]` 三处都是目标值 |
| keyform 数据缺失 | ❌ 页面 `keyCounts[63]=5`、`keyValues` 582 项，与 PoC 相同 |
| 写入时机错 | ❌ 试过 afterMotionUpdate / beforeModelUpdate（`model.update()` 紧前），值都保住了 |
| 被 loadParameters 复原 | ❌ 同时写 `_savedParameters` 也无效 |
| 加载流程不同 | ❌ 在页面里用**完全照 PoC 的流程**（`hasMocConsistency`+`fromArrayBuffer`+`fromMoc`）新建 model，仍 0 件变化 |
| update 实现不同 | ❌ 两边 `CubismModel.update()` 都是 `_model.update() + resetDynamicFlags()` |

**最终事实**：
```
同一页面、同一份 core 库、同一份 moc3、同样的加载流程、同样的参数值
  → 新建的 Model 实例，MoveCamera 驱动 0 个 drawable
而 PoC 站点同样的代码驱动 600 个
```
唯一未排除：页面里 `Live2DCubismCore` 这个全局对象由 pixi vendor bundle 提供，
可能被 vendor 在初始化时改写过内部状态（sha 相同但运行态不同）。
**这在 Web 层已无法进一步定位。**

---

## 三、可行方案（按代价排序）

### 方案 A：接受 Param373（现状）

- 效果：分屏线可拖、可移动，但两侧是同一视角
- 代价：0
- 适用：如果游戏里 idle8 的分屏本来就只是"一条线在动"

### 方案 B：查游戏实际画面再定

**这是最关键的一步，且一直缺**：
需要一张（或一段）游戏里 ougen_8 秘书舰 idle8 拖动分屏线的截图/录屏。
- 若游戏里也是"同一视角 + 线移动" ⇒ 方案 A 就是对的，收工
- 若游戏里确实是"两个不同视角" ⇒ 必须走方案 C

### 方案 C：把 ougen_8 的渲染搬进独立官方 framework 页面（不是 iframe 嵌进现有面板）

**上一轮失败的原因**：iframe 替换了整个 Live2D 面板，导致动作/判定区/交互全丢。

**正确做法**：做一个**独立的 ougen_8 专用页面**（新标签打开），
功能完整：动作列表、判定区、分屏拖动都在这个页面内实现。
主画廊里 ougen_8 加一个「用官方渲染器打开」按钮，不替换原面板。

- 代价：中高（要重做一套交互层，但只服务 1 个模型）
- 收益：真正的双视角分屏 + 完整功能
- 风险：与主画廊维护两套交互实现

---

## 四、建议

**先做方案 B 的取证**——这是唯一能终结这个问题的事实依据，且成本最低（一张截图）。

在此之前保持现状（Param373），不要再用"看起来像"的判据去改参数。
本项目在 ougen_8 分屏上已经误判 3 轮，全部源于"看图像是"而非"对照事实"。

---

## 五、本轮脚本（可复跑）

```
scripts/diag/probe_keyform_diff.py        两边 keyform 内部数据对比
scripts/diag/probe_update_truth.py        裸 core update vs API update
scripts/diag/probe_632_vertices.py        632 全顶点对比
scripts/diag/probe_wrapper_vs_core.py     包装层 vs 裸 core
scripts/diag/probe_page_hook.py           页面 beforeModelUpdate 注入
scripts/diag/probe_reload_moc_poc_way.py  照 PoC 流程重建 model
```
